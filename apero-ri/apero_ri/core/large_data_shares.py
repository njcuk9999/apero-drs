#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Persistent public, read-only shares of server-side directories."""

import os
import re
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from apero_ri.base import base
from apero_ri.core import user_data as ud

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.core.large_data_shares'
__version__ = base.__version__
__date__ = base.__date__
__authors__ = base.__authors__

PERMISSION = 'manage.admin.large_data_shares'
PAGE_ID = 'home.admin_portal.large_data_shares'
SLUG_PATTERN = re.compile(r'^[a-z0-9]+$')

_LOCK = threading.RLock()
_SUMMARY_LOCK = threading.Lock()
_SUMMARY_JOBS: dict[str, dict[str, Any]] = dict()

# =============================================================================
# Define functions
# =============================================================================
def _store_path() -> Path:
    """Return the YAML registry path in ARI's mutable data directory.

    :return: Absolute registry path.
    """
    return ud.ARI_DIR / 'admin' / 'large_data_shares.yaml'


def _now() -> str:
    """Return the current UTC time as an ISO 8601 string.

    :return: UTC timestamp.
    """
    return datetime.now(timezone.utc).isoformat()


def validate_slug(slug: Any) -> str:
    """Return a lowercase alphanumeric public-link slug.

    :param slug: Candidate share URL component.
    :raises ValueError: If the slug is empty or contains invalid characters.
    :return: Normalized slug.
    """
    value = str(slug or '').strip()
    if not SLUG_PATTERN.fullmatch(value):
        raise ValueError('invalid_slug')
    return value


def validate_directory(path: Any) -> Path:
    """Validate an existing absolute directory on the ARI server.

    :param path: Candidate server-side directory path.
    :raises ValueError: If the path is not absolute or not a directory.
    :return: Resolved directory path.
    """
    raw = str(path or '').strip()
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        raise ValueError('path_not_absolute')
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as error:
        raise ValueError('directory_unavailable') from error
    if not resolved.is_dir():
        raise ValueError('not_a_directory')
    return resolved


def _load() -> list[dict[str, Any]]:
    """Load and normalize persisted share records.

    :return: Share records, or an empty list when unavailable.
    """
    path = _store_path()
    if not path.exists():
        return []
    try:
        with path.open('r', encoding='utf-8') as handle:
            data = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError):
        return []
    if not isinstance(data, dict) or not isinstance(data.get('shares'), list):
        return []
    return [row for row in data['shares'] if isinstance(row, dict)]


def _save(rows: list[dict[str, Any]]) -> None:
    """Atomically persist share records with private permissions.

    :param rows: Complete share registry.
    :return: None.
    """
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        dir=path.parent, prefix='.large-data-shares-', text=True)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            yaml.safe_dump(dict(shares=rows), handle,
                           default_flow_style=False, sort_keys=False)
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def list_shares() -> list[dict[str, Any]]:
    """Return share records quickly, without traversing their directories.

    :return: Copies of persisted records, newest first.
    """
    with _LOCK:
        rows = _load()
    enriched = [dict(row) for row in rows]
    for row in enriched:
        root = Path(str(row.get('path', ''))).expanduser()
        row.update(file_count=None, directory_count=None, size_bytes=None,
                   available=root.is_dir() and not root.is_symlink())
    enriched.sort(key=lambda row: row.get('created_at', ''), reverse=True)
    return enriched


def start_summary(share_id: Any) -> dict[str, Any] | None:
    """Start or reuse a background full-tree summary job.

    :param share_id: Persistent share identifier.
    :return: Current job snapshot, or None when the share is missing.
    """
    identifier = str(share_id or '')
    with _LOCK:
        row = next((item for item in _load()
                    if item.get('id') == identifier), None)
    if row is None:
        return None
    with _SUMMARY_LOCK:
        job = _SUMMARY_JOBS.get(identifier)
        if job is not None and job['state'] in ('scanning', 'complete'):
            return dict(job)
        job = dict(state='scanning', file_count=0, directory_count=0,
                   size_bytes=0, available=True)
        _SUMMARY_JOBS[identifier] = job

    def update(progress: dict[str, Any]) -> None:
        """Publish bounded progress from the active scan.

        :param progress: Current counters.
        :return: None.
        """
        with _SUMMARY_LOCK:
            current = _SUMMARY_JOBS.get(identifier)
            if current is None or current['state'] != 'scanning':
                return
            current.update(progress)

    def worker() -> None:
        """Scan without blocking the page request or mutating shares.

        :return: None.
        """
        try:
            result = summarize(row.get('path', ''), progress=update)
            result['state'] = 'complete'
        except OSError:
            result = dict(state='failed', file_count=0, directory_count=0,
                          size_bytes=0, available=False)
        with _SUMMARY_LOCK:
            current = _SUMMARY_JOBS.get(identifier)
            if current is not None:
                current.update(result)

    threading.Thread(target=worker, daemon=True,
                     name=f'ari-share-summary-{identifier[:8]}').start()
    return dict(job)


def invalidate_summary(share_id: Any) -> None:
    """Discard a cached summary after a share is changed or removed.

    :param share_id: Persistent share identifier.
    :return: None.
    """
    with _SUMMARY_LOCK:
        _SUMMARY_JOBS.pop(str(share_id or ''), None)


def summary_status(share_id: Any) -> dict[str, Any] | None:
    """Return the latest snapshot for a background summary job.

    :param share_id: Persistent share identifier.
    :return: Job snapshot, or None when no share/job exists.
    """
    identifier = str(share_id or '')
    with _SUMMARY_LOCK:
        job = _SUMMARY_JOBS.get(identifier)
    if job is None:
        return start_summary(identifier)
    return dict(job)


def summarize(path: Any,
              progress: Any = None) -> dict[str, Any]:
    """Count regular files, directories, and bytes without following links.

    :param path: Shared directory path.
    :param progress: Optional callback receiving current counters.
    :return: Current summary and availability state.
    """
    summary = dict(file_count=0, directory_count=0, size_bytes=0,
                   available=False)
    raw = str(path or '')
    if not raw:
        return summary
    root = Path(raw).expanduser()
    if not root.is_dir() or root.is_symlink():
        return summary
    summary['available'] = True
    for current, directories, files in os.walk(root, followlinks=False):
        directories[:] = [name for name in directories
                          if not (Path(current) / name).is_symlink()]
        summary['directory_count'] += len(directories)
        if progress:
            progress(dict(summary))
        for name in files:
            target = Path(current) / name
            if target.is_symlink():
                continue
            try:
                if target.is_file():
                    summary['file_count'] += 1
                    summary['size_bytes'] += target.stat().st_size
                    if progress and summary['file_count'] % 250 == 0:
                        progress(dict(summary))
            except OSError:
                continue
    return summary


def create(slug: Any, path: Any) -> dict[str, Any]:
    """Create a public directory share after collision checks.

    :param slug: Public URL component.
    :param path: Absolute server-side directory path.
    :raises ValueError: If fields are invalid or the slug already exists.
    :return: Saved share metadata; the overview supplies live statistics.
    """
    safe_slug = validate_slug(slug)
    directory = validate_directory(path)
    with _LOCK:
        rows = _load()
        existing = next((row for row in rows
                         if row.get('slug') == safe_slug), None)
        if existing is not None:
            if Path(str(existing.get('path', ''))).resolve() == directory:
                return dict(existing)
            raise ValueError('slug_exists')
        timestamp = _now()
        row = dict(id=str(uuid.uuid4()), slug=safe_slug,
                   path=str(directory), created_at=timestamp,
                   updated_at=timestamp)
        rows.append(row)
        _save(rows)
    return row


def update(share_id: Any, slug: Any, path: Any) -> dict[str, Any]:
    """Update one share while preserving its creation metadata.

    :param share_id: Persistent share identifier.
    :param slug: New public URL component.
    :param path: New absolute server-side directory.
    :raises ValueError: If fields are invalid, missing, or collide.
    :return: Updated share metadata; the overview supplies live statistics.
    """
    identifier = str(share_id or '')
    safe_slug = validate_slug(slug)
    directory = validate_directory(path)
    with _LOCK:
        rows = _load()
        found = next((row for row in rows if row.get('id') == identifier), None)
        if found is None:
            raise ValueError('share_not_found')
        collision = any(row.get('id') != identifier
                        and row.get('slug') == safe_slug for row in rows)
        if collision:
            raise ValueError('slug_exists')
        found['slug'] = safe_slug
        found['path'] = str(directory)
        found['updated_at'] = _now()
        _save(rows)
        result = dict(found)
    invalidate_summary(identifier)
    return result


def duplicate(share_id: Any) -> dict[str, Any]:
    """Duplicate one share under the next available numeric suffix.

    :param share_id: Persistent share identifier.
    :raises ValueError: If the source share does not exist.
    :return: New share metadata; the overview supplies live statistics.
    """
    identifier = str(share_id or '')
    with _LOCK:
        source = next((row for row in _load()
                       if row.get('id') == identifier), None)
    if source is None:
        raise ValueError('share_not_found')
    suffix = 2
    while True:
        slug = f'{source.get("slug", "share")}{suffix}'
        try:
            return create(slug, source.get('path', ''))
        except ValueError as error:
            if str(error) != 'slug_exists':
                raise
            suffix += 1


def remove(share_id: Any) -> bool:
    """Remove one share without changing the shared directory.

    :param share_id: Persistent share identifier.
    :return: Whether a record was removed.
    """
    identifier = str(share_id or '')
    with _LOCK:
        rows = _load()
        retained = [row for row in rows if row.get('id') != identifier]
        if len(retained) == len(rows):
            return False
        _save(retained)
    invalidate_summary(identifier)
    return True


def get_by_slug(slug: Any) -> dict[str, Any] | None:
    """Resolve one configured share by its public slug.

    :param slug: Public URL component.
    :return: Share record, or None if absent or malformed.
    """
    try:
        safe_slug = validate_slug(slug)
    except ValueError:
        return None
    with _LOCK:
        found = next((row for row in _load()
                      if row.get('slug') == safe_slug), None)
    return dict(found) if found else None


def resolve_path(share: dict[str, Any], subpath: str = '') -> Path | None:
    """Resolve a request beneath a share without following an escape.

    :param share: Configured share record.
    :param subpath: Requested relative path.
    :return: Safe resolved path, or None for invalid, linked, or missing paths.
    """
    try:
        root = validate_directory(share.get('path', ''))
        relative = Path(str(subpath or ''))
        if relative.is_absolute() or '..' in relative.parts:
            return None
        unresolved = root
        for part in relative.parts:
            unresolved = unresolved / part
            if unresolved.is_symlink():
                return None
        requested = unresolved.resolve(strict=True)
        requested.relative_to(root)
    except (OSError, ValueError):
        return None
    return requested


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
