#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Isolated coverage for opt-in profile data-directory creation."""

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from flask import Flask
from flask.testing import FlaskClient

from apero import dev
from apero_ri.application import apero_profiles_api_helpers as helpers
from apero_ri.application import ariapp_impls


@pytest.fixture()
def path_client() -> FlaskClient:
    """Return a profile-free client with no real services or profile data."""
    dev.get_base_params('SPIROU')
    service = SimpleNamespace()
    service._require_apero_profile_perm = lambda: (dict(username='admin'), [])
    app = Flask(__name__)
    app.config['TESTING'] = True
    app.add_url_rule(
        '/validate', methods=['GET', 'POST'],
        view_func=lambda: ariapp_impls.ariapp_api_apero_profiles_validate(
            service),
    )
    app.add_url_rule('/resolve', endpoint='resolve', methods=['POST'],
                     view_func=lambda: helpers.api_apero_profiles_resolve(
                         service))
    return app.test_client()


def test_resolve_yaml_profile(path_client: FlaskClient, tmp_path: Path) -> None:
    """Resolve explicit versions, database values, and mapped data paths."""
    directory = tmp_path / 'mount' / 'profiles' / 'science'
    directory.mkdir(parents=True)
    install = dict(VERSION='0.9.4', **{'OBS.INSTRUMENT': 'SPIROU'})
    config = dict(PATH=dict(RAW='/remote/raw', RED='/remote/data/red',
                            OTHER='/remote/data/other', PP='/missing/pp'))
    database = dict(HOST='dbhost', USER='user', PASSWD='secret',
                    DATABASE='science', CALIB=dict(TABLE='calib_science'))
    for name, value in [('install', install), ('user_config', config),
                        ('database', database)]:
        (directory / (name + '.yaml')).write_text(yaml.safe_dump(value))
    mappings = [dict(ari=str(tmp_path / 'mount'), apero='/remote'),
                dict(ari=str(tmp_path / 'data'), apero='/remote/data')]
    payload = dict(directory=str(directory), mappings=mappings)
    response = path_client.post('/resolve', json=payload)
    assert response.status_code == 200
    assert response.headers['Cache-Control'] == 'no-store'
    result = response.json['profile']
    assert result['version'] == '0.9.4'
    assert result['instrument'] == 'SPIROU'
    assert result['queue_drs_uconfig'] == '/remote/profiles/science'
    assert result['paths']['RED'] == str(tmp_path / 'data' / 'red')
    assert result['paths']['CHECK'] == str(tmp_path / 'data' / 'other'
                                           / 'acheck')
    assert 'RAW' not in result['paths']
    assert result['unmapped'] == ['PP']
    assert result['unmapped_paths'] == dict(PP='/missing/pp')
    assert result['tables']['CALIB'] == 'calib_science'
    assert result['database']['password'] == 'secret'


def test_resolve_configured_check_directory(
    path_client: FlaskClient, tmp_path: Path,
) -> None:
    """Honor a user constant overriding the checks subdirectory."""
    (tmp_path / 'install.yaml').write_text('INSTRUMENT: SPIROU\n')
    config = dict(PATH=dict(OTHER='/remote/other'))
    constants = dict(TOOLS=dict(APERO_CHECK=dict(PATH='quality')))
    (tmp_path / 'user_config.yaml').write_text(yaml.safe_dump(config))
    (tmp_path / 'user_constants.yaml').write_text(yaml.safe_dump(constants))
    payload = dict(directory=str(tmp_path),
                   mappings=[dict(ari=str(tmp_path), apero='/remote')])
    result = path_client.post('/resolve', json=payload).json['profile']
    assert result['paths']['CHECK'] == str(tmp_path / 'other' / 'quality')


def test_resolve_ini_and_unmapped_profile(
    path_client: FlaskClient, tmp_path: Path,
) -> None:
    """Read legacy INI settings and require a matching directory prefix."""
    directory = tmp_path / 'profile'
    directory.mkdir()
    (directory / 'install.ini').write_text('[install]\nINSTRUMENT=SPIROU\n')
    (directory / 'user_config.ini').write_text(
        '[paths]\nDRS_DATA_REDUC=/remote/red\n')
    (directory / 'database.ini').write_text(
        '[MYSQL]\nUSER=user\nDATABASE=db\n[CALIB]\nNAME=calib_old\n')
    mappings = [dict(ari=str(tmp_path / 'profile-other'), apero='/remote')]
    payload = dict(directory=str(directory), mappings=mappings)
    assert path_client.post('/resolve', json=payload).status_code == 400
    payload['mappings'] = [dict(ari=str(tmp_path), apero='/remote')]
    result = path_client.post('/resolve', json=payload).json['profile']
    assert result['version'] == '0.7'
    assert result['paths']['RED'] == str(tmp_path / 'red')
    assert result['tables']['CALIB'] == 'calib_old'
    payload['mappings'].append(dict(ari=str(tmp_path), apero='/other'))
    assert path_client.post('/resolve', json=payload).status_code == 400
    assert path_client.post('/resolve', json=['invalid']).status_code == 400


def test_resolve_generated_profile(
    path_client: FlaskClient, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Resolve files generated by APERO setup without using a real profile."""
    monkeypatch.delenv('DRS_UCONFIG', raising=False)
    directory = dev.get_uconfig_path('SPIROU')
    payload = dict(directory=directory, mappings=[dict(ari='/', apero='/')])
    result = path_client.post('/resolve', json=payload).json['profile']
    assert result['instrument'] == 'SPIROU'
    assert result['version'].startswith('0.8')
    assert result['paths']['RED']
    assert result['paths']['CHECK'].endswith('/acheck')
    assert 'RAW' not in result['paths']
    assert result['tables']['CALIB']


def test_resolve_legacy_yaml_database(
    path_client: FlaskClient, tmp_path: Path,
) -> None:
    """Recognize 0.7 profiles which already used YAML database files."""
    (tmp_path / 'install.yaml').write_text('INSTRUMENT: SPIROU\n')
    database = dict(MYSQL=dict(USER='old', ASTROM=dict(NAME='object_old')))
    (tmp_path / 'database.yaml').write_text(yaml.safe_dump(database))
    payload = dict(directory=str(tmp_path),
                   mappings=[dict(ari=str(tmp_path), apero='/remote')])
    result = path_client.post('/resolve', json=payload).json['profile']
    assert result['version'] == '0.7'
    assert result['database']['username'] == 'old'
    assert result['tables']['ASTROM'] == 'object_old'


def test_resolve_sectionless_legacy_user_config(
    path_client: FlaskClient, tmp_path: Path,
) -> None:
    """Read the sectionless key/value format used by APERO 0.7."""
    (tmp_path / 'install.yaml').write_text('INSTRUMENT: SPIROU\n')
    database = dict(MYSQL=dict(USER='old', CALIB=dict(NAME='calib_old')))
    (tmp_path / 'database.yaml').write_text(yaml.safe_dump(database))
    (tmp_path / 'user_config.ini').write_text(
        "# Legacy profile\nDRS_DATA_REDUC = '/remote/red'\n"
        'DRS_DATA_OTHER = "/remote/other"\n')
    payload = dict(directory=str(tmp_path),
                   mappings=[dict(ari=str(tmp_path), apero='/remote')])
    result = path_client.post('/resolve', json=payload).json['profile']
    assert result['version'] == '0.7'
    assert result['paths']['RED'] == str(tmp_path / 'red')
    assert result['paths']['CHECK'] == str(tmp_path / 'other' / 'acheck')
    assert result['tables']['CALIB'] == 'calib_old'


def test_resolve_requires_profile_permission() -> None:
    """Never read a profile for an unauthorized request."""
    app = Flask(__name__)
    service = SimpleNamespace(_require_apero_profile_perm=lambda: (None, None))
    app.add_url_rule('/resolve', methods=['POST'],
                     view_func=lambda: helpers.api_apero_profiles_resolve(
                         service))
    response = app.test_client().post('/resolve', json=dict(directory='/'))
    assert response.status_code == 401


def test_creation_requires_explicit_post(
    path_client: FlaskClient, tmp_path: Path,
) -> None:
    """Neither GET flags nor normal POST validation may create directories.

    Args:
        path_client: Isolated validation API client.
        tmp_path: Temporary filesystem root.
    """
    path = tmp_path / 'missing' / 'nested'
    response = path_client.get('/validate',
                               query_string=dict(path=str(path), create=True))
    assert response.json == dict(success=True, valid=False, exists=False)
    response = path_client.post('/validate', json=dict(path=str(path)))
    assert response.json == dict(success=True, valid=False, exists=False)
    assert not path.parent.exists()

    payload = dict(path=str(path), create=True)
    for _ in range(2):
        response = path_client.post('/validate', json=payload)
        assert response.json == dict(success=True, valid=True, exists=True)
        assert path.is_dir()


def test_creation_errors_are_visible(
    path_client: FlaskClient, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Report mkdir failures instead of returning a successful validation.

    Args:
        path_client: Isolated validation API client.
        tmp_path: Temporary filesystem root.
        monkeypatch: Fixture replacing mkdir with a denied operation.
    """
    def deny_mkdir(self: Path, **kwargs: object) -> None:
        """Raise the simulated filesystem permission error."""
        raise PermissionError('denied')

    monkeypatch.setattr(Path, 'mkdir', deny_mkdir)
    response = path_client.post(
        '/validate', json=dict(path=str(tmp_path / 'missing'), create=True))
    assert response.status_code == 400
    assert response.json['success'] is False
    assert 'denied' in response.json['error']


def test_creation_never_creates_files_or_relative_paths(
    path_client: FlaskClient, tmp_path: Path,
) -> None:
    """Reject file creation, relative paths, and an existing regular file.

    Args:
        path_client: Isolated validation API client.
        tmp_path: Temporary filesystem root.
    """
    missing_file = tmp_path / 'trigger.log'
    payload = dict(path=str(missing_file), kind='file', create=True)
    assert path_client.post('/validate', json=payload).status_code == 400
    assert not missing_file.exists()
    payload = dict(path='relative/directory', create=True)
    assert path_client.post('/validate', json=payload).status_code == 400
    missing_file.write_text('keep')
    payload = dict(path=str(missing_file), create=True)
    response = path_client.post('/validate', json=payload)
    assert response.status_code == 400
    assert missing_file.read_text() == 'keep'


def test_unauthorized_creation_has_no_side_effects(tmp_path: Path) -> None:
    """Enforce profile permissions before any filesystem mutation.

    Args:
        tmp_path: Temporary filesystem root.
    """
    service = SimpleNamespace(_require_apero_profile_perm=lambda: (None, []))
    app = Flask(__name__)
    path = tmp_path / 'missing'
    payload = dict(path=str(path), create=True)
    with app.test_request_context('/validate', method='POST', json=payload):
        _, status = ariapp_impls.ariapp_api_apero_profiles_validate(service)
    assert status == 401
    assert not path.exists()


def test_editor_labels_use_request_language() -> None:
    """Load editor text in the language selected by the browser."""
    app = Flask(__name__)
    with app.test_request_context(headers={'Accept-Language': 'fr'}):
        labels = helpers.profile_editor_labels()
    assert labels['ADVANCED'] == 'Avancé'
    assert labels['WITH'] == 'Par'
