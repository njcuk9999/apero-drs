#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
The onboarding review: what each stage produced and what changed.

For every calibration stage the review collects (without running anything):

- its status, attempts and the steps that failed, were not run or ran with
  older parameters;
- APERO's own quality control (the log database of the workspace profile,
  and the QCC header cards of the approved products);
- key header values of its products (e.g. the bad-pixel fractions);
- the plots tagged for the review in the plot definitions
  (``onboarding.review`` in apero/plotting/definitions.yaml);

and, for the whole instrument, the parameters changed from the base
instrument (stage constants, configuration decisions and static settings).

The review data never holds an absolute path (it is sent to the APERO
developers in the report). ``complete`` records the user's marks: every
stage needs a mark, a stage marked for attention needs a note, and quality
control failures need an explicit override with a note.

Created on 2026-12-22

@author: cook
"""
import json
import re
import sqlite3
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import yaml

import apero
from apero import __authors__, __date__, __version__
from apero.tools.module.new_install import controller
from apero.tools.module.new_install import discovery
from apero.tools.module.new_install import runner
from apero.tools.module.new_install import stage_parameters
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.review'
# the plot definitions (read directly: importing the plotting modules
#   needs a profile)
PLOT_DEFINITIONS = (Path(apero.__file__).parent / 'plotting' /
                    'definitions.yaml')
# the stages reviewed (in order)
REVIEW_STAGES = ('detector_static', 'preprocess', 'ref_pre_wave',
                 'night_pre_wave', 'extract_lamps', 'static_wave',
                 'ref_post_wave', 'night_post_wave')
# the stages run as apero_processing recipe steps
PROCESSING_STAGES = ('preprocess', 'ref_pre_wave', 'night_pre_wave',
                     'ref_post_wave', 'night_post_wave')
# the marks of a stage
MARKS = ('ok', 'attention')
# flag levels: error (blocks the approval unless overridden), warning, info
LEVELS = ('error', 'warning', 'info')
# header values shown for the products of a stage:
#    (file name part, header keys)
NUMBER_RULES = {
    'ref_pre_wave': (('_badpixel.fits', ('BHOT', 'BBFLAT', 'BNDARK',
                                         'BNFLAT', 'BBAD')),
                     ('_loco', ('LONBO',)),
                     ('_shapel.fits', ('SHAPE_DX', 'SHAPE_DY'))),
    'night_pre_wave': (('_badpixel.fits', ('BHOT', 'BBFLAT', 'BNDARK',
                                           'BNFLAT', 'BBAD')),
                       ('_loco', ('LONBO',)),
                       ('_shapel.fits', ('SHAPE_DX', 'SHAPE_DY'))),
}
# the most product headers read per stage
MAX_PRODUCTS = 600
# the most quality control rows kept per stage
MAX_QC = 400


# =============================================================================
# Define plot functions
# =============================================================================
@lru_cache(maxsize=1)
def _plot_rules() -> Dict[str, List[dict]]:
    """The plots tagged for the review, per stage (best first).

    :return: {stage: [dict(name, rank, most, check)]}
    """
    with open(PLOT_DEFINITIONS, encoding='utf-8') as dfile:
        definitions = yaml.safe_load(dfile) or dict()
    rules: Dict[str, List[dict]] = dict()
    for name, entry in definitions.items():
        onboarding = (entry or dict()).get('onboarding') or dict()
        for item in onboarding.get('review') or []:
            if type(item) is not dict or item.get('stage') not in REVIEW_STAGES:
                continue
            rules.setdefault(item['stage'], []).append(dict(
                name=name, rank=int(item.get('rank', 99)),
                most=max(1, int(item.get('most', 1))),
                series=str(item.get('series') or ''),
                check=' '.join(str(item.get('check') or '').split())))
    for stage in rules:
        rules[stage].sort(key=lambda rule: (rule['rank'], rule['name']))
    return rules


def plot_rules(stage: str) -> List[dict]:
    """The plots tagged for the review of one stage (best first).

    :param stage: Review stage.
    :return: list of dict(name, rank, most, check)
    """
    return [dict(rule) for rule in _plot_rules().get(stage, [])]


def run_windows(manifest: dict, stage: str) -> List[Tuple[float, float]]:
    """The time windows of the latest run of each part of a stage.

    Processing stages: the latest run of each recipe step. Stages with run
    keys (extract_lamps): the latest attempt that ran each key. Checkpointed
    stages: the latest attempt and the attempts it resumed from.

    :param manifest: Validated onboarding manifest.
    :param stage: Review stage.
    :return: list of (started, finished) (finished is now while running).
    """
    now = time.time()
    if stage in PROCESSING_STAGES:
        if not manifest['outputs'].get('discovery'):
            return []
        return [(step['started'], step['finished'] or now)
                for step in runner.processing_step_states(manifest, stage)
                if step.get('started')]
    record = manifest['outputs'].get('attempts', {}).get(stage, {}) or {}
    history = [entry for entry in record.get('history') or []
               if entry.get('started')]
    if not history:
        return []
    windows = []
    keys_seen = set()
    for entry in reversed(history):
        keys = (entry.get('prepared') or dict()).get('run_keys')
        if keys and set(keys) - keys_seen:
            keys_seen |= set(keys)
            windows.append((entry['started'], entry.get('finished') or now))
    if keys_seen:
        return windows
    # the latest attempt and those it resumed from (guided parts)
    by_id = {str(entry.get('attempt_id')): entry for entry in history}
    entry = history[-1]
    while entry is not None and len(windows) < len(history):
        windows.append((entry['started'], entry.get('finished') or now))
        checkpoint = (entry.get('prepared') or dict()).get('checkpoint')
        resume = (checkpoint or dict()).get('resume') or ''
        entry = by_id.get(str(resume).split('/')[0]) if resume else None
    return windows


def latest_run_entries(manifest: dict, stage: str,
                       entries: List[dict]) -> List[dict]:
    """The streamed plots of the latest run of a stage (older runs left out).

    :param manifest: Validated onboarding manifest.
    :param stage: Review stage.
    :param entries: Streamed plot entries of the stage.
    :return: The entries drawn inside a window of run_windows.
    """
    windows = run_windows(manifest, stage)
    return [entry for entry in entries
            if type(entry.get('time')) in (int, float) and any(
                started - 1 <= entry['time'] <= finished + 5
                for started, finished in windows)]


def _run_key(step: Any) -> str:
    """The run key of a streamed plot (e.g. HC_COMBINED), from its step path.

    :param step: The entry's step (dict(path=[...])).
    :return: The run key, or '' when the plot is not from a run list.
    """
    path = step.get('path') if type(step) is dict else None
    for part in path or []:
        match = re.match(r'^ID\d+ (\S+)', str(part))
        if match:
            return match.group(1)
    return ''


def select_plots(stage: str, entries: List[dict]) -> List[dict]:
    """The latest streamed copies of the plots tagged for a stage.

    :param stage: Review stage.
    :param entries: Streamed plot entries of the stage (latest copies,
                    see gui._stage_plot_entries).
    :return: list of dict(name, file, title, description, check, rank,
             step, time, loop); tagged plots never drawn are left out.
    """
    selected = []
    for rule in plot_rules(stage):
        found = [entry for entry in entries if entry.get('name') == rule['name']]
        found.sort(key=lambda entry: entry.get('time') or 0)
        if rule['series']:
            # one copy per series: the titles that only differ by the part
            #    matching the series pattern (e.g. the iteration number)
            latest: Dict[str, dict] = dict()
            for entry in found:
                key = re.sub(rule['series'], '#', str(entry.get('title')))
                latest.pop(key, None)
                latest[key] = entry
            found = list(latest.values())
        for entry in found[-rule['most']:]:
            selected.append(dict(
                name=rule['name'], file=entry.get('file'),
                title=entry.get('title') or rule['name'],
                description=entry.get('description') or '',
                check=rule['check'], rank=rule['rank'],
                step=entry.get('step'), run=_run_key(entry.get('step')),
                time=entry.get('time'),
                interactive=bool(entry.get('interactive')),
                loop=entry.get('loop')))
    return selected


# =============================================================================
# Define quality control functions
# =============================================================================
def _split(value: Any) -> List[str]:
    """Split a '||' joined log database list.

    :param value: Database value.
    :return: list of str (empty for no value).
    """
    if value in (None, ''):
        return []
    return [item for item in str(value).split('||')]


def _number(value: Any) -> Any:
    """A JSON value of a quality control value (numbers stay numbers).

    :param value: Header or database value.
    :return: int, float, bool, str or None.
    """
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        if value != value or value in (float('inf'), float('-inf')):
            return str(value)
        return value
    text = str(value).strip()
    if text in ('None', ''):
        return None
    try:
        number = float(text)
    except ValueError:
        return text[:120]
    if number != number or number in (float('inf'), float('-inf')):
        return text[:120]
    return int(number) if number.is_integer() and '.' not in text else number


def database_file(root: Path) -> Path:
    """The log database of the workspace profile.

    :param root: Workspace root.
    :return: Path (it may not exist yet).
    """
    return root / 'profile_data' / 'database' / 'apero.sqlite3'


def log_qc(root: Path, steps: List[dict]) -> Dict[str, List[dict]]:
    """Quality control of the latest run of each recipe step.

    :param root: Workspace root.
    :param steps: Processing step states (key, started, finished).
    :return: {step key: [dict(level, name, value, logic, passed)]}
    """
    path = database_file(root)
    output: Dict[str, List[dict]] = {step['key']: [] for step in steps}
    if not path.is_file() or path.is_symlink():
        return output
    try:
        connection = sqlite3.connect('file:{0}?mode=ro'.format(path),
                                     uri=True, timeout=5)
    except sqlite3.Error:
        return output
    try:
        for step in steps:
            started, finished = step.get('started'), step.get('finished')
            if type(started) not in (int, float):
                continue
            if type(finished) not in (int, float):
                finished = time.time()
            rows = connection.execute(
                'SELECT LEVELCRIT, QC_NAMES, QC_VALUES, QC_LOGIC, QC_PASS '
                'FROM log WHERE SHORTNAME = ? AND UNIXTIME >= ? AND '
                'UNIXTIME <= ? AND QC_NAMES IS NOT NULL ORDER BY UNIXTIME',
                (step['key'], started - 1, finished + 5)).fetchall()
            seen = set()
            for level, names, values, logic, passes in rows:
                names, values = _split(names), _split(values)
                logic, passes = _split(logic), _split(passes)
                for number, name in enumerate(names):
                    if not name or name == 'None':
                        continue
                    row = dict(
                        level=' '.join(str(level or '').split()),
                        name=name[:120],
                        value=_number(values[number]
                                      if number < len(values) else None),
                        logic=(logic[number] if number < len(logic)
                               else '')[:160],
                        passed=(passes[number] if number < len(passes)
                                else '1') not in ('0', 'False'))
                    key = json.dumps(row, sort_keys=True, default=str)
                    if key in seen:
                        continue
                    seen.add(key)
                    output[step['key']].append(row)
    except sqlite3.Error:
        pass
    finally:
        connection.close()
    return output


def _inside(root: Path, value: Any) -> Optional[Path]:
    """A product file inside the workspace (never outside it).

    :param root: Workspace root.
    :param value: Recorded product path.
    :return: Path or None.
    """
    if type(value) is not str or not value.endswith('.fits'):
        return None
    try:
        path = Path(value).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if root not in path.parents or not path.is_file():
        return None
    return path


def _headers(path: Path) -> List[Any]:
    """The headers of every extension of a FITS file (no data read).

    :param path: FITS file.
    :return: list of astropy headers (empty when unreadable).
    """
    from astropy.io import fits
    try:
        with fits.open(path, memmap=True, lazy_load_hdus=True) as hdul:
            return [hdu.header.copy() for hdu in hdul]
    except Exception:
        return []


def product_values(root: Path, stage: str, outputs: List[Any]) -> dict:
    """Quality control cards and key values of a stage's products.

    :param root: Workspace root.
    :param stage: Review stage.
    :param outputs: Recorded product paths of the stage.
    :return: dict(qc=[dict(file, name, value, logic, passed)],
             numbers=[dict(file, key, label, value)])
    """
    rules = NUMBER_RULES.get(stage, ())
    qc, numbers, seen = [], [], set()
    paths = [path for path in (_inside(root, value) for value in outputs)
             if path is not None][:MAX_PRODUCTS]
    for path in sorted(paths, key=lambda item: item.name):
        wanted = [keys for part, keys in rules if part in path.name]
        for header in _headers(path):
            number = 1
            while 'QCC{0:03d}N'.format(number) in header:
                name = str(header['QCC{0:03d}N'.format(number)])
                if name not in ('None', ''):
                    row = dict(name=name[:120], value=_number(
                        header.get('QCC{0:03d}V'.format(number))),
                        logic=str(header.get('QCC{0:03d}L'.format(number),
                                             ''))[:160],
                        passed=header.get('QCC{0:03d}P'.format(number),
                                          1) not in (0, '0', False))
                    key = json.dumps(row, sort_keys=True, default=str)
                    if key not in seen and len(qc) < MAX_QC:
                        seen.add(key)
                        qc.append(dict(row, file=path.name))
                number += 1
            for keys in wanted:
                for key in keys:
                    if key in header and (path.name, key) not in seen:
                        seen.add((path.name, key))
                        numbers.append(dict(
                            file=path.name, key=key,
                            label=str(header.comments[key])[:120],
                            value=_number(header[key])))
    return dict(qc=qc, numbers=numbers)


# =============================================================================
# Define stage functions
# =============================================================================
def _attempts(manifest: dict, stage: str) -> dict:
    """The attempts of a stage.

    :param manifest: Validated onboarding manifest.
    :param stage: Review stage.
    :return: dict(count, failed, started, finished, status, returncode)
             of the latest attempt.
    """
    record = manifest['outputs'].get('attempts', {}).get(stage, {}) or {}
    history = record.get('history') or []
    latest = history[-1] if history else dict()
    return dict(count=len(history),
                failed=sum(1 for entry in history
                           if entry.get('status') == 'failed'),
                started=latest.get('started'), finished=latest.get('finished'),
                status=latest.get('status'),
                returncode=latest.get('returncode'))


def stage_review(root: Path, manifest: dict, stage: str,
                 entries: List[dict]) -> dict:
    """Everything the review shows for one stage.

    :param root: Workspace root.
    :param manifest: Validated onboarding manifest.
    :param stage: Review stage.
    :param entries: Streamed plot entries of the stage.
    :return: dict(stage, status, attempts, steps, qc, numbers, plots,
             flags)
    """
    record = manifest['steps'].get(stage, dict())
    status = record.get('status', 'pending')
    decision = record.get('decision') or dict()
    steps = []
    # the steps are only known once the configuration is discovered
    if stage in PROCESSING_STAGES and manifest['outputs'].get('discovery'):
        steps = [dict(key=step['key'], recipe=step['recipe'],
                      optional=bool(step.get('optional')),
                      status=step['status'], started=step.get('started'),
                      finished=step.get('finished'))
                 for step in runner.processing_step_states(manifest, stage)]
    products = product_values(root, stage, decision.get('outputs') or [])
    qc = []
    by_step = log_qc(root, steps) if steps else dict()
    for step in steps:
        for row in by_step.get(step['key'], []):
            qc.append(dict(row, step=step['key']))
    if not qc:
        qc = [dict(row, step='') for row in products['qc']]
    qc = qc[:MAX_QC]
    flags = []
    if status not in ('completed', 'skipped'):
        flags.append(dict(level='error', code='not_completed', status=status))
    failed = [row for row in qc if not row['passed']]
    if failed:
        flags.append(dict(level='error', code='qc_failed',
                          count=len(failed),
                          names=sorted({row['name'] for row in failed})[:20]))
    for step in steps:
        if step['status'] == 'failed':
            flags.append(dict(level='error', code='step_failed',
                              step=step['key']))
        elif step['status'] == 'stale':
            flags.append(dict(level='warning', code='step_stale',
                              step=step['key']))
        elif step['status'] == 'pending':
            level = 'info' if step['optional'] else 'warning'
            flags.append(dict(level=level, code='step_not_run',
                              step=step['key']))
    if stage == 'static_wave':
        flags += _static_wave_flags(products['qc'])
    plots = select_plots(stage, latest_run_entries(manifest, stage, entries))
    tagged = {rule['name'] for rule in plot_rules(stage)}
    drawn = {plot['name'] for plot in plots}
    if tagged and not drawn and status == 'completed':
        flags.append(dict(level='info', code='no_plots'))
    flags.sort(key=lambda flag: LEVELS.index(flag['level']))
    return dict(stage=stage, status=status, attempts=_attempts(manifest, stage),
                steps=steps, qc=qc, numbers=products['numbers'],
                plots=plots, missing_plots=sorted(tagged - drawn),
                flags=flags)


def _static_wave_flags(qc: List[dict]) -> List[dict]:
    """Warnings from the static wavelength fit statistics (QC cards).

    :param qc: Product quality control rows (with file names).
    :return: list of flags (orders not solved, fibers using another
             fiber's solution).
    """
    flags = []
    by_file: Dict[str, Dict[str, Any]] = dict()
    for row in qc:
        by_file.setdefault(row['file'], dict())[row['name']] = row['value']
    for name, values in sorted(by_file.items()):
        solved, total = values.get('ORDERS SOLVED'), values.get('ORDERS TOTAL')
        if (type(solved) is int and type(total) is int and solved < total):
            flags.append(dict(level='warning', code='orders_missing',
                              file=name, solved=solved, total=total))
        source = values.get('SOLUTION FIBER')
        if type(source) is str and not name.endswith(
                '_{0}.fits'.format(source)):
            flags.append(dict(level='warning', code='fiber_copied',
                              file=name, source=source))
    return flags


# =============================================================================
# Define parameter functions
# =============================================================================
def _latest_static_config(manifest: dict, stage: str) -> dict:
    """The static settings of the latest finished attempt of a stage.

    :param manifest: Validated onboarding manifest.
    :param stage: detector_static or static_wave.
    :return: The recorded static_config (empty when none finished).
    """
    record = manifest['outputs'].get('attempts', {}).get(stage, {}) or {}
    for entry in reversed(record.get('history') or []):
        if entry.get('status') == 'finished':
            config = (entry.get('prepared') or dict()).get('static_config')
            return config if type(config) is dict else dict()
    return dict()


def static_changes(manifest: dict) -> List[dict]:
    """Static settings changed from their base-instrument defaults.

    :param manifest: Validated onboarding manifest.
    :return: list of dict(stage, name, base, value)
    """
    output = []
    # detector static: the settings against the static template
    config = _latest_static_config(manifest, 'detector_static')
    if config.get('detector'):
        try:
            template = runner._static_template(manifest).get('detector') or {}
        except (OSError, ValueError, yaml.YAMLError):
            template = dict()
        for name, value in sorted(config['detector'].items()):
            if name in template and template[name] != value:
                output.append(dict(stage='detector_static',
                                   name='TOOLS.STATIC.' + name.upper(),
                                   base=template[name], value=value))
    # static wavelength: the settings rows (default = base value) and the
    #    fixes of each fiber
    config = _latest_static_config(manifest, 'static_wave')
    for group in config.get('groups') or []:
        for row in group.get('rows') or []:
            if row.get('value') != row.get('default'):
                output.append(dict(
                    stage='static_wave',
                    name='TOOLS.STATIC.WAVE.' + str(
                        row.get('display_name') or row.get('key')),
                    base=row.get('default'), value=row.get('value')))
    fixes = (config.get('wavelength') or dict()).get('fixes') or dict()
    for fiber, values in sorted(fixes.items()):
        if values:
            output.append(dict(stage='static_wave',
                               name='fixes.{0}'.format(fiber), base=None,
                               value=values))
    return output


def _parameter_row(name: str, value: Any, default: Any,
                   description: Any = '') -> dict:
    """One row of the parameters used.

    :param name: Full constant or setting name.
    :param value: The value used.
    :param default: The base-instrument (or configured) value.
    :param description: Short description.
    :return: dict(name, value, default, changed, description)
    """
    return dict(name=name, value=value, default=default,
                changed=value != default,
                description=stage_parameters._plain_text(description))


def used_parameters(manifest: dict) -> List[dict]:
    """Every constant and setting each stage runs with.

    The processing stages list the constants of their Parameters panels
    (the saved value, else the configured or base-instrument value); the
    static stages list their settings as used by their latest run.

    :param manifest: Validated onboarding manifest.
    :return: list of dict(stage, groups=[dict(group, title, rows)]) in
             review order; rows see _parameter_row.
    """
    output = []
    discovered = bool(manifest['outputs'].get('discovery'))
    for stage in REVIEW_STAGES:
        groups = []
        if stage == 'detector_static':
            config = _latest_static_config(manifest, stage)
            try:
                template = runner._static_template(manifest).get(
                    'detector') or {}
            except (OSError, ValueError, yaml.YAMLError):
                template = dict()
            info = config.get('parameter_info') or dict()
            rows = [_parameter_row(
                'TOOLS.STATIC.' + name.upper(), value,
                template.get(name, value),
                (info.get(name) or dict()).get('description'))
                for name, value in sorted(
                    (config.get('detector') or dict()).items())]
            if rows:
                groups.append(dict(group='TOOLS.STATIC', title='',
                                   rows=rows))
        elif stage == 'static_wave':
            config = _latest_static_config(manifest, stage)
            for group in config.get('groups') or []:
                rows = [_parameter_row(
                    'TOOLS.STATIC.WAVE.' + str(row.get('display_name') or
                                               row.get('key')),
                    row.get('value'), row.get('default'),
                    row.get('description'))
                    for row in group.get('rows') or []]
                if rows:
                    groups.append(dict(group=str(group.get('group')),
                                       title='', rows=rows))
            fixes = (config.get('wavelength') or dict()).get('fixes') or {}
            rows = [_parameter_row('fixes.{0}'.format(fiber), values, [])
                    for fiber, values in sorted(fixes.items())]
            if rows:
                groups.append(dict(group='fixes', title='', rows=rows))
        elif discovered:
            if stage == 'extract_lamps':
                steps = runner.lamp_steps(manifest)
            else:
                steps = runner.processing_steps(manifest, stage)
            for group in stage_parameters.review(manifest, steps)['groups']:
                groups.append(dict(
                    group=group['group'], title=group['title'],
                    rows=[_parameter_row(row['name'], row['value'],
                                         row['default'], row['description'])
                          for row in group['rows']]))
        output.append(dict(stage=stage, groups=groups))
    return output


def constant_changes(manifest: dict) -> List[dict]:
    """Stage constants changed in a Parameters panel.

    :param manifest: Validated onboarding manifest.
    :return: list of dict(name, base, configured, value, description,
             stages)
    """
    saved = manifest['outputs'].get('stage_parameters') or dict()
    if not saved or not manifest['outputs'].get('discovery'):
        return []
    instrument = manifest['base_instrument']
    result = manifest['outputs'].get('discovery') or dict()
    groups = {name.rsplit('.', 1)[0] for name in saved}
    rows = {row['name']: row
            for row in discovery.group_constant_review(result, groups)}
    defaults = stage_parameters.configured_defaults(manifest)
    readers = dict()
    for stage in PROCESSING_STAGES:
        readers[stage] = [step['recipe'] for step in
                          runner.processing_steps(manifest, stage)]
    output = []
    for name in sorted(saved):
        row = rows.get(name, dict())
        base = row.get('value')
        output.append(dict(
            name=name, base=base, configured=defaults.get(name, base),
            value=saved[name],
            description=stage_parameters._plain_text(row.get('description')),
            stages=[stage for stage, recipes in readers.items()
                    if any(stage_parameters.reads(recipe, instrument, name)
                           for recipe in recipes)]))
    return output


def configuration_changes(manifest: dict) -> List[dict]:
    """Configuration decisions that differ from the base instrument.

    :param manifest: Validated onboarding manifest.
    :return: list of dict(kind, name, change, base, value)
    """
    items = manifest['steps'].get('configuration', {}).get(
        'decision', {}).get('items') or dict()
    result = manifest['outputs'].get('discovery') or dict()
    if not items or not result:
        return []
    review = discovery.configuration_review(result, manifest)
    output = []
    for kind in ('constants', 'keywords'):
        base = {(row.get('group'), row['name']): row
                for row in review.get(kind, []) if 'name' in row}
        for item in items.get(kind, []):
            if type(item) is not dict or 'name' not in item:
                continue
            row = base.get((item.get('group'), item['name']))
            name = item.get('display_name') or item['name']
            if item.get('included') is False:
                output.append(dict(kind=kind, name=name, change='removed',
                                   base=row.get('value') if row else None,
                                   value=None))
            elif row is None:
                output.append(dict(kind=kind, name=name, change='added',
                                   base=None, value=item.get('value')))
            elif row.get('value') != item.get('value'):
                output.append(dict(kind=kind, name=name, change='changed',
                                   base=row.get('value'),
                                   value=item.get('value')))
    for kind in ('files', 'recipes', 'sequences'):
        for item in items.get(kind, []):
            if type(item) is dict and item.get('included') is False:
                output.append(dict(kind=kind, name=str(item.get('name')),
                                   change='removed', base=None, value=None))
    raw = manifest['steps'].get('raw', {}).get('decision') or dict()
    for item in raw.get('new_file_definitions') or []:
        name = item.get('name') if type(item) is dict else item
        output.append(dict(kind='files', name=str(name), change='added',
                           base=None, value=None))
    return output


def raw_summary(manifest: dict) -> dict:
    """The raw files reviewed, per classification.

    :param manifest: Validated onboarding manifest.
    :return: dict(total, ignored, dprtypes={dprtype: count})
    """
    raw = manifest['steps'].get('raw', {}).get('decision') or dict()
    counts: Dict[str, int] = dict()
    for dprtype in (raw.get('classifications') or dict()).values():
        counts[str(dprtype)] = counts.get(str(dprtype), 0) + 1
    return dict(total=sum(counts.values()),
                ignored=len(raw.get('ignored') or []),
                dprtypes=dict(sorted(counts.items())))


# =============================================================================
# Define review functions
# =============================================================================
def build(path: workspace.PathValue, manifest: dict,
          plot_entries: Callable[[str], List[dict]]) -> dict:
    """The review of a workspace (no absolute paths).

    :param path: Workspace root.
    :param manifest: Validated onboarding manifest.
    :param plot_entries: Streamed plot entries of a stage (callable).
    :return: dict(header, stages, parameters, summary, decision)
    """
    root = Path(path).resolve(strict=True)
    stages = [stage_review(root, manifest, stage, plot_entries(stage))
              for stage in REVIEW_STAGES]
    parameters = dict(constants=constant_changes(manifest),
                      configuration=configuration_changes(manifest),
                      static=static_changes(manifest),
                      used=used_parameters(manifest))
    counts = {level: sum(1 for stage in stages for flag in stage['flags']
                         if flag['level'] == level) for level in LEVELS}
    header = dict(instrument=manifest.get('instrument'),
                  base_instrument=manifest.get('base_instrument'),
                  apero_version=__version__, generated=time.time(),
                  raw=raw_summary(manifest))
    decision = manifest['steps'].get('review', {}).get('decision') or dict()
    return dict(header=header, stages=stages, parameters=parameters,
                summary=dict(flags=counts, qc_failed=sum(
                    1 for stage in stages for flag in stage['flags']
                    if flag['code'] == 'qc_failed'),
                    blocking=_blocking(stages)),
                decision=decision)


def _blocking(stages: List[dict]) -> dict:
    """What stops an approval.

    :param stages: Stage reviews.
    :return: dict(hard=[stages not completed], overridable=[stages with
             failed quality control or failed steps])
    """
    hard = [stage['stage'] for stage in stages
            if any(flag['code'] == 'not_completed' for flag in stage['flags'])]
    soft = [stage['stage'] for stage in stages
            if any(flag['level'] == 'error' and flag['code'] != 'not_completed'
                   for flag in stage['flags'])]
    return dict(hard=hard, overridable=soft)


def validate(review: dict, decision: Any) -> dict:
    """Check the user's marks against the review.

    :param review: Review data (see build).
    :param decision: dict(marks={stage: ok|attention}, notes={stage: str},
                     override=bool, override_note=str)
    :return: The cleaned decision (with a summary of what was approved).
    :raises ValueError: if a mark or note is missing or the review has
                        unresolved failures.
    """
    if type(decision) is not dict:
        raise ValueError('Invalid review decision')
    marks = decision.get('marks')
    notes = decision.get('notes') or dict()
    if type(marks) is not dict or type(notes) is not dict:
        raise ValueError('Invalid review decision')
    clean_marks, clean_notes = dict(), dict()
    for stage in REVIEW_STAGES:
        mark = marks.get(stage)
        if mark not in MARKS:
            raise ValueError('Mark every stage before approving the review')
        note = notes.get(stage, '')
        if type(note) is not str or len(note) > 4000:
            raise ValueError('Invalid review note')
        if mark == 'attention' and not note.strip():
            raise ValueError('Add a note to every stage marked for attention')
        clean_marks[stage] = mark
        clean_notes[stage] = note.strip()
    blocking = review['summary']['blocking']
    if blocking['hard']:
        raise ValueError('Complete every stage before approving the review')
    override = decision.get('override') is True
    override_note = decision.get('override_note', '')
    if type(override_note) is not str or len(override_note) > 4000:
        raise ValueError('Invalid review note')
    if blocking['overridable']:
        if not override:
            raise ValueError('Quality control failed: override to approve')
        if not override_note.strip():
            raise ValueError('Explain the override in a note')
    return dict(approved=True, marks=clean_marks, notes=clean_notes,
                override=bool(override and blocking['overridable']),
                override_note=override_note.strip() if override else '',
                overridden=list(blocking['overridable']) if override else [],
                flags=review['summary']['flags'],
                generated=review['header']['generated'])


def draft(decision: Any) -> dict:
    """The marks and notes of an unapproved review (for the report).

    Unlike validate, nothing is required: invalid entries are left out.

    :param decision: dict(marks, notes, override, override_note) from the
                     page (or anything).
    :return: dict(marks, notes, override, override_note).
    """
    decision = decision if type(decision) is dict else dict()
    marks = decision.get('marks') if type(decision.get('marks')) is dict \
        else dict()
    notes = decision.get('notes') if type(decision.get('notes')) is dict \
        else dict()
    note = decision.get('override_note')
    return dict(marks={stage: marks[stage] for stage in REVIEW_STAGES
                       if marks.get(stage) in MARKS},
                notes={stage: notes[stage].strip()[:4000]
                       for stage in REVIEW_STAGES
                       if type(notes.get(stage)) is str},
                override=decision.get('override') is True,
                override_note=note.strip()[:4000] if type(note) is str
                else '')


def complete(path: workspace.PathValue,
             protected_roots: List[workspace.PathValue], revision: int,
             review: dict, decision: Any) -> dict:
    """Record the approved review.

    :param path: Workspace root.
    :param protected_roots: Protected roots for workspace access.
    :param revision: Revision shown when the review was made.
    :param review: Review data (see build, made from that revision).
    :param decision: The user's marks (see validate).
    :return: Updated manifest.
    """
    cleaned = validate(review, decision)
    return controller.transition(path, protected_roots, revision, 'review',
                                 'completed', cleaned)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print(__NAME__, __version__, __authors__, __date__)

# =============================================================================
# End of code
# =============================================================================
