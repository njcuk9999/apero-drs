"""Tests for the queue GUI Info tab and its shared ARI docs include."""
import html as html_mod
import http.client
import json
import os
import re
import subprocess
import threading
import webbrowser
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
from typing import Any

import pytest

from aperocore import drs_lang
from aperocore.drs_lang.tables import default_text
from apero import dev
from apero.tools.module.documentation import ari_docs
from apero.tools.module.processing import drs_queue_gui


def test_generate_forwards_validation_cores(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """Generate exposes registered validation and worker-count options.

    :param monkeypatch: Isolated available run-file list.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    options = {option['name']: option for option in
               drs_queue_gui.get_processing_options(params)}
    assert 'cores' in options
    assert 'process' in options['validation_mpmode']['options']
    monkeypatch.setattr(drs_queue_gui, 'list_runfiles',
                        lambda params: ['test.yaml'])
    command = drs_queue_gui.build_generate_command(
        params, 'test.yaml', dict(cores=4, validation_mpmode='process'))
    assert '--queue_mode' in command
    assert '--cores=4' in command
    assert '--validation_mpmode=process' in command
    with pytest.raises(ValueError, match='invalid value'):
        drs_queue_gui.build_generate_command(
            params, 'test.yaml', dict(validation_mpmode='invalid'))


def test_queue_action_rejects_traversal() -> None:
    """Queue actions cannot use a queue ID to leave their profile.

    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    state = drs_queue_gui.GuiState()
    result = drs_queue_gui.action_queue(params, state, 'stop_to_failed',
                                         'group/../../other/run.yaml')
    assert not result['success']
    assert result['stopped'] == 0


def test_stream_options_reach_all_gui_queue_actions(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """Run, Batch and Chain forward the selected stream values."""
    params = dev.get_base_params('SPIROU')
    calls = []

    def start_action(name: str, callback: Any,
                     args: tuple) -> bool:
        """Execute a GUI action synchronously in this test."""
        callback(*args)
        return True

    state = SimpleNamespace(cancel=None, add_message=lambda *args: None,
                            start_action=start_action)
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'local_runs_blocked',
                        lambda params: False)

    def run_queue(*args: Any, **kwargs: Any) -> dict:
        """Capture run settings and return a queue summary."""
        calls.append(('run', kwargs['stream_progress'],
                      kwargs['stream_plots']))
        return dict(message='run complete')

    def batch_queue(*args: Any, **kwargs: Any) -> dict:
        """Capture batch settings and return an empty script list."""
        calls.append(('batch', kwargs['stream_progress'],
                      kwargs['stream_plots']))
        return dict(message='batch complete', scripts=[])

    def chain_queue(*args: Any, **kwargs: Any) -> dict:
        """Capture chain settings and return an empty chain summary."""
        calls.append(('chain', kwargs['stream_progress'],
                      kwargs['stream_plots']))
        return dict(message='chain complete', chain_dir=None,
                    submit_script=None)

    monkeypatch.setattr(drs_queue_gui.drs_queue, 'queue_run', run_queue)
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'batch_queue', batch_queue)
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'chain_queue', chain_queue)

    drs_queue_gui.action_run(params, state, stream_progress=False,
                             stream_plots=False)
    drs_queue_gui.action_batch(params, state, per_batch=1,
                               stream_progress=True, stream_plots=False)
    drs_queue_gui.action_chain(params, state, per_batch=1,
                               stream_progress=True, stream_plots=True)

    assert calls == [('run', False, False), ('batch', True, False),
                     ('chain', True, True)]


def test_headless_profile_listing_handles_missing_registry(
    tmp_path: Any, monkeypatch: Any,
) -> None:
    """Explain an empty registry without preventing startup.

    :param tmp_path: Temporary profile registry directory.
    :param monkeypatch: Isolated registry and logger.
    :return: None.
    """
    from apero.setup.gui import commands

    dev.get_base_params('SPIROU')
    registry = tmp_path / 'missing.ini'
    monkeypatch.setattr(commands, 'PROFILE_FILE', str(registry))
    messages = []
    monkeypatch.setattr(drs_queue_gui, 'WLOG',
                        lambda params, level, message, **kw:
                        messages.append((level, str(message))))
    drs_queue_gui.log_headless_profiles(drs_queue_gui.ParamDict())
    assert len(messages) == 1
    assert str(registry) in messages[0][1]
    assert 'No registered profiles found' in messages[0][1]
    assert 'Queue host DRS_UCONFIG' in messages[0][1]


def test_headless_profile_listing_handles_unreadable_registry(
    monkeypatch: Any,
) -> None:
    """Warn when the registry cannot be read instead of stopping the GUI.

    :param monkeypatch: Failing registry and isolated logger.
    :return: None.
    """
    from apero.setup.gui import commands

    dev.get_base_params('SPIROU')

    def fail() -> dict:
        """Simulate a registry that cannot be read."""
        raise PermissionError('denied')

    messages = []
    monkeypatch.setattr(commands, 'read_profiles', fail)
    monkeypatch.setattr(drs_queue_gui, 'WLOG',
                        lambda params, level, message, **kw:
                        messages.append((level, str(message))))
    drs_queue_gui.log_headless_profiles(drs_queue_gui.ParamDict())
    assert len(messages) == 1
    assert messages[0][0] == 'warning'
    assert 'denied' in messages[0][1]


def test_runtime_info_reports_git_snapshot(monkeypatch: Any) -> None:
    """Report the checkout and whether its queue sources were modified.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    dev.get_base_params('SPIROU')
    calls = []

    def run(command: list[str], **kwargs: Any) -> Any:
        """Return deterministic Git results for the startup snapshot."""
        calls.append(command)
        if 'show' in command:
            output = 'abc123\n2026-11-20T10:00:00+00:00\n'
        elif 'rev-parse' in command:
            output = 'main\n'
        elif 'status' in command:
            output = ' M drs_queue.py\n'
        else:
            output = ''
        return subprocess.CompletedProcess(command, 0, stdout=output)

    monkeypatch.setattr(drs_queue_gui.subprocess, 'run', run)
    monkeypatch.setenv('DRS_UCONFIG', '/config/profile')
    info = drs_queue_gui.get_runtime_info()
    assert info['version'] == drs_queue_gui.__version__
    assert info['queue_source'].endswith('drs_queue.py')
    assert info['config'] == '/config/profile'
    assert info['git'] == dict(commit='abc123',
                               commit_date='2026-11-20T10:00:00+00:00',
                               branch='main', queue_sources_modified=True)
    assert 'ls-files' in calls[0]


def test_runtime_info_exposes_git_failure(monkeypatch: Any) -> None:
    """A missing Git executable is reported rather than silently hidden.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    dev.get_base_params('SPIROU')

    def fail(*args: Any, **kwargs: Any) -> None:
        """Simulate an unavailable Git executable."""
        raise FileNotFoundError('git unavailable')

    monkeypatch.setattr(drs_queue_gui.subprocess, 'run', fail)
    info = drs_queue_gui.get_runtime_info()
    assert 'git unavailable' in info['git']['error']


def test_runtime_info_handles_git_timeout_output(monkeypatch: Any) -> None:
    """Keep timeout output JSON serializable even if it is bytes.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    dev.get_base_params('SPIROU')

    def fail(*args: Any, **kwargs: Any) -> None:
        """Simulate Git timing out after producing stderr."""
        raise subprocess.TimeoutExpired('git', 5, stderr=b'git timed out')

    monkeypatch.setattr(drs_queue_gui.subprocess, 'run', fail)
    info = drs_queue_gui.get_runtime_info()
    assert json.loads(json.dumps(info))['git']['error'] == 'git timed out'


def test_runtime_info_api_is_a_startup_snapshot(monkeypatch: Any) -> None:
    """Serve the worker snapshot unchanged through the dashboard API.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    dev.get_base_params('SPIROU')
    calls = []

    def snapshot() -> dict[str, Any]:
        """Record snapshot creation."""
        calls.append(True)
        return dict(version='worker-version', git=dict(commit='abc123'))

    monkeypatch.setattr(drs_queue_gui, 'get_runtime_info', snapshot)
    handler = drs_queue_gui._make_handler(
        drs_queue_gui.ParamDict(), drs_queue_gui.GuiState(), 100)
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        for _ in range(2):
            connection = http.client.HTTPConnection(
                *server.server_address, timeout=5)
            try:
                connection.request('GET', '/api/runtime_info')
                response = connection.getresponse()
                assert response.status == 200
                assert json.loads(response.read())['git']['commit'] == 'abc123'
            finally:
                connection.close()
        assert calls == [True]
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


def test_reset_action_blocks_queue_actions() -> None:
    """Keep the reset active until its worker and cleanup have finished.

    :return: None.
    """
    state = drs_queue_gui.GuiState()
    started = threading.Event()
    release = threading.Event()

    def reset_worker() -> None:
        """Simulate a reset that remains active until released."""
        started.set()
        release.wait(timeout=5)

    assert state.start_action('Reset', reset_worker, ())
    try:
        assert started.wait(timeout=5)
        assert state.active_action == 'Reset'
        result = drs_queue_gui.action_queue(
            drs_queue_gui.ParamDict(), state, 'stop_all_running')
        assert not result['success']
        assert not state.cancel.is_set()
    finally:
        release.set()
        assert state.worker is not None
        state.worker.join(timeout=5)
    assert not state.busy
    assert state.active_action is None


def test_queue_state_reset_releases_busy_on_error(monkeypatch: Any) -> None:
    """A failed synchronous reset must not leave the dashboard blocked.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    state = drs_queue_gui.GuiState()

    def failing_reset(*values: Any, **options: Any) -> int:
        """Observe the active reset before simulating a cleanup error."""
        assert state.busy
        assert state.active_action == 'Reset'
        raise RuntimeError('reset failed')

    monkeypatch.setattr(drs_queue_gui.drs_queue, 'reset_queue', failing_reset)
    with pytest.raises(RuntimeError, match='reset failed'):
        drs_queue_gui.action_reset(drs_queue_gui.ParamDict(), state)
    assert not state.busy
    assert state.active_action is None


@pytest.mark.parametrize(('headless', 'worker_port', 'allprofiles',
                          'open_count', 'list_count'), [
    (False, None, False, 1, 0),
    (True, None, False, 0, 0),
    (False, None, True, 1, 0),
    (True, None, True, 0, 1),
    (False, '63307', False, 0, 0),
    (True, '63307', False, 0, 0),
    (False, '63307', True, 0, 0),
    (True, '63307', True, 0, 0),
])
def test_queue_gui_headless_suppresses_browser(
    monkeypatch: Any, headless: bool, worker_port: str | None,
    allprofiles: bool, open_count: int, list_count: int,
) -> None:
    """Keep the dashboard running without opening a browser when requested.

    :param monkeypatch: Pytest monkeypatch fixture.
    :param headless: Whether browser launching should be suppressed.
    :param worker_port: Private worker port, or None for the public server.
    :param allprofiles: Whether multiple profiles are enabled.
    :param open_count: Expected number of browser launch calls.
    :param list_count: Expected number of profile listing calls.
    :return: None.
    """
    dev.get_base_params('SPIROU')
    served = []
    messages = []
    instances = []

    class FakeServer:
        """Minimal server stand-in for the dashboard lifecycle."""

        def __init__(
            self,
            address: tuple[str, int],
            command: Any,
            config: Any = None,
        ) -> None:
            self.server_address = address
            self.connection_tracker = (
                drs_queue_gui.drs_queue_server.ConnectionTracker())
            instances.append(self)

        def start_worker(self) -> None:
            pass

        def worker_request(self, path: str) -> dict[str, bool]:
            return dict(busy=False)

        def serve_forever(self) -> None:
            served.append(True)
            raise KeyboardInterrupt

        def server_close(self) -> None:
            pass

        def finish_worker(self) -> None:
            pass

    opened = []
    listed = []
    params = dict(INPUTS=dict(
        HOST='None',
        PORT='None',
        ROWS='None',
        HEADLESS=headless,
        ALLPROFILES=allprofiles,
    ))
    monkeypatch.delenv(
        drs_queue_gui.drs_queue_server.WORKER_PORT_ENV,
        raising=False,
    )
    if worker_port is not None:
        monkeypatch.setenv(
            drs_queue_gui.drs_queue_server.WORKER_PORT_ENV, worker_port)
    monkeypatch.setattr(drs_queue_gui, 'ThreadingHTTPServer', FakeServer)
    monkeypatch.setattr(
        drs_queue_gui.drs_queue,
        'setup_queue_directories',
        lambda params: None,
    )
    monkeypatch.setattr(
        drs_queue_gui.drs_queue_server,
        'QueueServer',
        FakeServer,
    )
    monkeypatch.setattr(drs_queue_gui.drs_queue_server,
                        'MultiProfileServer', FakeServer)
    monkeypatch.setattr(drs_queue_gui, 'log_headless_profiles',
                        lambda params: listed.append(True))
    monkeypatch.setattr(
        drs_queue_gui,
        '_make_handler',
        lambda params, state, rows: object,
    )
    monkeypatch.setattr(
        drs_queue_gui, 'WLOG',
        lambda params, level, message, **kw: messages.append(message))
    monkeypatch.setattr(webbrowser, 'open', lambda url: opened.append(url))

    drs_queue_gui.queue_gui(params)

    assert len(opened) == open_count
    assert len(listed) == list_count
    callback = instances[0].connection_tracker.callback
    assert (callback is not None) == (headless and worker_port is None)
    if callback is not None:
        callback('192.0.2.1', '/profile')
        assert '192.0.2.1' in str(messages[-1])
        assert '/profile' in str(messages[-1])
    assert served == [True]
    message_key = '40-513-00028' if worker_port is None else '40-513-00047'
    port = drs_queue_gui.GUI_DEFAULT_PORT if worker_port is None else worker_port
    url = 'http://127.0.0.1:{0}/'.format(port)
    assert messages[0] == drs_queue_gui.textentry(message_key, args=[url])


def test_gui_start_does_not_change_stale_queue_entries(
    tmp_path: Any, monkeypatch: Any,
) -> None:
    """Opening the dashboard does not automatically fail stale entries.

    :param tmp_path: Temporary queue directory.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    params['INPUTS'] = dict(HOST='None', PORT='None', ROWS='None',
                            HEADLESS=True)
    entry = tmp_path / 'running' / 'group' / 'run.yaml'
    entry.parent.mkdir(parents=True)
    entry.write_text('state: running\n')
    calls = []

    class FakeThread:
        """Run any background target immediately for this test."""

        def __init__(self, target: Any, args: Any, daemon: bool) -> None:
            self.target = target
            self.args = args

        def start(self) -> None:
            try:
                self.target(*self.args)
            except KeyboardInterrupt:
                pass

    class FakeServer:
        """Stop the private dashboard immediately after startup."""

        def __init__(self, address: Any, handler: Any) -> None:
            self.server_address = address

        def serve_forever(self) -> None:
            raise KeyboardInterrupt

        def server_close(self) -> None:
            pass

    def fail_stale(*args: Any) -> None:
        """Detect a stale-task mutation attempt without moving files."""
        calls.append(True)
        raise KeyboardInterrupt

    monkeypatch.setenv(drs_queue_gui.drs_queue_server.WORKER_PORT_ENV, '12345')
    monkeypatch.setattr(drs_queue_gui.threading, 'Thread', FakeThread)
    monkeypatch.setattr(drs_queue_gui, 'ThreadingHTTPServer', FakeServer)
    monkeypatch.setattr(drs_queue_gui, '_make_handler', lambda *args: object)
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'setup_queue_directories',
                        lambda params: None)
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'fail_stale_running',
                        fail_stale)
    monkeypatch.setattr(drs_queue_gui, 'WLOG', lambda *args: None)
    drs_queue_gui.queue_gui(params)
    assert not calls
    assert entry.exists()


def test_render_info_html_lists_every_control_tab():
    html = drs_queue_gui.render_info_html()
    for tab in ['Info', 'Generate', 'Run', 'Batch', 'Chain', 'Actions',
                'Template']:
        assert '<li><strong>{0}</strong>:'.format(tab) in html
    assert html.count('<ul>') == html.count('</ul>') == 1
    assert '<code>apero_queue.py run</code>' in html


def test_chain_array_help_is_rendered_and_associated(
    monkeypatch: Any,
) -> None:
    """Render the localized explanation alongside its chain input.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_path',
                        lambda params: '/queue')
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_mpmode',
                        lambda params: 'linear')
    html = drs_queue_gui.render_dashboard(params)
    assert 'aria-describedby="chain-per-help"' in html
    for key in ['40-513-00052', '40-513-00053', '40-513-00054']:
        assert drs_queue_gui.textentry(key) in html


@pytest.mark.parametrize('language', ['ENG', 'FR', 'ES'])
def test_queue_viewer_translations(language: str, monkeypatch: Any) -> None:
    """Resolve and inject every viewer label in each supported language.

    :param language: Language code to check.
    :param monkeypatch: Isolated language and queue settings.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_path',
                        lambda params: '/queue')
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_mpmode',
                        lambda params: 'linear')
    monkeypatch.setattr(drs_queue_gui, 'textentry',
                        lambda key: drs_lang.textentry(key,
                                                       language=language))
    html = drs_queue_gui.render_dashboard(params)
    match = re.search(r'var lvText = (.*);', html)
    assert match is not None
    labels = json.loads(match.group(1))
    assert len(labels) == 57
    assert labels['statusTimeTaken'] == str(drs_lang.textentry(
        '40-513-00152', language=language))
    assert labels['statusStarted'] == str(drs_lang.textentry(
        '40-513-00153', language=language))
    assert labels['logWaitingLine'] == str(drs_lang.textentry(
        '40-513-00151', language=language))
    assert 'XX_VIEWER_' not in html
    assert 'XX_STREAM_' not in html
    assert 'XX_REPORT_' not in html
    assert 'id="task-report-close" type="button">{0}</button>'.format(
        html_mod.escape(labels['reportClose'])) in html
    assert '<details class="lv-progress" open>' not in html
    for number in range(69, 123):
        key = '40-513-{0:05d}'.format(number)
        item = default_text.langlist.language_dict[key]
        value = str(drs_lang.textentry(key, language=language))
        assert item.value[language] and item.comment
        assert value != key and value in labels.values()
        if number in (73, 77, 78, 79, 80, 81, 113, 114):
            assert len(item.arguments) == 1
            formatted = drs_lang.textentry(key, args=['TEST'],
                                           language=language)
            assert 'TEST' in str(formatted)
        else:
            assert item.arguments == 'None'


def test_queue_viewer_translation_escaping(monkeypatch: Any) -> None:
    """Keep translation text inside the script and report-button contexts.

    :param monkeypatch: Isolated translations and queue settings.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_path',
                        lambda params: '/queue')
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_mpmode',
                        lambda params: 'linear')
    lookup = drs_queue_gui.textentry
    attack = '</script><script>alert("x")</script>&'
    monkeypatch.setattr(drs_queue_gui, 'textentry',
                        lambda key: attack if key in ('40-513-00069',
                                                      '40-513-00070',
                                                      '40-513-00121',
                                                      '40-513-00126',
                                                      '40-513-00137')
                        else lookup(key))
    html = drs_queue_gui.render_dashboard(params)
    match = re.search(r'var lvText = (.*);', html)
    assert match is not None
    assert '<' not in match.group(1) and '&' not in match.group(1)
    labels = json.loads(match.group(1))
    assert labels['loadingProgress'] == attack
    assert labels['heading'] == attack
    assert labels['reportClose'] == attack
    assert 'type="button">&lt;/script&gt;' in html
    assert 'data-label="&lt;/script&gt;' in html
    root_match = re.search(r'var projectRootText = (.*);', html)
    assert root_match is not None
    assert '<' not in root_match.group(1) and '&' not in root_match.group(1)
    assert json.loads(root_match.group(1))['RAW'] == attack
    assert attack not in html


@pytest.mark.parametrize(('progress', 'plots', 'progress_checked',
                          'plots_checked'), [
    ('1', '1', True, True),
    ('1', '0', True, False),
    ('0', '1', False, False),
])
def test_stream_checkbox_defaults_follow_environment(
        monkeypatch: Any, progress: str, plots: str,
        progress_checked: bool, plots_checked: bool) -> None:
    """Default controls follow env flags and never enable plots alone."""
    params = dev.get_base_params('SPIROU')
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_path',
                        lambda params: '/queue')
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_mpmode',
                        lambda params: 'linear')
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', progress)
    monkeypatch.setenv('APERO_QUEUE_PLOTS', plots)

    html = drs_queue_gui.render_dashboard(params)

    for mode in ['run', 'batch', 'chain']:
        progress_input = re.search(
            r'<input id="{0}-stream-progress"[^>]*>'.format(mode), html)
        plots_input = re.search(
            r'<input id="{0}-stream-plots"[^>]*>'.format(mode), html)
        assert progress_input is not None
        assert plots_input is not None
        assert ('checked' in progress_input.group(0)) == progress_checked
        assert ('checked' in plots_input.group(0)) == plots_checked


def test_render_info_html_escapes_html(tmp_path):
    path = tmp_path / 'info.md'
    path.write_text('## Title\n\nA <b>tag</b> and `x`\n', encoding='utf-8')
    html = drs_queue_gui.render_info_html(str(path))
    assert '<h3>Title</h3>' in html
    assert '&lt;b&gt;tag&lt;/b&gt;' in html
    assert '<code>x</code>' in html


def test_job_tail_keeps_ansi_only_when_asked(tmp_path):
    path = tmp_path / 'job.log'
    path.write_text('\x1b[31mred\x1b[0m\rdone\n', encoding='utf-8')
    coloured = drs_queue_gui._job_tail(str(path), 10, keep_ansi=True)
    assert coloured == ['\x1b[31mred\x1b[0m', 'done']
    assert drs_queue_gui._job_tail(str(path), 10) == ['red', 'done']


def test_status_group_finish_uses_terminal_directories(
        tmp_path: Any, monkeypatch: Any) -> None:
    """Completed groups freeze at their latest terminal transition.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Isolated clock, listing and queue path.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    group = 'APERO-QUEUE-GROUP-00000001000-0001-TEST'
    entries = []
    for state, stamp in [('complete', 1100), ('failed', 1200)]:
        directory = tmp_path / state / group
        directory.mkdir(parents=True)
        os.utime(directory, (stamp, stamp))
        entries.append(dict(state=state, group=group, run=state,
                            path=str(directory / 'missing.yaml')))
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_path',
                        lambda params: str(tmp_path))
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'list_queue_entries',
                        lambda params, states=None: entries)
    monkeypatch.setattr(drs_queue_gui.time, 'time', lambda: 1500)
    first = drs_queue_gui.get_status_data(params)
    assert first['group_finished'][group] == 1200
    monkeypatch.setattr(drs_queue_gui.time, 'time', lambda: 1700)
    second = drs_queue_gui.get_status_data(params)
    assert second['group_finished'] == first['group_finished']
    entries.append(dict(state='pending', group=group, run='pending',
                        path=str(tmp_path / 'missing.yaml')))
    assert group not in drs_queue_gui.get_status_data(params)['group_finished']


def test_status_item_timestamps_follow_transitions(
        tmp_path: Any, monkeypatch: Any) -> None:
    """Item start/finish timestamps survive completion and clear on retry.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Isolated transition clock and queue path.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    queue = drs_queue_gui.drs_queue
    group = 'APERO-QUEUE-GROUP-00000001000-0001-TEST'
    run = 'APERO-QUEUE-RUN-00000001.yaml'
    pending = tmp_path / 'pending' / group
    pending.mkdir(parents=True)
    queue.base.write_yaml(dict(state='pending', recipe='test'),
                          str(pending / run))
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(tmp_path))
    qid = group + '/' + run
    assert drs_queue_gui.get_status_timings(params, [qid])[qid] == dict(
        state='pending', started=None, finished=None)
    monkeypatch.setattr(queue.time, 'time', lambda: 1100)
    assert queue.move_run_file(str(tmp_path), group, run, 'pending', 'running')
    assert drs_queue_gui.get_status_timings(params, [qid])[qid] == dict(
        state='running', started=1100, finished=None)
    monkeypatch.setattr(queue.time, 'time', lambda: 1200)
    assert queue.move_run_file(str(tmp_path), group, run, 'running', 'complete')
    assert drs_queue_gui.get_status_timings(params, [qid])[qid] == dict(
        state='complete', started=1100, finished=1200)
    assert queue.move_run_file(str(tmp_path), group, run, 'complete', 'pending')
    assert drs_queue_gui.get_status_timings(params, [qid])[qid] == dict(
        state='pending', started=None, finished=None)
    assert drs_queue_gui.get_status_timings(params, ['../../outside']) == dict()


def test_status_details_read_once_per_qid(tmp_path, monkeypatch):
    run = tmp_path / 'run.yaml'
    run.write_text('priority: 1\nrecipe: r.py\nrunstring: r.py a\n',
                   encoding='utf-8')
    entry = dict(state='pending', group='G', run='R', path=str(run))
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'list_queue_entries',
                        lambda params, states=None: [dict(entry)])
    monkeypatch.setattr(drs_queue_gui.drs_queue, 'get_queue_path',
                        lambda params: str(tmp_path))
    first = drs_queue_gui.get_status_data(None)['entries'][0]
    assert first['recipe'] == 'r.py'
    # a moved file (different path) still uses the cached details
    entry['state'], entry['path'] = 'complete', str(tmp_path / 'gone.yaml')
    second = drs_queue_gui.get_status_data(None)['entries'][0]
    assert second['state'] == 'complete'
    assert second['runstring'] == 'r.py a'


def test_queue_description_includes_gui_info():
    _, body = ari_docs.read_description('spirou', 'user_tools',
                                        'apero_queue')
    info = open(drs_queue_gui.GUI_INFO_PATH, encoding='utf-8').read()
    assert 'include:' not in body
    assert info.strip() in body


def test_activity_messages_are_separate_and_bounded() -> None:
    """Each page retains only its own bounded activity history.

    :return: None.
    """
    state = drs_queue_gui.GuiState()
    state.add_message('run progress')
    state.add_message('generate progress', 'generate')
    state.add_message('action result', 'actions')
    assert state.activity_messages['run'][0].endswith('run progress')
    assert state.activity_messages['generate'][0].endswith(
        'generate progress')
    assert state.activity_messages['actions'][0].endswith('action result')
    for index in range(drs_queue_gui.GUI_MAX_MESSAGES + 1):
        state.add_message(str(index), 'generate')
    assert len(state.activity_messages['generate']) == (
        drs_queue_gui.GUI_MAX_MESSAGES)
    assert len(state.activity_messages['run']) == 1
    assert len(state.activity_messages['actions']) == 1


def test_console_jobs_are_retained_per_page(tmp_path) -> None:
    """Later reset output does not replace the Generate console.

    :param tmp_path: Path, pytest temporary directory.
    :return: None.
    """
    state = drs_queue_gui.GuiState()
    for channel in ['generate', 'actions']:
        path = tmp_path / (channel + '.log')
        path.write_text(channel + ' output\n', encoding='utf-8')
        state.jobs[channel] = dict(kind=channel, path=str(path))
    state.job = state.jobs['actions']
    generated = drs_queue_gui.get_job_data(state, 'generate')
    reset = drs_queue_gui.get_job_data(state, 'actions')
    assert generated['lines'] == ['generate output']
    assert reset['lines'] == ['actions output']
    assert drs_queue_gui.get_job_data(state, 'run') == {}
    assert drs_queue_gui.get_job_data(state)['kind'] == 'actions'
