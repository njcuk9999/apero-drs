#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for the profile-free fiber source audit."""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from apero.base import base
from apero.tools.module.new_install import fibers

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_fibers'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ROOT.parent / 'apero-drs-spirou-07XXX'
EXPECTED = dict(spirou=('AB', 'C', ['AB', 'A', 'B'], ['AB'], ['C']),
                spip=('AB', 'C', ['AB', 'A', 'B'], ['AB'], ['C']),
                nirps_ha=('A', 'B', ['A'], ['A'], ['B']),
                nirps_he=('A', 'B', ['A'], ['A'], ['B']),
                ilocater=('A', 'B', ['A', 'B'], ['A'], ['C']))
FIBER_NAMES = ('ref_fiber', 'cal_fiber', 'sci_fibers', 'ref_fibers',
               'cal_fibers')

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def test_literals_conflicts_and_methods(spirou_params: Any) -> None:
    """Preserve declarations and method bodies while reporting a conflict.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    recipe = ("ref_fiber = 'A'\nref_fibers = ['A', 'B']\n"
              "cal_fiber = 'B'\ncal_fibers = ['C']\n"
              "fiber_names: tuple = ('A', 'B')\n")
    instrument = ('class Instrument:\n'
                  '    @property\n'
                  '    def FIBER_KINDS(self):\n'
                  "        return ['A'], 'C'\n"
                  '    def FIBER_DPRTYPE(self, dprtype):\n'
                  '        return dprtype\n'
                  '    def FIBER_LOCALISATION(self, fiber):\n'
                  '        return fiber\n')
    result = fibers.audit_fibers(recipe, instrument, 'recipe.py', 'inst.py')
    json.dumps(result, allow_nan=False)
    assert len(result['assignments']) == 5
    assert result['assignments'][4]['literal'] == ['A', 'B']
    assert result['assignments'][2]['expression'] == "'B'"
    conflicts = [item for item in result['issues']
                 if item['kind'] == 'singular_plural_conflict']
    assert conflicts == [dict(
        kind='singular_plural_conflict', references=[
            dict(path='recipe.py', line=3, name='cal_fiber'),
            dict(path='recipe.py', line=4, name='cal_fibers')])]
    missing = [item for item in result['issues']
               if item['kind'] == 'unresolved_pair']
    assert len(missing) == 1
    assert missing[0]['role'] == 'sci'
    assert missing[0]['path'] == 'recipe.py'
    methods = result['methods']
    assert [item['name'] for item in methods] == [
        'FIBER_KINDS', 'FIBER_DPRTYPE', 'FIBER_LOCALISATION']
    assert methods[0]['path'] == 'inst.py'
    assert methods[0]['owner'] == 'Instrument'
    assert methods[0]['line'] == 3
    assert methods[0]['start_line'] == 2
    assert methods[0]['source'] == ''.join(instrument.splitlines(True)[1:4])


def test_missing_dynamic_and_ambiguous(spirou_params: Any) -> None:
    """Report unresolved inputs instead of inferring or executing values.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    recipe = ("sci_fibers = ['A']\nref_fiber = discover()\n"
              "ref_fibers = ['A']\ncal_fiber = 'B'\n"
              "cal_fiber = 'C'\ncal_fibers = ['C']\n"
              "fiber_extra = {1, 2}\nfiber_empty: str\n")
    result = fibers.audit_fibers(recipe, '', 'recipe.py', 'missing.py')
    kinds = [issue['kind'] for issue in result['issues']]
    assert kinds.count('unresolved_expression') == 3
    assert kinds.count('unresolved_pair') == 3
    assert kinds.count('missing_method') == 3
    assert 'singular_plural_conflict' not in kinds
    assert result['assignments'][1]['expression'] == 'discover()'
    assert result['assignments'][-1]['expression'] is None
    assert result['methods'] == []
    json.dumps(result, allow_nan=False)


def test_empty_sources(spirou_params: Any) -> None:
    """Keep absent declarations and methods explicit and source-located.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    result = fibers.audit_fibers('', '', 'recipe.py', 'instrument.py')
    pairs = [item for item in result['issues']
             if item['kind'] == 'unresolved_pair']
    assert {item['role'] for item in pairs} == {'sci', 'ref', 'cal'}
    assert all(item['path'] == 'recipe.py' for item in pairs)
    missing = [item for item in result['issues']
               if item['kind'] == 'missing_method']
    assert len(missing) == 3
    assert all(item['references'][0]['path'] == 'instrument.py'
               for item in missing)


def test_import_without_profile(tmp_path: Path, spirou_params: Any) -> None:
    """Import and inspect hostile source without a profile or side effects.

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
    statement = (
        'from apero.tools.module.new_install import fibers\n'
        'fibers.audit_fibers("cal_fiber = open(\'created\', \'w\')", '
        '"raise RuntimeError()", "recipe.py", "instrument.py")\n')
    result = subprocess.run([sys.executable, '-c', statement], cwd=tmp_path,
                            env=environment, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('instrument',
                         ['spirou', 'nirps_ha', 'nirps_he', 'spip', 'ilocater'])
def test_legacy_sources(instrument: str, spirou_params: Any) -> None:
    """Inventory five legacy instruments and expose the iLocater discrepancy.

    :param instrument: Legacy instrument directory name.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    if not LEGACY.exists():
        pytest.skip('External v0.7 checkout is absent')
    directory = LEGACY / 'apero' / 'core' / 'instruments' / instrument
    recipe = directory / 'recipe_definitions.py'
    pseudo = directory / 'pseudo_const.py'
    audit_args = [recipe.read_text(encoding='utf-8'),
                  pseudo.read_text(encoding='utf-8'), str(recipe), str(pseudo)]
    result = fibers.audit_fibers(*audit_args)
    assert len(result['assignments']) >= 5
    values = {item['name']: item['literal'] for item in result['assignments']}
    assert tuple(values[name] for name in FIBER_NAMES) == EXPECTED[instrument]
    names = {method['name'] for method in result['methods']}
    assert {'FIBER_KINDS', 'FIBER_DPRTYPE', 'FIBER_LOCALISATION'} <= names
    conflicts = [issue for issue in result['issues']
                 if issue['kind'] == 'singular_plural_conflict']
    if instrument == 'ilocater':
        assert values['cal_fiber'] == 'B'
        assert values['cal_fibers'] == ['C']
        assert len(conflicts) == 1
        assert [ref['name'] for ref in conflicts[0]['references']] == [
            'cal_fiber', 'cal_fibers']
    else:
        assert not conflicts
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('instrument', ['spirou', 'nirps_ha', 'nirps_he'])
def test_current_sources(instrument: str, spirou_params: Any) -> None:
    """Inventory the current instrument.py method location for each profile.

    :param instrument: Current instrument directory name.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    directory = ROOT / 'apero-drs' / 'apero' / 'instruments' / instrument
    recipe = directory / 'recipe_definitions.py'
    current = directory / 'instrument.py'
    audit_args = [recipe.read_text(encoding='utf-8'),
                  current.read_text(encoding='utf-8'), str(recipe),
                  str(current)]
    result = fibers.audit_fibers(*audit_args)
    values = {item['name']: item['literal'] for item in result['assignments']}
    assert tuple(values[name] for name in FIBER_NAMES) == EXPECTED[instrument]
    names = {method['name'] for method in result['methods']}
    assert {'FIBER_KINDS', 'FIBER_DPRTYPE', 'FIBER_LOCALISATION'} <= names
    assert all(item['path'] == str(current) for item in result['methods'])
    assert not [issue for issue in result['issues']
                if issue['kind'] == 'singular_plural_conflict']
    if instrument == 'spirou':
        assert 'FIBER_SPECTRAL_GROUPS' in names


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================