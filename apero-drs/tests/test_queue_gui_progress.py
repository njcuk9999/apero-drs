#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the read-only queue progress API."""
import http.client
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest

from apero import dev
from apero.base import base as apero_base
from aperocore.gui import progress_tree
from apero.tools.module.processing import drs_queue as queue
from apero.tools.module.processing import drs_queue_gui as gui
from apero.tools.module.processing import drs_queue_progress_plan as plan
from apero.tools.module.processing import drs_queue_stats as stats


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tests.test_queue_gui_progress'
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
QID = 'APERO-QUEUE-GROUP-test/APERO-QUEUE-RUN-test.yaml'


# =============================================================================
# Define classes
# =============================================================================


# =============================================================================
# Define functions
# =============================================================================

def test_project_browser_limits_roots_and_text(tmp_path: Path) -> None:
    """List and read only within configured roots, rejecting symlink escapes.

    :param tmp_path: isolated profile data
    :return: None
    """
    dev.get_base_params('SPIROU')
    root = tmp_path / 'raw'
    root.mkdir()
    (root / 'notes.txt').write_text('inside')
    (root / 'image.fits').write_bytes(b'fits')
    outside = tmp_path / 'outside.txt'
    outside.write_text('secret')
    (root / 'link.txt').symlink_to(outside)
    params = gui.ParamDict()
    params['PATH.RAW'] = str(root)
    params['PATH.PP'] = str(root)
    assert gui.get_project_roots(params) == {'RAW': str(root),
                                             'PP': str(root)}
    assert len(gui.get_project_file(params, 'RAW', '')['entries']) == 3
    assert gui.get_project_file(params, 'RAW', str(root / 'notes.txt'),
                                text=True)['text'] == 'inside'
    assert gui.get_project_file(params, 'RAW', str(outside), text=True)['error']
    assert gui.get_project_file(params, 'RAW', str(root / 'link.txt'),
                                text=True)['error']
    assert gui.get_project_file(params, 'RAW', str(root / 'image.fits'),
                                text=True)['error']
    assert gui.get_project_file(params, 'unknown', '')['error']


def test_project_image_is_bounded_and_root_scoped(tmp_path: Path) -> None:
    """Allow raster previews without exposing other roots or large files.

    :param tmp_path: Isolated profile data.
    :return: None.
    """
    dev.get_base_params('SPIROU')
    root = tmp_path / 'raw'
    root.mkdir()
    image = root / 'image.png'
    image.write_bytes(b'png data')
    outside = tmp_path / 'outside.png'
    outside.write_bytes(b'private')
    (root / 'escape.png').symlink_to(outside)
    (root / 'active.svg').write_text('<svg/>')
    big = root / 'large.png'
    with big.open('wb') as stream:
        stream.truncate(20 * 1024**2 + 1)
    params = gui.ParamDict()
    params['PATH.RAW'] = str(root)
    assert gui.get_project_image(params, 'RAW', str(image)) == (
        b'png data', 'image/png')
    for path in [outside, root / 'escape.png', root / 'active.svg', big]:
        assert gui.get_project_image(params, 'RAW', str(path)) == (None, None)
    assert gui.get_project_image(params, 'OTHER', str(image)) == (None, None)


def test_project_image_http_endpoint(tmp_path: Path,
                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """Serve raster bytes with the correct MIME and no-store headers.

    :param tmp_path: Isolated profile data.
    :param monkeypatch: Configured-root override.
    :return: None.
    """
    params = dev.get_base_params('SPIROU')
    image = tmp_path / 'image.png'
    image.write_bytes(b'png data')
    monkeypatch.setattr(gui, 'get_project_roots',
                        lambda _params: dict(RAW=str(tmp_path)))
    handler = gui._make_handler(params, gui.GuiState(), 100)
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection(*server.server_address, timeout=5)
    try:
        query = urlencode(dict(root='RAW', path=str(image)))
        connection.request('GET', '/api/project_image?' + query)
        response = connection.getresponse()
        assert response.status == 200
        assert response.getheader('Content-Type') == 'image/png'
        assert response.getheader('Cache-Control') == 'no-store'
        assert response.getheader('X-Content-Type-Options') == 'nosniff'
        assert response.read() == b'png data'
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture
def queue_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Use a profile-free queue rooted in a temporary directory.

    :param tmp_path: Temporary directory.
    :param monkeypatch: Queue path override.
    :return: Queue root.
    """
    dev.get_base_params('SPIROU')
    monkeypatch.setattr(queue, 'get_queue_path', lambda params: str(tmp_path))
    return tmp_path


def _publish(root: Path, monkeypatch: pytest.MonkeyPatch,
             claim: str = '') -> Path:
    """Publish a real progress pointer for the test QID.

    :param root: Queue root.
    :param monkeypatch: Environment override.
    :param claim: Optional locked queue claim identity.
    :return: Attempt file path.
    """
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    env = stats.progress_environment(str(root / 'output' / 'stats'), QID,
                                     claim or None)
    stats.publish_progress(env, QID)
    return Path(env['APERO_PROGRESS_FILE'])


def _claim(root: Path) -> str:
    """Claim the test item and return its identity.

    :param root: Queue root.
    :return: Newly created claim token.
    """
    group, run = QID.split('/')
    assert queue.move_run_file(str(root), group, run, 'pending', 'running')
    return queue.base.load_yaml(str(root / 'running' / QID))['progress_claim']


def test_pending_preprocessing_has_a_declared_plan(queue_root: Path) -> None:
    """Show preprocessing stages before a worker or event file exists.

    :param queue_root: isolated queue directory
    :return: None
    """
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('recipe: apero_preprocess_spirou\nstate: pending\n')
    params = dev.get_base_params('SPIROU')
    result = gui.get_task_progress(params, QID)
    assert result['attempt'] is None
    assert result['events'] == []
    assert result['plan'][0]['name'] == 'Recipe'
    children = result['plan'][0]['children']
    assert len(children) == 2
    assert len(children[1]['children']) >= 7
    stages = children[1]['children']
    reference = next(stage for stage in stages if stage['func'] and
                     stage['func'].endswith('median_one_over_f_noise'))
    assert [child['func'].rsplit('.', 1)[-1]
            for child in reference['children']] == [
                'ref_top_bottom', 'median_filter_dark_amp',
                'median_one_over_f_noise']


def test_generic_recipe_plan_and_event_authorization(
        queue_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Use recipe declarations for pending and verified live function links.

    :param queue_root: Isolated queue directory.
    :param monkeypatch: Queue and progress isolation.
    :return: None.
    """
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('recipe: apero_dark_spirou\nstate: pending\n')
    params = dev.get_base_params('SPIROU')
    result = gui.get_task_progress(params, QID)
    function = 'apero.science.calib.dark.measure_dark'
    assert any(node['func'] == function
               for node in result['plan'][0]['children'])
    assert gui.get_task_function(params, QID, None, function)['error'] is None
    path, declarations = plan.recipe_declarations('apero_dark_spirou',
                                                   gui.APERO_SOURCE_ROOT)
    declared = next(item for item in declarations if item['func'] == function)
    claim = _claim(queue_root)
    attempt = _publish(queue_root, monkeypatch, claim)
    event = dict(event='step_start', path=['Recipe', 'Dark'], src_file=path,
                 src_line=declared['line'], func=function)
    attempt.write_text(json.dumps(event) + '\n')
    result = gui.get_task_progress(params, QID, attempt.stem)
    assert result['events'][0]['func'] == function
    tree = progress_tree.from_events(result['plan'], result['events'])
    assert tree[0]['children'][-1]['func'] == function
    source = gui.get_task_function(params, QID, attempt.stem, function)
    assert source['error'] is None
    event['func'] = 'apero.base.base.os'
    attempt.write_text(json.dumps(event) + '\n')
    result = gui.get_task_progress(params, QID, attempt.stem)
    assert 'func' not in result['events'][0]
    assert gui.get_task_function(params, QID, attempt.stem,
                                 event['func'])['error']


@pytest.mark.parametrize('instrument', ['spirou', 'nirps_ha', 'nirps_he'])
def test_all_recipe_plans_resolve_declared_functions(
        queue_root: Path, instrument: str) -> None:
    """Resolve every plan and work-function declaration for an instrument.

    :param queue_root: Isolated queue directory.
    :param instrument: Instrument recipe directory.
    :return: None.
    """
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    params = dev.get_base_params('SPIROU')
    params['OBS.INSTRUMENT'] = instrument.upper()
    recipe_dir = Path(gui.APERO_SOURCE_ROOT) / 'recipes' / instrument
    recipes = sorted(recipe_dir.glob('apero_*.py'))
    assert len(recipes) == 24
    for recipe in recipes:
        pending.write_text('recipe: {0}\n'.format(recipe.stem))
        result = gui.get_task_progress(params, QID)
        assert result['plan'], recipe.name
        _, declarations = plan.recipe_declarations(recipe.stem,
                                                    gui.APERO_SOURCE_ROOT)
        functions = {item['func'] for item in declarations if item['func']}
        nodes = list(result['plan'])
        while nodes:
            node = nodes.pop()
            if node.get('func'):
                functions.add(node['func'])
            nodes.extend(node.get('children') or [])
        if recipe.stem != 'apero_skycorr_nirps_he':
            assert functions, recipe.name
        for function in functions:
            source = gui.get_task_function(params, QID, None, function)
            if function.startswith('lbl.'):
                if gui.importlib.util.find_spec('lbl') is None:
                    assert source['error']
                    continue
            assert source['error'] is None, (recipe.name, function, source)
            assert source['lines'], (recipe.name, function)
            assert source['doc'], (recipe.name, function)


def test_lbl_source_is_optional_and_restricted(
        queue_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Resolve only declared LBL entry points when the package is installed.

    :param queue_root: Isolated queue directory and fake package location.
    :param monkeypatch: Optional package discovery override.
    :return: None.
    """
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('recipe: apero_lbl_compute_spirou\n')
    params = dev.get_base_params('SPIROU')
    function = 'lbl.recipes.lbl_compute.main'
    find_spec = gui.importlib.util.find_spec
    monkeypatch.setattr(gui.importlib.util, 'find_spec',
                        lambda name: None if name == 'lbl' else find_spec(name))
    assert gui.get_task_function(params, QID, None, function)['error']
    package = queue_root / 'lbl'
    recipes = package / 'recipes'
    recipes.mkdir(parents=True)
    (recipes / 'lbl_compute.py').write_text(
        'def main():\n    """Run the LBL computation."""\n    pass\n')
    spec = SimpleNamespace(submodule_search_locations=[str(package)])
    monkeypatch.setattr(gui.importlib.util, 'find_spec',
                        lambda name: spec if name == 'lbl' else find_spec(name))
    source = gui.get_task_function(params, QID, None, function)
    assert source['error'] is None
    assert source['doc'] == 'Run the LBL computation.'
    other = 'lbl.recipes.lbl_mask.main'
    assert gui.get_task_function(params, QID, None, other)['error']


@pytest.mark.parametrize('instrument', ['spirou', 'nirps_ha', 'nirps_he'])
def test_pending_localisation_has_a_declared_plan(queue_root: Path,
                                                  instrument: str) -> None:
    """Expose known localisation phases and their source before execution.

    :param queue_root: Isolated queue directory.
    :param instrument: Recipe instrument suffix.
    :return: None.
    """
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('recipe: apero_loc_{0}\n'.format(instrument))
    params = dev.get_base_params('SPIROU')
    result = gui.get_task_progress(params, QID)
    assert result['attempt'] is None
    children = result['plan'][0]['children']
    assert [child['name'] for child in children] == [
        'Prepare localisation inputs', 'Group inputs by fiber',
        'Build combined order maps', 'Write combined localisation calibration',
        'Write localisation summary']
    for child in children:
        function = child['func']
        if function is not None:
            source = gui.get_task_function(params, QID, None, function)
            assert source['error'] is None
            assert source['function'] == function
            assert source['doc']


def test_localisation_runtime_plan_is_rebuilt_from_fibers(
        queue_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Authorize only built-in functions for classified fiber groups.

    :param queue_root: Isolated queue directory.
    :param monkeypatch: Queue and progress isolation.
    :return: None.
    """
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('recipe: apero_loc_spirou\nstate: pending\n')
    claim = _claim(queue_root)
    attempt = _publish(queue_root, monkeypatch, claim)
    injected = dict(name='injected', func='apero.base.base.os', children=[])
    event = dict(event='plan', fiber_groups=['AB', 'C'], plan=[injected])
    start = dict(event='step_start',
                 path=['Recipe', 'Localize orders for fiber group AB'])
    attempt.write_text(json.dumps(event) + '\n' + json.dumps(start) + '\n')
    params = dev.get_base_params('SPIROU')
    result = gui.get_task_progress(params, QID, attempt.stem)
    nodes = result['plan'][0]['children']
    localize = next(node for node in nodes if node['name'] ==
                    'Localize orders for fiber group AB')
    assert result['events'][0]['plan'] == result['plan']
    assert localize['func'].endswith('.calc_localisation')
    tree = progress_tree.from_events(result['plan'], result['events'])
    live = next(node for node in tree[0]['children']
                if node['name'] == localize['name'])
    assert live['status'] == 'running'
    assert live['func'] == localize['func']
    for node in nodes:
        if node['func'] is not None:
            source = gui.get_task_function(params, QID, attempt.stem,
                                           node['func'])
            assert source['error'] is None
    assert gui.get_task_function(params, QID, attempt.stem,
                                 'apero.base.base.os')['error']
    for fibers in [['C', 'AB'], ['AB', 'AB'], [None], [''] * 257, None]:
        event['fiber_groups'] = fibers
        attempt.write_text(json.dumps(event) + '\n')
        result = gui.get_task_progress(params, QID, attempt.stem)
        assert 'plan' not in result['events'][0]
        assert len(result['plan'][0]['children']) == 5


def test_claimed_delayed_publish_and_disabled_retry(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A delayed old publisher cannot replace a retry's pointer.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment override.
    :return: None.
    """
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('runstring: true\nstate: pending\n')
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    group, run = QID.split('/')
    first = _claim(queue_root)
    stats_dir = str(queue_root / 'output' / 'stats')
    old_env = stats.progress_environment(stats_dir, QID, first)
    old_path = Path(old_env['APERO_PROGRESS_FILE'])
    old_path.write_text('{"event":"old"}\n')
    assert queue.move_run_file(str(queue_root), group, run, 'running',
                               'pending')
    second = _claim(queue_root)
    new_path = _publish(queue_root, monkeypatch, second)
    new_path.write_text('{"event":"new"}\n')
    stats.publish_progress(old_env, QID)
    params = dev.get_base_params('SPIROU')
    result = gui.get_task_progress(params, QID)
    assert result['attempt'] == new_path.stem
    assert result['events'] == [dict(event='new')]
    assert not result['stale']
    guard = old_path.parent / ('claim-' + first + '.json')
    assert json.loads(guard.read_text()) == {}
    assert queue.move_run_file(str(queue_root), group, run, 'running',
                               'pending')
    third = _claim(queue_root)
    monkeypatch.delenv('APERO_QUEUE_PROGRESS')
    disabled = stats.progress_environment(stats_dir, QID, third)
    stats.publish_progress(disabled, QID)
    result = gui.get_task_progress(params, QID, new_path.stem)
    assert result['attempt'] is None
    assert result['events'] == []
    assert result['reset']


def test_claim_attempt_staleness_tracks_queue_state(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only a verified running/completed claim is shown as current."""
    group, run = QID.split('/')
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('runstring: true\nstate: pending\n')
    claim = _claim(queue_root)
    attempt_path = _publish(queue_root, monkeypatch, claim)
    attempt_path.write_text('{"event":"step_start"}\n')
    params = dev.get_base_params('SPIROU')

    result = gui.get_task_progress(params, QID)

    assert result['state'] == queue.QUEUE_RUNNING_DIR
    assert result['attempt'] == attempt_path.stem
    assert not result['stale']
    assert queue.move_run_file(str(queue_root), group, run,
                               queue.QUEUE_RUNNING_DIR,
                               queue.QUEUE_COMPLETE_DIR)
    result = gui.get_task_progress(params, QID, attempt_path.stem)
    assert result['state'] == queue.QUEUE_COMPLETE_DIR
    assert not result['stale']
    assert not result['reset']
    assert queue.move_run_file(str(queue_root), group, run,
                               queue.QUEUE_COMPLETE_DIR,
                               queue.QUEUE_PENDING_DIR)
    result = gui.get_task_progress(params, QID, attempt_path.stem)
    assert result['state'] == queue.QUEUE_PENDING_DIR
    assert result['stale']


def test_source_requires_recorded_location_and_returns_docs(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Return source context only for a location recorded by this attempt."""
    group, run = QID.split('/')
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('runstring: true\nstate: pending\n')
    claim = _claim(queue_root)
    source_file = Path(__file__).parents[1] / (
        'apero/recipes/spirou/apero_loc_spirou.py')
    source_lines = source_file.read_text().splitlines()
    line = next(index for index, value in enumerate(source_lines, start=1)
                if 'progress.mark(str(textentry' in value)
    attempt_path = _publish(queue_root, monkeypatch, claim)
    event = dict(event='step_start', path=['Recipe', 'Prepare inputs'],
                 src_file=str(source_file), src_line=line)
    attempt_path.write_text(json.dumps(event) + '\n')
    params = dev.get_base_params('SPIROU')

    result = gui.get_task_source(params, QID, attempt_path.stem,
                                 str(source_file), line)

    assert result['error'] is None
    assert result['file'] == source_file.name
    assert any(item[0] == line for item in result['lines'])
    assert len(result['lines']) <= 11
    assert result['lines'][0][0] == line
    assert result['function'] == '__main__'
    assert result['doc']
    rejected = gui.get_task_source(params, QID, attempt_path.stem,
                                   str(source_file), line + 1)
    assert rejected['error']
    outside = queue_root / 'private.py'
    outside.write_text('secret = True\n')
    attempt_path.write_text(json.dumps(dict(
        event='step_start', path=['Recipe', 'Outside'],
        src_file=str(outside), src_line=1)) + '\n')
    rejected = gui.get_task_source(params, QID, attempt_path.stem,
                                   str(outside), 1)
    assert rejected['error']
    assert queue.move_run_file(str(queue_root), group, run,
                               queue.QUEUE_RUNNING_DIR,
                               queue.QUEUE_COMPLETE_DIR)


def test_declared_function_source_is_available_before_execution(
        queue_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Only a function declared by the task plan is available to the viewer.

    :param queue_root: isolated queue directory
    :param monkeypatch: queue and progress isolation
    :return: None
    """
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('recipe: apero_preprocess_spirou\nstate: pending\n')
    params = dev.get_base_params('SPIROU')
    function = 'apero.science.preprocessing.detector.correct_cosmics'
    result = gui.get_task_function(params, QID, None, function)
    assert result['error'] is None
    assert result['file'] == 'detector.py'
    assert result['function'] == function
    assert any('def correct_cosmics(' in line[1] for line in result['lines'])
    assert 'cosmic' in result['doc'].lower()
    rejected = gui.get_task_function(params, QID, None, 'os.system')
    assert rejected['error']
    assert gui.get_task_function(params, QID, 'a' * 32, function)['error']
    claim = _claim(queue_root)
    attempt = _publish(queue_root, monkeypatch, claim)
    result = gui.get_task_function(params, QID, attempt.stem, function)
    assert result['error'] is None
    rejected = gui.get_task_function(params, QID, attempt.stem,
                                     'apero.base.base.os')
    assert rejected['error']


def test_concurrent_publications_do_not_replace_first(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Competing publishers for one claim cannot overwrite the winner.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment override.
    :return: None.
    """
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.write_text('runstring: true\nstate: pending\n')
    claim = _claim(queue_root)
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    stats_dir = str(queue_root / 'output' / 'stats')
    envs = [stats.progress_environment(stats_dir, QID, claim)
            for _ in range(2)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda env: stats.publish_progress(env, QID), envs))
    pointer = Path(envs[0]['APERO_PROGRESS_FILE']).parent
    pointer = pointer / ('claim-' + claim + '.json')
    winner = json.loads(pointer.read_text())['file']
    loser = next(env for env in envs
                 if Path(env['APERO_PROGRESS_FILE']).name != winner)
    stats.publish_progress(loser, QID)
    assert json.loads(pointer.read_text())['file'] == winner


def test_snapshot_partial_lines_and_attempt_reset(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only complete object events are returned, with stale/reset metadata.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment override.
    :return: None.
    """
    attempt = _publish(queue_root, monkeypatch)
    attempt.write_bytes(b'{"event":"one"}\ninvalid\n42\n{"event":"two"}')
    result = gui.get_task_progress(None, QID)
    assert result['attempt'] == attempt.stem
    assert result['events'] == [dict(event='one')]
    assert result['stale']
    assert not result['reset']
    pending = queue_root / 'pending' / QID
    pending.parent.mkdir(parents=True)
    pending.touch()
    assert gui.get_task_progress(None, QID)['stale']
    pending.unlink()
    run = queue_root / 'running' / QID
    run.parent.mkdir(parents=True)
    run.touch()
    with attempt.open('ab') as stream:
        stream.write(b'\n')
    result = gui.get_task_progress(None, QID, attempt.stem)
    assert result['events'] == [dict(event='one'), dict(event='two')]
    assert result['stale']
    replacement = _publish(queue_root, monkeypatch)
    result = gui.get_task_progress(None, QID, attempt.stem)
    assert result['attempt'] == replacement.stem
    assert result['events'] == []
    assert result['reset']
    (replacement.parent / 'current.json').unlink()
    result = gui.get_task_progress(None, QID, replacement.stem)
    assert result['attempt'] is None
    assert result['reset']


@pytest.mark.parametrize('failure', ['disabled', 'storage'])
def test_retry_without_progress_keeps_old_events_stale(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch, failure: str,
) -> None:
    """An unrecorded retry cannot make a retained pointer current.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment and storage overrides.
    :param failure: Reason the retry cannot record progress.
    :return: None.
    """
    previous = _publish(queue_root, monkeypatch)
    previous.write_text('{"event":"old"}\n')
    run = queue_root / 'running' / QID
    run.parent.mkdir(parents=True)
    run.touch()
    if failure == 'disabled':
        monkeypatch.delenv('APERO_QUEUE_PROGRESS')
    else:
        def unavailable(*args: object, **kwargs: object) -> None:
            """Simulate a progress directory that cannot be created."""
            raise OSError('unavailable')

        monkeypatch.setattr(stats.os, 'makedirs', unavailable)
    env = stats.progress_environment(str(queue_root / 'output' / 'stats'),
                                     QID)
    assert 'APERO_PROGRESS_FILE' not in env
    stats.publish_progress(env, QID)
    result = gui.get_task_progress(None, QID)
    assert result['state'] == queue.QUEUE_RUNNING_DIR
    assert result['attempt'] == previous.stem
    assert result['events'] == [dict(event='old')]
    assert result['stale']


def test_out_of_order_publication_is_never_current(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A delayed older publisher cannot be presented as the current run.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment override.
    :return: None.
    """
    monkeypatch.setenv('APERO_QUEUE_PROGRESS', '1')
    stats_dir = str(queue_root / 'output' / 'stats')
    older = stats.progress_environment(stats_dir, QID)
    newer = stats.progress_environment(stats_dir, QID)
    old_path = Path(older['APERO_PROGRESS_FILE'])
    new_path = Path(newer['APERO_PROGRESS_FILE'])
    old_path.write_text('{"event":"old"}\n')
    new_path.write_text('{"event":"new"}\n')
    run = queue_root / 'running' / QID
    run.parent.mkdir(parents=True)
    run.touch()
    stats.publish_progress(newer, QID)
    assert gui.get_task_progress(None, QID)['stale']
    stats.publish_progress(older, QID)
    result = gui.get_task_progress(None, QID, new_path.stem)
    assert result['attempt'] == old_path.stem
    assert result['events'] == [dict(event='old')]
    assert result['reset']
    assert result['stale']


def test_progress_rejects_bad_qid_and_pointer(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject traversal, mismatched QIDs and non-UUID pointer names.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment override.
    :return: None.
    """
    assert gui.get_task_progress(None, '../outside')['error']
    attempt = _publish(queue_root, monkeypatch)
    pointer = attempt.parent / 'current.json'
    for data in [dict(qid=QID, file='../outside.jsonl'),
                 dict(qid='other', file=attempt.name),
                 dict(qid=QID, file='f' * 32 + '.jsonl/extra')]:
        pointer.write_text(json.dumps(data))
        result = gui.get_task_progress(None, QID)
        assert result['attempt'] is None
        assert result['events'] == []
    pointer.write_text('{')
    assert gui.get_task_progress(None, QID)['events'] == []
    pointer.write_bytes(b' ' * (gui.GUI_PROGRESS_POINTER_BYTES + 1))
    assert gui.get_task_progress(None, QID)['attempt'] is None


@pytest.mark.parametrize('action', ['replace', 'remove'])
def test_pointer_change_discards_snapshot(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch, action: str,
) -> None:
    """A pointer change during a read cannot return the old attempt.

    :param queue_root: Temporary queue root.
    :param monkeypatch: File read override.
    :param action: Replace or remove the pointer while reading.
    :return: None.
    """
    attempt = _publish(queue_root, monkeypatch)
    attempt.write_text('{"event":"old"}\n')
    read_file = gui._read_progress_file

    def change_pointer(directory: int, name: str, limit: int,
                       tail: bool = False) -> tuple[bytes, bool]:
        """Change the pointer after opening the old event file.

        :param directory: Open directory descriptor.
        :param name: Filename being read.
        :param limit: Maximum read size.
        :param tail: Whether to read the file tail.
        :return: Original file bytes and truncation flag.
        """
        result = read_file(directory, name, limit, tail)
        if name == attempt.name:
            if action == 'replace':
                _publish(queue_root, monkeypatch)
            else:
                (attempt.parent / 'current.json').unlink()
        return result

    monkeypatch.setattr(gui, '_read_progress_file', change_pointer)
    result = gui.get_task_progress(None, QID)
    assert result['attempt'] is None
    assert result['events'] == []
    assert result['reset']


@pytest.mark.parametrize('component', ['output', 'progress', 'hash',
                                       'pointer', 'attempt'])
def test_progress_rejects_symlink_components(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch, component: str,
) -> None:
    """No untrusted progress path component can redirect a read.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment override.
    :param component: Component replaced by a symlink.
    :return: None.
    """
    outside = queue_root.parent / ('outside-' + component)
    outside.mkdir()
    attempt = _publish(queue_root, monkeypatch)
    attempt.write_text('{"event":"secret"}\n')
    target = dict(output=queue_root / 'output',
                  progress=queue_root / 'output' / 'progress',
                  hash=attempt.parent, pointer=attempt.parent / 'current.json',
                  attempt=attempt)[component]
    moved = outside / target.name
    target.rename(moved)
    target.symlink_to(moved, target_is_directory=moved.is_dir())
    assert gui.get_task_progress(None, QID)['events'] == []


def test_missing_claim_pointer_never_uses_legacy_attempt(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing claim pointer cannot expose an older legacy attempt.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment overrides.
    :return: None.
    """
    old = _publish(queue_root, monkeypatch)
    old.write_text('{"event":"old"}\n')
    claim = 'a' * 32
    run = queue_root / 'running' / QID
    run.parent.mkdir(parents=True)
    run.write_text('progress_claim: ' + claim + '\n')
    result = gui.get_task_progress(None, QID, old.stem)
    assert result['attempt'] is None
    assert result['reset'] and not result['events']
    _publish(queue_root, monkeypatch, claim)
    current = gui.get_task_progress(None, QID)
    assert current['attempt'] != old.stem
    assert not current['stale']


def test_progress_snapshot_is_bounded(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Large files return only a bounded tail of complete events.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment override.
    :return: None.
    """
    attempt = _publish(queue_root, monkeypatch)
    monkeypatch.setattr(gui, 'GUI_PROGRESS_MAX_BYTES', 64)
    attempt.write_bytes(b'x' * 100 + b'\n{"event":"last"}\n')
    result = gui.get_task_progress(None, QID)
    assert result['truncated']
    assert result['events'] == [dict(event='last')]


def test_progress_http_endpoint(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The GET route returns the same QID-scoped snapshot as the helper.

    :param queue_root: Temporary queue root.
    :param monkeypatch: Environment override.
    :return: None.
    """
    attempt = _publish(queue_root, monkeypatch)
    plan = [dict(name='Files', loop=True, children=[
        dict(name='Correct', func='module.correct', children=[])])]
    events = [dict(event='plan', plan=plan),
              dict(event='step_start', path=['Files'], items=['one'])]
    attempt.write_text(''.join(json.dumps(event) + '\n' for event in events))
    params = dev.get_base_params('SPIROU')
    handler = gui._make_handler(params, gui.GuiState(), 100)
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection(*server.server_address, timeout=5)
    try:
        query = urlencode(dict(qid=QID, attempt='old'))
        connection.request('GET', '/api/progress?' + query)
        response = connection.getresponse()
        result = json.loads(response.read())
        assert response.status == 200
        assert result['attempt'] == attempt.stem
        assert result['events'] == events
        item = result['tree'][0]['children'][0]
        assert item['name'] == 'one'
        assert item['children'][0]['func'] == 'module.correct'
        assert result['reset']
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_source_http_endpoint(
    queue_root: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Serve code context for a source location in the selected attempt."""
    source_file = Path(__file__).parents[1] / (
        'apero/recipes/spirou/apero_loc_spirou.py')
    source_lines = source_file.read_text().splitlines()
    line = next(index for index, value in enumerate(source_lines, start=1)
                if 'progress.mark(str(textentry' in value)
    attempt = _publish(queue_root, monkeypatch)
    event = dict(event='step_start', path=['Recipe', 'Prepare inputs'],
                 src_file=str(source_file), src_line=line)
    attempt.write_text(json.dumps(event) + '\n')
    params = dev.get_base_params('SPIROU')
    handler = gui._make_handler(params, gui.GuiState(), 100)
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection(*server.server_address, timeout=5)
    try:
        query = urlencode(dict(qid=QID, attempt=attempt.stem,
                               file=str(source_file), line=line))
        connection.request('GET', '/api/source?' + query)
        response = connection.getresponse()
        result = json.loads(response.read())
        assert response.status == 200
        assert result['file'] == source_file.name
        assert result['line'] == line
        assert result['doc']
        assert any(item[0] == line for item in result['lines'])
        query = urlencode(dict(qid=QID, attempt=attempt.stem,
                               file=str(source_file), line=line + 1))
        connection.request('GET', '/api/source?' + query)
        response = connection.getresponse()
        assert response.status == 404
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================