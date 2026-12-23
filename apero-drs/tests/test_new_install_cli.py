#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Exercise the bounded onboarding CLI without an APERO profile."""

import json
import os
import runpy
import subprocess
import sys
from pathlib import Path
from typing import Any

import apero
import aperocore
import pytest
from astropy.io import fits
from aperocore import drs_lang
from aperocore.core import drs_log
from aperocore.drs_lang.tables import default_text
from apero.tools.module.new_install import cli
from apero.tools.module.new_install import comparison
from apero.tools.module.new_install import fibers
from apero.tools.module.new_install import diagnostics

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tests.test_new_install_cli'
__version__ = apero.__version__
__authors__ = apero.__authors__
__date__ = apero.__date__

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'apero-drs/apero/tools/recipes/dev/apero_new_inst.py'
BOOTSTRAP = (
    'import builtins, runpy, socket, sys\n'
    'original = builtins.__import__\n'
    'def guarded(name, *args, **kwargs):\n'
    "    if name in ('apero.base', 'apero.base.base',\n"
    "                'apero.utils.drs_startup'):\n"
    '        raise AssertionError(name)\n'
    '    return original(name, *args, **kwargs)\n'
    'def deny(*args, **kwargs):\n'
    "    raise AssertionError('network access')\n"
    'builtins.__import__ = guarded\n'
    'socket.socket.connect = deny\n'
    'socket.socket.connect_ex = deny\n'
    'socket.create_connection = deny\n'
    'sys.argv = sys.argv[1:]\n'
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
)

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
@pytest.fixture(autouse=True)
def development_params(spirou_params: Any) -> None:
    """Use APERO's profile-free development setup for each test.

    :param spirou_params: Development parameters fixture.
    :return: None.
    """
    assert spirou_params is not None


def _run(cwd: Path, arguments: list) -> subprocess.CompletedProcess:
    """Execute the entry point with profile and network access disabled.

    :param cwd: Isolated subprocess working directory.
    :param arguments: CLI arguments.
    :return: Completed subprocess result.
    """
    environment = dict(os.environ)
    environment.pop('DRS_UCONFIG', None)
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    paths = [str(ROOT / 'apero-core'), str(ROOT / 'apero-drs')]
    environment['PYTHONPATH'] = os.pathsep.join(paths)
    command = [sys.executable, '-c', BOOTSTRAP, str(SCRIPT)] + arguments
    return subprocess.run(command, cwd=cwd, env=environment,
                          capture_output=True, text=True)


@pytest.fixture
def paths(tmp_path: Path) -> dict:
    """Create isolated raw and protected directories with sentinels.

    :param tmp_path: Temporary test directory.
    :return: Named paths for the CLI tests.
    """
    raw = tmp_path / 'raw'
    protected = tmp_path / 'protected'
    raw.mkdir()
    protected.mkdir()
    (raw / 'sentinel').write_text('raw', encoding='utf-8')
    (protected / 'sentinel').write_text('protected', encoding='utf-8')
    return dict(raw=raw, protected=protected, workspace=tmp_path / 'work')


def _root_options(paths: dict) -> list:
    """Build explicit workspace and protection arguments.

    :param paths: Named isolated paths.
    :return: Command-line arguments for all mandatory root options.
    """
    return ['--workspace', str(paths['workspace']), '--raw', str(paths['raw']),
            '--protect', str(paths['protected'])]


def _init_options(paths: dict) -> list:
    """Build explicit initialization arguments.

    :param paths: Named isolated paths.
    :return: Complete initialization arguments.
    """
    return (_root_options(paths)
            + ['--instrument', 'NEW', '--base', 'SPIROU'])


def _sentinels(paths: dict) -> None:
    """Check that external data remain unchanged.

    :param paths: Named isolated paths.
    :return: None.
    """
    assert (paths['raw'] / 'sentinel').read_text() == 'raw'
    assert (paths['protected'] / 'sentinel').read_text() == 'protected'


def _plain_console(text: str) -> str:
    """Remove APERO console colors for stable splash assertions.

    :param text: Captured console output.
    :return: Plain terminal text without ANSI color sequences.
    """
    return drs_log.ANSI_ESCAPE.sub('', text)


def test_diagnostics_keep_cause_and_redact_paths(tmp_path: Path) -> None:
    """Keep actionable causes while removing absolute workspace paths.

    :param tmp_path: Isolated path used to verify redaction.
    :return: None.
    """
    selected = str(tmp_path / 'private-workspace')
    detail = diagnostics.safe_error(
        ValueError('Missing constants.py under {0}'.format(selected)),
        [selected])
    assert 'Missing constants.py' in detail
    assert selected not in detail
    assert 'selected path' in detail
    empty = diagnostics.safe_error(ValueError())
    assert 'required' in empty.lower() or 'incomplete' in empty.lower()


def test_startup_splash_is_profile_free(tmp_path: Path) -> None:
    """Print the APERO splash through WLOG without a configured profile.

    :param tmp_path: Empty subprocess directory.
    :return: None.
    """
    result = _run(tmp_path, ['inventory'])
    assert result.returncode == 0
    assert json.loads(result.stdout) == dict()
    console = _plain_console(result.stderr)
    assert 'APERO @PID-' in console
    assert '|NEW-INST|' in console
    assert '█████' in result.stderr
    assert 'Time now' in result.stderr
    assert 'DRS_UCONFIG: Not set' in result.stderr
    assert 'apero_new_inst.py inventory' in result.stderr
    assert 'Arguments used:' in result.stderr
    assert '--MODE: inventory' in result.stderr
    assert 'apero_new_inst.py has been successfully completed' in console
    assert list(tmp_path.iterdir()) == []


def test_failure_splash_is_profile_free(tmp_path: Path) -> None:
    """Report a failed onboarding command without loading a profile.

    :param tmp_path: Isolated subprocess working directory.
    :return: None.
    """
    missing = tmp_path / 'missing.py'
    result = _run(tmp_path, ['inventory', '--constants', str(missing)])
    console = _plain_console(result.stderr)
    assert result.returncode == 1
    assert 'apero_new_inst.py has NOT been successfully completed' in console
    assert str(missing) not in console


def test_help_is_profile_free_and_read_only(tmp_path: Path) -> None:
    """Display help without creating files or offering transitions.

    :param tmp_path: Empty subprocess directory.
    :return: None.
    """
    result = _run(tmp_path, ['--help'])
    assert result.returncode == 0, result.stderr
    commands = ('init', 'status', 'inventory', 'scan-raw', 'gui',
                'compare', 'audit-fibers')
    assert all(name in result.stdout for name in commands)
    assert 'mark' not in result.stdout
    assert list(tmp_path.iterdir()) == []


def test_init_and_status_without_extra_roots(paths: dict,
                                             tmp_path: Path) -> None:
    """Allow CLI use without optional extra workspace exclusions.

    :param paths: Isolated workspace and protected data.
    :param tmp_path: Subprocess working directory.
    :return: None.
    """
    root_options = ['--workspace', str(paths['workspace']),
                    '--raw', str(paths['raw'])]
    init_options = root_options + ['--instrument', 'NEW', '--base', 'SPIROU']
    result = _run(tmp_path, ['init'] + init_options)
    assert result.returncode == 0, result.stderr
    result = _run(tmp_path, ['status'] + root_options)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['steps'][0]['id'] == 'workspace'
    _sentinels(paths)


def test_init_and_status_preserve_roots(paths: dict, tmp_path: Path) -> None:
    """Persist all roots and show only controller-visible stage states.

    :param paths: Isolated workspace and protected data.
    :param tmp_path: Subprocess working directory.
    :return: None.
    """
    extra = tmp_path / 'extra'
    extra.mkdir()
    options = _init_options(paths) + ['--protect', str(extra)]
    result = _run(tmp_path, ['init'] + options)
    assert result.returncode == 0, result.stderr
    manifest_path = paths['workspace'] / 'workspace.json'
    manifest = json.loads(manifest_path.read_text())
    assert manifest['revision'] == 0
    assert manifest['inputs']['raw_root'] == str(paths['raw'].resolve())
    expected = {str(ROOT), str(paths['raw']), str(paths['protected']),
                str(extra), str(Path(apero.__file__).resolve().parent),
                str(Path(aperocore.__file__).resolve().parent)}
    assert set(manifest['inputs']['protected_roots']) == expected
    expected_step = dict(status='completed', decision=dict(created=True))
    assert manifest['steps'] == dict(workspace=expected_step)
    before = manifest_path.read_bytes()
    options = _root_options(paths) + ['--protect', str(extra)]
    result = _run(tmp_path, ['status'] + options)
    assert result.returncode == 0, result.stderr
    expected_steps = [dict(id='workspace', status='completed'),
                      dict(id='raw', status='pending')]
    assert json.loads(result.stdout)['steps'] == expected_steps
    assert manifest_path.read_bytes() == before
    result = _run(tmp_path, ['status'] + _root_options(paths))
    assert result.returncode != 0
    assert manifest_path.read_bytes() == before
    options = _root_options(paths) + ['--protect', str(extra)]
    options[options.index('--raw') + 1] = str(extra)
    result = _run(tmp_path, ['status'] + options)
    assert result.returncode != 0
    options = ['--workspace', str(paths['workspace']), '--raw', str(extra)]
    result = _run(tmp_path, ['status'] + options)
    assert result.returncode != 0
    assert manifest_path.read_bytes() == before
    _sentinels(paths)


@pytest.mark.parametrize('phase', ['directory', 'lock', 'publication'])
def test_partial_initialization_is_not_removed(paths: dict, monkeypatch: Any,
                                               capsys: Any,
                                               phase: str) -> None:
    """Report initialization failures without removing workspace state.

    :param paths: Isolated workspace and protected data.
    :param monkeypatch: Pytest monkeypatch fixture.
    :param capsys: Pytest output capture fixture.
    :param phase: Initialization operation to fail.
    :return: None.
    """
    def fail_operation(*args: Any, **kwargs: Any) -> None:
        """Simulate a failed manifest transaction.

        :param args: Positional manifest arguments.
        :param kwargs: Keyword manifest arguments.
        :return: None; always raises.
        :raises OSError: Simulated write failure.
        """
        raise OSError('sensitive failure')

    operations = dict(directory='_workspace_dir', lock='_lock',
                      publication='_write')
    monkeypatch.setattr(cli.workspace, operations[phase], fail_operation)
    result = cli.main(['init'] + _init_options(paths))
    assert result != 0
    error = capsys.readouterr().err
    assert str(drs_lang.textentry('40-530-00017')) in error
    assert 'sensitive failure' not in error
    assert not (paths['workspace'] / 'workspace.json').exists()
    if phase == 'publication':
        assert (paths['workspace'] / '.workspace.lock').is_file()
    _sentinels(paths)


def test_published_initialization_survives_failure(paths: dict,
                                                    monkeypatch: Any,
                                                    capsys: Any) -> None:
    """Keep complete initial provenance if publication later reports failure.

    :param paths: Isolated workspace and protected data.
    :param monkeypatch: Pytest monkeypatch fixture.
    :param capsys: Pytest output capture fixture.
    :return: None.
    """
    original = cli.workspace._write

    def fail_after_publish(*args: Any, **kwargs: Any) -> None:
        """Raise after the complete manifest has been published.

        :param args: Positional publication arguments.
        :param kwargs: Keyword publication arguments.
        :return: None; always raises.
        :raises OSError: Simulated late publication failure.
        """
        original(*args, **kwargs)
        raise OSError('sensitive failure')

    monkeypatch.setattr(cli.workspace, '_write', fail_after_publish)
    assert cli.main(['init'] + _init_options(paths)) != 0
    error = capsys.readouterr().err
    assert str(drs_lang.textentry('40-530-00017')) in error
    assert 'sensitive failure' not in error
    manifest_path = paths['workspace'] / 'workspace.json'
    manifest = json.loads(manifest_path.read_text())
    raw_root, roots = cli._roots(str(paths['raw']), [str(paths['protected'])])
    assert manifest['revision'] == 0
    assert manifest['inputs'] == dict(raw_root=raw_root,
                                      protected_roots=roots)
    expected_step = dict(status='completed', decision=dict(created=True))
    assert manifest['steps'] == dict(workspace=expected_step)
    _sentinels(paths)


def test_scan_raw_is_profile_free_and_read_only(paths: dict,
                                                 tmp_path: Path) -> None:
    """Return only explicitly requested header observations as JSON.

    :param paths: Isolated workspace and protected data.
    :param tmp_path: Subprocess working directory.
    :return: None.
    """
    primary = fits.PrimaryHDU()
    primary.header['OBJECT'] = 'target'
    primary.header['DPRTYPE'] = 'not inferred'
    image = paths['raw'] / 'image.fits'
    primary.writeto(image)
    (paths['raw'] / 'alias.fits').symlink_to(image)
    result = _run(tmp_path, ['init'] + _init_options(paths))
    assert result.returncode == 0, result.stderr
    before = {str(path): path.read_bytes() for path in tmp_path.rglob('*')
              if path.is_file() and not path.is_symlink()}
    arguments = ['scan-raw'] + _root_options(paths) + ['--card', 'OBJECT']
    result = _run(tmp_path, arguments)
    assert result.returncode == 0, result.stderr
    assert 'APERO @PID-' in _plain_console(result.stderr)
    data = json.loads(result.stdout)
    assert data['errors'] == []
    assert data['skipped_links'] == ['alias.fits']
    assert len(data['records']) == 1
    record = data['records'][0]
    assert record['classification'] is None
    assert record['cards'] == [dict(name='OBJECT', value='target',
                                    origin='raw_header')]
    after = {str(path): path.read_bytes() for path in tmp_path.rglob('*')
             if path.is_file() and not path.is_symlink()}
    assert before == after
    _sentinels(paths)


def test_scan_raw_passes_fixed_limits(paths: dict, monkeypatch: Any,
                                      capsys: Any) -> None:
    """Pass repeatable cards and the fixed ceilings to the raw scanner.

    :param paths: Isolated workspace and protected data.
    :param monkeypatch: Pytest monkeypatch fixture.
    :param capsys: Pytest output capture fixture.
    :return: None.
    """
    assert cli.main(['init'] + _init_options(paths)) == 0
    capsys.readouterr()
    calls = []

    def scan(root: str, cards: list, files: int, depth: int,
             header_bytes: int) -> dict:
        """Record scanner arguments without touching the input directory.

        :param root: Canonical raw root.
        :param cards: Explicit requested cards.
        :param files: File count limit.
        :param depth: Directory depth limit.
        :param header_bytes: Decompressed header byte limit.
        :return: Empty JSON object.
        """
        calls.append((root, cards, files, depth, header_bytes))
        return dict()

    monkeypatch.setattr(cli.raw, 'scan_raw', scan)
    options = _root_options(paths) + ['--card', 'OBJECT', '--card', 'DATE']
    assert cli.main(['scan-raw'] + options) == 0
    assert json.loads(capsys.readouterr().out) == {}
    assert calls == [(str(paths['raw']), ['OBJECT', 'DATE'], 1000, 8, 115200)]


@pytest.mark.parametrize('extra', [[], ['--card', ''],
                                   ['--card', 'OBJECT', '--card', 'object'],
                                   ['--card', 'OBJECT', '--max-files', '0'],
                                   ['--card', 'OBJECT', '--max-depth', '-1'],
                                   ['--card', 'OBJECT', '--max-header-bytes',
                                    '2879']])
def test_scan_raw_rejects_invalid_cards_and_limits(paths: dict, tmp_path: Path,
                                                   extra: list) -> None:
    """Reject absent or invalid cards and attempts to override fixed limits.

    :param paths: Isolated workspace and protected data.
    :param tmp_path: Subprocess working directory.
    :param extra: Invalid scan arguments.
    :return: None.
    """
    result = _run(tmp_path, ['init'] + _init_options(paths))
    assert result.returncode == 0, result.stderr
    manifest = paths['workspace'] / 'workspace.json'
    before = manifest.read_bytes()
    result = _run(tmp_path, ['scan-raw'] + _root_options(paths) + extra)
    assert result.returncode != 0
    assert result.stdout == ''
    assert manifest.read_bytes() == before
    _sentinels(paths)


def test_scan_raw_requires_original_roots(paths: dict, tmp_path: Path) -> None:
    """Reject both missing protection and a different raw root.

    :param paths: Isolated workspace and protected data.
    :param tmp_path: Subprocess working directory.
    :return: None.
    """
    extra = tmp_path / 'extra'
    extra.mkdir()
    result = _run(tmp_path, ['init'] + _init_options(paths)
                  + ['--protect', str(extra)])
    assert result.returncode == 0, result.stderr
    manifest = paths['workspace'] / 'workspace.json'
    before = manifest.read_bytes()
    options = _root_options(paths) + ['--card', 'OBJECT']
    result = _run(tmp_path, ['scan-raw'] + options)
    assert result.returncode != 0
    options += ['--protect', str(extra)]
    options[options.index('--raw') + 1] = str(extra)
    result = _run(tmp_path, ['scan-raw'] + options)
    assert result.returncode != 0
    assert manifest.read_bytes() == before
    _sentinels(paths)


def test_guided_commands_are_exposed() -> None:
    """Expose guided stage preparation and revision commands in CLI help.

    :return: None.
    """
    parser = cli._parser()
    subparsers = [action for action in parser._actions
                  if hasattr(action, 'choices') and action.choices]
    choices = subparsers[0].choices
    expected = {'prepare', 'run-stage', 'revalidate-raw', 'transition',
                'review', 'publish'}
    assert expected <= set(choices)
    publish_actions = [action for action in choices['publish']._actions
                       if action.dest == 'action'][0].choices
    assert set(publish_actions) == set(cli.PUBLISH_ACTIONS)


def test_publish_waits_for_the_review(paths: dict, tmp_path: Path) -> None:
    """Refuse every publication action before the review is approved.

    :param paths: Isolated workspace and protected data.
    :param tmp_path: Subprocess working directory.
    :return: None.
    """
    root_options = ['--workspace', str(paths['workspace']),
                    '--raw', str(paths['raw'])]
    init_options = root_options + ['--instrument', 'NEW', '--base', 'SPIROU']
    assert _run(tmp_path, ['init'] + init_options).returncode == 0
    for action in ('state', 'dry-run'):
        result = _run(tmp_path, ['publish', action] + root_options)
        assert result.returncode == 1
        assert 'review is approved' in result.stderr
    assert not (paths['workspace'] / 'publish').exists()
    _sentinels(paths)


def test_protected_symlink_is_canonical(paths: dict, tmp_path: Path) -> None:
    """Resolve protected aliases and refuse workspaces under their targets.

    :param paths: Isolated workspace and protected data.
    :param tmp_path: Subprocess working directory.
    :return: None.
    """
    alias = tmp_path / 'protected-alias'
    alias.symlink_to(paths['protected'], target_is_directory=True)
    options = _init_options(paths)
    options[options.index('--protect') + 1] = str(alias)
    result = _run(tmp_path, ['init'] + options)
    assert result.returncode == 0, result.stderr
    result = _run(tmp_path, ['scan-raw'] + _root_options(paths)
                  + ['--card', 'OBJECT'])
    assert result.returncode == 0, result.stderr
    paths['workspace'] = paths['protected'] / 'work'
    options = _init_options(paths)
    options[options.index('--protect') + 1] = str(alias)
    result = _run(tmp_path, ['init'] + options)
    assert result.returncode != 0
    assert not paths['workspace'].exists()
    _sentinels(paths)


def test_installed_package_roots_without_git(paths: dict, tmp_path: Path,
                                             monkeypatch: Any) -> None:
    """Protect real package directories when no source checkout is present.

    :param paths: Isolated workspace and protected data.
    :param tmp_path: Temporary installation parent.
    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    package = tmp_path / 'site-packages' / 'apero'
    core = tmp_path / 'other-site' / 'aperocore'
    module = package / 'tools' / 'module' / 'new_install' / 'cli.py'
    module.parent.mkdir(parents=True)
    core.mkdir(parents=True)
    module.touch()
    (package / '__init__.py').touch()
    (core / '__init__.py').touch()
    monkeypatch.setattr(cli, '__file__', str(module))
    monkeypatch.setattr(cli.apero, '__file__', str(package / '__init__.py'))
    monkeypatch.setattr(cli.aperocore, '__file__', str(core / '__init__.py'))
    assert cli._checkout() == str(package)
    raw_root, roots = cli._roots(str(paths['raw']), [str(paths['protected'])])
    assert raw_root == str(paths['raw'])
    assert str(package) in roots
    assert str(core) in roots
    for protected in (package, core):
        paths['workspace'] = protected / 'work'
        assert cli.main(['init'] + _init_options(paths)) != 0
        assert not paths['workspace'].exists()


@pytest.mark.parametrize('case', ['raw_overlap', 'protected_overlap',
                                 'checkout_overlap',
                                 'parent_overlap', 'nonempty', 'symlink',
                                 'missing_raw', 'missing_protected',
                                 'missing_parent', 'invalid_base', 'blank'])
def test_init_rejects_unsafe_inputs(case: str, paths: dict,
                                    tmp_path: Path) -> None:
    """Reject unsafe or invalid inputs without changing protected data.

    :param case: Unsafe scenario identifier.
    :param paths: Isolated workspace and protected data.
    :param tmp_path: Subprocess working directory.
    :return: None.
    """
    if case == 'raw_overlap':
        paths['workspace'] = paths['raw'] / 'work'
    elif case == 'protected_overlap':
        paths['workspace'] = paths['protected'] / 'work'
    elif case == 'checkout_overlap':
        paths['workspace'] = ROOT / 'never-create-onboarding-test'
    elif case == 'parent_overlap':
        paths['workspace'] = tmp_path
    elif case == 'nonempty':
        paths['workspace'].mkdir()
        (paths['workspace'] / 'keep').write_text('keep')
    elif case == 'symlink':
        paths['workspace'].symlink_to(paths['protected'],
                                      target_is_directory=True)
    elif case == 'missing_raw':
        paths['raw'] = tmp_path / 'missing'
    elif case == 'missing_protected':
        paths['protected'] = tmp_path / 'missing'
    elif case == 'missing_parent':
        paths['workspace'] = tmp_path / 'missing' / 'work'
    options = _init_options(paths)
    if case == 'invalid_base':
        options[-1] = 'SPIP'
    elif case == 'blank':
        options[options.index('--instrument') + 1] = ' '
    result = _run(tmp_path, ['init'] + options)
    assert result.returncode != 0
    assert not (paths['workspace'] / 'workspace.json').exists()
    if case == 'nonempty':
        assert (paths['workspace'] / 'keep').read_text() == 'keep'
    if case not in ('missing_raw', 'missing_protected'):
        _sentinels(paths)
    assert (tmp_path / 'raw' / 'sentinel').read_text() == 'raw'
    assert (tmp_path / 'protected' / 'sentinel').read_text() == 'protected'


def test_inventory_static_read_only_and_legacy(tmp_path: Path) -> None:
    """Inventory explicit source files and retain unresolved constructs.

    :param tmp_path: Isolated source and working directory.
    :return: None.
    """
    sources = dict()
    sources['recipe-definitions'] = (
        "ref_seq = obj.DrsRunSequence('ref_seq', inst)\n"
        "calib_seq = obj.DrsRunSequence('calib_seq', inst)\n"
        'ref_seq.add(recipe)\n')
    sources['file-definitions'] = 'for item in items:\n    use(item)\n'
    sources['constants'] = "VALUE = OLD.copy()\nVALUE.set(value=1)\n"
    sources['keywords'] = "KEY = OLD.copy()\nKEY.set(key='A')\n"
    options = ['inventory', '--legacy']
    for name, source in sources.items():
        path = tmp_path / (name + '.py')
        path.write_text(source, encoding='utf-8')
        options.extend(['--' + name, str(path)])
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    result = _run(tmp_path, options)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert len(data['recipe_definitions']['ref_seq']) == 1
    assert data['file_definitions']['unresolved']
    assert data['constants'][0]['kind'] == 'CDict'
    assert data['keywords'][0]['kind'] == 'KDict'
    after = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert before == after


def test_inventory_failure_does_not_disclose_path(tmp_path: Path) -> None:
    """Sanitize errors and avoid writes when an input file is missing.

    :param tmp_path: Empty subprocess directory.
    :return: None.
    """
    missing = tmp_path / 'sensitive-name'
    result = _run(tmp_path, ['inventory', '--constants', str(missing)])
    assert result.returncode != 0
    assert str(missing) not in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_compare_static_sources_and_unresolved(tmp_path: Path) -> None:
    """Return the complete comparison without executing or writing sources.

    :param tmp_path: Isolated source and working directory.
    :return: None.
    """
    sources = dict()
    sources['defaults'] = (
        "CDict.add('X', group='A', value=1)\n"
        "CDict.add('X', group='B', value=2)\n"
        "CDict.add('UNKNOWN', group=dynamic, value=3)\n")
    sources['keywords'] = "KDict.add('RAW', key='CARD')\n"
    sources['first'] = (
        "CDict.set('X', group='A', value=1.0)\n"
        "CDict.set('MISSING', group='B', value=4)\n"
        "open('executed', 'w').write('unsafe')\n")
    sources['first_keys'] = "KDict.set('RAW', key='OTHER')\n"
    sources['second'] = ''
    sources['second_keys'] = ''
    files = dict()
    for name, source in sources.items():
        files[name] = tmp_path / (name + ' source.py')
        files[name].write_text(source, encoding='utf-8')
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    arguments = ['compare', '--default-constants', str(files['defaults']),
                 '--default-keywords', str(files['keywords']),
                 '--instrument', 'one:literal', str(files['first']),
                 str(files['first_keys']), '--instrument', 'two',
                 str(files['second']), str(files['second_keys'])]
    result = _run(tmp_path, arguments)
    assert result.returncode == 0, result.stderr
    assert 'APERO @PID-' in _plain_console(result.stderr)
    data = json.loads(result.stdout)
    instruments = [('one:literal', sources['first'], sources['first_keys']),
                   ('two', sources['second'], sources['second_keys'])]
    expected = comparison.compare_registries(sources['defaults'],
                                             sources['keywords'], instruments)
    assert data == expected
    assert [(entry['group'], entry['name']) for entry in data['entries']] == [
        ('A', 'X'), ('B', 'X'), (None, 'RAW')]
    difference = data['entries'][0]['overrides']['one:literal'][0]
    assert difference['expression_differences']['value'] == dict(
        default='1', override='1.0')
    assert data['entries'][1]['overrides']['two'] == []
    assert [item['source_type'] for item in data['unresolved']] == [
        'default', 'instrument']
    after = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert after == before
    result = _run(tmp_path, arguments[:5])
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['instruments'] == []


def test_audit_fibers_static_sources_and_references(tmp_path: Path) -> None:
    """Keep conflicts, unresolved expressions, and supplied source paths.

    :param tmp_path: Isolated source and working directory.
    :return: None.
    """
    recipe = ("sci_fiber = 'A'\n"
              "sci_fibers = ['B']\n"
              "ref_fiber = open('executed', 'w')\n"
              "ref_fibers = ['A']\n")
    instrument = ('class Instrument:\n'
                  '    def FIBER_KINDS(self):\n'
                  "        return open('executed', 'w')\n")
    (tmp_path / 'recipe.py').write_text(recipe, encoding='utf-8')
    (tmp_path / 'instrument.py').write_text(instrument, encoding='utf-8')
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    arguments = ['audit-fibers', '--recipe-definitions', './recipe.py',
                 '--instrument-source', './instrument.py']
    result = _run(tmp_path, arguments)
    assert result.returncode == 0, result.stderr
    assert 'APERO @PID-' in _plain_console(result.stderr)
    data = json.loads(result.stdout)
    expected = fibers.audit_fibers(recipe, instrument, './recipe.py',
                                   './instrument.py')
    assert data == expected
    kinds = {issue['kind'] for issue in data['issues']}
    assert {'singular_plural_conflict', 'unresolved_expression',
            'unresolved_pair', 'missing_method'} <= kinds
    assert data['assignments'][0]['path'] == './recipe.py'
    assert data['methods'][0]['path'] == './instrument.py'
    after = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert after == before


def test_audit_fibers_real_ilocater(tmp_path: Path) -> None:
    """Expose the legacy iLocater fiber conflict when its checkout exists.

    :param tmp_path: Empty subprocess working directory.
    :return: None.
    """
    legacy = ROOT.parent / 'apero-drs-spirou-07XXX'
    directory = legacy / 'apero/core/instruments/ilocater'
    recipe = directory / 'recipe_definitions.py'
    instrument = directory / 'pseudo_const.py'
    if not recipe.is_file() or not instrument.is_file():
        pytest.skip('External v0.7 checkout is absent')
    arguments = ['audit-fibers', '--recipe-definitions', str(recipe),
                 '--instrument-source', str(instrument)]
    result = _run(tmp_path, arguments)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    conflicts = [issue for issue in data['issues']
                 if issue['kind'] == 'singular_plural_conflict']
    assert len(conflicts) == 1
    assert [ref['name'] for ref in conflicts[0]['references']] == [
        'cal_fiber', 'cal_fibers']
    assert all(ref['path'] == str(recipe) for ref in conflicts[0]['references'])
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('arguments', [
    ['compare'],
    ['compare', '--default-constants', 'secret'],
    ['compare', '--default-constants', 'secret', '--default-keywords', 'key',
     '--instrument', 'one', 'constants'],
    ['compare', '--default-constants', 'secret', '--default-keywords', 'key',
     '--instrument', 'one:constants:key'],
    ['audit-fibers'],
    ['audit-fibers', '--recipe-definitions', 'secret'],
    ['audit-fibers', '--instrument-source', 'secret'],
])
def test_new_commands_reject_missing_arguments(tmp_path: Path,
                                               arguments: list) -> None:
    """Reject malformed arguments without disclosing their values.

    :param tmp_path: Empty subprocess working directory.
    :param arguments: Invalid command arguments.
    :return: None.
    """
    result = _run(tmp_path, arguments)
    assert result.returncode == 2
    assert result.stdout == ''
    assert 'secret' not in result.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('command', ['compare', 'audit-fibers'])
def test_new_commands_sanitize_source_errors(tmp_path: Path,
                                             command: str) -> None:
    """Hide source paths and exceptions when explicit inputs cannot be read.

    :param tmp_path: Empty subprocess working directory.
    :param command: Command to exercise.
    :return: None.
    """
    missing = str(tmp_path / 'sensitive-name')
    if command == 'compare':
        arguments = [command, '--default-constants', missing,
                     '--default-keywords', missing]
    else:
        arguments = [command, '--recipe-definitions', missing,
                     '--instrument-source', missing]
    result = _run(tmp_path, arguments)
    assert result.returncode == 1
    assert result.stdout == ''
    assert missing not in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_entries_and_script_discovery() -> None:
    """Check every translation and the setup executable selection rule.

    :return: None.
    """
    for number in range(1, 35):
        key = f'40-530-{number:05d}'
        item = default_text.langlist.language_dict[key]
        assert item.arguments == 'None'
        assert item.comment
        for language in ('ENG', 'FR', 'ES'):
            value = str(drs_lang.textentry(key, language=language))
            assert value == item.value[language]
            assert value and value != key
    assert os.access(SCRIPT, os.X_OK)
    setup = runpy.run_path(str(ROOT / 'apero-drs/setup.py'))
    scripts = setup['load_scripts']()
    assert any(Path(path).resolve() == SCRIPT for path in scripts)

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================