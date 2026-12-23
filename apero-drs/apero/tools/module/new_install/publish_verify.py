#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Check a published instrument (run in a new Python process).

The process imports APERO from the checkout the instrument was published
into (PYTHONPATH), with the onboarding profile (DRS_UCONFIG), so that the
instrument lists are read again. It checks that the new instrument is a
complete APERO instrument and that it runs with the same values as the
onboarding:

* registered: DRS.INSTRUMENTS, select.py, language tables, reference night;
* its modules load: config, constants, keywords, file and recipe
  definitions, every recipe of the instrument, the run files;
* its constants and keywords equal the onboarding's (the base instrument's
  with the onboarding profile's values), apart from the instrument name and
  the default paths;
* its static settings and assets are in place.

Usage: python -m apero.tools.module.new_install.publish_verify '<json>'
with json dict(instrument, base, checkout, profile, assets) - it prints a
JSON report.

Created on 2026-12-22

@author: cook
"""
import importlib
import importlib.util
import json
import math
import sys
import traceback
from pathlib import Path
from typing import Any, Dict, List

import yaml

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.publish_verify'
# groups set by a profile (not by the instrument): not compared
PROFILE_GROUPS = ('GLOBAL', 'PATH', 'IPATH', 'QUEUE', 'DB', 'DRS', 'LANG',
                  'DEBUG')
# constants that name the instrument (expected to differ)
NAMED = ('OBS.INSTRUMENT', 'OBS.INSTRUMENT_BASE')
# the most mismatches reported
MAX_ROWS = 200


# =============================================================================
# Define functions
# =============================================================================
def _flatten(tree: Any, keys: set, prefix: str = '') -> Dict[str, Any]:
    """Flatten a profile yaml (CAL: GEN: X: v -> CAL.GEN.X: v).

    :param tree: Nested yaml values.
    :param keys: The constant names (a dict value of a constant is a leaf).
    :param prefix: Current prefix.
    :return: dict(name: value).
    """
    flat = dict()
    if not isinstance(tree, dict):
        return flat
    for key, value in tree.items():
        name = f'{prefix}.{key}' if prefix else str(key)
        if isinstance(value, dict) and name not in keys:
            flat.update(_flatten(value, keys, name))
        else:
            flat[name] = value
    return flat


def _same(left: Any, right: Any) -> bool:
    """Compare two constant values (numbers by value, lists elementwise).

    :param left: Expected value.
    :param right: Actual value.
    :return: True if equal.
    """
    if isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)):
        return len(left) == len(right) and all(
            _same(a, b) for a, b in zip(left, right))
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right or str(left) == str(right)
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        if math.isnan(left) and math.isnan(right):
            return True
        return float(left) == float(right)
    return left == right or str(left) == str(right)


def _check(report: dict, name: str, function) -> Any:
    """Run one check and record its result.

    :param report: The report (checks are appended).
    :param name: Check name.
    :param function: The check (returns detail text or raises).
    :return: The check's return value (None on failure).
    """
    try:
        value = function()
        detail = value if isinstance(value, str) else ''
        report['checks'].append(dict(name=name, ok=True, detail=detail))
        return value
    except Exception as error:
        report['checks'].append(dict(
            name=name, ok=False,
            detail=f'{type(error).__name__}: {error}',
            trace=traceback.format_exc(limit=4)))
        return None


def verify(options: dict) -> dict:
    """Check a published instrument.

    :param options: dict(instrument, base, checkout, profile, assets).
    :return: dict(checks: [dict(name, ok, detail)], mismatches, ok).
    """
    new, base = options['instrument'], options['base']
    checkout = Path(options['checkout'])
    report: Dict[str, Any] = dict(checks=[], mismatches=[])

    def registered() -> str:
        from apero.base import base as apero_base
        if new not in apero_base.INSTRUMENTS:
            raise ValueError(f'{new} is not in DRS.INSTRUMENTS')
        source = Path(apero_base.__file__).resolve()
        if checkout.resolve() not in source.parents:
            raise ValueError(f'APERO was not imported from {checkout}')
        return ', '.join(apero_base.INSTRUMENTS)

    _check(report, 'registered', registered)

    def load(name: str):
        from apero.instruments import select
        return select.INSTRUMENTS[name](name)

    instrument = _check(report, 'instrument class', lambda: load(new))
    base_instrument = load(base)
    lists = _check(report, 'config, constants and keywords',
                   lambda: instrument.get_clists())
    _check(report, 'file definitions', lambda: str(len(
        instrument.FILEMOD().raw_file.fileset)) + ' raw file types')
    recipes = _check(report, 'recipe definitions',
                     lambda: instrument.RECIPEMOD().recipes)

    def recipe_modules() -> str:
        names, absent = [], []
        suffix = f'_{new.lower()}.py'
        for recipe in recipes or []:
            module = f"{recipe.path}.{recipe.name.removesuffix('.py')}"
            if not recipe.name.endswith(suffix):
                continue
            # a recipe the base instrument defines without a module is not
            #    expected for the new instrument either
            base_module = (module.replace(f'.{new.lower()}.', f'.{base.lower()}.')
                           .removesuffix(f'_{new.lower()}') + f'_{base.lower()}')
            if importlib.util.find_spec(base_module) is None:
                absent.append(recipe.name)
                continue
            loaded = importlib.import_module(module)
            if getattr(loaded, '__INSTRUMENT__', new) != new:
                raise ValueError(f'{module} is for '
                                 f'{loaded.__INSTRUMENT__}')
            names.append(recipe.name)
        if not names:
            raise ValueError('No recipe of the instrument was found')
        text = f'{len(names)} recipes'
        if absent:
            text += f' ({len(absent)} defined without a module, as for ' \
                    f'{base}: ' + ', '.join(absent) + ')'
        return text

    _check(report, 'recipes', recipe_modules)

    def languages() -> str:
        from aperocore.base import base as core_base
        modules = core_base.__YAML__['LANGUAGE_MODULES'][new]
        for module in modules:
            importlib.import_module(module)
        return ', '.join(modules)

    _check(report, 'language tables', languages)

    def run_files() -> str:
        from apero.tools.module.processing import drs_run_ini
        night = drs_run_ini.DEFAULT_REF_OBSDIR[new]
        importlib.import_module('apero.tools.module.processing.instruments.'
                                f'runfiles_{new.lower()}')
        return f'reference night {night}'

    _check(report, 'run files', run_files)

    def static_settings() -> str:
        path = (checkout / 'apero-drs' / 'apero' / 'tools' / 'module' /
                'static' / 'yamls' / f'{new.lower()}_static.yaml')
        static = yaml.safe_load(path.read_text(encoding='utf-8'))
        missing = [key for key in ('files', 'detector', 'wavelength')
                   if key not in static]
        if missing:
            raise ValueError('missing ' + ', '.join(missing))
        return path.name

    _check(report, 'static settings', static_settings)

    def assets() -> str:
        folder = Path(options['assets'])
        files = [path for path in folder.rglob('*') if path.is_file()]
        if not files:
            raise ValueError(f'{folder.name} is empty')
        return f'{len(files)} files'

    _check(report, 'assets', assets)

    def same_values() -> str:
        profile = Path(options['profile'])
        config = yaml.safe_load((profile / 'user_config.yaml').read_text(
            encoding='utf-8')) or dict()
        keywords = yaml.safe_load((profile / 'user_keywords.yaml').read_text(
            encoding='utf-8')) or dict()
        new_lists = lists
        base_lists = base_instrument.get_clists()
        count = 0
        mismatches: List[dict] = report['mismatches']
        for kind, new_dict, base_dict in (
                ('config', new_lists[0], base_lists[0]),
                ('constants', new_lists[1], base_lists[1])):
            overrides = _flatten(config, set(base_dict.storage))
            for key, constant in base_dict.storage.items():
                if key.split('.')[0] in PROFILE_GROUPS or key in NAMED:
                    continue
                expected = overrides.get(key, constant.value)
                if key not in new_dict.storage:
                    mismatches.append(dict(kind=kind, name=key,
                                           expected=expected, value=None,
                                           reason='missing'))
                    continue
                count += 1
                value = new_dict.storage[key].value
                if not _same(expected, value):
                    mismatches.append(dict(kind=kind, name=key,
                                           expected=expected, value=value,
                                           reason='different'))
        for key, keyword in base_lists[2].storage.items():
            expected = keyword.value
            if key in keywords and isinstance(keywords[key], list):
                expected = keywords[key]
            if key not in new_lists[2].storage:
                mismatches.append(dict(kind='keywords', name=key,
                                       expected=expected, value=None,
                                       reason='missing'))
                continue
            count += 1
            value = new_lists[2].storage[key].value
            if not _same((expected or [None])[0], (value or [None])[0]):
                mismatches.append(dict(kind='keywords', name=key,
                                       expected=expected, value=value,
                                       reason='different'))
        if mismatches:
            raise ValueError(f'{len(mismatches)} of {count} values differ')
        return f'{count} values'

    if lists is not None:
        _check(report, 'same values as the onboarding', same_values)
    report['mismatches'] = [dict(row, expected=_plain(row['expected']),
                                 value=_plain(row['value']))
                            for row in report['mismatches'][:MAX_ROWS]]
    report['ok'] = all(check['ok'] for check in report['checks'])
    return report


def _plain(value: Any) -> Any:
    """A JSON value (others as text).

    :param value: Any value.
    :return: JSON-safe value.
    """
    try:
        json.dumps(value, allow_nan=False)
        return value
    except (TypeError, ValueError):
        return str(value)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    result = verify(json.loads(sys.argv[1]))
    # the report is the last line (APERO may print before)
    print('\n' + json.dumps(result))

# =============================================================================
# End of code
# =============================================================================
