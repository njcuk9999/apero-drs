#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Generate and launch allowlisted APERO onboarding stage commands."""

import ast
import json
import os
import re
import shlex
import time
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from aperocore import checkpoint
from apero import __authors__, __date__, __version__
from apero.plotting import loop_replay
from apero.tools.module.new_install import controller
from apero.tools.module.new_install import execution
from apero.tools.module.new_install import lamp_extract
from apero.tools.module.new_install import discovery
from apero.tools.module.new_install import profile
from apero.tools.module.new_install import scaffold
from apero.tools.module.new_install import stage_parameters
from apero.tools.module.new_install import workspace
from apero.tools.module.static import static_steps

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.runner'
RUN_KEY = re.compile(
    r'^\s+([A-Z][A-Z0-9_]*):.*# Run (apero_[a-z0-9_]+)_[a-z0-9]+\.py')
PROCESSING_TEMPLATE = {
    'preprocess': 'ref_calib_run.yaml',
    'ref_pre_wave': 'ref_calib_run.yaml',
    'ref_post_wave': 'ref_calib_run.yaml',
    'night_pre_wave': 'calib_run.yaml',
    'night_post_wave': 'calib_run.yaml',
}
# stages whose steps can be checkpointed, stopped and resumed
CHECKPOINT_STAGES = ('detector_static', 'static_wave')
# static yaml template of each base instrument
STATIC_TEMPLATE = {'SPIROU': 'spirou', 'NIRPS_HA': 'nirps_he',
                   'NIRPS_HE': 'nirps_he'}
# raw classifications of the static wavelength lamps
WAVE_HC_TYPES = ('HCONE_HCONE', 'HC_HC')
WAVE_FP_TYPES = ('FP_FP',)
# static wavelength settings the onboarding user may change
WAVE_OPTION_KEYS = ('wave_fiber', 'fibers', 'independent', 'wave_domain',
                    'wave_approx', 'coarse', 'fixes')
# the static wavelength settings on the page: (group, TOOLS.STATIC.WAVE
#    constants); the constants hold the descriptions, the yaml the values
WAVE_GROUPS = (
    ('fibers', ('WAVE_FIBER', 'FIBERS', 'INDEPENDENT', 'REF_DEG')),
    ('range', ('WAVE_DOMAIN', 'WAVE_APPROX', 'WAVE_FIRST', 'WAVE_LAST',
               'WAVE_TOL', 'RESOLUTION', 'CAVITY_MM')),
    ('solver', ('N_HC_SEARCH', 'N_HC_FIT', 'N_PROBES', 'CAVITY_DEG',
                'WAVE_DEG', 'SIGN', 'MIN_Z', 'TOL_SCALE', 'FILL', 'WORKERS')))
# settings of the yaml wavelength section (the others are in its coarse)
WAVE_TOP_KEYS = ('wave_fiber', 'fibers', 'independent', 'wave_domain',
                 'wave_approx')
WAVE_FIX_KEYS = ('excluded', 'forced_m', 'forced_offset', 'cavity_override')
# integer solver settings (the others are real numbers)
WAVE_INT_KEYS = ('n_hc_search', 'n_hc_fit', 'n_probes', 'cavity_deg',
                 'wave_deg', 'sign', 'ref_deg', 'workers')
# the static HC catalogue (the same lab line list for every instrument)
HC_CATALOGUE = 'static_hc_cat_spirou.fits'
# a checkpoint identifier: <attempt id>/<step key>
CHECKPOINT_ID = re.compile(r'^([0-9]{1,6})/([a-z][a-z0-9_]{0,63})$')

# =============================================================================
# Define functions
# =============================================================================
def _package_root() -> Path:
    """Locate the imported APERO package directory.

    :return: Absolute APERO package root.
    """
    return Path(__file__).resolve().parents[3]


def _template(manifest: dict, filename: str) -> Path:
    """Find a reset run template for the selected base instrument.

    :param manifest: Validated onboarding workspace manifest.
    :param filename: Exact reset template filename.
    :return: Existing reset template path.
    """
    base = manifest['base_instrument'].lower()
    path = (_package_root() / 'apero-assets' / base / 'reset' / 'runs' /
            filename)
    if not path.is_file():
        raise ValueError('Required APERO reset template is unavailable')
    return path


def _run_key_map(path: Path, instrument: str) -> Dict[str, List[str]]:
    """Map recipe names to run keys from reset-template comments.

    :param path: Existing reset YAML template.
    :return: Recipe name to ordered run-key list.
    """
    result: Dict[str, List[str]] = dict()
    for line in path.read_text(encoding='utf-8').splitlines():
        match = RUN_KEY.match(line)
        if match:
            recipe = match.group(2)
            suffixes = ['_' + instrument]
            family = instrument.split('_', 1)[0]
            if family != instrument:
                suffixes.append('_' + family)
            for suffix in suffixes:
                if recipe.endswith(suffix):
                    recipe = recipe[:-len(suffix)]
                    break
            result.setdefault(recipe, []).append(match.group(1))
    return result


def _literal_name(expression: Any) -> Optional[str]:
    """Read an explicitly literal sequence occurrence name.

    :param expression: AST source expression from sequence inventory.
    :return: String value or None.
    """
    if type(expression) is not str:
        return None
    try:
        value = ast.literal_eval(expression)
    except (SyntaxError, ValueError):
        return None
    return value if type(value) is str else None


def _selected_run_keys(plan: dict, template: Path,
                       include_optional: List[str],
                       every: bool = False) -> List[str]:
    """Resolve source-derived recipe occurrences to template run keys.

    :param plan: Persisted APERO execution plan for one stage.
    :param template: Existing reset run YAML template.
    :param include_optional: Optional occurrence names selected by the user.
    :param every: Include every optional occurrence (the steps a run may
        choose from).
    :return: Ordered run keys found in the reset template.
    """
    allowed = _run_key_map(template, template.parent.parent.parent.name)
    known_keys = {key for keys in allowed.values() for key in keys}
    included = set(include_optional)
    selected = []
    for occurrence in plan['recipes']:
        explicit = _literal_name(occurrence.get('keywords', dict()).get('name'))
        if explicit is not None:
            keys = [explicit]
            valid = [key for key in keys if key in known_keys]
        else:
            valid = allowed.get(occurrence['recipe'], [])
        if not valid:
            raise ValueError('Recipe occurrence has no reset-template run key')
        optional = occurrence.get('optional') is True
        occurrence_name = explicit or occurrence['recipe']
        if (optional and not every and occurrence_name not in included
                and valid[0] not in included):
            continue
        selected.append(valid[0])
    return selected


def _write_runfile(path: Path, manifest: dict, stage: str,
                   plan: dict, include_optional: List[str],
                   run_keys: Optional[List[str]] = None,
                   skip_done: bool = False) -> Path:
    """Create one stage run YAML with only classified recipe keys enabled.

    :param path: Workspace root.
    :param manifest: Validated onboarding manifest.
    :param stage: Guided stage identifier.
    :param plan: Source-derived APERO execution plan.
    :param include_optional: Optional recipe occurrence names to include.
    :param run_keys: Run only these steps of the stage (None: all selected
        steps); optional steps listed here are included.
    :param skip_done: Preprocessing only: skip the files a previous run
        already processed (apero_processing's SKIP_PP_EVERY).
    :return: Newly written workspace runfile path.
    """
    template = _template(manifest, PROCESSING_TEMPLATE[stage])
    run = yaml.safe_load(template.read_text(encoding='utf-8'))
    run['QUEUE_MODE'] = False
    run['TEST_RUN'] = False
    run['UPDATE_OBJ_DATABASE'] = False
    run['UPDATE_REJECT_DATABASE'] = False
    run['UPDATE_FILEINDEX_DATABASE'] = True
    run['UPDATE_IDATABASE_NAMES'] = ['raw', 'tmp', 'red']
    run['STOP_AT_EXCEPTION'] = True
    run['RUN_NAME'] = 'Onboarding {0}'.format(stage)
    run['CORES'] = 1
    run['RUN_RECIPES'] = {key: False for key in run.get('RUN_RECIPES', {})}
    run['SKIP_RECIPES'] = {key: False for key in run.get('SKIP_RECIPES', {})}
    # the profile mirrors the parent of the selected night, so sibling
    #    directories (e.g. an engineering flat directory) would otherwise be
    #    indexed and header-fixed as observation directories
    run['INCLUDE_OBS_DIRS'] = [Path(manifest['inputs']['raw_root']).name]

    if stage == 'preprocess':
        run['IDS'] = ['pp_seq_opt']
        run['RUN_RECIPES']['PP_EVERY'] = True
        run['SKIP_RECIPES']['PP_EVERY'] = bool(skip_done)
    else:
        run['IDS'] = [plan['recipes'][0]['sequence']]
        if run_keys is None:
            selected = _selected_run_keys(plan, template, include_optional)
        else:
            # every step of the stage, optional ones included (an optional
            #    step with its own run name, e.g. THERM_REFI, is not matched
            #    by its recipe name)
            available = _selected_run_keys(plan, template, [], every=True)
            if not run_keys or any(key not in available for key in run_keys):
                raise ValueError('Selected run key is unavailable')
            selected = [key for key in available if key in run_keys]
        for key in selected:
            if key not in run['RUN_RECIPES']:
                raise ValueError('Selected run key is unavailable')
            run['RUN_RECIPES'][key] = True

    output = path / 'runs' / (stage + '.yaml')
    output.parent.mkdir(mode=0o700, exist_ok=True)
    output.write_text(yaml.safe_dump(run, sort_keys=False), encoding='utf-8')
    return output


def _static_template_text(manifest: dict) -> str:
    """Read the static YAML template of the base instrument.

    :param manifest: Validated onboarding manifest.
    :return: Template text.
    """
    base = STATIC_TEMPLATE[manifest['base_instrument']]
    source = (_package_root() / 'tools' / 'module' / 'static' / 'yamls' /
              (base + '_static.yaml'))
    if not source.is_file():
        raise ValueError('Static template is unavailable')
    return source.read_text(encoding='utf-8')


def _static_template(manifest: dict) -> dict:
    """Load the static YAML template of the base instrument.

    :param manifest: Validated onboarding manifest.
    :return: Parsed static YAML template.
    """
    return yaml.safe_load(_static_template_text(manifest))


def _static_wave_groups(manifest: dict, wave: dict,
                        candidates: dict) -> List[dict]:
    """The static wavelength settings as parameter groups for the page.

    Each row is a TOOLS.STATIC.WAVE constant (name, dtype, description) with
    its value from the run yaml and its default from the static template.

    :param manifest: Validated onboarding manifest.
    :param wave: wavelength section of the run yaml.
    :param candidates: Lamp candidates (fibers: the extracted fibers).
    :return: [dict(group, rows)] in WAVE_GROUPS order.
    """
    source = (_package_root() / 'instruments' / 'default' /
              'constants.py').read_text(encoding='utf-8')
    records = discovery.inventory.inventory_registries(source, 'CDict')
    rows = {row['display_name']: row for row in discovery._registry_review(
        records, records, dict(), set(), groups={'TOOLS.STATIC.WAVE'})}
    template = _static_template(manifest)['wavelength']
    groups = []
    for group, names in WAVE_GROUPS:
        group_rows = []
        for name in names:
            key = name.lower()
            row = dict(rows[name])
            section = (wave, template) if key in WAVE_TOP_KEYS else (
                wave['coarse'], template['coarse'])
            row['value'] = section[0].get(key)
            row['default'] = section[1].get(key)
            if key == 'wave_fiber':
                row['options'] = list(candidates.get('fibers', []))
                row['default'] = (row['default'] if row['default'] in
                                  row['options'] else row['value'])
            elif key == 'fibers':
                row['default'] = list(candidates.get('fibers', []))
            elif key == 'independent':
                row['default'] = False
            for field in ('description', 'long_description'):
                row[field] = stage_parameters._plain_text(row.get(field))
            row['key'] = key
            group_rows.append(row)
        groups.append(dict(group=group, rows=group_rows))
    return groups


def _raw_groups(manifest: dict) -> Dict[str, List[str]]:
    """Group the reviewed raw files by their DPRTYPE.

    :param manifest: Validated onboarding manifest.
    :return: DPRTYPE (upper case) to raw file names.
    """
    raw_decision = manifest['steps'].get('raw', dict()).get('decision', {})
    classifications = raw_decision.get('classifications')
    if type(classifications) is not dict:
        raise ValueError('Approved raw classifications are required')
    groups: Dict[str, List[str]] = dict()
    for filename, dprtype in classifications.items():
        groups.setdefault(str(dprtype).upper(), []).append(filename)
    return groups


def _write_static_yaml(path: Path, manifest: dict,
                       overrides: Optional[dict] = None) -> Path:
    """Create detector-static YAML from the reviewed raw classifications.

    :param path: Workspace root.
    :param manifest: Validated onboarding manifest.
    :return: Workspace detector-static YAML path.
    """
    static = _static_template(manifest)
    groups = _raw_groups(manifest)
    static['inpath'] = manifest['inputs']['raw_root']
    static['mode'] = 'detector'
    dark_types = ('DARK_DARK', 'DARK_DARK_INT', 'DARK_DARK_TEL')
    static['files']['raw_dark_files'] = [
        filename for dprtype in dark_types
        for filename in groups.get(dprtype, [])]
    static['files']['raw_led_files'] = groups.get('LED_LED', [])
    static['files']['engineering_flat'] = None
    if overrides is not None:
        detector = overrides.get('detector', {})
        files = overrides.get('files', {})
        if type(detector) is not dict or type(files) is not dict:
            raise ValueError('Detector static overrides are invalid')
        allowed_detector = set(static.get('detector', {}))
        if any(key not in allowed_detector for key in detector):
            raise ValueError('Unknown detector static parameter')
        static['detector'].update(detector)
        for key, value in detector.items():
            if type(value) not in (int, float) or value < 0:
                raise ValueError('Invalid detector threshold')
            if key == 'flat_bin_size' and (type(value) is not int or value < 1):
                raise ValueError('Flat bin size must be a positive integer')
            if key == 'frac_flat_bad' and value > 1:
                raise ValueError('Flat bad-pixel fraction must be at most one')
        raw_decision = manifest['steps'].get('raw', {}).get('decision', {})
        classifications = raw_decision.get('classifications', {})
        dark_types = ('DARK_DARK', 'DARK_DARK_INT', 'DARK_DARK_TEL')
        for key in ('raw_dark_files', 'raw_led_files', 'engineering_flat'):
            if key not in files:
                continue
            value = files[key]
            if key == 'engineering_flat':
                if value is not None and type(value) is not str:
                    raise ValueError('Engineering flat is invalid')
                if value:
                    engineering = Path(value)
                    if not engineering.is_absolute():
                        engineering = Path(static['inpath']) / engineering
                    if not engineering.is_file() or engineering.is_symlink():
                        raise ValueError('Engineering flat is unavailable')
                static['files'][key] = value
                continue
            kinds = dark_types if key == 'raw_dark_files' else ('LED_LED',)
            allowed_files = {name for name, kind in classifications.items()
                             if kind in kinds}
            if type(value) is not list or any(
                    type(name) is not str or name not in allowed_files
                    for name in value):
                raise ValueError('Detector static files are invalid')
            static['files'][key] = value
        if not static['files']['raw_dark_files']:
            raise ValueError('Detector setup requires dark exposures')
        if (len(static['files']['raw_led_files']) < 3 and
                not static['files']['engineering_flat']):
            raise ValueError('Detector setup requires three LED_LED '
                             'exposures or an engineering flat')
    output = path / 'runs' / 'detector_static.yaml'
    output.parent.mkdir(mode=0o700, exist_ok=True)
    output.write_text(yaml.safe_dump(static, sort_keys=False), encoding='utf-8')
    return output


def _is_number(value: Any) -> bool:
    """Whether a JSON value is a finite real number (not a boolean).

    :param value: Value from the browser.
    :return: True for a finite int or float.
    """
    return type(value) in (int, float) and value == value and abs(
        value) != float('inf')


def _extracted_fibers(red_root: Path, night: str, hc_file: str,
                      fp_file: str) -> List[str]:
    """Fibers with both the HC and the FP quick-look extraction on disk.

    :param red_root: Reduced-data directory of the onboarding profile.
    :param night: Observation directory of the lamp extraction.
    :param hc_file: Raw HC file name.
    :param fp_file: Raw FP file name.
    :return: Sorted fiber names.
    """
    folder = red_root / night
    if not folder.is_dir():
        return []
    fibers = []
    prefix = Path(hc_file).name.replace('.fits', '_pp_q2dsff_')
    for item in sorted(folder.glob(prefix + '*.fits')):
        fiber = item.name[len(prefix):-len('.fits')]
        fp_name = Path(fp_file).name.replace(
            '.fits', '_pp_q2dsff_{0}.fits'.format(fiber))
        if fiber and (folder / fp_name).is_file():
            fibers.append(fiber)
    return fibers


def _ensure_hc_catalogue(assets_root: Path) -> Path:
    """Make sure the onboarding profile holds the static HC catalogue.

    The catalogue is a lab line list (UNe, Redman et al. 2011) covering
    every supported base instrument. A profile without it gets the
    packaged copy, so the stage never downloads into the raw directory.

    :param assets_root: Asset directory of the onboarding profile.
    :return: Catalogue path inside the profile.
    """
    target = assets_root / 'calib' / HC_CATALOGUE
    if target.is_file():
        return target
    source = _package_root() / 'apero-assets' / 'spirou' / 'calib' / (
        HC_CATALOGUE)
    if not source.is_file():
        raise ValueError('Static HC catalogue is unavailable')
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return target


def _wave_coarse(template: dict, values: Any) -> dict:
    """Validate solver setting overrides against the template.

    :param template: Template wavelength.coarse settings.
    :param values: Browser overrides.
    :return: Validated overrides.
    """
    if type(values) is not dict or any(key not in template for key in values):
        raise ValueError('Static wavelength setting is unknown')
    for key, value in values.items():
        if key == 'fill':
            valid = type(value) is bool
        elif key in ('cavity_mm', 'resolution') and value is None:
            valid = True
        elif key == 'cavity_mm':
            valid = (type(value) is list and len(value) == 2 and
                     all(_is_number(item) and item > 0 for item in value)
                     and value[0] < value[1])
        elif key == 'sign':
            valid = value in (-1, 0, 1) and type(value) is int
        elif key in WAVE_INT_KEYS:
            valid = type(value) is int and value >= 0
        else:
            valid = _is_number(value) and value > 0
        if key in ('n_hc_search', 'n_hc_fit', 'n_probes', 'wave_deg'):
            valid = valid and value >= 1
        if not valid:
            raise ValueError('Static wavelength setting is invalid')
    return dict(values)


def _wave_fixes(values: Any, fibers: List[str]) -> dict:
    """Validate the per-fiber fixes of the static wavelength solution.

    :param values: Browser fixes: {fiber: {excluded, forced_m,
                   forced_offset, cavity_override}}.
    :param fibers: Fibers being solved.
    :return: Validated fixes (empty fibers removed).
    """
    if type(values) is not dict:
        raise ValueError('Static wavelength fixes are invalid')
    result = dict()
    for fiber, fixes in values.items():
        if fiber not in fibers or type(fixes) is not dict or any(
                key not in WAVE_FIX_KEYS for key in fixes):
            raise ValueError('Static wavelength fixes are invalid')
        excluded = fixes.get('excluded') or []
        forced = fixes.get('forced_m') or dict()
        offset = fixes.get('forced_offset') or 0
        override = fixes.get('cavity_override')
        valid = (type(excluded) is list and
                 all(type(item) is int and item >= 0 for item in excluded)
                 and type(forced) is dict and type(offset) is int and
                 (override is None or (_is_number(override)
                                       and override > 0)))
        if valid:
            for order, mval in forced.items():
                valid = valid and (type(order) is str and order.isdigit()
                                   and type(mval) is int and mval > 0)
        if not valid:
            raise ValueError('Static wavelength fixes are invalid')
        clean = dict(excluded=sorted(set(excluded)),
                     forced_m={order: forced[order] for order in
                               sorted(forced, key=int)},
                     forced_offset=offset, cavity_override=override)
        if clean['excluded'] or clean['forced_m'] or override is not None:
            result[fiber] = clean
    return result


def _write_static_wave_yaml(path: Path, manifest: dict, data_root: Path,
                            overrides: Optional[dict] = None) -> dict:
    """Create the static wavelength YAML from the extracted lamps.

    The HC and FP were extracted by the extract_lamps stage (observation
    directory = raw directory name); the catalogue comes from the profile.

    :param path: Workspace root.
    :param manifest: Validated onboarding manifest.
    :param data_root: Data directory of the onboarding profile.
    :param overrides: dict(files=dict(raw_hc_file, raw_fp_file),
                      wavelength=dict(wave_fiber, fibers, independent,
                      coarse, fixes)) from the browser, or None.
    :return: dict(runfile, candidates).
    """
    static = _static_template(manifest)
    groups = _raw_groups(manifest)
    raw_root = manifest['inputs']['raw_root']
    night = Path(raw_root).name
    red_root = data_root / 'red'
    candidates = dict(
        raw_hc_file=sorted(name for kind in WAVE_HC_TYPES
                           for name in groups.get(kind, [])),
        raw_fp_file=sorted(name for kind in WAVE_FP_TYPES
                           for name in groups.get(kind, [])))
    # the combined extractions of extract_lamps come first (the default)
    combined = combined_lamps(Path(path))
    for key, info in combined.items():
        candidates[key] = [info['name']] + [
            name for name in candidates[key] if name != info['name']]
    if overrides is None:
        overrides = dict()
    if type(overrides) is not dict:
        raise ValueError('Static wavelength overrides are invalid')
    files = overrides.get('files', dict())
    wave = overrides.get('wavelength', dict())
    if (type(files) is not dict or type(wave) is not dict or
            any(key not in WAVE_OPTION_KEYS for key in wave) or
            any(key not in candidates for key in files)):
        raise ValueError('Static wavelength overrides are invalid')
    # the lamp pair: chosen, else the first pair with an extraction
    chosen = dict()
    for key, names in candidates.items():
        if key in files:
            if files[key] not in names:
                raise ValueError('Static wavelength files are invalid')
            chosen[key] = [files[key]]
        else:
            chosen[key] = names
    pairs = [(hc_file, fp_file) for hc_file in chosen['raw_hc_file']
             for fp_file in chosen['raw_fp_file']
             if _extracted_fibers(red_root, night, hc_file, fp_file)]
    if not pairs:
        raise ValueError('Wavelength setup requires extracted HC and FP '
                         'exposures')
    hc_file, fp_file = pairs[0]
    extracted = _extracted_fibers(red_root, night, hc_file, fp_file)
    wparams = static['wavelength']
    fibers = wave.get('fibers', extracted)
    if (type(fibers) is not list or not fibers or
            any(fiber not in extracted for fiber in fibers) or
            len(set(fibers)) != len(fibers)):
        raise ValueError('Static wavelength fibers are invalid')
    wave_fiber = wave.get('wave_fiber', wparams['wave_fiber'])
    if wave_fiber not in fibers:
        if 'wave_fiber' in wave:
            raise ValueError('Static wavelength reference fiber is invalid')
        wave_fiber = fibers[0]
    independent = wave.get('independent', False)
    if type(independent) is not bool:
        raise ValueError('Static wavelength overrides are invalid')
    wave_domain = wave.get('wave_domain', wparams['wave_domain'])
    if (type(wave_domain) is not list or len(wave_domain) != 2 or
            not all(_is_number(item) and item > 0 for item in wave_domain) or
            wave_domain[0] >= wave_domain[1]):
        raise ValueError('Static wavelength domain is invalid')
    wave_approx = wave.get('wave_approx', wparams['wave_approx'])
    if not _is_number(wave_approx) or wave_approx < 0:
        raise ValueError('Static wavelength domain margin is invalid')
    wparams['coarse'].update(_wave_coarse(wparams['coarse'],
                                          wave.get('coarse', dict())))
    wparams['fixes'] = _wave_fixes(wave.get('fixes', dict()), fibers)
    _ensure_hc_catalogue(data_root / 'assets')
    static['inpath'] = raw_root
    static['mode'] = 'wavelength'
    static['files']['raw_hc_file'] = hc_file
    static['files']['raw_fp_file'] = fp_file
    wparams.update(run_generate_hc_catalogue=False, run_generate_night=False,
                   night_dir=night, remove_processed=False,
                   wave_fiber=wave_fiber, fibers=list(fibers),
                   independent=independent, wave_domain=list(wave_domain),
                   wave_approx=wave_approx)
    output = path / 'runs' / 'static_wave.yaml'
    output.parent.mkdir(mode=0o700, exist_ok=True)
    output.write_text(yaml.safe_dump(static, sort_keys=False), encoding='utf-8')
    candidates['fibers'] = extracted
    # the page names a combined extraction by its number of exposures
    candidates['combined'] = {info['name']: info['count']
                              for info in combined.values()}
    return dict(runfile=output, candidates=candidates)


def stage_steps(stage: str) -> List[dict]:
    """List the checkpointable steps of a stage.

    The steps come from the recipe module that runs them, so the keys and
    labels always match the recorded progress steps.

    :param stage: Guided execution stage.
    :return: dict(key, label) in run order (empty when not checkpointed).
    """
    if stage == 'detector_static':
        info = static_steps.detector_step_info()
    elif stage == 'static_wave':
        info = static_steps.wavelength_step_info()
    else:
        return []
    return [dict(key=key, label=label) for key, label, _ in info]


def processing_steps(manifest: dict, stage: str) -> List[dict]:
    """List the recipe steps of a processing stage (run one or several).

    :param manifest: Validated onboarding manifest.
    :param stage: Guided execution stage.
    :return: dict(key, recipe, optional) in run order (empty for stages that
        are not run by apero_processing as separate recipe steps).
    """
    if stage == 'preprocess':
        return [dict(key='PP_EVERY', recipe='apero_preprocess',
                     optional=False)]
    if stage == 'extract_lamps':
        return [dict(key=step['key'], recipe=step['recipe'],
                     optional=False, files=len(step['files']))
                for step in lamp_steps(manifest)]
    if stage not in execution.SEQUENCE_STAGES:
        return []
    stage_plan = execution.plan(manifest, stage)
    template = _template(manifest, PROCESSING_TEMPLATE[stage])
    allowed = _run_key_map(template, template.parent.parent.parent.name)
    steps = []
    for occurrence in stage_plan['recipes']:
        explicit = _literal_name(occurrence.get('keywords', dict()).get(
            'name'))
        keys = [explicit] if explicit else allowed.get(occurrence['recipe'],
                                                       [])
        if not keys or any(step['key'] == keys[0] for step in steps):
            continue
        steps.append(dict(key=keys[0], recipe=occurrence['recipe'],
                          optional=occurrence.get('optional') is True))
    return steps


def lamp_steps(manifest: dict) -> List[dict]:
    """The combined lamp extractions of the extract_lamps stage.

    :param manifest: Validated onboarding manifest.
    :return: dict(key, recipe, files) per lamp with raw files (files: the
        raw basenames of the night combined by that step).
    """
    available = set(preprocess_files(manifest))
    groups = _raw_groups(manifest)
    steps = []
    for key, kinds in lamp_extract.STEPS:
        names = sorted(name for kind in kinds for name in groups.get(kind, [])
                       if name in available)
        if names:
            steps.append(dict(key=key, recipe='apero_extract', files=names))
    return steps


def lamp_outputs_file(root: Path) -> Path:
    """The record of the combined lamp extractions (static_wave reads it).

    :param root: Resolved workspace root.
    :return: Path of the JSON record.
    """
    return root / 'runs' / 'extract_lamps_outputs.json'


def _write_lamp_spec(root: Path, manifest: dict, data_root: Path,
                     run_keys: Optional[List[str]]) -> Path:
    """Write the specification of a combined lamp extraction run.

    :param root: Resolved workspace root.
    :param manifest: Validated onboarding manifest.
    :param data_root: Profile data directory.
    :param run_keys: Steps to run (None: all).
    :return: Specification path (lamp_extract.py input).
    :raises ValueError: For an unknown step or missing preprocessed files.
    """
    night = Path(manifest['inputs']['raw_root']).name
    steps = lamp_steps(manifest)
    keys = [step['key'] for step in steps]
    if run_keys is None:
        run_keys = keys
    if not run_keys or any(key not in keys for key in run_keys):
        raise ValueError('Selected run key is unavailable')
    chosen = []
    for step in steps:
        if step['key'] not in run_keys:
            continue
        files = [_pp_output(data_root, night, name).name
                 for name in step['files']
                 if _pp_output(data_root, night, name).is_file()]
        if not files:
            raise ValueError('Lamp extraction requires preprocessed files')
        chosen.append(dict(key=step['key'], files=files))
    output = root / 'runs' / 'extract_lamps.json'
    output.parent.mkdir(mode=0o700, exist_ok=True)
    output.write_text(json.dumps(dict(
        instrument=manifest['base_instrument'], obs_dir=night,
        red=str(data_root / 'red'), arguments=dict(quicklook=True),
        steps=chosen,
        outputs=str(lamp_outputs_file(root))), indent=1), encoding='utf-8')
    return output


def combined_lamps(root: Path) -> Dict[str, Dict[str, Any]]:
    """The combined lamp extractions on record, as static_wave inputs.

    A combined extraction is named <checksum>..._pp_q2dsff_<fiber>.fits;
    static_wave finds an extraction from a raw name (raw .fits replaced by
    _pp_q2dsff_<fiber>.fits), so the combined one is given as <stem>.fits.

    :param root: Resolved workspace root.
    :return: {raw_hc_file|raw_fp_file: dict(name, count)}.
    """
    try:
        record = json.loads(lamp_outputs_file(root).read_text(
            encoding='utf-8'))
    except (OSError, ValueError):
        return dict()
    targets = dict(HC_COMBINED='raw_hc_file', FP_COMBINED='raw_fp_file')
    result = dict()
    for step in (record.get('steps') if type(record) is dict else None) or []:
        if (type(step) is not dict or not step.get('success')
                or step.get('key') not in targets):
            continue
        for output in step.get('outputs') or []:
            name = Path(str(output)).name
            match = re.match(r'^(.+)_pp_q2dsff_[A-Za-z0-9]+\.fits$', name)
            if match and Path(name).name == name:
                result[targets[step['key']]] = dict(
                    name=match.group(1) + '.fits',
                    count=len(step.get('files') or []))
                break
    return result


def preprocess_files(manifest: dict) -> List[str]:
    """The raw files of the selected night that preprocessing runs on.

    :param manifest: Validated onboarding manifest.
    :return: Sorted basenames of the classified raw files of the night.
    """
    raw_root = Path(manifest['inputs']['raw_root'])
    decision = manifest['steps'].get('raw', dict()).get('decision', dict())
    ignored = set(decision.get('ignored') or [])
    names = [name for name in (decision.get('classifications') or dict())
             if Path(name).name == name and name not in ignored
             and (raw_root / name).is_file()]
    return sorted(names)


def _pp_output(data_root: Path, night: str, name: str) -> Path:
    """The preprocessed file of one raw file.

    :param data_root: Profile data directory.
    :param night: Observation directory.
    :param name: Raw file basename.
    :return: Path of its _pp file (it may not exist).
    """
    stem = name[:-len('.fits')] if name.endswith('.fits') else name
    return data_root / 'tmp' / night / (stem + '_pp.fits')


def preprocess_file_log(data_root: Path, name: str,
                        limit: int = 5000) -> Optional[Path]:
    """The newest recipe log of the run on one raw file.

    apero_processing writes one log per run (log/processing/<group>/<night>);
    its argument listing names the input file ('--FILES[0]: [DRS_RAW] name').

    :param data_root: Profile data directory.
    :param name: Raw file basename.
    :param limit: Number of the newest logs searched.
    :return: Path of the log, or None if no log names the file.
    """
    pattern = re.compile(r'--FILES\[\d+\]:\s+\[[A-Z_]+\]\s+' +
                         re.escape(name) + r'\s*$', re.MULTILINE)
    logs = []
    for folder in ('processing', 'recipe'):
        root = data_root / 'log' / folder
        if root.is_dir() and not root.is_symlink():
            logs.extend(path for path in root.rglob('*.log')
                        if path.is_file() and not path.is_symlink())
    logs.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    for path in logs[:limit]:
        # the argument listing is near the start of the log
        with open(path, 'rb') as stream:
            head = stream.read(64 * 1024).decode('utf-8', errors='replace')
        if pattern.search(head):
            return path
    return None


def step_logs(data_root: Path, instrument: str, step: dict,
              limit: int = 20) -> List[Path]:
    """The recipe logs of the latest run of one processing step.

    apero_processing writes one log per recipe run, named
    ``<id>_<recipe>_<instrument>.log``; a step's logs are those of its
    recipe written during its latest run.

    :param data_root: Profile data directory.
    :param instrument: Base instrument name.
    :param step: Processing step state (recipe, started, finished).
    :param limit: Maximum number of logs returned.
    :return: Log paths, newest first (empty if the step never ran).
    """
    started = step.get('started')
    if type(started) not in (int, float):
        return []
    finished = step.get('finished')
    # a log is written until its recipe ends (a little after the run's
    #    recorded end is allowed)
    end = finished + 60 if type(finished) in (int, float) else None
    logs = []
    for folder in ('processing', 'recipe'):
        root = data_root / 'log' / folder
        if not root.is_dir() or root.is_symlink():
            continue
        for path in root.rglob('*.log'):
            if not path.is_file() or path.is_symlink():
                continue
            name = path.stem.split('_', 1)[-1]
            if stage_parameters._recipe_name(name, instrument) != \
                    step.get('recipe'):
                continue
            mtime = path.stat().st_mtime
            if mtime < started or (end is not None and mtime > end):
                continue
            logs.append((mtime, path))
    logs.sort(reverse=True)
    return [path for _, path in logs[:limit]]


def preprocess_file_states(manifest: dict, data_root: Path) -> List[dict]:
    """The raw files of preprocessing with the state of their output.

    :param manifest: Validated onboarding manifest.
    :param data_root: Profile data directory.
    :return: dict(key, file, kind, status) in file order (kind: the raw
        classification); status is pending,
        queued (in the running attempt, not made yet), complete or stale
        (made before the preprocessing constants were changed). The page
        marks the running and failed files from the progress steps.
    """
    files = preprocess_files(manifest)
    kinds = manifest['steps'].get('raw', dict()).get('decision', dict()).get(
        'classifications') or dict()
    night = Path(manifest['inputs']['raw_root']).name
    record = manifest['outputs'].get('attempts', {}).get('preprocess', {})
    history = record.get('history') or []
    saved = manifest['outputs'].get('stage_parameters') or dict()
    output = []
    for name in files:
        target = _pp_output(data_root, night, name)
        made = target.stat().st_mtime if target.is_file() else None
        status = 'complete' if made is not None else 'pending'
        for entry in reversed(history):
            prepared = entry.get('prepared') or dict()
            # attempts before file selection ran every file
            chosen = prepared.get('files')
            if chosen is not None and name not in chosen:
                continue
            if 'PP_EVERY' not in (prepared.get('run_keys') or []):
                continue
            if entry.get('status') == 'prepared':
                continue
            started = entry.get('started')
            fresh = (made is not None and type(started) in (int, float)
                     and made >= started)
            if entry.get('status') == 'running':
                status = 'complete' if fresh else 'queued'
                break
            # (a failed run keeps the earlier state of the files it did not
            #    make: the failed file is named by its progress step)
            if made is not None:
                used = prepared.get('parameters') or dict()
                names = set(used) | set(saved)
                if any(used.get(item) != saved.get(item) for item in names
                       if stage_parameters.reads(
                           'apero_preprocess', manifest['base_instrument'],
                           item)):
                    status = 'stale'
            break
        output.append(dict(key=name, file=name, status=status,
                           kind=kinds.get(name)))
    return output


def processing_step_states(manifest: dict, stage: str) -> List[dict]:
    """The recipe steps of a processing stage with their latest result.

    :param manifest: Validated onboarding manifest.
    :param stage: Guided execution stage.
    :return: dict(key, recipe, optional, groups, status, attempt) in run
        order; status is pending, running, complete, failed or stale (ran
        before its constants were changed).
    """
    steps = processing_steps(manifest, stage)
    record = manifest['outputs'].get('attempts', {}).get(stage, {})
    history = record.get('history') or []
    saved = manifest['outputs'].get('stage_parameters') or dict()
    instrument = manifest['base_instrument']
    output = []
    for step in steps:
        groups = stage_parameters.recipe_groups(step['recipe'], instrument)
        state = dict(step, groups=groups, status='pending', attempt=None,
                     started=None, finished=None)
        for entry in reversed(history):
            prepared = entry.get('prepared') or dict()
            if step['key'] not in (prepared.get('run_keys') or []):
                continue
            status = entry.get('status')
            state['attempt'] = entry.get('attempt_id')
            # the time window of that run (its plots and logs)
            state['started'] = entry.get('started')
            state['finished'] = entry.get('finished')
            if status == 'running':
                state['status'] = 'running'
            elif status == 'failed':
                state['status'] = 'failed'
            elif status == 'finished':
                used = prepared.get('parameters') or dict()
                names = set(used) | set(saved)
                changed = any(used.get(name) != saved.get(name)
                              for name in names
                              if stage_parameters.reads(step['recipe'],
                                                        instrument, name))
                state['status'] = 'stale' if changed else 'complete'
            break
        output.append(state)
    return output


def checkpoint_root(root: Path, stage: str) -> Path:
    """Get the checkpoint directory of one stage.

    :param root: Resolved workspace root.
    :param stage: Guided execution stage.
    :return: Directory holding one sub-directory per attempt.
    """
    return root / 'checkpoints' / stage


def list_stage_checkpoints(root: Path, stage: str) -> List[dict]:
    """List the saved checkpoints of every attempt of a stage.

    :param root: Resolved workspace root.
    :param stage: Guided execution stage.
    :return: dict(id, attempt, step, created) newest attempt first.
    """
    base = checkpoint_root(root, stage)
    found = []
    if not base.is_dir() or base.is_symlink():
        return found
    attempts = [item for item in base.iterdir()
                if item.name.isdigit() and item.is_dir()
                and not item.is_symlink()]
    for attempt in sorted(attempts, key=lambda item: -int(item.name)):
        for entry in checkpoint.list_checkpoints(str(attempt)):
            found.append(dict(id='{0}/{1}'.format(attempt.name,
                                                  entry['step']),
                              attempt=attempt.name, step=entry['step'],
                              created=entry['created']))
    return found


def attempt_is_partial(manifest: dict, stage: str) -> bool:
    """Whether the latest prepared attempt stops before the last step.

    :param manifest: Validated onboarding manifest.
    :param stage: Guided execution stage.
    :return: True when the attempt cannot produce every stage output.
    """
    attempts = manifest['outputs'].get('attempts') or dict()
    prepared = attempts.get(stage, dict()).get('prepared') or dict()
    info = prepared.get('checkpoint')
    if type(info) is not dict or not info.get('stop'):
        return False
    steps = stage_steps(stage)
    return not steps or info['stop'] != steps[-1]['key']


def _checkpoint_environment(root: Path, stage: str, attempt_id: str,
                            controls: Any) -> Dict[str, str]:
    """Validate checkpoint controls and build their environment.

    :param root: Resolved workspace root.
    :param stage: Guided execution stage.
    :param attempt_id: Identifier of the attempt being prepared.
    :param controls: dict(resume=<checkpoint id or None>,
                     stop=<step key or None>) from the browser, or None.
    :return: Environment variables for aperocore.checkpoint.
    :raises ValueError: For an unknown step or checkpoint.
    """
    if stage not in CHECKPOINT_STAGES:
        return dict()
    if controls is None:
        controls = dict()
    if type(controls) is not dict:
        raise ValueError('Checkpoint controls are invalid')
    base = checkpoint_root(root, stage)
    environment = {checkpoint.ENV_DIR: str(base / attempt_id),
                   checkpoint.ENV_STORE: str(base / checkpoint.STORE_NAME)}
    keys = [step['key'] for step in stage_steps(stage)]
    stop = controls.get('stop')
    if stop is not None:
        if type(stop) is not str or stop not in keys:
            raise ValueError('Unknown checkpoint step')
        environment[checkpoint.ENV_STOP] = stop
    resume = controls.get('resume')
    if resume is not None:
        match = CHECKPOINT_ID.match(resume) if type(resume) is str else None
        if match is None or match.group(2) not in keys:
            raise ValueError('Unknown checkpoint')
        folder = base / match.group(1) / match.group(2)
        if (not (folder / checkpoint.META_FILE).is_file()
                or folder.is_symlink() or base.is_symlink()
                or base.resolve() not in folder.resolve().parents):
            raise ValueError('Unknown checkpoint')
        if stop is not None and keys.index(stop) <= keys.index(
                match.group(2)):
            raise ValueError('Stop step must follow the checkpoint')
        environment[checkpoint.ENV_RESUME] = str(folder.resolve())
    return environment


def save_stage_parameters(path: workspace.PathValue,
                          protected_roots: List[workspace.PathValue],
                          stage: str, values: Any) -> dict:
    """Save tuned constants of a processing stage (profile and scaffold).

    :param path: Existing onboarding workspace.
    :param protected_roots: Roots protecting workspace access.
    :param stage: Guided execution stage.
    :param values: {group.name: value} edited on the stage page.
    :return: The saved set {group.name: value} (all stages).
    :raises ValueError: If a name or value is invalid.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    steps = processing_steps(manifest, stage)
    previous = dict(manifest['outputs'].get('stage_parameters') or dict())
    saved = stage_parameters.updated(manifest, steps, values)
    if saved == previous:
        return saved
    rows = stage_parameters.scaffold_rows(manifest, steps, previous, saved)
    outputs = dict(manifest['outputs'])
    outputs['stage_parameters'] = saved
    workspace.update_manifest(path, protected_roots, manifest['revision'],
                              dict(outputs=outputs))
    # the new instrument keeps the tuned values
    if rows and manifest['outputs'].get('scaffold', {}).get('directory'):
        scaffold.apply_registry_values(path, protected_roots, 'constants',
                                       rows)
    return saved


def prepare(path: workspace.PathValue,
            protected_roots: List[workspace.PathValue],
            stage: str, include_optional: Optional[List[str]] = None,
            stage_options: Optional[dict] = None) -> dict:
    """Create an isolated profile and one allowlisted stage command.

    :param path: Existing onboarding workspace.
    :param protected_roots: Roots protecting profile and workspace access.
    :param stage: Guided execution stage.
    :param include_optional: Explicit optional occurrence names to enable.
    :return: JSON command, environment, runfile and profile provenance.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    state = controller.progress(path, protected_roots)
    visible = {item['id']: item for item in state['steps']}
    if stage not in visible or not visible[stage]['can_complete']:
        raise ValueError('Stage is not ready for execution')
    if stage not in execution.EXECUTION_STAGES:
        raise ValueError('Unsupported execution stage')
    if type(include_optional) is not list:
        include_optional = []
    if any(type(item) is not str for item in include_optional):
        raise ValueError('Optional occurrences must be strings')
    run_keys = None
    if type(stage_options) is dict:
        run_keys = stage_options.get('run_keys')
        if run_keys is not None and (type(run_keys) is not list or any(
                type(key) is not str for key in run_keys)):
            raise ValueError('Stage steps must be a list of run keys')
        # tuned constants: saved first, so the profile written below (and
        #    the scaffold) use them for this run
        if stage_options.get('parameters') is not None:
            save_stage_parameters(path, protected_roots, stage,
                                  stage_options['parameters'])
    profile_info = profile.ensure_profile(path, protected_roots)
    manifest = workspace.load_manifest(path, protected_roots)
    stage_plan = execution.plan(manifest, stage)
    root = Path(path).resolve(strict=True)
    previous = manifest['outputs'].get('attempts') or dict()
    attempt_id = str(len(previous.get(stage, dict()).get('history') or []) + 1)
    controls = None
    if type(stage_options) is dict:
        controls = stage_options.get('checkpoint')
    checkpoint_env = _checkpoint_environment(root, stage, attempt_id,
                                             controls)
    # the validated controls shown with the attempt (None: no checkpoints)
    checkpoint_info = None
    if checkpoint_env:
        checkpoint_info = dict(
            resume=(controls.get('resume')
                    if checkpoint.ENV_RESUME in checkpoint_env else None),
            stop=checkpoint_env.get(checkpoint.ENV_STOP),
            save_dir=checkpoint_env[checkpoint.ENV_DIR])

    wave_setup = None
    if stage in ('detector_static', 'static_wave'):
        static_options = None
        if type(stage_options) is dict:
            static_options = stage_options.get('static_config')
        if stage == 'detector_static':
            runfile = _write_static_yaml(root, manifest, static_options)
            mode = 'detector'
        else:
            wave_setup = _write_static_wave_yaml(
                root, manifest, Path(profile_info['data']), static_options)
            runfile = wave_setup['runfile']
            mode = 'wavelength'
        script = (_package_root() / 'tools' / 'recipes' / 'dev' /
                  'apero_static.py')
        command = [sys.executable, str(script), str(runfile),
                   '--mode', mode, '--plot', '1']
        stdin_text = 'n\n' * 64
    elif stage == 'extract_lamps':
        # combined HC and FP extractions (lamp_extract.py, not
        #    apero_processing: an apero_extract run takes one file there)
        runfile = _write_lamp_spec(root, manifest,
                                   Path(profile_info['data']), run_keys)
        script = Path(lamp_extract.__file__)
        # (-P: the workspace, the job's directory, is not on sys.path)
        command = [sys.executable, '-P', '-m', lamp_extract.__name__,
                   str(runfile)]
        stdin_text = None
    else:
        if stage not in PROCESSING_TEMPLATE:
            raise ValueError('No processing template for this stage')
        files = None
        skip_done = False
        if stage == 'preprocess':
            if run_keys is not None and run_keys != ['PP_EVERY']:
                raise ValueError('Selected run key is unavailable')
            run_keys = None
            # raw files to preprocess: one file (apero_processing's
            #    --filename), the files not yet processed (skip the done
            #    ones) or all of them (None)
            files = None
            if type(stage_options) is dict:
                files = stage_options.get('files')
            available = preprocess_files(manifest)
            if files is not None:
                if (type(files) is not list or not files or any(
                        name not in available for name in files)):
                    raise ValueError('Selected raw file is unavailable')
                files = [name for name in available if name in files]
                if len(files) == len(available):
                    files = None
                elif len(files) > 1:
                    skip_done = True
        runfile = _write_runfile(root, manifest, stage, stage_plan,
                                 include_optional, run_keys, skip_done)
        script = (_package_root() / 'tools' / 'recipes' / 'bin' /
                  'apero_processing.py')
        command = [sys.executable, str(script), str(runfile)]
        if files is not None and len(files) == 1:
            stem = files[0][:-len('.fits')] if files[0].endswith(
                '.fits') else files[0]
            command.append('--filename={0}'.format(stem))
        stdin_text = None

    if not script.is_file():
        raise ValueError('APERO execution script is unavailable')
    plot_dir = root / 'plots' / stage
    progress_file = root / 'progress' / (stage + '.jsonl')
    log_dir = root / 'jobs'
    for directory in (plot_dir, progress_file.parent, log_dir):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)

    environment = dict(DRS_UCONFIG=profile_info['config'],
                       APERO_ONBOARDING='1', MPLBACKEND='Agg',
                       APERO_PROGRESS_FILE=str(progress_file),
                       APERO_PROGRESS_LOG_MARKERS='1',
                       APERO_QUEUE_PROGRESS='1', APERO_QUEUE_PLOTS='1',
                       APEROCORE_PLOT_STREAM_DIR=str(plot_dir))
    environment.update(checkpoint_env)
    if stage not in CHECKPOINT_STAGES and stage != 'preprocess':
        # every debug plot too, one order per looped plot (the page redraws
        #    the other orders from the saved inputs, see loop_replay); the
        #    static stages draw their own per-fiber summary plots and every
        #    preprocessing debug plot has a summary twin
        environment[loop_replay.ENV_STREAM_DEBUG] = '1'
    result = dict(stage=stage, command=command,
                  display=shlex.join(command), environment=environment,
                  runfile=str(runfile), profile=profile_info,
                  progress_file=str(progress_file), log_dir=str(log_dir),
                  plot_dir=str(plot_dir), stdin_text=stdin_text,
                  plan=stage_plan, checkpoint=checkpoint_info)
    if stage in PROCESSING_TEMPLATE:
        # the steps this attempt runs and the tuned constants it used (the
        #    page shows which steps ran with older parameters)
        document = yaml.safe_load(Path(runfile).read_text(encoding='utf-8'))
        result['run_keys'] = [key for key, value in document.get(
            'RUN_RECIPES', dict()).items() if value is True]
        result['parameters'] = dict(workspace.load_manifest(
            path, protected_roots)['outputs'].get('stage_parameters') or {})
    if stage == 'extract_lamps':
        result['run_keys'] = [step['key'] for step in json.loads(
            Path(runfile).read_text(encoding='utf-8'))['steps']]
        result['parameters'] = dict(workspace.load_manifest(
            path, protected_roots)['outputs'].get('stage_parameters') or {})
    if stage == 'preprocess':
        # the raw files this attempt runs (None: all of them)
        result['files'] = files
    if stage == 'detector_static':
        result['static_config'] = yaml.safe_load(
            Path(runfile).read_text(encoding='utf-8'))
        raw_decision = manifest['steps']['raw']['decision']
        classifications = raw_decision['classifications']
        result['static_config']['candidates'] = dict(
            raw_dark_files=[name for name, kind in classifications.items()
                            if kind in ('DARK_DARK', 'DARK_DARK_INT',
                                        'DARK_DARK_TEL')],
            raw_led_files=[name for name, kind in classifications.items()
                           if kind == 'LED_LED'])
        constant_source = (_package_root() / 'instruments' / 'default' /
                           'constants.py').read_text(encoding='utf-8')
        records = discovery.inventory.inventory_registries(constant_source,
                                                            'CDict')
        fields = discovery._registry_fields(records)
        parameter_info = dict()
        for key in result['static_config']['detector']:
            definition = fields.get((key.upper(), 'TOOLS.STATIC'), {})
            parameter_info[key] = {
                name: discovery._literal(definition.get(name))
                for name in ('description', 'long_description', 'dtype',
                             'minimum', 'maximum')}
            # the full constant name (its anchor in the documentation)
            parameter_info[key]['name'] = 'TOOLS.STATIC.' + key.upper()
        result['static_config']['parameter_info'] = parameter_info
    elif stage == 'static_wave':
        config = yaml.safe_load(Path(runfile).read_text(encoding='utf-8'))
        result['static_config'] = dict(
            files={key: config['files'][key]
                   for key in ('raw_hc_file', 'raw_fp_file')},
            wavelength={key: config['wavelength'][key]
                        for key in WAVE_OPTION_KEYS},
            candidates=wave_setup['candidates'],
            groups=_static_wave_groups(manifest, config['wavelength'],
                                       wave_setup['candidates']))
    outputs = dict(manifest['outputs'])
    attempts = dict(outputs.get('attempts') or dict())
    history = list(attempts.get(stage, dict()).get('history') or [])
    attempt = dict(prepared=result, status='prepared', started=None,
                   finished=None, returncode=None, attempt_id=attempt_id)
    history.append(attempt)
    attempts[stage] = dict(prepared=result, status='prepared',
                           attempt_id=attempt['attempt_id'],
                           history=history)
    outputs['attempts'] = attempts
    current = workspace.load_manifest(path, protected_roots)
    workspace.update_manifest(path, protected_roots, current['revision'],
                              dict(outputs=outputs))
    return result


def run_sync(prepared: dict) -> dict:
    """Run one prepared stage synchronously for the headless CLI.

    :param prepared: Output from :func:`prepare` with a validated command.
    :return: Return code and private workspace log path.
    """
    full_env = dict(os.environ)
    full_env['PYTHONUNBUFFERED'] = '1'
    full_env.update(prepared['environment'])
    log_path = Path(prepared['log_dir']) / (prepared['stage'] + '-cli.log')
    with log_path.open('a', encoding='utf-8') as logfile:
        process_args = dict(stdout=logfile, stderr=subprocess.STDOUT,
                            cwd=Path(prepared['runfile']).parent.parent,
                            env=full_env)
        if prepared.get('stdin_text'):
            process_args['input'] = prepared['stdin_text']
        else:
            process_args['stdin'] = subprocess.DEVNULL
        process = subprocess.run(prepared['command'], text=True, check=False,
                                 **process_args)
    return dict(stage=prepared['stage'], returncode=process.returncode,
                log=str(log_path), command=prepared['display'])


def record_attempt(path: workspace.PathValue,
                   protected_roots: List[workspace.PathValue],
                   stage: str, status: str,
                   returncode: Optional[int] = None) -> dict:
    """Record an attempt state without marking its stage reviewed or complete.

    :param path: Existing onboarding workspace.
    :param protected_roots: Protected roots for workspace access.
    :param stage: Guided execution stage.
    :param status: One of running, finished or failed.
    :param returncode: Process return code when the attempt ended.
    :return: Persisted latest attempt record.
    """
    if status not in ('running', 'finished', 'failed'):
        raise ValueError('Invalid attempt status')
    for _ in range(3):
        manifest = workspace.load_manifest(path, protected_roots)
        outputs = dict(manifest['outputs'])
        attempts = dict(outputs.get('attempts') or dict())
        current = attempts.get(stage)
        if type(current) is not dict or not current.get('history'):
            raise ValueError('No prepared attempt exists for this stage')
        history = list(current['history'])
        latest = dict(history[-1])
        latest['status'] = status
        if status == 'running':
            latest['started'] = time.time()
        else:
            latest['finished'] = time.time()
            latest['returncode'] = returncode
        history[-1] = latest
        attempts[stage] = dict(current, status=status,
                               attempt_id=latest['attempt_id'],
                               history=history)
        outputs['attempts'] = attempts
        try:
            workspace.update_manifest(path, protected_roots,
                                      manifest['revision'],
                                      dict(outputs=outputs))
            return attempts[stage]
        except ValueError as error:
            if 'Stale' not in str(error):
                raise
    raise ValueError('Workspace changed repeatedly while recording attempt')


def _progress_failed(progress_file: Optional[str], since: float) -> bool:
    """Whether the last run of a progress file since a time ended failed.

    :param progress_file: Stage progress file (JSON lines), or None.
    :param since: Launch time of the attempt (unix seconds).
    :return: True when the last run end written after ``since`` failed.
    """
    if not progress_file:
        return False
    source = Path(progress_file)
    if not source.is_file() or source.is_symlink():
        return False
    try:
        with source.open('rb') as handle:
            size = handle.seek(0, os.SEEK_END)
            handle.seek(max(0, size - 1024 * 1024))
            lines = handle.read().decode('utf-8', errors='replace')
    except OSError:
        return False
    status = None
    for line in lines.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if (type(event) is dict and event.get('event') == 'run_end'
                and type(event.get('time')) in (int, float)
                and event['time'] >= since):
            status = event.get('status')
    return status == 'failed'


def launch(jobs: Any, prepared: dict,
           path: Optional[workspace.PathValue] = None,
           protected_roots: Optional[List[workspace.PathValue]] = None) -> dict:
    """Launch one prepared allowlisted APERO stage as a shared GUI job.

    :param jobs: Aperocore JobManager owned by the onboarding app.
    :param prepared: Output from :func:`prepare` with a validated command.
    :param path: Workspace path for attempt status updates.
    :param protected_roots: Protected roots for workspace access.
    :return: JobManager start result.
    """
    args = [prepared['stage'], 'onboarding-' + prepared['stage'],
            prepared['command']]
    launched = time.time()

    def finished(returncode: int) -> None:
        """Persist the ended background process without approving the stage.

        :param returncode: Final child process return code.
        :return: None.
        """
        if path is None or protected_roots is None:
            return
        status = 'finished' if returncode == 0 else 'failed'
        # apero_processing exits with 0 when it fails: trust its progress
        if status == 'finished' and _progress_failed(
                prepared.get('progress_file'), launched):
            status = 'failed'
        record_attempt(path, protected_roots, prepared['stage'], status,
                       returncode)

    result = jobs.start(args[0], args[1], args[2],
                        cwd=str(Path(prepared['runfile']).parent.parent),
                        env=prepared['environment'],
                        stdin_text=prepared.get('stdin_text'),
                        on_done=finished)
    track_attempt = path is not None and protected_roots is not None
    if result.get('started') and track_attempt:
        record_attempt(path, protected_roots, prepared['stage'], 'running')
    return result


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
