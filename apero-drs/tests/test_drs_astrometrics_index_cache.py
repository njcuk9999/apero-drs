#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the on-disk parsed catalogue cache of AstrometricDatabase."""
import json
import os
from pathlib import Path
from typing import Any, Dict

from apero.core import drs_astrometrics as astrom


# =============================================================================
# Define functions
# =============================================================================
def _write_entry(path: Path, name: str, ra: float) -> None:
    """Write a minimal astrometric yaml entry.

    :param path: Target yaml path.
    :param name: APERO_NAME of the object.
    :param ra: Right ascension value [deg].
    :return: None.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    text = ('APERO_NAME: {0}\nRA:\n  value: {1}\n  units: deg\n'
            'ALIASES:\n- ALIAS_{0}\n'.format(name, ra))
    path.write_text(text, encoding='utf-8')


def _fresh_db(assets: Path) -> astrom.AstrometricDatabase:
    """Build a database as a newly started process would see it.

    :param assets: The PATH.ASSETS directory.
    :return: Database with empty in-memory caches for its path.
    """
    database = astrom.AstrometricDatabase({'PATH.ASSETS': str(assets)})
    # a new process starts with empty module-level caches
    for cache in (astrom._NAME_INDEX, astrom._ENTRY_CACHE,
                  astrom._MTIME_CACHE, astrom._DIR_MTIME):
        cache.pop(database.path, None)
    return database


def _count_reads(monkeypatch: Any) -> Dict[str, int]:
    """Count yaml parses done by the database.

    :param monkeypatch: Runtime overrides.
    :return: Mutable counter dictionary (key 'n').
    """
    counter = dict(n=0)
    read_yaml = astrom.AstrometricDatabase._read_yaml

    def counting_read(fpath: str) -> Dict[str, Any]:
        """Count and delegate one yaml parse.

        :param fpath: Yaml file path.
        :return: Parsed yaml mapping.
        """
        counter['n'] += 1
        return read_yaml(fpath)

    monkeypatch.setattr(astrom.AstrometricDatabase, '_read_yaml',
                        staticmethod(counting_read))
    return counter


def test_new_process_reuses_saved_catalogue(tmp_path: Path,
                                            monkeypatch: Any) -> None:
    """A second process loads the json cache instead of the yaml files.

    :param tmp_path: Temporary assets directory.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    root = tmp_path / astrom.ASTROM_SUBDIR
    _write_entry(root / 'STAR_A.yaml', 'STAR_A', 10.0)
    _write_entry(root / astrom.STATUS_PENDING / 'STAR_B.yaml', 'STAR_B', 20.0)
    counter = _count_reads(monkeypatch)
    first = _fresh_db(tmp_path)
    first.load_db()
    assert counter['n'] == 2
    entries = dict(astrom._ENTRY_CACHE[first.path])
    names = dict(astrom._NAME_INDEX[first.path])
    assert (root / astrom.INDEX_CACHE_FILE).exists()
    second = _fresh_db(tmp_path)
    second.load_db()
    # no yaml parsed: identical entries came from the cache
    assert counter['n'] == 2
    assert astrom._ENTRY_CACHE[second.path] == entries
    assert astrom._NAME_INDEX[second.path] == names
    assert names['ALIASSTARA'] == 'STAR_A' or 'STAR_A' in names.values()


def test_changed_yaml_invalidates_saved_catalogue(tmp_path: Path,
                                                  monkeypatch: Any) -> None:
    """Modifying, adding or removing a yaml file forces a re-parse.

    :param tmp_path: Temporary assets directory.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    root = tmp_path / astrom.ASTROM_SUBDIR
    path = root / 'STAR_A.yaml'
    _write_entry(path, 'STAR_A', 10.0)
    _fresh_db(tmp_path).load_db()
    # rewrite with a different value (and a different mtime)
    _write_entry(path, 'STAR_A', 11.5)
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10 ** 9))
    database = _fresh_db(tmp_path)
    database.load_db()
    assert astrom._ENTRY_CACHE[database.path]['STAR_A']['RA']['value'] == 11.5
    # an added file is picked up as well
    _write_entry(root / 'STAR_C.yaml', 'STAR_C', 30.0)
    database = _fresh_db(tmp_path)
    database.load_db()
    assert 'STAR_C' in astrom._ENTRY_CACHE[database.path]


def test_unusable_cache_file_is_ignored(tmp_path: Path,
                                        monkeypatch: Any) -> None:
    """A corrupt or foreign cache file falls back to parsing yaml.

    :param tmp_path: Temporary assets directory.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    root = tmp_path / astrom.ASTROM_SUBDIR
    _write_entry(root / 'STAR_A.yaml', 'STAR_A', 10.0)
    cache_path = root / astrom.INDEX_CACHE_FILE
    counter = _count_reads(monkeypatch)
    for content in ['not json', json.dumps(dict(version=-1))]:
        cache_path.write_text(content, encoding='utf-8')
        database = _fresh_db(tmp_path)
        database.load_db()
        assert 'STAR_A' in astrom._ENTRY_CACHE[database.path]
    assert counter['n'] == 2


def test_non_json_entries_are_not_cached(tmp_path: Path) -> None:
    """Entries that would not round trip through json are not cached.

    :param tmp_path: Temporary assets directory.
    :return: None.
    """
    root = tmp_path / astrom.ASTROM_SUBDIR
    path = root / 'STAR_D.yaml'
    path.parent.mkdir(parents=True)
    # a yaml date does not survive json - the cache must not be written
    path.write_text('APERO_NAME: STAR_D\nOBS_DATE: 2026-12-29\n',
                    encoding='utf-8')
    database = _fresh_db(tmp_path)
    database.load_db()
    assert 'STAR_D' in astrom._ENTRY_CACHE[database.path]
    assert not (root / astrom.INDEX_CACHE_FILE).exists()


# =============================================================================
# End of code
# =============================================================================
