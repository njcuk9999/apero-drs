#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Combined HC and FP lamp extraction of the onboarding extract_lamps stage.

All the HC exposures of the night are combined and extracted once (quick
look), and so are all the FP exposures. apero_processing cannot do this (an
apero_extract run takes one file), so this driver calls the apero_extract
recipe itself, one run-list item per step, and records the progress the
same way apero_processing does (Recipe / Process run list / IDnnnnn KEY
files) so the onboarding page shows the same step tree, plots and logs.

Usage: python lamp_extract.py <spec.json>

spec.json: dict(instrument, obs_dir, red, arguments, outputs,
                steps=[dict(key, files)])
"""
import importlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

from aperocore import progress

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.lamp_extract'
# module import (a hook the tests replace)
_import = importlib.import_module
# the steps of the stage: run key and the raw DPRTYPEs it combines
STEPS = (('HC_COMBINED', ('HCONE_HCONE', 'HC_HC')),
         ('FP_COMBINED', ('FP_FP',)))


# =============================================================================
# Define functions
# =============================================================================
def item_label(number: int, key: str, files: List[str]) -> str:
    """Name one step as apero_processing names a run-list item.

    :param number: Position of the step in the run.
    :param key: Run key of the step.
    :param files: Input file names.
    :return: 'ID00000 KEY file1 file2 file3 +N'.
    """
    names = list(files)
    if len(names) > 3:
        names = names[:3] + ['+{0}'.format(len(names) - 3)]
    return ' '.join(['ID{0:05d}'.format(number), key] + names)


def _writer(path: str) -> Any:
    """Progress event writer appending to the stage progress file.

    :param path: Progress file (JSON lines).
    :return: Function(event, **fields).
    """
    def write_event(event: str, **fields: Any) -> None:
        record = dict(event=event, time=time.time(), **fields)
        try:
            with open(path, 'a', encoding='utf-8') as output:
                output.write(json.dumps(record, default=str) + '\n')
        except (OSError, ValueError, TypeError):
            pass
        if (event == 'step_start'
                and os.environ.get('APERO_PROGRESS_LOG_MARKERS') == '1'):
            print('APERO PROGRESS | ' + ' / '.join(
                map(str, fields.get('path') or [])), flush=True)
    return write_event


def run_step(module: Any, spec: dict, step: dict) -> Dict[str, Any]:
    """Run one combined extraction.

    :param module: apero_extract recipe module of the instrument.
    :param spec: Stage specification.
    :param step: dict(key, files).
    :return: dict(key, files, success, outputs).
    """
    from apero.utils import drs_startup
    kwargs = dict(spec.get('arguments') or {})
    kwargs.update(obs_dir=spec['obs_dir'], files=list(step['files']),
                  combine=True)
    before = _extractions(spec)
    drs_startup.PROGRESS_RUN_ITEM = True
    try:
        llmain = module.main(**kwargs)
    finally:
        drs_startup.PROGRESS_RUN_ITEM = False
    success = bool(llmain.get('success', False))
    # the extractions written by this run (the recipe returned by main()
    #    is a copy without its output files): new or rewritten files
    outputs = []
    if success:
        outputs = [name for name, stamp in sorted(_extractions(
            spec, llmain.get('params')).items())
            if before.get(name) != stamp]
    return dict(key=step['key'], files=list(step['files']),
                success=success, outputs=outputs)


def _extractions(spec: dict, params: Any = None) -> Dict[str, int]:
    """The quick-look extractions of the night and their modification times.

    :param spec: Stage specification (obs_dir, red).
    :param params: Recipe parameters (PATH.RED), else spec['red'].
    :return: {path: modification time in ns}.
    """
    red = params.get('PATH.RED') if hasattr(params, 'get') else None
    red = red or spec.get('red')
    if not red:
        return dict()
    folder = Path(str(red)) / spec['obs_dir']
    if not folder.is_dir():
        return dict()
    return {str(path): path.stat().st_mtime_ns
            for path in folder.glob('*_pp_q2dsff_*.fits')}


def _record(spec: dict, results: List[dict]) -> None:
    """Record the steps run, keeping the other steps of earlier runs.

    :param spec: Stage specification (outputs, obs_dir).
    :param results: Results of the steps run so far.
    :return: None.
    """
    path = Path(spec['outputs'])
    try:
        record = json.loads(path.read_text(encoding='utf-8'))
        steps = [step for step in record.get('steps') or []
                 if type(step) is dict]
        if record.get('obs_dir') != spec['obs_dir']:
            steps = []
    except (OSError, ValueError, AttributeError):
        steps = []
    done = {result['key'] for result in results}
    steps = [step for step in steps if step.get('key') not in done] + results
    order = [key for key, _ in STEPS]
    steps.sort(key=lambda step: order.index(step['key'])
               if step.get('key') in order else len(order))
    path.write_text(json.dumps(dict(obs_dir=spec['obs_dir'], steps=steps),
                               indent=1), encoding='utf-8')


def main(argv: List[str]) -> int:
    """Run the combined lamp extractions of a specification.

    :param argv: [spec.json].
    :return: 0 when every step succeeded, 1 otherwise.
    """
    if len(argv) != 1:
        print('Usage: lamp_extract.py <spec.json>', file=sys.stderr)
        return 2
    spec = json.loads(Path(argv[0]).read_text(encoding='utf-8'))
    instrument = str(spec['instrument']).lower()
    module = _import(
        'apero.recipes.{0}.apero_extract_{0}'.format(instrument))
    # the arguments of the quick-look lamp extractions of apero_processing
    #    (eng_seq EXTQUICK_HC/EXTQUICK_FP): the reference fiber
    definitions = _import(
        'apero.instruments.{0}.recipe_definitions'.format(instrument))
    spec.setdefault('arguments', dict()).setdefault(
        'fiber', definitions.ref_fiber)
    path = os.environ.get('APERO_PROGRESS_FILE')
    write_event = _writer(path) if path else None
    if write_event is not None:
        write_event('run_start', recipe=__NAME__, scope='recipe_body')
        progress.set_writer(write_event)
        progress.start('Recipe')
        progress.start('Process run list')
    steps = spec['steps']
    results = []
    status = 'complete'
    try:
        for number, step in enumerate(steps):
            if write_event is not None:
                progress.start_child(item_label(number, step['key'],
                                                step['files']))
            depth = len(progress.current_path())
            result = dict(key=step['key'], files=step['files'],
                          success=False, outputs=[])
            try:
                result = run_step(module, spec, step)
            except BaseException as exception:
                print('{0} failed: {1}: {2}'.format(
                    step['key'], type(exception).__name__, exception),
                    flush=True)
                if not isinstance(exception, Exception):
                    raise
            finally:
                if write_event is not None:
                    while len(progress.current_path()) >= depth > 0:
                        progress.end(status='complete' if result['success']
                                     else 'failed')
            results.append(result)
            # the outputs recorded so far (static_wave reads them)
            _record(spec, results)
            if not result['success']:
                status = 'failed'
                break
    finally:
        if write_event is not None:
            while progress.current_path():
                progress.end(status=status)
            write_event('run_end', status=status, scope='recipe_body')
            progress.set_writer(None)
    return 0 if status == 'complete' else 1


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

# =============================================================================
# End of code
# =============================================================================
