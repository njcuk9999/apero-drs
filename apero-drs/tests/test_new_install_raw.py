#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test bounded, profile-free raw FITS header inventory."""

import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import numpy as np
import pytest
from astropy.io import fits

from apero import __authors__, __date__, __version__
from apero.tools.module.new_install import raw

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_raw'

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
@pytest.fixture
def raw_root(tmp_path: Path, spirou_params: Any) -> Path:
    """Create an isolated root using the profile-free development fixture.

    :param tmp_path: Temporary parent directory.
    :param spirou_params: Profile-free APERO development parameters.
    :return: Empty raw directory.
    """
    assert spirou_params is not None
    root = tmp_path / 'raw'
    root.mkdir()
    return root


def _scan(root: Path, names: list[str] | None = None, files: int = 20,
          depth: int = 4, size: int = 11520) -> dict:
    """Call the scanner with convenient explicit test limits.

    :param root: Raw input directory.
    :param names: Requested card names, or the test default.
    :param files: Maximum files.
    :param depth: Maximum directory depth.
    :param size: Maximum decompressed header bytes.
    :return: Inventory result.
    """
    if names is None:
        names = ['OBJECT', 'DPRTYPE']
    return raw.scan_raw(root, names, files, depth, size)


def test_primary_gzip_duplicates_and_json(raw_root: Path) -> None:
    """Preserve duplicate primary cards, never values from extensions.

    :param raw_root: Isolated raw directory.
    :return: None.
    """
    primary = fits.PrimaryHDU(np.zeros((3, 4), dtype=np.int16))
    primary.header.append(('OBJECT', 'first'))
    primary.header.append(('OBJECT', 'second'))
    extension = fits.ImageHDU()
    extension.header['DPRTYPE'] = 'extension only'
    path = raw_root / 'multi.fits'
    fits.HDUList([primary, extension]).writeto(path)
    with gzip.open(raw_root / 'copy.fit.gz', 'wb') as stream:
        stream.write(path.read_bytes())
    sentinel = raw_root / 'sentinel.txt'
    sentinel.write_text('unchanged', encoding='utf-8')
    before = path.read_bytes()
    result = _scan(raw_root)
    assert result['errors'] == []
    assert [item['path'] for item in result['records']] == [
        'copy.fit.gz', 'multi.fits']
    for record in result['records']:
        assert record['classification'] is None
        assert record['cards'] == [
            dict(name='OBJECT', value='first', origin='raw_header'),
            dict(name='OBJECT', value='second', origin='raw_header')]
        assert record['size'] > 0
        assert isinstance(record['mtime_ns'], int)
    json.dumps(result, allow_nan=False)
    assert path.read_bytes() == before
    assert sentinel.read_text(encoding='utf-8') == 'unchanged'


def test_bounded_and_invalid_headers(raw_root: Path) -> None:
    """Report incomplete, invalid, oversized and corrupt gzip headers.

    :param raw_root: Isolated raw directory.
    :return: None.
    """
    (raw_root / 'empty.fits').write_bytes(b'')
    (raw_root / 'short.fit').write_bytes(b'SIMPLE  =                    T')
    (raw_root / 'bad.fts').write_bytes(b'X' * 2880)
    (raw_root / 'corrupt.fits.gz').write_bytes(b'not gzip')
    header = fits.Header()
    for index in range(40):
        header['KEY' + str(index)] = index
    fits.PrimaryHDU(header=header).writeto(raw_root / 'large.fits')
    result = _scan(raw_root, size=2880)
    assert len(result['records']) == 5
    assert {item['path'] for item in result['errors']} == {
        'empty.fits', 'short.fit', 'bad.fts', 'corrupt.fits.gz', 'large.fits'}
    reasons = {item['path']: item.get('reason') for item in result['errors']}
    assert reasons['empty.fits'] == 'incomplete_header'
    assert reasons['large.fits'] == 'header_byte_limit'
    assert all(not record['cards'] for record in result['records'])


def test_limits_and_links(raw_root: Path, tmp_path: Path) -> None:
    """Sort candidates, report limits and skip all symbolic links.

    :param raw_root: Isolated raw directory.
    :param tmp_path: Parent of the raw directory.
    :return: None.
    """
    fits.PrimaryHDU().writeto(raw_root / 'z.fits')
    fits.PrimaryHDU().writeto(raw_root / 'a.fits')
    directory = raw_root / 'nested'
    directory.mkdir()
    fits.PrimaryHDU().writeto(directory / 'deep.fits')
    (raw_root / 'link.fits').symlink_to(raw_root / 'a.fits')
    (raw_root / 'linkdir').symlink_to(tmp_path, target_is_directory=True)
    os.mkfifo(raw_root / 'pipe.fits')
    result = _scan(raw_root, files=1, depth=0)
    assert [record['path'] for record in result['records']] == ['a.fits']
    assert result['skipped_links'] == ['link.fits', 'linkdir']
    assert result['truncations'] == [
        dict(path='nested', reason='max_depth'),
        dict(path='z.fits', reason='max_files')]
    assert result['errors'] == []


def test_reject_unsafe_roots_and_arguments(raw_root: Path) -> None:
    """Reject symlink root components, missing roots and ambiguous requests.

    :param raw_root: Isolated raw directory.
    :return: None.
    """
    link = raw_root.parent / 'alias'
    link.symlink_to(raw_root, target_is_directory=True)
    for root in (link, link / 'child', raw_root / 'missing'):
        with pytest.raises(OSError):
            _scan(root)
    with pytest.raises(ValueError):
        _scan(raw_root / '..')
    for names in (['OBJECT', 'object'], ['']):
        with pytest.raises(ValueError):
            _scan(raw_root, names=names)
    invalid_names: Any = None
    with pytest.raises(ValueError):
        raw.scan_raw(raw_root, invalid_names, 2, 1, 2880)
    for limits in ((0, 1, 2880), (1, -1, 2880), (1, 1, 2879)):
        with pytest.raises(ValueError):
            raw.scan_raw(raw_root, [], *limits)


def test_never_reads_uncompressed_pixels(raw_root: Path,
                                         monkeypatch: Any) -> None:
    """Fail if the primary-header reader requests any image bytes.

    :param raw_root: Isolated raw directory.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path = raw_root / 'image.fits'
    fits.PrimaryHDU(np.zeros((2000, 2000), dtype=np.int16)).writeto(path)
    original = raw._blocks

    def checked(stream: Any, compressed: bool, max_bytes: int) -> bytes:
        """Check the stream position and the header passed to the parser.

        :param stream: Verified input stream.
        :param compressed: Whether this stream is compressed.
        :param max_bytes: Header byte limit.
        :return: Header bytes.
        """
        data = original(stream, compressed, max_bytes)
        assert len(data) == 2880
        assert stream.tell() == 2880
        return data

    monkeypatch.setattr(raw, '_blocks', checked)
    assert _scan(raw_root)['errors'] == []


def test_raced_symlink_and_fifo_are_not_opened(raw_root: Path,
                                               tmp_path: Path,
                                               monkeypatch: Any) -> None:
    """Replace candidates after stat and ensure neither target is read.

    :param raw_root: Isolated raw directory.
    :param tmp_path: Parent of raw and external sentinel.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    outside = tmp_path / 'outside.fits'
    fits.PrimaryHDU().writeto(outside)
    before = outside.read_bytes()
    for name in ('link.fits', 'pipe.fits'):
        fits.PrimaryHDU().writeto(raw_root / name)
    original = raw._regular_fd

    def replace(directory: int, name: str, expected: os.stat_result) -> int:
        """Replace the directory entry after the scanner's initial stat.

        :param directory: Parent descriptor.
        :param name: Candidate name.
        :param expected: Original stat result.
        :return: Verified file descriptor, if the check unexpectedly passes.
        """
        os.unlink(name, dir_fd=directory)
        if name == 'link.fits':
            os.symlink(outside, name, dir_fd=directory)
        else:
            os.mkfifo(name, dir_fd=directory)
        return original(directory, name, expected)

    monkeypatch.setattr(raw, '_regular_fd', replace)
    result = _scan(raw_root)
    assert {error['path'] for error in result['errors']} == {
        'link.fits', 'pipe.fits'}
    assert outside.read_bytes() == before


def test_unsupported_value_and_malformed_cards(raw_root: Path) -> None:
    """Report unsupported complex values and malformed structural cards.

    :param raw_root: Isolated raw directory.
    :return: None.
    """
    primary = fits.PrimaryHDU()
    primary.header['COMPLEX'] = 1 + 2j
    primary.writeto(raw_root / 'complex.fits')
    valid = fits.PrimaryHDU().header.tostring().encode('ascii')
    duplicate = valid[:240] + valid[160:240] + valid[240:-80]
    (raw_root / 'duplicate.fits').write_bytes(duplicate)
    bad = valid[:80] + b'BITPIX  = nonsense'.ljust(80, b' ') + valid[160:]
    (raw_root / 'malformed.fits').write_bytes(bad)
    result = _scan(raw_root, names=['COMPLEX'])
    assert result['records'][0]['cards'] == [
        dict(name='COMPLEX', origin='raw_header', unsupported_type='complex')]
    assert {error['path'] for error in result['errors']} == {
        'duplicate.fits', 'malformed.fits'}
    json.dumps(result, allow_nan=False)


def test_invalid_unselected_card_is_rejected(raw_root: Path) -> None:
    """Reject an invalid card even when it was not requested.

    :param raw_root: Isolated raw directory.
    :return: None.
    """
    primary = fits.PrimaryHDU()
    primary.header['OBJECT'] = 'target'
    primary.header['OTHER'] = 1
    data = primary.header.tostring().encode('ascii')
    invalid = b'OTHER   = not-a-value'.ljust(80, b' ')
    offset = data.index(b'OTHER   ')
    data = data[:offset] + invalid + data[offset + 80:]
    (raw_root / 'invalid.fits').write_bytes(data)
    result = _scan(raw_root, names=['OBJECT'])
    assert result['errors'][0]['path'] == 'invalid.fits'
    assert result['records'][0]['cards'] == []


def test_changed_file_is_reported(raw_root: Path, monkeypatch: Any) -> None:
    """Discard observations when the file changes while being inspected.

    :param raw_root: Isolated raw directory.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path = raw_root / 'changing.fits'
    fits.PrimaryHDU().writeto(path)
    original = raw._header

    def change(data: bytes, names: list[str]) -> list[dict]:
        """Simulate a writer changing the input before the post-read stat.

        :param data: Buffered primary header.
        :param names: Selected card names.
        :return: Parsed cards.
        """
        cards = original(data, names)
        with path.open('ab') as stream:
            stream.write(b'x')
        return cards

    monkeypatch.setattr(raw, '_header', change)
    result = _scan(raw_root)
    assert result['errors'][0]['path'] == 'changing.fits'
    assert result['records'][0]['cards'] == []


def test_gzip_metadata_is_bounded(raw_root: Path, monkeypatch: Any) -> None:
    """Stop reading a gzip filename field that never terminates.

    :param raw_root: Isolated raw directory.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    path = raw_root / 'long.fits.gz'
    path.write_bytes(bytes.fromhex('1f8b08080000000000ff') + b'a' * 100000)
    original = raw._blocks

    def checked(stream: Any, compressed: bool, max_bytes: int) -> bytes:
        """Confirm the failure occurs within the physical input limit.

        :param stream: Verified compressed stream.
        :param compressed: Whether this stream is compressed.
        :param max_bytes: Header byte limit.
        :return: Header bytes, if decoding unexpectedly succeeds.
        """
        try:
            return original(stream, compressed, max_bytes)
        finally:
            assert stream.tell() <= 2 * max_bytes + 65536

    monkeypatch.setattr(raw, '_blocks', checked)
    result = _scan(raw_root, size=2880)
    assert result['errors'][0]['path'] == 'long.fits.gz'


def test_no_profile_or_network(raw_root: Path) -> None:
    """Run an isolated scanner process with profile and network unavailable.

    :param raw_root: Isolated raw directory.
    :return: None.
    """
    fits.PrimaryHDU().writeto(raw_root / 'one.fits')
    code = 'import socket\n'
    code += 'def blocked(*args, **kwargs): raise RuntimeError("network")\n'
    code += 'socket.socket.connect = blocked\n'
    code += 'socket.socket.connect_ex = blocked\n'
    code += 'from apero.tools.module.new_install import raw\n'
    code += 'result = raw.scan_raw(%r, [], 1, 0, 2880)\n' % str(raw_root)
    code += 'assert len(result["records"]) == 1 and not result["errors"]\n'
    env = os.environ.copy()
    env.pop('DRS_UCONFIG', None)
    env['HOME'] = str(raw_root / 'no-home')
    subprocess.run([sys.executable, '-c', code], env=env, check=True)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================