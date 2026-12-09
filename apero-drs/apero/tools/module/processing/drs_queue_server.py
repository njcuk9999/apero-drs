#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Keep queue dashboard recovery independent of its worker process.

The supervisor (public port, worker restart, recovery page) is the generic
gui supervisor shared with other guis (aperocore.gui.server); this module
adds the APERO queue worker variable and the recovery page texts from the
language database.
"""
import base64
import ipaddress
import json
import os
import re
import socket
import subprocess
import threading
import time
from http.server import ThreadingHTTPServer
from typing import Callable, Dict, List, Optional, Tuple, cast
from urllib.parse import urlsplit

from aperocore.base import base
from aperocore import drs_lang
from aperocore.gui import server as gui_server

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.processing.drs_queue_server'
__version__ = base.__version__
__date__ = base.__date__
__authors__ = base.__authors__
# environment variable telling the dashboard worker its private port
WORKER_PORT_ENV = 'APERO_QUEUE_GUI_WORKER_PORT'
RI_HOST_HEADER = 'X-Apero-Ri-Host'
RI_HOST_PATTERN = re.compile(r'^[A-Za-z0-9._-]{1,253}$')
CONNECTION_REPORT_INTERVAL = 5 * 60
# the shared supervisor settings (see aperocore.gui.server)
REQUEST_TIMEOUT = gui_server.REQUEST_TIMEOUT
WORKER_STOP_TIMEOUT = gui_server.WORKER_STOP_TIMEOUT
# the recovery request handler (see aperocore.gui.server)
RecoveryHandler = gui_server.RecoveryHandler
textentry = drs_lang.textentry


# =============================================================================
# Define classes
# =============================================================================
class ConnectionTracker:
    """Periodically report successful client and profile pairs."""

    def __init__(self) -> None:
        """Initialize an inactive, thread-safe connection tracker.

        :return: None.
        """
        self.callback: Optional[Callable[[str, str], None]] = None
        self.seen: Dict[Tuple[str, str], float] = dict()
        self.lock = threading.Lock()

    def record(self, host: str, config: str) -> None:
        """Report a client and configuration pair at most every five minutes.

        :param host: Socket IP and optional RI-reported hostname.
        :param config: Worker DRS_UCONFIG directory.
        :return: None.
        """
        with self.lock:
            key = (host, config)
            now = time.monotonic()
            last_report = self.seen.get(key)
            if self.callback is None:
                return
            if last_report is not None:
                if now - last_report < CONNECTION_REPORT_INTERVAL:
                    return
            self.callback(host, config)
            self.seen[key] = now


class QueueServer(gui_server.SupervisorServer):
    """Supervise a disposable dashboard behind a stable public HTTP port."""

    def __init__(self, address: Tuple[str, int], command: List[str]) -> None:
        """Bind the public listener without starting the worker.

        :param address: Public bind host and port.
        :param command: Original queue command, including its interpreter.
        :return: None.
        """
        # recovery page texts come from the language database
        skwargs = dict(worker_env=WORKER_PORT_ENV, title='APERO Queue',
                       down_message=textentry('40-513-00044'),
                       restart_label=textentry('40-513-00045'),
                       restart_prompt=textentry('40-513-00046'))
        super().__init__(address, command, **skwargs)
        self.RequestHandlerClass = QueueRecoveryHandler
        self.config = os.environ.get('DRS_UCONFIG', '')
        self.connection_tracker = ConnectionTracker()


class ProfileWorker(QueueServer):
    """Supervise one worker with an isolated APERO configuration."""

    def __init__(self, command: List[str], config: str) -> None:
        """Create a private profile supervisor.

        :param command: Command used to start the dashboard worker.
        :param config: Absolute DRS_UCONFIG directory on the queue host.
        :return: None.
        """
        super().__init__(('127.0.0.1', 0), command)
        self.config = config

    def start_worker(self) -> None:
        """Start the worker with its own profile environment.

        :return: None.
        """
        if self.closing.is_set():
            return
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            self.backend_port = probe.getsockname()[1]
        self.worker_ready.clear()
        environment = os.environ.copy()
        environment[self.worker_env] = str(self.backend_port)
        environment['DRS_UCONFIG'] = self.config
        environment['APERO_QUEUE_ALL_PROFILES'] = '1'
        self.worker = subprocess.Popen(self.command, env=environment,
                           start_new_session=True)
        if self.closing.is_set():
            self.stop_worker()


def profile_token(config: str) -> str:
    """Encode a profile path as a URL component.

    :param config: Absolute configuration directory.
    :return: URL-safe profile identifier.
    """
    return base64.urlsafe_b64encode(config.encode('utf-8')).decode().rstrip('=')


class MultiProfileServer(ThreadingHTTPServer):
    """Route one listener to independent profile workers."""

    def __init__(self, address: Tuple[str, int], command: List[str],
                 default_config: str) -> None:
        """Initialize the multi-profile listener.

        :param address: Public bind host and port.
        :param command: Command used to start dashboard workers.
        :param default_config: Initial DRS_UCONFIG directory.
        :return: None.
        """
        super().__init__(address, MultiProfileHandler)
        self.command = command
        self.default_config = os.path.realpath(default_config)
        self.profiles = dict()
        self.profiles_lock = threading.Lock()
        self.closing = False
        self.connection_tracker = ConnectionTracker()

    def profile(self, config: str) -> ProfileWorker:
        """Get or start the worker for a configuration directory.

        :param config: Absolute DRS_UCONFIG directory.
        :return: Profile worker supervisor.
        :raises ValueError: If the directory is invalid or closing.
        """
        if not os.path.isabs(config) or not os.path.isdir(config):
            raise ValueError('Invalid DRS_UCONFIG directory')
        config = os.path.realpath(config)
        with self.profiles_lock:
            if self.closing:
                raise ValueError('Queue server is closing')
            if config not in self.profiles:
                worker = ProfileWorker(self.command, config)
                try:
                    worker.start_worker()
                except Exception:
                    worker.server_close()
                    raise
                self.profiles[config] = worker
            return self.profiles[config]

    def start_worker(self) -> None:
        """Start the default profile worker.

        :return: None.
        """
        self.profile(self.default_config)

    def worker_request(self, path: str, body: object = None) -> dict:
        """Send a lifecycle request to the default profile worker.

        :param path: Worker API path.
        :param body: JSON body or None.
        :return: Decoded worker response.
        """
        return self.profile(self.default_config).worker_request(path, body)

    def finish_worker(self) -> None:
        """Stop all profile workers without stopping their queue tasks.

        :return: None.
        """
        with self.profiles_lock:
            self.closing = True
            workers = list(self.profiles.values())
        for worker in workers:
            worker.finish_worker()
            worker.server_close()


class QueueRecoveryHandler(gui_server.RecoveryHandler):
    """Track successful dashboard responses without logging polling."""

    def _client_label(self) -> str:
        """Describe the socket peer and an optional RI-reported hostname.

        :return: Client label for connection logging, not authentication.
        """
        peer = self.client_address[0]
        hostname = self.headers.get(RI_HOST_HEADER, '')
        try:
            loopback = ipaddress.ip_address(peer).is_loopback
        except ValueError:
            loopback = False
        if loopback and RI_HOST_PATTERN.fullmatch(hostname):
            return '{0} [APERO RI: {1}]'.format(peer, hostname)
        return peer

    def _proxy(self, body: bytes = b'') -> None:
        """Forward a request and track a successful worker response.

        :param body: Encoded POST body, empty for GET.
        :return: None.
        """
        self._tracking_response = True
        try:
            super()._proxy(body)
        finally:
            self._tracking_response = False

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        """Send a response and record a successful proxied connection.

        :param code: HTTP response status.
        :param body: Encoded response body.
        :param ctype: Response content type.
        :return: None.
        """
        if getattr(self, '_tracking_response', False) and 200 <= code < 300:
            worker = cast(QueueServer, self.server)
            tracker = getattr(self, '_connection_tracker', None)
            if tracker is None:
                tracker = worker.connection_tracker
            try:
                tracker.record(self._client_label(), worker.config)
            except Exception:
                pass
        super()._send(code, body, ctype)


class MultiProfileHandler(QueueRecoveryHandler):
    """Select a profile before forwarding to its existing recovery handler."""

    def _select_profile(self) -> Tuple[MultiProfileServer, ProfileWorker]:
        """Resolve and strip the optional profile prefix.

        :return: Public server and selected profile worker.
        :raises ValueError: If the profile URL is invalid.
        """
        public = cast(MultiProfileServer, self.server)
        parsed = urlsplit(self.path)
        path = parsed.path
        config = public.default_config
        if path.startswith('/profiles/'):
            parts = path.split('/', 3)
            if len(parts) != 4 or not parts[2] or len(parts[2]) > 4096:
                raise ValueError('Invalid profile URL')
            token = parts[2]
            try:
                encoded = token + '=' * (-len(token) % 4)
                config = base64.b64decode(encoded, altchars=b'-_',
                                          validate=True).decode('utf-8')
            except (ValueError, UnicodeError) as error:
                raise ValueError('Invalid profile URL') from error
            path = '/' + parts[3]
        self.path = path + ('?' + parsed.query if parsed.query else '')
        return public, public.profile(config)

    def do_GET(self) -> None:
        """Forward reads to the selected profile.

        :return: None.
        """
        try:
            public, self.server = self._select_profile()
            self._connection_tracker = public.connection_tracker
        except (ValueError, OSError):
            self._send(404, b'{}', 'application/json')
            return
        if urlsplit(self.path).path == '/api/profiles':
            from apero.setup.gui import commands
            try:
                profiles = commands.read_profiles()
            except (OSError, UnicodeError):
                self._send(503, b'{}', 'application/json')
                return
            rows = [dict(name=name, config=path)
                    for name, path in profiles.items()]
            self._send(200, json.dumps(dict(profiles=rows)).encode('utf-8'),
                       'application/json')
            return
        self._proxy()

    def do_POST(self) -> None:
        """Handle profile selection and profile-scoped dashboard actions.

        :return: None.
        """
        public = cast(MultiProfileServer, self.server)
        self.connection.settimeout(REQUEST_TIMEOUT)
        try:
            length = int(self.headers.get('Content-Length', 0))
            if length < 0 or length > 1024 * 1024:
                raise ValueError('Invalid request length')
            body = self.rfile.read(length)
            form = json.loads(body or b'{}')
            if not isinstance(form, dict):
                raise ValueError('Invalid request')
            _, worker = self._select_profile()
        except (ValueError, OSError):
            self._send(400, b'{}', 'application/json')
            return
        path = urlsplit(self.path).path
        if path == '/api/profile':
            config = form.get('config')
            if not isinstance(config, str):
                self._send(400, b'{}', 'application/json')
                return
            try:
                worker = public.profile(config)
            except (ValueError, OSError):
                self._send(400, b'{}', 'application/json')
                return
            path = '/profiles/' + profile_token(worker.config) + '/'
            result = dict(path=path)
            self._send(200, json.dumps(result).encode(), 'application/json')
            return
        self.server = worker
        self._connection_tracker = public.connection_tracker
        if path == '/api/shutdown':
            if form.get('restart') is True:
                with worker.worker_lock:
                    if not worker.restarting:
                        worker.restarting = True
                        thread = threading.Thread(target=worker.restart_worker,
                                                  daemon=True)
                        thread.start()
                self._send(202, b'{"restarting":true}', 'application/json')
            else:
                self._send(202, b'{}', 'application/json')
                threading.Thread(target=public.shutdown, daemon=True).start()
            return
        self._proxy(body)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
