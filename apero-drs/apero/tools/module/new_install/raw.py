#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Read a bounded inventory of primary FITS headers without a profile.

Traversal requires Linux O_PATH and /proc/self/fd. Directory descriptors
anchor lookups against symlink substitution, but cannot prevent another
process from renaming an already-open directory or modifying an open file.
Hard links may also refer to the same inode as a file outside the root.
"""

import math
import os
import stat
import warnings
import zlib
from typing import Any, BinaryIO

from astropy.io import fits

from apero import __authors__, __date__, __version__

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.raw'
_BLOCK = 2880
_CARD = 80
_SUFFIXES = ('.fits', '.fit', '.fts', '.fits.gz', '.fit.gz', '.fts.gz')

# =============================================================================
# Define classes
# =============================================================================
class _HeaderError(ValueError):
    """Represent a fixed, safe reason for an invalid input header."""


# =============================================================================
# Define functions
# =============================================================================
def _root_fd(root: os.PathLike | str) -> int:
    """Open every root component without following links.

    :param root: Explicit directory path, without parent components.
    :return: Owned descriptor for the selected directory.
    :raises ValueError: If the root is empty or contains a parent component.
    :raises OSError: If a component cannot be opened as a real directory.
    """
    path = os.fsdecode(os.fspath(root))
    if not path or '\x00' in path:
        raise ValueError('Invalid raw root')
    components = path.split('/')
    if '..' in components:
        raise ValueError('Parent components are not permitted')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    descriptor = os.open('/' if path.startswith('/') else '.', flags)
    try:
        for component in components:
            if component in ('', '.'):
                continue
            child = os.open(component, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _regular_fd(directory: int, name: str, expected: os.stat_result) -> int:
    """Pin a regular inode before reopening it for reading.

    :param directory: Descriptor of the containing directory.
    :param name: Single directory entry name.
    :param expected: No-follow metadata observed during traversal.
    :return: Owned read-only descriptor of the verified regular inode.
    :raises OSError: If the entry changes or cannot be read safely.
    """
    # O_PATH inspects a raced-in device without opening the device itself.
    flags = os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC
    pinned = os.open(name, flags, dir_fd=directory)
    try:
        actual = os.fstat(pinned)
        same = (actual.st_dev, actual.st_ino) == (expected.st_dev,
                                                  expected.st_ino)
        if not same or not stat.S_ISREG(actual.st_mode):
            raise OSError('Entry changed or is not a regular file')
        procpath = '/proc/self/fd/' + str(pinned)
        reader = os.open(procpath, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        opened = os.fstat(reader)
        if (opened.st_dev, opened.st_ino) != (actual.st_dev, actual.st_ino):
            os.close(reader)
            raise OSError('Pinned file changed')
        return reader
    finally:
        os.close(pinned)


def _blocks(stream: BinaryIO, compressed: bool, max_bytes: int) -> bytes:
    """Read complete FITS header blocks through the first END card.

    :param stream: Already verified regular-file stream.
    :param compressed: Whether to decode gzip data.
    :param max_bytes: Maximum decompressed header bytes, including padding.
    :return: Bounded complete header bytes.
    :raises ValueError: If the header is incomplete, malformed or too large.
    """
    decoder = zlib.decompressobj(31) if compressed else None
    pending = b''
    header = bytearray()
    compressed_read = 0
    compressed_limit = 2 * max_bytes + 65536
    while len(header) + _BLOCK <= max_bytes:
        block = bytearray()
        while len(block) < _BLOCK:
            needed = _BLOCK - len(block)
            if decoder is None:
                data = stream.read(needed)
            else:
                if not pending and not decoder.eof:
                    # Bound even gzip metadata that produces no output.
                    remaining = compressed_limit - compressed_read
                    if remaining <= 0:
                        raise _HeaderError('compressed_input_limit')
                    pending = stream.read(min(_BLOCK, remaining))
                    compressed_read += len(pending)
                if not pending:
                    raise _HeaderError('incomplete_gzip_or_header')
                # max_length prevents decompression past this header block.
                data = decoder.decompress(pending, needed)
                pending = decoder.unconsumed_tail
            if not data and decoder is None:
                raise _HeaderError('incomplete_header')
            block.extend(data)
        header.extend(block)
        for offset in range(0, _BLOCK, _CARD):
            card = block[offset:offset + _CARD]
            if card[:8] == b'END     ':
                if card[8:] != b' ' * 72:
                    raise _HeaderError('malformed_end_card')
                if block[offset + _CARD:] != b' ' * (_BLOCK - offset - _CARD):
                    raise _HeaderError('malformed_header_padding')
                return bytes(header)
    raise _HeaderError('header_byte_limit')


def _header(data: bytes, names: list[str],
            index_only: bool = False) -> list[dict]:
    """Parse and validate a bounded primary header and selected card values.

    :param data: Complete, padded primary header bytes.
    :param names: Unique normalized requested card names.
    :param index_only: Return names without values for header indexing.
    :return: Present cards in header order, preserving duplicate occurrences.
    :raises ValueError: If the header is not a valid primary FITS header.
    """
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        header = fits.Header.fromstring(data.decode('ascii'), sep='')
        for card in header.cards:
            # Astropy marks unrecognizable cards invalid before verification.
            card.keyword
            if card._invalid:
                raise _HeaderError('unparseable_card')
            card.verify('exception')
        keys = list(header.keys())
        if keys[:3] != ['SIMPLE', 'BITPIX', 'NAXIS']:
            raise _HeaderError('invalid_primary_structure')
        if any(keys.count(key) != 1 for key in ('SIMPLE', 'BITPIX', 'NAXIS')):
            raise _HeaderError('duplicate_required_card')
        if header['SIMPLE'] is not True:
            raise _HeaderError('invalid_simple_card')
        bitpix = header['BITPIX']
        naxis = header['NAXIS']
        if type(bitpix) is not int or bitpix not in (8, 16, 32, 64, -32, -64):
            raise _HeaderError('invalid_bitpix')
        if type(naxis) is not int or naxis < 0 or naxis > 999:
            raise _HeaderError('invalid_naxis')
        for axis in range(1, naxis + 1):
            key = 'NAXIS' + str(axis)
            if len(keys) <= axis + 2 or keys[axis + 2] != key:
                raise _HeaderError('missing_or_misplaced_axis')
            if keys.count(key) != 1:
                raise _HeaderError('duplicate_axis_card')
            size = header[key]
            if type(size) is not int or size < 0:
                raise _HeaderError('invalid_axis_size')
        selected = []
        for card in header.cards:
            if not index_only and card.keyword.upper() not in names:
                continue
            if index_only:
                item = dict(name=card.keyword, origin='raw_header',
                            comment=str(card.comment or '').strip())
                compatible = card.value is None or type(card.value) in (
                    str, bool, int)
                compatible = compatible or (
                    type(card.value) is float and math.isfinite(card.value))
                if compatible:
                    item['value'] = card.value
                else:
                    item['unsupported_type'] = type(card.value).__name__
                selected.append(item)
                continue
            value = card.value
            compatible = value is None or type(value) in (str, bool, int)
            compatible = compatible or (type(value) is float
                                          and math.isfinite(value))
            item: dict[str, Any] = dict(name=card.keyword, origin='raw_header')
            if compatible:
                item['value'] = value
            else:
                item['unsupported_type'] = type(value).__name__
            selected.append(item)
        return selected


def scan_raw(root: os.PathLike | str, card_names: list[str], max_files: int,
             max_depth: int, max_header_bytes: int,
             index_only: bool = False) -> dict:
    """Inventory selected primary-header cards from an explicit raw root.

    Depth zero scans only the root directory. FITS candidates count toward
    max_files even when unreadable. Missing cards are not evidence of
    irrelevance. No classification or filename-based fallback is inferred.
    Results are observations, not a snapshot of concurrently changing files.

    :param root: Existing directory path with no symlink or parent components.
    :param card_names: Explicit, case-insensitively unique FITS card names.
    :param max_files: Maximum number of FITS candidates to inspect, positive.
    :param max_depth: Maximum directory depth to visit, nonnegative.
    :param max_header_bytes: Maximum decompressed header size, at least 2880.
    :param index_only: Return every card name without exposing card values.
    :return: JSON-compatible records, skipped links, errors and truncations.
    :raises ValueError: If arguments are invalid.
    :raises OSError: If the root cannot be opened without following links.
    :raises NotImplementedError: If safe Linux descriptor access is absent.

    Gzip input is also capped at twice max_header_bytes plus 65536 bytes;
    headers exceeding either limit are reported as errors.
    """
    if not hasattr(os, 'O_PATH') or not os.path.isdir('/proc/self/fd'):
        raise NotImplementedError('O_PATH and /proc/self/fd are required')
    limits = (max_files, max_depth, max_header_bytes)
    if any(type(value) is not int for value in limits):
        raise ValueError('Limits must be integers')
    if max_files < 1 or max_depth < 0 or max_header_bytes < _BLOCK:
        raise ValueError('Invalid scan limits')
    if not isinstance(card_names, list):
        raise ValueError('Card names must be an explicit list')
    if type(index_only) is not bool:
        raise ValueError('Index mode must be boolean')
    if any(not isinstance(name, str) or not name.strip()
           for name in card_names):
        raise ValueError('Invalid card name')
    if index_only and card_names:
        raise ValueError('Header indexing does not accept selected cards')
    names = [name.strip().upper() for name in card_names]
    if len(set(names)) != len(names):
        raise ValueError('Duplicate card names')
    result: dict[str, Any] = dict(records=[], skipped_links=[], errors=[],
                                  truncations=[])
    root_fd = _root_fd(root)
    file_limit_reached = False

    def visit(directory: int, relative: str, depth: int) -> None:
        """Visit sorted entries using only their parent directory descriptor.

        :param directory: Open directory descriptor owned by the caller.
        :param relative: Root-relative directory path.
        :param depth: Current directory depth.
        :return: None.
        """
        nonlocal file_limit_reached
        try:
            entries = sorted(os.listdir(directory))
        except OSError:
            result['errors'].append(dict(path=relative, error='directory_read'))
            return
        for name in entries:
            if file_limit_reached:
                return
            path = relative + '/' + name if relative else name
            try:
                info = os.stat(name, dir_fd=directory, follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode):
                    result['skipped_links'].append(path)
                elif stat.S_ISDIR(info.st_mode):
                    if depth == max_depth:
                        result['truncations'].append(dict(path=path,
                                                          reason='max_depth'))
                        continue
                    flags = (os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                             | os.O_CLOEXEC)
                    child = os.open(name, flags, dir_fd=directory)
                    try:
                        opened = os.fstat(child)
                        if (opened.st_dev, opened.st_ino) != (info.st_dev,
                                                              info.st_ino):
                            raise OSError('Directory entry changed')
                        visit(child, path, depth + 1)
                    finally:
                        os.close(child)
                elif stat.S_ISREG(info.st_mode) and name.lower().endswith(
                        _SUFFIXES):
                    if len(result['records']) >= max_files:
                        result['truncations'].append(dict(path=path,
                                                          reason='max_files'))
                        file_limit_reached = True
                        return
                    record = dict(path=path, size=info.st_size,
                                  mtime_ns=info.st_mtime_ns,
                                  device=info.st_dev, inode=info.st_ino,
                                  classification=None, cards=[])
                    result['records'].append(record)
                    descriptor = _regular_fd(directory, name, info)
                    with os.fdopen(descriptor, 'rb', buffering=0) as stream:
                        actual = os.fstat(stream.fileno())
                        record['size'] = actual.st_size
                        record['mtime_ns'] = actual.st_mtime_ns
                        compressed = name.lower().endswith('.gz')
                        data = _blocks(stream, compressed, max_header_bytes)
                        if index_only:
                            cards = _header(data, names, index_only=True)
                        else:
                            cards = _header(data, names)
                        after = os.fstat(stream.fileno())
                        if (after.st_size, after.st_mtime_ns) != (
                                actual.st_size, actual.st_mtime_ns):
                            raise OSError('File changed during header read')
                        record['cards'] = cards
            except (OSError, ValueError, UnicodeError, zlib.error, Warning,
                    fits.verify.VerifyError, IndexError, KeyError) as error:
                issue = dict(path=path, error=type(error).__name__)
                if isinstance(error, _HeaderError):
                    issue['reason'] = str(error)
                result['errors'].append(issue)

    try:
        visit(root_fd, '', 0)
    finally:
        os.close(root_fd)
    return result


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================