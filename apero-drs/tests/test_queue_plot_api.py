#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the read-only queue plot API."""
import http.client
import json
import os
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode

import matplotlib
import pytest

from apero import dev
from apero.tools.module.processing import drs_queue as queue
from apero.tools.module.processing import drs_queue_gui as gui
from apero.tools.module.processing import drs_queue_server as queue_server
from apero.tools.module.processing import drs_queue_stats as stats
from aperocore.gui import mpl_stream

QID = 'APERO-QUEUE-GROUP-test/APERO-QUEUE-RUN-test.yaml'
PNG = b'\x89PNG\r\n\x1a\nexample'


@pytest.fixture
def published(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Publish a queue attempt in a temporary profile-free queue.

    :param tmp_path: Temporary queue root.
    :param monkeypatch: Queue path and environment override.
    :return: Plot directory for the published attempt.
    """
    dev.get_base_params('SPIROU')
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(tmp_path))
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    monkeypatch.setenv('APERO_QUEUE_PLOTS', '1')
    env = stats.progress_environment(str(tmp_path / 'output' / 'stats'), QID)
    stats.publish_progress(env, QID)
    return Path(env['APEROCORE_PLOT_STREAM_DIR'])


def test_plot_http_response(published: Path) -> None:
    """Serve indexed PNG bytes and only supported metadata over HTTP.

    :param published: Plot directory.
    :return: None.
    """
    filename = '0001-123-example.png'
    (published / filename).write_bytes(PNG)
    entry = dict(file=filename, title='Example', name='plot',
                 description='Description', step=dict(path=['extract']),
                 figure='private.mplfig', error='/private/path')
    (published / mpl_stream.INDEX_NAME).write_text(json.dumps(entry) + '\n')
    handler = gui._make_handler(dev.get_base_params('SPIROU'),
                                gui.GuiState(), 100)
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection(*server.server_address, timeout=5)
    try:
        query = urlencode(dict(qid=QID, attempt=published.name))
        connection.request('GET', '/api/plots?' + query)
        response = connection.getresponse()
        result = json.loads(response.read())
        assert response.status == 200
        assert response.getheader('X-Content-Type-Options') == 'nosniff'
        assert response.getheader('Cache-Control') == 'no-store'
        assert result['error'] is None
        assert result['plots'] == [dict(file=filename, title='Example',
                                        name='plot', description='Description',
                                        step=dict(path=['extract']))]
        query = urlencode(dict(qid=QID, attempt=published.name, file=filename))
        connection.request('GET', '/api/plot_png?' + query)
        response = connection.getresponse()
        assert response.status == 200
        assert response.getheader('Content-Type') == 'image/png'
        assert response.getheader('X-Content-Type-Options') == 'nosniff'
        assert response.getheader('Cache-Control') == 'no-store'
        assert response.read() == PNG
        query = urlencode(dict(qid=QID, attempt=published.name,
                       file='../secret.png'))
        connection.request('GET', '/api/plot_png?' + query)
        response = connection.getresponse()
        assert response.status == 404
        assert response.getheader('X-Content-Type-Options') == 'nosniff'
        assert json.loads(response.read())['error']
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_interactive_figure_requires_private_current_attempt(
        published: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Only a private, indexed, current attempt may be deserialized.

    :param published: isolated published attempt directory
    :param monkeypatch: stream and unpickling isolation
    :return: None
    """
    from matplotlib.figure import Figure
    from aperocore.gui import mpl_view

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(published))
    monkeypatch.setenv(mpl_stream.MAX_MB_ENV, '20')
    entry = mpl_stream.stream_figure(Figure())
    assert entry is not None and 'figure' in entry
    params = dev.get_base_params('SPIROU')
    result = gui.open_task_figure(params, QID, published.name, entry['file'])
    assert 'id' in result
    assert mpl_view.get_session(result['id']).id == result['id']
    mpl_view.close_figure(result['id'])

    original_loads = gui.pickle.loads
    monkeypatch.setattr(gui.pickle, 'loads', pytest.fail)
    published.chmod(0o777)
    assert gui.open_task_figure(params, QID, published.name,
                                entry['file'])['error']
    published.chmod(0o700)
    figure = published / entry['figure']
    figure.chmod(0o666)
    assert gui.open_task_figure(params, QID, published.name,
                                entry['file'])['error']
    figure.chmod(0o600)
    assert gui.open_task_figure(params, QID, 'a' * 32, entry['file'])['error']
    assert gui.open_task_figure(params, QID, published.name,
                                '../outside.png')['error']
    monkeypatch.setattr(gui.pickle, 'loads', original_loads)


def test_shared_fits_and_figure_http_routes(
        published: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Serve profile-bounded FITS views and attempt-bound WebAgg sessions.

    :param published: isolated published attempt directory
    :param monkeypatch: streaming environment isolation
    :return: None
    """
    import numpy as np
    from astropy.io import fits
    from matplotlib.figure import Figure

    filename = published / 'image.fits'
    fits.writeto(filename, np.arange(64).reshape(8, 8))
    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(published))
    monkeypatch.setenv(mpl_stream.MAX_MB_ENV, '20')
    entry = mpl_stream.stream_figure(Figure())
    assert entry is not None and 'figure' in entry
    params = dev.get_base_params('SPIROU')
    params['PATH.RAW'] = str(published)
    handler = gui._make_handler(params, gui.GuiState(), 100)
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection(*server.server_address, timeout=10)
    try:
        query = urlencode(dict(path=str(filename)))
        connection.request('GET', '/api/fits/info?' + query)
        response = connection.getresponse()
        data = json.loads(response.read())
        assert response.status == 200 and data['hdus'][0]['image']
        connection.request('GET', '/api/fits/image?' + query)
        response = connection.getresponse()
        assert response.status == 200
        assert response.read().startswith(b'\x89PNG\r\n\x1a\n')
        query = urlencode(dict(path=str(published.parent / 'outside.fits')))
        connection.request('GET', '/api/fits/info?' + query)
        response = connection.getresponse()
        response.read()
        assert response.status == 403
        body = json.dumps(dict(qid=QID, attempt=published.name,
                               file=entry['file']))
        connection.request('POST', '/api/figure/open', body,
                           headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        result = json.loads(response.read())
        assert response.status == 200 and result['id']
        query = urlencode(dict(id=result['id'], wait=0))
        connection.request('GET', '/api/figure/poll?' + query)
        response = connection.getresponse()
        assert response.status == 200
        assert isinstance(json.loads(response.read())['messages'], list)
        body = json.dumps(dict(id=result['id']))
        connection.request('POST', '/api/figure/close', body,
                           headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        assert response.status == 200 and json.loads(response.read())['success']
        body = json.dumps(dict(path=str(filename), hdu=0, mode='image',
                               axis='x', index=0, style='line'))
        connection.request('POST', '/api/fits/plot', body,
                           headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        result = json.loads(response.read())
        assert response.status == 200 and result['id']
        body = json.dumps(dict(id=result['id']))
        connection.request('POST', '/api/figure/close', body,
                           headers={'Content-Type': 'application/json'})
        connection.getresponse().read()
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_plot_inventory_counts_current_attempts(
        published: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Count validated current plots separately for each queued task.

    :param published: isolated published attempt directory
    :param monkeypatch: status response isolation
    :return: None
    """
    filename = '0001-123-example.png'
    (published / filename).write_bytes(PNG)
    _index(published, [dict(file=filename, title='Example')])
    group, run = QID.split('/')
    other = group + '/another.yaml'
    entries = [dict(qid=QID, group=group, run=run, state='complete',
                    recipe='apero_preprocess_spirou'),
               dict(qid=other, group=group, run='another.yaml',
                    state='pending', recipe='')]
    monkeypatch.setattr(gui, 'get_status_data',
                        lambda params: dict(entries=entries))
    params = dev.get_base_params('SPIROU')
    result = gui.get_plot_inventory(params)
    assert not result['truncated']
    assert len(result['groups']) == 1
    assert result['groups'][0]['count'] == 1
    tasks = result['groups'][0]['tasks']
    assert [task['count'] for task in tasks] == [1, 0]
    assert tasks[0]['attempt'] == published.name
    assert tasks[1]['attempt'] is None


def _index(directory: Path, entries: list) -> None:
    """Write complete plot index entries.

    :param directory: Plot directory.
    :param entries: JSON-compatible index records.
    :return: None.
    """
    content = ''.join(json.dumps(entry) + '\n' for entry in entries)
    (directory / mpl_stream.INDEX_NAME).write_text(content)


@pytest.mark.parametrize('bad_qid', ['', '../outside', QID + '/extra',
                                      QID.replace('test', '..')])
def test_invalid_qid(published: Path, bad_qid: str) -> None:
    """Reject queue IDs outside the established queue-name format.

    :param published: Plot directory.
    :param bad_qid: Invalid queue identifier.
    :return: None.
    """
    assert gui.get_task_plots(None, bad_qid, published.name)['error']


@pytest.mark.parametrize('attempt', ['', 'a' * 31, 'A' * 32, '../secret',
                                      'a' * 32 + '.jsonl'])
def test_invalid_attempt(published: Path, attempt: str) -> None:
    """Require an explicit lowercase hexadecimal attempt UUID.

    :param published: Plot directory.
    :param attempt: Invalid attempt identifier.
    :return: None.
    """
    assert gui.get_task_plots(None, QID, attempt)['error']


@pytest.mark.parametrize('filename', ['../private.png', '/tmp/private.png',
                                      'x/secret.png', 'x\\secret.png',
                                      '.secret.png', 'plot.mplfig',
                                      '..', 'x.png\n'])
def test_invalid_filename(published: Path, filename: str) -> None:
    """Reject traversal and non-PNG plot names even when indexed.

    :param published: Plot directory.
    :param filename: Invalid requested filename.
    :return: None.
    """
    _index(published, [dict(file=filename)])
    assert gui.get_task_plots(None, QID, published.name, filename)['error']
    assert not gui.get_task_plots(None, QID, published.name)['plots']


def test_real_stream_filename_with_internal_dots(
    published: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """List and serve an actual streamed figure with consecutive dots.

    :param published: Plot directory.
    :param monkeypatch: Stream environment override.
    :return: None.
    """
    matplotlib.use('Agg', force=True)
    from matplotlib import pyplot as plt

    monkeypatch.setenv(mpl_stream.STREAM_ENV, str(published))
    monkeypatch.setenv(mpl_stream.MAX_MB_ENV, '0')
    figure, axis = plt.subplots()
    try:
        axis.set_title('Order 1..2')
        entry = mpl_stream.stream_figure(figure)
    finally:
        plt.close(figure)
    assert entry is not None and '..' in entry['file']
    result = gui.get_task_plots(None, QID, published.name)
    assert [plot['file'] for plot in result['plots']] == [entry['file']]
    image = gui.get_task_plots(None, QID, published.name, entry['file'])
    assert image['image'] == (published / entry['file']).read_bytes()
    assert image['image'].startswith(b'\x89PNG\r\n\x1a\n')


def test_index_only_complete_valid_records(published: Path) -> None:
    """Ignore malformed records, incomplete lines and unsupported fields.

    :param published: Plot directory.
    :return: None.
    """
    index = published / mpl_stream.INDEX_NAME
    entry = dict(file='valid.png', title='Valid', pid=5,
                 figure='secret.mplfig', step=dict(path=['one'], secret=1))
    content = json.dumps(entry).encode() + b'\ninvalid\n42\n\xff\n'
    content += b'{"file":"unfinished.png"}'
    index.write_bytes(content)
    (published / 'valid.png').write_bytes(PNG)
    (published / 'unfinished.png').write_bytes(PNG)
    result = gui.get_task_plots(None, QID, published.name)
    assert result['plots'] == [dict(file='valid.png', title='Valid', name='',
                                    description='', step=dict(path=['one']))]
    result = gui.get_task_plots(None, QID, published.name, 'unfinished.png')
    assert result['error'] and 'image' not in result
    result = gui.get_task_plots(None, QID, published.name, 'valid.png')
    assert result['image'] == PNG


@pytest.mark.parametrize('component', ['output', 'progress', 'hash',
                                       'pointer', 'attempt', 'index', 'png'])
def test_symlink_components(published: Path, component: str) -> None:
    """Reject symlinks at every untrusted path component.

    :param published: Plot directory.
    :param component: Component replaced by a symlink.
    :return: None.
    """
    filename = 'plot.png'
    _index(published, [dict(file=filename)])
    (published / filename).write_bytes(PNG)
    targets = dict(output=published.parents[2], progress=published.parents[1],
                   hash=published.parent, pointer=published.parent
                   / 'current.json', attempt=published,
                   index=published / mpl_stream.INDEX_NAME,
                   png=published / filename)
    target = targets[component]
    moved = target.with_name(target.name + '-moved')
    target.rename(moved)
    target.symlink_to(moved, target_is_directory=moved.is_dir())
    result = gui.get_task_plots(None, QID, published.name, filename)
    assert result['error'] and 'image' not in result


@pytest.mark.parametrize('action', ['replace', 'remove', 'move-directory'])
@pytest.mark.parametrize('read_name', ['index.jsonl', 'plot.png'])
def test_pointer_changes_discard_results(
    published: Path, monkeypatch: pytest.MonkeyPatch, action: str,
    read_name: str,
) -> None:
    """Discard both metadata and image when the pointer changes mid-read.

    :param published: Plot directory.
    :param monkeypatch: Reader override.
    :param action: Pointer replacement, deletion, or parent replacement.
    :param read_name: File whose read triggers the change.
    :return: None.
    """
    _index(published, [dict(file='plot.png')])
    (published / 'plot.png').write_bytes(PNG)
    pointer = published.parent / 'current.json'
    read_file = gui._read_plot_file
    read_index = gui._read_plot_index

    def change_pointer(name: str) -> None:
        """Change the pointer after the selected file is read."""
        if name == read_name:
            if action == 'remove':
                pointer.unlink()
            elif action == 'replace':
                pointer.write_text(json.dumps(dict(qid=QID,
                                                   file='b' * 32 + '.jsonl')))
            else:
                old = pointer.parent
                old.rename(old.with_name(old.name + '-old'))
                old.mkdir()
                (old / 'current.json').write_text(
                    json.dumps(dict(qid=QID, file=published.name + '.jsonl')))

    def replace(directory: int, name: str, limit: int) -> bytes:
        """Read a file and then change the pointer if selected."""
        result = read_file(directory, name, limit)
        change_pointer(name)
        return result

    def replace_index(directory: int) -> tuple[bytes, bool]:
        """Read the index and then change the pointer if selected."""
        result = read_index(directory)
        change_pointer('index.jsonl')
        return result

    monkeypatch.setattr(gui, '_read_plot_file', replace)
    monkeypatch.setattr(gui, '_read_plot_index', replace_index)
    filename = 'plot.png' if read_name == 'plot.png' else None
    result = gui.get_task_plots(None, QID, published.name, filename)
    assert result['reset'] and result['error']
    assert not result['plots'] and 'image' not in result


def test_bounds_and_file_types(published: Path,
                               monkeypatch: pytest.MonkeyPatch) -> None:
    """Enforce index, count and image limits and require regular PNGs.

    :param published: Plot directory.
    :param monkeypatch: Limit overrides.
    :return: None.
    """
    _index(published, [dict(file='one.png'), dict(file='two.png')])
    monkeypatch.setattr(gui, 'GUI_PLOT_MAX_COUNT', 1)
    result = gui.get_task_plots(None, QID, published.name)
    assert [plot['file'] for plot in result['plots']] == ['two.png']
    assert result['truncated']
    assert gui.get_task_plots(None, QID, published.name, 'one.png')['error']
    (published / 'two.png').write_bytes(PNG)
    monkeypatch.setattr(gui, 'GUI_PLOT_MAX_BYTES', len(PNG) - 1)
    assert gui.get_task_plots(None, QID, published.name, 'two.png')['error']
    monkeypatch.setattr(gui, 'GUI_PLOT_MAX_BYTES', 100)
    (published / 'two.png').write_bytes(b'not png')
    assert gui.get_task_plots(None, QID, published.name, 'two.png')['error']
    (published / 'two.png').unlink()
    os.mkfifo(published / 'two.png')
    assert gui.get_task_plots(None, QID, published.name, 'two.png')['error']
    monkeypatch.setattr(gui, 'GUI_PLOT_INDEX_BYTES', 4)
    result = gui.get_task_plots(None, QID, published.name)
    assert not result['error'] and result['truncated'] and not result['plots']


def test_index_tail_keeps_newest_complete_records(
    published: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Return and serve newest records after bounded byte truncation.

    :param published: Plot directory.
    :param monkeypatch: Index byte limit override.
    :return: None.
    """
    first = json.dumps(dict(file='old.png')) + '\n'
    latest = json.dumps(dict(file='new..plot.png')) + '\n'
    index = published / mpl_stream.INDEX_NAME
    index.write_text(first + latest + '{"file":"unfinished.png"}')
    (published / 'new..plot.png').write_bytes(PNG)
    monkeypatch.setattr(gui, 'GUI_PLOT_INDEX_BYTES', len(latest) + 35)
    result = gui.get_task_plots(None, QID, published.name)
    assert result['truncated'] and not result['error']
    assert [plot['file'] for plot in result['plots']] == ['new..plot.png']
    result = gui.get_task_plots(None, QID, published.name, 'new..plot.png')
    assert result['image'] == PNG
    assert gui.get_task_plots(None, QID, published.name, 'old.png')['error']


@pytest.mark.parametrize('boundary', ['line', 'partial'])
def test_index_tail_respects_line_boundaries(
    published: Path, monkeypatch: pytest.MonkeyPatch, boundary: str,
) -> None:
    """Never interpret the suffix of an omitted line as an index record.

    :param published: Plot directory.
    :param monkeypatch: Index byte limit override.
    :param boundary: Start on a line boundary or within a line.
    :return: None.
    """
    record = json.dumps(dict(file='new.png')) + '\n'
    prefix = 'x\n' if boundary == 'line' else 'x'
    (published / mpl_stream.INDEX_NAME).write_text(prefix + record)
    monkeypatch.setattr(gui, 'GUI_PLOT_INDEX_BYTES', len(record))
    result = gui.get_task_plots(None, QID, published.name)
    assert result['truncated'] and not result['error']
    expected = ['new.png'] if boundary == 'line' else []
    assert [plot['file'] for plot in result['plots']] == expected


def test_claim_pointer_and_obsolete_attempt(published: Path) -> None:
    """Use the selected claim pointer and reject a replaced attempt.

    :param published: Plot directory.
    :return: None.
    """
    root = published.parents[3]
    claim = 'a' * 32
    run = root / 'running' / QID
    run.parent.mkdir(parents=True)
    run.write_text('progress_claim: ' + claim + '\n')
    pointer = published.parent / 'current.json'
    claimed = published.parent / ('claim-' + claim + '.json')
    claimed.write_bytes(pointer.read_bytes())
    pointer.write_text(json.dumps(dict(qid=QID, file='b' * 32 + '.jsonl')))
    _index(published, [dict(file='plot.png')])
    assert gui.get_task_plots(None, QID, published.name)['plots']
    result = gui.get_task_plots(None, QID, 'b' * 32)
    assert result['reset'] and result['error'] and not result['plots']


@pytest.mark.parametrize('bad_pointer', [b'{', b'[]', b'{}',
                                         b'{"qid":"other","file":"a"}'])
def test_invalid_pointer(published: Path, bad_pointer: bytes) -> None:
    """Invalid pointers never expose plot data.

    :param published: Plot directory.
    :param bad_pointer: Invalid pointer contents.
    :return: None.
    """
    (published.parent / 'current.json').write_bytes(bad_pointer)
    result = gui.get_task_plots(None, QID, published.name)
    assert result['error'] and not result['plots']


def test_pointer_and_metadata_limits(published: Path,
                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """Bound pointer bytes and individual supported metadata fields.

    :param published: Plot directory.
    :param monkeypatch: Pointer limit override.
    :return: None.
    """
    _index(published, [dict(file='plot.png', title='x' * 2000,
                            step=dict(path=['y' * 300] * 40))])
    plot = gui.get_task_plots(None, QID, published.name)['plots'][0]
    assert len(plot['title']) == 1024
    assert len(plot['step']['path']) == 32
    assert len(plot['step']['path'][0]) == 256
    monkeypatch.setattr(gui, 'GUI_PROGRESS_POINTER_BYTES', 4)
    assert gui.get_task_plots(None, QID, published.name)['error']


def test_hardlinked_png_rejected(published: Path, tmp_path: Path) -> None:
    """An indexed hard link cannot expose a file outside the plot folder.

    :param published: Plot directory.
    :param tmp_path: Temporary directory.
    :return: None.
    """
    external = tmp_path / 'external.png'
    external.write_bytes(PNG)
    os.link(external, published / 'plot.png')
    _index(published, [dict(file='plot.png')])
    result = gui.get_task_plots(None, QID, published.name, 'plot.png')
    assert result['error'] and 'image' not in result


def test_queue_root_symlink_rejected(published: Path, tmp_path: Path,
                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """The configured queue root must not contain a symlink component.

    :param published: Plot directory.
    :param tmp_path: Temporary queue root.
    :param monkeypatch: Queue path override.
    :return: None.
    """
    link = tmp_path.parent / (tmp_path.name + '-link')
    link.symlink_to(tmp_path, target_is_directory=True)
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(link))
    assert gui.get_task_plots(None, QID, published.name)['error']


def test_profile_prefix_forwards_png(published: Path, tmp_path: Path,
                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """The multi-profile proxy strips its prefix and preserves PNG bytes.

    :param published: Plot directory.
    :param tmp_path: Profile configuration directory.
    :param monkeypatch: Profile worker override.
    :return: None.
    """
    _index(published, [dict(file='plot.png')])
    (published / 'plot.png').write_bytes(PNG)
    handler = gui._make_handler(dev.get_base_params('SPIROU'),
                                gui.GuiState(), 100)
    backend = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    public = queue_server.MultiProfileServer(('127.0.0.1', 0), [],
                                              str(tmp_path))
    public.RequestHandlerClass = gui._plot_proxy_handler(
        public.RequestHandlerClass)
    worker = SimpleNamespace(backend_port=backend.server_port,
                             restarting=False, config=str(tmp_path),
                             wait_worker_ready=lambda: True,
                             connection_tracker=public.connection_tracker)
    monkeypatch.setattr(public, 'profile', lambda config: worker)
    threads = [threading.Thread(target=server.serve_forever, daemon=True)
               for server in [backend, public]]
    for thread in threads:
        thread.start()
    connection = http.client.HTTPConnection(*public.server_address, timeout=5)
    try:
        token = queue_server.profile_token(str(tmp_path))
        query = urlencode(dict(qid=QID, attempt=published.name,
                               file='plot.png'))
        route = '/profiles/' + token + '/api/plot_png?' + query
        connection.request('GET', route)
        response = connection.getresponse()
        assert response.status == 200
        assert response.getheader('Content-Type') == 'image/png'
        assert response.getheader('X-Content-Type-Options') == 'nosniff'
        assert response.read() == PNG
    finally:
        connection.close()
        for server in [public, backend]:
            server.shutdown()
            server.server_close()
        for thread in threads:
            thread.join(timeout=5)


if __name__ == '__main__':
    print('Hello World!')