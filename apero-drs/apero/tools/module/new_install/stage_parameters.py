#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Constants a user can tune between runs of an onboarding processing stage.

Every recipe of a processing stage (preprocessing, reference and night
calibrations) reads the constants of a few groups of constants.py (e.g. the
localisation recipe reads CAL.LOC). The stage page shows those groups with
the base-instrument values as defaults; values the user changes are saved
in the workspace (outputs.stage_parameters, one set shared by all stages as
APERO has one value per constant), written into the onboarding profile
before every run and into the instrument scaffold.
"""

import ast
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from apero import __authors__, __date__, __version__
from apero.tools.module.new_install import discovery

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.stage_parameters'
# the constant groups each recipe reads (recipe names without instrument)
RECIPE_GROUPS = {
    'apero_preprocess': ('PP',),
    'apero_dark_ref': ('CAL.DARK',),
    'apero_dark': ('CAL.DARK',),
    'apero_badpix': ('CAL.BPIX', 'CAL.BCORR'),
    'apero_loc': ('CAL.LOC',),
    'apero_shape_ref': ('CAL.SHAPE',),
    'apero_shape': ('CAL.SHAPE',),
    'apero_flat': ('CAL.FLAT', 'CAL.EXT'),
    'apero_extract': ('CAL.EXT',),
    'apero_thermal': ('CAL.THERM',),
    'apero_leak_ref': ('CAL.LEAK',),
    'apero_leak': ('CAL.LEAK',),
    'apero_wave_ref': ('CAL.WAVE.GEN', 'CAL.WAVE.HC', 'CAL.WAVE.FP',
                       'CAL.WAVE.LL', 'CAL.WAVE.CCF', 'CAL.WAVE.RESMAP',
                       'CAL.WAVE.LIT'),
    'apero_wave_night': ('CAL.WAVE.GEN', 'CAL.WAVE.CCF'),
}
# the FP flux check of the FP inputs (gen_calib.check_fp_files)
FP_CHECK_CONSTANTS = ('CAL.GEN.CHECK_FP_THRES', 'CAL.GEN.CHECKFP_PERCENTILE',
                      'CAL.GEN.CHECK_FP_CENT_SIZE', 'PP.NUM_REF_TOP')
# what the wavelength recipes read outside the CAL.WAVE groups
WAVE_CONSTANTS = FP_CHECK_CONSTANTS + (
    # the FP CCF (velocity.compute_ccf_fp, its mask, stack and bisector)
    'OBJ.CCF.BLAZE_THRES', 'OBJ.CCF.BLAZE_NORM_PTILE', 'OBJ.CCF.MASK_NORM',
    'OBJ.CCF.MASK_PATH', 'OBJ.CCF.MASK_FMT', 'OBJ.CCF.BIS_CUT_TOP',
    'OBJ.CCF.BIS_CUT_BOTTOM',
    # the wavelength range of the solution, and the s1d of the extracted
    #    files rewritten with the new solution (gen_ext.e2ds_to_s1d)
    'CAL.EXT.S1D_WAVESTART', 'CAL.EXT.S1D_WAVEEND', 'CAL.EXT.S1D_BIN_UWAVE',
    'CAL.EXT.S1D_BIN_UVEL', 'CAL.EXT.S1D_EDGE_SSIZE',
    'OBJ.TELL.GEN.CUT_BLAZE_NORM')
# single constants a recipe reads from groups it does not own (shown with
#    that recipe's stage; the general calibration-database, file-combining
#    and path settings every recipe reads are not listed)
RECIPE_CONSTANTS = {
    'apero_shape': FP_CHECK_CONSTANTS,
    'apero_wave_ref': WAVE_CONSTANTS,
    'apero_wave_night': WAVE_CONSTANTS,
}
# value types a user can edit on the stage page
EDITABLE_TYPES = ('str', 'int', 'float', 'bool', 'list', 'dict')
# the section header comment of a constants.py group
SECTION_RE = re.compile(r"^# (?!=)(.+?)\s*$")
CGROUP_RE = re.compile(r"^cgroup = '([^']+)'")
# words of section headers kept in capitals in group titles
ACRONYMS = ('HC', 'FP', 'CCF', 'LBL', 'PP', 'DB', 'LFC', 'BERV', 'RV')


# =============================================================================
# Define functions
# =============================================================================
def _recipe_name(recipe: str, instrument: str) -> str:
    """A recipe name without its instrument suffix.

    :param recipe: Recipe name (with or without the instrument suffix).
    :param instrument: Base instrument name (e.g. SPIROU).
    :return: Recipe name as used in RECIPE_GROUPS.
    """
    name = recipe
    for suffix in ('_' + instrument.lower(),
                   '_' + instrument.lower().split('_', 1)[0]):
        if name.endswith(suffix):
            return name[:-len(suffix)]
    return name


def recipe_groups(recipe: str, instrument: str) -> List[str]:
    """The constant groups one recipe reads.

    :param recipe: Recipe name (with or without the instrument suffix).
    :param instrument: Base instrument name (e.g. SPIROU).
    :return: Constant group names (empty when unknown).
    """
    return list(RECIPE_GROUPS.get(_recipe_name(recipe, instrument), ()))


def recipe_constants(recipe: str, instrument: str) -> List[str]:
    """The single constants one recipe reads outside its groups.

    :param recipe: Recipe name (with or without the instrument suffix).
    :param instrument: Base instrument name (e.g. SPIROU).
    :return: Full constant names (GROUP.NAME).
    """
    return list(RECIPE_CONSTANTS.get(_recipe_name(recipe, instrument), ()))


def reads(recipe: str, instrument: str, name: str) -> bool:
    """Whether a recipe reads a stage constant.

    :param recipe: Recipe name (with or without the instrument suffix).
    :param instrument: Base instrument name (e.g. SPIROU).
    :param name: Full constant name (GROUP.NAME).
    :return: True if the constant's group or the constant is read.
    """
    return (name.rsplit('.', 1)[0] in recipe_groups(recipe, instrument)
            or name in recipe_constants(recipe, instrument))


def selection(recipes: List[str], instrument: str = ''
              ) -> Dict[str, Optional[set]]:
    """The constants several recipes read, by group, in recipe order.

    :param recipes: Recipe names.
    :param instrument: Base instrument name (to strip recipe suffixes).
    :return: {group: None (the whole group) or set of full names}.
    """
    chosen: Dict[str, Optional[set]] = dict()
    for recipe in recipes:
        for group in recipe_groups(recipe, instrument):
            chosen[group] = None
    for recipe in recipes:
        for name in recipe_constants(recipe, instrument):
            group = name.rsplit('.', 1)[0]
            if group in chosen and chosen[group] is None:
                continue
            chosen.setdefault(group, set()).add(name)
    return chosen


def _plain_text(text: Any) -> str:
    """Read a description kept as source text (quoted, split over lines).

    :param text: Description as recorded by source discovery.
    :return: Plain text.
    """
    if type(text) is not str:
        return ''
    try:
        value = ast.literal_eval('(' + text + ')')
    except (SyntaxError, ValueError):
        return text.strip()
    return value.strip() if type(value) is str else text.strip()


def group_titles(groups: List[str]) -> Dict[str, str]:
    """The section titles of constant groups in the default constants.py.

    :param groups: Constant group names.
    :return: {group: title} (the group name when it has no section header).
    """
    source = (Path(discovery.__file__).resolve().parents[3] / 'instruments' /
              'default' / 'constants.py')
    titles = {group: group for group in groups}
    try:
        lines = source.read_text(encoding='utf-8').splitlines()
    except OSError:
        return titles
    for number, line in enumerate(lines):
        match = CGROUP_RE.match(line)
        if not match or match.group(1) not in titles:
            continue
        for previous in reversed(lines[max(0, number - 4):number]):
            header = SECTION_RE.match(previous)
            if header:
                titles[match.group(1)] = ' '.join(
                    word if word.strip(':') in ACRONYMS
                    else word.capitalize()
                    for word in header.group(1).split())
                break
    return titles


def review(manifest: dict, steps: List[dict]) -> dict:
    """The tunable constants of a stage, grouped as in constants.py.

    :param manifest: Validated onboarding manifest.
    :param steps: Stage steps (dict(key, recipe, ...)) in run order.
    :return: dict(groups=[dict(group, title, steps, rows)]). Each row has
        the configuration-review fields plus ``default`` (base-instrument or
        configuration-review value) and ``value`` (the saved value, or the
        default).
    """
    instrument = manifest['base_instrument']
    chosen = selection([step['recipe'] for step in steps], instrument)
    order = list(chosen)
    used_by: Dict[str, List[str]] = dict()
    for group in order:
        used_by[group] = [
            step['key'] for step in steps
            if group in recipe_groups(step['recipe'], instrument) or any(
                name.rsplit('.', 1)[0] == group
                for name in recipe_constants(step['recipe'], instrument))]
    result = manifest['outputs'].get('discovery') or dict()
    rows = discovery.group_constant_review(result, set(order))
    defaults = configured_defaults(manifest)
    saved = manifest['outputs'].get('stage_parameters') or dict()
    titles = group_titles(order)
    groups = []
    for group in order:
        members = []
        for row in rows:
            if row.get('group') != group:
                continue
            # a group the stage only reads some constants of
            if chosen[group] is not None and row['name'] not in chosen[group]:
                continue
            if row.get('dtype') not in EDITABLE_TYPES:
                continue
            row = dict(row)
            row['description'] = _plain_text(row.get('description'))
            row['long_description'] = _plain_text(
                row.get('long_description'))
            row['default'] = defaults.get(row['name'], row.get('value'))
            row['value'] = saved.get(row['name'], row['default'])
            row['changed'] = row['name'] in saved
            members.append(row)
        if members:
            groups.append(dict(group=group, title=titles[group],
                               steps=used_by[group], rows=members))
    return dict(groups=groups)


def configured_defaults(manifest: dict) -> Dict[str, Any]:
    """Constant values chosen in the configuration review.

    :param manifest: Validated onboarding manifest.
    :return: {group.name: value} of the included, reviewed constants.
    """
    items = manifest.get('steps', {}).get('configuration', {}).get(
        'decision', {}).get('items', {})
    return {item['name']: item['value'] for item in items.get('constants', [])
            if type(item) is dict and item.get('included') is not False
            and 'value' in item and type(item.get('name')) is str}


def updated(manifest: dict, steps: List[dict], values: Any) -> dict:
    """Validate edited stage constants and merge them with the saved set.

    A value equal to its default removes the saved value.

    :param manifest: Validated onboarding manifest.
    :param steps: Stage steps (dict(key, recipe, ...)).
    :param values: {group.name: value} from the stage page.
    :return: The new saved set {group.name: value} (all stages).
    :raises ValueError: If a name is not a constant of the stage or a value
        does not match its type, bounds or options.
    """
    if type(values) is not dict:
        raise ValueError('Stage parameters must be a mapping')
    rows = {row['name']: row for group in review(manifest, steps)['groups']
            for row in group['rows']}
    saved = dict(manifest['outputs'].get('stage_parameters') or dict())
    for name, value in values.items():
        row = rows.get(name)
        if row is None:
            raise ValueError('Unknown stage parameter')
        # an empty editor of a constant without a value is still None
        if row['default'] is None and value in ('', [], {}):
            value = None
        # the default is always accepted (some base values are outside the
        #    bounds declared in the default constants)
        if value == row['default']:
            saved.pop(name, None)
            continue
        check_value(row, value)
        saved[name] = value
    return saved


def check_value(row: dict, value: Any) -> None:
    """Check one edited value against its constant definition.

    :param row: Review row (dtype, dtypei, minimum, maximum, options, length).
    :param value: Edited value.
    :return: None.
    :raises ValueError: If the value is invalid.
    """
    if not discovery._plain_type(value, row.get('dtype')):
        raise ValueError('Invalid stage parameter type')
    dtypei = row.get('dtypei')
    entries = []
    if type(value) is list:
        entries = value
    elif type(value) is dict:
        entries = list(value.values())
    if dtypei and any(not discovery._plain_type(entry, dtypei)
                      for entry in entries):
        raise ValueError('Invalid stage parameter element')
    if type(value) in (int, float) and type(value) is not bool:
        minimum, maximum = row.get('minimum'), row.get('maximum')
        if type(minimum) in (int, float) and value < minimum:
            raise ValueError('Stage parameter below its minimum')
        if type(maximum) in (int, float) and value > maximum:
            raise ValueError('Stage parameter above its maximum')
    options = row.get('options') or []
    if options and value is not None and value not in options:
        raise ValueError('Stage parameter is not one of its options')
    length = row.get('length')
    if (type(length) is int and type(value) in (list, dict) and
            len(value) != length):
        raise ValueError('Stage parameter has the wrong length')


def scaffold_rows(manifest: dict, steps: List[dict],
                  previous: Dict[str, Any], saved: Dict[str, Any]
                  ) -> List[dict]:
    """Rows to write into the scaffold constants.py after a change.

    Changed values are written, reset values go back to their default.

    :param manifest: Validated onboarding manifest.
    :param steps: Stage steps (dict(key, recipe, ...)).
    :param previous: Saved set before the change.
    :param saved: Saved set after the change.
    :return: Review rows with ``value`` set (for apply_registry_values).
    """
    rows = {row['name']: row for group in review(manifest, steps)['groups']
            for row in group['rows']}
    output = []
    for name in sorted(set(previous) | set(saved)):
        if name not in rows or (name in previous and name in saved and
                                previous[name] == saved[name]):
            continue
        row = dict(rows[name])
        row['value'] = saved.get(name, row['default'])
        output.append(row)
    return output


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
