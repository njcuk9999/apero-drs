#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for static calibration sequence occurrence extraction."""

import json
import os
import os
import subprocess
import sys
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

from apero.base import base
from apero.tools.module.new_install import inventory

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_inventory'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ROOT.parent / 'apero-drs-spirou-07XXX'
DECLARATIONS = ("ref_seq = drs_recipe.DrsRunSequence('ref_seq', inst)\n"
                "calib_seq = drs_recipe.DrsRunSequence('calib_seq', inst)\n")

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def test_onboarding_import_needs_no_profile(tmp_path: Path,
                                            spirou_params: Any) -> None:
    """Import inventory and workspace without an APERO profile or writes.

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
    statement = ('from apero.tools.module.new_install import inventory, '
                 'workspace')
    result = subprocess.run([sys.executable, '-c', statement], cwd=tmp_path,
                            env=environment, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('instrument', ['spirou', 'nirps_ha', 'nirps_he'])
def test_current_sequences(instrument: str, spirou_params: Any) -> None:
    """Extract both sequences from each current instrument source.

    :param instrument: Current instrument directory name.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    path = ROOT / 'apero-drs' / 'apero' / 'instruments' / instrument
    path = path / 'recipe_definitions.py'
    result = inventory.inventory_sequences(path.read_text(encoding='utf-8'))
    pre_wave = {'apero_dark_ref', 'apero_badpix', 'apero_loc',
                'apero_shape_ref', 'apero_shape', 'apero_flat'}
    post_wave = {'apero_wave_ref', 'apero_wave_night'}
    for name in ('ref_seq', 'calib_seq'):
        entries = result[name]
        assert entries
        recipes = [entry['recipe'] for entry in entries]
        wave = 'apero_wave_ref' if name == 'ref_seq' else 'apero_wave_night'
        assert recipes.count(wave) == 1
        ordinals = [entry['ordinal'] for entry in entries]
        assert ordinals == list(range(len(entries)))
        assert all(entry['sequence'] == name for entry in entries)
        assert all(entry['line'] > 0 for entry in entries)
        for entry in entries:
            recipe = entry['recipe']
            if recipe in pre_wave:
                expected = dict(phase='pre_wave', optional=False)
            elif recipe in post_wave:
                expected = dict(phase='post_wave', optional=False)
            elif recipe == 'apero_leak_ref':
                expected = dict(phase='pre_wave', optional=True)
            else:
                assert instrument == 'spirou'
                assert recipe == 'apero_thermal'
                thermal_name = entry['keywords']['name']
                if thermal_name in ("'THERM_REFI'", "'THERM_I'"):
                    expected = dict(phase='pre_wave', optional=True)
                else:
                    assert thermal_name in ("'THERM_REFT'", "'THERM_T'")
                    expected = dict(phase='post_wave', optional=True)
            assert entry['onboarding'] == expected
            assert entry['phase'] == expected['phase']
        if name == 'ref_seq':
            leak = [entry for entry in entries
                    if entry['recipe'] == 'apero_leak_ref']
            assert len(leak) == 1
            assert leak[0]['ordinal'] < recipes.index(wave)
    if instrument == 'spirou':
        for name, wave in [('ref_seq', 'apero_wave_ref'),
                           ('calib_seq', 'apero_wave_night')]:
            recipes = [entry['recipe'] for entry in result[name]]
            thermal = [index for index, recipe in enumerate(recipes)
                       if recipe == 'apero_thermal']
            assert len(thermal) == 2
            assert thermal[0] < recipes.index(wave) < thermal[1]
            internal = "'THERM_REFI'" if name == 'ref_seq' else "'THERM_I'"
            telescope = "'THERM_REFT'" if name == 'ref_seq' else "'THERM_T'"
            assert result[name][thermal[0]]['keywords']['name'] == internal
            assert result[name][thermal[1]]['keywords']['name'] == telescope


@pytest.mark.parametrize('instrument', ['spip', 'ilocater'])
def test_legacy_split_localisation(instrument: str,
                                   spirou_params: Any) -> None:
    """Keep both localisation occurrences in each legacy sequence.

    :param instrument: Legacy instrument directory name.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    path = LEGACY / 'apero' / 'core' / 'instruments' / instrument
    path = path / 'recipe_definitions.py'
    if not LEGACY.exists():
        pytest.skip('External v0.7 checkout is absent')
    result = inventory.inventory_sequences(path.read_text(encoding='utf-8'))
    for name in ('ref_seq', 'calib_seq'):
        assert all(entry['phase'] is None for entry in result[name])
        assert all(entry['onboarding'] is None for entry in result[name])
        loc = [entry for entry in result[name]
               if entry['recipe'] == 'apero_loc']
        assert len(loc) == 2
        assert loc[0]['ordinal'] < loc[1]['ordinal']
        assert all(entry['phase'] is None for entry in loc)
        assert loc[0]['keywords']['files'] == '[files.pp_dark_flat]'
        assert loc[1]['keywords']['files'] == '[files.pp_flat_dark]'


def test_preserves_expression_text(spirou_params: Any) -> None:
    """Keep quoted literals, symbolic names, and nested dict text distinct.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = DECLARATIONS + (
        'ref_seq.add("recipe", other, name=\'literal\', files=files.raw, '
        'rkwargs=dict(option=values.item))\n'
        'ref_seq.add(recipe, name=LABEL)\n')
    entries = inventory.inventory_sequences(source)['ref_seq']
    assert entries[0] == dict(sequence='ref_seq', ordinal=0, recipe='"recipe"',
                              line=3, positional=['"recipe"', 'other'],
                              keywords=dict(name="'literal'", files='files.raw',
                                            rkwargs='dict(option=values.item)'),
                              phase=None, onboarding=None)
    assert entries[1]['recipe'] == 'recipe'
    assert entries[1]['keywords']['name'] == 'LABEL'


def test_explicit_onboarding_metadata(spirou_params: Any) -> None:
    """Preserve literal annotations and keep occurrence data independent.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = DECLARATIONS + (
        "ref_seq.add(recipe, onboarding={'phase': 'pre_wave', "
        "'optional': False})\n"
        "ref_seq.add(recipe, onboarding=dict(phase='post_wave', "
        'optional=True))\n'
        "ref_seq.add(recipe, onboarding=dict(phase='post_wave', "
        'optional=True))\n')
    entries = inventory.inventory_sequences(source)['ref_seq']
    assert entries[0]['onboarding'] == dict(phase='pre_wave', optional=False)
    assert entries[1]['onboarding'] == dict(phase='post_wave', optional=True)
    assert entries[0]['phase'] == 'pre_wave'
    assert entries[1]['phase'] == 'post_wave'
    assert entries[0]['keywords']['onboarding'] == (
        "{'phase': 'pre_wave', 'optional': False}")
    assert entries[1]['keywords']['onboarding'] == (
        "dict(phase='post_wave', optional=True)")
    entries[1]['onboarding']['optional'] = False
    entries[1]['keywords']['onboarding'] = 'changed'
    assert entries[2]['onboarding'] == dict(phase='post_wave', optional=True)
    assert entries[2]['keywords']['onboarding'] != 'changed'
    again = inventory.inventory_sequences(source)['ref_seq']
    assert again[1]['onboarding'] == dict(phase='post_wave', optional=True)


def test_onboarding_prerequisites_and_exclusion(spirou_params: Any) -> None:
    """Distinguish unknown prerequisites from declared, independent lists.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = DECLARATIONS + (
        'ref_seq.add(recipe)\n'
        'ref_seq.add(recipe, onboarding=None)\n'
        "ref_seq.add(recipe, onboarding=dict(phase='excluded', "
        'optional=False))\n'
        "ref_seq.add(recipe, onboarding=dict(phase='pre_wave', "
        'optional=True, prerequisites=[]))\n'
        "ref_seq.add(recipe, onboarding={'phase': 'post_wave', "
        "'optional': False, 'prerequisites': ['first', 'second']})\n"
        "ref_seq.add(recipe, onboarding=dict(phase='post_wave', "
        "optional=True, prerequisites=['first', 'second']))\n"
        "ref_seq.add(recipe, onboarding=dict(phase='excluded', "
        "optional=True, prerequisites=['first']))\n")
    entries = inventory.inventory_sequences(source)['ref_seq']
    assert entries[0]['onboarding'] is None
    assert entries[1]['onboarding'] is None
    assert entries[0]['phase'] is None
    assert entries[1]['phase'] is None
    assert 'onboarding' not in entries[0]['keywords']
    assert entries[1]['keywords']['onboarding'] == 'None'
    assert entries[2]['onboarding'] == dict(phase='excluded', optional=False)
    assert entries[2]['phase'] == 'excluded'
    assert 'prerequisites' not in entries[2]['onboarding']
    assert entries[3]['onboarding'] == dict(phase='pre_wave', optional=True,
                                             prerequisites=[])
    assert entries[4]['onboarding'] == dict(
        phase='post_wave', optional=False, prerequisites=['first', 'second'])
    assert entries[5]['onboarding'] == dict(
        phase='post_wave', optional=True, prerequisites=['first', 'second'])
    assert entries[6]['onboarding'] == dict(
        phase='excluded', optional=True, prerequisites=['first'])
    assert entries[6]['phase'] == 'excluded'
    entries[4]['onboarding']['prerequisites'].append('changed')
    assert entries[5]['onboarding']['prerequisites'] == ['first', 'second']
    again = inventory.inventory_sequences(source)['ref_seq']
    assert again[4]['onboarding']['prerequisites'] == ['first', 'second']


@pytest.mark.parametrize('metadata', [
    "dict(phase='unknown', optional=False)",
    "dict(phase=None, optional=False)",
    "dict(phase='pre_wave', optional=1)",
    "dict(phase='pre_wave')",
    'dict(optional=False)',
    "dict(phase='pre_wave', optional=False, extra=True)",
    "dict(phase=PHASE, optional=False)",
    "dict(phase='pre_wave', optional=flag)",
    "dict(phase='pre_wave', optional=make_flag())",
    "dict({'phase': 'pre_wave'}, optional=False)",
    "dict(phase='pre_wave', **options)",
    "{'phase': 'pre_wave', 'optional': False, **options}",
    "{'phase': 'pre_wave', 'phase': 'post_wave', 'optional': False}",
    "{'phase': 'pre_wave', 'optional': False, 'prerequisites': [], "
    "'prerequisites': ['first']}",
    "dict(phase='pre_wave', optional=False, prerequisites=[], "
    "prerequisites=['first'])",
    "dict(phase='pre_wave', optional=False, prerequisites=['first', 'first'])",
    "dict(phase='pre_wave', optional=False, prerequisites=['first', 1])",
    "dict(phase='pre_wave', optional=False, prerequisites=[''])",
    "dict(phase='pre_wave', optional=False, prerequisites=[None])",
    "dict(phase='pre_wave', optional=False, prerequisites=None)",
    "dict(phase='pre_wave', optional=False, prerequisites='first')",
    "dict(phase='pre_wave', optional=False, prerequisites=('first',))",
    "dict(phase='pre_wave', optional=False, prerequisites=names)",
    "dict(phase='pre_wave', optional=False, prerequisites=['first', name])",
    "dict(phase='pre_wave', optional=False, prerequisites=list())",
    "{key: 'pre_wave', 'optional': False}",
    'metadata',
])
def test_rejects_invalid_onboarding(metadata: str,
                                    spirou_params: Any) -> None:
    """Reject unknown, incomplete, duplicate, or dynamic metadata.

    :param metadata: Unsupported onboarding expression.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = DECLARATIONS + f'ref_seq.add(recipe, onboarding={metadata})\n'
    with pytest.raises(ValueError):
        inventory.inventory_sequences(source)


@pytest.mark.parametrize('statement', [
    'ref_seq.add(recipe, **options)',
    'ref_seq.add(recipe, rkwargs=dict(**options))',
    'ref_seq.add(recipe, files=make_files())',
    'ref_seq.add(make_recipe())',
    'ref_seq.add(recipes[0])',
    'ref_seq.add(recipe, *more)',
    'if enabled: ref_seq.add(recipe)',
    'ref_seq.extend(items)',
    'consume(ref_seq)',
    'alias = ref_seq',
    'saved = ref_seq.add',
    'if enabled: ref_seq = other',
    'ref_seq.items = []',
    'ref_seq[0] = other',
    'sequences = [ref_seq]; sequences[0].add(recipe)',
    'sequences = [[ref_seq]]',
    'sequences = [ref_seq]; alias = sequences',
])
def test_rejects_unsupported_constructs(statement: str,
                                        spirou_params: Any) -> None:
    """Fail rather than silently drop or interpret dynamic constructs.

    :param statement: Unsupported source statement.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    with pytest.raises(ValueError):
        inventory.inventory_sequences(DECLARATIONS + statement + '\n')


def test_requires_declarations(spirou_params: Any) -> None:
    """Do not treat unrelated objects with matching names as sequences.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    with pytest.raises(ValueError):
        inventory.inventory_sequences('ref_seq.add(recipe)\n')


def test_rejects_dynamic_sequence_name(spirou_params: Any) -> None:
    """Reject sequence declarations whose names cannot be checked statically.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = DECLARATIONS.replace("'ref_seq'", 'sequence_name')
    with pytest.raises(ValueError):
        inventory.inventory_sequences(source)

def test_registry_expressions_and_groups(spirou_params: Any) -> None:
    """Preserve expressions without evaluating or classifying their values.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = ("cgroup = 'RAW'\n"
              "CDict.add('ONE', factory(x), group=cgroup, value=other())\n"
              "KDict.set('TWO', group='raw', key=units.m / units.s)\n"
              'cgroup = lookup()\n'
              "CDict.set('ONE', group=cgroup, value=VALUE)\n"
              "CDict.set(name='THREE', group=other_group)\n")
    entries = inventory.inventory_registries(source)
    assert [entry['name'] for entry in entries] == [
        'ONE', 'TWO', 'ONE', 'THREE']
    assert entries[0] == dict(kind='CDict', operation='add', name='ONE',
                              line=2, positional=["'ONE'", 'factory(x)'],
                              keywords=dict(group='cgroup', value='other()'),
                              group='RAW', group_expression='cgroup',
                              classification=None, origin=None)
    assert entries[1]['group'] == 'raw'
    assert entries[1]['group_expression'] == "'raw'"
    assert entries[1]['keywords']['key'] == 'units.m / units.s'
    assert entries[2]['group'] is None
    assert entries[3]['group_expression'] == 'other_group'
    assert entries[3]['keywords']['name'] == "'THREE'"
    assert json.loads(json.dumps(entries)) == entries


def test_legacy_registry_expressions(spirou_params: Any) -> None:
    """Preserve legacy copy arguments and explicit object mutations.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = ("VALUE = VALUE.copy(__NAME__, option=setting)\n"
              'VALUE.value = calculate()\n'
              "VALUE.set(key='CARD', group='raw')\n")
    entries = inventory.inventory_registries(source, legacy_kind='KDict')
    assert [entry['name'] for entry in entries] == ['VALUE'] * 3
    assert entries[0]['operation'] == 'copy'
    assert entries[0]['copy_source'] == 'VALUE'
    assert entries[0]['positional'] == ['__NAME__']
    assert entries[0]['keywords'] == dict(option='setting')
    assert entries[1]['keywords'] == dict(value='calculate()')
    assert entries[2]['keywords'] == dict(key="'CARD'", group="'raw'")
    assert entries[1]['copy'] == entries[0]
    assert json.loads(json.dumps(entries)) == entries


def test_legacy_direct_and_repeated_overrides(spirou_params: Any) -> None:
    """Keep direct legacy overrides and repeated copies in source order.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = ("KEY.set(key='A')\n"
              'KEY = OTHER.copy(__NAME__)\n'
              "KEY.set(key='B')\n"
              'KEY = KEY.copy(__NAME__)\n'
              "KEY.set(key='C')\n")
    entries = inventory.inventory_registries(source, legacy_kind='KDict')
    assert [entry['operation'] for entry in entries] == [
        'set', 'copy', 'set', 'copy', 'set']
    assert 'copy' not in entries[0]
    assert entries[1]['copy_source'] == 'OTHER'
    assert entries[2]['copy'] == entries[1]
    assert entries[4]['copy'] == entries[3]


def test_registry_parenthesized_expressions(spirou_params: Any) -> None:
    """Retain grouping, comments, and UTF-8 in original argument text.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = ("cgroup = 'RAW'\n"
              "CDict.add(('NAME'), group=(cgroup), value=(\n"
              "    # café\n"
              '    calculate(1)\n'
              '))\n')
    entries = inventory.inventory_registries(source)
    assert entries[0]['positional'] == ["('NAME')"]
    expected = '(\n    # café\n    calculate(1)\n)'
    assert entries[0]['keywords']['value'] == expected
    assert entries[0]['group_expression'] == '(cgroup)'
    assert entries[0]['group'] == 'RAW'


def test_registry_without_profile(spirou_params: Any) -> None:
    """Load the inventory file directly without an APERO profile.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    path = ROOT / 'apero-drs' / 'apero' / 'tools' / 'module'
    path = path / 'new_install' / 'inventory.py'
    script = ('import importlib.util\n'
              'spec = importlib.util.spec_from_file_location('
              f'"inv", {str(path)!r})\n'
              'module = importlib.util.module_from_spec(spec)\n'
              'spec.loader.exec_module(module)\n'
              'result = module.inventory_registries('
              '"CDict.add(\'X\', value=fail())")\n'
              'assert result[0]["keywords"]["value"] == "fail()"\n')
    environment = dict(os.environ)
    environment.pop('DRS_UCONFIG', None)
    subprocess.run([sys.executable, '-c', script], env=environment,
                   check=True, capture_output=True, text=True)


@pytest.mark.parametrize('statement', [
    "CDict.add(name, value=1)",
    "CDict.add('ONE', **options)",
    "CDict.add('ONE', *options)",
    "CDict.add(name=dynamic)",
    "CDict.add('ONE', name='TWO')",
    "alias = CDict; alias.set('ONE', value=1)",
    "CDict = alias; alias.set('ONE', value=1)",
    'from registry import CDict as alias',
    'alias = registry.CDict',
    "saved = CDict.set",
    "if enabled: CDict.set('ONE', value=1)",
    "CDict['ONE'] = 1",
    "CDict.update(items)",
    "if enabled: cgroup = 'RAW'",
    "cgroup += suffix",
    "VALUE = VALUE.copy(__NAME__); alias = VALUE",
    "VALUE = VALUE.copy(__NAME__); VALUE.value.append(1)",
    "VALUE = VALUE.copy(**options)",
    "alias = VALUE; VALUE.set(key='CARD')",
])
def test_registry_rejects_unsupported(statement: str,
                                      spirou_params: Any) -> None:
    """Reject constructs that could hide or change registry operations.

    :param statement: Unsupported source statement.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    with pytest.raises(ValueError):
        inventory.inventory_registries(statement, legacy_kind='CDict')


@pytest.mark.parametrize('instrument', ['spirou', 'nirps_ha', 'nirps_he'])
@pytest.mark.parametrize('filename', ['constants.py', 'keywords.py'])
def test_current_registries(instrument: str, filename: str,
                            spirou_params: Any) -> None:
    """Statically inventory the current instrument registry sources.

    :param instrument: Current instrument directory name.
    :param filename: Registry source filename.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    path = ROOT / 'apero-drs' / 'apero' / 'instruments' / instrument / filename
    entries = inventory.inventory_registries(path.read_text(encoding='utf-8'))
    assert entries
    assert all(entry['operation'] == 'set' for entry in entries)
    assert all(entry['origin'] is None for entry in entries)
    assert json.loads(json.dumps(entries)) == entries


@pytest.mark.parametrize('instrument', ['spip', 'ilocater'])
@pytest.mark.parametrize('kind', ['constants', 'keywords'])
def test_legacy_registries(instrument: str, kind: str,
                           spirou_params: Any) -> None:
    """Statically inventory legacy per-object instrument overrides.

    :param instrument: Legacy instrument directory name.
    :param kind: Legacy constants or keywords source.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    if not LEGACY.exists():
        pytest.skip('External v0.7 checkout is absent')
    path = LEGACY / 'apero' / 'core' / 'instruments' / instrument
    path = path / f'default_{kind}.py'
    registry = 'CDict' if kind == 'constants' else 'KDict'
    entries = inventory.inventory_registries(path.read_text(encoding='utf-8'),
                                             legacy_kind=registry)
    assert entries
    assert all(entry['kind'] == registry for entry in entries)
    assert all(entry['classification'] is None for entry in entries)
    assert json.loads(json.dumps(entries)) == entries


@pytest.mark.parametrize('filename', ['constants.py', 'keywords.py'])
def test_default_registry_definitions(filename: str,
                                      spirou_params: Any) -> None:
    """Scan current shared definitions as well as instrument overrides.

    :param filename: Shared constants or keywords source filename.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    path = ROOT / 'apero-drs' / 'apero' / 'instruments' / 'default' / filename
    source = path.read_text(encoding='utf-8')
    entries = inventory.inventory_registries(source)
    assert entries
    declarations = {(entry['name'], entry.get('group')) for entry in entries
                    if entry['operation'] == 'add'}
    for entry in entries:
        assert entry['operation'] in ('add', 'set')
        if entry['operation'] == 'set':
            assert (entry['name'], entry.get('group')) in declarations
            assert set(entry['keywords']) <= {'onboarding', 'source', 'group'}
    if filename == 'constants.py':
        duplicates = [entry for entry in entries
                      if 'shadows_line' in entry]
        assert any(entry['name'] == 'FILETYPE' and
                   entry['group'] == 'OBJ.TELLU.TEMPLATE'
                   for entry in duplicates)
    assert json.loads(json.dumps(entries)) == entries


def test_constant_names_can_repeat_in_distinct_groups(
        spirou_params: Any) -> None:
    """Use group-qualified names to distinguish constant definitions.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    source = ("cgroup = 'PP'\nCDict.add('REF_FILETYPE', group=cgroup)\n"
              "cgroup = 'CAL.DARK'\n"
              "CDict.add('REF_FILETYPE', group=cgroup)\n")
    entries = inventory.inventory_registries(source)
    assert [entry['group'] for entry in entries] == ['PP', 'CAL.DARK']
    entries = inventory.inventory_registries(
        source + "CDict.add('REF_FILETYPE', group=cgroup)\n")
    assert entries[-1]['shadows_line'] == entries[-2]['line']


def test_current_instrument_differences(spirou_params: Any) -> None:
    """Keep instrument-specific expressions distinct in JSON output.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    root = ROOT / 'apero-drs' / 'apero' / 'instruments'
    output = dict()
    for instrument in ('spirou', 'nirps_ha', 'nirps_he'):
        path = root / instrument / 'constants.py'
        source = path.read_text(encoding='utf-8')
        entries = inventory.inventory_registries(source)
        output[instrument] = {entry['name']: entry['keywords']
                              for entry in entries}
    assert len({json.dumps(value['RAW_PP_ROT'], sort_keys=True)
                for value in output.values()}) > 1
    assert json.loads(json.dumps(output)) == output


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================