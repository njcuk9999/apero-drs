#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO RI: on-disk state for server-to-server sync.

Layout (relative to the ARI data directory)::

    admin/server_sync/identity.yaml        this server's id and name
    admin/server_sync/peers.yaml           configured peers (no secrets)
    admin/server_sync/journal/<cat>.json   local record versions
    admin/server_sync/peers/<id>/base/<cat>.json  last agreed hashes
    admin/server_sync/peers/<id>/state.json       run state, resolutions
    admin/server_sync/history.jsonl        run history
    admin/server_sync/nonces.db            replay protection
    admin/server_sync/sync.lock            one sync at a time
    secret/server_sync/issued_tokens.json  tokens other servers use
    secret/server_sync/peer_tokens.json    tokens for talking to peers

Created on 2026-10-22

@author: cook
"""
import contextlib
import fcntl
import json
import os
import shutil
import socket
import sqlite3
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

import yaml
import psutil

from apero_ri.core import auth
from apero_ri.core import secret_store
from apero_ri.core.server_sync import crypto
from apero_ri.setup import bootstrap

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.core.server_sync.store'
# allowed scopes on an issued token
SCOPES = ('read', 'readwrite')
# allowed sync modes for a peer
MODES = ('mirror', 'copy')
# how long a nonce is remembered (must exceed the allowed clock window)
NONCE_TTL = 900.0
# maximum number of history lines returned to the UI
HISTORY_LIMIT = 500


class SyncBusy(RuntimeError):
    """Raised when another sync already holds the sync lock."""


class SyncCancelled(RuntimeError):
    """Raised at a safe checkpoint after an administrator requests stop."""


def check_cancelled(peer_id: str) -> None:
    """Reject further work for a stopped peer.

    :param peer_id: Local peer identifier.
    :return: None; raises SyncCancelled when stopped.
    """
    if (peer_dir(peer_id) / 'cancel.json').exists():
        raise SyncCancelled('Sync stopped by administrator')


def request_stop(peer_id: str, actor: str) -> dict:
    """Persist cancellation and disable automatic runs for this peer.

    :param peer_id: Local peer identifier.
    :param actor: Administrator requesting cancellation.
    :return: Updated run status.
    """
    directory = peer_dir(peer_id)
    write_json(directory / 'cancel.json', dict(actor=actor, at=now_iso()))
    update_peer(peer_id, auto_sync=False)
    path = directory / 'run.json'
    run = read_json(path, dict())
    try:
        with sync_lock():
            run.update(status='cancelled', finished_at=now_iso())
    except SyncBusy:
        run['status'] = 'cancelling'
    write_json(path, run)
    return run


def run_status(peer_id: str) -> dict:
    """Recover a running marker whose owning process has exited.

    :param peer_id: Local peer identifier.
    :return: Current run status.
    """
    path = peer_dir(peer_id) / 'run.json'
    state = read_json(path, dict())
    if state.get('status') not in ('running', 'cancelling'):
        return state
    state['progress'] = read_json(peer_dir(peer_id) / 'progress.json', dict())
    pid = state.get('pid')
    if pid:
        try:
            process = psutil.Process(pid)
            if process.create_time() == state.get('process_started'):
                return state
        except psutil.NoSuchProcess:
            pass
        except psutil.AccessDenied:
            return state
        state.update(status='interrupted', finished_at=now_iso())
        write_json(path, state)
    return state


def running_status() -> dict:
    """Return process identity for a newly running sync.

    :return: Status and process identity fields.
    """
    return dict(status='running', pid=os.getpid(),
                process_started=psutil.Process().create_time())


# =============================================================================
# Define path helpers
# =============================================================================
def now_iso() -> str:
    """
    Return the current UTC time as an ISO string.

    :return: str, ISO 8601 timestamp
    :rtype: str
    """
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def sync_dir() -> Path:
    """
    Return (and create) the admin/server_sync directory.

    :return: Path to the sync state directory
    :rtype: Path
    """
    path = Path(auth.ARI_DIR) / 'admin' / 'server_sync'
    path.mkdir(parents=True, exist_ok=True)
    return path


def secret_dir() -> Path:
    """
    Return (and create) the secret/server_sync directory (mode 0700).

    :return: Path to the secret directory
    :rtype: Path
    """
    path = Path(auth.ARI_DIR) / 'secret' / 'server_sync'
    path.mkdir(parents=True, exist_ok=True)
    secret_store.protect_path(path.parent, 0o700)
    secret_store.protect_path(path, 0o700)
    return path


def peer_dir(peer_id: str) -> Path:
    """
    Return (and create) the state directory for one peer.

    :param peer_id: str, local peer id (uuid hex)

    :return: Path to the peer state directory
    :rtype: Path
    :raises ValueError: if the peer id is not a plain hex id
    """
    # peer ids are generated by us; refuse anything that could escape
    if not peer_id or not all(c in '0123456789abcdef' for c in peer_id):
        raise ValueError('Invalid peer id')
    path = sync_dir() / 'peers' / peer_id
    path.mkdir(parents=True, exist_ok=True)
    return path


# =============================================================================
# Define file helpers
# =============================================================================
def read_json(path: Path, default: Any) -> Any:
    """
    Load a JSON file, returning a default when absent or unreadable.

    :param path: Path, file to read
    :param default: Any, value returned when the file is unusable

    :return: Any, decoded JSON
    :rtype: Any
    """
    if not path.exists():
        return default
    try:
        with open(path, 'r', encoding='utf-8') as fio:
            return json.load(fio)
    except (OSError, ValueError):
        return default


def write_atomic(path: Path, text: str, mode: Optional[int] = None) -> None:
    """
    Write text to a file atomically (temp file + rename).

    :param path: Path, destination file
    :param text: str, file contents
    :param mode: int or None, chmod applied before the rename

    :return: None
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f'.{path.name}.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fio:
            fio.write(text)
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path: Path, data: Any, mode: Optional[int] = None) -> None:
    """
    Write JSON atomically.

    :param path: Path, destination file
    :param data: Any, JSON-serialisable data
    :param mode: int or None, optional file mode

    :return: None
    """
    write_atomic(path, json.dumps(data, indent=1, default=str), mode)


@contextlib.contextmanager
def sync_lock(blocking: bool = False) -> Iterator[None]:
    """
    Hold the process-wide sync lock (one sync run per server at a time).

    :param blocking: bool, wait for the lock instead of failing

    :return: context manager
    :raises SyncBusy: if the lock is held and blocking is False
    """
    with open(sync_dir() / 'sync.lock', 'a', encoding='utf-8') as lock:
        flags = fcntl.LOCK_EX if blocking else fcntl.LOCK_EX | fcntl.LOCK_NB
        try:
            fcntl.flock(lock, flags)
        except BlockingIOError as exc:
            raise SyncBusy('Another server sync is already running') from exc
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


@contextlib.contextmanager
def journal_lock() -> Iterator[None]:
    """
    Serialise short journal/apply operations (blocking).

    Separate from sync_lock so a peer can still read our manifest or
    push records while this server runs its own sync.

    :return: context manager
    """
    with open(sync_dir() / 'journal.lock', 'a', encoding='utf-8') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


# =============================================================================
# Define identity functions
# =============================================================================
def get_identity() -> Dict[str, str]:
    """
    Return this server's sync identity, creating it on first use.

    :return: dict with server_id, server_name and created_at
    :rtype: dict
    """
    path = sync_dir() / 'identity.yaml'
    data = dict()
    if path.exists():
        with open(path, 'r', encoding='utf-8') as fio:
            data = yaml.safe_load(fio) or dict()
    if not data.get('server_id'):
        data['server_id'] = uuid.uuid4().hex
        data['server_name'] = socket.gethostname()
        data['created_at'] = now_iso()
        write_atomic(path, yaml.safe_dump(data, sort_keys=False))
    return data


def set_server_name(name: str) -> Dict[str, str]:
    """
    Update the human-readable name of this server.

    :param name: str, new display name

    :return: dict, the updated identity
    :rtype: dict
    """
    data = get_identity()
    data['server_name'] = str(name or '').strip()[:80] or data['server_name']
    write_atomic(sync_dir() / 'identity.yaml',
                 yaml.safe_dump(data, sort_keys=False))
    return data


def root_username() -> str:
    """
    Return the setup ("root") admin username that is never synced.

    :return: str, username or '' when setup state has none
    :rtype: str
    """
    state = bootstrap.load_setup_state(Path(auth.ARI_DIR))
    return str(state.get('admin_username') or '').strip()


# =============================================================================
# Define issued-token functions (tokens other servers use to reach us)
# =============================================================================
def _issued_path() -> Path:
    """Return the path to the locally issued sync-token registry."""
    return secret_dir() / 'issued_tokens.json'


def list_issued() -> List[Dict[str, Any]]:
    """
    List issued tokens without their secrets.

    :return: list of token metadata dicts
    :rtype: list
    """
    tokens = read_json(_issued_path(), dict())
    rows = []
    for key_id, info in tokens.items():
        row = {k: v for k, v in info.items() if k != 'secret'}
        row['key_id'] = key_id
        rows.append(row)
    return sorted(rows, key=lambda r: str(r.get('created_at', '')))


def issue_token(label: str, scope: str, created_by: str) -> str:
    """
    Create a token another server can use to sync with this one.

    :param label: str, free text describing the other server
    :param scope: str, 'read' (copy from us) or 'readwrite' (mirror)
    :param created_by: str, admin username

    :return: str, the full token (shown once)
    :rtype: str
    :raises ValueError: for an unknown scope
    """
    if scope not in SCOPES:
        raise ValueError(f'Scope must be one of {SCOPES}')
    key_id, secret, token = crypto.new_token()
    tokens = read_json(_issued_path(), dict())
    entry = dict()
    entry['secret'] = secret
    entry['label'] = str(label or '').strip()[:120]
    entry['scope'] = scope
    entry['created_at'] = now_iso()
    entry['created_by'] = created_by
    entry['last_used_at'] = None
    entry['last_used_by'] = None
    tokens[key_id] = entry
    write_json(_issued_path(), tokens, mode=0o600)
    return token


def revoke_issued(key_id: str) -> bool:
    """
    Revoke an issued token.

    :param key_id: str, token key id

    :return: bool, True if a token was removed
    :rtype: bool
    """
    tokens = read_json(_issued_path(), dict())
    if tokens.pop(key_id, None) is None:
        return False
    write_json(_issued_path(), tokens, mode=0o600)
    return True


def get_issued(key_id: str) -> Optional[Dict[str, Any]]:
    """
    Return an issued token entry including its secret.

    :param key_id: str, token key id

    :return: dict or None
    :rtype: dict
    """
    return read_json(_issued_path(), dict()).get(str(key_id or ''))


def touch_issued(key_id: str, server_label: str) -> None:
    """
    Record the last use of an issued token.

    :param key_id: str, token key id
    :param server_label: str, name/id of the calling server

    :return: None
    """
    tokens = read_json(_issued_path(), dict())
    if key_id not in tokens:
        return
    # only rewrite occasionally to keep request handling cheap
    last = tokens[key_id].get('last_used_ts') or 0
    if time.time() - float(last) < 60:
        return
    tokens[key_id]['last_used_at'] = now_iso()
    tokens[key_id]['last_used_ts'] = time.time()
    tokens[key_id]['last_used_by'] = str(server_label or '')[:120]
    write_json(_issued_path(), tokens, mode=0o600)


def check_nonce(key_id: str, nonce: str) -> bool:
    """
    Record a nonce, returning False if it was already used.

    :param key_id: str, token key id
    :param nonce: str, request nonce

    :return: bool, True when the nonce is fresh
    :rtype: bool
    """
    # sqlite gives cross-process uniqueness (multiple Flask workers)
    con = sqlite3.connect(str(sync_dir() / 'nonces.db'), timeout=10)
    try:
        con.execute('CREATE TABLE IF NOT EXISTS nonces (key TEXT PRIMARY KEY,'
                    ' ts REAL NOT NULL)')
        now = time.time()
        con.execute('DELETE FROM nonces WHERE ts < ?', (now - NONCE_TTL,))
        try:
            con.execute('INSERT INTO nonces (key, ts) VALUES (?, ?)',
                        (f'{key_id}:{nonce}', now))
        except sqlite3.IntegrityError:
            return False
        con.commit()
        return True
    finally:
        con.close()


# =============================================================================
# Define peer functions (servers we sync with)
# =============================================================================
def _peers_path() -> Path:
    """Return the path to the configured peer registry."""
    return sync_dir() / 'peers.yaml'


def _peer_tokens_path() -> Path:
    """Return the path to the locally stored peer-token registry."""
    return secret_dir() / 'peer_tokens.json'


def load_peers() -> Dict[str, Dict[str, Any]]:
    """
    Load configured peers (no secrets).

    :return: dict peer_id -> peer config
    :rtype: dict
    """
    path = _peers_path()
    if not path.exists():
        return dict()
    with open(path, 'r', encoding='utf-8') as fio:
        data = yaml.safe_load(fio) or dict()
    return dict(data.get('peers') or dict())


def save_peers(peers: Dict[str, Dict[str, Any]]) -> None:
    """
    Persist the peer configuration.

    :param peers: dict peer_id -> peer config

    :return: None
    """
    payload = dict(peers=peers)
    write_atomic(_peers_path(), yaml.safe_dump(payload, sort_keys=False))


def get_peer(peer_id: str) -> Optional[Dict[str, Any]]:
    """
    Return one peer config.

    :param peer_id: str, local peer id

    :return: dict or None
    :rtype: dict
    """
    return load_peers().get(str(peer_id or ''))


def update_peer(peer_id: str, **changes: Any) -> Dict[str, Any]:
    """
    Update fields on an existing peer.

    :param peer_id: str, local peer id
    :param changes: fields to set

    :return: dict, updated peer config
    :rtype: dict
    :raises KeyError: if the peer does not exist
    """
    peers = load_peers()
    if peer_id not in peers:
        raise KeyError(peer_id)
    peers[peer_id].update(changes)
    peers[peer_id]['updated_at'] = now_iso()
    save_peers(peers)
    return peers[peer_id]


def add_peer(peer: Dict[str, Any], token: str) -> Dict[str, Any]:
    """
    Add a peer and store its token secret.

    :param peer: dict, peer config (peer_id assigned here)
    :param token: str, pairing token issued by the peer

    :return: dict, stored peer config
    :rtype: dict
    """
    key_id, _ = crypto.parse_token(token)
    peers = load_peers()
    peer_id = uuid.uuid4().hex
    peer['peer_id'] = peer_id
    peer['key_id'] = key_id
    peer['created_at'] = now_iso()
    peer['updated_at'] = peer['created_at']
    peers[peer_id] = peer
    set_peer_token(peer_id, token)
    save_peers(peers)
    return peer


def set_peer_token(peer_id: str, token: str) -> None:
    """
    Store (or replace) the token used to reach a peer.

    :param peer_id: str, local peer id
    :param token: str, pairing token

    :return: None
    """
    crypto.parse_token(token)
    tokens = read_json(_peer_tokens_path(), dict())
    tokens[peer_id] = str(token).strip()
    write_json(_peer_tokens_path(), tokens, mode=0o600)


def get_peer_token(peer_id: str) -> str:
    """
    Return the stored token for a peer.

    :param peer_id: str, local peer id

    :return: str, pairing token ('' if missing)
    :rtype: str
    """
    return str(read_json(_peer_tokens_path(), dict()).get(peer_id) or '')


def delete_peer(peer_id: str) -> bool:
    """
    Remove a peer, its token and all of its sync state.

    :param peer_id: str, local peer id

    :return: bool, True if the peer existed
    :rtype: bool
    """
    peers = load_peers()
    existed = peers.pop(peer_id, None) is not None
    save_peers(peers)
    tokens = read_json(_peer_tokens_path(), dict())
    if tokens.pop(peer_id, None) is not None:
        write_json(_peer_tokens_path(), tokens, mode=0o600)
    if existed:
        shutil.rmtree(peer_dir(peer_id), ignore_errors=True)
    return existed


# =============================================================================
# Define journal / base / state functions
# =============================================================================
def load_journal(category: str) -> Dict[str, Dict[str, Any]]:
    """
    Load the local version journal for a category.

    :param category: str, category name

    :return: dict key -> {'h': hash, 'ts': float, 'd': bool}
    :rtype: dict
    """
    return read_json(sync_dir() / 'journal' / f'{category}.json', dict())


def save_journal(category: str, journal: Dict[str, Any]) -> None:
    """
    Save the local version journal for a category.

    :param category: str, category name
    :param journal: dict, the journal

    :return: None
    """
    write_json(sync_dir() / 'journal' / f'{category}.json', journal)


def load_base(peer_id: str, category: str) -> Dict[str, str]:
    """
    Load the last agreed hashes for a peer/category.

    :param peer_id: str, local peer id
    :param category: str, category name

    :return: dict key -> hash
    :rtype: dict
    """
    return read_json(peer_dir(peer_id) / 'base' / f'{category}.json', dict())


def save_base(peer_id: str, category: str, base: Dict[str, str]) -> None:
    """
    Save the last agreed hashes for a peer/category.

    :param peer_id: str, local peer id
    :param category: str, category name
    :param base: dict key -> hash

    :return: None
    """
    write_json(peer_dir(peer_id) / 'base' / f'{category}.json', base)


def load_state(peer_id: str) -> Dict[str, Any]:
    """
    Load run state for a peer (resolutions, last plan, notified keys).

    :param peer_id: str, local peer id

    :return: dict, peer run state
    :rtype: dict
    """
    state = read_json(peer_dir(peer_id) / 'state.json', dict())
    state.setdefault('resolutions', dict())
    state.setdefault('notified', [])
    return state


def save_state(peer_id: str, state: Dict[str, Any]) -> None:
    """
    Save run state for a peer.

    :param peer_id: str, local peer id
    :param state: dict, peer run state

    :return: None
    """
    write_json(peer_dir(peer_id) / 'state.json', state)


def append_history(entry: Dict[str, Any]) -> None:
    """
    Append one line to the sync history log.

    :param entry: dict, JSON-serialisable history entry

    :return: None
    """
    entry = dict(entry)
    entry.setdefault('at', now_iso())
    with open(sync_dir() / 'history.jsonl', 'a', encoding='utf-8') as fio:
        fio.write(json.dumps(entry, default=str) + '\n')


def read_history(peer_id: Optional[str] = None,
                 limit: int = 100) -> List[Dict[str, Any]]:
    """
    Read the most recent history entries (newest first).

    :param peer_id: str or None, filter on one peer
    :param limit: int, maximum number of entries

    :return: list of history dicts
    :rtype: list
    """
    path = sync_dir() / 'history.jsonl'
    if not path.exists():
        return []
    rows = []
    with open(path, 'r', encoding='utf-8') as fio:
        lines = fio.readlines()
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if peer_id and row.get('peer_id') != peer_id:
            continue
        rows.append(row)
        if len(rows) >= min(int(limit), HISTORY_LIMIT):
            break
    return rows


# =============================================================================
# End of code
# =============================================================================
