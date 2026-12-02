#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Admin management and public file serving for large-data shares."""

import os
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from flask import abort, jsonify, render_template, request, send_file, session
from flask import url_for

from aperocore import drs_lang
from apero_ri.base import base
from apero_ri.core import auth, large_data_shares, permissions

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.application.large_data_shares_api_helpers'
__version__ = base.__version__
__date__ = base.__date__
__authors__ = base.__authors__

UI_KEYS = (
    'INTRO', 'WARNING', 'ADD', 'EDIT', 'EMPTY', 'PATH', 'PATH_HELP',
    'BROWSE', 'SLUG', 'SLUG_HELP', 'SLUG_EXISTS', 'URL', 'OPEN', 'COPY',
    'COPIED',
    'COPY_FAILED', 'DUPLICATE', 'REMOVE', 'EDIT_ACTION', 'DUPLICATE_ACTION',
    'REMOVE_ACTION', 'CANCEL', 'SAVE', 'SAVED', 'DUPLICATED', 'REMOVED',
    'REMOVE_CONFIRM', 'FAILED', 'FILES', 'DIRECTORIES', 'SCANNING',
    'SCANNING_COUNTS', 'SUMMARY_FAILED', 'UNAVAILABLE', 'SIZE', 'WGET',
    'CHOOSE', 'PARENT', 'SELECT', 'PUBLIC_BROWSER', 'DIRECTORY_EMPTY',
    'NAME', 'DOWNLOAD', 'DOWNLOAD_DIRECTORY',
)

# =============================================================================
# Define functions
# =============================================================================
def _ui_text() -> dict[str, str]:
    """Resolve share UI labels in the active language.

    :return: Template and JavaScript text keyed by stable short names.
    """
    return {key: str(drs_lang.textentry(
        'ARI_LARGE_DATA_SHARE_' + key)) for key in UI_KEYS}


def _fail(code: str, status: int = 400) -> tuple[Any, int]:
    """Return a language-database backed share request error.

    :param code: Machine-readable validation error.
    :param status: HTTP response status.
    :return: JSON response and status.
    """
    message = drs_lang.textentry('ARI_LARGE_DATA_SHARE_ERROR', args=[code])
    response = jsonify(success=False, error=str(message), code=code)
    response.headers['Cache-Control'] = 'no-store'
    return response, status


def _user_permissions(app: Any, user: dict[str, Any]) -> set[str]:
    """Resolve the current user's effective ARI permissions.

    :param app: ARI application.
    :param user: Current authenticated user.
    :return: Effective permission names.
    """
    return set(permissions.resolve_user_permissions(
        user.get('groups', []), app.ari_groups))


def _require_admin(app: Any) -> tuple[dict[str, Any] | None, Any | None]:
    """Authorize an admin session for large-data share management.

    :param app: ARI application.
    :return: User and error pair, with one member populated.
    """
    user = auth.get_effective_user(session)
    if user is None:
        return None, _fail('forbidden', 403)
    if large_data_shares.PERMISSION not in _user_permissions(app, user):
        return None, _fail('forbidden', 403)
    return user, None


def admin_view(app: Any) -> Any:
    """Render the registered admin page and sidebar.

    :param app: ARI application.
    :return: Authorized HTML page or JSON error.
    """
    user, error = _require_admin(app)
    if error is not None:
        return error
    definition = app.ari_pages[large_data_shares.PAGE_ID]
    context = app._build_sidebar_context(
        large_data_shares.PAGE_ID, _user_permissions(app, user), user)
    context.update(page_id=large_data_shares.PAGE_ID,
                   page_label=definition['label'],
                   page_icon=definition['icon'], is_parent=False,
                   share_text=_ui_text())
    return render_template('admin/large_data_shares.html', **context)


def _browse(path: Any) -> Any:
    """List server directories for the administrator's path picker.

    :param path: Requested server path, or the process home directory.
    :return: JSON directory picker state or localized validation error.
    """
    raw = str(path or '').strip()
    current = Path(raw).expanduser() if raw else Path.home()
    if not current.is_absolute():
        return _fail('path_not_absolute')
    try:
        current = current.resolve(strict=True)
    except OSError:
        return _fail('directory_unavailable', 404)
    if not current.is_dir():
        return _fail('not_a_directory')
    directories = []
    try:
        for child in sorted(current.iterdir(), key=lambda item: item.name):
            if child.is_symlink() or not child.is_dir():
                continue
            directories.append(dict(name=child.name, path=str(child)))
    except OSError:
        return _fail('directory_unavailable')
    response = jsonify(success=True, path=str(current),
                       parent=str(current.parent), directories=directories)
    response.headers['Cache-Control'] = 'no-store'
    return response


def admin_api(app: Any, action: str) -> Any:
    """Handle authenticated listing, browsing, and share mutations.

    :param app: ARI application.
    :param action: Fixed API action name.
    :return: JSON response or localized error.
    """
    _, error = _require_admin(app)
    if error is not None:
        return error
    if request.method == 'GET' and action == 'overview':
        shares = large_data_shares.list_shares()
        public_base = request.url_root.rstrip('/') + '/share/'
        response = jsonify(success=True, shares=shares,
                           public_base=public_base)
        response.headers['Cache-Control'] = 'no-store'
        return response
    if request.method == 'GET' and action == 'browse':
        return _browse(request.args.get('path', ''))
    if request.method == 'GET' and action == 'summary':
        summary = large_data_shares.summary_status(request.args.get('id', ''))
        if summary is None:
            return _fail('share_not_found', 404)
        response = jsonify(success=True, summary=summary)
        response.headers['Cache-Control'] = 'no-store'
        return response
    body = request.get_json(silent=True)
    if request.method != 'POST' or not isinstance(body, dict):
        return _fail('invalid_request', 405)
    try:
        if action == 'save':
            share_id = str(body.get('id', '')).strip()
            if share_id:
                share = large_data_shares.update(
                    share_id, body.get('slug'), body.get('path'))
            else:
                share = large_data_shares.create(
                    body.get('slug'), body.get('path'))
            return jsonify(success=True, share=share)
        if action == 'duplicate':
            share = large_data_shares.duplicate(body.get('id'))
            return jsonify(success=True, share=share)
        if action == 'remove':
            if not large_data_shares.remove(body.get('id')):
                return _fail('share_not_found', 404)
            return jsonify(success=True)
    except ValueError as caught:
        return _fail(str(caught))
    return _fail('invalid_request', 404)


def _share_url(slug: str, subpath: str = '', **query: Any) -> str:
    """Build a public root or nested share URL with query parameters.

    :param slug: Public share slug.
    :param subpath: Relative path beneath the share.
    :param query: Optional URL query parameters.
    :return: Public share URL.
    """
    if subpath:
        return url_for('large_data_share_public', slug=slug,
                       subpath=subpath, **query)
    return url_for('share_landing', token=slug, **query)


def _directory_rows(root: Path, share: dict[str, Any],
                    relative: str) -> list[dict[str, Any]]:
    """Build sorted, symlink-free rows for one public directory page.

    :param root: Resolved shared root.
    :param share: Resolved share record.
    :param relative: Relative directory currently displayed.
    :return: Browser row dictionaries with public URLs.
    """
    rows = []
    for child in sorted(root.iterdir(),
                        key=lambda item: (not item.is_dir(), item.name)):
        if child.is_symlink():
            continue
        child_relative = Path(relative) / child.name
        child_path = child_relative.as_posix()
        row = dict(name=child.name,
                   url=_share_url(share['slug'], child_path),
                   download_url=_share_url(share['slug'], child_path,
                                           download=1),
                   archive_url=_share_url(share['slug'], child_path,
                                          archive=1),
                   is_directory=child.is_dir(), size_bytes=0)
        if child.is_file():
            try:
                row['size_bytes'] = child.stat().st_size
            except OSError:
                continue
        elif not child.is_dir():
            continue
        rows.append(row)
    return rows


def _directory_archive(directory: Path, root: Path,
                       share_name: str) -> Path:
    """Create an uncompressed ZIP containing one share subdirectory.

    :param directory: Directory to place in the archive.
    :param root: Resolved share root used for containment checks.
    :param share_name: Share slug used for the root archive name.
    :return: Temporary ZIP path to stream and remove after the response.
    """
    fd, name = tempfile.mkstemp(prefix='ari-share-', suffix='.zip')
    os.close(fd)
    archive_path = Path(name)
    relative_base = directory.relative_to(root)
    archive_root = relative_base.name if relative_base.parts else share_name
    try:
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_STORED) as archive:
            for current, directories, files in os.walk(
                    directory, followlinks=False):
                current_path = Path(current)
                directories[:] = [
                    name for name in directories
                    if not (current_path / name).is_symlink()]
                for name in directories:
                    child = current_path / name
                    member = Path(archive_root) / child.relative_to(directory)
                    archive.writestr(member.as_posix() + '/', b'')
                for name in files:
                    child = current_path / name
                    if child.is_symlink():
                        continue
                    try:
                        child.relative_to(root)
                        child_relative = child.relative_to(directory)
                        member = Path(archive_root) / child_relative
                        archive.write(child, member.as_posix())
                    except (OSError, ValueError):
                        continue
        return archive_path
    except BaseException:
        archive_path.unlink(missing_ok=True)
        raise


def public_view(slug: str, subpath: str = '') -> Any:
    """Serve a read-only directory listing or individual file publicly.

    :param slug: Registered public link component.
    :param subpath: Optional relative path beneath the share.
    :return: HTML browser or file response, never a writable interface.
    """
    share = large_data_shares.get_by_slug(slug)
    if share is None:
        abort(404)
    root = large_data_shares.resolve_path(share, '')
    target = large_data_shares.resolve_path(share, subpath)
    if root is None or target is None:
        abort(404)
    if target.is_file():
        response = send_file(
            target, conditional=True, download_name=target.name,
            as_attachment=request.args.get('download') == '1')
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response
    if not target.is_dir():
        abort(404)
    if request.args.get('archive') == '1':
        try:
            archive_path = _directory_archive(target, root, share['slug'])
        except OSError:
            abort(500)
        archive_name = target.name if subpath else share['slug']
        response = send_file(archive_path, as_attachment=True,
                             download_name=archive_name + '.zip',
                             mimetype='application/zip')
        response.call_on_close(
            lambda: archive_path.unlink(missing_ok=True))
        return response
    relative = Path(subpath).as_posix() if subpath else ''
    rows = _directory_rows(target, share, relative)
    parts = [part for part in Path(relative).parts if part not in ('', '.')]
    breadcrumbs = []
    for index in range(len(parts) + 1):
        route_path = '/'.join(parts[:index])
        breadcrumbs.append(dict(
            name='/' if index == 0 else parts[index - 1],
            url=_share_url(slug, route_path)))
    summary = dict(file_count=None, directory_count=None, size_bytes=None)
    current_archive_url = _share_url(slug, subpath, archive=1)
    response = render_template(
        'large_data_share/browser.html', share=share, rows=rows,
        breadcrumbs=breadcrumbs, summary=summary,
        share_text=_ui_text(), archive_url=current_archive_url)
    return response


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
