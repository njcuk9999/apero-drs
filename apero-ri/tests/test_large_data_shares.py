#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Regression coverage for public large-data directory shares."""

import io
import time
import zipfile
from pathlib import Path
from typing import Any

import pytest

from apero_ri.core import large_data_shares as shares

# =============================================================================
# Define functions
# =============================================================================
def _login(client: Any, username: str) -> None:
    """Put an existing test user in the Flask session.

    :param client: ARI Flask test client.
    :param username: Existing administrator username.
    :return: None.
    """
    with client.session_transaction() as session:
        session['user'] = username


def test_admin_share_lifecycle_and_public_browser(
    client: Any, admin_user: tuple[str, str], tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Create, duplicate, browse, download, update, and remove a share.

    :param client: ARI Flask test client.
    :param admin_user: Created super-admin credentials.
    :param tmp_path: Isolated filesystem root.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    registry = tmp_path / 'large_data_shares.yaml'
    monkeypatch.setattr(shares, '_store_path', lambda: registry)
    root = tmp_path / 'public-data'
    nested = root / 'nested'
    nested.mkdir(parents=True)
    (root / 'root.txt').write_text('root payload')
    (nested / 'result.fits').write_bytes(b'fits payload')
    legacy_shaped_path = root / 'file' / '1'
    legacy_shaped_path.parent.mkdir()
    legacy_shaped_path.write_bytes(b'ordinary file')
    outside = tmp_path / 'secret.txt'
    outside.write_text('do not expose')
    (root / 'escape.txt').symlink_to(outside)

    overview = '/api/admin/large-data-shares/overview'
    assert client.get(overview).status_code == 403
    _login(client, admin_user[0])
    assert client.get('/admin_portal/large_data_shares').status_code == 200

    save = '/api/admin/large-data-shares/save'
    response = client.post(save, json=dict(slug='publicdata', path=str(root)))
    assert response.status_code == 200
    share = response.get_json()['share']
    assert share['slug'] == 'publicdata'
    assert share['path'] == str(root.resolve())

    retry = client.post(save, json=dict(slug='publicdata', path=str(root)))
    assert retry.status_code == 200
    assert retry.get_json()['share']['id'] == share['id']
    other = tmp_path / 'other-data'
    other.mkdir()
    collision = client.post(save, json=dict(slug='publicdata', path=str(other)))
    assert collision.status_code == 400
    assert collision.get_json()['code'] == 'slug_exists'

    invalid = client.post(save, json=dict(slug='Bad Link', path=str(root)))
    assert invalid.status_code == 400
    assert invalid.get_json()['code'] == 'invalid_slug'

    overview_response = client.get('/api/admin/large-data-shares/overview')
    overview_share = next(row for row in overview_response.get_json()['shares']
                          if row['slug'] == 'publicdata')
    assert overview_share['file_count'] is None
    assert overview_share['directory_count'] is None
    summary_url = '/api/admin/large-data-shares/summary?id=' + share['id']
    for _ in range(50):
        summary = client.get(summary_url).get_json()['summary']
        if summary['state'] == 'complete':
            break
        time.sleep(0.01)
    assert summary['state'] == 'complete'
    assert summary['file_count'] == 3
    assert summary['directory_count'] == 2

    duplicate = client.post('/api/admin/large-data-shares/duplicate',
                            json=dict(id=share['id']))
    assert duplicate.status_code == 200
    assert duplicate.get_json()['share']['slug'] == 'publicdata2'

    public = client.get('/share/publicdata')
    assert public.status_code == 200, public.data.decode(errors='replace')
    assert b'root.txt' in public.data
    assert b'nested/' in public.data
    assert b'escape.txt' not in public.data
    assert b'Download directory as ZIP' in public.data

    file_response = client.get('/share/publicdata/root.txt?download=1')
    assert file_response.data == b'root payload'
    assert 'attachment' in file_response.headers['Content-Disposition']
    legacy_path_response = client.get('/share/publicdata/file/1')
    assert legacy_path_response.data == b'ordinary file'

    archive_response = client.get('/share/publicdata/nested?archive=1')
    assert archive_response.status_code == 200
    assert archive_response.mimetype == 'application/zip'
    with zipfile.ZipFile(io.BytesIO(archive_response.data)) as archive:
        assert archive.namelist() == ['nested/result.fits']

    root_archive = client.get('/share/publicdata?archive=1')
    with zipfile.ZipFile(io.BytesIO(root_archive.data)) as archive:
        names = archive.namelist()
    assert 'publicdata/root.txt' in names
    assert 'publicdata/nested/result.fits' in names
    assert 'publicdata/file/1' in names
    assert not any('escape.txt' in name for name in names)

    assert client.get('/share/publicdata/escape.txt').status_code == 404
    assert client.get('/share/publicdata/%2e%2e/secret.txt').status_code == 404

    renamed = client.post(save, json=dict(
        id=share['id'], slug='renameddata', path=str(root)))
    assert renamed.status_code == 200
    assert client.get('/share/publicdata').status_code == 404
    assert client.get('/share/renameddata').status_code == 200

    removed = client.post('/api/admin/large-data-shares/remove',
                          json=dict(id=share['id']))
    assert removed.status_code == 200
    assert root.is_dir()
    assert client.get('/share/renameddata').status_code == 404


def test_overview_does_not_traverse_shared_directories(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    """Return share metadata without calculating expensive tree summaries.

    :param monkeypatch: Runtime overrides.
    :param tmp_path: Isolated filesystem root.
    :return: None.
    """
    monkeypatch.setattr(shares, '_store_path',
                        lambda: tmp_path / 'shares.yaml')
    root = tmp_path / 'root'
    root.mkdir()
    shares.create('quick', str(root))

    monkeypatch.setattr(shares, 'summarize',
                        lambda path: pytest.fail('overview traversed tree'))
    rows = shares.list_shares()
    assert rows[0]['slug'] == 'quick'
    assert rows[0]['file_count'] is None
    assert rows[0]['directory_count'] is None
    assert rows[0]['size_bytes'] is None


def test_core_rejects_linked_path_components(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Never resolve linked components inside an otherwise valid share.

    :param tmp_path: Isolated filesystem root.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    monkeypatch.setattr(shares, '_store_path',
                        lambda: tmp_path / 'shares.yaml')
    root = tmp_path / 'root'
    root.mkdir()
    outside = tmp_path / 'outside'
    outside.mkdir()
    (outside / 'secret.txt').write_text('secret')
    (root / 'linked').symlink_to(outside, target_is_directory=True)
    record = shares.create('safe', str(root))

    assert shares.resolve_path(record, '') == root.resolve()
    assert shares.resolve_path(record, 'linked') is None
    assert shares.resolve_path(record, '../outside/secret.txt') is None


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
