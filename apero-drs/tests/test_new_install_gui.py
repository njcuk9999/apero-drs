#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test the profile-free onboarding GUI."""

import ast
import html
import http.client
import json
import os
import time
import re
import select
import shutil
import signal
import socket
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator

import apero
import aperocore
import pytest
from astropy.io import fits
from aperocore import drs_lang
from aperocore.drs_lang.tables import default_text
from aperocore.gui import webapp
from apero.tools.module.new_install import cli
from apero.tools.module.new_install import controller
from apero.tools.module.new_install import discovery
from apero.tools.module.new_install import gui
from apero.tools.module.new_install import raw
from apero.tools.module.new_install import review
from apero.tools.module.new_install import runner
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_gui'
__version__ = apero.__version__
__authors__ = apero.__authors__
__date__ = apero.__date__
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'apero-drs/apero/tools/recipes/dev/apero_new_inst.py'

# =============================================================================
# Define functions
# =============================================================================
@pytest.fixture(autouse=True)
def development_params(spirou_params: Any) -> None:
    """Use the profile-free APERO development setup.

    :param spirou_params: Development parameters fixture.
    :return: None.
    """
    assert spirou_params is not None


@pytest.fixture
def running_server() -> Iterator[tuple]:
    """Start and reliably stop the actual HTTP handler on loopback.

    :return: Application and bound port.
    """
    app = gui.OnboardingApp()
    server = ThreadingHTTPServer(('127.0.0.1', 0), gui._handler(app))
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        yield app, server.server_port
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
        app.jobs.shutdown()
        assert not thread.is_alive()


@pytest.fixture
def inputs(tmp_path: Path) -> dict:
    """Create isolated protected roots and explicit workspace inputs.

    :param tmp_path: Temporary test directory.
    :return: JSON-compatible workspace inputs.
    """
    raw = tmp_path / 'raw'
    protected = tmp_path / 'protected'
    raw.mkdir()
    protected.mkdir()
    (raw / 'sentinel').write_text('raw')
    (protected / 'sentinel').write_text('protected')
    return dict(workspace=str(tmp_path / 'work'), raw=str(raw),
                protect=[str(protected)], instrument='TEST', base='SPIROU')


def _request(port: int, method: str, route: str, body: Any = None,
             headers: Any = None) -> tuple:
    """Send one request to the actual bound server.

    :param port: Local server port.
    :param method: HTTP method.
    :param route: Request path.
    :param body: Optional JSON request object.
    :param headers: Optional explicit HTTP headers.
    :return: HTTP status, response headers, and body bytes.
    """
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        request_headers = dict(headers or {})
        payload = None
        if body is not None:
            payload = json.dumps(body)
            request_headers.setdefault('Content-Type', 'application/json')
        connection.request(method, route, body=payload, headers=request_headers)
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def _post(server: tuple, route: str, body: dict) -> tuple:
    """Send a token-authenticated JSON operation.

    :param server: Application and local port.
    :param route: API route.
    :param body: JSON request object.
    :return: HTTP status, headers and decoded response object.
    """
    app, port = server
    data = dict(body, csrf=app.token)
    status, headers, payload = _request(port, 'POST', route, data)
    return status, headers, json.loads(payload)


def test_core_routes_are_not_registered() -> None:
    """Keep every inherited API route unavailable.

    :return: None.
    """
    app = gui.OnboardingApp()
    assert app.get_routes == {}
    assert set(app.post_routes) == {
        '/api/create', '/api/reset-workspace', '/api/open', '/api/draft',
        '/api/scan',
        '/api/header-index',
        '/api/directories', '/api/workspace-info', '/api/prepare',
        '/api/revalidate',
        '/api/transition',
        '/api/run-stage',
        '/api/stage-log', '/api/stage-plot', '/api/shutdown',
        '/api/stage-parameters', '/api/stop-stage', '/api/file-run',
        '/api/docs', '/api/step-run',
        '/api/add-definition', '/api/input-files', '/api/stage-figure',
        '/api/stage-plot-loop', '/api/review', '/api/review-report',
        '/api/publish', '/api/publish-dry-run', '/api/publish-file',
        '/api/publish-edit', '/api/publish-apply', '/api/publish-undo',
        '/api/publish-verify', '/api/publish-messages', '/api/publish-git',
        '/api/publish-step', '/api/publish-assets', '/api/fits/plot',
        '/api/figure/send', '/api/figure/close'}


def test_page_tokens_and_http_boundary(running_server: tuple,
                                       inputs: dict) -> None:
    """Expose no paths or inherited API and reject cross-origin requests.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :return: None.
    """
    app, port = running_server
    status, headers, page = _request(port, 'GET', '/')
    assert status == 200
    assert app.token.encode() in page
    assert inputs['raw'].encode() not in page
    assert inputs['protect'][0].encode() not in page
    assert str(ROOT).encode() not in page
    assert b'XX_T' not in page
    assert b'/static/core/gui_base.css' in page
    assert b'/static/core/gui_core.js' in page
    assert b'id="topbar"' in page
    assert b'id="global-actions"' in page
    assert b'id="tabbar"' in page
    assert b'id="refresh-onboarding"' in page
    assert b'id="shutdown-onboarding"' in page
    assert b'id="stage-plan"' not in page
    assert b'id="run-stage"' in page
    assert b'id="stage-log"' in page
    # plots open in apero_queue's shared interactive viewer
    assert b'id="lightbox"' in page and b'id="lb-mpl"' in page
    assert b'/static/app/apero_icon.ico' in page
    assert b'data-top-tab="docs"' in page
    assert b'id="docs-panel"' in page
    assert page.count(b'class="browse-directory"') == 2
    assert b'id="protected-roots"' in page
    assert b'id="add-protected-root"' in page
    assert b'name="protect" rows="3" hidden' in page
    assert b'data-doc-link="workspace"' in page
    assert b'data-doc-link="raw"' in page
    assert b'data-doc-link="instrument"' in page
    assert b'data-doc-link="protected"' in page
    assert b'id="index-headers"' in page
    assert b'id="header-index"' in page
    assert b'data-instrument-example="SPIROU"' in page
    assert b'data-instrument-example="NIRPS"' in page
    assert b'id="approve-raw"' in page
    assert b'id="advanced-stage"' not in page
    assert b'id="stage-evidence"' not in page
    assert b'id="next-stage"' in page
    assert b'id="configuration-panel"' in page
    assert b'id="prepare-configuration"' in page
    assert b'id="approve-configuration"' in page
    assert b'id="stage-panel"' in page
    assert b'<label>XX_T55_XX<input' not in page
    assert page.count(b'data-help-key=') == 5
    assert b'class="wide path-field" title=' not in page
    assert b'class="wide protected-field" title=' not in page
    javascript = (ROOT / 'apero-drs/apero/tools/module/new_install/static/'
                  'onboarding.js').read_bytes()
    assert b"post('/api/directories'" in javascript
    assert b'GUI.dialog' in javascript
    assert b'addProtectedRoot' in javascript
    css = (ROOT / 'apero-drs/apero/tools/module/new_install/static/'
           'onboarding.css').read_bytes()
    assert b'position: fixed; left: 0;' in css
    assert b'top: var(--onboarding-navbar-height, 101px)' in css
    assert b'grid-column: 2' in css
    assert b'id="tabbar"' in page
    assert b'id="refresh-onboarding"' in page
    assert _request(port, 'GET', '/static/app/apero_icon.ico')[0] == 200
    assert headers['Cache-Control'] == 'no-store'
    assert b'/static/app/onboarding.js' in page
    assert "frame-ancestors 'none'" in headers['Content-Security-Policy']
    assert "img-src 'self' data:" in headers['Content-Security-Policy']
    assert _request(port, 'GET', '/', headers=dict(Host='evil.test'))[0] == 403
    origin = dict(Origin='https://evil.test')
    assert _request(port, 'GET', '/', headers=origin)[0] == 403
    assert _request(port, 'GET', '/?csrf=' + app.token)[0] == 400
    # interactive figures: mpl.js lays out with style attributes and the
    #    shared transport long-polls with a query (the only one accepted)
    policy = headers['Content-Security-Policy']
    assert "style-src-attr 'unsafe-inline'" in policy
    assert "script-src 'self';" in policy
    assert _request(port, 'GET', '/api/figure/poll?id=none&wait=0')[0] == 410
    assert _request(port, 'GET', '/api/figure/mpl.js?x=1')[0] == 400
    assert _request(port, 'GET', '/static/app/index.html')[0] == 404
    core = webapp.GuiApp()
    for path in core.get_routes:
        response = _request(port, 'GET', path)
        if path in ('/api/figure/mpl.js', '/api/figure/mpl.css'):
            assert response[0] == 200
        elif path == '/api/figure/poll':
            assert response[0] == 410
        else:
            assert response[0] == 404
    for path in core.post_routes:
        if path not in app.post_routes:
            assert _post(running_server, path, {})[0] == 404
    core.jobs.shutdown()
    for path in ('/api/state', '/api/runtime_info', '/api/fs/list',
                 '/api/files', '/api/jobs', '/api/figure', '/api/templates',
                 '/etc/passwd'):
        assert _request(port, 'GET', path)[0] == 404
    assert _request(port, 'GET', '/_images/home.png')[0] == 200
    for path in ('/api/fs/delete', '/api/job',
                 '/api/figure', '/api/templates', '/api/process'):
        assert _post(running_server, path, {})[0] == 404
    assert _request(port, 'GET', '/')[0] == 200
    assert not Path(inputs['workspace']).exists()


def test_workspace_info_loads_saved_inputs(running_server: tuple,
                                          inputs: dict) -> None:
    """Inspect saved workspace identity without supplying its other fields.

    :param running_server: Restricted loopback onboarding server.
    :param inputs: Isolated workspace, raw directory and protected roots.
    :return: None.
    """
    path = Path(inputs['workspace'])
    assert _post(running_server, '/api/workspace-info',
                 dict(workspace=str(path)))[2]['status'] == 'missing'
    path.mkdir()
    assert _post(running_server, '/api/workspace-info',
                 dict(workspace=str(path)))[2]['status'] == 'empty'
    assert _post(running_server, '/api/create', inputs)[0] == 200
    result = _post(running_server, '/api/workspace-info',
                   dict(workspace=str(path)))
    assert result[0] == 200
    assert result[2]['status'] == 'workspace'
    assert result[2]['instrument'] == inputs['instrument']
    assert result[2]['base_instrument'] == inputs['base']
    assert result[2]['raw'] == inputs['raw']
    assert inputs['protect'][0] in result[2]['protected_roots']
    unrelated = path.parent / 'unrelated'
    unrelated.mkdir()
    (unrelated / 'keep').write_text('unchanged', encoding='utf-8')
    result = _post(running_server, '/api/workspace-info',
                   dict(workspace=str(unrelated)))
    assert result[2]['status'] == 'nonempty'
    assert (unrelated / 'keep').read_text(encoding='utf-8') == 'unchanged'
    alias = path.parent / 'workspace-link'
    alias.symlink_to(path, target_is_directory=True)
    assert _post(running_server, '/api/workspace-info',
                 dict(workspace=str(alias)))[0] == 400


def test_directory_picker_lists_only_real_directories(
        running_server: tuple, tmp_path: Path) -> None:
    """Browse directories without exposing files, links or write APIs.

    :param running_server: Running loopback onboarding server.
    :param tmp_path: Isolated picker directory tree.
    :return: None.
    """
    root = tmp_path / 'browse'
    child = root / 'child'
    child.mkdir(parents=True)
    (root / 'file.txt').write_text('secret')
    flat = root / 'engineering_flat.fits'
    fits.PrimaryHDU().writeto(flat)
    (root / 'flat-link.fits').symlink_to(flat)
    outside = tmp_path / 'outside'
    outside.mkdir()
    (root / 'link').symlink_to(outside, target_is_directory=True)
    status, headers, result = _post(running_server, '/api/directories',
                                    dict(path=str(root)))
    assert status == 200
    assert result['path'] == str(root)
    assert result['entries'] == [dict(name='child', path=str(child))]
    assert result['files'] == []
    assert 'secret' not in json.dumps(result)
    status, headers, result = _post(running_server, '/api/directories',
                                    dict(path=str(root), include_files=True))
    assert status == 200
    assert result['entries'] == [dict(name='child', path=str(child))]
    assert result['files'] == [dict(name=flat.name, path=str(flat))]
    status, headers, result = _post(running_server, '/api/directories',
                                    dict(path=str(root / 'file.txt')))
    assert status == 400
    status, headers, result = _post(running_server, '/api/directories',
                                    dict(path=str(root / 'link')))
    assert status == 400


def test_input_file_picker_is_scoped_to_raw_root(running_server: tuple,
                                                 inputs: dict,
                                                 tmp_path: Path) -> None:
    """List raw FITS names but refuse directories outside the selected root.

    :param running_server: Restricted loopback onboarding server.
    :param inputs: Explicit isolated workspace inputs.
    :param tmp_path: Temporary path for the outside directory.
    :return: None.
    """
    fits.PrimaryHDU().writeto(Path(inputs['raw']) / 'dark.fits')
    (Path(inputs['raw']) / 'notes.txt').write_text('private')
    outside = tmp_path / 'outside-files'
    outside.mkdir()
    fits.PrimaryHDU().writeto(outside / 'outside.fits')
    assert _post(running_server, '/api/create', inputs)[0] == 200
    result = _post(running_server, '/api/input-files',
                   dict(inputs, path=inputs['raw']))
    assert result[0] == 200
    assert [row['name'] for row in result[2]['files']] == ['dark.fits']
    assert result[2]['files'][0]['relative'] == 'dark.fits'
    assert _post(running_server, '/api/input-files',
                 dict(inputs, path=str(outside)))[0] == 400


def test_header_index_lists_searchable_metadata(running_server: tuple,
                                                inputs: dict) -> None:
    """Index FITS names, comments and bounded example values.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    first = fits.PrimaryHDU()
    first.header['OBJECT'] = ('target-one', 'Science target name')
    first.header['COMMON'] = ('sample', 'Common metadata')
    first.header['HIERARCH ESO DPR TYPE'] = 'WAVE,FP,FP'
    first.writeto(Path(inputs['raw']) / 'first.fits')
    second = fits.PrimaryHDU()
    second.header['OBJECT'] = 'secret-two'
    second.writeto(Path(inputs['raw']) / 'second.fits')
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    selected = dict(inputs, revision=created['revision'],
                    workspace_id=created['workspace_id'])
    status, headers, result = _post(running_server, '/api/header-index',
                                    selected)
    assert status == 200
    indexed = {item['name']: item for item in result['cards']}
    assert indexed['OBJECT']['files'] == 2
    assert indexed['OBJECT']['comments'] == ['Science target name']
    assert indexed['OBJECT']['examples'] == ['target-one', 'secret-two']
    assert indexed['COMMON']['examples'] == ['sample']
    assert indexed['ESO DPR TYPE']['files'] == 1
    assert 'DARK_DARK_INT' in result['dprtypes']
    assert 'DARK_DARK_TEL' in result['dprtypes']
    assert 'HCONE_HCONE' in result['dprtypes']
    stale = dict(selected, revision=created['revision'] + 1)
    assert _post(running_server, '/api/header-index', stale)[0] == 400


def test_guided_raw_approval_api(running_server: tuple, inputs: dict) -> None:
    """Approve indexed header groups and expose the next onboarding stage.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    dprtypes = ('DARK_DARK_INT', 'DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT',
                'FP_FP', 'HCONE_HCONE')
    for index, dprtype in enumerate(dprtypes):
        image = fits.PrimaryHDU()
        image.header['OBJECT'] = dprtype
        image.header['DPRTYPE'] = dprtype
        image.writeto(Path(inputs['raw']) / 'raw{0}.fits'.format(index))
    assert _post(running_server, '/api/create', inputs)[0] == 200
    prepared = _post(running_server, '/api/prepare', dict(
        inputs, revision=0, stage='raw', options=dict(cards=['OBJECT',
                                                              'DPRTYPE'])))[2]
    status, headers, prepared = _post(running_server, '/api/prepare', dict(
        inputs, revision=prepared['result']['revision'], stage='raw',
        options=dict(cards=['OBJECT', 'DPRTYPE'])))
    assert status == 200
    classifications = {'raw{0}.fits'.format(index): value
                       for index, value in enumerate(dprtypes)}
    status, headers, result = _post(running_server, '/api/transition', dict(
        inputs, revision=prepared['result']['revision'], stage='raw',
        status='completed', decision=dict(approved=True,
                                          classifications=classifications)))
    assert status == 200
    opened = _post(running_server, '/api/open', inputs)[2]
    assert [step['id'] for step in opened['steps']] == [
        'workspace', 'raw', 'scaffold']


def test_configuration_has_guided_review_and_diagnostics(
        running_server: tuple, inputs: dict) -> None:
    """Prepare and approve Configuration without manual evidence JSON.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    dprtypes = ('DARK_DARK_INT', 'DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT',
                'FP_FP', 'HCONE_HCONE')
    classifications = dict()
    for index, dprtype in enumerate(dprtypes):
        filename = 'raw{0}.fits'.format(index)
        image = fits.PrimaryHDU()
        image.header['DPRTYPE'] = dprtype
        image.header['OBSTYPE'] = 'CALIB'
        image.header['SBCCAS_P'] = 'pos_pk'
        image.header['SBCREF_P'] = 'pos_pk'
        image.header['SBCALI_P'] = 'P4'
        image.writeto(Path(inputs['raw']) / filename)
        classifications[filename] = dprtype
    assert _post(running_server, '/api/create', inputs)[0] == 200
    identity_cards = ['DPRTYPE', 'OBSTYPE', 'SBCCAS_P', 'SBCREF_P',
                      'SBCALI_P']
    raw = _post(running_server, '/api/prepare', dict(
        inputs, revision=0, stage='raw', options=dict(
            cards=identity_cards, identity_cards=identity_cards)))[2]
    raw_revision = raw['result']['revision']
    raw_done = _post(running_server, '/api/transition', dict(
        inputs, revision=raw_revision, stage='raw', status='completed',
        decision=dict(approved=True, classifications=classifications)))[2]
    scaffold_args = dict(inputs, revision=raw_done['revision'],
                         stage='scaffold', options={})
    scaffold = _post(running_server, '/api/prepare', scaffold_args)[2]
    current = scaffold['revision']
    repeated = _post(running_server, '/api/prepare', dict(
        inputs, revision=current, stage='scaffold', options={}))
    assert repeated[0] == 200
    assert repeated[2]['result'] == scaffold['result']
    extra_file = Path(scaffold['result']['directory']) / 'custom.txt'
    extra_file.write_text('user data', encoding='utf-8')
    repeated = _post(running_server, '/api/prepare', dict(
        inputs, revision=current, stage='scaffold', options={}))
    assert repeated[0] == 200
    assert extra_file.read_text(encoding='utf-8') == 'user data'

    stale = _post(running_server, '/api/prepare', dict(
        inputs, revision=current - 1, stage='configuration', options={}))
    assert stale[0] == 409
    assert stale[2]['error'] == str(drs_lang.textentry('40-530-00206'))

    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    assert raw_root == str(Path(inputs['raw']).resolve())
    manifest = workspace.load_manifest(Path(inputs['workspace']), roots)
    outputs = dict(manifest['outputs'])
    outputs['discovery'] = dict(constants=[], keywords=[], files=[],
                                recipes=[], sequences=[])
    manifest = workspace.update_manifest(Path(inputs['workspace']), roots,
                                         current, dict(outputs=outputs))
    current = manifest['revision']
    prepared = _post(running_server, '/api/prepare', dict(
        inputs, revision=current, stage='configuration', options={}))
    assert prepared[0] == 200
    result = prepared[2]['result']
    assert prepared[2]['revision'] > current
    assert result['constants'] and result['keywords'] and result['files']
    assert result['sequences'] and result['recipes']
    review = result['review']
    assert len(review['keywords']) >= 40
    assert all('documentation_html' in row for row in review['keywords'])
    constant_names = {row['name'] for row in review['constants']}
    assert not any('GAIA' in name or 'SIMBAD' in name
                   for name in constant_names)
    keyword_values = {row['value'] for row in review['keywords']}
    assert {'OBSTYPE', 'SBCCAS_P', 'SBCREF_P', 'SBCALI_P'} <= keyword_values
    ccas_rule = next(rule for row in review['files'] for rule in row['hkeys']
                     if rule['keyword'] == 'KW_CCAS')
    assert ccas_rule['header_key'] == 'SBCCAS_P'
    hcfiles = next(row for row in review['constants']
                   if row['name'].endswith('HCFILES'))
    assert hcfiles['value'] == {'HCONE_HCONE': [0, 99999]}
    assert all(row['name'].startswith('RAW_') for row in review['files'])
    assert all(row['description'] for row in review['recipes'])
    assert sum(bool(row['long_description'])
               for row in review['recipes']) >= 20
    expected_sequences = {'eng_seq', 'full_seq', 'limited_seq', 'calib_seq'}
    assert expected_sequences <= {row['name'] for row in review['sequences']}
    assert all(row['recipes'] is not None for row in review['sequences'])
    full_sequence = next(row for row in review['sequences']
                         if row['name'] == 'full_seq')
    assert 'rd.ari_task' in full_sequence['recipes']
    reviewed = ['constants', 'keywords', 'files', 'sequences', 'recipes']
    items = {
        group: [{key: row[key] for key in (
                    'name', 'line', 'field', 'value', 'hkeys') if key in row} |
                 {'confirmed': True, 'included': True}
                 for row in review[group]]
        for group in reviewed
    }
    removed = items['keywords'][-1]
    removed['included'] = False
    removed['confirmed'] = False
    inherited = next(row for row in review['constants']
                     if row['dtype'] == 'bool')
    edited_constant = next(row for row in items['constants']
                           if row['name'] == inherited['name'])
    edited_constant['value'] = not inherited['value']
    edited_constant['description'] = 'Edited constant description'
    keyword_item = items['keywords'][0]
    keyword_item['description'] = 'Edited keyword description'
    keyword_item['comment'] = 'Edited keyword comment'
    recipe_item = items['recipes'][0]
    original_recipe = next(row for row in review['recipes']
                           if row['name'] == recipe_item['name'])
    recipe_item['shortname'] = original_recipe['shortname'] + '_EDIT'
    recipe_item['description'] = 'Edited recipe description'
    sequence_item = next(row for row in items['sequences']
                         if row['name'] == 'full_seq')
    sequence_item['description'] = 'Edited sequence description'
    with_options = next(row for row in review['constants']
                        if row.get('options'))
    options_item = next(row for row in items['constants']
                        if row['name'] == with_options['name'])
    options_item['options'] = None
    edited_file = review['files'][0]
    edited_hkey = dict(edited_file['hkeys'][0])
    edited_hkey['header_key'] = 'OBJECT'
    edited_hkey['value'] = 'ONBOARDING_TEST'
    file_item = next(row for row in items['files']
                     if row['name'] == edited_file['name'])
    file_item['hkeys'] = [edited_hkey] + edited_file['hkeys'][1:]
    file_item['description'] = 'Edited file description'
    for row in items['files']:
        for rule in row.get('hkeys', []):
            if rule['keyword'] == edited_hkey['keyword']:
                rule['header_key'] = 'OBJECT'
    instrument = Path(inputs['workspace']) / 'instruments' / 'test'
    recipe_path = instrument / 'recipe_definitions.py'
    before_recipes = ast.parse(recipe_path.read_text(encoding='utf-8'))
    before_adds = [ast.unparse(statement) for statement in before_recipes.body
                   if isinstance(statement, ast.Expr) and
                   isinstance(statement.value, ast.Call) and
                   isinstance(statement.value.func, ast.Attribute) and
                   statement.value.func.attr == 'add']
    approved = _post(running_server, '/api/transition', dict(
        inputs, revision=prepared[2]['revision'], stage='configuration',
        status='completed', decision=dict(approved=True,
                                          reviewed=reviewed, items=items)))
    assert approved[0] == 200, approved[2]
    removed_items = approved[2]['steps']['configuration']['decision']['items']
    assert any(row['name'] == removed['name'] and row['included'] is False
               for row in removed_items['keywords'])
    constants = (instrument / 'constants.py').read_text(encoding='utf-8')
    calls = [statement.value for statement in ast.parse(constants).body
             if isinstance(statement, ast.Expr) and
             isinstance(statement.value, ast.Call)]
    constant_call = next(call for call in reversed(calls)
                         if isinstance(call.func, ast.Attribute) and
                         call.func.attr == 'set' and
                         any(item.arg == 'value' for item in call.keywords) and
                         ast.literal_eval(call.args[0]) ==
                         inherited['display_name'])
    value_keyword = next(item.value for item in constant_call.keywords
                         if item.arg == 'value')
    assert ast.literal_eval(value_keyword) == edited_constant['value']
    assert 'Edited constant description' in constants
    assert '.options = None' in constants
    after_recipes = ast.parse(recipe_path.read_text(encoding='utf-8'))
    after_adds = [ast.unparse(statement) for statement in after_recipes.body
                  if isinstance(statement, ast.Expr) and
                  isinstance(statement.value, ast.Call) and
                  isinstance(statement.value.func, ast.Attribute) and
                  statement.value.func.attr == 'add']
    assert after_adds == before_adds
    recipe_source = recipe_path.read_text(encoding='utf-8')
    assert 'Edited recipe description' in recipe_source
    assert 'Edited sequence description' in recipe_source
    assert recipe_item['shortname'] in recipe_source
    rediscovered = discovery._recipe_rows(recipe_source, ROOT, 'SPIROU')
    edited_recipe = next(row for row in rediscovered
                         if row['name'] == recipe_item['name'])
    assert edited_recipe['description'] == 'Edited recipe description'
    assert edited_recipe['shortname'] == recipe_item['shortname']
    file_source = (instrument / 'file_definitions.py').read_text(
        encoding='utf-8')
    file_tree = ast.parse(file_source)
    file_call = next(statement.value for statement in file_tree.body
                     if isinstance(statement, ast.Assign) and
                     isinstance(statement.targets[0], ast.Name) and
                     statement.targets[0].id == edited_file['variable'])
    hkeys_node = next(item.value for item in file_call.keywords
                      if item.arg == 'hkeys')
    persisted_hkeys = ast.literal_eval(hkeys_node)
    assert persisted_hkeys[edited_hkey['keyword']] == edited_hkey['value']
    description_node = next(item.value for item in file_call.keywords
                            if item.arg == 'description')
    assert ast.literal_eval(description_node) == 'Edited file description'
    keywords_source = (instrument / 'keywords.py').read_text(encoding='utf-8')
    assert 'Edited keyword description' in keywords_source
    assert 'Edited keyword comment' in keywords_source
    keyword_calls = [statement.value for statement in ast.parse(
        keywords_source).body if isinstance(statement, ast.Expr) and
        isinstance(statement.value, ast.Call)]
    keyword_call = next(call for call in reversed(keyword_calls)
                        if isinstance(call.func, ast.Attribute) and
                        call.func.attr == 'set' and
                        ast.literal_eval(call.args[0]) ==
                        edited_hkey['keyword'])
    key_value = next(item.value for item in keyword_call.keywords
                     if item.arg == 'key')
    assert ast.literal_eval(key_value) == 'OBJECT'


def test_stage_plot_stream_is_interactive(running_server: tuple,
                                         inputs: dict,
                                         monkeypatch: Any) -> None:
    """Open only indexed stage figures through the shared Matplotlib viewer.

    :param running_server: Restricted loopback onboarding server.
    :param inputs: Explicit isolated workspace inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    from matplotlib.figure import Figure
    from aperocore.gui import mpl_stream

    assert _post(running_server, '/api/create', inputs)[0] == 200
    root = Path(inputs['workspace']) / 'plots' / 'detector_static'
    root.mkdir(parents=True)
    monkeypatch.setenv('APEROCORE_PLOT_STREAM_DIR', str(root))
    figure = Figure()
    axes = figure.subplots()
    axes.plot([0, 1, 2], [1, 3, 2])
    entry = mpl_stream.stream_figure(figure)
    assert entry and entry.get('figure')
    request = dict(inputs, stage='detector_static', filename=entry['file'])
    plotted = _post(running_server, '/api/stage-plot', request)
    assert plotted[0] == 200
    assert plotted[2]['image'].startswith('data:image/png;base64,')
    opened = _post(running_server, '/api/stage-figure', request)
    assert opened[0] == 200, opened[2]
    try:
        assert opened[2]['id']
        denied = _post(running_server, '/api/stage-figure',
                       dict(request, filename='unindexed.png'))
        assert denied[0] == 400
    finally:
        _post(running_server, '/api/figure/close', dict(id=opened[2]['id']))


def test_stage_plot_entries_keep_the_latest_copy(tmp_path: Path) -> None:
    """List each streamed plot once, with the step that drew it.

    :param tmp_path: Temporary stage plot directory.
    :return: None.
    """
    entries = []
    # a run and a re-run of the same step (the recipe module part of the
    #    path is not part of the step)
    for number, step in enumerate((['Recipe', 'apero.recipes.x', 'Plots'],
                                   ['Recipe', 'Plots'])):
        name = '{0:04d}-plot.png'.format(number)
        (tmp_path / name).write_bytes(b'png')
        (tmp_path / name.replace('.png', '.mplfig')).write_bytes(b'fig')
        entries.append(dict(file=name, title='Dark amp', func='mod.plot',
                            name='SUM_X', time=number, step=dict(path=step),
                            description='Caption.',
                            figure=name.replace('.png', '.mplfig')))
    entries.append(dict(file='../escape.png', title='Bad'))
    (tmp_path / 'index.jsonl').write_text(
        ''.join(json.dumps(entry) + '\n' for entry in entries) + 'bad\n',
        encoding='utf-8')
    listed = gui._stage_plot_entries(tmp_path)
    assert [item['file'] for item in listed] == ['0001-plot.png']
    assert listed[0]['step']['path'] == ['Recipe', 'Plots']
    assert listed[0]['func'] == 'mod.plot'
    # the definition's caption and the kept figure reach the viewer
    assert listed[0]['description'] == 'Caption.'
    assert listed[0]['interactive'] is True


def test_stage_plot_entries_list_loops_and_twins_once(tmp_path: Path) -> None:
    """A looped plot lists its loops; an identical summary twin is dropped.

    :param tmp_path: Temporary stage plot directory.
    :return: None.
    """
    (tmp_path / 'loops').mkdir()
    (tmp_path / 'loops' / '12-0001.pkl').write_bytes(b'inputs')
    loop = dict(loops=[dict(labels=['0', '1', '2'], index=1)],
                replay='loops/12-0001.pkl')
    entries = [dict(file='0001-a.png', title='Order 1', func='mod.plot',
                    name='X', time=1, loop=loop),
               # the summary twin drew the same figure (no loop)
               dict(file='0002-a.png', title='Order 1', func='mod.plot',
                    name='SUM_X', time=2),
               # inputs that escape the stage folder cannot be redrawn
               dict(file='0003-b.png', title='Order 1', func='mod.other',
                    name='Y', time=3,
                    loop=dict(loops=loop['loops'], replay='../x.pkl'))]
    for entry in entries:
        (tmp_path / entry['file']).write_bytes(b'png')
    (tmp_path / 'index.jsonl').write_text(
        ''.join(json.dumps(entry) + '\n' for entry in entries),
        encoding='utf-8')
    listed = gui._stage_plot_entries(tmp_path)
    assert [item['file'] for item in listed] == ['0001-a.png', '0003-b.png']
    assert listed[0]['loop'] == dict(loops=loop['loops'], replayable=True,
                                     reason='')
    assert listed[1]['loop']['replayable'] is False
    # a redrawn figure name never leaves the redraw folder
    for name in ('../x/a.png', 'a.png', 'k/../a.png', 'k/a.txt'):
        with pytest.raises(ValueError):
            gui._loop_output_file(tmp_path, name)


def test_stage_plot_entries_keep_each_step(tmp_path: Path) -> None:
    """Keep the same untitled plot once per step of a run (per fiber).

    :param tmp_path: Temporary stage plot directory.
    :return: None.
    """
    run = 'ID00000 LOCREF a.fits'
    lines = []
    for number, fiber in enumerate(('AB', 'C', 'AB')):
        png = '{0:04d}-figure.png'.format(number)
        (tmp_path / png).write_bytes(b'png')
        path = ['Recipe', 'Process run list', run,
                'Check quality for fiber group ' + fiber]
        lines.append(json.dumps(dict(file=png, title='', func='mod.corner',
                                     time=number,
                                     step=dict(path=path))) + '\n')
    (tmp_path / 'index.jsonl').write_text(''.join(lines), encoding='utf-8')
    listed = gui._stage_plot_entries(tmp_path)
    # fiber C is not replaced by the later fiber AB copy (and vice versa)
    assert [item['file'] for item in listed] == ['0001-figure.png',
                                                 '0002-figure.png']
    assert gui._plot_step_context(
        ['Recipe', 'apero.recipes.spirou.apero_flat_spirou',
         'Process input file 1', 'apero.recipes.spirou.apero_extract_spirou',
         'Write output products']) == (
        '', 'Process input file 1',
        'apero.recipes.spirou.apero_extract_spirou', 'Write output products')


def test_required_steps_done_ignores_optional_steps() -> None:
    """Optional steps (pending or failed) never block the next stage."""
    steps = [dict(key='FLATREF', optional=False, status='complete'),
             dict(key='THERM_REFI', optional=True, status='failed'),
             dict(key='LEAKREF', optional=True, status='pending')]
    assert gui._required_steps_done('ref_pre_wave', steps) is True
    steps[0]['status'] = 'stale'
    assert gui._required_steps_done('ref_pre_wave', steps) is False
    # preprocessing (file by file) and stages without steps: not decided here
    assert gui._required_steps_done('preprocess', steps) is None
    assert gui._required_steps_done('ref_pre_wave', steps[1:]) is None


def test_step_run_events_show_one_recipe_step(tmp_path: Path) -> None:
    """The step tree of one recipe step comes from its latest run only."""
    def run(items: list, inner: str) -> list:
        events = [dict(event='run_start'),
                  dict(event='step_start', path=['Recipe']),
                  dict(event='step_start', path=['Recipe', 'Process run list']),
                  dict(event='step_items', path=['Recipe', 'Process run list'],
                       items=items)]
        for item in items:
            events.append(dict(event='step_start',
                               path=['Recipe', 'Process run list', item]))
            events.append(dict(event='step_start', path=[
                'Recipe', 'Process run list', item, inner]))
        return events + [dict(event='run_end', status='complete')]
    lines = (run(['ID00000 DARKREF', 'ID00001 BADREF a.fits'], 'Old')
             + run(['ID00000 BADREF a.fits'], 'New')
             + run(['ID00000 LOCREF b.fits'], 'Loc'))
    progress_file = tmp_path / 'stage.jsonl'
    progress_file.write_text(''.join(json.dumps(line) + '\n'
                                     for line in lines), encoding='utf-8')
    paths = [event.get('path') for event in
             gui._step_run_events(progress_file, 'BADREF')]
    # the latest BADREF run (not the later LOCREF run), without the other
    #    run-list items
    assert ['Recipe', 'Process run list', 'ID00000 BADREF a.fits',
            'New'] in paths
    assert not any(path and 'Old' in path for path in paths)
    assert not any(path and 'ID00000 LOCREF b.fits' in path for path in paths)
    assert gui._step_run_events(progress_file, 'DARKREF')[1:-1] == [
        dict(event='step_start', path=['Recipe']),
        dict(event='step_start', path=['Recipe', 'Process run list']),
        dict(event='step_start', path=['Recipe', 'Process run list',
                                       'ID00000 DARKREF']),
        dict(event='step_start', path=['Recipe', 'Process run list',
                                       'ID00000 DARKREF', 'Old'])]
    assert gui._step_run_events(progress_file, 'FLATREF') == []
    assert len(gui._progress_runs(progress_file)) == 3


def test_recorded_job_after_restart(tmp_path: Path) -> None:
    """A restarted server reports the latest recorded attempt's end."""
    old = tmp_path / 'onboarding-preprocess-1.log'
    old.write_text('old run\n')
    os.utime(old, (100, 100))
    new = tmp_path / 'onboarding-preprocess-2.log'
    new.write_text('first\nlast line\n')
    os.utime(new, (300, 300))
    entry = dict(attempt_id='2', returncode=0, started=200,
                 prepared=dict(log_dir=str(tmp_path)))
    manifest = dict(outputs=dict(attempts=dict(preprocess=dict(
        attempt_id='2', status='finished', history=[entry]))))
    recorded = gui._recorded_job(manifest, 'preprocess')
    assert recorded['returncode'] == 0
    assert recorded['lines'][-1] == 'last line'
    assert 'old run' not in recorded['lines']
    # a newer attempt still being prepared/running has no recorded end
    manifest['outputs']['attempts']['preprocess']['attempt_id'] = '3'
    assert gui._recorded_job(manifest, 'preprocess') == {}
    assert gui._recorded_job(manifest, 'ref_pre_wave') == {}


def test_stage_plot_entries_keep_each_run(tmp_path: Path) -> None:
    """Keep one copy per run-list file, also in a long (large) index.

    :param tmp_path: Temporary stage plot directory.
    :return: None.
    """
    # old lines that only make the index larger than a mebibyte
    filler = json.dumps(dict(file='missing.png', title='x' * 1000)) + '\n'
    lines = [filler] * 1200
    for number, name in enumerate(('a.fits', 'b.fits', 'a.fits')):
        png = '{0:04d}-plot.png'.format(number)
        (tmp_path / png).write_bytes(b'png')
        run = 'ID{0:05d} PP_EVERY {1}'.format(number + 1, name)
        lines.append(json.dumps(dict(
            file=png, title='Cosmics', func='mod.plot', time=number,
            step=dict(path=['Recipe', 'Process run list', run]))) + '\n')
    (tmp_path / 'index.jsonl').write_text(''.join(lines), encoding='utf-8')
    assert (tmp_path / 'index.jsonl').stat().st_size > 1024 * 1024
    listed = gui._stage_plot_entries(tmp_path)
    # the same plot of two files is kept twice; a file run again keeps
    #    only its newest copy
    assert [item['file'] for item in listed] == ['0001-plot.png',
                                                 '0002-plot.png']
    steps = [dict(key=name, file=name, status='complete')
             for name in ('a.fits', 'b.fits', 'c.fits')]
    counts = {step['file']: step['plots']
              for step in gui._file_step_states(steps, [], listed)}
    assert counts == {'a.fits': 1, 'b.fits': 1, 'c.fits': 0}


def test_file_run_route(running_server: tuple, inputs: dict,
                        monkeypatch: Any) -> None:
    """Return the plots and recipe log of one preprocessed file only.

    :param running_server: Running loopback server.
    :param inputs: Explicit protected roots and workspace inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    workspace_root = Path(inputs['workspace'])
    plot_root = workspace_root / 'plots' / 'preprocess'
    plot_root.mkdir(parents=True)
    lines = []
    for number, name in enumerate(('a.fits', 'b.fits')):
        png = '{0:04d}-plot.png'.format(number)
        (plot_root / png).write_bytes(b'png')
        run = 'ID{0:05d} PP_EVERY {1}'.format(number + 1, name)
        lines.append(json.dumps(dict(
            file=png, title=name, func='mod.plot', time=number,
            step=dict(path=['Recipe', run]))) + '\n')
    (plot_root / 'index.jsonl').write_text(''.join(lines), encoding='utf-8')
    log = workspace_root / 'a.log'
    log.write_text('start\nend\n', encoding='utf-8')
    monkeypatch.setattr(gui.runner, 'preprocess_files',
                        lambda manifest: ['a.fits', 'b.fits'])
    monkeypatch.setattr(gui.runner, 'preprocess_file_log',
                        lambda root, name: log if name == 'a.fits' else None)
    body = dict(inputs, workspace_id=created['workspace_id'],
                stage='preprocess')
    status, headers, result = _post(running_server, '/api/file-run',
                                    dict(body, file='a.fits'))
    assert status == 200
    assert [item['file'] for item in result['plots']] == ['0000-plot.png']
    assert result['log']['lines'] == ['start', 'end']
    status, headers, result = _post(running_server, '/api/file-run',
                                    dict(body, file='b.fits'))
    assert status == 200 and result['log'] is None
    assert [item['file'] for item in result['plots']] == ['0001-plot.png']
    # only files of the night, and only preprocessing
    for bad in (dict(body, file='../a.fits'), dict(body, file='c.fits'),
                dict(body, file='a.fits', stage='ref_pre_wave')):
        status, headers, result = _post(running_server, '/api/file-run', bad)
        assert status == 400


def test_raw_review_rejects_unknown_dprtype(running_server: tuple,
                                            inputs: dict) -> None:
    """Reject classifications not declared by the APERO instrument source.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    image = fits.PrimaryHDU()
    image.header['OBJECT'] = 'unknown'
    image.writeto(Path(inputs['raw']) / 'raw.fits')
    assert _post(running_server, '/api/create', inputs)[0] == 200
    prepared = _post(running_server, '/api/prepare', dict(
        inputs, revision=0, stage='raw', options=dict(cards=['OBJECT'])))[2]
    decision = dict(approved=True, classifications={'raw.fits': 'UNKNOWN'})
    request = dict(inputs, revision=prepared['result']['revision'],
                   stage='raw', status='completed', decision=decision)
    rejected = _post(running_server, '/api/transition', request)
    assert rejected[0] == 400
    assert rejected[2]['error'] == str(drs_lang.textentry('40-530-00226'))


def test_raw_review_ignores_and_generates_new_file_type(
        running_server: tuple, inputs: dict) -> None:
    """Ignore a group and create a scaffold file definition for a new type.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    required = ('DARK_DARK_INT', 'DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT',
                'FP_FP', 'HCONE_HCONE')
    classifications = dict()
    for index, dprtype in enumerate(required):
        name = 'raw{0}.fits'.format(index)
        image = fits.PrimaryHDU()
        image.header['OBSTYPE'] = dprtype
        image.header['SBCCAS_P'] = 'source-{0}'.format(index)
        image.header['SBCREF_P'] = 'reference-{0}'.format(index)
        image.writeto(Path(inputs['raw']) / name)
        classifications[name] = dprtype
    ignored = fits.PrimaryHDU()
    ignored.header['OBSTYPE'] = 'UNKNOWN'
    ignored.header['SBCCAS_P'] = 'unknown-source'
    ignored.header['SBCREF_P'] = 'unknown-reference'
    ignored.writeto(Path(inputs['raw']) / 'ignored.fits')
    classifications['ignored.fits'] = 'IGNORE'
    custom = fits.PrimaryHDU()
    custom.header['OBSTYPE'] = 'CUSTOM'
    custom.header['SBCCAS_P'] = 'pos_custom'
    custom.header['SBCREF_P'] = 'pos_dark'
    custom.writeto(Path(inputs['raw']) / 'custom.fits')
    classifications['custom.fits'] = 'CUSTOM_SIGNAL'

    assert _post(running_server, '/api/create', inputs)[0] == 200
    options = dict(cards=['OBSTYPE', 'SBCCAS_P', 'SBCREF_P'],
                   identity_cards=['OBSTYPE', 'SBCCAS_P', 'SBCREF_P'])
    prepared = _post(running_server, '/api/prepare', dict(
        inputs, revision=0, stage='raw', options=options))[2]
    approved = _post(running_server, '/api/transition', dict(
        inputs, revision=prepared['result']['revision'], stage='raw',
        status='completed', decision=dict(
            approved=True, classifications=classifications,
            new_types=['CUSTOM_SIGNAL'])))[2]
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    manifest = workspace.load_manifest(inputs['workspace'], roots)
    decision = manifest['steps']['raw']['decision']
    assert decision['ignored'] == ['ignored.fits']
    assert decision['new_file_definitions'][0]['dprtype'] == 'CUSTOM_SIGNAL'

    scaffolded = _post(running_server, '/api/prepare', dict(
        inputs, revision=approved['revision'], stage='scaffold', options={}))
    assert scaffolded[0] == 200
    source = (Path(inputs['workspace']) / 'instruments' /
              inputs['instrument'].lower() / 'file_definitions.py').read_text()
    assert "drs_finput('RAW_CUSTOM_SIGNAL'" in source
    assert "drs_finput('CUSTOM_SIGNAL'" in source
    assert "KW_DPRTYPE='CUSTOM_SIGNAL'" in source


def test_raw_review_rejects_duplicate_dprtype_groups(
        running_server: tuple, inputs: dict) -> None:
    """Reject one DPRTYPE assigned to two distinct identity groups.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    for index in (0, 1):
        image = fits.PrimaryHDU()
        image.header['OBJECT'] = 'group-{0}'.format(index)
        image.writeto(Path(inputs['raw']) / 'raw{0}.fits'.format(index))
    assert _post(running_server, '/api/create', inputs)[0] == 200
    prepared = _post(running_server, '/api/prepare', dict(
        inputs, revision=0, stage='raw', options=dict(
            cards=['OBJECT'], identity_cards=['OBJECT'])))[2]
    decision = dict(approved=True,
                    classifications={'raw0.fits': 'FP_FP',
                                     'raw1.fits': 'FP_FP'})
    rejected = _post(running_server, '/api/transition', dict(
        inputs, revision=prepared['result']['revision'], stage='raw',
        status='completed', decision=decision))
    assert rejected[0] == 400
    assert rejected[2]['error'] == str(drs_lang.textentry('40-530-00215'))


def test_review_lists_every_stage_and_blocks_early_approval(
        running_server: tuple, inputs: dict) -> None:
    """List the reviewed stages of a new workspace and refuse its approval.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    assert _post(running_server, '/api/create', inputs)[0] == 200
    status, _, data = _post(running_server, '/api/review', inputs)
    assert status == 200, data
    assert [stage['stage'] for stage in data['stages']] == list(
        review.REVIEW_STAGES)
    assert data['summary']['blocking']['hard'] == list(review.REVIEW_STAGES)
    assert data['decision'] == {}
    assert str(Path(inputs['workspace'])) not in json.dumps(data)
    marks = {stage: 'ok' for stage in review.REVIEW_STAGES}
    rejected = _post(running_server, '/api/transition', dict(
        inputs, revision=data['revision'], stage='review',
        status='completed', decision=dict(marks=marks)))
    assert rejected[0] == 400
    # the draft report (nothing approved yet)
    status, _, report = _post(running_server, '/api/review-report', dict(
        inputs, decision=dict(marks=marks)))
    assert status == 200
    assert report['data'].startswith('data:application/pdf;base64,')
    folder = Path(inputs['workspace']) / 'review'
    assert (folder / report['filename']).is_file()
    saved = json.loads((folder / 'review.json').read_text(encoding='utf-8'))
    assert saved['approved'] is False and saved['decision']['marks'] == marks


def test_identical_raw_approval_is_idempotent(running_server: tuple,
                                               inputs: dict) -> None:
    """Accept a repeated identical approval without changing the revision.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    dprtypes = ('DARK_DARK_INT', 'DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT',
                'FP_FP', 'HCONE_HCONE')
    classifications = dict()
    for index, dprtype in enumerate(dprtypes):
        name = 'raw{0}.fits'.format(index)
        image = fits.PrimaryHDU()
        image.header['DPRTYPE'] = dprtype
        image.writeto(Path(inputs['raw']) / name)
        classifications[name] = dprtype
    assert _post(running_server, '/api/create', inputs)[0] == 200
    prepared = _post(running_server, '/api/prepare', dict(
        inputs, revision=0, stage='raw',
        options=dict(cards=['DPRTYPE'], identity_cards=['DPRTYPE'])))[2]
    decision = dict(approved=True, classifications=classifications)
    first = _post(running_server, '/api/transition', dict(
        inputs, revision=prepared['result']['revision'], stage='raw',
        status='completed', decision=decision))
    assert first[0] == 200
    repeated = _post(running_server, '/api/transition', dict(
        inputs, revision=first[2]['revision'], stage='raw',
        status='completed', decision=decision))
    assert repeated[0] == 200
    assert repeated[2]['revision'] == first[2]['revision']


def test_raw_review_refuses_changed_files(running_server: tuple,
                                          inputs: dict) -> None:
    """Reject approval when a file changes after the displayed snapshot.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    image_path = Path(inputs['raw']) / 'raw.fits'
    image = fits.PrimaryHDU()
    image.header['OBJECT'] = 'before'
    image.writeto(image_path)
    assert _post(running_server, '/api/create', inputs)[0] == 200
    prepared = _post(running_server, '/api/prepare', dict(
        inputs, revision=0, stage='raw', options=dict(cards=['OBJECT'])))[2]
    image.header['OBJECT'] = 'after'
    image.writeto(image_path, overwrite=True)
    decision = dict(approved=True, classifications={'raw.fits': 'DARK_DARK'})
    request = dict(inputs, revision=prepared['result']['revision'],
                   stage='raw', status='completed', decision=decision)
    response = _post(running_server, '/api/transition', request)
    assert response[0] == 409
    assert response[2]['error'] == str(drs_lang.textentry('40-530-00223'))


def test_raw_review_refuses_unreadable_files(running_server: tuple,
                                             inputs: dict) -> None:
    """Reject approval if the displayed header scan contained errors.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    (Path(inputs['raw']) / 'bad.fits').write_bytes(b'not a FITS file')
    assert _post(running_server, '/api/create', inputs)[0] == 200
    prepared = _post(running_server, '/api/prepare', dict(
        inputs, revision=0, stage='raw', options=dict(cards=['OBJECT'])))[2]
    assert prepared['result']['snapshot']['observations']['errors']
    decision = dict(approved=True, classifications={'bad.fits': 'DARK_DARK'})
    request = dict(inputs, revision=prepared['result']['revision'],
                   stage='raw', status='completed', decision=decision)
    assert _post(running_server, '/api/transition', request)[0] == 400


def test_csrf_and_invalid_input(running_server: tuple, inputs: dict) -> None:
    """Reject missing, incorrect, or malformed tokens and unsafe inputs.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :return: None.
    """
    app, port = running_server
    for token in (None, '', 'wrong', '\u2603', 1):
        body = dict(inputs)
        if token is not None:
            body['csrf'] = token
        status, headers, payload = _request(port, 'POST', '/api/create', body)
        assert status == 403
        assert app.token.encode() not in payload
    cross = dict(Origin='https://evil.test')
    body = dict(inputs, csrf=app.token)
    assert _request(port, 'POST', '/api/create', body, cross)[0] == 403
    assert _request(port, 'POST', '/api/create', body,
                    {'Content-Type': 'text/plain'})[0] == 400
    for changed in (dict(base='OTHER'), dict(workspace=inputs['raw']),
                    dict(instrument=' '),
                    dict(workspace=str(ROOT / 'unsafe-workspace'))):
        status, headers, result = _post(running_server, '/api/create',
                                        dict(inputs, **changed))
        assert status == 400
        assert inputs['raw'] not in json.dumps(result)
    assert not Path(inputs['workspace']).exists()


def test_create_returns_actionable_diagnostics(running_server: tuple,
                                               inputs: dict) -> None:
    """Explain the common workspace creation failures without exposing paths.

    :param running_server: Running loopback onboarding server.
    :param inputs: Valid workspace, raw and instrument inputs.
    :return: None.
    """
    missing_raw = dict(inputs, raw=str(Path(inputs['raw']).parent / 'missing'))
    status, headers, result = _post(running_server, '/api/create', missing_raw)
    assert status == 400
    assert 'raw directory does not exist' in result['error']

    missing_parent = dict(inputs,
                          workspace=str(Path(inputs['workspace']).parent /
                                        'missing' / 'workspace'))
    status, headers, result = _post(running_server, '/api/create',
                                     missing_parent)
    assert status == 400
    assert 'parent directory does not exist' in result['error']

    nonempty = Path(inputs['workspace'])
    nonempty.mkdir()
    (nonempty / 'keep').write_text('keep')
    status, headers, result = _post(running_server, '/api/create', inputs)
    assert status == 400
    assert 'directory is not empty' in result['error']

    overlap = dict(inputs, workspace=str(Path(inputs['raw']) / 'workspace'))
    status, headers, result = _post(running_server, '/api/create', overlap)
    assert status == 400
    assert 'overlaps' in result['error']
    assert inputs['raw'] not in result['error']


def test_ui_draft_round_trips_in_workspace(running_server: tuple,
                                           inputs: dict) -> None:
    """Save and restore bounded GUI state from the workspace manifest.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :return: None.
    """
    created = _post(running_server, '/api/create', inputs)[2]
    state = dict(current_stage='raw', selected_headers=['OBJECT', 'DPRTYPE'],
                 header_modes=dict(OBJECT='view', DPRTYPE='identity'),
                 classifications={'example.fits': 'FP_FP'},
                 configuration_review=['constants'])
    saved = _post(running_server, '/api/draft', dict(
        inputs, workspace_id=created['workspace_id'],
        revision=created['revision'], state=state))
    assert saved[0] == 200
    opened = _post(running_server, '/api/open', inputs)[2]
    assert opened['ui_draft'] == state
    large_state = dict(state, configuration_items=dict(
        keywords=[dict(name='KW_TEST', description='x' * 130000)]))
    large_saved = _post(running_server, '/api/draft', dict(
        inputs, workspace_id=created['workspace_id'],
        revision=saved[2]['revision'], state=large_state))
    assert large_saved[0] == 200
    reopened = _post(running_server, '/api/open', inputs)[2]
    assert reopened['ui_draft'] == large_state
    too_large = dict(state, configuration_items=dict(
        keywords=[dict(name='KW_TEST', description='x' * gui.MAX_DRAFT)]))
    rejected = _post(running_server, '/api/draft', dict(
        inputs, workspace_id=created['workspace_id'],
        revision=large_saved[2]['revision'], state=too_large))
    assert rejected[0] == 413
    assert rejected[2]['error'] == cli._text(280)
    body_too_large = dict(state, padding='x' * gui.MAX_BODY)
    rejected = _post(running_server, '/api/draft', dict(
        inputs, workspace_id=created['workspace_id'],
        revision=large_saved[2]['revision'], state=body_too_large))
    assert rejected[0] == 413
    assert rejected[2]['error'] == cli._text(280)
    stale = _post(running_server, '/api/draft', dict(
        inputs, workspace_id=created['workspace_id'],
        revision=created['revision'], state=state))
    assert stale[0] == 409


def test_existing_workspace_requires_choice_and_reset_confirmation(
        running_server: tuple, inputs: dict) -> None:
    """Offer Open or guarded Reset for a validated existing workspace.

    :param running_server: Running loopback onboarding server.
    :param inputs: Valid workspace, raw and instrument inputs.
    :return: None.
    """
    created = _post(running_server, '/api/create', inputs)
    assert created[0] == 200
    old_id = created[2]['workspace_id']
    sentinel = Path(inputs['workspace']) / 'keep.txt'
    sentinel.write_text('workspace-owned')

    status, headers, existing = _post(running_server, '/api/create', inputs)
    assert status == 409
    assert existing['code'] == 'existing-workspace'
    assert existing['workspace_id'] == old_id

    wrong = dict(inputs, workspace_id=old_id, confirmation='reset')
    assert _post(running_server, '/api/reset-workspace', wrong)[0] == 400
    assert sentinel.exists()

    reset = dict(inputs, workspace_id=old_id, confirmation='RESET')
    status, headers, result = _post(running_server, '/api/reset-workspace',
                                     reset)
    assert status == 200
    assert result['workspace_id'] != old_id
    assert not sentinel.exists()
    assert (Path(inputs['workspace']) / 'jobs').is_dir()


def test_create_without_excluded_locations(running_server: tuple,
                                           inputs: dict) -> None:
    """Protect outside data by default without extra placement guards.

    :param running_server: Running loopback onboarding server.
    :param inputs: Valid workspace, raw and instrument inputs.
    :return: None.
    """
    values = dict(inputs, protect=[])
    status, headers, result = _post(running_server, '/api/create', values)
    assert status == 200
    assert result['steps'][0]['id'] == 'workspace'
    root_outs = cli._roots(inputs['raw'], [])
    raw_root, roots = root_outs
    manifest = workspace.load_manifest(inputs['workspace'], roots)
    assert raw_root == str(Path(inputs['raw']).resolve())
    assert manifest['inputs']['protected_roots'] == roots


def test_sanitized_failure(running_server: tuple, inputs: dict,
                           monkeypatch: Any) -> None:
    """Hide raw errors and paths from both responses and request logs.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    def fail(*args: Any, **kwargs: Any) -> None:
        """Simulate a sensitive filesystem failure.

        :param args: Positional workspace arguments.
        :param kwargs: Keyword workspace arguments.
        :return: None.
        :raises OSError: Simulated internal failure.
        """
        raise OSError('secret /sensitive/location')

    monkeypatch.setattr(workspace, 'create_workspace', fail)
    status, headers, result = _post(running_server, '/api/create', inputs)
    assert status == 400
    assert 'secret' not in json.dumps(result)
    assert inputs['workspace'] not in json.dumps(result)


def test_detector_static_reports_profile_failure(
        running_server: tuple, inputs: dict, monkeypatch: Any) -> None:
    """Explain an incomplete profile instead of returning a generic error.

    :param running_server: Running loopback onboarding server.
    :param inputs: Explicit workspace and raw inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    assert _post(running_server, '/api/create', inputs)[0] == 200
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    manifest = workspace.load_manifest(inputs['workspace'], roots)
    for stage in ('raw', 'scaffold', 'configuration'):
        manifest = controller.transition(
            inputs['workspace'], roots, manifest['revision'], stage,
            'completed', dict(evidence=stage))

    def fail(*args: Any, **kwargs: Any) -> dict:
        """Simulate incomplete isolated profile recovery.

        :param args: Positional prepare arguments.
        :param kwargs: Keyword prepare arguments.
        :return: Never returns.
        :raises ValueError: Incomplete profile marker.
        """
        raise ValueError('Profile target is incomplete or not owned')

    monkeypatch.setattr(gui.runner, 'prepare', fail)
    status, headers, result = _post(running_server, '/api/run-stage', dict(
        inputs, revision=manifest['revision'], stage='detector_static',
        options={}))
    assert status == 400
    assert result['error'] == str(drs_lang.textentry('40-530-00227'))


def test_run_stage_uses_server_derived_command(running_server: tuple,
                                                inputs: dict,
                                                monkeypatch: Any) -> None:
    """Launch only the server-derived command for a visible stage.

    :param running_server: Running loopback server.
    :param inputs: Explicit protected roots and workspace inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    app, port = running_server
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    manifest = workspace.load_manifest(inputs['workspace'], roots)
    for stage in ('raw', 'scaffold', 'configuration'):
        manifest = controller.transition(
            inputs['workspace'], roots, manifest['revision'], stage,
            'completed', dict(evidence=stage))
    prepared = dict(stage='detector_static', command=['/usr/bin/apero-safe'],
                    display='/usr/bin/apero-safe', runfile='run.yaml',
                    environment=dict(DRS_UCONFIG='profile'),
                    stdin_text=None)
    monkeypatch.setattr(gui.runner, 'prepare',
                        lambda *args, **kwargs: prepared)

    class FakeJobs:
        """Record a shared JobManager launch."""

        def __init__(self) -> None:
            """Initialize captured launch state."""
            self.started = None

        def start(self, channel: str, kind: str, command: list,
                  **kwargs: Any) -> dict:
            """Capture the launch without starting a process.

            :param channel: Shared job channel.
            :param kind: Job kind.
            :param command: Server-derived command.
            :param kwargs: Remaining shared-job options.
            :return: Successful launch marker.
            """
            self.started = (channel, kind, command, kwargs)
            return dict(started=True, message='started')

        def get(self, channel: str) -> dict:
            """Return an inert running job.

            :param channel: Shared job channel.
            :return: Log summary.
            """
            return dict(running=True, lines=['line'], returncode=None)

    fake = FakeJobs()
    monkeypatch.setattr(app, 'jobs', fake)

    def launch(jobs: FakeJobs, selected: dict, path: str,
               protected: list) -> dict:
        """Invoke the fake shared-job launch without workspace attempts.

        :param jobs: Fake JobManager.
        :param selected: Server-derived prepared stage.
        :param path: Workspace path.
        :param protected: Workspace protection roots.
        :return: Launch response.
        """
        return jobs.start(selected['stage'], 'onboarding-' + selected['stage'],
                          selected['command'])

    monkeypatch.setattr(gui.runner, 'launch', launch)
    body = dict(inputs, workspace_id=created['workspace_id'],
                revision=manifest['revision'], stage='detector_static',
                options=dict(include_optional=[]), command=['/bin/sh'])
    status, headers, result = _post(running_server, '/api/run-stage', body)
    assert status == 200
    assert fake.started[2] == ['/usr/bin/apero-safe']
    assert result['command'] == '/usr/bin/apero-safe'
    # two runs in the stage progress file: only the latest builds the tree
    progress_file = Path(inputs['workspace']) / 'progress' / (
        'detector_static.jsonl')
    progress_file.parent.mkdir(exist_ok=True)
    events = [dict(event='run_start'),
              dict(event='step_start', path=['Old'], time=1.0),
              dict(event='run_start'),
              dict(event='step_start', path=['Recipe'], time=2.0),
              dict(event='step_end', path=['Recipe'], status='complete',
                   time=3.0),
              dict(event='run_end', status='complete')]
    progress_file.write_text(''.join(json.dumps(event) + '\n'
                                     for event in events) + 'not json\n')
    status, headers, log = _post(running_server, '/api/stage-log', dict(
        inputs, workspace_id=created['workspace_id'],
        revision=manifest['revision'], stage='detector_static'))
    assert status == 200
    assert log['lines'] == ['line']
    assert [node['name'] for node in log['tree']] == ['Recipe']
    assert log['tree'][0]['status'] == 'complete'
    assert log['steps'][0]['key'] == 'median_dark'
    assert log['checkpoints'] == []
    assert log['partial'] is False


def test_partial_checkpoint_run_cannot_be_approved(running_server: tuple,
                                                    inputs: dict) -> None:
    """Refuse approving a detector run that stopped at a checkpoint.

    :param running_server: Running loopback server.
    :param inputs: Explicit protected roots and workspace inputs.
    :return: None.
    """
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    manifest = workspace.load_manifest(inputs['workspace'], roots)
    for stage in ('raw', 'scaffold', 'configuration'):
        manifest = controller.transition(
            inputs['workspace'], roots, manifest['revision'], stage,
            'completed', dict(evidence=stage))
    prepared = dict(checkpoint=dict(resume=None, stop='high_pass_flat'))
    outputs = dict(manifest['outputs'], attempts=dict(detector_static=dict(
        prepared=prepared, status='finished', history=[])))
    manifest = workspace.update_manifest(inputs['workspace'], roots,
                                         manifest['revision'],
                                         dict(outputs=outputs))
    body = dict(inputs, workspace_id=created['workspace_id'],
                revision=manifest['revision'], stage='detector_static',
                status='completed', decision=dict(approved=True,
                                                  outputs=['a.fits'],
                                                  runfiles=['run.yaml']))
    status, headers, result = _post(running_server, '/api/transition', body)
    assert status == 400
    assert result['error'] == cli._text(303)


def test_finished_run_waits_for_its_record(running_server: tuple,
                                           inputs: dict,
                                           monkeypatch: Any) -> None:
    """Keep the page polling until the ended run is recorded.

    The job manager reports the process ended before its completion
    callback writes the attempt (a new revision); a page that stopped
    polling then would run the next step with an old revision.

    :param running_server: Running loopback server.
    :param inputs: Explicit protected roots and workspace inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    app, port = running_server
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    manifest = workspace.load_manifest(inputs['workspace'], roots)
    for stage in ('raw', 'scaffold', 'configuration'):
        manifest = controller.transition(
            inputs['workspace'], roots, manifest['revision'], stage,
            'completed', dict(evidence=stage))

    class EndedJobs:
        """A job whose process ended (completion not yet recorded)."""

        def get(self, channel: str) -> dict:
            """Return the ended job.

            :param channel: Shared job channel.
            :return: Log summary.
            """
            return dict(running=False, lines=[], returncode=0)

    monkeypatch.setattr(app, 'jobs', EndedJobs())
    body = dict(inputs, workspace_id=created['workspace_id'],
                stage='detector_static')
    for recorded, running in (('running', True), ('finished', False)):
        outputs = dict(manifest['outputs'], attempts=dict(
            detector_static=dict(prepared=dict(), status=recorded,
                                 history=[])))
        manifest = workspace.update_manifest(inputs['workspace'], roots,
                                             manifest['revision'],
                                             dict(outputs=outputs))
        status, headers, log = _post(running_server, '/api/stage-log', body)
        assert status == 200
        assert log['running'] is running
        assert log['revision'] == manifest['revision']
    # a run asked for with an older revision is refused as stale (409),
    #    so the page can take the current revision and ask again
    status, headers, result = _post(running_server, '/api/run-stage', dict(
        body, revision=manifest['revision'] - 1, options={}))
    assert status == 409
    assert result['error'] == cli._text(355)


def test_failed_run_and_latest_attempt_plots(running_server: tuple,
                                            inputs: dict,
                                            monkeypatch: Any) -> None:
    """Report a recorded failure and only the plots of the latest attempt.

    apero_processing exits with 0 when it fails (the attempt is recorded
    failed from its progress); stages without checkpoints never resume, so
    figures of older attempts are not shown as results of the new one.

    :param running_server: Running loopback server.
    :param inputs: Explicit protected roots and workspace inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    app, port = running_server
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    manifest = workspace.load_manifest(inputs['workspace'], roots)

    class EndedJobs:
        """A job whose process ended with 0."""

        def get(self, channel: str) -> dict:
            """Return the ended job.

            :param channel: Shared job channel.
            :return: Log summary.
            """
            return dict(running=False, lines=[], returncode=0)

    monkeypatch.setattr(app, 'jobs', EndedJobs())
    plot_root = Path(inputs['workspace']) / 'plots' / 'preprocess'
    plot_root.mkdir(parents=True)
    started = time.time()
    entries = []
    for name, when in (('old', started - 1000), ('new', started + 1)):
        (plot_root / (name + '.png')).write_bytes(b'png')
        os.utime(plot_root / (name + '.png'), (when, when))
        entries.append(json.dumps(dict(file=name + '.png', title=name,
                                       time=when)))
    (plot_root / 'index.jsonl').write_text('\n'.join(entries) + '\n')
    outputs = dict(manifest['outputs'], attempts=dict(preprocess=dict(
        prepared=dict(), status='failed',
        history=[dict(attempt_id='1', started=started, status='failed')])))
    workspace.update_manifest(inputs['workspace'], roots,
                              manifest['revision'], dict(outputs=outputs))
    body = dict(inputs, workspace_id=created['workspace_id'],
                stage='preprocess')
    status, headers, log = _post(running_server, '/api/stage-log', body)
    assert status == 200
    assert log['failed'] is True and log['running'] is False
    assert log['plots'] == ['new.png']
    assert [entry['file'] for entry in log['plot_entries']] == ['new.png']


def test_stage_parameters_route(running_server: tuple,
                                inputs: dict) -> None:
    """List the recipe steps and tunable constants of a processing stage.

    :param running_server: Running loopback server.
    :param inputs: Explicit protected roots and workspace inputs.
    :return: None.
    """
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    body = dict(inputs, workspace_id=created['workspace_id'])
    status, headers, result = _post(running_server, '/api/stage-parameters',
                                    dict(body, stage='preprocess'))
    assert status == 200
    assert [step['key'] for step in result['steps']] == ['PP_EVERY']
    assert result['steps'][0]['groups'] == ['PP']
    assert result['steps'][0]['status'] == 'pending'
    # (no source discovery yet: no constants to list)
    assert result['groups'] == []
    status, headers, result = _post(running_server, '/api/stage-parameters',
                                    dict(body, stage='not_a_stage'))
    assert status == 400


def test_no_outbound_network_or_commands(running_server: tuple, inputs: dict,
                                         monkeypatch: Any) -> None:
    """Allow the HTTP test client only, denying outbound calls and commands.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    original_connect = socket.socket.connect
    port = running_server[1]

    def connect(client: socket.socket, address: Any) -> Any:
        """Permit connections exclusively to this test's local server.

        :param client: Socket making the connection.
        :param address: Destination address.
        :return: Socket connection result.
        :raises AssertionError: If the destination is not the local server.
        """
        assert address == ('127.0.0.1', port)
        return original_connect(client, address)

    def deny(*args: Any, **kwargs: Any) -> None:
        """Reject attempts to start subprocesses.

        :param args: Positional subprocess arguments.
        :param kwargs: Keyword subprocess arguments.
        :return: None.
        :raises AssertionError: Always.
        """
        raise AssertionError('unexpected command')

    monkeypatch.setattr(socket.socket, 'connect', connect)
    monkeypatch.setattr(subprocess, 'Popen', deny)
    status, headers, opened = _post(running_server, '/api/create', inputs)
    assert status == 200
    assert _post(running_server, '/api/open', inputs)[0] == 200
    scan = dict(inputs, workspace_id=opened['workspace_id'], revision=0,
                cards=['OBJECT'])
    assert _post(running_server, '/api/scan', scan)[0] == 200


def test_create_open_and_scan(running_server: tuple, inputs: dict) -> None:
    """Create revision zero, reopen exactly, and inspect selected FITS cards.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :return: None.
    """
    image = fits.PrimaryHDU()
    image.header['OBJECT'] = 'target'
    image.header['DPRTYPE'] = 'private'
    image.writeto(Path(inputs['raw']) / 'image.fits')
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    assert created['revision'] == 0
    assert created['steps'] == [
        dict(id='workspace', status='completed', decision=dict(created=True),
             blocked_by=[], activity=[]),
        dict(id='raw', status='pending', decision={}, blocked_by=[],
             activity=[])]
    manifest_path = Path(inputs['workspace']) / 'workspace.json'
    manifest = json.loads(manifest_path.read_text())
    expected_raw, expected_roots = cli._roots(inputs['raw'], inputs['protect'])
    assert manifest['inputs'] == dict(raw_root=expected_raw,
                                      protected_roots=expected_roots)
    assert str(ROOT) in expected_roots
    assert str(Path(apero.__file__).resolve().parent) in expected_roots
    assert str(Path(aperocore.__file__).resolve().parent) in expected_roots
    expected_step = dict(status='completed', decision=dict(created=True))
    assert manifest['steps'] == dict(workspace=expected_step)
    before = manifest_path.read_bytes()
    status, headers, opened = _post(running_server, '/api/open', inputs)
    assert status == 200
    assert opened['workspace_id'] == created['workspace_id']
    assert opened['revision'] == created['revision']
    assert opened['ui_draft'] == {}
    scan = dict(inputs, workspace_id=opened['workspace_id'], revision=0,
                cards=['OBJECT'])
    status, headers, result = _post(running_server, '/api/scan', scan)
    assert status == 200
    assert result['records'][0]['cards'] == [dict(name='OBJECT',
                                                   value='target',
                                                   origin='raw_header')]
    assert 'private' not in json.dumps(result)
    assert inputs['raw'] not in json.dumps(result)
    assert manifest_path.read_bytes() == before
    assert (Path(inputs['raw']) / 'sentinel').read_text() == 'raw'
    assert (Path(inputs['protect'][0]) / 'sentinel').read_text() == 'protected'


def test_open_completed_stage_exposes_activity_and_allows_edit(
        running_server: tuple, inputs: dict) -> None:
    """Reopen completed work with evidence and safely return it to editing.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :return: None.
    """
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    decision = dict(approved=True, classifications={'sample.fits': 'IGNORE'})
    controller.transition(inputs['workspace'], roots, 0, 'raw', 'completed',
                          decision)
    attempt = dict(attempt_id='1', status='finished', started='start',
                   finished='finish', returncode=0,
                   prepared=dict(display='apero command',
                                 runfile='/workspace/runs/raw.yaml'))
    manifest = workspace.load_manifest(inputs['workspace'], roots)
    outputs = dict(manifest['outputs'])
    outputs['attempts'] = dict(raw=dict(history=[attempt]))
    updated = workspace.update_manifest(inputs['workspace'], roots,
                                        manifest['revision'],
                                        dict(outputs=outputs))
    opened = _post(running_server, '/api/open', inputs)[2]
    raw_step = next(step for step in opened['steps'] if step['id'] == 'raw')
    assert raw_step['decision'] == decision
    assert raw_step['activity'] == [dict(attempt_id='1', status='finished',
                                         started='start', finished='finish',
                                         returncode=0,
                                         command='apero command',
                                         runfile='/workspace/runs/raw.yaml')]
    response = _post(running_server, '/api/transition',
                     dict(inputs, revision=updated['revision'], stage='raw',
                          status='pending', decision={}))[2]
    assert response['steps']['raw']['status'] == 'pending'


def test_open_and_scan_reject_changed_state(running_server: tuple,
                                            inputs: dict, tmp_path: Path
                                            ) -> None:
    """Reject root changes, identity changes, stale revisions and bad cards.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :param tmp_path: Temporary test directory.
    :return: None.
    """
    status, headers, opened = _post(running_server, '/api/create', inputs)
    assert status == 200
    extra = tmp_path / 'other'
    extra.mkdir()
    for changed in (dict(raw=str(extra)), dict(protect=[str(extra)]),
                    dict(instrument='OTHER'), dict(base='NIRPS_HA'),
                    dict(workspace=str(extra))):
        response = _post(running_server, '/api/open', dict(inputs, **changed))
        assert response[0] == 400
    scan = dict(inputs, workspace_id=opened['workspace_id'], revision=0,
                cards=['OBJECT'])
    for changed in (dict(revision=1), dict(revision=True),
                    dict(workspace_id='wrong'), dict(cards=[]),
                    dict(cards=['OBJECT', 'object']), dict(cards=[''])):
        response = _post(running_server, '/api/scan', dict(scan, **changed))
        assert response[0] == 400
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    workspace.update_manifest(inputs['workspace'], roots, 0,
                              dict(decisions=dict(test=True)))
    assert _post(running_server, '/api/scan', scan)[0] == 400


@pytest.mark.parametrize('status', ['pending', 'skipped'])
def test_open_uncompleted_workspace_cannot_scan(running_server: tuple,
                                                inputs: dict,
                                                status: str) -> None:
    """Open old workspaces read-only and refuse scans without completion.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :param status: Pending or explicitly skipped workspace state.
    :return: None.
    """
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    provenance = dict(raw_root=raw_root, protected_roots=roots)
    init_args = [inputs['workspace'], roots, inputs['instrument'],
                 inputs['base']]
    workspace.create_workspace(*init_args, inputs=provenance)
    if status == 'skipped':
        decision = dict(reason='deferred')
        controller.transition(inputs['workspace'], roots, 0, 'workspace',
                              'skipped', decision)
    manifest_path = Path(inputs['workspace']) / 'workspace.json'
    before = manifest_path.read_bytes()
    code, headers, opened = _post(running_server, '/api/open', inputs)
    assert code == 200
    assert opened['steps'][0]['status'] == status
    assert [step['id'] for step in opened['steps']] == (
        ['workspace'] if status == 'pending' else ['workspace', 'raw'])
    scan = dict(inputs, workspace_id=opened['workspace_id'],
                revision=opened['revision'], cards=['OBJECT'])
    assert _post(running_server, '/api/scan', scan)[0] == 400
    assert manifest_path.read_bytes() == before


def test_cli_gui_creation_parity(running_server: tuple, inputs: dict,
                                 tmp_path: Path, capsys: Any) -> None:
    """Create equivalent initial state through the CLI and HTTP interface.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :param tmp_path: Temporary test directory.
    :param capsys: Pytest output capture fixture.
    :return: None.
    """
    assert _post(running_server, '/api/create', inputs)[0] == 200
    cli_path = tmp_path / 'cli-work'
    options = ['init', '--workspace', str(cli_path), '--raw', inputs['raw'],
               '--protect', inputs['protect'][0], '--instrument',
               inputs['instrument'], '--base', inputs['base']]
    assert cli.main(options) == 0
    capsys.readouterr()
    gui_manifest = json.loads((Path(inputs['workspace']) /
                               workspace.MANIFEST).read_text())
    cli_manifest = json.loads((cli_path / workspace.MANIFEST).read_text())
    for key in ('revision', 'instrument', 'base_instrument', 'inputs',
                'steps', 'decisions', 'outputs'):
        assert gui_manifest[key] == cli_manifest[key]


def test_gui_publication_failure_is_atomic(running_server: tuple,
                                           inputs: dict,
                                           monkeypatch: Any) -> None:
    """Never expose a completed manifest when initial publication fails.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    def fail(*args: Any, **kwargs: Any) -> None:
        """Fail the manifest publication transaction.

        :param args: Positional publication arguments.
        :param kwargs: Keyword publication arguments.
        :return: None.
        :raises OSError: Simulated publication failure.
        """
        raise OSError('publication failed')

    monkeypatch.setattr(workspace, '_write', fail)
    assert _post(running_server, '/api/create', inputs)[0] == 400
    assert not (Path(inputs['workspace']) / workspace.MANIFEST).exists()
    assert _post(running_server, '/api/open', inputs)[0] == 400


def test_changed_stage_closes_raw_access(running_server: tuple,
                                        inputs: dict) -> None:
    """Reject scans after a workspace stage becomes pending again.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :return: None.
    """
    code, headers, created = _post(running_server, '/api/create', inputs)
    assert code == 200
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    controller.transition(inputs['workspace'], roots, 0, 'workspace',
                          'pending', {})
    code, headers, opened = _post(running_server, '/api/open', inputs)
    assert code == 200
    assert opened['steps'] == [dict(
        id='workspace', status='pending', decision={}, blocked_by=[],
        activity=[])]
    scan = dict(inputs, workspace_id=created['workspace_id'],
                revision=opened['revision'], cards=['OBJECT'])
    assert _post(running_server, '/api/scan', scan)[0] == 400


def test_scan_uses_cli_limits(running_server: tuple, inputs: dict,
                              monkeypatch: Any) -> None:
    """Use exactly the CLI's immutable file, depth and header limits.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    calls = []

    def scan(root: str, cards: list, files: int, depth: int,
             header_bytes: int) -> dict:
        """Record scanner arguments without reading the raw directory.

        :param root: Canonical raw root.
        :param cards: Explicit selected FITS cards.
        :param files: Maximum FITS files.
        :param depth: Maximum traversal depth.
        :param header_bytes: Maximum decompressed header size.
        :return: Empty scanner result.
        """
        calls.append((root, cards, files, depth, header_bytes))
        return dict(records=[], errors=[], skipped_links=[], truncations=[])

    monkeypatch.setattr(raw, 'scan_raw', scan)
    status, headers, opened = _post(running_server, '/api/create', inputs)
    assert status == 200
    body = dict(inputs, workspace_id=opened['workspace_id'], revision=0,
                cards=['OBJECT', 'DATE'])
    assert _post(running_server, '/api/scan', body)[0] == 200
    assert calls == [(inputs['raw'], ['OBJECT', 'DATE'], 1000, 8, 115200)]


def test_browser_stage_lifecycle(running_server: tuple, inputs: dict,
                                 tmp_path: Path, monkeypatch: Any) -> None:
    """Exercise DOM, HTTP creation, opening, scanning and mutation.

    :param running_server: Running loopback HTTP server.
    :param inputs: Explicit protected root inputs.
    :param tmp_path: Temporary browser profile directory.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    chrome = shutil.which('google-chrome') or shutil.which('chromium')
    if chrome is None:
        pytest.skip('Chrome is unavailable')
    app, port = running_server
    pending_path = tmp_path / 'pending'
    raw_root, roots = cli._roots(inputs['raw'], inputs['protect'])
    provenance = dict(raw_root=raw_root, protected_roots=roots)
    init_args = [pending_path, roots, inputs['instrument'], inputs['base']]
    pending_manifest = workspace.create_workspace(*init_args,
                                                  inputs=provenance)
    pending_manifest['version'] = 1
    pending_file = pending_path / workspace.MANIFEST
    pending_file.write_text(json.dumps(pending_manifest), encoding='utf-8')
    advanced_path = tmp_path / 'advanced'
    init_args = [advanced_path, roots, raw_root, inputs['instrument'],
                 inputs['base']]
    controller.initialize(*init_args)
    controller.transition(advanced_path, roots, 0, 'raw', 'skipped',
                          dict(reason='deferred'))
    raw_types = ('DARK_DARK_INT', 'DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT',
                 'FP_FP', 'HCONE_HCONE')
    for index, dprtype in enumerate(raw_types):
        image = fits.PrimaryHDU()
        image.header['OBJECT'] = (dprtype, 'Science or calibration identity')
        image.header['DPRTYPE'] = dprtype
        if index == 0:
            for meta_index in range(20):
                key = 'META{0:04d}'.format(meta_index)
                image.header[key] = ('value-{0}'.format(meta_index),
                                     'Extra searchable metadata {0}'.format(
                                         meta_index))
        image.writeto(Path(inputs['raw']) / 'image{0}.fits'.format(index))
    image = fits.PrimaryHDU()
    image.header['OBJECT'] = raw_types[0]
    image.header['DPRTYPE'] = raw_types[0]
    image.writeto(Path(inputs['raw']) / 'image6.fits')
    configuration = dict(inputs=inputs, pending=str(pending_path),
                         advanced=str(advanced_path), rawTypes=raw_types)
    script = '''
;(async () => {
    const config = CONFIGURATION;
    const history = [];
    const rootRows = document.getElementById('protected-roots');
    const capture = name => history.push({
        name, stages: [...stageList.children].map(item => item.dataset.stage),
        scanHidden: scanSection.hidden, scanDisabled: scanButton.disabled,
        scanDisplay: getComputedStyle(scanSection).display,
        unavailable: [...stageList.children].filter(item =>
            item.textContent.includes(words.unavailable))
            .map(item => item.dataset.stage),
        enabledTabs: [...topTabs].filter(button => !button.disabled)
            .map(button => button.dataset.topTab),
        rows: document.getElementById('observations').rows.length,
        protectedRows: document.getElementById('protected-roots')
            .children.length,
        docsHidden: document.getElementById('docs-panel').hidden,
        cards: document.getElementById('cards').value,
        identityRows: document.getElementById('observations').rows.length,
        selectedStage: document.querySelector('#stages li.selected')
            ?.dataset.stage || '',
        rawExamples: document.querySelectorAll('[data-instrument-example]')
            .length,
        workspaceHidden: document.getElementById('workspace-panel').hidden,
        stageHidden: document.getElementById('stage-panel').hidden,
        activityHidden: document.getElementById('stage-activity').hidden,
        editHidden: document.getElementById('edit-stage').hidden,
        activityText: document.getElementById('stage-activity-summary')
            .textContent
    });
    const setField = (name, value) => {
        let field;
        if (name === 'protect') {
            if (!rootRows.querySelector('input')) addProtectedRoot();
            field = rootRows.querySelector('input');
        } else {
            field = form.elements.namedItem(name);
        }
        field.value = value;
        field.dispatchEvent(new Event('input', {bubbles: true}));
    };
    const wait = async condition => {
        for (let count = 0; count < 500 && !condition(); count++) {
            await new Promise(resolve => setTimeout(resolve, 10));
        }
        if (!condition()) throw new Error('operation timed out: ' +
            message.textContent + ' / ' + stageMessage.textContent +
            ' / ' + document.getElementById('raw-message').textContent +
            ' / ' + document.getElementById('classification-error')
                .textContent +
            ' / stage=' + currentStage);
    };
    const submit = async action => {
        form.requestSubmit(form.querySelector(`button[value="${action}"]`));
        await wait(() => !pending);
        if (message.textContent) throw new Error(message.textContent);
    };
    try {
        const originalFetch = window.fetch;
        try {
            window.fetch = async () => new Response(
                JSON.stringify({error: 'Distinct conflict reason'}),
                {status: 409, headers: {'Content-Type': 'application/json'}});
            let conflict;
            try { await post('/api/open', {}); }
            catch (error) { conflict = error; }
            if (conflict?.message !== 'Distinct conflict reason') {
                throw new Error('conflict reason was replaced');
            }
        } finally {
            window.fetch = originalFetch;
        }
        const baseControl = form.elements.namedItem('base');
        baseControl.value = 'NIRPS_HA';
        if (!recommendedCards().includes('ESO DPR TYPE')) {
            throw new Error('NIRPS header recommendation missing');
        }
        baseControl.value = 'SPIROU';
        const addRoot = document.getElementById('add-protected-root');
        addRoot.click();
        if (rootRows.children.length !== 1) throw new Error('add root failed');
        rootRows.lastElementChild.lastElementChild.click();
        if (rootRows.children.length !== 0) {
            throw new Error('remove root failed');
        }
        form.elements.namedItem('workspace').dispatchEvent(
            new MouseEvent('mouseover', {bubbles: true, clientX: 100,
                                         clientY: 100}));
        await wait(() => document.querySelector('.param-tip') &&
            !document.querySelector('.param-tip').hidden);
        if (!document.querySelector('.param-tip').textContent.includes(
                form.elements.namedItem('workspace').closest('[data-help]')
                    .dataset.help)) {
            throw new Error('field tooltip description missing');
        }
        document.querySelector('[data-doc-link="raw"]').click();
        if (document.getElementById('docs-panel').hidden) {
            throw new Error('docs link failed');
        }
        document.querySelector('[data-top-tab="info"]').click();
        document.querySelector('[data-browse-target="raw"]').click();
        await wait(() => document.getElementById('directory-path').value);
        const directoryPath = document.getElementById('directory-path');
        directoryPath.value = config.inputs.raw;
        directoryPath.dispatchEvent(new KeyboardEvent('keydown', {
            key: 'Enter', bubbles: true}));
        const noDirectoryRows = () =>
            [...document.querySelectorAll('#directory-list button')]
                .length === 0;
        await wait(() => directoryPath.value === config.inputs.raw &&
            noDirectoryRows());
        document.getElementById('directory-picker')
            .querySelector('.gui-dialog-foot .primary').click();
        if (form.elements.namedItem('raw').value !== config.inputs.raw) {
            throw new Error('directory picker failed');
        }
        capture('initial');
        for (const [name, value] of Object.entries(config.inputs)) {
            setField(name, Array.isArray(value) ? value.join('\\n') : value);
        }
        setField('workspace', config.pending);
        await submit('open');
        capture('pending');
        setField('workspace', config.advanced);
        await submit('open');
        capture('advanced');
        setField('workspace', config.inputs.workspace);
        await submit('create');
        capture('created');
        setField('instrument', '');
        setField('raw', '');
        replaceProtectedRoots([]);
        const workspaceField = form.elements.namedItem('workspace');
        workspaceField.dispatchEvent(new Event('change', {bubbles: true}));
        await wait(() => document.getElementById('workspace-existing')
            ?.classList.contains('open'));
        const existingDialog = document.getElementById('workspace-existing');
        [...existingDialog.querySelectorAll('button')]
            .find(button => button.textContent === words.resetAction).click();
        if (form.elements.namedItem('instrument').value !==
                config.inputs.instrument ||
                form.elements.namedItem('raw').value !== config.inputs.raw) {
            throw new Error('reset did not restore saved workspace inputs');
        }
        await wait(() =>
            document.getElementById('workspace-reset-confirmation'));
        document.getElementById('workspace-reset-confirmation').value = 'no';
        [...document.getElementById('workspace-reset-confirm')
            .querySelectorAll('button')]
            .find(button => button.textContent === words.resetAction).click();
        if (!document.getElementById('workspace-reset-confirmation')) {
            throw new Error('invalid reset confirmation closed the dialog');
        }
        document.getElementById('workspace-reset-confirm')
            .querySelector('[data-close="1"]').click();
        setField('instrument', '');
        setField('raw', '');
        replaceProtectedRoots([]);
        document.querySelector('[data-browse-target="workspace"]').click();
        await wait(() => document.getElementById('directory-path'));
        const workspacePath = document.getElementById('directory-path');
        workspacePath.value = config.inputs.workspace;
        workspacePath.dispatchEvent(new KeyboardEvent('keydown', {
            key: 'Enter', bubbles: true}));
        await wait(() => workspacePath.value === config.inputs.workspace &&
            document.getElementById('directory-list').children.length > 0);
        document.getElementById('directory-picker')
            .querySelector('.gui-dialog-foot .primary').click();
        await wait(() => existingDialog.classList.contains('open'));
        existingDialog
            .querySelector('.primary').click();
        await wait(() => opened && document.querySelector(
            '#stages li[data-stage="raw"]'));
        if (form.elements.namedItem('instrument').value !==
                config.inputs.instrument ||
                form.elements.namedItem('raw').value !== config.inputs.raw ||
                inputs().protect.indexOf(config.inputs.protect[0]) < 0) {
            throw new Error('open did not restore saved workspace inputs');
        }
        await wait(() => headerIndexCards.length &&
            selectedHeaderNames.includes('OBJECT'));
        if (selectedHeaderModes.OBJECT !== 'view') {
            throw new Error('OBJECT must default to view only');
        }
        document.getElementById('add-header-key').click();
        await wait(() => document.getElementById('header-picker-search'));
        const search = document.getElementById('header-picker-search');
        if (document.getElementById('header-picker-next').disabled) {
            throw new Error('header picker is not paged');
        }
        search.value = 'value-19';
        search.dispatchEvent(new Event('input', {bubbles: true}));
        if (!document.querySelector('#header-picker-list code') ||
                document.querySelector('#header-picker-list code').textContent
                !== 'META0019') {
            throw new Error('header example search failed');
        }
        search.value = 'DPRTYPE';
        search.dispatchEvent(new Event('input', {bubbles: true}));
        await wait(() => document.querySelector('#header-picker-list button'));
        document.querySelector('#header-picker-list button').click();
        await wait(() => selectedHeaderNames.includes('DPRTYPE'));
        document.getElementById('header-picker')
            .querySelector('.gui-dialog-foot .primary').click();
        if (document.querySelectorAll('#header-index .selected-header').length
                !== 2) {
            throw new Error('selected header summary is incomplete');
        }
        scanForm.requestSubmit();
        await wait(() =>
            document.getElementById('observations').rows.length === 6);
        if (message.textContent) throw new Error(message.textContent);
        capture('scanned');
        if (JSON.parse(document.querySelector('#observations tr')
                .dataset.paths).length !== 2) {
            throw new Error('matching files were not grouped');
        }
        const dprSelected = [...document.querySelectorAll('.selected-header')]
            .find(row => row.querySelector('code').textContent === 'DPRTYPE');
        dprSelected.querySelector('button').click();
        if (document.getElementById('observations').rows.length !== 0) {
            throw new Error('changing headers retained the old review');
        }
        document.getElementById('add-header-key').click();
        const repeatSearch = document.getElementById('header-picker-search');
        repeatSearch.value = 'DPRTYPE';
        repeatSearch.dispatchEvent(new Event('input', {bubbles: true}));
        await wait(() => document.querySelector('#header-picker-list button'));
        document.querySelector('#header-picker-list button').click();
        await wait(() => selectedHeaderNames.includes('DPRTYPE'));
        document.getElementById('header-picker')
            .querySelector('.gui-dialog-foot .primary').click();
        await wait(() => !scanButton.disabled);
        scanForm.requestSubmit();
        await wait(() =>
            document.getElementById('observations').rows.length === 6);
        capture('opened');
        const groups = [...document.querySelectorAll('#observations tr')];
        const firstSelect = groups[0].querySelector('select');
        const actionValues = [...firstSelect.options]
            .map(option => option.value);
        if (!actionValues.includes('IGNORE') ||
                !actionValues.includes('__NEW__')) {
            throw new Error('ignore or new file type action missing');
        }
        firstSelect.value = '__NEW__';
        firstSelect.dispatchEvent(new Event('change', {bubbles: true}));
        if (groups[0].querySelector('.new-dprtype-name').hidden) {
            throw new Error('new DPRTYPE name field did not open');
        }
        firstSelect.value = '';
        firstSelect.dispatchEvent(new Event('change', {bubbles: true}));
        if (groups.some(row => row.querySelector('select').value)) {
            throw new Error('raw file type was guessed without review');
        }
        document.getElementById('approve-raw').click();
        if (!document.getElementById('classification-error').textContent) {
            throw new Error('missing classifications were not explained');
        }
        await wait(() => document.getElementById('onboarding-error')
            .classList.contains('open'));
        document.getElementById('onboarding-error')
            .querySelector('[data-close="1"]').click();
        groups.forEach((row, i) => {
            row.querySelector('select').value = config.rawTypes[i];
            row.querySelector('select').dispatchEvent(new Event('change',
                {bubbles: true}));
        });
        if (!await saveDraftNow()) throw new Error('draft save failed');
        await submit('open');
        await wait(() =>
            document.getElementById('observations').rows.length === 6);
        const restored = [...document.querySelectorAll('#observations tr')]
            .map(row => row.querySelector('select').value);
        if (JSON.stringify(restored) !== JSON.stringify(config.rawTypes)) {
            throw new Error('saved raw classifications were not restored: ' +
                JSON.stringify(restored) + ' / ' +
                JSON.stringify(config.rawTypes));
        }
        document.getElementById('approve-raw').click();
        await wait(() => message.textContent ||
            (visibleSteps.some(step => step.id === 'scaffold') &&
             currentStage === 'scaffold'));
        if (message.textContent) throw new Error(message.textContent);
        capture('approved');
        document.getElementById('prepare-scaffold').click();
        await wait(() => !document.getElementById('scaffold-preview').hidden);
        document.getElementById('confirm-scaffold').click();
        await wait(() => !document.getElementById('next-scaffold').hidden);
        document.getElementById('next-scaffold').click();
        await wait(() => currentStage === 'configuration' &&
            !document.getElementById('configuration-panel').hidden);
        document.getElementById('prepare-configuration').click();
        await wait(() => document.querySelectorAll(
            '#configuration-groups input[data-confirm]').length > 5);
        const expandedDraft = configurationItems();
        expandedDraft.constants[0].long_description = 'x'.repeat(130000);
        expandedDraft.constants[0].description = 'Edited description';
        showConfigurationReview(configurationData, expandedDraft);
        const compactDraft = configurationItems();
        if ('long_description' in compactDraft.constants[0] ||
            compactDraft.constants[0].description !==
                'Edited description') {
            throw new Error('configuration draft was not compacted');
        }
        if (!await saveDraftNow()) {
            throw new Error('reopened configuration draft failed to save');
        }
        const configStep = visibleSteps.find(step =>
            step.id === 'configuration');
        const originalDecision = configStep.decision;
        const originalDraft = opened.uiDraft;
        const pendingItems = configurationItems();
        const completedItems = structuredClone(pendingItems);
        pendingItems.keywords[0].confirmed = false;
        completedItems.keywords[0].confirmed = true;
        configStep.decision = {items: completedItems};
        opened.uiDraft = {...originalDraft, configuration_items: pendingItems};
        showConfigurationReview(configurationData);
        if (configurationItems().keywords[0].confirmed) {
            throw new Error('saved draft review state was not restored');
        }
        configStep.decision = originalDecision;
        opened.uiDraft = originalDraft;
        showConfigurationReview(configurationData, pendingItems);
        const configNames = [...document.querySelectorAll(
            '.configuration-name')];
        if (!configNames.length || configNames.some(name =>
                !name.dataset.help)) {
            throw new Error('configuration hover documentation is missing');
        }
        if (configNames.some(name => /GAIA|SIMBAD/.test(name.textContent))) {
            throw new Error('network constants reached Configuration');
        }
        const hcfiles = configNames.find(name => name.textContent.endsWith(
            'HCFILES'));
        if (!hcfiles || hcfiles.closest('.configuration-item')
                .querySelector('[data-value]')?.readValue === undefined) {
            throw new Error('HCFILES is not an editable dict');
        }
        const hcEditor = hcfiles.closest('.configuration-item')
            .querySelector('[data-value]');
        if (!hcEditor.querySelector('button') ||
                !Object.keys(hcEditor.readValue()).length) {
            throw new Error('dict item controls are missing');
        }
        const boolEditor = document.querySelector(
            'select[data-dtype="bool"]');
        if (!boolEditor || boolEditor.options.length !== 2) {
            throw new Error('boolean dropdown is missing');
        }
        const sequence = configNames.find(name => name.textContent ===
            'full_seq');
        if (!sequence?.dataset.help.includes('Recipes:')) {
            throw new Error('sequence recipe hover is missing');
        }
        if (!document.querySelectorAll(
                '.configuration-hkeys [data-header-value]').length) {
            throw new Error('raw hkey editors are missing');
        }
        document.querySelector('[data-config-view="files"]').click();
        const ccasRules = [...document.querySelectorAll('.file-hkey-row')]
            .filter(row => row.querySelector('[data-apero-key]').value ===
                'KW_CCAS');
        if (ccasRules.length < 2 || ccasRules.some(row =>
                !row.querySelector('[data-header-key]') ||
                !row.querySelector('[data-header-value]'))) {
            throw new Error('file rules are missing key, card or value');
        }
        const originalCard = ccasRules[0].querySelector(
            '[data-header-key]').dataset.card;
        if (!originalCard || ccasRules[0].querySelector('[data-header-key]')
                .tagName !== 'BUTTON') {
            throw new Error('file rule card is not chosen from the overlay');
        }
        document.querySelector('[data-config-view="keywords"]').click();
        const ccasKeyword = [...document.querySelectorAll(
            '.configuration-name')].find(name =>
                name.textContent === 'KW_CCAS');
        ccasKeyword.closest('.configuration-item')
            .querySelector('.configuration-edit').click();
        await wait(() => document.getElementById('add-definition-dialog')
            ?.classList.contains('open'));
        const keywordValue = document.querySelector(
            '.definition-form .definition-field[data-field="value"] input');
        keywordValue.value = 'OBJECT';
        document.getElementById('add-definition-dialog')
            .querySelector('.gui-dialog-foot .primary').click();
        await wait(() => !document.getElementById('add-definition-dialog')
            .classList.contains('open'));
        const updatedRules = [...document.querySelectorAll('.file-hkey-row')]
            .filter(row => row.querySelector('[data-apero-key]').value ===
                'KW_CCAS');
        if (updatedRules.some(row => row.querySelector('[data-header-key]')
                .dataset.card !== 'OBJECT')) {
            throw new Error('keyword dialog did not synchronize file rules');
        }
        document.querySelector('[data-config-view="recipes"]').click();
        const recipeToggle = document.querySelector(
            '.configuration-item [data-disabled]');
        if (!recipeToggle || recipeToggle.tagName !== 'BUTTON' ||
                recipeToggle.textContent !== words.definitionEnabled) {
            throw new Error('recipe state is not a text button');
        }
        recipeToggle.click();
        if (recipeToggle.textContent !== words.disabledDefinition) {
            throw new Error('recipe state did not toggle to Disabled');
        }
        recipeToggle.click();
        const keep = document.querySelector(
            '.configuration-item [data-include]');
        if (keep.tagName !== 'BUTTON' ||
            keep.textContent !== words.keepDefinition) {
            throw new Error('keep/remove control is not explicit');
        }
        keep.click();
        if (keep.textContent !== words.removeDefinition) {
            throw new Error('keep/remove control did not change state');
        }
        document.getElementById('show-removed-definitions').checked = true;
        document.getElementById('show-removed-definitions')
            .dispatchEvent(new Event('change', {bubbles: true}));
        keep.click();
        document.getElementById('show-removed-definitions').checked = false;
        document.getElementById('show-removed-definitions')
            .dispatchEvent(new Event('change', {bubbles: true}));
        document.querySelector('[data-config-view="sequences"]').click();
        const fullSequence = [...document.querySelectorAll(
            '.configuration-name')]
            .find(name => name.textContent === 'full_seq');
        const sequenceRow = fullSequence.closest('.configuration-item');
        if (sequenceRow.querySelector('input[type="search"]')) {
            throw new Error('sequence picker should not be in the table');
        }
        sequenceRow.querySelector('.configuration-edit').click();
        await wait(() => document.getElementById('add-definition-dialog')
            ?.classList.contains('open'));
        if (!document.querySelector('.sequence-picker input[type="search"]')
                || !document.querySelector('.sequence-box.is-added '
                                           + '.sequence-card')) {
            throw new Error('sequence recipe search/boxes are missing');
        }
        const sharedRecipe = [...document.querySelectorAll(
            '.sequence-box.is-added .sequence-card')].find(card =>
                card.textContent.endsWith('rd.ari_task'));
        if (!sharedRecipe) {
            throw new Error('shared sequence recipe was not preserved');
        }
        // a click moves a recipe out of the sequence and back in
        const added = document.querySelectorAll(
            '.sequence-box.is-added .sequence-card').length;
        sharedRecipe.click();
        const moved = [...document.querySelectorAll(
            '.sequence-box.is-available .sequence-card')].find(card =>
                card.textContent === 'rd.ari_task');
        if (!moved || document.querySelectorAll(
                '.sequence-box.is-added .sequence-card').length !== added - 1) {
            throw new Error('sequence card did not move to available');
        }
        moved.click();
        document.getElementById('add-definition-dialog')
            .querySelector('.gui-dialog-foot .primary').click();
        await wait(() => !document.getElementById('add-definition-dialog')
            .classList.contains('open'));
        document.querySelector('[data-config-view="files"]').click();
        document.getElementById('add-definition').click();
        await wait(() => document.getElementById('add-definition-dialog')
            ?.classList.contains('open') &&
            document.querySelector('.definition-form .file-hkey-row'));
        const definitionForm = document.querySelector('.definition-form');
        const field = name => definitionForm.querySelector(
            `.definition-field[data-field="${name}"]`);
        const nameInput = field('name').querySelector('input');
        nameInput.value = 'RAW_BROWSER_TEST';
        const hkeyRow = definitionForm.querySelector('.file-hkey-row');
        if (![...hkeyRow.querySelector('[data-apero-key]').options].some(
                option => option.value === 'KW_DPRTYPE')) {
            throw new Error('generated APERO keyword is missing');
        }
        hkeyRow.querySelector('[data-header-key]').click();
        await wait(() => document.getElementById('header-picker')
            ?.classList.contains('open'));
        document.getElementById('header-picker-search').value = 'OBJECT';
        document.getElementById('header-picker-search')
            .dispatchEvent(new Event('input', {bubbles: true}));
        [...document.querySelectorAll('.header-picker-row')].find(row =>
            row.querySelector('code').textContent === 'OBJECT')
            .querySelector('button').click();
        if (hkeyRow.querySelector('[data-header-key]').dataset.card !==
                'OBJECT') {
            throw new Error('header picker did not set the rule card');
        }
        hkeyRow.querySelector('[data-header-value]').value = 'Calibration';
        field('description').querySelector('textarea').value =
                'Browser-created file rule';
        document.getElementById('add-definition-dialog')
            .querySelector('.gui-dialog-foot .primary').click();
        await wait(() => document.getElementById('definition-error')
                .textContent || [...document.querySelectorAll(
                    '.configuration-name')].some(name =>
                    name.textContent === 'RAW_BROWSER_TEST'));
        if (document.getElementById('definition-error').textContent) {
            throw new Error(document.getElementById('definition-error')
                .textContent);
        }
        document.querySelector('[data-config-view="constants"]').click();
        const constantRow = document.querySelector(
            'select[data-dtype="bool"]').closest('.configuration-item');
        const constantName = constantRow.dataset.name;
        constantRow.querySelector('.configuration-edit').click();
        await wait(() => document.getElementById('add-definition-dialog')
            ?.classList.contains('open'));
        document.querySelector(
            '.definition-form .definition-field[data-field="description"]')
            .querySelector('textarea').value =
                'Browser-edited constant description';
        document.getElementById('add-definition-dialog')
            .querySelector('.gui-dialog-foot .primary').click();
        await wait(() => !document.getElementById('add-definition-dialog')
            .classList.contains('open'));
        const constantRows = [...document.querySelectorAll(
            '.configuration-item')].filter(row =>
                row.dataset.name === constantName);
        if (constantRows.length !== 1 || constantRows[0].definitionEdits
                .description !== 'Browser-edited constant description') {
            throw new Error('constant edit did not replace the existing row');
        }
        const currentHcfiles = [...document.querySelectorAll(
            '.configuration-name')]
            .find(name => name.textContent.endsWith('HCFILES'));
        currentHcfiles.click();
        await wait(() => !document.getElementById('config-item-doc').hidden);
        if (document.getElementById('config-item-doc-title').textContent !==
                currentHcfiles.textContent) {
            throw new Error('documentation link mismatch');
        }
        document.querySelector('[data-top-tab="configuration"]').click();
        await wait(() => !document.getElementById('stage-panel').hidden);
        if (!document.getElementById('approve-configuration').disabled) {
            throw new Error('configuration approval enabled too early');
        }
        document.querySelectorAll(
            '#configuration-groups input[data-confirm]').forEach(input => {
                input.checked = true;
                input.dispatchEvent(new Event('change', {bubbles: true}));
            });
        if ([...document.querySelectorAll('.configuration-item')]
                .some(row => !row.hidden)) {
            throw new Error('reviewed definitions did not hide');
        }
        if (!await saveDraftNow()) {
            throw new Error('configuration draft failed');
        }
        await submit('open');
        await wait(() => currentStage === 'configuration' &&
            [...document.querySelectorAll(
                '#configuration-groups input[data-confirm]')]
                .every(input => input.checked));
        document.getElementById('approve-configuration').click();
        await wait(() => currentStage === 'detector_static');
        await wait(() => document.querySelector(
            '[data-detector-field="files.engineering_flat"]'));
        if (!document.getElementById('prepare-stage').hidden) {
            throw new Error('detector setup should start automatically');
        }
        const engineering = document.querySelector(
            '[data-detector-field="files.engineering_flat"]');
        if (engineering.readOnly) {
            throw new Error('engineering flat path is not editable');
        }
        const flatBrowse = engineering.parentElement.querySelector('button');
        flatBrowse.click();
        await wait(() => document.querySelector(
            '#directory-picker .picker-file'));
        const chosenFile = document.querySelector(
            '#directory-picker .picker-file');
        const chosenName = chosenFile.textContent;
        chosenFile.click();
        if (!engineering.value.endsWith('/' + chosenName)) {
            throw new Error('engineering FITS file was not selected');
        }
        const layout = getComputedStyle(document.getElementById(
            'detector-settings')).gridTemplateColumns.split(' ');
        if (layout.length !== 1) {
            throw new Error('detector settings not linear');
        }
        // the draft keeps reviewed definitions while another stage is shown
        //   (e.g. after reopening the workspace) and saves stage settings
        if (!await saveDraftNow()) throw new Error('draft was not saved');
        const reviewed = JSON.stringify(opened.uiDraft.configuration_items);
        const reviewGroups = document.getElementById('configuration-groups');
        const shown = [...reviewGroups.children];
        reviewGroups.replaceChildren();
        const draftWithoutReview = currentDraft();
        reviewGroups.replaceChildren(...shown);
        if (JSON.stringify(draftWithoutReview.configuration_items) !==
                reviewed || !reviewed.includes('"confirmed":true')) {
            throw new Error('draft lost the reviewed definitions');
        }
        if (!draftWithoutReview.stage_settings?.detector_static?.files) {
            throw new Error('detector settings are not in the draft');
        }
        if (!document.getElementById('draft-state').classList
                .contains('is-saved')) {
            throw new Error('autosave status is not shown');
        }
        // the steps are walked through one at a time
        await wait(() => !document.getElementById('stage-walkthrough')
            .hidden);
        if (!document.getElementById('run-next-step').textContent
                .startsWith(words.runStep.split('{0}')[0]) ||
                !document.getElementById('run-stage').hidden ||
                document.getElementById('stage-setup').hidden ||
                !document.getElementById('restart-steps').hidden) {
            throw new Error('detector steps are not walked through');
        }
        if (document.getElementById('checkpoint-details').open) {
            throw new Error('start/stop choices should start collapsed');
        }
        capture('configured');
        throw new Error('BROWSER_DONE');
        rootRows.firstElementChild.lastElementChild.click();
        capture('removed');
        setField('instrument', 'CHANGED');
        capture('changed');
        setField('instrument', config.inputs.instrument);
        replaceProtectedRoots(config.inputs.protect);
        await submit('open');
        await wait(() => visibleSteps.some(step => step.id === 'raw'));
        stageItems.get('raw').click();
        await wait(() => !document.getElementById('stage-activity').hidden);
        if (document.getElementById('edit-stage').hidden ||
                !document.getElementById('stage-activity-summary').textContent
                    .includes('classifications')) {
            throw new Error('completed raw activity is unavailable');
        }
        window.confirm = () => true;
        document.getElementById('edit-stage').click();
        await wait(() => currentStage === 'raw' && visibleSteps.some(
            step => step.id === 'raw' && step.status === 'pending'));
        if (scanSection.hidden ||
                !document.getElementById('edit-stage').hidden) {
            throw new Error('completed raw step did not reopen for editing');
        }
        capture('edited');
    } catch (error) {
        if (String(error) !== 'Error: BROWSER_DONE') {
        history.push({error: error.stack || String(error),
                  last: history.at(-1)?.name,
                      rows: document.getElementById('observations').rows.length,
                      draftRevision: opened?.revision,
                      rawRevision: rawReviewRevision,
                      approveDisabled:
                          document.getElementById('approve-raw').disabled,
                      rawComplete: rawReviewComplete,
                      workspace: document.getElementById('workspace-state')
                          .textContent,
                      visible: visibleSteps.map(step => [step.id, step.status]),
                      current: currentStage,
                      editHidden: document.getElementById('edit-stage').hidden,
                      scanHidden: scanSection.hidden,
                      draft: opened?.uiDraft,
                      identity: identityCards(), selected: selectedCards()});
        }
    }
    const output = document.createElement('pre');
    output.id = 'browser-test-result';
    output.textContent = JSON.stringify(history);
    document.body.append(output);
})();
'''.replace('CONFIGURATION', json.dumps(configuration))
    original_static = app._static

    def instrumented_static(route: str) -> webapp.Response:
        """Append browser checks to the served application script.

        :param route: Requested static asset.
        :return: Original response with the test driver appended.
        """
        response = original_static(route)
        if route == '/static/app/onboarding.js':
            response.body += script.encode('utf-8')
        return response

    monkeypatch.setattr(app, '_static', instrumented_static)
    profile = tmp_path / 'chrome-profile'
    command = [chrome, '--headless', '--no-sandbox', '--disable-gpu',
               '--disable-dev-shm-usage', '--disable-background-networking',
               '--no-first-run', '--no-default-browser-check',
               '--user-data-dir=' + str(profile), '--dump-dom',
               '--virtual-time-budget=60000', f'http://127.0.0.1:{port}/']
    result = subprocess.run(command, capture_output=True, timeout=90, text=True)
    assert result.returncode == 0, result.stderr
    match = re.search(r'<pre id="browser-test-result">(.*?)</pre>',
                      result.stdout, re.DOTALL)
    assert match, result.stdout
    history = json.loads(html.unescape(match.group(1)))
    assert 'error' not in history[-1], history[-1].get('error')
    assert [item.get('name') for item in history] == [
        'initial', 'pending', 'advanced', 'created', 'scanned', 'opened',
        'approved', 'configured'], history
    for index in (0, 1):
        assert history[index]['stages'] == ['workspace']
        assert history[index]['scanHidden']
        assert history[index]['scanDisabled']
        assert history[index]['scanDisplay'] == 'none'
        assert history[index]['enabledTabs'] == ['info', 'docs', 'workspace']
    assert history[0]['protectedRows'] == 0
    assert history[0]['docsHidden']
    assert history[0]['rawExamples'] == 2
    assert not history[0]['workspaceHidden']
    assert history[0]['stageHidden']
    assert history[2]['stages'] == ['workspace', 'raw', 'scaffold']
    assert history[2]['enabledTabs'] == [
        'info', 'docs', 'workspace', 'raw', 'scaffold']
    assert history[2]['unavailable'] == []
    for index in (3, 4, 5):
        assert history[index]['stages'] == ['workspace', 'raw']
        assert not history[index]['scanHidden']
        assert history[index]['scanDisplay'] != 'none'
        assert history[index]['enabledTabs'] == [
            'info', 'docs', 'workspace', 'raw']
    assert history[4]['workspaceHidden']
    assert not history[4]['stageHidden']
    assert history[4]['rows'] == 6
    assert history[4]['identityRows'] == 6
    assert history[4]['cards'] == 'OBJECT,DPRTYPE'
    assert history[6]['selectedStage'] == 'scaffold'
    assert history[6]['scanHidden']


@pytest.mark.skipif(not os.environ.get('APERO_GUI_BROWSER_TEST'),
                    reason='Optional local Chrome rendering check')
def test_browser_render(running_server: tuple, tmp_path: Path) -> None:
    """Render the page in Chrome at desktop and mobile widths.

    :param running_server: Running loopback HTTP server.
    :param tmp_path: Temporary browser profile and screenshot directory.
    :return: None.
    """
    chrome = shutil.which('google-chrome') or shutil.which('chromium')
    if chrome is None:
        pytest.skip('Chrome is unavailable')
    url = f'http://127.0.0.1:{running_server[1]}/'
    for name, size in (('desktop', '1280,900'), ('mobile', '390,844')):
        screenshot = tmp_path / (name + '.png')
        profile = tmp_path / (name + '-profile')
        command = [chrome, '--headless', '--no-sandbox', '--disable-gpu',
                   '--disable-dev-shm-usage', '--disable-background-networking',
                   '--no-first-run', '--no-default-browser-check',
                   '--user-data-dir=' + str(profile), '--window-size=' + size,
                   '--virtual-time-budget=1500',
                   '--screenshot=' + str(screenshot),
                   '--dump-dom', url]
        result = subprocess.run(command, capture_output=True, timeout=30)
        assert result.returncode == 0
        assert screenshot.stat().st_size > 1000
        assert b'data-stage="workspace"' in result.stdout
        assert b'Not visible to controller' not in result.stdout
        assert b'XX_T' not in result.stdout


def test_translations() -> None:
    """Require every new label in each supported language.

    :return: None.
    """
    for number in range(40, 231):
        key = f'40-530-{number:05d}'
        item = default_text.langlist.language_dict[key]
        assert item.comment
        for language in ('ENG', 'FR', 'ES'):
            assert item.value[language]
            if number != 43:
                value = str(drs_lang.textentry(key, language=language))
                assert value == item.value[language]
            else:
                entry = drs_lang.textentry(key, args=['url'], language=language)
                assert str(entry) == item.value[language].format('url')


def test_cli_starts_without_profile(tmp_path: Path) -> None:
    """Bind an ephemeral local port and stop cleanly without a profile.

    :param tmp_path: Isolated subprocess working directory.
    :return: None.
    """
    environment = dict(os.environ)
    environment.pop('DRS_UCONFIG', None)
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    environment['PYTHONPATH'] = os.pathsep.join(
        [str(ROOT / 'apero-core'), str(ROOT / 'apero-drs')])
    command = [sys.executable, str(SCRIPT), 'gui', '--port', '0', '--headless']
    process = subprocess.Popen(command, cwd=tmp_path, env=environment,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True)
    try:
        assert process.stdout is not None
        ready, _, _ = select.select([process.stdout], [], [], 30)
        assert ready, 'Server did not report a URL'
        line = process.stdout.readline()
        match = re.search(r'http://127\.0\.0\.1:(\d+)/', line)
        assert match, line
        port = int(match.group(1))
        assert 0 < port <= 65535
        assert _request(port, 'GET', '/')[0] == 200
        process.send_signal(signal.SIGINT)
        stdout, stderr = process.communicate(timeout=10)
        assert process.returncode == 0, stderr
        assert 'apero_new_inst.py has been successfully completed' in stderr
        assert list(tmp_path.iterdir()) == []
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=10)


def test_cli_gui_forwards_headless_and_kill(monkeypatch: Any) -> None:
    """Forward both GUI startup controls to the local server adapter.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    called = dict()

    def record(port: int, headless: bool, kill: bool) -> None:
        called.update(port=port, headless=headless, kill=kill)

    monkeypatch.setattr(gui, 'serve', record)
    assert cli.main(['gui', '--port', '8090', '--headless', '--kill']) == 0
    assert called == dict(port=8090, headless=True, kill=True)


def test_gui_kill_releases_owned_port() -> None:
    """Terminate a current-user listener holding the selected GUI port.

    :return: None.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as available:
        available.bind(('127.0.0.1', 0))
        port = available.getsockname()[1]
    command = [sys.executable, '-m', 'http.server', str(port),
               '--bind', '127.0.0.1']
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
    try:
        deadline = threading.Event()
        for _ in range(100):
            try:
                with socket.create_connection(('127.0.0.1', port), 0.1):
                    break
            except OSError:
                deadline.wait(0.05)
        else:
            pytest.fail('Listener did not start')
        assert gui._free_port(port, timeout=3)
        process.wait(timeout=5)
        assert process.returncode is not None
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)


@pytest.mark.parametrize('port', ['-1', '65536', 'bad'])
def test_cli_rejects_bad_port(port: str, capsys: Any) -> None:
    """Reject invalid ports before attempting to bind a server.

    :param port: Invalid command-line port.
    :param capsys: Pytest output capture.
    :return: None.
    """
    with pytest.raises(SystemExit) as error:
        cli.main(['gui', '--headless', '--port', port])
    assert error.value.code == 2
    assert capsys.readouterr().err

def test_file_steps_follow_run_list_progress() -> None:
    """The running and failed preprocessing files come from the run steps.

    :return: None.
    """
    steps = [dict(key=name, file=name, status='queued')
             for name in ('a.fits', 'b.fits', 'c.fits')]
    tree = [dict(name='Recipe', status='running', children=[dict(
        name='Process run list', status='running', children=[
            dict(name='ID00001 PP_EVERY b.fits', status='failed',
                 children=[]),
            dict(name='ID00002 PP_EVERY c.fits', status='running',
                 children=[dict(name='Write output products',
                                status='running', children=[])]),
            dict(name='ID00003 PP_EVERY a.fits', status='pending',
                 children=[])])])]
    states = {step['file']: step['status']
              for step in gui._file_step_states(steps, tree)}
    assert states == {'a.fits': 'queued', 'b.fits': 'failed',
                      'c.fits': 'running'}


def test_stop_stage_route(running_server: tuple, inputs: dict,
                          monkeypatch: Any) -> None:
    """Stop the running job of an execution stage only.

    :param running_server: Running loopback server.
    :param inputs: Explicit protected roots and workspace inputs.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    app, port = running_server
    status, headers, created = _post(running_server, '/api/create', inputs)
    assert status == 200
    stopped = []

    class Jobs:
        """Jobs that only the preprocess channel runs."""

        def stop(self, channel: str) -> dict:
            """Stop one channel.

            :param channel: Shared job channel.
            :return: Stop result.
            """
            stopped.append(channel)
            if channel == 'preprocess':
                return dict(success=True, message='stopped')
            return dict(success=False, message='no job running here')

    monkeypatch.setattr(app, 'jobs', Jobs())
    body = dict(inputs, workspace_id=created['workspace_id'])
    status, headers, result = _post(running_server, '/api/stop-stage',
                                    dict(body, stage='preprocess'))
    assert status == 200 and result['success']
    status, headers, result = _post(running_server, '/api/stop-stage',
                                    dict(body, stage='ref_pre_wave'))
    assert status == 400
    status, headers, result = _post(running_server, '/api/stop-stage',
                                    dict(body, stage='raw'))
    assert status == 400
    assert stopped == ['preprocess', 'ref_pre_wave']


def test_recipe_step_plots_and_logs(tmp_path: Path) -> None:
    """A step's plots and logs are those of its recipe during its last run.

    :param tmp_path: Temporary test directory.
    :return: None.
    """
    step = dict(key='BADREF', recipe='apero_badpix', started=100.0,
                finished=200.0)
    run_item = dict(time=150.0, step=dict(path=[
        'Recipe', 'Process run list', 'ID00000 BADREF a.fits +3', 'Write']))
    module = dict(time=160.0, step=dict(path=[
        'Recipe', 'apero.recipes.spirou.apero_badpix_spirou',
        'apero.recipes.spirou.apero_extract_spirou']))
    other = dict(time=150.0, step=dict(path=[
        'Recipe', 'Process run list', 'ID00001 LOCREF b.fits', 'Write']))
    late = dict(time=300.0, step=module['step'])
    assert gui._plot_entry_step(run_item, step, 'SPIROU')
    assert gui._plot_entry_step(module, step, 'SPIROU')
    assert not gui._plot_entry_step(other, step, 'SPIROU')
    assert not gui._plot_entry_step(late, step, 'SPIROU')
    counted = gui._recipe_step_plots([step, dict(step, started=None)],
                                     [run_item, module, other, late],
                                     'SPIROU')
    assert [item['plots'] for item in counted] == [2, 0]
    # logs: the recipe's logs written during the run, newest first
    folder = tmp_path / 'log' / 'processing' / 'group' / 'night'
    folder.mkdir(parents=True)
    names = {'X1_apero_badpix_spirou.log': 120, 'X2_apero_badpix_spirou.log':
             180, 'X3_apero_loc_spirou.log': 150,
             'X4_apero_badpix_spirou.log': 50}
    for name, when in names.items():
        path = folder / name
        path.write_text('log')
        os.utime(path, (when, when))
    logs = runner.step_logs(tmp_path, 'SPIROU', step)
    assert [path.name for path in logs] == ['X2_apero_badpix_spirou.log',
                                            'X1_apero_badpix_spirou.log']
    assert runner.step_logs(tmp_path, 'SPIROU', dict(step, started=None)) == []
