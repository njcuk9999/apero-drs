#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Provide profile-free, deliberately limited onboarding commands."""

import argparse
import json
import shlex
import sys
import time
from pathlib import Path
from typing import Any, Optional, Sequence

import apero
import aperocore
from aperocore import drs_lang
from aperocore.base import resources
from aperocore.core import drs_log
from aperocore.core import drs_misc
from apero.tools.module.new_install import comparison
from apero.tools.module.new_install import controller
from apero.tools.module.new_install import diagnostics
from apero.tools.module.new_install import execution
from apero.tools.module.new_install import file_inventory
from apero.tools.module.new_install import fibers
from apero.tools.module.new_install import inventory
from apero.tools.module.new_install import publish
from apero.tools.module.new_install import raw
from apero.tools.module.new_install import review
from apero.tools.module.new_install import runner
from apero.tools.module.new_install import workflow
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.cli'
__version__ = apero.__version__
__authors__ = apero.__authors__
__date__ = apero.__date__
SCAN_MAX_FILES = 1000
SCAN_MAX_DEPTH = 8
SCAN_MAX_HEADER_BYTES = 115200
PUBLISH_ACTIONS = ('state', 'dry-run', 'apply', 'undo', 'verify', 'git',
                   'step', 'assets')

# =============================================================================
# Define classes
# =============================================================================
class Parser(argparse.ArgumentParser):
    """Keep parser errors localized and avoid echoing sensitive arguments."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Construct an argparse parser with localized built-in help.

        :param args: Positional argparse constructor arguments.
        :param kwargs: Keyword argparse constructor arguments.
        :return: None.
        """
        kwargs['add_help'] = False
        super().__init__(*args, **kwargs)
        self._positionals.title = _text(20)
        self._optionals.title = _text(21)
        self.add_argument('-h', '--help', action='help', help=_text(19))

    def error(self, message: str) -> None:
        """Reject invalid arguments without printing their values.

        :param message: Internal argparse diagnostic, deliberately omitted.
        :return: None; exits with status two.
        """
        self.exit(2, _text(18) + '\n')

    def format_help(self) -> str:
        """Localize argparse's standard usage heading.

        :return: Formatted localized help.
        """
        return super().format_help().replace('usage:', _text(22) + ':', 1)


# =============================================================================
# Define functions
# =============================================================================
def _text(number: int) -> str:
    """Fetch one onboarding language entry without loading a profile.

    :param number: Numeric suffix of an onboarding language entry.
    :return: Localized message.
    """
    return str(drs_lang.textentry(f'40-530-{number:05d}'))


def _sanitize_argv(argv: Sequence[str]) -> list[str]:
    """Redact path-bearing arguments before displaying a validated command.

    :param argv: Validated command arguments, excluding the program name.
    :return: Command tokens with filesystem and structured values redacted.
    """
    path_options = {
        '--workspace', '--raw', '--protect', '--recipe-definitions',
        '--file-definitions', '--constants', '--keywords',
        '--default-constants', '--default-keywords', '--instrument-source'
    }
    structured_options = {'--decision', '--options'}
    output = []
    index = 0
    while index < len(argv):
        argument = str(argv[index])
        output.append(argument)
        if argument in path_options or argument in structured_options:
            if index + 1 < len(argv):
                output.append('<redacted>')
                index += 1
        elif argument == '--instrument' and index + 3 < len(argv):
            output.extend([str(argv[index + 1]), '<redacted>', '<redacted>'])
            index += 3
        index += 1
    return output


def _explicit_arguments(argv: Sequence[str]) -> list[tuple[str, str]]:
    """Describe options explicitly supplied to a validated command.

    :param argv: Validated command arguments, excluding the program name.
    :return: Uppercase labels and argument values in command-line order.
    """
    output = []
    iterator = iter(enumerate(argv))
    for index, argument in iterator:
        if index == 0 and not argument.startswith('-'):
            output.append(('MODE', argument))
            continue
        if not argument.startswith('--'):
            continue
        name, separator, value = argument[2:].partition('=')
        if separator:
            output.append((name.upper(), value))
            continue
        next_index = index + 1
        has_value = next_index < len(argv) and not argv[next_index].startswith(
            '--')
        if has_value:
            next(iterator)
            output.append((name.upper(), argv[next_index]))
        else:
            output.append((name.upper(), 'True'))
    return output


def _display_startup(argv: Sequence[str]) -> None:
    """Print the standard APERO splash for a validated onboarding command.

    :param argv: Validated command arguments, excluding the program name.
    :return: None.
    """
    pid, timestamp = drs_misc.assign_pid()
    branch, _ = drs_misc.git_runtime_stats(_checkout())
    splash_params = dict(drs_log.MPARAMS)
    splash_params['LOG.HEADER'] = '*' * 75
    metadata = dict()
    metadata['OBS.INSTRUMENT'] = 'APERO'
    metadata['PID'] = pid
    metadata['DRS.VERSION'] = __version__
    metadata['PYVERSION'] = drs_misc.python_runtime_version()
    metadata['GIT_BRANCH'] = branch
    metadata['TIME_NOW'] = timestamp
    drs_log.display_drs_title(splash_params, metadata, printonly=True,
                              option='NEW-INST', logo=resources.apero_logo())
    safe_argv = _sanitize_argv(argv)
    command = 'apero_new_inst.py {0}'.format(shlex.join(safe_argv))
    arguments = _explicit_arguments(safe_argv)
    drs_log.display_run_arguments(splash_params, command, arguments,
                                  printonly=True, option='NEW-INST')


def _parser() -> Parser:
    """Build the supported commands without exposing workflow transitions.

    :return: Configured argument parser.
    """
    parser = Parser(description=_text(1))
    commands = parser.add_subparsers(dest='command', required=True,
                                     title=_text(20), metavar=_text(20))
    init = commands.add_parser('init', help=_text(2), description=_text(2))
    status = commands.add_parser('status', help=_text(3),
                                 description=_text(3))
    scan = commands.add_parser('scan-raw', help=_text(23),
                               description=_text(23))
    gui = commands.add_parser('gui', help=_text(40), description=_text(40))
    gui.add_argument('--port', type=_port, default=0, help=_text(41))
    gui.add_argument('--headless', action='store_true', help=_text(42))
    gui.add_argument('--kill', action='store_true', help=_text(231))
    prepare = commands.add_parser('prepare', help=_text(96),
                                  description=_text(96))
    prepare.add_argument('--workspace', required=True, help=_text(5))
    prepare.add_argument('--raw', required=True, help=_text(8))
    prepare.add_argument('--protect', action='append', default=[],
                         help=_text(9))
    prepare.add_argument('--stage', required=True, help=_text(97))
    prepare.add_argument('--options', default='{}', help=_text(98))
    run_stage = commands.add_parser('run-stage', help=_text(107),
                                    description=_text(107))
    run_stage.add_argument('--workspace', required=True, help=_text(5))
    run_stage.add_argument('--raw', required=True, help=_text(8))
    run_stage.add_argument('--protect', action='append', default=[],
                           help=_text(9))
    run_stage.add_argument('--stage', required=True, help=_text(97))
    run_stage.add_argument('--options', default='{}', help=_text(98))
    revalidate = commands.add_parser('revalidate-raw', help=_text(99),
                                     description=_text(99))
    revalidate.add_argument('--workspace', required=True, help=_text(5))
    revalidate.add_argument('--raw', required=True, help=_text(8))
    revalidate.add_argument('--protect', action='append', default=[],
                            help=_text(9))
    transition = commands.add_parser('transition', help=_text(100),
                                     description=_text(100))
    transition.add_argument('--workspace', required=True, help=_text(5))
    transition.add_argument('--raw', required=True, help=_text(8))
    transition.add_argument('--protect', action='append', default=[],
                            help=_text(9))
    transition.add_argument('--revision', required=True, type=int)
    transition.add_argument('--stage', required=True, help=_text(97))
    transition.add_argument('--status', required=True,
                            choices=controller.STATUSES)
    transition.add_argument('--decision', default='{}', help=_text(101))
    review_cmd = commands.add_parser('review', help=_text(584),
                                     description=_text(584))
    review_cmd.add_argument('--report', action='store_true', help=_text(585))
    publish_cmd = commands.add_parser('publish', help=_text(586),
                                      description=_text(586))
    publish_cmd.add_argument('action', choices=PUBLISH_ACTIONS,
                             help=_text(587))
    publish_cmd.add_argument('--plan', help=_text(588))
    publish_cmd.add_argument('--step', choices=publish.STEPS, help=_text(589))
    publish_cmd.add_argument('--status', choices=('done', 'skipped', 'pending'),
                             help=_text(590))
    for selected in (init, status, scan, review_cmd, publish_cmd):
        selected.add_argument('--workspace', required=True, help=_text(5))
        selected.add_argument('--raw', required=True, help=_text(8))
        selected.add_argument('--protect', action='append', default=[],
                              help=_text(9))
    init.add_argument('--instrument', required=True, help=_text(6))
    choices = ('SPIROU', 'NIRPS_HA', 'NIRPS_HE')
    init.add_argument('--base', required=True, choices=choices, help=_text(7))
    scan.add_argument('--card', required=True, action='append', help=_text(24))
    listing = commands.add_parser('inventory', help=_text(4),
                                  description=_text(4))
    listing.add_argument('--recipe-definitions', help=_text(10))
    listing.add_argument('--file-definitions', help=_text(11))
    listing.add_argument('--constants', help=_text(12))
    listing.add_argument('--keywords', help=_text(13))
    listing.add_argument('--legacy', action='store_true', help=_text(14))
    compare = commands.add_parser('compare', help=_text(25),
                                  description=_text(25))
    compare.add_argument('--default-constants', required=True, help=_text(26),
                         metavar=_text(33))
    compare.add_argument('--default-keywords', required=True, help=_text(27),
                         metavar=_text(34))
    compare.add_argument('--instrument', action='append', nargs=3,
                         help=_text(28),
                         metavar=(_text(32), _text(33), _text(34)))
    audit = commands.add_parser('audit-fibers', help=_text(29),
                                description=_text(29))
    audit.add_argument('--recipe-definitions', required=True, help=_text(30),
                       metavar=_text(33))
    audit.add_argument('--instrument-source', required=True, help=_text(31),
                       metavar=_text(33))
    return parser


def _port(value: str) -> int:
    """Validate a TCP port without echoing invalid input.

    :param value: Command-line port value.
    :return: Port in the range zero through 65535.
    :raises ValueError: If the value is outside the supported range.
    """
    port = int(value)
    if not 0 <= port <= 65535:
        raise ValueError
    return port


def _directory(value: str) -> str:
    """Resolve an explicitly selected existing directory.

    :param value: Directory path supplied by the user.
    :return: Canonical absolute directory path.
    :raises ValueError: If the value is empty or not a directory.
    """
    if not value.strip():
        raise ValueError
    path = Path(value).resolve(strict=True)
    if not path.is_dir():
        raise ValueError
    return str(path)


def _checkout() -> str:
    """Find the source checkout or the real installed APERO package.

    :return: Canonical checkout or installed package directory.
    """
    # Source trees protect the whole checkout, not just the Python package.
    for parent in Path(__file__).resolve().parents:
        if (parent / '.git').exists() and (parent / 'apero-core').is_dir():
            if (parent / 'apero-drs' / 'apero').is_dir():
                return str(parent)
    # Wheels have no checkout; protect the actual imported package instead.
    return str(Path(apero.__file__).resolve(strict=True).parent)


def _roots(raw: str, protected: list) -> tuple:
    """Resolve explicit roots and protect the checkout and actual packages.

    :param raw: Explicit raw-data directory.
    :param protected: Explicit profile and shared-data directories.
    :return: Canonical raw root and sorted, deduplicated protection list.
    """
    raw_root = _directory(raw)
    roots = [_directory(value) for value in protected]
    apero_root = str(Path(apero.__file__).resolve(strict=True).parent)
    core_root = str(Path(aperocore.__file__).resolve(strict=True).parent)
    roots.extend([raw_root, _checkout(), apero_root, core_root])
    return raw_root, sorted(set(roots))


def _init(options: argparse.Namespace) -> None:
    """Create a workspace with its explicit roots in the initial manifest.

    :param options: Parsed initialization options.
    :return: None.
    :raises Exception: If validation or the workspace transaction fails.
    """
    raw, roots = _roots(options.raw, options.protect)
    if not options.instrument.strip():
        raise ValueError
    # A failed mkdir, lock or publication may leave state; never delete it.
    try:
        init_args = [options.workspace, roots, raw, options.instrument,
                     options.base]
        controller.initialize(*init_args)
    except Exception:
        print(_text(17), file=sys.stderr)
        raise
    print(_text(15))


def _verified_manifest(options: argparse.Namespace) -> tuple:
    """Load a manifest only with its exact original protection roots.

    :param options: Parsed workspace and root options.
    :return: Canonical raw root, protected roots, and manifest.
    :raises ValueError: If the persisted protection inputs differ.
    """
    raw, roots = _roots(options.raw, options.protect)
    manifest = workspace.load_manifest(options.workspace, roots)
    inputs = dict(raw_root=raw, protected_roots=roots)
    if manifest['inputs'] != inputs:
        raise ValueError
    return raw, roots, manifest


def _status(options: argparse.Namespace) -> None:
    """Read visible stage identifiers and states with the original roots.

    :param options: Parsed status options.
    :return: None.
    :raises ValueError: If protection inputs or observed revision differ.
    """
    raw_root, roots, manifest = _verified_manifest(options)
    result = controller.progress(options.workspace, roots)
    if result['revision'] != manifest['revision']:
        raise ValueError
    steps = [dict(id=step['id'], status=step['status'])
             for step in result['steps']]
    print(json.dumps(dict(revision=result['revision'], steps=steps)))


def _scan_raw(options: argparse.Namespace) -> None:
    """Report bounded raw header observations without updating the workspace.

    :param options: Parsed root and requested card options.
    :return: None.
    :raises ValueError: If protection inputs or card names are invalid.
    """
    raw_root, roots, manifest = _verified_manifest(options)
    scan_args = [raw_root, options.card, SCAN_MAX_FILES, SCAN_MAX_DEPTH,
                 SCAN_MAX_HEADER_BYTES]
    result = raw.scan_raw(*scan_args)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


def _inventory(options: argparse.Namespace) -> None:
    """Parse explicitly named files without executing source or writing.

    :param options: Parsed inventory options.
    :return: None.
    """
    result = dict()
    if options.recipe_definitions:
        source = Path(options.recipe_definitions).read_text(encoding='utf-8')
        result['recipe_definitions'] = inventory.inventory_sequences(source)
    if options.file_definitions:
        source = Path(options.file_definitions).read_text(encoding='utf-8')
        result['file_definitions'] = file_inventory.inventory_files(source)
    for field, kind in (('constants', 'CDict'), ('keywords', 'KDict')):
        filename = getattr(options, field)
        if filename:
            source = Path(filename).read_text(encoding='utf-8')
            legacy_kind = kind if options.legacy else ''
            result[field] = inventory.inventory_registries(source, legacy_kind)
    print(json.dumps(result, ensure_ascii=False))


def _compare(options: argparse.Namespace) -> None:
    """Compare explicitly supplied registry sources without evaluating them.

    :param options: Parsed default and instrument source paths.
    :return: None.
    """
    defaults = Path(options.default_constants).read_text(encoding='utf-8')
    keywords = Path(options.default_keywords).read_text(encoding='utf-8')
    instruments = []
    for name, constants_path, keywords_path in options.instrument or []:
        constants = Path(constants_path).read_text(encoding='utf-8')
        instrument_keywords = Path(keywords_path).read_text(encoding='utf-8')
        instruments.append((name, constants, instrument_keywords))
    # Expression differences are source evidence, not evaluated values.
    result = comparison.compare_registries(defaults, keywords, instruments)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


def _prepare(options: argparse.Namespace) -> None:
    """Prepare one explicitly selected onboarding stage.

    :param options: Parsed workspace, stage and stage-specific options.
    :return: None; JSON is printed to standard output.
    """
    raw_root, roots, manifest = _verified_manifest(options)
    options_json = json.loads(options.options)
    if type(options_json) is not dict:
        raise ValueError
    if 'checkout' not in options_json:
        checkout = _checkout()
        options_json['checkout'] = checkout
    result = workflow.prepare_stage(options.workspace, roots,
                                    options.stage, options_json)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


def _run_stage(options: argparse.Namespace) -> None:
    """Run one allowlisted stage synchronously in its isolated profile.

    :param options: Parsed workspace, stage and stage-specific options.
    :return: None; writes command and return-code provenance to stdout.
    """
    raw_root, roots, manifest = _verified_manifest(options)
    stage_options = json.loads(options.options)
    if type(stage_options) is not dict:
        raise ValueError
    prepared = runner.prepare(options.workspace, roots, options.stage,
                              stage_options.get('include_optional'))
    result = runner.run_sync(prepared)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    if result['returncode'] != 0:
        raise RuntimeError('Onboarding stage failed')


def _revalidate_raw(options: argparse.Namespace) -> None:
    """Revalidate persisted raw observations before later stage work.

    :param options: Parsed workspace and exact protected roots.
    :return: None; JSON is printed to standard output.
    """
    raw_root, roots, manifest = _verified_manifest(options)
    result = workflow.revalidate_raw(options.workspace, roots)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


def _transition(options: argparse.Namespace) -> None:
    """Record one explicit guided-stage transition.

    :param options: Parsed revision, stage, status and decision object.
    :return: None; JSON is printed to standard output.
    """
    raw_root, roots, manifest = _verified_manifest(options)
    decision = json.loads(options.decision)
    if type(decision) is not dict:
        raise ValueError
    if options.stage == 'raw' and options.status == 'completed':
        result = workflow.complete_raw(options.workspace, roots,
                                       options.revision, decision)
    elif options.stage == 'configuration' and options.status == 'completed':
        result = workflow.complete_configuration(
            options.workspace, roots, options.revision, decision)
    elif options.stage == 'review' and options.status == 'completed':
        # the marks are checked against the review as it is now
        from apero.tools.module.new_install import gui
        result = review.complete(options.workspace, roots, options.revision,
                                 gui._build_review(options.workspace,
                                                   manifest), decision)
    elif options.stage == 'publish' and options.status == 'completed':
        # done once the instrument is published and every later step is
        #    done or skipped
        completed = publish.completion(Path(options.workspace).resolve(
            strict=True))
        result = controller.transition(options.workspace, roots,
                                       options.revision, options.stage,
                                       options.status, completed)
    elif (options.stage in execution.EXECUTION_STAGES
          and options.status == 'completed'):
        # a run stopped at a checkpoint has not made every output
        if runner.attempt_is_partial(manifest, options.stage):
            raise ValueError(_text(303))
        result = execution.complete(options.workspace, roots,
                                    options.revision, options.stage, decision)
    else:
        result = controller.transition(options.workspace, roots,
                                       options.revision, options.stage,
                                       options.status, decision)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


def _review(options: argparse.Namespace) -> None:
    """Show the review of every calibration stage (and write its report).

    :param options: Parsed workspace options and --report.
    :return: None; JSON is printed to standard output.
    """
    from apero.tools.module.new_install import gui
    from apero.tools.module.new_install import review_report
    raw_root, roots, manifest = _verified_manifest(options)
    data = gui._build_review(options.workspace, manifest)
    stages = []
    for stage in data['stages']:
        stages.append(dict(stage=stage['stage'], status=stage['status'],
                           flags=[dict(level=flag['level'],
                                       code=flag['code'])
                                  for flag in stage['flags']]))
    decision, approved = gui._report_decision(manifest, None)
    result = dict(revision=manifest['revision'], stages=stages,
                  summary=data['summary'], approved=approved,
                  marks=review.MARKS)
    if options.report:
        root = Path(options.workspace).resolve(strict=True)
        pdf_path, _ = review_report.write(root, data, decision, approved)
        result['report'] = str(pdf_path.relative_to(root))
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


def _publish(options: argparse.Namespace) -> None:
    """Run one publication action (the same functions as the GUI page).

    :param options: Parsed workspace options, action, plan, step, status.
    :return: None; JSON is printed to standard output.
    """
    from apero.tools.module.new_install import gui
    raw_root, roots, manifest = _verified_manifest(options)
    publish.check_available(options.workspace, roots)
    root = Path(options.workspace).resolve(strict=True)
    checkout = Path(_checkout())
    action = options.action
    if action == 'state':
        result = gui.publish_summary(options.workspace, manifest, checkout)
    elif action == 'dry-run':
        plan = publish.dry_run(root, manifest, checkout, apero.__version__)
        result = gui._public_plan(plan)
    elif action == 'apply':
        if not options.plan:
            raise ValueError('apply needs --plan (printed by the dry run)')
        record = gui.publish_apply(options.workspace, manifest, checkout,
                                   options.plan)
        result = dict(files=len(record['files']))
    elif action == 'undo':
        result = publish.undo(root, checkout)
    elif action == 'verify':
        profile = Path(gui._profile_config(options.workspace, manifest))
        result = publish.verify(root, checkout, profile)
    elif action == 'git':
        if options.step not in ('branch', 'commit', 'push', 'pr'):
            raise ValueError('git needs --step branch, commit, push or pr')
        result = publish.run_git_step(root, checkout, options.step)
    elif action == 'step':
        if options.step is None or options.status is None:
            raise ValueError('step needs --step and --status')
        if publish.load_record(root) is None:
            raise ValueError('Publish the instrument first')
        result = publish.set_step(root, options.step, options.status)
    else:
        profile = Path(gui._profile_config(options.workspace, manifest))
        publish.start_assets(root, checkout, profile)
        # the command line waits for the upload (its log is in publish/)
        publish.UPLOADS[str(root)].wait()
        result = publish.assets_state(root)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    if action in ('verify', 'git', 'assets'):
        failed = (result.get('ok') is False
                  or result.get('status') == 'failed')
        if failed:
            raise RuntimeError('Publication step failed')


def _audit_fibers(options: argparse.Namespace) -> None:
    """Audit explicit fiber sources while retaining their supplied paths.

    :param options: Parsed recipe and instrument source paths.
    :return: None.
    """
    recipe_path = options.recipe_definitions
    instrument_path = options.instrument_source
    recipe_source = Path(recipe_path).read_text(encoding='utf-8')
    instrument_source = Path(instrument_path).read_text(encoding='utf-8')
    audit_args = [recipe_source, instrument_source, recipe_path,
                  instrument_path]
    # Discrepancies and method bodies are evidence, not evaluated truth.
    result = fibers.audit_fibers(*audit_args)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run one bounded CLI command and sanitize all reported errors.

    :param argv: Optional arguments, excluding the program name.
    :return: Zero on success, otherwise a nonzero exit status.
    """
    selected = list(sys.argv[1:] if argv is None else argv)
    options = _parser().parse_args(selected)
    _display_startup(selected)
    started = time.monotonic()
    success = False
    try:
        if options.command == 'init':
            _init(options)
        elif options.command == 'status':
            _status(options)
        elif options.command == 'scan-raw':
            _scan_raw(options)
        elif options.command == 'gui':
            from apero.tools.module.new_install import gui
            gui.serve(options.port, options.headless, options.kill)
        elif options.command == 'compare':
            _compare(options)
        elif options.command == 'prepare':
            _prepare(options)
        elif options.command == 'run-stage':
            _run_stage(options)
        elif options.command == 'revalidate-raw':
            _revalidate_raw(options)
        elif options.command == 'transition':
            _transition(options)
        elif options.command == 'review':
            _review(options)
        elif options.command == 'publish':
            _publish(options)
        elif options.command == 'audit-fibers':
            _audit_fibers(options)
        else:
            _inventory(options)
        success = True
    except Exception as error:
        paths = [getattr(options, 'workspace', ''), getattr(options, 'raw', '')]
        paths.extend(getattr(options, 'protect', []) or [])
        print(diagnostics.safe_error(error, paths), file=sys.stderr)
        return 1
    finally:
        splash_params = dict(drs_log.MPARAMS)
        splash_params['LOG.HEADER'] = '*' * 75
        duration = time.monotonic() - started
        drs_log.display_completion(splash_params, success,
                                   recipename='apero_new_inst.py',
                                   duration=duration, printonly=True,
                                   option='NEW-INST')
    return 0


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    sys.exit(main())

# =============================================================================
# End of code
# =============================================================================