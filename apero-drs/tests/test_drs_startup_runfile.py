"""Tests for reading run.ini files (apero.utils.drs_startup)."""
from pathlib import Path

from aperocore.constants.param_functions import ParamDict
from apero.utils import drs_startup

INI = """RUN_NAME = test
RUN_OBS_DIR = All
RUN_PP = True
RUN_DARKREF = False
RUN_LOCREFCAL = True
RUN_LOCREFSCI = False
RUN_LOCCAL = False
RUN_LOCSCI = False
SKIP_PP = True
SKIP_LOCREFCAL = True
SKIP_LOCREFSCI = False
id00001 = apero_preprocess_spirou.py
"""


def _read(tmp_path: Path, text: str) -> tuple:
    """Read a run.ini text with a minimal parameter dictionary.

    :param tmp_path: Test directory.
    :param text: The run.ini text.
    :return: (params, run table).
    """
    path = tmp_path / 'test_run.ini'
    path.write_text(text, encoding='utf-8')
    params = ParamDict()
    params['TOOLS.REPROCESS.RUN_KEY'] = 'ID'
    params['PATH.RUN'] = str(tmp_path)
    return drs_startup.read_runfile_ini(params, None, str(path),
                                        rkind='start')


def test_ini_recipe_switches_become_recipe_dictionaries(
        tmp_path: Path) -> None:
    """RUN_{short} / SKIP_{short} lines give RUN_RECIPES / SKIP_RECIPES (as
    the yaml run files do), without the general RUN_ keys.

    :param tmp_path: Test directory.
    :return: None.
    """
    params, table = _read(tmp_path, INI)
    assert params['RUN_RECIPES']['PP'] is True
    assert params['RUN_RECIPES']['DARKREF'] is False
    assert 'NAME' not in params['RUN_RECIPES']
    assert 'OBS_DIR' not in params['RUN_RECIPES']
    assert params['SKIP_RECIPES']['PP'] is True
    assert dict(table) == {1: 'apero_preprocess_spirou.py'}
    # the individual keys are still set (used by the run file verification)
    assert params['RUN_PP'] is True


def test_ini_old_localisation_names_are_merged(tmp_path: Path) -> None:
    """The old calibration / science fiber localisation steps map to the
    merged LOCREF / LOC steps: run if any ran, skip only if all skipped.

    :param tmp_path: Test directory.
    :return: None.
    """
    params, _ = _read(tmp_path, INI)
    assert params['RUN_RECIPES']['LOCREF'] is True
    assert params['RUN_RECIPES']['LOC'] is False
    assert params['SKIP_RECIPES']['LOCREF'] is False
    for old in ('LOCREFCAL', 'LOCREFSCI', 'LOCCAL', 'LOCSCI'):
        assert old not in params['RUN_RECIPES']
        assert old not in params['SKIP_RECIPES']


def test_example_run_keys_are_not_used_as_defaults(
        tmp_path: Path, monkeypatch) -> None:
    """Disabled run keys (the KEY = VALUE example) are only written to new
    run files as a commented example: they are never added as defaults.

    :param tmp_path: Test directory.
    :param monkeypatch: pytest monkeypatch fixture.
    :return: None.
    """
    messages = []
    monkeypatch.setattr(drs_startup, 'WLOG',
                        lambda params, kind, msg, **kw: messages.append(
                            str(msg)))
    monkeypatch.setattr(drs_startup, '_deal_with_run_file_cmd_args',
                        lambda params: params)
    path = tmp_path / 'test_run.ini'
    path.write_text(INI, encoding='utf-8')
    params = ParamDict()
    params['TOOLS.REPROCESS.RUN_KEY'] = 'ID'
    params['PATH.RUN'] = str(tmp_path)
    params, _ = drs_startup.read_runfile_ini(params, None, str(path),
                                             rkind='run')
    assert 'KEY' not in params
    assert not any('KEY' in message.split('=')[0] and 'VALUE' in message
                   for message in messages)
    # enabled defaults are still filled in
    assert 'SCIENCE_TARGETS' in params
