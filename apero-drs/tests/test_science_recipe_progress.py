#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for instrument science recipe progress marks."""

import ast
import importlib
import py_compile
import sys
import types
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from aperocore import drs_lang, progress
from aperocore.drs_lang.tables import default_text
from apero.recipes.nirps_ha import apero_loc_nirps_ha
from apero.recipes.nirps_ha import apero_mk_model_nirps_ha
from apero.recipes.nirps_he import apero_loc_nirps_he
from apero.recipes.nirps_he import apero_mk_model_nirps_he
from apero.recipes.spirou import apero_mk_model_spirou
from apero.tools.module.processing import drs_queue_progress_plan
import test_loc_spirou_progress as loc_test


RECIPE_ROOT = Path(__file__).resolve().parents[1] / 'apero' / 'recipes'
INSTRUMENTS = ('spirou', 'nirps_ha', 'nirps_he')


@pytest.mark.parametrize('instrument', INSTRUMENTS)
def test_recipe_marks_are_guarded(spirou_params: Any, instrument: str,
                                  tmp_path: Path) -> None:
    """Compile each recipe and verify its marks are guarded in its body.

    :param spirou_params: Profile-free parameters supplied by apero.dev.
    :param instrument: Instrument recipe directory.
    :param tmp_path: Temporary bytecode directory.
    :return: None.
    """
    assert spirou_params is not None
    sources = sorted((RECIPE_ROOT / instrument).glob('*.py'))
    assert len(sources) == 24
    for source in sources:
        tree = ast.parse(source.read_text())
        mains = [node for node in tree.body
                 if isinstance(node, ast.FunctionDef)
                 and node.name == '__main__']
        assert len(mains) == 1, source
        parents = {child: node for node in ast.walk(mains[0])
                   for child in ast.iter_child_nodes(node)}
        marks = [node for node in ast.walk(mains[0])
                 if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute)
                 and isinstance(node.func.value, ast.Name)
                 and node.func.value.id == 'progress'
                 and node.func.attr == 'mark']
        assert marks, source
        for mark in marks:
            statement = parents[mark]
            guard = parents[statement]
            assert isinstance(guard, ast.If), source
            assert ast.unparse(guard.test) == 'progress.active()', source
            assert statement in guard.body, source
        output = tmp_path / (source.stem + '.pyc')
        py_compile.compile(str(source), cfile=str(output), doraise=True)


@pytest.mark.parametrize('language', ['ENG', 'FR', 'ES'])
def test_shared_progress_translations(spirou_params: Any, language: str,
                                      tmp_path: Path) -> None:
    """Resolve all shared labels and their arguments in each language.

    :param spirou_params: Profile-free parameters supplied by apero.dev.
    :param language: Language code to check.
    :param tmp_path: Temporary bytecode directory.
    :return: None.
    """
    assert spirou_params is not None
    for number in range(901, 933):
        key = '40-000-{0:05d}'.format(number)
        item = default_text.langlist.language_dict[key]
        assert item.value[language]
        assert item.comment
        message = str(drs_lang.textentry(key, args=['TEST'],
                                         language=language))
        assert message != key
        assert '{0}' not in message
        if number in (902, 903, 921):
            assert isinstance(item.arguments, list)
            assert len(item.arguments) == 1
            assert 'TEST' in message
        else:
            assert item.arguments == 'None'
    output = tmp_path / 'default_text.pyc'
    py_compile.compile(default_text.__file__, cfile=str(output), doraise=True)
    output = tmp_path / 'test_science_recipe_progress.pyc'
    py_compile.compile(__file__, cfile=str(output), doraise=True)


@pytest.mark.parametrize('module', [apero_loc_nirps_ha, apero_loc_nirps_he])
@pytest.mark.parametrize('recording', [False, True])
def test_nirps_localisation_fiber_progress(
        spirou_params: Any, monkeypatch: pytest.MonkeyPatch,
        module: Any, recording: bool) -> None:
    """Exercise both NIRPS localization bodies with the pilot's mocks.

    :param spirou_params: Profile-free parameters supplied by apero.dev.
    :param monkeypatch: Pytest monkeypatch fixture.
    :param module: Instrument localization recipe module.
    :param recording: Whether a progress writer is installed.
    :return: None.
    """
    monkeypatch.setattr(loc_test, 'loc', module)
    loc_test.test_loc_progress_fiber_groups(spirou_params, monkeypatch,
                                            recording)


@pytest.mark.parametrize('module', [apero_mk_model_spirou,
                                    apero_mk_model_nirps_ha,
                                    apero_mk_model_nirps_he])
@pytest.mark.parametrize('recording', [False, True])
def test_model_progress(spirou_params: Any, monkeypatch: pytest.MonkeyPatch,
                        module: Any, recording: bool) -> None:
    """Keep model outputs unchanged and avoid disabled progress lookups.

    :param spirou_params: Profile-free parameters supplied by apero.dev.
    :param monkeypatch: Pytest monkeypatch fixture.
    :param module: Instrument model recipe module.
    :param recording: Whether a progress writer is installed.
    :return: None.
    """
    assert spirou_params is not None
    params = MagicMock()
    params.__getitem__.side_effect = lambda key: {'FIBER': 'A'}
    recipe = MagicMock()
    database = MagicMock()
    monkeypatch.setattr(module.load_functions, 'load_pconfig', MagicMock())
    monkeypatch.setattr(module.drs_database, 'TelluricDatabase',
                        MagicMock(return_value=database))
    monkeypatch.setattr(module.drs_file, 'get_file_definition', MagicMock())
    monkeypatch.setattr(module.telluric, 'get_trans_files',
                        MagicMock(return_value=['input']))
    monkeypatch.setattr(module.telluric, 'make_trans_cube',
                        MagicMock(return_value=('cube', 'table')))
    monkeypatch.setattr(module.telluric, 'make_trans_model',
                        MagicMock(return_value='model'))
    monkeypatch.setattr(module.telluric, 'mk_model_qc',
                        MagicMock(return_value=('qc', True)))
    monkeypatch.setattr(module.telluric, 'mk_write_model',
                        MagicMock(return_value='output'))
    monkeypatch.setattr(module.telluric, 'mk_model_summary', MagicMock())
    lookup = MagicMock(wraps=module.textentry)
    monkeypatch.setattr(module, 'textentry', lookup)
    events = []
    if recording:
        progress.set_writer(lambda event, **fields: events.append(
            (event, fields)))
    try:
        with progress.step('recipe'):
            result = module.__main__(recipe, params)
    finally:
        progress.set_writer(None)
    assert result['model_file'] == 'output'
    database.add_tellu_file.assert_called_once_with('output')
    if not recording:
        lookup.assert_not_called()
        assert not events
        return
    labels = [fields['path'][-1] for event, fields in events
              if event == 'step_start' and len(fields['path']) == 2]
    assert labels == ['Prepare recipe inputs', 'Calculate model',
                      'Check quality', 'Write output products',
                      'Construct summary']
    source, declarations = drs_queue_progress_plan.recipe_declarations(
        Path(module.__file__).stem, str(RECIPE_ROOT.parent))
    linked = [fields for event, fields in events
              if event == 'step_start' and fields.get('func')]
    assert linked
    for fields in linked:
        assert drs_queue_progress_plan.event_function(
            fields, source, declarations) == fields['func']


@pytest.mark.parametrize('instrument', INSTRUMENTS)
def test_audited_recipe_boundaries(instrument: str) -> None:
    """Check that audited work follows its intended progress boundary.

    :param instrument: Instrument recipe directory.
    :return: None.
    """
    checks = dict()
    checks['wave_ref'] = [('wave.calc_wave_lines', '40-000-00910'),
                          ('wave.calc_wave_sol', '40-000-00910')]
    checks['wave_night'] = checks['wave_ref']
    checks['flat'] = [('flat_blaze.make_blaze', '40-000-00929'),
                      ('flat_blaze.flat_blaze_write', '40-000-00905')]
    checks['leak_ref'] = [('leak.correct_ref_dark_fp', '40-000-00930')]
    checks['fit_tellu'] = [
        ('telluric.fit_tellu_write_corrected', '40-000-00905')]
    checks['preprocess'] = [('outfile.write_multi', '40-000-00905')]
    for recipe, targets in checks.items():
        source = RECIPE_ROOT / instrument
        source /= 'apero_{0}_{1}.py'.format(recipe, instrument)
        tree = ast.parse(source.read_text())
        main = next(node for node in tree.body
                    if isinstance(node, ast.FunctionDef)
                    and node.name == '__main__')
        calls = [node for node in ast.walk(main) if isinstance(node, ast.Call)]
        marks = []
        for call in calls:
            if ast.unparse(call.func) != 'progress.mark':
                continue
            entries = [node for node in ast.walk(call)
                       if isinstance(node, ast.Constant)
                       and isinstance(node.value, str)
                       and node.value.startswith('40-')]
            marks.append((call.lineno, entries[0].value))
        for target, label in targets:
            matches = [call for call in calls
                       if ast.unparse(call.func) == target]
            assert matches, (source, target)
            for call in matches:
                previous = [mark for mark in marks if mark[0] < call.lineno]
                assert max(previous)[1] == label, (source, target, call.lineno)


@pytest.mark.parametrize('instrument', INSTRUMENTS)
def test_ccf_reference_mark_requires_fp(instrument: str) -> None:
    """Only start the reference CCF step inside the FP branch.

    :param instrument: Instrument recipe directory.
    :return: None.
    """
    source = RECIPE_ROOT / instrument / 'apero_ccf_{0}.py'.format(instrument)
    tree = ast.parse(source.read_text())
    parents = {child: node for node in ast.walk(tree)
               for child in ast.iter_child_nodes(node)}
    marks = [node for node in ast.walk(tree)
             if isinstance(node, ast.Call)
             and ast.unparse(node.func) == 'progress.mark'
             and any(key in ast.unparse(node) for key in
                 ['40-000-00931', '40-000-00932'])]
    assert len(marks) == 2
    reference = max(marks, key=lambda node: node.lineno)
    current = reference
    while current in parents and not isinstance(current, ast.If):
        current = parents[current]
    branch = parents[current]
    assert isinstance(branch, ast.If)
    assert ast.unparse(branch.test) == 'has_fp'
    assert current in branch.body


@pytest.mark.parametrize('instrument', INSTRUMENTS)
@pytest.mark.parametrize('kind', ['compute', 'compile'])
@pytest.mark.parametrize('recording', [False, True])
@pytest.mark.parametrize('data_type,failure', [
    ('FP', None), ('FP', 0), ('SCIENCE', None),
    ('SCIENCE', 0), ('SCIENCE', 1), ('SCIENCE', 'both')])
def test_lbl_attempt_status_and_qc(
        spirou_params: Any, monkeypatch: pytest.MonkeyPatch, instrument: str,
        kind: str, recording: bool, data_type: str, failure: Any) -> None:
    """Record caught LBL errors as failed and mark QC on every path.

    :param spirou_params: Profile-free parameters supplied by apero.dev.
    :param monkeypatch: Pytest monkeypatch fixture.
    :param instrument: Instrument recipe directory.
    :param kind: LBL recipe kind.
    :param recording: Whether progress recording is enabled.
    :param data_type: Science or calibration data.
    :param failure: Attempt index to fail, or None.
    :return: None.
    """
    assert spirou_params is not None
    name = 'apero.recipes.{0}.apero_lbl_{1}_{0}'.format(instrument, kind)
    module = importlib.import_module(name)
    lbl = types.ModuleType('lbl')
    recipes = types.ModuleType('lbl.recipes')
    worker = MagicMock()
    attempts = []

    def run_attempt(**kwargs: Any) -> dict:
        """Return a minimal LBL result or fail the chosen attempt."""
        index = len(attempts)
        attempts.append(kwargs)
        if index == failure or failure == 'both':
            raise ValueError('attempt failed')
        return dict(science_files=[], lblrv_files=[], logmsg=[])

    worker.main.side_effect = run_attempt
    setattr(recipes, 'lbl_' + kind, worker)
    lbl.recipes = recipes
    monkeypatch.setitem(sys.modules, 'lbl', lbl)
    monkeypatch.setitem(sys.modules, 'lbl.recipes', recipes)
    monkeypatch.setattr(sys, 'argv', list(sys.argv))
    monkeypatch.setattr(module, 'WLOG', MagicMock())
    monkeypatch.setattr(module, 'AperoCodedException',
                        lambda params, *args, **kwargs: RuntimeError(
                            kwargs.get('message')))
    monkeypatch.setattr(module.gen_lbl, 'do_skip', MagicMock())
    monkeypatch.setattr(module.gen_lbl, 'dtemp', MagicMock())
    monkeypatch.setattr(module.gen_lbl, 'find_friend', MagicMock(
        return_value='friend'))
    monkeypatch.setattr(module.gen_lbl, 'add_log', MagicMock())
    qc_paths = []

    def check_qc(params: Any) -> tuple:
        """Capture the active step during QC."""
        qc_paths.append(progress.current_path())
        return [], True

    monkeypatch.setattr(module.gen_lbl, 'lbl_compile_qc', check_qc)
    objname = 'FP' if data_type == 'FP' else 'target'
    params = {'INPUTS': dict(PROGRAM=None, OBJNAME=objname, ITERATION=1,
                             TOTAL=1),
              'OBS.INSTRUMENT': instrument, 'PATH.LBL': '/tmp',
              'OBJ.LBL.SPECIFIC_DTYPES': ['FP']}
    recipe = MagicMock()
    recipe.outputs = dict()
    events = []
    if recording:
        progress.set_writer(lambda event, **fields: events.append(
            (event, fields)))
    try:
        with progress.step('recipe'):
            early_error = data_type == 'FP' and failure == 0
            raises = failure == 'both' or (early_error and kind == 'compute')
            if raises:
                with pytest.raises(RuntimeError):
                    module.__main__(recipe, params)
            else:
                module.__main__(recipe, params)
    finally:
        progress.set_writer(None)
    if not recording:
        assert qc_paths == [[]]
        assert not events
        return
    assert qc_paths == [['recipe', 'Check quality']]
    ends = [fields for event, fields in events
            if event == 'step_end' and fields['path'][-1].startswith('Run LBL')]
    expected_count = 1 if data_type == 'FP' else 2
    assert len(ends) == expected_count
    for index, end in enumerate(ends):
        failed = index == failure or failure == 'both'
        assert end['status'] == ('failed' if failed else 'complete')
        if failed:
            assert 'attempt failed' in end['error']