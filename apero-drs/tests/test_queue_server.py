#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Exercise queue recovery against real crashed and blocked workers."""
import http.client
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Iterator

import pytest

from apero import dev
from apero.tools.module.processing import drs_queue_server as queue_server


WORKER_CODE = '''
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == '/hang':
            threading.Event().wait()
        body = json.dumps(dict(pid=os.getpid(), busy=False,
                       config=os.environ.get('DRS_UCONFIG'))).encode()
        self.send_response(503 if self.path == '/fail' else 200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.do_GET()
        threading.Thread(target=self.server.shutdown, daemon=True).start()

port = int(os.environ['APERO_QUEUE_GUI_WORKER_PORT'])
server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
server.serve_forever()
server.server_close()
'''


def _request(server: queue_server.QueueServer, path: str,
             body: dict | None = None) -> tuple:
    """Request a public supervisor endpoint.

    :param server: Running queue supervisor.
    :param path: Public request path.
    :param body: POST payload or None for GET.
    :return: HTTP status, content type, cache policy and body.
    """
    connection = http.client.HTTPConnection(*server.server_address, timeout=2)
    try:
        method = 'GET' if body is None else 'POST'
        data = None if body is None else json.dumps(body)
        connection.request(method, path, data)
        response = connection.getresponse()
        return (response.status, response.getheader('Content-Type'),
                response.getheader('Cache-Control'), response.read())
    finally:
        connection.close()


def _wait_worker(server: queue_server.QueueServer, old_pid: int = 0) -> int:
    """Wait briefly for a fresh backend without fixed startup sleeps.

    :param server: Running supervisor.
    :param old_pid: Process ID which must have been replaced.
    :return: New responsive worker PID.
    """
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        # the supervisor holds requests while a worker starts: on a busy
        #   machine that can outlast the short client timeout, so retry
        try:
            status, _, _, body = _request(server, '/api/state')
        except TimeoutError:
            continue
        if status == 200 and json.loads(body)['pid'] != old_pid:
            return json.loads(body)['pid']
        threading.Event().wait(0.02)
    pytest.fail('Queue worker did not become ready')


def test_connection_tracker_distinguishes_hosts_and_profiles() -> None:
    """Count each host and configuration pair only once.

    :return: None.
    """
    tracker = queue_server.ConnectionTracker()
    events = []
    tracker.record('192.0.2.1', '/profile/a')
    tracker.callback = lambda host, config: events.append((host, config))
    tracker.record('192.0.2.1', '/profile/a')
    tracker.record('192.0.2.1', '/profile/a')
    tracker.record('192.0.2.2', '/profile/a')
    tracker.record('192.0.2.1', '/profile/b')
    assert events == [('192.0.2.1', '/profile/a'),
                      ('192.0.2.2', '/profile/a'),
                      ('192.0.2.1', '/profile/b')]


def test_connection_tracker_deduplicates_concurrent_requests() -> None:
    """Concurrent requests from one client generate just one event.

    :return: None.
    """
    tracker = queue_server.ConnectionTracker()
    events = []
    tracker.callback = lambda host, config: events.append((host, config))
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda index: tracker.record('192.0.2.1', '/profile'),
                      range(100)))
    assert events == [('192.0.2.1', '/profile')]


def test_connection_tracker_reports_active_clients_periodically(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Report each active origin and profile after its own interval.

    :param monkeypatch: Control the monotonic clock.
    :return: None.
    """
    clock = [0.0]
    monkeypatch.setattr(queue_server.time, 'monotonic', lambda: clock[0])
    tracker = queue_server.ConnectionTracker()
    events = []
    tracker.callback = lambda host, config: events.append((host, config))
    tracker.record('ri-a', '/profile/a')
    clock[0] = 100.0
    tracker.record('ri-b', '/profile/b')
    clock[0] = 299.0
    tracker.record('ri-a', '/profile/a')
    assert events == [('ri-a', '/profile/a'), ('ri-b', '/profile/b')]
    clock[0] = 300.0
    tracker.record('ri-a', '/profile/a')
    tracker.record('ri-a', '/profile/a')
    tracker.record('ri-b', '/profile/b')
    assert events == [('ri-a', '/profile/a'), ('ri-b', '/profile/b'),
                      ('ri-a', '/profile/a')]
    clock[0] = 400.0
    tracker.record('ri-b', '/profile/b')
    assert events[-1] == ('ri-b', '/profile/b')
    assert len(events) == 4


def test_profile_workers_have_isolated_environments(tmp_path: Path) -> None:
    """Workers use independent profile environments.

    :param tmp_path: Temporary profile directory.
    :return: None.
    """
    dev.get_base_params('SPIROU')
    command = [sys.executable, '-u', '-c', WORKER_CODE]
    profiles = [str(tmp_path / 'first'), str(tmp_path / 'second')]
    workers = [queue_server.ProfileWorker(command, path) for path in profiles]
    threads = []
    try:
        for worker in workers:
            worker.start_worker()
            thread = threading.Thread(target=worker.serve_forever, daemon=True)
            thread.start()
            threads.append(thread)
        for worker in workers:
            _wait_worker(worker)
        results = [json.loads(_request(worker, '/api/state')[3])
                   for worker in workers]
        assert [result['config'] for result in results] == profiles
        assert results[0]['pid'] != results[1]['pid']
    finally:
        for worker in workers:
            worker.shutdown()
            worker.finish_worker()
            worker.server_close()
        for thread in threads:
            thread.join(timeout=2)


def test_multi_profile_routes_select_workers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One listener routes each profile to its own worker.

    :param tmp_path: Temporary profile directory.
    :param monkeypatch: Isolated profile registry.
    :return: None.
    """
    dev.get_base_params('SPIROU')
    first = tmp_path / 'first'
    second = tmp_path / 'second'
    first.mkdir()
    second.mkdir()
    from apero.setup.gui import commands
    registry = tmp_path / 'profiles.ini'
    registry.write_text('first={0}\nsecond={1}\n'.format(first, second))
    monkeypatch.setattr(commands, 'PROFILE_FILE', str(registry))
    command = [sys.executable, '-u', '-c', WORKER_CODE]
    server = queue_server.MultiProfileServer(('127.0.0.1', 0), command,
                                             str(first))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        connections = []
        server.connection_tracker.callback = lambda host, config: (
            connections.append((host, config)))
        for path in (first, second):
            assert server.profile(str(path)).wait_worker_ready()
        assert _request(server, '/fail')[0] == 503
        assert connections == []
        first_result = json.loads(_request(server, '/api/state')[3])
        token = queue_server.profile_token(str(second))
        route = '/profiles/{0}/api/state'.format(token)
        second_result = json.loads(_request(server, route)[3])
        assert first_result['config'] == str(first)
        assert second_result['config'] == str(second)
        assert first_result['pid'] != second_result['pid']
        assert connections == [('127.0.0.1', str(first)),
                       ('127.0.0.1', str(second))]
        _request(server, route)
        assert len(connections) == 2
        profiles = json.loads(_request(server, '/api/profiles')[3])['profiles']
        assert profiles == [dict(name='first', config=str(first)),
                    dict(name='second', config=str(second))]
        profiles = json.loads(_request(server,
                          '/profiles/' + token + '/api/profiles')[3])
        assert len(profiles['profiles']) == 2
        assert len(connections) == 2
        registry.unlink()
        profiles = json.loads(_request(server, '/api/profiles')[3])['profiles']
        assert profiles == []
        assert _request(server, '/profiles/invalid!/api/state')[0] == 404
        status, _, _, body = _request(server, '/api/profile',
                                      dict(config=str(second)))
        assert status == 200
        assert json.loads(body)['path'] == '/profiles/{0}/'.format(token)
        assert _request(server, '/api/profile',
                        dict(config=str(tmp_path / 'missing')))[0] == 400
        restart = '/profiles/{0}/api/shutdown'.format(token)
        assert _request(server, restart, dict(restart=True))[0] == 202
        deadline = time.monotonic() + 10
        selected = server.profile(str(second))
        while time.monotonic() < deadline:
            if selected.worker.pid != second_result['pid']:
                break
            threading.Event().wait(0.02)
        assert selected.worker.pid != second_result['pid']
        assert server.profile(str(first)).worker.pid == first_result['pid']
        assert selected.wait_worker_ready()
        _request(server, route)
        assert len(connections) == 2
    finally:
        server.shutdown()
        server.finish_worker()
        server.server_close()
        thread.join(timeout=2)


def test_real_cli_with_development_profiles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Start the actual CLI with two disposable APERO development profiles.

    :param tmp_path: Temporary test directory.
    :param monkeypatch: Isolated environment overrides.
    :return: None.
    """
    monkeypatch.delenv('DRS_UCONFIG', raising=False)
    first = dev.get_uconfig_path('SPIROU')
    monkeypatch.delenv('DRS_UCONFIG', raising=False)
    second = dev.get_uconfig_path('NIRPS_HE')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    script = Path(__file__).parents[1] / 'apero/tools/recipes/bin'
    script = script / 'apero_queue.py'
    command = [sys.executable, str(script), 'gui', '--headless',
               '--allprofiles', '--port', str(port)]
    environment = os.environ.copy()
    environment['DRS_UCONFIG'] = first
    environment['HOME'] = str(tmp_path)
    environment.pop(queue_server.WORKER_PORT_ENV, None)
    registry_dir = tmp_path / '.apero'
    registry_dir.mkdir()
    registry = registry_dir / 'profiles.ini'
    registry.write_text('first={0}\nsecond={1}\n'.format(first, second))
    logfile = tmp_path / 'queue.log'
    with logfile.open('w') as output:
        process = subprocess.Popen(command, env=environment,
                                   stdout=output, stderr=output)
        try:
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    pytest.fail(logfile.read_text())
                try:
                    connection = http.client.HTTPConnection(
                        '127.0.0.1', port, timeout=5)
                    connection.request('GET', '/api/profile_identity')
                    response = connection.getresponse()
                    data = json.loads(response.read())
                    connection.close()
                    if response.status == 200:
                        break
                except (OSError, ValueError):
                    threading.Event().wait(0.1)
            else:
                pytest.fail('Queue GUI did not start: ' + logfile.read_text())
            assert data['config'] == first
            assert data['instrument'] == 'SPIROU'
            startup = logfile.read_text()
            assert startup.count('Queue: Registered profiles from') == 1
            assert str(registry) in startup
            assert 'first = ' + first in startup
            assert 'second = ' + second in startup
            assert 'APERO Profiles > Queue host DRS_UCONFIG' in startup
            first_message = ('Queue: Client 127.0.0.1 connected to '
                             'DRS_UCONFIG ' + first)
            assert startup.count(first_message) == 1
            token = queue_server.profile_token(second)
            connection = http.client.HTTPConnection('127.0.0.1', port,
                                                     timeout=90)
            connection.request('GET', '/')
            response = connection.getresponse()
            page = response.read().decode('utf-8')
            assert response.status == 200
            assert 'value="{0}"'.format(first) in page
            assert 'id="profile-config"' in page
            assert 'id="profile-select"' in page
            assert 'APERO Profiles' in page
            connection.close()
            connection = http.client.HTTPConnection('127.0.0.1', port,
                                                     timeout=90)
            connection.request('GET', '/api/profiles')
            response = connection.getresponse()
            discovered = json.loads(response.read())['profiles']
            assert discovered == [dict(name='first', config=first),
                                  dict(name='second', config=second)]
            connection.close()
            connection = http.client.HTTPConnection('127.0.0.1', port,
                                                     timeout=90)
            payload = json.dumps(dict(config=second))
            connection.request('POST', '/api/profile', payload)
            response = connection.getresponse()
            selected = json.loads(response.read())
            assert selected['path'] == '/profiles/' + token + '/'
            connection.close()
            connection = http.client.HTTPConnection('127.0.0.1', port,
                                                     timeout=90)
            path = '/profiles/' + token + '/api/profile_identity'
            connection.request('GET', path)
            response = connection.getresponse()
            data = json.loads(response.read())
            connection.close()
            assert response.status == 200, logfile.read_text()
            assert data['config'] == second
            assert data['instrument'] == 'NIRPS_HE'
            startup = logfile.read_text()
            second_message = ('Queue: Client 127.0.0.1 connected to '
                              'DRS_UCONFIG ' + second)
            assert startup.count(second_message) == 1
            assert startup.count(first_message) == 1
            assert startup.count('Queue: Registered profiles from') == 1
            paths = ['/api/state', '/profiles/' + token + '/api/state']
            for path in paths + paths:
                connection = http.client.HTTPConnection(
                    '127.0.0.1', port, timeout=30)
                connection.request('GET', path,
                                   headers={'X-Apero-Ri-Host': 'ari.example'})
                assert connection.getresponse().status == 200
                connection.close()
            startup = logfile.read_text()
            prefix = ('Queue: Client 127.0.0.1 [APERO RI: ari.example] '
                      'connected to DRS_UCONFIG ')
            assert startup.count(prefix + first) == 1
            assert startup.count(prefix + second) == 1
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


@pytest.fixture
def server() -> Iterator[queue_server.QueueServer]:
    """Run an isolated supervisor with a small synthetic queue worker.

    :return: Supervisor with a disposable child process.
    """
    dev.get_base_params('SPIROU')
    command = [sys.executable, '-u', '-c', WORKER_CODE]
    instance = queue_server.QueueServer(('127.0.0.1', 0), command)
    instance.start_worker()
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        _wait_worker(instance)
        yield instance
    finally:
        instance.shutdown()
        instance.server_close()
        with instance.worker_lock:
            instance.stop_worker()
        thread.join(timeout=2)


def test_single_profile_reports_success_once(
    server: queue_server.QueueServer,
) -> None:
    """Count successful single-profile requests, not failures or polling.

    :param server: Isolated running queue supervisor.
    :return: None.
    """
    events = []
    server.connection_tracker.callback = lambda host, config: (
        events.append((host, config)))
    assert _request(server, '/fail')[0] == 503
    assert events == []
    assert _request(server, '/api/state')[0] == 200
    assert _request(server, '/api/state')[0] == 200
    assert events == [('127.0.0.1', server.config)]


def test_ri_and_local_connections_are_reported_separately(
    server: queue_server.QueueServer,
) -> None:
    """Do not suppress RI when a local connection used the same IP.

    :param server: Isolated running queue supervisor.
    :return: None.
    """
    events = []
    server.connection_tracker.callback = lambda host, config: (
        events.append((host, config)))
    assert _request(server, '/api/state')[0] == 200
    for _ in range(2):
        connection = http.client.HTTPConnection(*server.server_address,
                                                 timeout=2)
        try:
            headers = {'X-Apero-Ri-Host': 'ari.example'}
            connection.request('GET', '/api/state', headers=headers)
            assert connection.getresponse().status == 200
        finally:
            connection.close()
    assert events == [('127.0.0.1', server.config),
                      ('127.0.0.1 [APERO RI: ari.example]', server.config)]


def test_ri_host_label_requires_loopback_and_valid_hostname() -> None:
    """Ignore untrusted or malformed RI hostname headers.

    :return: None.
    """
    handler = queue_server.QueueRecoveryHandler.__new__(
        queue_server.QueueRecoveryHandler)
    handler.client_address = ('192.0.2.1', 1234)
    handler.headers = http.client.HTTPMessage()
    handler.headers['X-Apero-Ri-Host'] = 'ari.example'
    assert handler._client_label() == '192.0.2.1'
    handler.client_address = ('127.0.0.1', 1234)
    handler.headers.replace_header('X-Apero-Ri-Host', 'invalid hostname')
    assert handler._client_label() == '127.0.0.1'


def test_single_profile_reports_distinct_client_ips(
    server: queue_server.QueueServer,
) -> None:
    """Use the actual peer IP rather than a forwarded request header.

    :param server: Isolated running queue supervisor.
    :return: None.
    """
    events = []
    server.connection_tracker.callback = lambda host, config: (
        events.append((host, config)))
    assert _request(server, '/api/state')[0] == 200
    address = ('127.0.0.2', 0)
    connection = http.client.HTTPConnection(*server.server_address, timeout=2,
                                             source_address=address)
    try:
        try:
            connection.request('GET', '/api/state',
                               headers={'X-Forwarded-For': '192.0.2.1'})
        except OSError:
            pytest.skip('A second loopback address is unavailable')
        assert connection.getresponse().status == 200
        assert events == [('127.0.0.1', server.config),
                          ('127.0.0.2', server.config)]
    finally:
        connection.close()


def test_logging_failure_does_not_break_queue(
    server: queue_server.QueueServer,
) -> None:
    """Keep the queue responsive if reporting a connection fails.

    :param server: Isolated running queue supervisor.
    :return: None.
    """
    def fail(host: str, config: str) -> None:
        """Simulate a logging failure."""
        raise OSError('logging unavailable')

    server.connection_tracker.callback = fail
    assert _request(server, '/api/state')[0] == 200
    assert not server.connection_tracker.seen
    events = []
    server.connection_tracker.callback = lambda host, config: (
        events.append((host, config)))
    assert _request(server, '/api/state')[0] == 200
    assert events == [('127.0.0.1', server.config)]


def test_restart_after_crash(server: queue_server.QueueServer,
                             tmp_path: Path) -> None:
    """Recovery survives a crashed worker and preserves queue files.

    :param server: Isolated running supervisor.
    :param tmp_path: Temporary queue data directory.
    :return: None.
    """
    marker = tmp_path / 'task.yaml'
    marker.write_text('state: pending\n')
    port = server.server_address[1]
    old_pid = server.worker.pid
    server.worker.kill()
    server.worker.wait(timeout=2)
    status, ctype, cache, body = _request(server, '/')
    assert status == 503
    assert ctype == 'text/html'
    assert cache == 'no-store'
    assert b'Restart server' in body
    assert b'api/shutdown' in body
    status, _, _, body = _request(server, '/api/shutdown', dict(restart=True))
    assert status == 202
    assert json.loads(body)['restarting']
    assert _wait_worker(server, old_pid) != old_pid
    assert server.server_address[1] == port
    assert marker.read_text() == 'state: pending\n'
    assert os.getsid(server.worker.pid) == server.worker.pid


def test_shutdown_bounds_acknowledged_but_ignored_request(
    server: queue_server.QueueServer, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An HTTP shutdown acknowledgement does not justify an unbounded wait.

    :param server: Supervisor with a real worker process.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    monkeypatch.setattr(queue_server, 'WORKER_STOP_TIMEOUT', 0.1)
    monkeypatch.setattr(server, 'worker_request', lambda *args: dict())
    worker = server.worker
    server.finish_worker()
    assert worker.poll() is not None
    server.restart_worker()
    assert server.worker is worker
    assert server.closing.is_set()


def test_shutdown_does_not_wait_forever_for_restart_lock(
    server: queue_server.QueueServer, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Shutdown can terminate the worker while a restart holds its lock.

    :param server: Supervisor with a real worker process.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    monkeypatch.setattr(queue_server, 'WORKER_STOP_TIMEOUT', 0.1)
    with server.worker_lock:
        server.finish_worker()
    assert server.worker.poll() is not None


def test_stop_tolerates_kill_timeout(
    server: queue_server.QueueServer, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Even a worker stuck after SIGKILL cannot trap supervisor cleanup.

    :param server: Running supervisor.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    class StuckWorker:
        """Simulate a process stuck in uninterruptible filesystem I/O."""

        def poll(self) -> None:
            return None

        def terminate(self) -> None:
            pass

        def kill(self) -> None:
            pass

        def wait(self, timeout: float) -> None:
            raise subprocess.TimeoutExpired('worker', timeout)

    with monkeypatch.context() as context:
        context.setattr(server, 'worker', StuckWorker())
        server.stop_worker()


def test_interrupt_during_shutdown_stops_worker(
    server: queue_server.QueueServer, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Another Ctrl+C during cleanup escalates instead of abandoning it.

    :param server: Supervisor with a real worker process.
    :param monkeypatch: Runtime overrides.
    :return: None.
    """
    def interrupt(*args: object) -> dict:
        """Simulate Ctrl+C while contacting the private worker."""
        raise KeyboardInterrupt

    monkeypatch.setattr(server, 'worker_request', interrupt)
    server.finish_worker()
    assert server.worker.poll() is not None
    assert server.worker_lock.acquire(blocking=False)
    server.worker_lock.release()


def test_shutdown_preserves_independent_task(
    server: queue_server.QueueServer,
) -> None:
    """Closing the dashboard does not stop independent recipe processes.

    :param server: Supervisor with a real worker process.
    :return: None.
    """
    task_code = 'import threading; threading.Event().wait()'
    task = subprocess.Popen([sys.executable, '-c', task_code])
    try:
        server.finish_worker()
        assert server.worker.poll() is not None
        assert task.poll() is None
    finally:
        task.terminate()
        task.wait(timeout=2)


def test_restart_with_blocked_request(server: queue_server.QueueServer) -> None:
    """A blocked data request cannot block the independent restart route.

    :param server: Isolated running supervisor.
    :return: None.
    """
    connection = http.client.HTTPConnection(*server.server_address, timeout=2)
    connection.request('GET', '/hang')
    old_pid = server.worker.pid
    try:
        status, _, _, _ = _request(server, '/api/shutdown', dict(restart=True))
        assert status == 202
        assert _wait_worker(server, old_pid) != old_pid
    finally:
        connection.close()


def test_restart_does_not_stop_independent_task(
    server: queue_server.QueueServer,
) -> None:
    """Worker replacement does not signal separately running tasks.

    :param server: Isolated running supervisor.
    :return: None.
    """
    task_code = 'import threading; threading.Event().wait()'
    task = subprocess.Popen([sys.executable, '-c', task_code])
    try:
        old_pid = server.worker.pid
        _request(server, '/api/shutdown', dict(restart=True))
        _wait_worker(server, old_pid)
        assert task.poll() is None
    finally:
        task.terminate()
        task.wait(timeout=2)

def test_first_request_waits_for_slow_worker_start() -> None:
    """The first page load waits for a worker that is still importing.

    The browser is opened as soon as the worker process starts, before it
    listens on its private port; this must not show the recovery page.

    :return: None.
    """
    dev.get_base_params('SPIROU')
    # simulate slow imports before the worker binds its port
    slow_code = 'import time; time.sleep(1)\n' + WORKER_CODE
    command = [sys.executable, '-u', '-c', slow_code]
    instance = queue_server.QueueServer(('127.0.0.1', 0), command)
    instance.start_worker()
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        # first request is sent while the worker is not yet listening
        status, _, _, body = _request(instance, '/api/state')
        assert status == 200
        assert json.loads(body)['pid'] == instance.worker.pid
        assert instance.worker_ready.is_set()
    finally:
        instance.shutdown()
        instance.server_close()
        with instance.worker_lock:
            instance.stop_worker()
        thread.join(timeout=2)
