#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the source-only file definition inventory."""

import ast
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Set

import pytest

from apero import __version__, __date__, __authors__
from apero.tools.module.new_install import file_inventory

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_files'
ROOT = Path(__file__).resolve().parents[2]
LEGACY = ROOT.parent / 'apero-drs-spirou-07XXX'

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def _keyword(record: dict, name: str) -> str:
    """Retrieve one preserved keyword expression.

    :param record: Constructor or association record.
    :param name: Keyword argument name.
    :return: Original expression text.
    """
    return next(item['value'] for item in record['keywords']
                if item['name'] == name)


def _source_path(instrument: str, legacy: bool) -> Path:
    """Locate a current or legacy instrument source without importing it.

    :param instrument: Instrument directory name.
    :param legacy: Whether to use the adjacent legacy checkout.
    :return: Path to the file definitions source.
    """
    if legacy:
        return (LEGACY / 'apero' / 'core' / 'instruments' / instrument
                / 'file_definitions.py')
    return (ROOT / 'apero-drs' / 'apero' / 'instruments' / instrument
            / 'file_definitions.py')


def test_synthetic_source(spirou_params: Any) -> None:
    """Keep filters and all uncertain operations as unevaluated source.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = (
        'custom = drs_file.DrsFitsFile\n'
        "filters = dict(KW_RAW_DPRTYPE='FLAT')\n"
        "raw = custom('RAW', hkeys=filters, fiber=FIBER, *extra, **opts)\n"
        'raw_files = []\n'
        'raw_files.append(raw)\n'
        'if enabled:\n'
        '    raw.addset(other)\n'
        'else:\n'
        '    raw.addset(alternative)\n'
        "mystery = strange_factory('CAL')\n"
        'preprocess_files.extend(dynamic_files)\n'
        "selected = [custom('NESTED')]\n"
        'enabled and raw.addset(last)\n'
        'raw_files = [*other_files]\n'
        'filters = {**more_filters}\n')
    result = file_inventory.inventory_files(source)
    json.dumps(result)
    raw = result['constructions'][0]
    assert raw['line'] == 3
    assert raw['variable'] == 'raw'
    assert raw['constructor'] == 'custom'
    assert raw['positional'] == ["'RAW'", '*extra']
    assert _keyword(raw, 'hkeys') == 'filters'
    assert _keyword(raw, 'fiber') == 'FIBER'
    assert raw['origin'] == raw['requirement'] == 'unknown'
    filters = next(item for item in result['bindings']
                   if item['targets'] == ['filters'])
    assert filters['value'] == "dict(KW_RAW_DPRTYPE='FLAT')"
    associations = result['associations']
    assert [item['line'] for item in associations] == [5, 7, 9, 11, 13]
    assert associations[1]['conditions'] == ['if enabled']
    assert associations[2]['conditions'] == ['else of if enabled']
    reasons = [item['reason'] for item in result['unresolved']]
    assert 'conditional or nested association' in reasons
    assert 'unclassified assigned call' in reasons
    assert 'dynamic positional expansion' in reasons
    assert 'dynamic keyword expansion' in reasons
    assert 'dynamic association operation' in reasons
    assert 'constructor outside direct assignment' in reasons
    assert 'dynamic mapping expansion' in reasons
    assert associations[-1]['conditions'][0].startswith('short-circuit ')


def test_imported_alias_and_nested_context(spirou_params: Any) -> None:
    """Identify imported constructor aliases and nested conditional calls.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = (
        'from module import DrsFitsFile as Fits\n'
        "result = Fits('DATA', fileset=GROUP)\n"
        'if raw.addset(condition):\n'
        '    pass\n'
        'def later():\n'
        '    raw_files.append(result)\n')
    result = file_inventory.inventory_files(source)
    assert result['constructions'][0]['constructor'] == 'Fits'
    assert _keyword(result['constructions'][0], 'fileset') == 'GROUP'
    assert result['associations'][0]['line'] == 3
    assert result['associations'][1]['conditions'] == ['function later']
    reasons = [item['reason'] for item in result['unresolved']]
    assert reasons.count('conditional or nested association') == 2


def test_shared_visitor_paths(spirou_params: Any) -> None:
    """Retain matching contexts for synchronous and asynchronous nodes.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = (
        'def sync():\n'
        '    for item in items:\n'
        '        raw.addset(item)\n'
        '    with manager:\n'
        '        raw.addset(first)\n'
        '    try:\n'
        '        raw.addset(second)\n'
        '    except Error:\n'
        '        pass\n'
        'async def async_func():\n'
        '    async for item in items:\n'
        '        raw.addset(item)\n'
        '    async with manager:\n'
        '        raw.addset(first)\n'
        '    try:\n'
        '        raw.addset(second)\n'
        '    except* Error:\n'
        '        pass\n')
    result = file_inventory.inventory_files(source)
    contexts = [item['conditions'][1:] for item in result['associations']]
    assert contexts[:3] == contexts[3:]
    visitor = file_inventory._Inventory('', ast.parse(''))
    assert visitor.text(ast.AST()) == ''
    assert visitor.text(ast.Name(id='name', ctx=ast.Load())) == ''
    partial = ast.Name(id='name', ctx=ast.Load(), lineno=1, col_offset=0)
    assert visitor.text(partial) == ''


def test_structural_calls_and_unknown_factories(spirou_params: Any) -> None:
    """Keep trusted bindings explicit and report dynamic calls only once.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = (
        'from apero.core import drs_out_file as out\n'
        'output = out.BlankOutFile(option=unknown())\n'
        "filters = dict(key='value', nested=malicious())\n"
        'bad = dict(dynamic)\n'
        'expanded = dict(**options)\n'
        'starred = dict(*values)\n'
        'unknown_output = out.Whatever()\n'
        'other = factory()\n'
        'registry[unknown_key()] = other_factory()\n')
    result = file_inventory.inventory_files(source)
    unresolved = result['unresolved']
    unresolved_sources = [item['source'] for item in unresolved]
    assert 'out.BlankOutFile(option=unknown())' not in unresolved_sources
    assert "dict(key='value', nested=malicious())" not in unresolved_sources
    for expression in ('unknown()', 'malicious()', 'dict(dynamic)',
                       'dict(**options)', 'dict(*values)', 'out.Whatever()',
                       'factory()', 'unknown_key()', 'other_factory()'):
        assert unresolved_sources.count(expression) == 1
    reasons = [item['reason'] for item in unresolved]
    assert 'dynamic positional expansion' in reasons
    assert 'dynamic keyword expansion' in reasons
    output = next(item for item in result['bindings']
                  if item['targets'] == ['output'])
    assert output['line'] == 2
    assert output['value'] == 'out.BlankOutFile(option=unknown())'


def test_shadowed_structural_names(spirou_params: Any) -> None:
    """Do not trust shadowed builtins or modified imported output modules.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = (
        'from apero.core import drs_out_file as out\n'
        'out.BlankOutFile = factory\n'
        'output = out.BlankOutFile()\n'
        'dict = factory\n'
        'filters = dict(key=1)\n')
    result = file_inventory.inventory_files(source)
    unresolved = [item['source'] for item in result['unresolved']]
    assert 'out.BlankOutFile()' in unresolved
    assert 'dict(key=1)' in unresolved
    assert 'out.BlankOutFile = factory' in unresolved
    source = 'import unrelated as out\noutput = out.BlankOutFile()\n'
    result = file_inventory.inventory_files(source)
    unresolved = [item['source'] for item in result['unresolved']]
    assert 'out.BlankOutFile()' in unresolved


def test_conditional_and_rebound_output_classes(spirou_params: Any) -> None:
    """Retain conditional bindings and distrust indirect module mutation.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = (
        'early = out.BlankOutFile()\n'
        'from apero.core import drs_out_file as out\n'
        'if enabled:\n'
        '    output = out.BlankOutFile()\n'
        '    filters = dict(key=1)\n')
    result = file_inventory.inventory_files(source)
    assert result['unresolved'][0]['source'] == 'out.BlankOutFile()'
    assert result['unresolved'][1]['reason'] == 'conditional output binding'
    assert result['unresolved'][2]['reason'] == (
        'conditional dictionary construction')
    source += 'out.BlankOutFile.property = value\n'
    result = file_inventory.inventory_files(source)
    calls = [item for item in result['unresolved']
             if item['source'] == 'out.BlankOutFile()']
    assert len(calls) == 2


@pytest.mark.parametrize('instrument,legacy', [
    ('spirou', False), ('nirps_ha', False), ('nirps_he', False),
    ('spip', True), ('ilocater', True)])
def test_instrument_sources(instrument: str, legacy: bool,
                            spirou_params: Any) -> None:
    """Compare all explicit calls with an independent syntax-tree count.

    :param instrument: Instrument directory name.
    :param legacy: Whether to use the adjacent legacy checkout.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    path = _source_path(instrument, legacy)
    if legacy and not LEGACY.exists():
        pytest.skip('External v0.7 checkout is absent')
    source = path.read_text(encoding='utf-8')
    result = file_inventory.inventory_files(source)
    tree = ast.parse(source)
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    # Require each call itself or its direct assignment to be recorded.
    parents = {child: parent for parent in ast.walk(tree)
               for child in ast.iter_child_nodes(parent)}
    call_records = {(item['line'], item['source'])
                    for category in ('associations', 'bindings', 'unresolved')
                    for item in result[category]}
    constructions = {(item['line'], item['source'])
                     for item in result['constructions']}
    bindings = {(item['line'], item['source'])
                for item in result['bindings']}
    for call in calls:
        location = (call.lineno, ast.get_source_segment(source, call))
        parent = parents.get(call)
        direct = isinstance(parent, ast.Assign) and parent.value is call
        assigned = False
        if direct and isinstance(parent, ast.Assign):
            position = (parent.lineno, ast.get_source_segment(source, parent))
            dictionary = (isinstance(call.func, ast.Name)
                          and call.func.id == 'dict')
            output = False
            if isinstance(call.func, ast.Attribute):
                output = call.func.attr in file_inventory.OUTPUT_CLASSES
            assigned = position in constructions
            assigned = assigned or (position in bindings
                                    and (dictionary or output))
        assert location in call_records or assigned, location
    aliases: Set[str] = set(file_inventory.FILE_ALIASES
                            + file_inventory.FILE_CLASSES)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not isinstance(node.value, ast.Attribute):
            continue
        if node.value.attr not in file_inventory.FILE_CLASSES:
            continue
        aliases.update(target.id for target in node.targets
                       if isinstance(target, ast.Name))
    constructors = [node for node in ast.walk(tree)
                    if isinstance(node, ast.Assign)
                    and isinstance(node.value, ast.Call)
                    and isinstance(node.value.func, ast.Name)
                    and node.value.func.id in aliases]
    assert sorted(node.lineno for node in constructors) == [
        item['line'] for item in result['constructions']]
    for node in constructors:
        assert isinstance(node.value, ast.Call)
        record = next(item for item in result['constructions']
                      if item['line'] == node.lineno)
        assert record['source'] == ast.get_source_segment(source, node)
        assert record['positional'] == [
            ast.get_source_segment(source, arg) for arg in node.value.args]
        assert record['keywords'] == [
            dict(name=keyword.arg,
                  value=ast.get_source_segment(source, keyword.value),
                  source=ast.get_source_segment(source, keyword))
            for keyword in node.value.keywords]
    expected = [node.lineno for node in calls
                if isinstance(node.func, ast.Attribute)
                and node.func.attr == 'addset']
    observed = [item['line'] for item in result['associations']
                if item['operation'] == 'addset']
    assert sorted(expected) == observed
    for operation in ('append', 'extend'):
        expected = [node.lineno for node in calls
                    if isinstance(node.func, ast.Attribute)
                    and node.func.attr == operation]
        observed = [item['line'] for item in result['associations']
                    if item['operation'] == operation]
        assert sorted(expected) == observed
    for call in calls:
        if not isinstance(call.func, ast.Attribute):
            continue
        if call.func.attr not in ('addset', 'append', 'extend'):
            continue
        matches = [item for item in result['associations']
                   if item['line'] == call.lineno
                   and item['source'] == ast.get_source_segment(source, call)]
        assert matches
        assert matches[0]['owner'] == ast.get_source_segment(
            source, call.func.value)
        assert matches[0]['positional'] == [
            ast.get_source_segment(source, arg) for arg in call.args]
    assert result['constructions']
    assert all(item['origin'] == 'unknown' and
               item['requirement'] == 'unknown'
               for item in result['constructions'])
    assert [item['line'] for item in result['constructions']] == sorted(
        item['line'] for item in result['constructions'])
    json.dumps(result)


def test_raw_selectors(spirou_params: Any) -> None:
    """Compare preserved raw selector expressions across instruments.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    selectors = dict()
    for instrument, legacy in [('spirou', False), ('ilocater', True),
                               ('nirps_ha', False), ('nirps_he', False)]:
        if legacy and not LEGACY.exists():
            pytest.skip('External v0.7 checkout is absent')
        path = _source_path(instrument, legacy)
        source = path.read_text(encoding='utf-8')
        result = file_inventory.inventory_files(source)
        record = next(item for item in result['constructions']
                      if item['variable'] == 'raw_dark_flat')
        selectors[instrument] = _keyword(record, 'hkeys')
        links = [item for item in result['associations']
                 if item['owner'] == 'raw_file'
                 and item['positional'] == ['raw_dark_flat']]
        assert links
    assert selectors['spirou'] != selectors['ilocater']
    assert 'KW_CCAS' in selectors['spirou']
    assert 'KW_RAW_DPRTYPE' in selectors['ilocater']
    for instrument in ('nirps_ha', 'nirps_he'):
        assert 'KW_RAW_DPRTYPE' in selectors[instrument]
        assert 'KW_RAW_DPRCATG' in selectors[instrument]
        assert 'KW_INST_MODE' in selectors[instrument]


def test_import_without_profile(tmp_path: Path, spirou_params: Any) -> None:
    """Import the inventory without a profile or filesystem writes.

    :param tmp_path: Isolated subprocess working directory.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    environment = dict(os.environ)
    environment.pop('DRS_UCONFIG', None)
    environment['PYTHONPATH'] = os.pathsep.join(
        [str(ROOT / 'apero-core'), str(ROOT / 'apero-drs')])
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    paths = [_source_path(name, False)
             for name in ('spirou', 'nirps_ha', 'nirps_he')]
    if LEGACY.exists():
        paths.extend(_source_path(name, True) for name in ('spip', 'ilocater'))
    statement = (
        'import os, pathlib, sys\n'
        'assert "DRS_UCONFIG" not in os.environ\n'
        'from apero.tools.module.new_install import file_inventory\n'
        'for path in sys.argv[1:]:\n'
        '    source = pathlib.Path(path).read_text(encoding="utf-8")\n'
        '    assert file_inventory.inventory_files(source)["constructions"]\n')
    command = [sys.executable, '-c', statement] + [str(path) for path in paths]
    result = subprocess.run(command, cwd=tmp_path,
                            env=environment, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================