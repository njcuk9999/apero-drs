#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Focused managed SSH configuration and credential isolation tests."""
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from apero_ri.core import managed_ssh


def test_isolated_config_and_portable_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Config ignores user aliases and portable settings discard secrets."""
    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    records = dict()
    records['venus'] = dict(hostname='jump.example.org', user='cook',
                            private_key='NEVER SYNC', port=5822)
    records['titan'] = dict(hostname='data.example.org', user='client',
                            jump='venus', identity_file='/old/key')
    managed_ssh.save(records)
    stored = managed_ssh.load()['connections']
    assert 'private_key' not in stored['venus']
    assert 'identity_file' not in stored['titan']
    command = managed_ssh.command('titan')
    assert command[:2] == ['ssh', '-F']
    result = subprocess.run(command[:3] + ['-G', 'ari-titan'],
                            capture_output=True, text=True, check=True)
    assert 'hostname data.example.org' in result.stdout
    assert 'user client' in result.stdout
    assert 'ari-venus' in result.stdout
    assert str(managed_ssh.config_path()) in result.stdout
    assert managed_ssh.config_path().stat().st_mode & 0o777 == 0o600


def test_jump_cycles_and_injection_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Invalid graph and SSH config injection fail before writing."""
    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    with pytest.raises(ValueError):
        managed_ssh.save(dict(one=dict(hostname='host', user='user',
                                       jump='one')))
    with pytest.raises(ValueError):
        managed_ssh.save(dict(one=dict(hostname='host\nProxyCommand evil',
                                       user='user')))


def test_real_key_import_and_invalid_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Malformed keys cannot replace validated local credentials."""
    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    managed_ssh.save(dict(titan=dict(hostname='host', user='client')))
    public = managed_ssh.generate_key('titan')
    assert public.startswith('ssh-ed25519 ')
    private = managed_ssh.key_path('titan').read_text()
    with pytest.raises(ValueError, match='ssh_key_unreadable'):
        managed_ssh.import_key('titan', 'broken-key')
    assert managed_ssh.key_path('titan').read_text() == private
    managed_ssh.import_key('titan', private.replace('\n', '\r\n'))
    assert managed_ssh.public_key('titan') == public
    with pytest.raises(ValueError, match='ssh_key_exists'):
        managed_ssh.generate_key('titan')
    details = managed_ssh.setup_details('titan')
    assert private not in str(details)
    assert public in details['remote_commands']
    manual = details['manual_commands']
    assert 'StrictHostKeyChecking=ask' in manual['trust']
    assert 'ssh-copy-id' in manual['authorize']
    assert str(managed_ssh.key_path('titan').with_suffix('.key.pub')) in (
        manual['authorize']
    )
    assert manual['test'] == details['local_test']


def test_migration_reuses_valid_keys_and_jump_chain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Migration preserves original keys and never edits the user config."""
    monkeypatch.setenv('ARI_DIR', str(tmp_path / 'ari'))
    original = tmp_path / 'original'
    subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f',
                    str(original)], check=True)
    original_bytes = original.read_bytes()

    def inspect(host: str) -> dict:
        return dict(record=dict(hostname=host + '.example.org', user='cook',
                                 port=5822,
                                 jump='venus' if host == 'titan' else ''),
                    identities=[str(original)], manual_proxy=False)

    monkeypatch.setattr(managed_ssh, 'inspect_alias', inspect)
    result = managed_ssh.migrate('titan', copy_key=True)
    assert set(result['machines']) == {'titan', 'venus'}
    assert result['machine']['key_valid']
    assert managed_ssh.key_path('titan').read_bytes() == original_bytes
    assert original.read_bytes() == original_bytes
    assert managed_ssh.load()['connections']['titan']['jump'] == 'venus'


def test_sync_has_no_credentials_or_readiness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Synced machines need local setup and retain destination-local keys."""
    from apero_ri.core.server_sync import adapters

    monkeypatch.setenv('ARI_DIR', str(tmp_path / 'source'))
    managed_ssh.save(dict(titan=dict(hostname='host', user='client')))
    managed_ssh.generate_key('titan')
    adapter = adapters.SshMachinesAdapter()
    exported = adapter.export(None)
    record = next(iter(exported.values()))
    assert 'PRIVATE KEY' not in str(record)
    monkeypatch.setenv('ARI_DIR', str(tmp_path / 'destination'))
    payload = {key: value.data for key, value in exported.items()}
    assert adapter.apply(None, payload, []) == {}
    assert not managed_ssh.key_path('titan').exists()
    assert managed_ssh.setup_details('titan')['last_test'] is None
    managed_ssh.generate_key('titan')
    local = managed_ssh.key_path('titan').read_bytes()
    adapter.apply(None, payload, [])
    assert managed_ssh.key_path('titan').read_bytes() == local


def test_managed_mount_ignores_stale_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A managed mount cannot reintroduce a stale per-mount identity."""
    from apero_ri.core import sshfs_backend

    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    managed_ssh.save(dict(titan=dict(hostname='host', user='client')))
    mount = dict(connection_mode='ssh_config_host',
                 ssh_config_host='ari-titan', remote_path='/cosmos99',
                 ssh_key='broken-old-key')
    command = sshfs_backend._build_sshfs_mount_command(
        mount, tmp_path / 'broken-old-key', tmp_path / 'mount')
    assert command[:2] == ['sshfs', '-F']
    assert 'broken-old-key' not in ' '.join(command)
    with pytest.raises(ValueError, match='ssh_absolute_mount_required'):
        sshfs_backend._build_sshfs_mount_command(mount, tmp_path, Path('.'))


def test_diagnostics_attribute_jump_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A jump-host trust failure stops checks before contacting the target."""
    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    managed_ssh.save(dict(venus=dict(hostname='jump', user='cook'),
                          titan=dict(hostname='host', user='client',
                                     jump='venus')))
    monkeypatch.setattr(managed_ssh, 'public_key', lambda name: 'ssh-ed25519 x')
    commands = []

    def run(command: list[str], **kwargs: Any) -> SimpleNamespace:
        commands.append(command)
        return SimpleNamespace(returncode=255, stdout='',
                               stderr='Host key verification failed.')

    monkeypatch.setattr(managed_ssh.subprocess, 'run', run)
    result = managed_ssh.test_machine('titan')
    assert not result['ok']
    assert result['steps'][-1]['machine'] == 'venus'
    assert result['steps'][-1]['stage'] == 'host_trust'
    assert '-vvv' in result['steps'][-1]['command']
    assert result['steps'][-1]['returncode'] == 255
    assert 'Host key verification failed' in result['steps'][-1]['output']
    assert len(commands) == 1
    assert managed_ssh.load()['bindings']['titan']['ok'] is False
    changed = managed_ssh.load()['connections']
    changed['venus']['hostname'] = 'new-jump'
    managed_ssh.save(changed)
    assert not managed_ssh.load()['bindings']


def test_admin_api_permissions_and_secure_key_entry(
    app: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Machine APIs reject unauthorized callers and insecure key uploads."""
    from apero_ri.application import managed_ssh_api_helpers as helper

    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    monkeypatch.setattr(helper.auth, 'get_effective_user', lambda session: None)
    client = app.test_client()
    assert client.get('/api/admin/ssh/list').status_code == 401
    user = dict(username='ssh-admin', groups=['admin'])
    monkeypatch.setattr(helper.auth, 'get_effective_user', lambda session: user)
    monkeypatch.setattr(helper.permissions, 'resolve_user_permissions',
                        lambda *args: set())
    assert client.get('/api/admin/ssh/list').status_code == 403
    assert client.get('/api/admin/ssh/aliases').status_code == 403
    assert client.get('/api/admin/ssh/server_keys').status_code == 403
    monkeypatch.setattr(helper.permissions, 'resolve_user_permissions',
                        lambda *args: {helper.PERMISSION})
    monkeypatch.setattr(helper.machines, 'legacy_aliases',
                        lambda: ['sctitan', 'venus'])
    aliases = client.get('/api/admin/ssh/aliases')
    assert aliases.status_code == 200
    assert aliases.get_json()['aliases'] == ['sctitan', 'venus']
    saved = client.post('/api/admin/ssh/save', json=dict(
        name='titan', machine=dict(hostname='host', user='client')))
    assert saved.status_code == 200
    denied = client.post('/api/admin/ssh/import',
                         json=dict(name='titan', private_key='secret'),
                         environ_overrides=dict(REMOTE_ADDR='192.0.2.1'))
    assert denied.status_code == 400
    assert denied.get_json()['error'] == 'ssh_https_required'
    denied = client.post('/api/admin/ssh/import_server',
                         json=dict(name='titan', path='/some/server/key'),
                         environ_overrides=dict(REMOTE_ADDR='192.0.2.1'))
    assert denied.status_code == 400
    assert denied.get_json()['error'] == 'ssh_https_required'
    assert client.get('/api/admin/ssh/generate').status_code == 405


def test_browser_response_contract() -> None:
    """Exercise the JavaScript HTTP and JSON error handling regressions.

    :return: None. Node assertions raise if the browser contract regresses.
    """
    script = Path(__file__).with_suffix('.cjs')
    subprocess.run(['node', '--test', str(script)], check=True,
                   capture_output=True, text=True)


def test_unexpected_api_failure_returns_json_and_logs_reference(
    app: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unexpected SSH failures remain actionable JSON instead of HTML.

    :param app: Isolated ARI application.
    :param monkeypatch: Fixture replacing authentication and the failing test.
    :return: None.
    """
    from apero_ri.application import managed_ssh_api_helpers as helper

    user = dict(username='ssh-admin', groups=['admin'])
    monkeypatch.setattr(helper.auth, 'get_effective_user', lambda session: user)
    monkeypatch.setattr(helper.permissions, 'resolve_user_permissions',
                        lambda *args: {helper.PERMISSION})
    logged = []

    def fail(name: str) -> None:
        """Reproduce an unexpected backend failure during an SSH test."""
        raise RuntimeError('test-only backend failure')

    monkeypatch.setattr(helper.machines, 'test_machine', fail)
    monkeypatch.setattr(app.logger, 'exception',
                        lambda *args: logged.append(args))
    response = app.test_client().post('/api/admin/ssh/test',
                                      json=dict(name='venus'))
    assert response.status_code == 500
    assert response.is_json
    result = response.get_json()
    assert result['error'] == 'ssh_operation_failed'
    assert result['reference'] == logged[0][-1]
    assert 'test-only backend failure' not in str(result)


def test_background_test_jobs_are_owner_bound(
    app: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Polling cannot expose another administrator's diagnostic job.

    :param app: Isolated ARI application.
    :param tmp_path: Temporary managed-machine storage.
    :param monkeypatch: Fixture controlling auth and diagnostic execution.
    :return: None.
    """
    from apero_ri.application import managed_ssh_api_helpers as helper

    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    managed_ssh.save(dict(venus=dict(hostname='jump', user='cook')))
    user = dict(username='alice', groups=['admin'])
    monkeypatch.setattr(helper.auth, 'get_effective_user', lambda session: user)
    monkeypatch.setattr(helper.permissions, 'resolve_user_permissions',
                        lambda *args: {helper.PERMISSION})
    monkeypatch.setattr(helper.machines, 'test_machine',
                        lambda name: dict(ok=False, steps=[]))

    class ImmediateThread:
        """Execute a worker synchronously for deterministic polling tests."""

        def __init__(self, target: Any, args: tuple, daemon: bool) -> None:
            self.target = target
            self.args = args

        def start(self) -> None:
            """Run the queued diagnostic without a real thread."""
            self.target(*self.args)

    monkeypatch.setattr(helper.threading, 'Thread', ImmediateThread)
    client = app.test_client()
    started = client.post('/api/admin/ssh/test_start', json=dict(name='venus'))
    job = started.get_json()['job']
    user['username'] = 'bob'
    assert client.post('/api/admin/ssh/test_poll',
                       json=dict(job=job)).status_code == 400
    user['username'] = 'alice'
    result = client.post('/api/admin/ssh/test_poll', json=dict(job=job))
    assert result.get_json()['finished'] is True
    assert result.get_json()['result']['ok'] is False


def test_background_exception_is_persisted_as_verbose_failure(
    app: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Worker exceptions save an internal stage with a trace and reference.

    :param app: Isolated ARI application.
    :param tmp_path: Temporary managed-machine storage.
    :param monkeypatch: Fixture controlling auth and diagnostic execution.
    :return: None.
    """
    from apero_ri.application import managed_ssh_api_helpers as helper

    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    managed_ssh.save(dict(venus=dict(hostname='jump', user='cook')))
    user = dict(username='alice', groups=['admin'])
    monkeypatch.setattr(helper.auth, 'get_effective_user', lambda session: user)
    monkeypatch.setattr(helper.permissions, 'resolve_user_permissions',
                        lambda *args: {helper.PERMISSION})

    def fail(name: str) -> dict:
        """Reproduce the unreachable-SFTP worker exception."""
        raise RuntimeError('simulated sftp setup failure')

    monkeypatch.setattr(helper.machines, 'test_machine', fail)

    class ImmediateThread:
        """Execute the worker inline for deterministic diagnostics."""

        def __init__(self, target: Any, args: tuple, daemon: bool) -> None:
            self.target = target
            self.args = args

        def start(self) -> None:
            """Run the diagnostic worker immediately."""
            self.target(*self.args)

    monkeypatch.setattr(helper.threading, 'Thread', ImmediateThread)
    reference_log = []
    monkeypatch.setattr(app.logger, 'exception',
                        lambda *args: reference_log.append(args))
    client = app.test_client()
    started = client.post('/api/admin/ssh/test_start', json=dict(name='venus'))
    job = started.get_json()['job']
    result = client.post('/api/admin/ssh/test_poll', json=dict(job=job))
    payload = result.get_json()['result']
    assert payload['ok'] is False
    assert payload['reference']
    assert payload['steps'][0]['stage'] == 'internal'
    assert 'simulated sftp setup failure' in payload['steps'][0]['output']
    persisted = managed_ssh.load()['bindings']['venus']
    assert persisted['reference'] == payload['reference']
    assert persisted['steps'][0]['stage'] == 'internal'


def test_interactive_sessions_are_owned_by_admin(
    app: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A different administrator cannot read or answer another SSH session."""
    from apero_ri.application import managed_ssh_api_helpers as helper

    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    managed_ssh.save(dict(titan=dict(hostname='host', user='client')))
    user = dict(username='alice', groups=['admin'])
    monkeypatch.setattr(helper.auth, 'get_effective_user', lambda session: user)
    monkeypatch.setattr(helper.permissions, 'resolve_user_permissions',
                        lambda *args: {helper.PERMISSION})
    monkeypatch.setattr(helper.sshfs_interactive, 'start_session',
                        lambda *args: dict(ok=True, token='owned-token'))
    client = app.test_client()
    assert client.post('/api/admin/ssh/trust',
                       json=dict(name='titan')).get_json()['ok']
    user['username'] = 'bob'
    response = client.post('/api/admin/ssh/poll',
                           json=dict(token='owned-token'))
    assert response.status_code == 400
    assert response.get_json()['error'] == 'ssh_session_forbidden'


def test_managed_pages_render(
    app: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Machine and mount-only pages render and have navigation entries."""
    from apero_ri.application import page_view_helpers as pages

    monkeypatch.setattr(pages, 'get_effective_user', lambda session: dict(
        username='testadmin', groups=['super_admin']))
    client = app.test_client()
    response = client.get('/admin_portal/manage_ssh')
    assert response.status_code == 200
    assert b'msMachines' in response.data
    assert b'<dialog id="msMachineDialog"' in response.data
    assert b'<dialog id="msMigrationDialog"' in response.data
    assert b'<dialog id="msSetup"' in response.data
    assert b'<dialog id="msTerminalPanel"' in response.data
    assert b'<dialog id="msManualDialog"' in response.data
    assert b'id="msManualSteps"' in response.data
    assert b'id="msManualCommands"' in response.data
    assert b'<select id="msLegacy"' in response.data
    assert b'id="msConsumers"' not in response.data
    assert b'id="msAddManual"' in response.data
    assert b'id="msAddConfig"' in response.data
    assert b'id="msOriginIdentity"' in response.data
    assert b'id="msServerKeySelect"' in response.data
    assert b'id="msReuseServerKey"' in response.data
    assert b'id="msUploadKey"' in response.data
    assert b'id="msKeyExplanation"' in response.data
    assert b'id="msStepNext"' in response.data
    assert b'id="msStepTab3"' in response.data
    assert b'id="msSetupStep1"' in response.data
    assert b'id="msRemoteFallback"' in response.data
    assert b'class="ms-console"' in response.data
    response = client.get('/admin_portal/sshfs_management')
    assert response.status_code == 200
    assert b'mmMachine' in response.data
    assert b'smPanelKeys' not in response.data
    response = client.get('/admin_portal/database_setup')
    assert response.status_code == 200
    assert b'admin_database_setup_table.js' in response.data
    assert b'dbLocalList' in response.data
    assert b'dbTunnelList' in response.data
    assert b'DB_SETUP_CFG' in response.data


def test_managed_consumer_links_survive_sync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Consumer machine links sync while mount paths and ports stay local."""
    from apero_ri.core.server_sync import adapters

    records = dict(mounts=[dict(name='cosmos99',
                                ssh_config_host='ari-titan',
                                connection_mode='ssh_config_host',
                                remote_path='/cosmos99',
                                local_mount='/source/cosmos99')])
    monkeypatch.setattr(adapters.sshfs_backend, 'load_sshfs_config',
                        lambda: records)
    monkeypatch.setattr(adapters.sshfs_backend, '_get_sshfs_config_path',
                        lambda: tmp_path / 'mounts.yaml')
    monkeypatch.setattr(adapters.sshfs_backend, 'save_sshfs_config',
                        lambda value: records.update(value))
    adapter = adapters.SshfsMountsAdapter()
    payload = {key: value.data for key, value in adapter.export(None).items()}
    records['mounts'] = []
    assert adapter.apply(None, payload, []) == {}
    assert records['mounts'][0]['ssh_config_host'] == 'ari-titan'
    assert records['mounts'][0]['local_mount'] == ''
    tunnel = dict(ssh_config_host='ari-titan', local_port='3307',
                  remote_host='localhost', remote_port='3306')
    assert 'ssh_config_host' not in adapters._ssh_local_fields(
        tunnel, adapters.TUNNEL_LOCAL)
    queues = dict(queue=dict(ssh_config_host='ari-titan', local_port='18090',
                             remote_host='localhost', remote_port='8080'))
    monkeypatch.setattr(adapters.apero_queues, 'load_queues', lambda: queues)

    def save_queue(value: dict) -> None:
        saved = dict(value)
        queues.clear()
        queues.update(saved)

    monkeypatch.setattr(adapters.apero_queues, 'save_queues', save_queue)
    adapter = adapters.SshQueuesAdapter()
    payload = {key: value.data for key, value in adapter.export(None).items()}
    queues.clear()
    adapter.apply(None, payload, [])
    assert queues['queue']['ssh_config_host'] == 'ari-titan'
    assert queues['queue']['local_port'] == ''


def test_diagnostics_run_sftp_after_successful_ssh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A successful destination login reaches the SFTP stage.

    :param tmp_path: Temporary ARI runtime directory.
    :param monkeypatch: Fixture replacing process execution and key parsing.
    :return: None.
    """
    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    managed_ssh.save(dict(venus=dict(hostname='jump', user='cook')))
    monkeypatch.setattr(managed_ssh, 'public_key', lambda name: 'ssh-ed25519 x')
    calls = []

    def run(command: list[str], **kwargs: Any) -> SimpleNamespace:
        """Simulate a successful SSH command followed by successful SFTP."""
        calls.append(command)
        if command[0] == 'ssh':
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        assert kwargs['input'] == 'pwd\nquit\n'
        return SimpleNamespace(returncode=0, stdout='Remote working directory',
                               stderr='Connected')

    monkeypatch.setattr(managed_ssh.subprocess, 'run', run)
    result = managed_ssh.test_machine('venus')
    assert result['ok'] is True
    assert [step['stage'] for step in result['steps']] == [
        'key', 'authentication', 'sftp']
    assert calls[1][0] == 'sftp'


def test_diagnostics_timeout_is_local_and_actionable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Network timeouts become failed stages instead of API exceptions."""
    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    managed_ssh.save(dict(titan=dict(hostname='host', user='client')))
    monkeypatch.setattr(managed_ssh, 'public_key', lambda name: 'ssh-ed25519 x')

    def timeout(command: list[str], **kwargs: Any) -> None:
        raise subprocess.TimeoutExpired(command, 25,
                                        stderr=b'debug1: Connecting to host')

    monkeypatch.setattr(managed_ssh.subprocess, 'run', timeout)
    result = managed_ssh.test_machine('titan')
    assert not result['ok']
    assert result['steps'][-1]['stage'] == 'network'
    assert result['steps'][-1]['timed_out'] is True
    assert 'debug1: Connecting to host' in result['steps'][-1]['output']
    assert '-vvv' in result['steps'][-1]['command']


def test_legacy_mount_key_is_a_migration_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Migration considers the explicit key used by an existing ARI mount."""
    import yaml

    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    config = tmp_path / 'admin' / 'sshfs' / 'sshfs.yaml'
    config.parent.mkdir(parents=True)
    mount = dict(ssh_config_host='sctitan', ssh_key='working-key')
    config.write_text(yaml.safe_dump(dict(mounts=[mount])))
    key = tmp_path / 'secret' / 'ssh_keys' / 'working-key.key'
    key.parent.mkdir(parents=True)
    key.write_text('test-only')
    assert managed_ssh._mount_identities('sctitan') == [str(key)]


def test_alias_discovery_reads_includes_without_executing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Discovery lists literal aliases, handles includes, and skips patterns.

    :param tmp_path: Isolated SSH configuration root.
    :param monkeypatch: Fixture blocking subprocess execution.
    :return: None.
    """
    config = tmp_path / 'config'
    extra = tmp_path / 'hosts'
    extra.mkdir()
    config.write_text('Host venus sctitan * !blocked\n'
                      'Include hosts/*.conf\n'
                      'Match exec "do-not-execute"\n'
                      'Host=pcosmos\n')
    (extra / 'lab.conf').write_text('Host pjupiter ncrali\n'
                                    'Include config\n'
                                    'Host = nctitan\n')

    def forbidden(*args: Any, **kwargs: Any) -> None:
        """Fail if discovery tries to run SSH or a Match command."""
        raise AssertionError('Discovery must not execute commands')

    monkeypatch.setattr(managed_ssh.subprocess, 'run', forbidden)
    assert managed_ssh.legacy_aliases(config) == [
        'ncrali', 'nctitan', 'pcosmos', 'pjupiter', 'sctitan', 'venus']


def test_reuse_server_key_keeps_source_and_rejects_external_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reuse a key on ARI without browser upload or private API output.

    :param tmp_path: Isolated server home and ARI directories.
    :param monkeypatch: Fixture selecting temporary runtime paths.
    :return: None.
    """
    monkeypatch.setenv('ARI_DIR', str(tmp_path / 'ari'))
    monkeypatch.setattr(Path, 'home', lambda: tmp_path / 'home')
    managed_ssh.save(dict(source=dict(hostname='old-host', user='cook'),
                          target=dict(hostname='new-host', user='cook')))
    public = managed_ssh.generate_key('source')
    source = managed_ssh.key_path('source')
    original = source.read_bytes()
    choices = managed_ssh.server_keys()
    assert dict(path=str(source)) in choices
    assert 'PRIVATE KEY' not in str(choices)
    managed_ssh.import_server_key('target', str(source))
    assert managed_ssh.public_key('target') == public
    assert source.read_bytes() == original
    outside = tmp_path / 'outside.key'
    outside.write_bytes(original)
    with pytest.raises(ValueError, match='ssh_server_key_invalid'):
        managed_ssh.import_server_key('target', str(outside))