#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for pending database files written by db_send and read by db_push."""
import fnmatch
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from apero.core import drs_database

PID = 'PID-00017983225513967020-J2LI'
GROUP = 'APEROG-TEST_apero_processing_group'


# =============================================================================
# Define functions
# =============================================================================
def _params(other: Path) -> Dict[str, Any]:
    """Build the minimal parameters used by db_send and db_push.

    :param other: The PATH.OTHER directory.
    :return: Parameter dictionary.
    """
    return {'PATH.OTHER': str(other), 'DB.PENDING_PATH': 'db_pending',
            'PID': PID, 'DRS.GROUP': GROUP}


def _log_entry(level: int, ended: int) -> Dict[str, Any]:
    """Build a log row snapshot.

    :param level: The LEVEL of the row.
    :param ended: The ENDED flag of the snapshot.
    :return: Log entry dictionary.
    """
    return {'PID': PID, 'LEVEL': level, 'SUBLEVEL': 0, 'ENDED': ended}


def _pending(other: Path) -> List[Path]:
    """List all files in the pending group directory.

    :param other: The PATH.OTHER directory.
    :return: Sorted list of pending paths (including temporary files).
    """
    return sorted((other / 'db_pending' / GROUP).iterdir())


class _FakeDatabase:
    """Record rows pushed to a table."""

    def __init__(self, calls: List[Tuple[str, str, List[dict]]],
                 hook: Any) -> None:
        """Store the shared call list.

        :param calls: List receiving (table, mode, rows) tuples.
        :param hook: Callable run after each push (or None).
        """
        self.calls = calls
        self.hook = hook
        self.tablename = None

    def add_rows(self, insert_dicts: List[dict]) -> None:
        """Record added rows.

        :param insert_dicts: Rows to add.
        :return: None.
        """
        self.calls.append((self.tablename, 'ADD', list(insert_dicts)))
        if self.hook is not None:
            self.hook()

    def set_rows(self, update_dicts: List[dict]) -> None:
        """Record updated rows.

        :param update_dicts: Rows to update.
        :return: None.
        """
        self.calls.append((self.tablename, 'SET', list(update_dicts)))


@pytest.fixture
def fake_db(monkeypatch: pytest.MonkeyPatch) -> Dict[str, Any]:
    """Replace logging, table lookup and the database manager.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: Dictionary with the call list and an optional push hook.
    """
    state: Dict[str, Any] = {'calls': [], 'hook': None}

    class _FakeManager:
        """Database manager handing out a recording database."""

        def __init__(self, params: Dict[str, Any]) -> None:
            """Create the manager.

            :param params: Parameter dictionary (unused).
            """
            _ = params
            self.name = None
            self.kind = None
            self.database = None

        def database_settings(self, kind: str) -> None:
            """Remember the table kind.

            :param kind: The table kind.
            :return: None.
            """
            self.kind = kind

        def load_db(self) -> None:
            """Attach the recording database.

            :return: None.
            """
            self.database = _FakeDatabase(state['calls'], state['hook'])
            self.database.tablename = self.kind

    monkeypatch.setattr(drs_database, 'WLOG', lambda *a, **k: None)
    monkeypatch.setattr(drs_database, 'textentry', lambda *a, **k: '')
    monkeypatch.setattr(drs_database.drs_db, 'get_table_kind',
                        lambda name, *a, **k: name.lower())
    monkeypatch.setattr(drs_database, 'DatabaseManager', _FakeManager)
    return state


def test_log_row_snapshots_share_one_file(tmp_path: Path,
                                          fake_db: Dict[str, Any]) -> None:
    """Re-sent log rows replace their file, other entries add files."""
    params = _params(tmp_path)
    for ended in (0, 0, 1):
        drs_database.db_send(params, 'LOG', 'PP', _log_entry(1, ended))
    for num in range(3):
        drs_database.db_send(params, 'FINDEX', 'PP', {'FILENAME': num})
    files = _pending(tmp_path)
    # one log row file and three index files, no temporary files left
    assert len(files) == 4
    pattern = '{0}_PP_UID*.yaml'.format(PID)
    assert all(fnmatch.fnmatch(path.name, pattern) for path in files)
    log_files = [path for path in files if '-log-' in path.name]
    assert len(log_files) == 1
    assert 'ENDED: 1' in log_files[0].read_text()


def test_log_levels_and_odd_pids_get_separate_safe_files(
        tmp_path: Path, fake_db: Dict[str, Any]) -> None:
    """Each PID/LEVEL/SUBLEVEL gets its own file with a safe name."""
    params = _params(tmp_path)
    drs_database.db_send(params, 'LOG', 'PP', _log_entry(0, 0))
    drs_database.db_send(params, 'LOG', 'PP', _log_entry(1, 0))
    odd = {'PID': 'a/b_c d', 'LEVEL': 1, 'SUBLEVEL': 2}
    drs_database.db_send(params, 'LOG', 'PP', odd)
    names = [path.name for path in _pending(tmp_path)]
    assert len(names) == 3
    # the row key never adds another '_' separator or a path separator
    assert all(name.count('_') == 2 for name in names)


def test_push_sends_newest_rows_and_removes_files(
        tmp_path: Path, fake_db: Dict[str, Any]) -> None:
    """db_push pushes the latest snapshot and empties the directory."""
    params = _params(tmp_path)
    drs_database.db_send(params, 'LOG', 'PP', _log_entry(1, 0))
    drs_database.db_send(params, 'LOG', 'PP', _log_entry(1, 1))
    drs_database.db_send(params, 'FINDEX', 'PP', {'FILENAME': 'a'})
    drs_database.db_push(params)
    pushed = {table: rows for table, _mode, rows in fake_db['calls']}
    assert pushed['log'] == [_log_entry(1, 1)]
    assert pushed['findex'] == [{'FILENAME': 'a'}]
    pend_dir = tmp_path / 'db_pending' / GROUP
    assert not pend_dir.exists() or not list(pend_dir.iterdir())


def test_file_replaced_during_push_is_kept(tmp_path: Path,
                                           fake_db: Dict[str, Any]) -> None:
    """A snapshot rewritten mid-push survives for the next push."""
    params = _params(tmp_path)
    drs_database.db_send(params, 'LOG', 'PP', _log_entry(1, 0))

    def _rewrite() -> None:
        """Write a newer snapshot while the push is running.

        :return: None.
        """
        fake_db['hook'] = None
        drs_database.db_send(params, 'LOG', 'PP', _log_entry(1, 1))

    fake_db['hook'] = _rewrite
    drs_database.db_push(params)
    files = _pending(tmp_path)
    assert len(files) == 1
    assert 'ENDED: 1' in files[0].read_text()
    # the next push sends the newer snapshot and removes it
    drs_database.db_push(params)
    assert fake_db['calls'][-1] == ('log', 'ADD', [_log_entry(1, 1)])
    pend_dir = tmp_path / 'db_pending' / GROUP
    assert not pend_dir.exists() or not list(pend_dir.iterdir())


def test_failed_write_leaves_no_temporary_file(
        tmp_path: Path, fake_db: Dict[str, Any],
        monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed rename removes the temporary file and keeps the old file."""
    params = _params(tmp_path)
    drs_database.db_send(params, 'LOG', 'PP', _log_entry(1, 0))

    def _fail(src: str, dst: str) -> None:
        """Simulate a failed rename.

        :param src: Source path.
        :param dst: Destination path.
        :return: None.
        """
        _ = src, dst
        raise OSError('rename failed')

    monkeypatch.setattr(drs_database.os, 'replace', _fail)
    with pytest.raises(OSError):
        drs_database.db_send(params, 'LOG', 'PP', _log_entry(1, 1))
    files = _pending(tmp_path)
    assert len(files) == 1
    assert 'ENDED: 0' in files[0].read_text()
