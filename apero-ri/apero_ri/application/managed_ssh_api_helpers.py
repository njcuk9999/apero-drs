#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Authenticated administration of ARI-owned SSH machines."""
from __future__ import annotations

import socket
import subprocess
import threading
import time
import traceback
import uuid
from typing import Any

from flask import jsonify, request, session

from aperocore.drs_lang import textentry
from aperocore.drs_lang.tables.default_text import SSH_MACHINE_UI_TEXT

from apero_ri.core import auth
from apero_ri.core import managed_ssh as machines
from apero_ri.core import permissions
from apero_ri.core import sshfs_interactive

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.application.managed_ssh_api_helpers'
PERMISSION = 'manage.admin.ssh_setup'
_OWNERS = dict()
_TEST_JOBS = dict()
_LOCK = threading.Lock()

# =============================================================================
# Define functions
# =============================================================================
def api(app: Any, action: str) -> Any:
    """Dispatch permission-checked machine actions without exposing secrets.

    :param app: ARI Flask application.
    :param action: Fixed operation name from the route.
    :return: JSON response and optional HTTP status.
    """
    user = auth.get_effective_user(session)
    if not user:
        return jsonify(ok=False, error='ssh_login_required'), 401
    granted = permissions.resolve_user_permissions(user['groups'],
                                                    app.ari_groups)
    consumer = {'manage.admin.sshfs_setup', 'manage.admin.database_setup',
                'manage.admin.apero_queue_setup'}
    allowed = PERMISSION in granted
    if not allowed and not (action == 'options' and consumer & set(granted)):
        return jsonify(ok=False, error='ssh_forbidden'), 403
    read_actions = ('list', 'options', 'aliases', 'server_keys')
    if action not in read_actions and request.method != 'POST':
        return jsonify(ok=False, error='ssh_post_required'), 405
    body = request.get_json(silent=True) or dict()
    if not isinstance(body, dict):
        return jsonify(ok=False, error='ssh_invalid_request'), 400
    try:
        return _dispatch(action, body, str(user['username']))
    except (ValueError, KeyError, TypeError, StopIteration) as error:
        code = str(error)
        if code not in SSH_MACHINE_UI_TEXT:
            code = 'ssh_invalid_request'
        message = str(textentry('SSH_MACHINE_' + code))
        return jsonify(ok=False, error=code, message=message), 400
    except (OSError, subprocess.SubprocessError):
        message = str(textentry('SSH_MACHINE_ssh_operation_failed'))
        return jsonify(ok=False, error='ssh_operation_failed',
                   message=message), 400
    except Exception:
        reference = uuid.uuid4().hex[:12]
        message = str(textentry('SSH_MACHINE_ssh_operation_failed'))
        app.logger.exception('%s action=%s reference=%s',
                             message, action, reference)
        return jsonify(ok=False, error='ssh_operation_failed',
                       message=message, reference=reference), 500


def _dispatch(action: str, body: dict, username: str) -> Any:
    """Execute a whitelisted operation after authentication.

    :param action: Fixed action name.
    :param body: Parsed JSON object.
    :param username: Session owner for interactive actions.
    :return: JSON response.
    """
    name = str(body.get('name', ''))
    if action == 'aliases':
        return jsonify(ok=True, aliases=machines.legacy_aliases())
    if action == 'server_keys':
        return jsonify(ok=True, keys=machines.server_keys())
    if action == 'options':
        rows = [dict(name=name, alias=machines.alias(name))
                for name in sorted(machines.load()['connections'])]
        return jsonify(ok=True, machines=rows)
    if action == 'list':
        rows = [machines.setup_details(name)
                for name in sorted(machines.load()['connections'])]
        ui = {key: str(textentry('SSH_MACHINE_' + key))
              for key in SSH_MACHINE_UI_TEXT}
        return jsonify(ok=True, machines=rows, server=socket.gethostname(),
                       consumers=machines.inventory(), ui=ui)
    if action == 'link':
        machines.link_consumer(str(body.get('kind', '')),
                               str(body.get('consumer', '')), name)
        return jsonify(ok=True)
    if action == 'save':
        records = machines.load()['connections']
        records[name] = body.get('machine') or dict()
        machines.save(records)
        return jsonify(ok=True)
    if action == 'delete':
        machines.delete_machine(name)
        return jsonify(ok=True)
    if action == 'preview':
        return jsonify(ok=True, preview=machines.migration_preview(name))
    if action == 'migrate':
        result = machines.migrate(name, copy_key=bool(body.get('copy_key')))
        if body.get('copy_trust'):
            preview = machines.migration_preview(name)
            for record in preview['machines']:
                machine = record['source_alias']
                machines.reuse_local_trust(machine)
        return jsonify(ok=True, **result)
    if action == 'test':
        result = machines.test_machine(name)
        return jsonify(ok=True, result=result)
    if action == 'test_start':
        machines.command(name)
        now = time.monotonic()
        job = uuid.uuid4().hex
        with _LOCK:
            expired = [key for key, value in _TEST_JOBS.items()
                       if now - value['created_at'] > 1200]
            for key in expired:
                _TEST_JOBS.pop(key, None)
            if len(_TEST_JOBS) >= 20:
                raise ValueError('ssh_test_busy')
            _TEST_JOBS[job] = dict(owner=username, created_at=now,
                                   finished=False)
        from flask import current_app

        application = current_app._get_current_object()
        worker = threading.Thread(target=_test_worker,
                                  args=(application, job, name), daemon=True)
        worker.start()
        return jsonify(ok=True, job=job)
    if action == 'test_poll':
        job = str(body.get('job', ''))
        with _LOCK:
            record = _TEST_JOBS.get(job)
            if not record or record['owner'] != username:
                raise ValueError('ssh_session_forbidden')
            result = dict(record)
            result.pop('owner')
            result.pop('created_at')
            if record['finished']:
                _TEST_JOBS.pop(job, None)
        return jsonify(ok=True, **result)
    if action == 'generate':
        return jsonify(ok=True, public_key=machines.generate_key(name))
    if action == 'import':
        _require_secure()
        machines.import_key(name, str(body.get('private_key', '')))
        return jsonify(ok=True)
    if action == 'import_server':
        _require_secure()
        machines.import_server_key(name, str(body.get('path', '')))
        return jsonify(ok=True)
    if action in ('trust', 'authorize', 'master'):
        _require_secure()
        command = machines.session_command(name, action)
        result = sshfs_interactive.start_session('managed_ssh', command)
        if result.get('ok'):
            with _LOCK:
                _OWNERS[result['token']] = username
        return jsonify(**result)
    if action in ('poll', 'send', 'close'):
        _require_secure()
        token = str(body.get('token', ''))
        with _LOCK:
            if _OWNERS.get(token) != username:
                raise ValueError('ssh_session_forbidden')
        if action == 'send':
            value = str(body.get('input', ''))
            if len(value) > 4096:
                raise ValueError('ssh_invalid_request')
            result = sshfs_interactive.send_input(token, value)
        elif action == 'poll':
            result = sshfs_interactive.poll_session(token)
        else:
            result = sshfs_interactive.close_session(token)
            with _LOCK:
                _OWNERS.pop(token, None)
        return jsonify(**result)
    raise ValueError('ssh_invalid_action')


def _test_worker(app: Any, job: str, name: str) -> None:
    """Complete a diagnostic independently of reverse-proxy HTTP deadlines.

    :param app: Application owning the server-side logger.
    :param job: Opaque owner-bound diagnostic job.
    :param name: Machine to test from this ARI server.
    :return: None. Updates the in-memory job after diagnostics finish.
    """
    try:
        result = dict(result=machines.test_machine(name))
    except ValueError as error:
        code = str(error)
        if code not in SSH_MACHINE_UI_TEXT:
            code = 'ssh_operation_failed'
        result = dict(error=code)
    except Exception:
        reference = uuid.uuid4().hex[:12]
        app.logger.exception('managed_ssh action=test reference=%s', reference)
        failure = traceback.format_exc()
        saved = machines.record_test_failure(name, reference, failure)
        result = dict(error='ssh_operation_failed', reference=reference,
                      result=saved)
    with _LOCK:
        if job in _TEST_JOBS:
            _TEST_JOBS[job].update(result, finished=True)


def _require_secure() -> None:
    """Reject credential entry over nonlocal plaintext HTTP.

    :return: None.
    :raises ValueError: HTTPS is required for a nonlocal request.
    """
    local_host = request.host.split(':')[0] in ('localhost', '127.0.0.1')
    local = request.remote_addr in ('127.0.0.1', '::1') and local_host
    if not request.is_secure and not local:
        raise ValueError('ssh_https_required')


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================