"""Tests for the publication of an onboarded instrument (publish.py)."""
import subprocess
from pathlib import Path

import pytest
import yaml

from apero.tools.module.new_install import publish

DRS = 'apero-drs/apero'
CORE = 'apero-core/aperocore'


def _write(path: Path, text: str) -> None:
    """Write a text file (and its folders).

    :param path: File.
    :param text: Content.
    :return: None.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _git(root: Path, *arguments: str) -> str:
    """Run git in a test repository.

    :param root: Repository.
    :param arguments: git arguments.
    :return: stdout.
    """
    return subprocess.run(['git', '-c', 'user.name=t', '-c',
                           'user.email=t@t'] + list(arguments), cwd=root,
                          check=True, text=True, capture_output=True).stdout


INSTRUMENT_PY = '''"""
Pseudo constants (function) definitions for SPIROU
"""
from apero.instruments.default import instrument as instrument_mod
__NAME__ = 'apero.instruments.spirou.instrument.py'
__INSTRUMENT__ = 'SPIROU'


class Spirou(instrument_mod.Instrument):
    class_name = 'Spirou'

    def copy(self) -> 'Spirou':
        return Spirou(instrument_name=self.instrument)

    def get_clists(self):
        from apero.instruments.spirou import constants
        return constants
'''
CONFIG_PY = '''"""
Default parameters for SPIROU
"""
__NAME__ = 'apero.instruments.spirou.config.py'
cgroup = 'OBS'
CDict.set('INSTRUMENT', value='SPIROU', source=__NAME__, author='NJC',
          group=cgroup)
CDict.set('ROOT', value='/drs/spirou/drs/', source=__NAME__)
'''
FILES_PY = '''__NAME__ = 'apero.instruments.spirou.file_defintions.py'
__INSTRUMENT__ = 'SPIROU'
INSTRUMENT_NAME = 'SPIRou'
static_dark = drs_finput('X', basename='static_dark_spirou.fits')
raw = drs_finput('Y', hkeys=dict(KW_INSTRUMENT='SPIRou'))
'''
RECIPES_PY = '''from apero.instruments.spirou import file_definitions as files
__NAME__ = 'apero.instruments.spirou.recipe_definitions.py'
__INSTRUMENT__ = 'SPIROU'
INSTRUMENT_ALIAS = 'spirou'
sf = base_class.ImportModule('spirou.file_definitions',
                             'apero.instruments.spirou.file_definitions',
                             mod=files)
'''
RECIPE_PY = '''"""
apero_extract_spirou.py [obs dir] [files]
"""
__NAME__ = 'apero_extract_spirou.py'
__INSTRUMENT__ = 'SPIROU'
EXTRACT_NAME = 'apero_extract_spirou.py'
'''
INFO_YAML = '''DRS.INSTRUMENTS:
    - SPIROU
    - NIRPS_HE
    - None
DRS.OTHER: 1
'''
SELECT_PY = '''from apero.instruments.spirou.instrument import Spirou

# New imports here

INSTRUMENTS = dict()
INSTRUMENTS['SPIROU'] = Spirou

# New instruments here
'''
RUN_INI_PY = '''DEFAULT_REF_OBSDIR = dict()
DEFAULT_REF_OBSDIR['SPIROU'] = '2020-08-31'
DEFAULT_REF_OBSDIR['NIRPS_HE'] = '2022-11-24'
# Define the default number of cores
DEFAULT_CORES = 5
'''
CORE_INFO = '''LANGUAGE_MODULES:
    DEFAULT:
        - aperocore.drs_lang.tables.default_help
    SPIROU:
        - aperocore.drs_lang.tables.spirou_help
        - aperocore.drs_lang.tables.spirou_text
    NIRPS_HE:
        - aperocore.drs_lang.tables.nirps_he_help
'''


@pytest.fixture
def bed(tmp_path: Path) -> dict:
    """A small checkout (a git repository) and an onboarding workspace.

    :param tmp_path: pytest folder.
    :return: dict(checkout, root, manifest).
    """
    checkout = tmp_path / 'checkout'
    instruments = checkout / DRS / 'instruments'
    for name, text in (('instrument.py', INSTRUMENT_PY),
                       ('config.py', CONFIG_PY),
                       ('file_definitions.py', FILES_PY),
                       ('recipe_definitions.py', RECIPES_PY)):
        _write(instruments / 'spirou' / name, text)
    _write(instruments / 'select.py', SELECT_PY)
    _write(checkout / DRS / 'info.yaml', INFO_YAML)
    _write(checkout / DRS / 'recipes' / 'spirou' / 'apero_extract_spirou.py',
           RECIPE_PY)
    _write(checkout / DRS / 'tools' / 'recipes' / 'spirou' /
           'apero_static_spirou.py', RECIPE_PY.replace('extract', 'static'))
    processing = checkout / DRS / 'tools' / 'module' / 'processing'
    _write(processing / 'drs_run_ini.py', RUN_INI_PY)
    _write(processing / 'instruments' / 'runfiles_spirou.py',
           "__INSTRUMENT__ = 'SPIROU'\n"
           "calib_run_spirou = RunIniFile(params, recipe, 'SPIROU', 'c')\n")
    _write(checkout / CORE / 'info.yaml', CORE_INFO)
    assets = checkout / DRS / 'apero-assets' / 'spirou'
    _write(assets / 'README.md', 'SPIRou data files go in here\n')
    _write(assets / 'engineering' / 'static_dark_spirou.fits', 'base dark')
    _write(assets / 'engineering' / 'amplifier.fits', 'same')
    _write(assets / 'reset' / 'runs' / 'calib_run.yaml',
           "REF_OBS_DIR: '2020-08-31'\n"
           "PP_CAL: true   # Run apero_preprocess_spirou.py\n")
    _write(checkout / '.gitignore', f'{DRS}/apero-assets/*\n')
    _git(checkout, 'init', '-q', '-b', 'main')
    _git(checkout, 'add', '-A')
    _git(checkout, 'commit', '-qm', 'base')
    # the workspace: scaffold, static settings and assets
    root = tmp_path / 'workspace'
    scaffold = root / 'instruments' / 'new_inst'
    for name in publish.INSTRUMENT_FILES:
        source = instruments / 'spirou' / name
        _write(scaffold / name, source.read_text(encoding='utf-8')
               if source.is_file() else '')
    static = dict(inpath='/raw', outpath=None, mode='detector',
                  files=dict(raw_dark_files=['d.fits'], raw_led_files=[],
                             engineering_flat=None, raw_hc_file=None),
                  detector=dict(dark_threshold=2), wavelength=dict(a=1))
    _write(root / 'runs' / 'detector_static.yaml', yaml.safe_dump(static))
    static.update(mode='wavelength', detector=dict(dark_threshold=1),
                  wavelength=dict(a=2))
    static['files']['raw_hc_file'] = 'hc.fits'
    _write(root / 'runs' / 'static_wave.yaml', yaml.safe_dump(static))
    workspace_assets = root / 'profile_data' / 'assets'
    _write(workspace_assets / 'engineering' / 'static_dark_spirou.fits',
           'onboarding dark')
    _write(workspace_assets / 'engineering' / 'amplifier.fits', 'same')
    _write(workspace_assets / 'engineering' / 'a_pp_q2dsff_AB.fits', 'tmp')
    _write(workspace_assets / 'reset' / 'runs' / 'calib_run.yaml',
           (assets / 'reset' / 'runs' / 'calib_run.yaml').read_text())
    manifest = dict(instrument='NEW_INST', base_instrument='SPIROU',
                    inputs=dict(raw_root='/data/2025-01-02'))
    return dict(checkout=checkout, root=root, manifest=manifest)


def _plan(bed: dict) -> dict:
    """The dry run of the test bed.

    :param bed: The bed.
    :return: The plan.
    """
    return publish.dry_run(bed['root'], bed['manifest'], bed['checkout'],
                           '0.8.test')


def _staged(bed: dict, path: str) -> str:
    """A staged file of the dry run.

    :param bed: The bed.
    :param path: Checkout-relative path.
    :return: Its text.
    """
    return (bed['root'] / 'publish' / 'staging' / path).read_text()


def test_rename_keeps_asset_names_and_header_values() -> None:
    """Module paths, names, class and recipes are renamed; asset file names
    and raw header values are kept.

    :return: None.
    """
    name = dict(new='new_inst', NEW='NEW_INST', base='spirou', BASE='SPIROU',
                Class='NewInst', BaseClass='Spirou', night='n')
    text = publish.rename_code(INSTRUMENT_PY + FILES_PY + RECIPES_PY +
                               RECIPE_PY, name)
    assert 'apero.instruments.new_inst.instrument.py' in text
    assert "__INSTRUMENT__ = 'NEW_INST'" in text
    assert 'class NewInst(instrument_mod.Instrument)' in text
    assert "return NewInst(instrument_name" in text
    assert "INSTRUMENT_ALIAS = 'new_inst'" in text
    assert "'new_inst.file_definitions'" in text
    assert "__NAME__ = 'apero_extract_new_inst.py'" in text
    assert "basename='static_dark_spirou.fits'" in text
    assert "KW_INSTRUMENT='SPIRou'" in text
    assert 'Spirou' not in text.replace('SPIRou', '')
    kept = publish.kept_references(text, 'spirou', 'new_inst')
    assert any('static_dark_spirou' in line for _, line in kept)
    assert not any('new_inst' in line and 'spirou' not in
                   line.lower().replace('new_inst', '') for _, line in kept)
    assert publish.class_name('SPIROU_TEST') == 'SpirouTest'


def test_dry_run_builds_everything_in_the_workspace(bed: dict) -> None:
    """The dry run lists new, edited and asset files and writes nothing in
    the checkout.

    :param bed: The test bed.
    :return: None.
    """
    plan = _plan(bed)
    assert _git(bed['checkout'], 'status', '--porcelain') == ''
    assert not plan['conflicts']
    paths = {item['path']: item for item in plan['files']}
    assert f'{DRS}/instruments/new_inst/config.py' in paths
    assert f'{DRS}/recipes/new_inst/apero_extract_new_inst.py' in paths
    assert f'{DRS}/tools/recipes/new_inst/apero_static_new_inst.py' in paths
    assert f'{DRS}/tools/recipes/new_inst/__init__.py' in paths
    assert (f'{DRS}/tools/module/processing/instruments/'
            'runfiles_new_inst.py') in paths
    config = _staged(bed, f'{DRS}/instruments/new_inst/config.py')
    assert "value='NEW_INST'" in config
    assert "CDict.set('INSTRUMENT_BASE', value='SPIROU'" in config
    # the registrations
    info = yaml.safe_load(_staged(bed, f'{DRS}/info.yaml'))
    assert info['DRS.INSTRUMENTS'] == ['SPIROU', 'NIRPS_HE', 'NEW_INST',
                                       'None']
    select = _staged(bed, f'{DRS}/instruments/select.py')
    assert ('from apero.instruments.new_inst.instrument import NewInst\n'
            '# New imports here') in select
    assert "INSTRUMENTS['NEW_INST'] = NewInst\n# New instruments" in select
    assert "DEFAULT_REF_OBSDIR['NEW_INST'] = '2025-01-02'" in _staged(
        bed, f'{DRS}/tools/module/processing/drs_run_ini.py')
    language = yaml.safe_load(_staged(bed, f'{CORE}/info.yaml'))
    assert language['LANGUAGE_MODULES']['NEW_INST'] == \
        language['LANGUAGE_MODULES']['SPIROU']
    # the static settings: detector from the detector stage, wavelength from
    #    the static wavelength stage
    static = yaml.safe_load(_staged(
        bed, f'{DRS}/tools/module/static/yamls/new_inst_static.yaml'))
    assert static['mode'] == 'All'
    assert static['detector'] == dict(dark_threshold=2)
    assert static['wavelength'] == dict(a=2)
    assert static['files']['raw_hc_file'] == 'hc.fits'
    # the assets
    assets = {item['path'].split('/new_inst/')[-1]: item
              for item in plan['files'] if item['kind'] == 'asset'}
    assert assets['engineering/static_dark_spirou.fits']['status'] == \
        'changed'
    assert assets['engineering/amplifier.fits']['status'] == 'base'
    assert assets['engineering/static_dark_spirou.fits']['view'] == 'fits'
    assert 'engineering/a_pp_q2dsff_AB.fits' not in assets
    assert plan['excluded'][0]['path'].endswith('a_pp_q2dsff_AB.fits')
    run = _staged(bed, f'{DRS}/apero-assets/new_inst/reset/runs/'
                       'calib_run.yaml')
    assert "REF_OBS_DIR: '2025-01-02'" in run
    assert 'apero_preprocess_new_inst.py' in run
    assert plan['totals']['onboarding'] == 1


def test_dry_run_reports_conflicts(bed: dict) -> None:
    """An existing target or a missing anchor blocks the publication.

    :param bed: The test bed.
    :return: None.
    """
    _write(bed['checkout'] / DRS / 'recipes' / 'new_inst' / 'x.py', '')
    select = bed['checkout'] / DRS / 'instruments' / 'select.py'
    select.write_text(SELECT_PY.replace('# New imports here\n', ''))
    plan = _plan(bed)
    reasons = {item['path']: item['reason'] for item in plan['conflicts']}
    assert 'Anchor not found' in reasons[f'{DRS}/instruments/select.py']
    assert plan['uncommitted'] == [f'{DRS}/instruments/select.py']
    with pytest.raises(ValueError, match='conflicts'):
        publish.apply(bed['root'], bed['checkout'], plan['id'])


def test_registration_is_never_added_twice(bed: dict) -> None:
    """Every registration edit refuses a checkout that already registers
    the instrument (instead of adding it a second time).

    :param bed: The test bed.
    :return: None.
    """
    plan = _plan(bed)
    publish.apply(bed['root'], bed['checkout'], plan['id'])
    for path, edit in publish.EDITS:
        text = (bed['checkout'] / path).read_text(encoding='utf-8')
        with pytest.raises(ValueError, match='already registered'):
            edit(text, plan['names'])


def test_edits_survive_a_new_dry_run(bed: dict) -> None:
    """A user edit replaces the generated text until it is dropped.

    :param bed: The test bed.
    :return: None.
    """
    _plan(bed)
    path = f'{DRS}/tools/module/static/yamls/new_inst_static.yaml'
    with pytest.raises(Exception):
        publish.save_edit(bed['root'], path, 'a: [')
    publish.save_edit(bed['root'], path, 'mode: All\n')
    plan = _plan(bed)
    assert _staged(bed, path) == 'mode: All\n'
    assert next(item for item in plan['files']
                if item['path'] == path)['edited']
    publish.save_edit(bed['root'], path, None)
    _plan(bed)
    assert 'detector' in _staged(bed, path)
    shown = publish.read_file(bed['root'], f'{DRS}/info.yaml')
    assert '+    - NEW_INST' in shown['diff']
    with pytest.raises(ValueError):
        publish.view_path(bed['root'], '../workspace.json')
    with pytest.raises(ValueError):
        publish.save_edit(bed['root'], f'{DRS}/apero-assets/new_inst/'
                          'engineering/amplifier.fits', 'x')


def test_apply_and_undo(bed: dict) -> None:
    """Publishing writes the plan; undo restores the checkout exactly.

    :param bed: The test bed.
    :return: None.
    """
    ignored = _git(bed['checkout'], 'status', '--porcelain', '--ignored')
    plan = _plan(bed)
    with pytest.raises(ValueError, match='dry run changed'):
        publish.apply(bed['root'], bed['checkout'], 'other')
    record = publish.apply(bed['root'], bed['checkout'], plan['id'])
    checkout = bed['checkout']
    assert (checkout / DRS / 'instruments' / 'new_inst' /
            'instrument.py').is_file()
    assert (checkout / DRS / 'apero-assets' / 'new_inst' / 'engineering' /
            'static_dark_spirou.fits').read_text() == 'onboarding dark'
    assert "'NEW_INST'" in (checkout / DRS / 'instruments' /
                            'select.py').read_text()
    assert len(record['files']) == len(plan['files'])
    with pytest.raises(ValueError, match='published already'):
        _plan(bed)
    publish.undo(bed['root'], checkout)
    assert _git(checkout, 'status', '--porcelain', '--ignored') == ignored
    assert not (checkout / DRS / 'apero-assets' / 'new_inst').exists()
    assert publish.load_record(bed['root']) is None


def test_apply_refuses_changed_files(bed: dict) -> None:
    """A file edited after the dry run stops the publication.

    :param bed: The test bed.
    :return: None.
    """
    plan = _plan(bed)
    info = bed['checkout'] / DRS / 'info.yaml'
    info.write_text(INFO_YAML + 'X: 1\n')
    with pytest.raises(ValueError, match='changed since the dry run'):
        publish.apply(bed['root'], bed['checkout'], plan['id'])
    assert not (bed['checkout'] / DRS / 'instruments' / 'new_inst').exists()


def test_git_steps_and_completion(bed: dict) -> None:
    """The commit has only the published files; finishing needs every step
    done or skipped; a committed publication cannot be undone here.

    :param bed: The test bed.
    :return: None.
    """
    checkout = bed['checkout']
    _write(checkout / 'unrelated.txt', 'keep out of the commit')
    plan = _plan(bed)
    publish.apply(bed['root'], checkout, plan['id'])
    texts = publish.messages(plan)
    assert texts['title'].startswith('[APERO+APEROCORE.NEW_INST] Add the '
                                     'NEW_INST instrument')
    publish.write_messages(bed['root'], texts)
    steps = {item['step']: item
             for item in publish.git_steps(bed['root'], checkout, plan)}
    assert 'git checkout -b onboarding_new_inst' in steps['branch']['command']
    with pytest.raises(ValueError, match='branch first'):
        publish.run_git_step(bed['root'], checkout, 'commit')
    assert publish.run_git_step(bed['root'], checkout, 'branch')['ok']
    assert publish.run_git_step(bed['root'], checkout, 'commit')['ok']
    committed = _git(checkout, 'show', '--name-only', '--format=%s', 'HEAD')
    assert committed.startswith('[APERO+APEROCORE.NEW_INST]')
    assert 'unrelated.txt' not in committed
    assert 'apero-assets' not in committed
    assert f'{DRS}/info.yaml' in committed
    assert '?? unrelated.txt' in _git(checkout, 'status', '--porcelain')
    with pytest.raises(ValueError, match='committed'):
        publish.undo(bed['root'], checkout)
    with pytest.raises(ValueError, match='verify'):
        publish.completion(bed['root'])
    for step in ('verify', 'push', 'pr', 'assets'):
        publish.set_step(bed['root'], step, 'skipped')
    decision = publish.completion(bed['root'])
    assert decision['published'] is True
    assert decision['steps']['commit'] == 'done'


def test_compare_url() -> None:
    """The pull request page when gh is not installed.

    :return: None.
    """
    assert publish._compare_url('git@github.com:org/apero-drs.git', 'main',
                                'onboarding_x') == (
        'https://github.com/org/apero-drs/compare/main...onboarding_x'
        '?expand=1')
    assert publish._compare_url('https://example.org/x.git', 'main',
                                'b') is None


def test_publish_is_available_once_the_review_is_approved(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """Read the publish stage state from the controller (the GUI's page
    progress has no can_complete).

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    state = dict(steps=[dict(id='review', can_complete=True),
                        dict(id='publish', can_complete=False)])
    monkeypatch.setattr(publish.controller, 'progress',
                        lambda path, roots: state)
    with pytest.raises(ValueError, match='review is approved'):
        publish.check_available('workspace', [])
    state['steps'][1]['can_complete'] = True
    publish.check_available('workspace', [])

