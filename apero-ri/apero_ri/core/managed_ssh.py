#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Server-local credentials and portable, isolated ARI SSH connections."""
from __future__ import annotations

import json
import glob
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess
import tempfile
import threading
from datetime import datetime, timezone

from apero_ri.core import secret_store

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.core.managed_ssh'
_LOCK = threading.RLock()
_TEST_LOCK = threading.Lock()
_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
_HOST = re.compile(r'^[A-Za-z0-9][A-Za-z0-9.:-]{0,252}$')
_USER = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}$')
FIELDS = ('name', 'hostname', 'user', 'port', 'jump', 'multiplex')

# =============================================================================
# Define functions
# =============================================================================
def directory() -> Path:
    """Return the protected local SSH directory."""
    path = secret_store.get_secret_path('managed_ssh')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.chmod(0o700)
    return path


def config_path() -> Path:
    """Return ARI's isolated OpenSSH configuration path."""
    return directory() / 'config'


def _write(path: Path, content: str) -> None:
    """Atomically write protected content to path.

    :param path: Destination file.
    :param content: Complete replacement text.
    :return: None.
    """
    temporary = path.with_suffix(path.suffix + '.tmp')
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
                         0o600)
    with os.fdopen(descriptor, 'w') as stream:
        stream.write(content)
    temporary.chmod(0o600)
    temporary.replace(path)


def load() -> dict:
    """Return portable definitions and local credential bindings."""
    path = directory() / 'connections.json'
    if not path.exists():
        return dict(connections=dict(), bindings=dict())
    return json.loads(path.read_text(encoding='utf-8'))


def validate(records: dict) -> dict:
    """Validate and whitelist portable definitions, including jump cycles.

    :param records: Mapping of connection identifiers to settings.
    :return: Validated definitions without machine-local or secret fields.
    :raises ValueError: Invalid settings or missing/cyclic jump hosts.
    """
    if not isinstance(records, dict):
        raise ValueError('ssh_invalid_request')
    clean = dict()
    for name, record in records.items():
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            raise ValueError('ssh_invalid_name')
        if not isinstance(record, dict):
            raise ValueError('ssh_invalid_request')
        hostname = str(record.get('hostname', ''))
        user = str(record.get('user', ''))
        if not _HOST.fullmatch(hostname) or not _USER.fullmatch(user):
            raise ValueError('ssh_invalid_destination')
        port = int(record.get('port', 22))
        if not 1 <= port <= 65535:
            raise ValueError('ssh_invalid_port')
        clean[name] = dict(name=name, hostname=hostname, user=user,
                           port=port, jump=str(record.get('jump') or ''),
                           multiplex=bool(record.get('multiplex', False)))
    for name in clean:
        visited = set()
        current = name
        while current:
            if current in visited or current not in clean:
                raise ValueError('ssh_invalid_jump')
            visited.add(current)
            current = clean[current]['jump']
    return clean


def save(records: dict) -> None:
    """Save portable records while preserving this server's bindings.

    :param records: Complete portable connection mapping.
    :return: None.
    """
    with _LOCK:
        cfg = load()
        clean = validate(records)
        if cfg['connections'] != clean:
            cfg['bindings'] = dict()
        cfg['connections'] = clean
        _write(directory() / 'connections.json', json.dumps(cfg, indent=2))
        render()


def alias(name: str) -> str:
    """Return a validated ARI-owned alias for name.

    :param name: Portable connection identifier.
    :return: Namespaced SSH alias.
    """
    if not _NAME.fullmatch(name):
        raise ValueError('ssh_invalid_name')
    return 'ari-' + name


def key_path(name: str) -> Path:
    """Return the local private-key path for name.

    :param name: Portable connection identifier.
    :return: Private key path, never included in synced definitions.
    """
    alias(name)
    return directory() / (name + '.key')


def render() -> Path:
    """Render isolated config without reading or changing ~/.ssh/config.

    :return: Generated config path.
    """
    with _LOCK:
        cfg = load()
        records = validate(cfg['connections'])
        lines = []
        for name, record in sorted(records.items()):
            lines.extend([f'Host {alias(name)}',
                          f'    HostName {record["hostname"]}',
                          f'    User {record["user"]}',
                          f'    Port {record["port"]}',
                          f'    IdentityFile "{key_path(name)}"',
                          '    IdentitiesOnly yes'])
            if record['jump']:
                jump = alias(record['jump'])
                proxy = ['ssh', '-F', str(config_path()),
                         '-o', 'BatchMode=yes', '-W', '[%h]:%p',
                         jump]
                lines.append('    ProxyCommand ' + shlex.join(proxy))
            if record['multiplex']:
                socket = directory() / (name + '.sock')
                lines.extend(['    ControlMaster auto',
                              f'    ControlPath "{socket}"',
                              '    ControlPersist 12h'])
            lines.append('')
        lines.extend(['Host *', '    StrictHostKeyChecking yes',
                      f'    UserKnownHostsFile "{directory() / "known_hosts"}"',
                      '    GlobalKnownHostsFile /dev/null',
                      '    ForwardAgent no', '    ConnectTimeout 10',
                      '    ServerAliveInterval 15',
                      '    ServerAliveCountMax 3', ''])
        _write(config_path(), '\n'.join(lines))
        return config_path()


def command(name: str, batch: bool = True) -> list[str]:
    """Build an isolated SSH invocation for a defined connection.

    :param name: Portable connection identifier.
    :param batch: Whether to prohibit authentication prompts.
    :return: Argument vector without shell evaluation.
    """
    if name not in load()['connections']:
        raise ValueError('ssh_connection_required')
    return ['ssh', '-F', str(render()), '-o',
            'BatchMode=' + ('yes' if batch else 'no'), alias(name)]


def legacy_aliases(config: Path | None = None) -> list[str]:
    """List concrete importable aliases without executing SSH configuration.

    :param config: Optional config path for isolated inspection and tests.
    :return: Sorted unique aliases from config files and Include patterns.
    """
    names = set()
    visited = set()

    def read_config(path: Path, root: Path) -> None:
        """Read path and included files relative to the SSH config root.

        :param path: Configuration file to inspect.
        :param root: OpenSSH root for relative Include paths.
        :return: None. Updates the local alias and visited-file sets.
        """
        resolved = path.expanduser().resolve()
        if resolved in visited or len(visited) >= 256:
            return
        visited.add(resolved)
        try:
            lines = resolved.read_text(encoding='utf-8').splitlines()
        except (OSError, UnicodeError):
            return
        for line in lines:
            try:
                tokens = shlex.split(line, comments=True)
            except ValueError:
                continue
            if not tokens:
                continue
            key, separator, initial = tokens[0].partition('=')
            values = ([initial] if separator and initial else []) + tokens[1:]
            if values and values[0] == '=':
                values = values[1:]
            if key.lower() == 'host':
                names.update(value for value in values
                             if _NAME.fullmatch(value))
            elif key.lower() == 'include':
                for value in values:
                    pattern = Path(value).expanduser()
                    if not pattern.is_absolute():
                        pattern = root / pattern
                    for filename in sorted(glob.glob(str(pattern))):
                        read_config(Path(filename), root)

    if config is not None:
        read_config(config, config.parent)
    else:
        home = Path.home() / '.ssh'
        read_config(home / 'config', home)
        read_config(Path('/etc/ssh/ssh_config'), Path('/etc/ssh'))
    return sorted(names)


def inspect_alias(host: str) -> dict:
    """Preview an existing local SSH alias without changing its settings.

    :param host: Alias explicitly selected by the administrator.
    :return: Resolved destination, jump alias and candidate identity paths.
    :raises ValueError: Invalid alias or unsupported proxy configuration.
    """
    if not _NAME.fullmatch(host):
        raise ValueError('ssh_invalid_name')
    result = subprocess.run(['ssh', '-G', host], capture_output=True,
                            text=True, timeout=10)
    if result.returncode:
        raise ValueError('ssh_migration_failed')
    fields = dict()
    identities = []
    for line in result.stdout.splitlines():
        key, _, value = line.partition(' ')
        if key == 'identityfile':
            identities.append(value)
        else:
            fields[key] = value
    identities = _mount_identities(host) + identities
    jump = fields.get('proxyjump', '')
    if jump == 'none':
        jump = ''
    proxy = fields.get('proxycommand', 'none')
    manual = proxy not in ('', 'none')
    manual = manual or bool(jump and not _NAME.fullmatch(jump))
    record = dict(hostname=fields.get('hostname', ''),
                  user=fields.get('user', ''), port=fields.get('port', 22),
                  jump=jump, multiplex=fields.get('controlmaster') != 'false')
    status = []
    for identity in identities:
        path = Path(identity).expanduser()
        readable = False
        if path.is_file():
            check = subprocess.run(['ssh-keygen', '-y', '-P', '', '-f',
                                    str(path)], capture_output=True,
                                   text=True, timeout=10)
            readable = check.returncode == 0
        status.append(dict(path=identity, valid=readable))
    return dict(record=record, identities=identities,
                manual_proxy=manual, source_alias=host, keys=status,
                known_hosts=shlex.split(fields.get('userknownhostsfile',
                                                   '~/.ssh/known_hosts')))


def _mount_identities(host: str) -> list[str]:
    """Find explicit legacy mount key overrides without changing any files.

    :param host: Legacy SSH host alias.
    :return: Existing ARI key paths in mount selection order.
    """
    import yaml

    root = secret_store.get_ari_dir()
    candidates = [root / 'admin' / 'sshfs' / 'sshfs.yaml',
                  root / 'admin' / 'sshfs.yaml']
    config = next((path for path in candidates if path.is_file()), None)
    if config is None:
        return []
    data = yaml.safe_load(config.read_text()) or dict()
    identities = []
    for mount in data.get('mounts', []):
        key = str(mount.get('ssh_key') or '')
        if mount.get('ssh_config_host') != host or not _NAME.fullmatch(key):
            continue
        for folder in ('secret', 'admin'):
            path = root / folder / 'ssh_keys' / (key + '.key')
            if path.is_file():
                identities.append(str(path))
    return identities


def migration_preview(host: str) -> dict:
    """Preview the complete existing route and key validation results.

    :param host: Alias explicitly selected by the administrator.
    :return: Machine previews in jump-first order and unsupported-route flag.
    """
    inspected = dict()
    current = host
    while current:
        if current in inspected:
            raise ValueError('ssh_invalid_jump')
        info = inspect_alias(current)
        inspected[current] = info
        if info['manual_proxy']:
            break
        current = info['record']['jump']
    return dict(machines=list(reversed(list(inspected.values()))),
                manual_proxy=any(row['manual_proxy']
                                 for row in inspected.values()))


def ssh_prefix(host: str) -> list[str]:
    """Resolve host to isolated SSH options when it is a managed alias.

    :param host: Stored SSH host selector.
    :return: SSH executable and applicable config options.
    """
    if str(host).startswith('ari-'):
        command(str(host)[4:])
        return ['ssh', '-F', str(config_path())]
    return ['ssh']


def public_key(name: str) -> str:
    """Validate a local key without prompts and return its public half.

    :param name: Machine identifier.
    :return: Public key.
    :raises ValueError: Missing, encrypted, or unreadable local key.
    """
    result = subprocess.run(['ssh-keygen', '-y', '-P', '', '-f',
                             str(key_path(name))], capture_output=True,
                            text=True, timeout=10)
    if result.returncode:
        raise ValueError('ssh_key_unreadable')
    return result.stdout.strip()


def import_key(name: str, content: str) -> None:
    """Validate and install private content without returning or logging it.

    :param name: Existing machine identifier.
    :param content: Private key from an authenticated secure channel.
    :return: None.
    """
    command(name)
    if len(content) > 65536:
        raise ValueError('ssh_key_unreadable')
    with _LOCK:
        descriptor, filename = tempfile.mkstemp(dir=directory())
        temporary = Path(filename)
        try:
            with os.fdopen(descriptor, 'w') as stream:
                stream.write(content.replace('\r\n', '\n').strip() + '\n')
            result = subprocess.run(['ssh-keygen', '-y', '-P', '', '-f',
                                     filename], capture_output=True,
                                    text=True, timeout=10)
            if result.returncode:
                raise ValueError('ssh_key_unreadable')
            temporary.replace(key_path(name))
            public_path = key_path(name).with_suffix('.key.pub')
            _write(public_path, result.stdout.strip() + '\n')
        finally:
            temporary.unlink(missing_ok=True)
        cfg = load()
        cfg['bindings'] = dict()
        _write(directory() / 'connections.json', json.dumps(cfg, indent=2))


def _server_key_file(filename: str) -> Path:
    """Resolve an existing private-key candidate in owned SSH directories.

    :param filename: Server-local absolute path or home-relative path.
    :return: Validated regular file path, without reading its contents.
    :raises ValueError: Path escapes the allowed SSH directories or is unsafe.
    """
    path = Path(filename).expanduser().resolve()
    root = secret_store.get_ari_dir()
    allowed = [Path.home() / '.ssh', root / 'secret' / 'ssh_keys',
               root / 'admin' / 'ssh_keys', directory()]
    if not any(path.is_relative_to(folder.resolve()) for folder in allowed):
        raise ValueError('ssh_server_key_invalid')
    if not path.is_file() or path.is_symlink():
        raise ValueError('ssh_server_key_invalid')
    stat = path.stat()
    if stat.st_uid != os.geteuid() or stat.st_size > 65536:
        raise ValueError('ssh_server_key_invalid')
    return path


def server_keys() -> list[dict]:
    """List local private-key candidates without returning private contents.

    :return: Existing server-local key paths for explicit selection.
    """
    root = secret_store.get_ari_dir()
    folders = [Path.home() / '.ssh', root / 'secret' / 'ssh_keys',
               root / 'admin' / 'ssh_keys', directory()]
    rows = dict()
    for folder in folders:
        if not folder.is_dir():
            continue
        for candidate in sorted(folder.iterdir())[:256]:
            try:
                path = _server_key_file(str(candidate))
                with path.open('rb') as stream:
                    header = stream.read(80)
                if b'PRIVATE KEY-----' in header:
                    rows[str(path)] = dict(path=str(path))
            except (OSError, ValueError):
                continue
    return [rows[path] for path in sorted(rows)]


def import_server_key(name: str, filename: str) -> None:
    """Validate and copy an existing server key without changing the source.

    :param name: Managed machine identifier.
    :param filename: Existing private-key path on the ARI server.
    :return: None. Private content never enters an API response.
    """
    path = _server_key_file(filename)
    import_key(name, path.read_text(encoding='utf-8'))


def generate_key(name: str) -> str:
    """Generate an unattended local key without overwriting existing keys.

    :param name: Existing machine identifier.
    :return: Public key to authorize remotely.
    """
    command(name)
    with _LOCK:
        if key_path(name).exists():
            raise ValueError('ssh_key_exists')
        comment = 'ari-' + socket.gethostname() + '-' + name
        result = subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519',
                                 '-N', '', '-C', comment, '-f',
                                 str(key_path(name))], capture_output=True,
                                text=True, timeout=15)
        if result.returncode:
            raise ValueError('ssh_key_unreadable')
        return public_key(name)


def setup_details(name: str) -> dict:
    """Return local readiness and public-only remote instructions.

    :param name: Machine identifier.
    :return: Machine state and explicitly scoped setup commands.
    """
    cfg = load()
    output = dict(cfg['connections'][name])
    output['alias'] = alias(name)
    output['server'] = socket.gethostname()
    output['local_user'] = directory().owner()
    output['key_path'] = str(key_path(name))
    output['key_exists'] = key_path(name).exists()
    try:
        public = public_key(name)
        output['key_valid'] = True
    except ValueError:
        public = ''
        output['key_valid'] = False
    output['public_key'] = public
    output['last_test'] = cfg['bindings'].get(name)
    output['local_test'] = shlex.join(command(name) + ['true'])
    output['remote_account'] = output['user'] + '@' + output['hostname']
    output['remote_commands'] = ''
    output['manual_commands'] = dict()
    ssh = command(name, batch=False)
    trust_command = ssh[:-1] + ['-o', 'StrictHostKeyChecking=ask',
                                ssh[-1], 'true']
    output['manual_commands']['trust'] = shlex.join(trust_command)
    public_file = key_path(name).with_suffix('.key.pub')
    authorize_command = [
        'ssh-copy-id', '-i', str(public_file), '-F', str(render()),
        '-o', 'StrictHostKeyChecking=yes', alias(name),
    ]
    output['manual_commands']['authorize'] = shlex.join(authorize_command)
    output['manual_commands']['test'] = output['local_test']
    if output['multiplex']:
        master_command = ssh[:-1] + ['-fN', ssh[-1]]
        output['manual_commands']['master'] = shlex.join(master_command)
    if public:
        quoted = shlex.quote(public)
        output['remote_commands'] = (
            'umask 077\nmkdir -p ~/.ssh\nchmod 700 ~/.ssh\n'
            'touch ~/.ssh/authorized_keys\n'
            f'grep -qxF {quoted} ~/.ssh/authorized_keys || '
            f'printf "%s\\n" {quoted} >> ~/.ssh/authorized_keys\n'
            'chmod 600 ~/.ssh/authorized_keys'
        )
    return output


def session_command(name: str, action: str) -> list[str]:
    """Build a fixed interactive action instead of arbitrary shell input.

    :param name: Machine identifier.
    :param action: trust, authorize, or master.
    :return: Local argument vector.
    """
    ssh = command(name, batch=False)
    if action == 'trust':
        return ssh[:-1] + ['-o', 'StrictHostKeyChecking=ask',
                           ssh[-1], 'true']
    if action == 'master':
        if not load()['connections'][name]['multiplex']:
            raise ValueError('ssh_master_required')
        return ssh[:-1] + ['-fN', ssh[-1]]
    if action == 'authorize':
        pubfile = key_path(name).with_suffix('.key.pub')
        _write(pubfile, public_key(name) + '\n')
        return ['ssh-copy-id', '-i', str(pubfile), '-F', str(render()),
                '-o', 'StrictHostKeyChecking=yes', alias(name)]
    raise ValueError('ssh_invalid_action')


def test_machine(name: str) -> dict:
    """Run one bounded diagnostic at a time to avoid login storms.

    :param name: Machine identifier.
    :return: Server-local staged diagnostics.
    """
    if not _TEST_LOCK.acquire(blocking=False):
        raise ValueError('ssh_test_busy')
    try:
        return _test_machine(name)
    finally:
        _TEST_LOCK.release()


def _diagnostic_output(*parts: str | bytes | None) -> str:
    """Normalize bounded subprocess output, including timeout byte streams.

    :param parts: Captured stdout and stderr fragments.
    :return: Up to 64 KiB of readable diagnostic output.
    """
    output = []
    for part in parts:
        if isinstance(part, bytes):
            output.append(part.decode('utf-8', errors='replace'))
        elif part:
            output.append(part)
    return '\n'.join(output)[-65536:]


def _test_machine(name: str) -> dict:
    """Check jump-chain keys, SSH authentication and SFTP without prompts.

    :param name: Machine identifier.
    :return: Timestamped server-local diagnostic results, never synced.
    """
    command(name)
    steps = []
    chain = []
    records = load()['connections']
    current = name
    while current:
        chain.insert(0, current)
        current = records[current]['jump']
    for machine in chain:
        try:
            public_key(machine)
        except ValueError:
            steps.append(dict(machine=machine, stage='key', ok=False,
                              output='ssh_key_unreadable'))
            break
        steps.append(dict(machine=machine, stage='key', ok=True, output=''))
        try:
            ssh = command(machine)
            test_command = ssh[:-1] + ['-vvv', ssh[-1], 'true']
            result = subprocess.run(test_command,
                                    capture_output=True, text=True, timeout=25)
            output = _diagnostic_output(result.stderr, result.stdout)
            stage = 'authentication'
            if 'IDENTIFICATION HAS CHANGED' in output:
                stage = 'host_changed'
            elif 'Host key verification failed' in output:
                stage = 'host_trust'
            elif 'Could not resolve hostname' in output:
                stage = 'dns'
            elif 'Connection timed out' in output:
                stage = 'network'
            steps.append(dict(machine=machine, stage=stage,
                              ok=result.returncode == 0, output=output,
                              command=shlex.join(test_command),
                              returncode=result.returncode))
            if result.returncode:
                break
            if machine != name:
                continue
            sftp = ['sftp', '-vvv', '-F', str(config_path()),
                    '-o', 'BatchMode=yes',
                    '-b', '-', alias(machine)]
            test_command = sftp
            result = subprocess.run(sftp, input='pwd\nquit\n',
                                    capture_output=True, text=True, timeout=25)
            steps.append(dict(machine=machine, stage='sftp',
                              ok=result.returncode == 0,
                              command=shlex.join(sftp),
                              returncode=result.returncode,
                              output=_diagnostic_output(result.stderr,
                                                        result.stdout)))
        except subprocess.TimeoutExpired as error:
            steps.append(dict(machine=machine, stage='network', ok=False,
                              command=shlex.join(test_command),
                              timed_out=True,
                              output=_diagnostic_output('ssh_timeout',
                                                        error.stderr,
                                                        error.stdout)))
            break
    result = dict(ok=bool(steps) and all(step['ok'] for step in steps),
                  steps=steps, server=socket.gethostname(),
                  timestamp=datetime.now(timezone.utc).isoformat())
    with _LOCK:
        cfg = load()
        if cfg['connections'] == records:
            cfg['bindings'][name] = result
            _write(directory() / 'connections.json', json.dumps(cfg, indent=2))
    return result


def record_test_failure(name: str, reference: str, output: str) -> dict:
    """Persist an unexpected worker exception as a readable test result.

    :param name: Machine being tested.
    :param reference: Server-log correlation identifier.
    :param output: Sanitized traceback or backend failure detail.
    :return: Persisted local diagnostic result.
    """
    result = dict(ok=False, server=socket.gethostname(), reference=reference,
                  timestamp=datetime.now(timezone.utc).isoformat(),
                  steps=[dict(machine=name, stage='internal', ok=False,
                              output=_diagnostic_output(output))])
    with _LOCK:
        cfg = load()
        if name in cfg['connections']:
            cfg['bindings'][name] = result
            _write(directory() / 'connections.json', json.dumps(cfg, indent=2))
    return result


def migrate(host: str, copy_key: bool = False) -> dict:
    """Import an alias and jump chain without changing user config.

    :param host: Legacy alias, also the new portable machine name.
    :param copy_key: Explicit approval to copy readable local private keys.
    :return: Imported machine names and local status.
    """
    with _LOCK:
        records = load()['connections']
        inspected = dict()

        def visit(name: str) -> None:
            """Resolve name and its jump dependency without cycles."""
            if name in records:
                return
            if name in inspected:
                raise ValueError('ssh_invalid_jump')
            info = inspect_alias(name)
            if info['manual_proxy']:
                raise ValueError('ssh_migration_proxy')
            inspected[name] = info
            if info['record']['jump']:
                visit(info['record']['jump'])
            records[name] = info['record']

        visit(host)
        save(records)
        for name, info in inspected.items():
            if not copy_key or key_path(name).exists():
                continue
            for identity in info['identities']:
                path = Path(identity).expanduser()
                if path.is_file() and path.stat().st_size <= 65536:
                    try:
                        import_key(name, path.read_text())
                        break
                    except (ValueError, UnicodeError):
                        continue
        return dict(machines=list(inspected), machine=setup_details(host))


def inventory() -> list[dict]:
    """List existing SSH consumers without exposing database credentials.

    :return: Consumer kind, name and current host/key selectors.
    """
    from apero_ri.core import apero_queues, auth, sshfs_backend

    rows = []
    for mount in sshfs_backend.load_sshfs_config()['mounts']:
        rows.append(dict(kind='mount', name=mount['name'],
                         host=mount.get('ssh_config_host', ''),
                         hostname=mount.get('remote_host', ''),
                         user=mount.get('remote_user', ''),
                         key=mount.get('ssh_key', '')))
    tunnels = auth.load_db_tunnels().get('tunnels', dict())
    for kind, records in [('database', tunnels),
                          ('queue', apero_queues.load_queues())]:
        for name, record in records.items():
            rows.append(dict(kind=kind, name=name,
                             host=record.get('ssh_config_host', '')))
    return rows


def reuse_local_trust(name: str) -> None:
    """Copy only explicitly approved local host-key entries during migration.

    :param name: Imported machine and original SSH alias identifier.
    :return: None. Never changes the original known-hosts files.
    """
    info = inspect_alias(name)
    record = info['record']
    hostname = record['hostname']
    port = int(record['port'])
    target = hostname if port == 22 else f'[{hostname}]:{port}'
    destination = directory() / 'known_hosts'
    with _LOCK:
        existing = destination.read_text() if destination.exists() else ''
        lines = existing.splitlines()
        for filename in info.get('known_hosts', []):
            path = Path(filename).expanduser()
            if not path.is_file():
                continue
            result = subprocess.run(['ssh-keygen', '-F', target, '-f',
                                     str(path)], capture_output=True,
                                    text=True, timeout=10)
            for line in result.stdout.splitlines():
                if line and not line.startswith('#') and line not in lines:
                    lines.append(line)
        _write(destination, '\n'.join(lines) + '\n')


def link_consumer(kind: str, consumer: str, name: str) -> None:
    """Link an existing consumer without restarting live mounts or tunnels.

    :param kind: mount, database, or queue.
    :param consumer: Existing definition name.
    :param name: Imported or newly configured machine name.
    :return: None.
    """
    from apero_ri.core import apero_queues, auth, sshfs_backend

    command(name)
    host = alias(name)
    if kind == 'mount':
        cfg = sshfs_backend.load_sshfs_config()
        record = next(row for row in cfg['mounts']
                      if row['name'] == consumer)
        record.update(ssh_config_host=host, connection_mode='ssh_config_host',
                      network_mode='standard', ssh_key='')
        result = sshfs_backend.save_sshfs_config(cfg)
        if not result['ok']:
            raise ValueError('ssh_operation_failed')
    elif kind == 'database':
        cfg = auth.load_db_tunnels()
        cfg['tunnels'][consumer]['ssh_config_host'] = host
        auth.save_db_tunnels(cfg)
    elif kind == 'queue':
        records = apero_queues.load_queues()
        records[consumer]['ssh_config_host'] = host
        apero_queues.save_queues(records)
    else:
        raise ValueError('ssh_invalid_action')


def delete_machine(name: str) -> None:
    """Remove an unused definition while retaining its private key locally.

    :param name: Machine identifier.
    :return: None.
    :raises ValueError: A consumer or jump dependency still uses the machine.
    """
    with _LOCK:
        records = load()['connections']
        if any(row['jump'] == name for row in records.values()):
            raise ValueError('ssh_machine_in_use')
        if any(row['host'] == alias(name) for row in inventory()):
            raise ValueError('ssh_machine_in_use')
        records.pop(name)
        save(records)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================