#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Coverage for APERO queue definitions, access and dashboard proxy."""

import base64
import http.client
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator
from unittest.mock import Mock

import pytest
import yaml
from flask import Flask, render_template

from apero import dev
from apero.tools.module.processing import drs_queue_server
from apero_ri.application import apero_queue_api_helpers as aq
from apero_ri.application import ariapp_impls
from apero_ri.core import apero_queues
from apero_ri.core import auth


class _FakeQueueGui(BaseHTTPRequestHandler):
    """Minimal stand-in for the apero_queue.py gui server."""

    posted = []
    received = []
    identity_override: dict[str, str] | None = None

    def log_message(self, fmt: str, *args: Any) -> None:
        _ = fmt, args

    def _send(self, body: bytes, ctype: str) -> None:
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        if ctype == 'image/png':
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Untrusted-Upstream', 'do-not-forward')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        self.received.append((self.path, self.headers.get('X-Apero-Ri-Host')))
        if self.path.endswith('/api/profile_identity'):
            token = self.path.split('/')[2]
            encoded = token + '=' * (-len(token) % 4)
            config = base64.urlsafe_b64decode(encoded).decode('utf-8')
            data = dict(instrument='SPIROU', profile_id=Path(config).name,
                        config=config)
            if self.identity_override is not None:
                data.update(self.identity_override)
            self._send(json.dumps(data).encode(), 'application/json')
        elif self.path.endswith('/api/slurm'):
            data = dict(available=True, jobs=[dict(job_id='10_1'),
                                              dict(job_id='20')])
            self._send(json.dumps(data).encode(), 'application/json')
        elif self.path.endswith('/api/processes'):
            data = dict(processes=[dict(slurm_jobs=['10'])])
            self._send(json.dumps(data).encode(), 'application/json')
        elif self.path.endswith('/api/processing_options'):
            data = dict(options=[dict(name='to_file'), dict(name='obs_dir')])
            self._send(json.dumps(data).encode(), 'application/json')
        elif self.path.split('?', 1)[0].endswith('/api/plot_png'):
            self._send(b'\x89PNG\r\n\x1a\n\x00\xff', 'image/png')
        elif self.path in ('/', '/index.html') or self.path.endswith('/'):
            page = b'<html><head></head><body>queue</body></html>'
            self._send(page, 'text/html; charset=utf-8')
        else:
            self._send(json.dumps(dict(path=self.path)).encode(),
                       'application/json')

    def do_POST(self) -> None:  # noqa: N802
        self.received.append((self.path, self.headers.get('X-Apero-Ri-Host')))
        length = int(self.headers.get('Content-Length', 0))
        _FakeQueueGui.posted.append((self.path, self.rfile.read(length)))
        self._send(b'{"started": true}', 'application/json')


@pytest.fixture()
def fake_gui() -> Iterator[int]:
    """Run the fake queue gui on a free localhost port."""
    server = ThreadingHTTPServer(('127.0.0.1', 0), _FakeQueueGui)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    _FakeQueueGui.posted = []
    _FakeQueueGui.received = []
    _FakeQueueGui.identity_override = None
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()


@pytest.fixture()
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Yield an isolated ARI app without background services."""
    from apero_ri.application.application import ARIApp
    from apero_ri.core import task_runner
    from apero_ri.core import user_data

    original_root = auth.ARI_DIR
    original_user_root = user_data.ARI_DIR
    monkeypatch.setattr(sys, 'argv', ['ari-test', '--data-dir', str(tmp_path)])
    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    monkeypatch.setattr(task_runner, 'start_background_services',
                        lambda *values: None)
    monkeypatch.setattr(ARIApp, '_start_admin_health_refresher',
                        lambda self: None)
    monkeypatch.setattr(auth, 'ensure_default_user', lambda: None)
    monkeypatch.setattr(auth, '_ari_dir_ensured', False)
    instance = ARIApp()
    instance.config.update(TESTING=True, SECRET_KEY='apero-queue-tests',
                           RATELIMIT_ENABLED=False)
    try:
        yield instance
    finally:
        auth.set_ari_dir(str(original_root))
        user_data.set_ari_dir(str(original_user_root))


def _as_user(monkeypatch: pytest.MonkeyPatch, perms: set,
             profiles: set) -> None:
    """Pretend the request comes from a user with perms/profile access."""
    user = dict(username='tester', groups=['monitor.SPIROU'])
    monkeypatch.setattr(aq, '_user_perms', lambda app: (user, set(perms)))
    monkeypatch.setattr(aq, '_accessible_profile_keys',
                        lambda app, user_info, user_perms: set(profiles))


def _save_queue(port: int, **overrides: Any) -> None:
    """Save one queue definition pointing at a local port."""
    raw = dict(ssh_config_host='narval1', local_port=str(port),
               instrument='SPIROU', profile_id='spirou_main')
    raw.update(overrides)
    apero_queues.save_queues(dict(q1=apero_queues.normalize_queue(raw)))


def test_normalize_and_validate() -> None:
    """Defaults are filled in and invalid definitions are rejected."""
    assert dev is not None
    qdef = apero_queues.normalize_queue(dict(blocked_actions=['bad', 'run']))
    assert qdef['remote_host'] == 'localhost'
    assert qdef['remote_port'] == apero_queues.DEFAULT_REMOTE_PORT
    assert qdef['blocked_actions'] == ['run']
    default = apero_queues.normalize_queue(dict())
    assert default['blocked_actions'] == ['reset_data', 'shutdown']
    assert default['network_mode'] == 'standard'
    assert default['pre_gui_commands'] == []
    good = apero_queues.normalize_queue(dict(
        ssh_config_host='h', local_port='18090', instrument='spirou',
        profile_id='p'))
    assert good['instrument'] == 'SPIROU'
    assert apero_queues.validate_queue('ok_name', good, dict()) == ''
    assert 'name' in apero_queues.validate_queue('bad name', good, dict())
    clash = apero_queues.validate_queue('b', good, dict(a=good))
    assert 'already used' in clash
    params = apero_queues.tunnel_params(good, '/tmp/ari')
    assert params['TUNNEL_STATE_SUBDIR'] == 'queue_tunnels'


def test_connection_monitor_probes_enabled_open_tunnels(
    fake_gui: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Probe enabled open tunnels without reconnecting disabled ones.

    :param fake_gui: Port of the test queue server.
    :param monkeypatch: Isolated queue definitions and tunnel state.
    :return: None.
    """
    monkeypatch.setattr(aq.socket, 'gethostname', lambda: 'ari.example')
    queues = dict(
        enabled=dict(enabled=True, local_port=str(fake_gui)),
        disabled=dict(enabled=False, local_port=str(fake_gui)),
        closed=dict(enabled=True, local_port='closed'))
    monkeypatch.setattr(apero_queues, 'load_queues', lambda: queues)
    monkeypatch.setattr(apero_queues, 'profile_prefix', lambda qdef: '')
    monkeypatch.setattr(aq, '_tunnel_params', lambda app, qdef: qdef)
    status = lambda params: dict(local_port_open=params['local_port']
                                != 'closed')
    monkeypatch.setattr(aq.apero_async, 'get_db_tunnel_status', status)
    aq._refresh_queue_connections(None)
    assert _FakeQueueGui.received == [('/api/state', 'ari.example')]


def test_queue_setup_template_compiles(app: Any) -> None:
    """The queue setup page including its translations compiles.

    :param app: Isolated ARI app.
    :return: None.
    """
    with app.test_request_context('/'):
        page = render_template('admin/apero_queue_setup.html')
    assert 'aqsDrsUconfig' in page
    assert '--allprofiles' in page


def test_normalize_alliance_queue_commands() -> None:
    """Alliance queues should force simple SSH and preserve setup commands."""
    qdef = apero_queues.normalize_queue(dict(
        network_mode='alliance',
        ssh_mode='apero',
        pre_gui_commands=[
            'module load python/3.12',
            'source ~/apero/setup.sh',
        ],
    ))
    assert qdef['network_mode'] == 'alliance'
    assert qdef['ssh_mode'] == 'simple'
    assert qdef['pre_gui_commands'] == [
        'module load python/3.12',
        'source ~/apero/setup.sh',
    ]
    assert apero_queues.tunnel_params(qdef, '/tmp/ari')[
        'DATABASE_SSH_SIMPLE_MODE'
    ] is True


def test_profile_named_save_renames_queue(app: Any,
                                          monkeypatch: pytest.MonkeyPatch
                                          ) -> None:
    """Use the linked APERO profile as the queue name and card label."""
    monkeypatch.setattr(auth, 'load_apero_profiles', lambda **kw: dict(
        SPIROU=dict(spirou_main=dict(apero_version='0.8.001'))))
    legacy = apero_queues.normalize_queue(dict(
        ssh_config_host='narval1', local_port='18090',
        instrument='SPIROU', profile_id='spirou_main', label='old label'))
    apero_queues.save_queues(dict(old_queue=legacy))
    closed = []
    monkeypatch.setattr(aq.apero_async, 'close_db_tunnel',
                        lambda params: closed.append(params))
    _as_user(monkeypatch, {aq.PERMISSION}, set())
    body = dict(profile_name=True, previous_name='old_queue',
                instrument='SPIROU', profile_id='spirou_main',
                ssh_config_host='narval1', local_port='18090')
    response = app.test_client().post(
        '/api/admin/apero-queue/save', json=body)
    payload = response.get_json()
    expected_name = 'SPIROU_spirou_main'
    assert payload['success']
    assert payload['name'] == expected_name
    saved = apero_queues.load_queues()
    assert list(saved) == [expected_name]
    assert saved[expected_name]['label'] == 'spirou_main'
    assert closed == []

    duplicate = dict(body, previous_name='')
    response = app.test_client().post(
        '/api/admin/apero-queue/save', json=duplicate)
    assert response.status_code == 400
    assert 'already exists' in response.get_json()['error']


def test_monitor_access_follows_profile(app: Any,
                                        monkeypatch: pytest.MonkeyPatch
                                        ) -> None:
    """Monitors only see queues linked to profiles they can access."""
    _save_queue(18090)
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'spirou_main')})
    user, perms = aq._user_perms(app)
    assert list(aq.accessible_queues(app, user, perms)) == ['q1']
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'other')})
    user, perms = aq._user_perms(app)
    assert aq.accessible_queues(app, user, perms) == dict()
    _as_user(monkeypatch, {aq.PERMISSION}, set())
    user, perms = aq._user_perms(app)
    assert list(aq.accessible_queues(app, user, perms)) == ['q1']


def test_multi_profile_proxy_is_pinned(app: Any, fake_gui: int,
                                       monkeypatch: pytest.MonkeyPatch
                                       ) -> None:
    """RI cannot switch profiles or expose other profiles' Slurm jobs.

    :param app: Isolated ARI app.
    :param fake_gui: Fake queue server port.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    _save_queue(fake_gui, drs_uconfig='/remote/spirou_main')
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'spirou_main')})
    client = app.test_client()
    base = '/monitor_portal/apero_queue/q1/proxy/'
    response = client.get(base + 'api/state')
    assert response.status_code == 200
    prefix = apero_queues.profile_prefix(apero_queues.load_queues()['q1'])
    assert response.get_json()['path'] == prefix + '/api/state'
    asset = client.get(base + 'static/core/gui_summary.js')
    assert asset.get_json()['path'] == prefix + '/static/core/gui_summary.js'
    assert client.get(base + 'static/core/other.js').status_code == 404
    assert client.post(base + 'api/profile', json=dict(
        config='/remote/other')).status_code == 404
    assert client.get(base + 'api/profiles').status_code == 404
    for route in ['project_roots', 'project_list', 'project_text',
                  'project_image']:
        assert client.get(base + 'api/' + route).status_code == 403
    for route in ['info', 'image', 'table']:
        assert client.get(base + 'api/fits/' + route).status_code == 403
    assert client.post(base + 'api/fits/plot', json={}).status_code == 403
    assert client.post(base + 'api/template', json=dict()).status_code == 403
    assert client.post(base + 'api/shutdown', json=dict()).status_code == 403
    generate = base + 'api/generate'
    assert client.post(generate, json=dict(options=dict(
        to_file='/remote/other/file'))).status_code == 403
    assert client.post(generate, json=dict(options=dict(
        obs_dir='x; touch /tmp/file'))).status_code == 403
    assert client.post(generate, json=dict(options=dict(
        obs_dir='2026-01-01'))).status_code == 200
    options = client.get(base + 'api/processing_options').get_json()['options']
    assert options == [dict(name='obs_dir')]
    assert client.get(base + 'api/slurm').get_json()['jobs'] == [
        dict(job_id='10_1')]
    assert b'#profile-box' in client.get(base).data
    _as_user(monkeypatch, {aq.PERMISSION}, set())
    assert client.get(base + 'api/profiles').status_code == 404
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'spirou_main')})
    _FakeQueueGui.identity_override = dict(config='/remote/other')
    assert client.get(base + 'api/state').status_code == 502
    _FakeQueueGui.identity_override = dict(instrument='NIRPS_HE')
    assert client.get(base + 'api/state').status_code == 502
    _FakeQueueGui.identity_override = dict(config='')
    assert client.get(base + 'api/state').status_code == 502
    _FakeQueueGui.identity_override = None
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'other')})
    assert client.get(base + 'api/state').status_code == 404


def test_shared_queue_uses_live_profile_path(
    app: Any, fake_gui: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Use the current profile path and fail closed when it is cleared.

    :param app: Isolated ARI app.
    :param fake_gui: Fake queue server port.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    profile = dict(apero_version='0.8.001',
                   queue_drs_uconfig='/remote/spirou_main')
    profiles = dict(SPIROU=dict(spirou_main_jupiter=profile))
    monkeypatch.setattr(auth, 'load_apero_profiles', lambda **kw: profiles)
    _as_user(monkeypatch, {aq.PERMISSION}, set())
    client = app.test_client()
    body = dict(profile_name=True, ssh_config_host='host',
                local_port=str(fake_gui), instrument='SPIROU',
                profile_id='spirou_main_jupiter', use_profile_uconfig=True)
    response = client.post('/api/admin/apero-queue/save', json=body)
    assert response.status_code == 200
    stored = yaml.safe_load(apero_queues._queues_file().read_text())
    assert stored['queues']['SPIROU_spirou_main_jupiter']['drs_uconfig'] == ''
    permitted = {('SPIROU', 'spirou_main_jupiter')}
    _as_user(monkeypatch, {'monitor.SPIROU'}, permitted)
    base = '/monitor_portal/apero_queue/SPIROU_spirou_main_jupiter/proxy/'
    result = client.get(base + 'api/state').get_json()
    assert result['path'] == apero_queues.profile_prefix(
        apero_queues.load_queues()['SPIROU_spirou_main_jupiter']) + '/api/state'
    old_path = result['path']
    profile['queue_drs_uconfig'] = '/different/spirou_main'
    assert client.get(base + 'api/state').get_json()['path'] != old_path
    profile['queue_drs_uconfig'] = ''
    assert client.get(base + 'api/state').status_code == 502


def test_same_remote_path_on_two_machines_has_separate_access(
    app: Any, fake_gui: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep RI access distinct when different hosts use the same path.

    :param app: Isolated ARI app.
    :param fake_gui: First fake queue server port.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    server = ThreadingHTTPServer(('127.0.0.1', 0), _FakeQueueGui)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    remote_path = '/scratch2/nirps/drs-settings/nirps_he_xxs_08'
    ids = ['nirps_he_08xxx_jupiter', 'nirps_he_08xxx_other']
    profiles = {profile_id: dict(queue_drs_uconfig=remote_path)
                for profile_id in ids}
    monkeypatch.setattr(auth, 'load_apero_profiles',
                        lambda **kw: dict(NIRPS_HE=profiles))
    queues = dict()
    for profile_id, host, port in zip(ids, ['jupiter', 'other'],
                                      [fake_gui, server.server_address[1]]):
        raw = dict(ssh_config_host=host, local_port=str(port),
                   instrument='NIRPS_HE', profile_id=profile_id,
                   use_profile_uconfig=True)
        queues[profile_id] = apero_queues.normalize_queue(raw)
    apero_queues.save_queues(queues)
    _FakeQueueGui.identity_override = dict(instrument='NIRPS_HE')
    try:
        _as_user(monkeypatch, {'monitor.NIRPS_HE'}, {('NIRPS_HE', ids[0])})
        client = app.test_client()
        base = '/monitor_portal/apero_queue/{0}/proxy/api/state'
        assert client.get(base.format(ids[0])).status_code == 200
        assert client.get(base.format(ids[1])).status_code == 404
        _as_user(monkeypatch, {'monitor.NIRPS_HE'}, {('NIRPS_HE', ids[1])})
        assert client.get(base.format(ids[0])).status_code == 404
        assert client.get(base.format(ids[1])).status_code == 200
    finally:
        _FakeQueueGui.identity_override = None
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_ri_instrument_group_uses_configured_apero_preset(
    app: Any, fake_gui: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify NIRPS_HE using the profile preset under RI's NIRPS group.

    :param app: Isolated ARI app.
    :param fake_gui: Fake queue server port.
    :param monkeypatch: Isolated profile and permission state.
    :return: None.
    """
    profile_id = 'nirps_xxs_08_jupiter'
    config = '/scratch2/nirps/drs-settings/nirps_he_xxs_08'
    raw = dict(queue_drs_uconfig=config,
               APERO_INSTRUMENT_PROFILE='nirps_he_v8.yaml')
    profile = auth._hydrate_profile_data(raw, 'NIRPS')
    monkeypatch.setattr(auth, 'load_apero_profiles',
                        lambda **kw: dict(NIRPS={profile_id: profile}))
    qdef = apero_queues.normalize_queue(dict(
        instrument='NIRPS', profile_id=profile_id,
        ssh_config_host='pjupiter', local_port=str(fake_gui),
        use_profile_uconfig=True))
    apero_queues.save_queues(dict(nirps=qdef))
    loaded = apero_queues.load_queues()
    assert loaded['nirps']['instrument'] == 'NIRPS'
    assert loaded['nirps']['apero_instrument'] == 'NIRPS_HE'
    apero_queues.save_queues(loaded)
    stored = yaml.safe_load(apero_queues._queues_file().read_text())
    assert 'apero_instrument' not in stored['queues']['nirps']
    _as_user(monkeypatch, {'monitor.NIRPS'}, {('NIRPS', profile_id)})
    _FakeQueueGui.identity_override = dict(instrument='NIRPS_HE')
    try:
        base = '/monitor_portal/apero_queue/nirps/proxy/api/state'
        assert app.test_client().get(base).status_code == 200
        _FakeQueueGui.identity_override = dict(instrument='NIRPS_HA')
        assert app.test_client().get(base).status_code == 502
        _FakeQueueGui.identity_override = dict(
            instrument='NIRPS_HE', config='/different/profile')
        assert app.test_client().get(base).status_code == 502
    finally:
        _FakeQueueGui.identity_override = None


@pytest.mark.parametrize(('preset', 'group', 'expected'), [
    ('nirps_he_v7.yaml', 'NIRPS', 'NIRPS_HE'),
    ('nirps_he_v8.yaml', 'NIRPS', 'NIRPS_HE'),
    ('nirps_ha_v7.yaml', 'NIRPS', 'NIRPS_HA'),
    ('nirps_ha_v8.yaml', 'NIRPS', 'NIRPS_HA'),
    ('spirou_v7.yaml', 'SPIROU', 'SPIROU'),
    ('spirou_v8.yaml', 'SPIROU', 'SPIROU'),
])
def test_queue_reads_instrument_from_profile_preset(
    app: Any, monkeypatch: pytest.MonkeyPatch, preset: str, group: str,
    expected: str,
) -> None:
    """Resolve the real APERO instrument independently of RI's group.

    :param app: Isolated ARI app.
    :param monkeypatch: Isolated profile state.
    :param preset: Instrument profile resource name.
    :param group: RI instrument group.
    :param expected: APERO instrument declared by the resource.
    :return: None.
    """
    _ = app
    raw = dict(APERO_INSTRUMENT_PROFILE=preset)
    profile = auth._hydrate_profile_data(raw, group)
    monkeypatch.setattr(auth, 'load_apero_profiles',
                        lambda **kw: {group: dict(example=profile)})
    qdef = apero_queues.normalize_queue(dict(
        instrument=group, profile_id='example', local_port='18091'))
    apero_queues.save_queues(dict(example=qdef))
    loaded = apero_queues.load_queues()['example']
    assert loaded['instrument'] == group
    assert loaded['apero_instrument'] == expected


def test_shared_tunnel_and_version_validation(
    app: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Share matching tunnels and retain them until the last queue is gone.

    :param app: Isolated ARI app.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    profiles = dict(SPIROU=dict(
        first=dict(apero_version='0.8.001'),
        second=dict(apero_version='0.8.002'),
        old=dict(apero_version='0.7.300')))
    monkeypatch.setattr(auth, 'load_apero_profiles', lambda **kw: profiles)
    _as_user(monkeypatch, {aq.PERMISSION}, set())
    closed = []
    monkeypatch.setattr(aq.apero_async, 'close_db_tunnel',
                        lambda params: closed.append(params))
    client = app.test_client()
    common = dict(ssh_config_host='host', local_port='18090',
                  instrument='SPIROU', profile_name=True)
    for profile in ('first', 'second'):
        body = dict(common, profile_id=profile,
                    drs_uconfig='/remote/' + profile)
        assert client.post('/api/admin/apero-queue/save',
                           json=body).status_code == 200
    old = dict(common, profile_id='old', drs_uconfig='/remote/old')
    response = client.post('/api/admin/apero-queue/save', json=old)
    assert response.status_code == 400
    assert {item['profile_id'] for item in aq._profile_options()} == {
        'first', 'second'}
    changed = dict(common, profile_id='first', drs_uconfig='/remote/first',
                   previous_name='SPIROU_first', local_port='18091')
    assert client.post('/api/admin/apero-queue/save',
                       json=changed).status_code == 200
    assert closed == []
    changed['local_port'] = '18090'
    assert client.post('/api/admin/apero-queue/save',
                       json=changed).status_code == 200
    assert len(closed) == 1
    closed.clear()
    url = '/api/admin/apero-queue/delete'
    assert client.post(url, json=dict(name='SPIROU_first')).status_code == 200
    assert closed == []
    assert client.post(url, json=dict(name='SPIROU_second')).status_code == 200
    assert len(closed) == 1


def test_server_start_reconnects_enabled_queue_tunnels(
    app: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Restore missing tunnels without blocking serving on SSH.

    :param app: Isolated ARI app.
    :param monkeypatch: Fixture for replacing the server and SSH calls.
    :return: None.
    """
    queues = dict()
    for index, name in enumerate(('active', 'disabled', 'fails', 'restored')):
        raw = dict(ssh_config_host=name, local_port=str(18090 + index),
                   enabled=name != 'disabled')
        queues[name] = apero_queues.normalize_queue(raw)
    apero_queues.save_queues(queues)
    serving = threading.Event()
    finished = threading.Event()
    monitor_started = threading.Event()
    attempted = []

    def status(params: dict) -> dict:
        """Report whether the mock tunnel in params is listening."""
        name = params['DATABASE_SSH_CONFIG_HOST']
        return dict(local_port_open=name == 'active')

    def ensure(params: dict) -> None:
        """Simulate one failed and one successful SSH connection."""
        name = params['DATABASE_SSH_CONFIG_HOST']
        attempted.append(name)
        if name == 'fails':
            raise RuntimeError('SSH test failure')
        if name == 'restored' and serving.wait(timeout=3):
            finished.set()

    def serve(_app: Flask, **kwargs: Any) -> None:
        """Enter the server while SSH is still in progress."""
        serving.set()
        assert finished.wait(timeout=3)

    monkeypatch.setattr(aq.apero_async, 'get_db_tunnel_status', status)
    monkeypatch.setattr(aq.apero_async, '_ensure_ssh_tunnel', ensure)
    monkeypatch.setattr(aq, 'monitor_queue_connections',
                        lambda app: monitor_started.set())
    monkeypatch.setattr(ariapp_impls, '_start_issue_monitor', lambda app: None)
    monkeypatch.setattr(app, 'shutdown', lambda: None)
    warning = Mock()
    monkeypatch.setattr(app.logger, 'warning', warning)
    monkeypatch.setattr(Flask, 'run', serve)
    app.run(host='127.0.0.1', port=0, debug=False)

    assert attempted == ['fails', 'restored']
    assert monitor_started.wait(timeout=3)
    warning.assert_called_once()
    assert 'SSH test failure' in warning.call_args.args[0]


def test_proxy_forwards_and_blocks(app: Any, fake_gui: int,
                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """The proxy forwards dashboard calls and refuses blocked actions."""
    _save_queue(fake_gui)
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'spirou_main')})
    client = app.test_client()
    base = '/monitor_portal/apero_queue/q1/proxy/'
    page = client.get(base)
    assert page.status_code == 200
    assert b'#btn-shutdown' in page.data
    assert client.get(base + 'api/status?qstate=all').get_json() == dict(
        path='/api/status?qstate=all')
    assert client.post(base + 'api/run', json=dict(cores=2)).status_code == 200
    assert _FakeQueueGui.posted[-1][0] == '/api/run'
    assert client.post(base + 'api/reset_data', json=dict()).status_code == 403
    assert client.post(base + 'api/run', data='x').status_code == 415
    assert client.get(base + '../etc/passwd').status_code == 404
    assert client.get('/monitor_portal/apero_queue/nope/proxy/'
                      ).status_code == 404
    _as_user(monkeypatch, {aq.PERMISSION}, set())
    assert client.post(base + 'api/reset_data', json=dict()).status_code == 200
    assert b'#btn-shutdown' not in client.get(base).data


def test_proxy_png_security_and_access(
    app: Any, fake_gui: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Preserve PNG bytes and security while denying inaccessible profiles.

    :param app: Isolated ARI app.
    :param fake_gui: Fake queue server port.
    :param monkeypatch: Isolated permissions.
    :return: None.
    """
    _save_queue(fake_gui, drs_uconfig='/remote/spirou_main')
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'spirou_main')})
    client = app.test_client()
    path = '/monitor_portal/apero_queue/q1/proxy/api/plot_png'
    query = '?qid=123&attempt=1&file=plot.png'
    response = client.get(path + query)
    assert response.status_code == 200
    assert response.data == b'\x89PNG\r\n\x1a\n\x00\xff'
    assert response.mimetype == 'image/png'
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['Cache-Control'] == 'no-store'
    assert 'X-Untrusted-Upstream' not in response.headers
    prefix = apero_queues.profile_prefix(apero_queues.load_queues()['q1'])
    assert any(item[0] == prefix + '/api/plot_png' + query
               for item in _FakeQueueGui.received)

    source_path = '/monitor_portal/apero_queue/q1/proxy/api/source'
    source_query = '?qid=123&attempt=1&file=%2Fapero%2Frecipe.py&line=12'
    source_response = client.get(source_path + source_query)
    assert source_response.status_code == 200
    assert any(item[0] == prefix + '/api/source' + source_query
               for item in _FakeQueueGui.received)

    _FakeQueueGui.received.clear()
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'other')})
    assert client.get(path + query).status_code == 404
    assert _FakeQueueGui.received == []
    monkeypatch.setattr(aq, '_user_perms', lambda app: (None, set()))
    assert client.get(path + query).status_code == 401
    assert _FakeQueueGui.received == []


def test_ri_marks_health_and_proxy_requests(
    app: Any, fake_gui: int, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Identify RI without forwarding a browser-supplied host header.

    :param app: Isolated ARI app.
    :param fake_gui: Fake queue server port.
    :param monkeypatch: Isolated permissions and host identity.
    :return: None.
    """
    monkeypatch.setattr(aq.socket, 'gethostname', lambda: 'ari.example')
    _save_queue(fake_gui, drs_uconfig='/remote/spirou_main')
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'spirou_main')})
    prefix = apero_queues.profile_prefix(apero_queues.load_queues()['q1'])
    assert aq._probe_gui_detail(str(fake_gui), prefix)[0]
    base = '/monitor_portal/apero_queue/q1/proxy/'
    response = app.test_client().get(
        base + 'api/state', headers={'X-Apero-Ri-Host': 'spoofed'})
    assert response.status_code == 200
    requests = _FakeQueueGui.received
    assert all(host == 'ari.example' for _, host in requests)
    assert any(path.endswith('/api/profile_identity') for path, _ in requests)
    assert sum(path.endswith('/api/state') for path, _ in requests) == 2


def test_ri_and_local_connections_log_each_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Report RI health checks even after a local client used the same IP.

    :param tmp_path: Isolated queue profile directories.
    :param monkeypatch: Isolated RI hostname.
    :return: None.
    """
    dev.get_base_params('SPIROU')
    monkeypatch.setattr(aq.socket, 'gethostname', lambda: 'ari.example')
    first = tmp_path / 'first'
    second = tmp_path / 'second'
    first.mkdir()
    second.mkdir()
    worker_code = (
        'import os\n'
        'from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer\n'
        'class Handler(BaseHTTPRequestHandler):\n'
        ' def log_message(self, *args): pass\n'
        ' def do_GET(self):\n'
        '  self.send_response(200)\n'
        '  self.end_headers()\n'
        '  self.wfile.write(b"{}")\n'
        'port = int(os.environ["APERO_QUEUE_GUI_WORKER_PORT"])\n'
        'ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()\n'
    )
    command = [sys.executable, '-u', '-c', worker_code]
    server = drs_queue_server.MultiProfileServer(('127.0.0.1', 0), command,
                                                  str(first))
    events = []
    server.connection_tracker.callback = lambda host, config: (
        events.append((host, config)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for path in (first, second):
            assert server.profile(str(path)).wait_worker_ready()
        port = str(server.server_address[1])
        connection = http.client.HTTPConnection('127.0.0.1', int(port))
        connection.request('GET', '/api/state')
        assert connection.getresponse().status == 200
        connection.close()
        for path in (first, second, first, second):
            prefix = apero_queues.profile_prefix(dict(drs_uconfig=str(path)))
            assert aq._probe_gui_detail(port, prefix)[0]
        assert events == [
            ('127.0.0.1', str(first)),
            ('127.0.0.1 [APERO RI: ari.example]', str(first)),
            ('127.0.0.1 [APERO RI: ari.example]', str(second)),
        ]
        queues = dict()
        for path in (first, second):
            queues[str(path)] = dict(enabled=True, local_port=port,
                                     drs_uconfig=str(path))
        monkeypatch.setattr(apero_queues, 'load_queues', lambda: queues)
        monkeypatch.setattr(aq, '_tunnel_params', lambda app, qdef: qdef)
        monkeypatch.setattr(aq.apero_async, 'get_db_tunnel_status',
                            lambda params: dict(local_port_open=True))
        for key in server.connection_tracker.seen:
            server.connection_tracker.seen[key] -= 300
        aq._refresh_queue_connections(None)
        assert events[-2:] == [
            ('127.0.0.1 [APERO RI: ari.example]', str(first)),
            ('127.0.0.1 [APERO RI: ari.example]', str(second)),
        ]
        assert len(events) == 5
    finally:
        server.shutdown()
        server.finish_worker()
        server.server_close()
        thread.join(timeout=2)


def test_monitor_status_and_reconnect(app: Any, fake_gui: int,
                                     monkeypatch: pytest.MonkeyPatch
                                     ) -> None:
    """Profile viewers can check and restart (not edit) queue tunnels."""
    _save_queue(fake_gui)
    calls = []
    monkeypatch.setattr(aq.apero_async, '_ensure_ssh_tunnel',
                        lambda params: calls.append(params))
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'spirou_main')})
    client = app.test_client()
    status = client.get('/api/monitor/apero-queue/status').get_json()
    assert status['queues']['q1']['alive'] is True
    url = '/api/monitor/apero-queue/q1/reconnect'
    alive = client.post(url, json=dict()).get_json()
    assert alive['alive'] is True and calls == []
    assert client.post(url, data='x').status_code == 415
    # a dead dashboard triggers a non-interactive start/verify
    _save_queue(1)
    down = client.post(url, json=dict()).get_json()
    assert down['success'] and down['alive'] is False and len(calls) == 1
    assert client.get('/api/admin/apero-queue/list').status_code == 403
    # users without access to the profile cannot see or reconnect it
    _as_user(monkeypatch, {'monitor.SPIROU'}, {('SPIROU', 'other')})
    status = client.get('/api/monitor/apero-queue/status').get_json()
    assert status['queues'] == dict()
    assert client.post(url, json=dict()).status_code == 404


def test_retry_dashboard_restarts_unresponsive_worker(
    app: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Retry should restart the supervisor worker through the active tunnel.

    :param app: Isolated ARI app.
    :param monkeypatch: Fixture for replacing the opener and permissions.
    :return: None.
    """
    _save_queue(18090)
    _as_user(monkeypatch, {aq.PERMISSION}, set())
    requests = []

    class Response:
        """Return a successful supervisor restart response."""

        status = 202

        def __enter__(self) -> 'Response':
            """Enter the response context."""
            return self

        def __exit__(self, *args: Any) -> None:
            """Exit the response context."""
            _ = args

        def read(self) -> bytes:
            """Return the supervisor restart marker."""
            return b'{"restarting":true}'

    class Opener:
        """Capture the retry request."""

        def open(self, req: Any, timeout: int) -> Response:
            """Capture one urllib request."""
            requests.append((req, timeout))
            return Response()

    monkeypatch.setattr(
        aq,
        'queue_status',
        lambda app, qdef: dict(local_port_open=True, gui_alive=False),
    )
    monkeypatch.setattr(aq, '_OPENER', Opener())
    client = app.test_client()
    response = client.post(
        '/api/admin/apero-queue/retry_dashboard',
        json=dict(name='q1'),
    )
    payload = response.get_json()
    assert response.status_code == 200
    assert payload['success']
    request, timeout = requests[0]
    assert request.full_url.endswith(':18090/api/shutdown')
    assert request.data == b'{"restart":true}'
    assert request.get_method() == 'POST'
    assert timeout == aq.RESTART_TIMEOUT


def test_retry_dashboard_requires_an_active_tunnel(
    app: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Retry should not call the supervisor when the tunnel is down.

    :param app: Isolated ARI app.
    :param monkeypatch: Fixture for replacing permissions and status.
    :return: None.
    """
    _save_queue(18090)
    _as_user(monkeypatch, {aq.PERMISSION}, set())
    monkeypatch.setattr(
        aq,
        'queue_status',
        lambda app, qdef: dict(local_port_open=False, gui_alive=False),
    )
    client = app.test_client()
    response = client.post(
        '/api/admin/apero-queue/retry_dashboard',
        json=dict(name='q1'),
    )
    assert response.status_code == 400
    assert 'SSH tunnel is not active' in response.get_json()['error']


def test_admin_api_requires_permission(app: Any,
                                       monkeypatch: pytest.MonkeyPatch
                                       ) -> None:
    """Only users with the setup permission can manage definitions."""
    monkeypatch.setattr(auth, 'load_apero_profiles', lambda **kw: dict(
        SPIROU=dict(p=dict(apero_version='0.8.001'))))
    client = app.test_client()
    _as_user(monkeypatch, {'monitor.SPIROU'}, set())
    assert client.get('/api/admin/apero-queue/list').status_code == 403
    _as_user(monkeypatch, {aq.PERMISSION}, set())
    body = dict(name='q2', ssh_config_host='h', local_port='18091',
                instrument='SPIROU', profile_id='p')
    saved = client.post('/api/admin/apero-queue/save', json=body)
    assert saved.get_json()['success']
    assert 'q2' in apero_queues.load_queues()
    bad = client.post('/api/admin/apero-queue/save', json=dict(name='x y'))
    assert bad.status_code == 400
