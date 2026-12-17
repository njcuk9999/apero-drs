#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Generate and launch allowlisted APERO onboarding stage commands."""

import ast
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

from apero import __authors__, __date__, __version__
from apero.tools.module.new_install import controller
from apero.tools.module.new_install import execution
from apero.tools.module.new_install import discovery
from apero.tools.module.new_install import profile
from apero.tools.module.new_install import workspace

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
    'extract_lamps': 'static_run.yaml',
}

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
                       include_optional: List[str]) -> List[str]:
    """Resolve source-derived recipe occurrences to template run keys.

    :param plan: Persisted APERO execution plan for one stage.
    :param template: Existing reset run YAML template.
    :param include_optional: Optional occurrence names selected by the user.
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
        if (optional and occurrence_name not in included
                and valid[0] not in included):
            continue
        selected.append(valid[0])
    return selected


def _write_runfile(path: Path, manifest: dict, stage: str,
                   plan: dict, include_optional: List[str]) -> Path:
    """Create one stage run YAML with only classified recipe keys enabled.

    :param path: Workspace root.
    :param manifest: Validated onboarding manifest.
    :param stage: Guided stage identifier.
    :param plan: Source-derived APERO execution plan.
    :param include_optional: Optional recipe occurrence names to include.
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

    if stage == 'preprocess':
        run['IDS'] = ['pp_seq_opt']
        run['RUN_RECIPES']['PP_EVERY'] = True
    elif stage == 'extract_lamps':
        observation = Path(manifest['inputs']['raw_root']).name
        run['RUN_OBS_DIR'] = observation
        run['REF_OBS_DIR'] = observation
        run['IDS'] = ['pp_seq_opt', 'eng_seq']
        for key in ('PP_HC1HC1', 'PP_FPFP', 'EXTQUICK_HC', 'EXTQUICK_FP'):
            if key not in run['RUN_RECIPES']:
                raise ValueError('Lamp extraction key is unavailable')
            run['RUN_RECIPES'][key] = True
    else:
        run['IDS'] = [plan['recipes'][0]['sequence']]
        for key in _selected_run_keys(plan, template, include_optional):
            if key not in run['RUN_RECIPES']:
                raise ValueError('Selected run key is unavailable')
            run['RUN_RECIPES'][key] = True

    output = path / 'runs' / (stage + '.yaml')
    output.parent.mkdir(mode=0o700, exist_ok=True)
    output.write_text(yaml.safe_dump(run, sort_keys=False), encoding='utf-8')
    return output


def _write_static_yaml(path: Path, manifest: dict,
                       overrides: Optional[dict] = None) -> Path:
    """Create detector-static YAML from the reviewed raw classifications.

    :param path: Workspace root.
    :param manifest: Validated onboarding manifest.
    :return: Workspace detector-static YAML path.
    """
    base = {'SPIROU': 'spirou', 'NIRPS_HA': 'nirps_he',
            'NIRPS_HE': 'nirps_he'}[manifest['base_instrument']]
    source = (_package_root() / 'tools' / 'module' / 'static' / 'yamls' /
              (base + '_static.yaml'))
    if not source.is_file():
        raise ValueError('Detector static template is unavailable')
    static = yaml.safe_load(source.read_text(encoding='utf-8'))
    raw_decision = manifest['steps'].get('raw', dict()).get('decision', {})
    classifications = raw_decision.get('classifications')
    if type(classifications) is not dict:
        raise ValueError('Approved raw classifications are required')
    groups: Dict[str, List[str]] = dict()
    for filename, dprtype in classifications.items():
        groups.setdefault(str(dprtype).upper(), []).append(filename)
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
    profile_info = profile.ensure_profile(path, protected_roots)
    manifest = workspace.load_manifest(path, protected_roots)
    stage_plan = execution.plan(manifest, stage)
    root = Path(path).resolve(strict=True)

    if stage == 'detector_static':
        static_options = None
        if type(stage_options) is dict:
            static_options = stage_options.get('static_config')
        runfile = _write_static_yaml(root, manifest, static_options)
        script = (_package_root() / 'tools' / 'recipes' / 'dev' /
              'apero_static.py')
        command = [sys.executable, str(script), str(runfile),
                   '--mode', 'detector', '--plot', '1']
        stdin_text = 'n\n' * 64
    else:
        if stage not in PROCESSING_TEMPLATE:
            raise ValueError('No processing template for this stage')
        runfile = _write_runfile(root, manifest, stage, stage_plan,
                                 include_optional)
        script = (_package_root() / 'tools' / 'recipes' / 'bin' /
                  'apero_processing.py')
        command = [sys.executable, str(script), str(runfile)]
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
    result = dict(stage=stage, command=command,
                  display=shlex.join(command), environment=environment,
                  runfile=str(runfile), profile=profile_info,
                  progress_file=str(progress_file), log_dir=str(log_dir),
                  plot_dir=str(plot_dir), stdin_text=stdin_text,
                  plan=stage_plan)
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
                for name in ('description', 'dtype', 'minimum', 'maximum')}
        result['static_config']['parameter_info'] = parameter_info
    outputs = dict(manifest['outputs'])
    attempts = dict(outputs.get('attempts') or dict())
    history = list(attempts.get(stage, dict()).get('history') or [])
    attempt = dict(prepared=result, status='prepared', started=None,
                   finished=None, returncode=None,
                   attempt_id=str(len(history) + 1))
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

    def finished(returncode: int) -> None:
        """Persist the ended background process without approving the stage.

        :param returncode: Final child process return code.
        :return: None.
        """
        if path is None or protected_roots is None:
            return
        status = 'finished' if returncode == 0 else 'failed'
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
