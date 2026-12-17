#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for source-only onboarding registry comparison."""

import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

from apero.base import base
from apero.tools.module.new_install import comparison
from apero.tools.module.new_install import inventory

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_comparison'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
ROOT = Path(__file__).resolve().parents[2]

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def test_without_profile(tmp_path: Path, spirou_params: Any) -> None:
    """Import and compare in an isolated directory without a profile.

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
        'from apero.tools.module.new_install import comparison; '
        "assert comparison.compare_registries('', '', [])['entries'] == []")
    process = subprocess.run([sys.executable, '-c', statement], cwd=tmp_path,
                             env=environment, capture_output=True, text=True)
    assert process.returncode == 0, process.stderr
    assert list(tmp_path.iterdir()) == []


def test_grouped_shadowing_and_expressions(spirou_params: Any) -> None:
    """Keep grouped identities, shadowing, and repeated exact expressions.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    defaults = (
        "CDict.add('X', group='A', value=1, dtype=int, "
        "description=('old' + ' text'))\n"
        "CDict.add('X', group='B', value=2)\n"
        "CDict.add('X', group='A', value=1, dtype=int, "
        "description=('new' + ' text'))\n")
    keywords = "KDict.add('RAW', key='CARD', description='raw')\n"
    overrides = (
        "CDict.set('X', group='A', value=1, dtype=(int))\n"
        "CDict.set('A.X', value=1.0)\n"
        "CDict.set('X', group='B', value=3)\n")
    raw = 'KDict.set("RAW", key="CARD")\n'
    result = comparison.compare_registries(defaults, keywords,
                                           [('one', overrides, raw),
                                            ('two', '', '')])
    json.dumps(result)
    first, second, keyword = result['entries']
    assert (first['group'], first['name']) == ('A', 'X')
    assert (second['group'], second['name']) == ('B', 'X')
    assert len(first['definitions']) == 2
    assert first['definitions'][1]['shadows_line'] == 1
    assert first['definitions'][1]['keywords']['description'] == (
        "('new' + ' text')")
    sets = first['overrides']['one']
    assert [item['record']['line'] for item in sets] == [1, 2]
    assert sets[0]['expression_differences']['dtype'] == dict(
        default='int', override='(int)')
    assert 'value' not in sets[0]['expression_differences']
    assert sets[1]['expression_differences']['value'] == dict(
        default='1', override='1.0')
    assert second['overrides']['two'] == []
    change = keyword['overrides']['one'][0]['expression_differences']
    assert change['key'] == dict(default="'CARD'", override='"CARD"')
    assert keyword['definitions'][0]['origin'] is None
    assert result['unresolved'] == []


def test_ambiguous_and_unknown_overrides(spirou_params: Any) -> None:
    """Do not guess dotted identities, unknown groups, or missing names.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    defaults = (
        "CDict.add('X', group='A', value=1)\n"
        "CDict.add('A.X', value=2)\n"
        "CDict.add('UNCERTAIN', group=dynamic, value=3)\n"
        "CDict.add('UNCERTAIN', group='B', value=4)\n")
    overrides = (
        "CDict.set('A.X', value=5)\n"
        "CDict.set('X', group=dynamic, value=6)\n"
        "CDict.set('UNCERTAIN', group='B', value=7)\n"
        "CDict.set('MISSING', group='Z', value=8)\n"
        "CDict.add('NEW', group='Z', value=9)\n"
        "CDict.set('X', group='A', value=10)\n")
    raw = "KDict.set('UNKNOWN', key='X')\n"
    result = comparison.compare_registries(defaults, '',
                                           [('one', overrides, raw)])
    assert len(result['unresolved']) == 8
    assert result['unresolved'][0]['source'] == 'default'
    assert [item['record']['line'] for item in result['unresolved'][1:]] == (
        [1, 2, 3, 4, 5, 6, 1])
    assert all(not entry['overrides']['one'] for entry in result['entries'])


def test_positional_group_and_source_provenance(spirou_params: Any) -> None:
    """Keep positional declarations unresolved and distinguish source types.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    defaults = (
        "CDict.add('X', 1, int, None, None, None, None, None, None, "
        "None, None, None, 'A')\n"
        "CDict.add('X', group='A', value=2)\n")
    source = "CDict.set('X', group='A', value=3)\n"
    result = comparison.compare_registries(defaults, '',
                                           [('default', source, '')])
    unresolved = result['unresolved']
    assert [item['source_type'] for item in unresolved] == [
        'default', 'instrument']
    assert [item['source'] for item in unresolved] == ['default', 'default']
    assert unresolved[0]['record']['positional'][-1] == "'A'"
    assert result['entries'][0]['overrides']['default'] == []


def test_no_source_execution(spirou_params: Any,
                             monkeypatch: pytest.MonkeyPatch) -> None:
    """Compare expressions without evaluating calls or opening files.

    :param spirou_params: Profile-free APERO development parameters.
    :param monkeypatch: Pytest fixture used to forbid filesystem access.
    :return: None.
    """
    assert spirou_params is not None

    def forbidden(*args: Any, **kwargs: Any) -> None:
        """Fail if comparison tries to open a file.

        :param args: Positional open arguments.
        :param kwargs: Keyword open arguments.
        :return: None.
        """
        raise AssertionError('comparison attempted filesystem access')

    monkeypatch.setattr('builtins.open', forbidden)
    defaults = "CDict.add('X', value=raise_if_executed())\n"
    source = "CDict.set('X', value=other_call())\n"
    result = comparison.compare_registries(defaults, '', [('one', source, '')])
    change = result['entries'][0]['overrides']['one'][0]
    assert change['expression_differences']['value'] == dict(
        default='raise_if_executed()', override='other_call()')


def test_explicit_and_dynamic_metadata(spirou_params: Any) -> None:
    """Expose only literal explicit metadata and retain its full expression.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    defaults = (
        "KDict.add('RAW', onboarding=dict(origin='raw', "
        "classification='required', required_when=condition()))\n"
        "KDict.add('DYNAMIC', onboarding={'origin': origin})\n"
        "KDict.add('EXPANDED', onboarding=dict(origin='raw', **unknown))\n")
    result = comparison.compare_registries('', defaults, [])
    raw, dynamic, expanded = result['entries']
    record = raw['definitions'][0]
    assert record['origin'] == 'raw'
    assert record['classification'] == 'required'
    assert record['keywords']['onboarding'] == (
        "dict(origin='raw', classification='required', "
        'required_when=condition())')
    assert dynamic['definitions'][0]['origin'] is None
    assert expanded['definitions'][0]['origin'] is None


def test_unresolved_keyword_definition_blocks_match(spirou_params: Any) -> None:
    """Avoid choosing a keyword when a positional definition may shadow it.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    defaults = "KDict.add('RAW', 'OLD')\nKDict.add('RAW', key='NEW')\n"
    override = "KDict.set('RAW', key='CARD')\n"
    result = comparison.compare_registries('', defaults,
                                           [('one', '', override)])
    assert len(result['unresolved']) == 2
    assert result['entries'][0]['overrides']['one'] == []


def test_dotted_group_and_keyword_shadowing(spirou_params: Any) -> None:
    """Resolve an unambiguous dotted group and retain keyword declarations.

    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    constants = "CDict.add('X', group='A', value=1)\n"
    keywords = "KDict.add('RAW', key='FIRST')\nKDict.add('RAW', key='NEXT')\n"
    override = "CDict.set('A.X', group='A', value=2)\n"
    raw = "KDict.set('RAW', key='LAST')\n"
    result = comparison.compare_registries(constants, keywords,
                                           [('one', override, raw)])
    constant, keyword = result['entries']
    assert len(constant['overrides']['one']) == 1
    assert keyword['definitions'][1]['shadows_line'] == 1
    differences = keyword['overrides']['one'][0]['expression_differences']
    assert differences['key'] == dict(default="'NEXT'", override="'LAST'")
    assert result['unresolved'] == []


@pytest.mark.parametrize('instruments', [
    [('same', '', ''), ('same', '', '')],
    [(' spaced ', '', '')],
    [('', '', '')],
])
def test_rejects_ambiguous_names(instruments: list,
                                 spirou_params: Any) -> None:
    """Reject names that could make instrument results indistinguishable.

    :param instruments: Invalid instrument triples.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    with pytest.raises(ValueError):
        comparison.compare_registries('', '', instruments)


@pytest.mark.parametrize('filename,kind', [('constants.py', 'CDict'),
                                           ('keywords.py', 'KDict')])
def test_current_sources(filename: str, kind: str,
                         spirou_params: Any) -> None:
    """Account for every default and instrument operation in current sources.

    :param filename: Registry source filename.
    :param kind: Registry kind expected in this source.
    :param spirou_params: Profile-free APERO development parameters.
    :return: None.
    """
    assert spirou_params is not None
    root = ROOT / 'apero-drs' / 'apero' / 'instruments'
    defaults = (root / 'default' / filename).read_text(encoding='utf-8')
    names = ['spirou', 'nirps_ha', 'nirps_he']
    sources = [(root / name / filename).read_text(encoding='utf-8')
               for name in names]
    if kind == 'CDict':
        instruments = [(name, source, '')
                       for name, source in zip(names, sources)]
        result = comparison.compare_registries(defaults, '', instruments)
    else:
        instruments = [(name, '', source)
                       for name, source in zip(names, sources)]
        result = comparison.compare_registries('', defaults, instruments)
    json.dumps(result)
    default_records = inventory.inventory_registries(defaults)
    definitions = sum(len(entry['definitions']) for entry in result['entries'])
    unresolved = result['unresolved']
    default_unknown = sum(item['source'] == 'default' for item in unresolved)
    assert definitions + default_unknown == len(default_records)
    assert definitions > 0
    for name, source in zip(names, sources):
        expected = inventory.inventory_registries(source)
        matched = sum(len(entry['overrides'][name])
                      for entry in result['entries'])
        unknown = sum(item['source'] == name for item in unresolved)
        assert matched + unknown == len(expected)
        assert matched > 0

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================