"""APERO profile API helper functions for ARIApp."""

import configparser
import os
import posixpath
import re
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

from aperocore.drs_lang import textentry
from aperocore.drs_lang.tables import default_text
from apero_ri.core import audit_log
from apero_ri.core import ari_lang_support
from apero_ri.core.auth import load_apero_profiles, save_apero_profiles
from apero_ri.core.permissions import load_parameters
from apero_ri.application import profile_utils
from apero_ri.tasks import apero_async
from flask import Response, jsonify, request, url_for


def _read_profile_config(directory: Path, name: str) -> tuple[dict, str]:
    """Read an APERO YAML or INI configuration from a profile directory.

    Args:
        directory: ARI-local profile directory.
        name: Configuration filename without an extension.

    Returns:
        Parsed mapping and selected extension, or an empty mapping and string.
    """
    for extension in ('yaml', 'ini'):
        path = directory / (name + '.' + extension)
        if not path.is_file():
            continue
        if extension == 'yaml':
            data = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
            if not isinstance(data, dict):
                raise ValueError('invalid_config')
            return data, extension
        parser = configparser.ConfigParser(interpolation=None)
        content = path.read_text(encoding='utf-8')
        try:
            parser.read_string(content)
        except configparser.MissingSectionHeaderError:
            parser = configparser.ConfigParser(interpolation=None)
            parser.read_string('[DEFAULT]\n' + content)
        data: dict[str, Any] = {
            key.upper(): value.strip().strip("'").strip('"')
            for key, value in parser.defaults().items()
        }
        for section in parser.sections():
            data[section.upper()] = {
                key.upper(): value.strip().strip("'").strip('"')
                for key, value in parser.items(section)
            }
            for key, value in data[section.upper()].items():
                data.setdefault(key, value)
        return data, extension
    return dict(), ''


def _mapped_profile_path(
    path: str, mappings: list, reverse: bool = False,
) -> str:
    """Translate the longest matching directory prefix in either direction.

    Args:
        path: Absolute source path.
        mappings: ARI-local and APERO-local prefix pairs.
        reverse: Translate from ARI to APERO when true.

    Returns:
        Translated path or an empty string when no prefix matches.
    """
    if not os.path.isabs(path):
        return ''
    path = os.path.normpath(path)
    matches = []
    for mapping in mappings:
        source = mapping['ari' if reverse else 'apero']
        target = mapping['apero' if reverse else 'ari']
        if not os.path.isabs(source) or not os.path.isabs(target):
            continue
        source = os.path.normpath(source)
        if os.path.commonpath([source, path]) == source:
            matches.append((len(source), source, target))
    if not matches:
        return ''
    _, source, target = max(matches)
    return os.path.normpath(os.path.join(target, os.path.relpath(path, source)))


def api_apero_profiles_resolve(app: Any) -> Response | tuple[Response, int]:
    """Read profile settings for an authorized, editable autofill preview.

    Args:
        app: ARI application providing the profile permission check.

    Returns:
        JSON preview or a sanitized error response.
    """
    user_info, _ = app._require_apero_profile_perm()
    if not user_info:
        return jsonify(success=False, error='unauthorized'), 401
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(success=False, error='invalid_input'), 400
    directory = str(data.get('directory') or '').strip()
    mappings = data.get('mappings') or []
    if not os.path.isabs(directory) or not isinstance(mappings, list):
        return jsonify(success=False, error='invalid_input'), 400
    clean_mappings = []
    for item in mappings:
        if not isinstance(item, dict):
            return jsonify(success=False, error='invalid_input'), 400
        ari = str(item.get('ari') or '').strip()
        apero = str(item.get('apero') or '').strip()
        if not os.path.isabs(ari) or not os.path.isabs(apero):
            return jsonify(success=False, error='invalid_mapping'), 400
        ari = os.path.normpath(ari)
        apero = os.path.normpath(apero)
        for existing in clean_mappings:
            same_ari = existing['ari'] == ari
            same_apero = existing['apero'] == apero
            if same_ari != same_apero:
                return jsonify(success=False, error='invalid_mapping'), 400
        clean_mappings.append(dict(ari=ari, apero=apero))
    remote_config = _mapped_profile_path(directory, clean_mappings, True)
    if not remote_config:
        return jsonify(success=False, error='unmapped_config'), 400
    try:
        install, extension = _read_profile_config(Path(directory), 'install')
        config, _ = _read_profile_config(Path(directory), 'user_config')
        constants, _ = _read_profile_config(Path(directory), 'user_constants')
        database, _ = _read_profile_config(Path(directory), 'database')
    except (OSError, ValueError, yaml.YAMLError, configparser.Error):
        return jsonify(success=False, error='invalid_config'), 400
    if not extension:
        return jsonify(success=False, error='missing_install'), 400
    version = str(install.get('VERSION') or install.get('version') or '')
    if not version:
        version = '0.7' if extension == 'ini' or 'MYSQL' in database else '0.8'
    db = database.get('MYSQL', database)
    if not isinstance(db, dict):
        db = dict()
    result: dict[str, Any] = dict(
        name=Path(directory).name, version=version,
        queue_drs_uconfig=remote_config, paths=dict(), tables=dict())
    obs = install.get('OBS', {})
    instrument = obs.get('INSTRUMENT', '') if isinstance(obs, dict) else ''
    result['instrument'] = install.get('OBS.INSTRUMENT',
                                       install.get('INSTRUMENT', instrument))
    result['database'] = dict(username=db.get('USER', ''),
                              password=db.get('PASSWD', ''),
                              name=db.get('DATABASE', ''),
                              host=db.get('HOST', ''))
    for key in ('ASTROM', 'CALIB', 'FINDEX', 'LOG', 'TELLU', 'REJECT'):
        table = db.get(key, database.get(key, {}))
        if isinstance(table, dict):
            result['tables'][key] = table.get('TABLE', table.get('NAME', ''))
    path_config = config.get('PATH', {})
    if not isinstance(path_config, dict):
        path_config = dict()
    legacy = dict(PP='DRS_DATA_WORKING', RED='DRS_DATA_REDUC',
                  OUT='DRS_DATA_OUT', CALIB='DRS_CALIB_DB',
                  TELLU='DRS_TELLU_DB', LOG='DRS_DATA_MSG',
                  LBL='LBL_PATH', OTHER='DRS_DATA_OTHER')
    unmapped = []
    unmapped_paths = dict()
    for key, old_key in legacy.items():
        value = path_config.get(key, config.get('PATH.' + key,
                                                config.get(old_key, '')))
        if not isinstance(value, str) or not value.strip():
            continue
        mapped = _mapped_profile_path(value.strip(), clean_mappings)
        if mapped:
            result['paths'][key] = mapped
        else:
            unmapped.append(key)
            unmapped_paths[key] = value.strip()
    tools = constants.get('TOOLS', {})
    checks = tools.get('APERO_CHECK', {}) if isinstance(tools, dict) else {}
    if not checks:
        checks = constants.get('TOOLS.APERO_CHECK', {})
    check_path = ''
    if isinstance(checks, dict):
        check_path = checks.get('PATH', '')
    if not check_path:
        check_path = constants.get('TOOLS.APERO_CHECK.PATH', 'acheck')
    if not isinstance(check_path, str) or not check_path:
        check_path = 'acheck'
    if os.path.isabs(check_path):
        mapped = _mapped_profile_path(check_path, clean_mappings)
        if mapped:
            result['paths']['CHECK'] = mapped
        else:
            unmapped.append('CHECK')
            unmapped_paths['CHECK'] = check_path
    elif result['paths'].get('OTHER'):
        result['paths']['CHECK'] = os.path.normpath(
            os.path.join(result['paths']['OTHER'], check_path))
    result['unmapped'] = unmapped
    result['unmapped_paths'] = unmapped_paths
    response = jsonify(success=True, profile=result)
    response.headers['Cache-Control'] = 'no-store'
    return response


def profile_editor_labels() -> dict[str, str]:
    """Return profile editor labels in the current request's language.

    Returns:
        Language-database labels keyed by their editor control names.
    """
    language = ari_lang_support.get_language()
    labels = dict()
    for key, translations in default_text.PROFILE_EDITOR_UI_TEXT.items():
        translated = dict(zip(('en', 'fr', 'es'), translations))[language]
        labels[key] = str(textentry('PROFILE_EDITOR_' + key,
                                   message=translated))
    return labels


def _to_bool(value: Any) -> bool:
    """Coerce request values to bool."""
    if isinstance(value, bool):
        return value
    text = str(value or '').strip().lower()
    return text in ['1', 'true', 'yes', 'on', 'y']


def _profile_disabled(cfg: dict[str, Any]) -> bool:
    """Return True if a profile is disabled."""
    raw = cfg.get('disabled', cfg.get('DISABLED', False))
    return _to_bool(raw)


def _science_preset_is_v08(package_dir: Path, preset_name: str) -> bool:
    """Return whether a science preset declares version 0.8 or newer.

    Args:
        package_dir: Root of the installed ``apero_ri`` package.
        preset_name: Science preset filename selected by the profile.

    Returns:
        True when the preset's ``general.version`` is at least 0.8.
    """
    if not preset_name or Path(preset_name).name != preset_name:
        return False
    preset_path = (
        package_dir / 'resources' / 'aprofile_instruments' / preset_name
    )
    try:
        preset = yaml.safe_load(preset_path.read_text(encoding='utf-8')) or {}
    except (OSError, yaml.YAMLError):
        return False
    general = preset.get('general', {})
    version = general.get('version', 0) if isinstance(general, dict) else 0
    try:
        parts = [int(part) for part in str(version).split('.')]
    except ValueError:
        return False
    parts.extend([0] * max(0, 2 - len(parts)))
    return tuple(parts[:2]) >= (0, 8)


def _optional_path_is_enabled(cfg: dict[str, Any], key: str) -> bool:
    """Return True when one optional path is configured and enabled."""
    value = profile_utils.profile_get_path(cfg, key, None)
    if value is None:
        return False
    value = str(value).strip()
    return bool(value)


def resolve_db_payload_for_test(
    app: Any, data: dict[str, Any],
) -> dict[str, Any]:
    """Resolve submitted DB settings to test parameters or an error.

    Args:
        app: The ARI application providing database configuration helpers.
        data: Submitted profile database settings.

    Returns:
        Mapping containing ``ok`` and either connection parameters or
        an error, with tunnel guidance when required.
    """
    mode = str(data.get("DATABASE_MODE", "") or "").strip()
    source = app._normalize_db_source(data.get("DATABASE_SOURCE", ""))
    local_name = str(data.get("DATABASE_LOCAL_NAME", "") or "").strip()
    username = str(data.get("DATABASE_USERNAME", "") or "").strip()
    password = data.get("DATABASE_PASSWORD", "")
    db_name = str(data.get("DATABASE_NAME", "") or "").strip()
    tunnel_name = str(data.get("DATABASE_TUNNEL_NAME", "") or "").strip()

    if not all([username, db_name]):
        return {
            "ok": False,
            "error": "DATABASE_USERNAME and DATABASE_NAME are required.",
        }

    if source == "local":
        if not local_name:
            return {
                "ok": False,
                "error": "DATABASE_LOCAL_NAME is required for local source.",
            }
        local_defs = app._load_local_db_definitions()
        local_def = local_defs.get(local_name, {})
        if not isinstance(local_def, dict) or not local_def:
            return {
                "ok": False,
                "error": f"Unknown local database definition: {local_name}",
            }
        mode = str(
            local_def.get("DATABASE_MODE", "") or "mysql+pymysql"
        ).strip()
        host = str(local_def.get("DATABASE_HOST", "") or "").strip()
        port = str(local_def.get("DATABASE_PORT", "") or "3306").strip()
        if not host:
            return {
                "ok": False,
                "error": "Selected local database definition"
                "has no DATABASE_HOST.",

            }
        return {
            "ok": True,
            "mode": mode,
            "host": host,
            "port": port,
            "username": username,
            "password": password,
            "db_name": db_name,
            "use_ssh_tunnel": False,
            "ssh_config_host": "",
            "ssh_local_port": "",
            "ssh_remote_port": "",
            "database_source": "local",
            "database_local_name": local_name,
            "database_tunnel_name": "",
        }

    if not tunnel_name:
        return {
            "ok": False,
            "error": "DATABASE_TUNNEL_NAME is required when source"
            "is DB SSH tunnel.",

        }

    tunnels = app._load_db_tunnel_definitions()
    tunnel_def = tunnels.get(tunnel_name, {})
    if not isinstance(tunnel_def, dict) or not tunnel_def:
        return {
            "ok": False,
            "error": f"Unknown DB tunnel definition: {tunnel_name}",
        }

    runtime = app._build_db_tunnel_runtime_params(
        tunnel_name, tunnel_def, mode="mysql+pymysql"
    )
    try:
        status = apero_async.get_db_tunnel_status(runtime)
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
            "requires_tunnel_admin": True,
            "tunnel_admin_url": url_for("home_admin_portal_database_setup"),
        }

    if not status.get("active"):
        return {
            "ok": False,
            "error": (
                f'No active DB SSH tunnel for "{tunnel_name}". '
                "Open Database Setup and start/authenticate it first."
            ),
            "requires_tunnel_admin": True,
            "tunnel_admin_url": url_for("home_admin_portal_database_setup"),
        }

    return {
        "ok": True,
        "mode": "mysql+pymysql",
        "host": "127.0.0.1",
        "port": str(status.get("local_port", "") or ""),
        "username": username,
        "password": password,
        "db_name": db_name,
        "use_ssh_tunnel": False,
        "ssh_config_host": "",
        "ssh_local_port": "",
        "ssh_remote_port": "",
        "database_source": "db_ssh_tunnel",
        "database_local_name": "",
        "database_tunnel_name": tunnel_name,
    }


def profile_db_params(
    app: Any, profile_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Build runtime database connection parameters for a profile.

    Args:
        app: The ARI application providing profile and tunnel helpers.
        profile_cfg: APERO profile configuration.

    Returns:
        Database connection settings resolved from local or tunnel config.
    """
    username = str(
        app._profile_get_db(profile_cfg, "DATABASE_USERNAME", "")
    ).strip()
    source = app._normalize_db_source(
        app._profile_get_db(profile_cfg, "DATABASE_SOURCE", "")
    )
    local_name = app._resolve_local_db_name_from_profile_cfg(profile_cfg)
    tunnel_name = app._resolve_tunnel_name_from_profile_cfg(profile_cfg)

    if source == "local" and local_name:
        local_defs = app._load_local_db_definitions()
        local_def = local_defs.get(local_name, {})
        if isinstance(local_def, dict) and local_def:
            return {
                "DATABASE_MODE": str(
                    local_def.get("DATABASE_MODE", "") or "mysql+pymysql"
                ).strip(),
                "DATABASE_SOURCE": source,
                "DATABASE_LOCAL_NAME": local_name,
                "DATABASE_TUNNEL_NAME": "",
                "DATABASE_HOST": str(
                    local_def.get("DATABASE_HOST", "") or ""
                ).strip(),
                "DATABASE_PORT": str(
                    local_def.get("DATABASE_PORT", "") or "3306"
                ).strip(),
                "DATABASE_USERNAME": username,
                "DATABASE_PASSWORD": str(
                    app._profile_get_db(profile_cfg, "DATABASE_PASSWORD", "")
                    or ""
                ),
                "DATABASE_NAME": str(
                    app._profile_get_db(profile_cfg, "DATABASE_NAME", "")
                ).strip(),
                "DATABASE_USE_SSH_TUNNEL": False,
                "DATABASE_SSH_CONFIG_HOST": "",
                "DATABASE_SSH_LOCAL_PORT": "",
                "DATABASE_SSH_REMOTE_PORT": "",
                "LOCAL_DATA_DIR": str(app._resolve_local_data_dir()),
            }

    if source == "db_ssh_tunnel" and tunnel_name:
        tunnels = app._load_db_tunnel_definitions()
        tunnel_def = tunnels.get(tunnel_name, {})
        if isinstance(tunnel_def, dict) and tunnel_def:
            tparams = app._build_db_tunnel_runtime_params(
                tunnel_name, tunnel_def, mode="mysql+pymysql"
            )
            host = str(tparams.get("DATABASE_HOST", "") or "").strip()
            port = str(tparams.get("DATABASE_PORT", "") or "").strip()
            return {
                "DATABASE_MODE": str(
                    tparams.get("DATABASE_MODE", "mysql+pymysql")
                ).strip(),
                "DATABASE_SOURCE": source,
                "DATABASE_LOCAL_NAME": "",
                "DATABASE_TUNNEL_NAME": tunnel_name,
                "DATABASE_HOST": host,
                "DATABASE_PORT": port,
                "DATABASE_USERNAME": username,
                "DATABASE_PASSWORD": str(
                    app._profile_get_db(profile_cfg, "DATABASE_PASSWORD", "")
                    or ""
                ),
                "DATABASE_NAME": str(
                    app._profile_get_db(profile_cfg, "DATABASE_NAME", "")
                ).strip(),
                "DATABASE_USE_SSH_TUNNEL": True,
                "DATABASE_SSH_CONFIG_HOST": str(
                    tparams.get("DATABASE_SSH_CONFIG_HOST", "") or ""
                ).strip(),
                "DATABASE_SSH_LOCAL_PORT": str(
                    tparams.get("DATABASE_SSH_LOCAL_PORT", "") or ""
                ).strip(),
                "DATABASE_SSH_REMOTE_PORT": str(
                    tparams.get("DATABASE_SSH_REMOTE_PORT", "") or ""
                ).strip(),
                "LOCAL_DATA_DIR": str(app._resolve_local_data_dir()),
            }

    return {
        "DATABASE_MODE": "",
        "DATABASE_SOURCE": source,
        "DATABASE_LOCAL_NAME": local_name,
        "DATABASE_TUNNEL_NAME": tunnel_name,
        "DATABASE_HOST": "",
        "DATABASE_PORT": "",
        "DATABASE_USERNAME": username,
        "DATABASE_PASSWORD": str(
            app._profile_get_db(profile_cfg, "DATABASE_PASSWORD", "") or ""
        ),
        "DATABASE_NAME": str(
            app._profile_get_db(profile_cfg, "DATABASE_NAME", "")
        ).strip(),
        "DATABASE_USE_SSH_TUNNEL": False,
        "DATABASE_SSH_CONFIG_HOST": "",
        "DATABASE_SSH_LOCAL_PORT": "",
        "DATABASE_SSH_REMOTE_PORT": "",
        "LOCAL_DATA_DIR": str(app._resolve_local_data_dir()),
    }


def resolve_profile_db_test_target(
    app: Any,
    mode: str,
    host: str,
    port: str,
    username: str,
    password: str,
    db_name: str,
    use_ssh_tunnel: bool,
    ssh_config_host: str,
    ssh_local_port: str,
    ssh_remote_port: str,
) -> dict[str, Any]:
    """Resolve a connection target for testing a profile database.

    Args:
        app: The ARI application providing tunnel status helpers.
        mode: Database driver or connection mode.
        host: Database host.
        port: Database port as submitted by the client.
        username: Database username.
        password: Database password.
        db_name: Database name.
        use_ssh_tunnel: Whether the profile uses an SSH tunnel.
        ssh_config_host: SSH configuration host name.
        ssh_local_port: Local forwarded port.
        ssh_remote_port: Remote database port.

    Returns:
        Connection target details or tunnel-administration guidance.
    """
    if not use_ssh_tunnel:
        return {
            "mode": mode,
            "host": host,
            "port": port,
            "username": username,
            "password": password,
            "db_name": db_name,
            "use_ssh_tunnel": False,
            "ssh_config_host": "",
            "ssh_local_port": "",
            "ssh_remote_port": "",
            "tunnel_required": False,
        }

    db_params = {
        "DATABASE_MODE": mode,
        "DATABASE_HOST": host,
        "DATABASE_PORT": port,
        "DATABASE_USERNAME": username,
        "DATABASE_PASSWORD": password,
        "DATABASE_NAME": db_name,
        "DATABASE_USE_SSH_TUNNEL": True,
        "DATABASE_SSH_CONFIG_HOST": ssh_config_host,
        "DATABASE_SSH_LOCAL_PORT": ssh_local_port,
        "DATABASE_SSH_REMOTE_PORT": ssh_remote_port,
        "LOCAL_DATA_DIR": str(app._resolve_local_data_dir()),
    }
    status = apero_async.get_db_tunnel_status(db_params)
    if not status.get("active"):
        return {
            "tunnel_required": True,
            "error": (
                "No active DB SSH tunnel for this profile. "
                "Open Database Setup and start/authenticate tunnel first."
            ),
            "tunnel_admin_url": url_for("home_admin_portal_database_setup"),
        }

    return {
        "mode": mode,
        "host": "127.0.0.1",
        "port": str(status.get("local_port", "") or ""),
        "username": username,
        "password": password,
        "db_name": db_name,
        "use_ssh_tunnel": False,
        "ssh_config_host": "",
        "ssh_local_port": "",
        "ssh_remote_port": "",
        "tunnel_required": False,
    }


def fetch_table_columns(
    app: Any, profile_cfg: dict[str, Any], table_name: str,
) -> list[str]:
    """Fetch ordered column names after checking table access.

    Args:
        app: The ARI application providing DB/profile helpers.
        profile_cfg: APERO profile database configuration.
        table_name: Database table, optionally qualified by schema.

    Returns:
        Column names in database ordinal order.

    Raises:
        ValueError: If connection settings or the table identifier is invalid.
    """
    db_params = app._profile_db_params(profile_cfg)
    if (
        "DATABASE_USER" not in db_params
        and str(db_params.get("DATABASE_USERNAME", "")).strip()
    ):
        db_params["DATABASE_USER"] = str(
            db_params.get("DATABASE_USERNAME", "")
        ).strip()
    mode = str(db_params.get("DATABASE_MODE", "")).strip()
    host = str(db_params.get("DATABASE_HOST", "")).strip()
    username = str(db_params.get("DATABASE_USERNAME", "")).strip()
    db_name = str(db_params.get("DATABASE_NAME", "")).strip()

    if not all([mode, host, username, db_name, table_name]):
        raise ValueError("Missing DB connection or table configuration.")

    if "." in table_name:
        schema_name, table_only = table_name.split(".", 1)
    else:
        schema_name, table_only = db_name, table_name

    if not re.match(r"^[A-Za-z0-9_]+$", schema_name):
        raise ValueError(f"Invalid schema name: {schema_name}")
    if not re.match(r"^[A-Za-z0-9_]+$", table_only):
        raise ValueError(f"Invalid table name: {table_only}")

    # Probe table existence/read access.
    apero_async.database_query(
        db_params, f"SELECT 1 AS ok FROM {app._q_ident(table_name)} LIMIT 1"
    )

    rows = apero_async.database_query(
        db_params,
        (
            "SELECT COLUMN_NAME AS col "
            "FROM information_schema.COLUMNS "
            f"WHERE TABLE_SCHEMA = '{schema_name}' "
            f"AND TABLE_NAME = '{table_only}' "
            "ORDER BY ORDINAL_POSITION"
        ),
    )
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        col = str(row.get("col", "")).strip()
        if col:
            out.append(col)
    return out


def api_apero_profiles_list_tables(
    app: Any,
) -> Response | tuple[Response, int]:
    """List database tables using the submitted connection settings.

    Args:
        app: The ARI application providing authorization and DB helpers.

    Returns:
        JSON table list or validation/error response.
    """
    user_info, perms = app._require_apero_profile_perm()
    if not user_info:
        return jsonify(success=False, error="Unauthorized"), 401

    data = request.get_json()
    if not data:
        return jsonify(success=False, error="Missing data"), 400

    resolved = app._resolve_db_payload_for_test(data)
    if not resolved.get("ok") and resolved.get("requires_tunnel_admin"):
        return jsonify(
            success=True,
            valid=False,
            tables=[],
            requires_tunnel_admin=True,
            error=resolved.get("error", "DB tunnel required."),
            tunnel_admin_url=resolved.get("tunnel_admin_url", ""),
        )
    if not resolved.get("ok"):
        return (
            jsonify(
                success=False,
                error=resolved.get("error", "Invalid database payload"),
            ),
            400,
        )

    db_params = {
        "DATABASE_MODE": resolved["mode"],
        "DATABASE_HOST": resolved["host"],
        "DATABASE_PORT": resolved["port"],
        "DATABASE_USER": resolved["username"],
        "DATABASE_PASSWORD": resolved["password"],
        "DATABASE_NAME": resolved["db_name"],
        "DATABASE_USE_SSH_TUNNEL": resolved["use_ssh_tunnel"],
        "DATABASE_SSH_CONFIG_HOST": resolved["ssh_config_host"],
        "DATABASE_SSH_LOCAL_PORT": resolved["ssh_local_port"],
        "DATABASE_SSH_REMOTE_PORT": resolved["ssh_remote_port"],
        "LOCAL_DATA_DIR": str(app._resolve_local_data_dir()),
    }

    sql_db_name = str(resolved["db_name"]).replace("'", "''")
    query = (
        "SELECT table_name "
        "FROM information_schema.tables "
        f"WHERE table_schema = '{sql_db_name}' "
        "ORDER BY table_name"
    )

    try:
        rows = apero_async.database_query(db_params, query)
        tables = sorted(
            {
                str(row.get("table_name")).strip()
                for row in (rows or [])
                if isinstance(row, dict)
                and str(row.get("table_name") or "").strip()
            }
        )
        return jsonify(success=True, valid=True, tables=tables)
    except Exception as exc:
        return jsonify(success=True, valid=False, error=str(exc), tables=[])


def api_apero_profiles_list(
    app: Any,
) -> Response | tuple[Response, int]:
    """List profile configuration and readiness for an instrument.

    Args:
        app: The ARI application providing authorization and profile helpers.

    Returns:
        JSON profile list and status, or an HTTP error response.
    """
    user_info, perms = app._require_apero_profile_perm()
    if not user_info:
        return jsonify(success=False, error="Unauthorized"), 401

    instrument = request.args.get("instrument", "").strip()
    if not instrument:
        return jsonify(success=False, error="No instrument"), 400

    params = load_parameters()
    valid = params.get("instruments", {}).get("value", [])
    if instrument not in valid:
        return jsonify(success=False, error="Invalid instrument"), 400

    all_profiles = load_apero_profiles(hydrate=False, include_temporary=True)
    inst_profiles = all_profiles.get(instrument, {})

    db_keys = [
        "DATABASE_USERNAME",
        "DATABASE_PASSWORD",
        "DATABASE_NAME",
        "DATABASE_SOURCE",
        "DATABASE_LOCAL_NAME",
        "DATABASE_TUNNEL_NAME",
        "ASTROM_TABLENAME",
        "CALIB_TABLENAME",
        "FINDEX_TABLENAME",
        "LOG_TABLENAME",
        "TELLU_TABLENAME",
        "REJECT_TABLENAME",
    ]
    path_keys = [
        "PATH_RAW",
        "PATH_PP",
        "PATH_RED",
        "PATH_CALIB",
        "PATH_OUT",
        "PATH_TELLU",
        "PATH_LOG",
        "PATH_LBL",
            "PATH_CHECK",
            "PATH_OTHER",
            "PATH_TRIGGER_LOG",
            "PATH_CRITICAL_CHECK",
    ]

    profiles = []
    profile_errors = []
    for name, cfg in inst_profiles.items():
        disabled = _profile_disabled(cfg)
        temporary = bool(cfg.get('temporary', cfg.get('TEMPORARY', False)))
        entry = {
            "name": name,
            "DISPLAY_ORDER": cfg.get("DISPLAY_ORDER", 999),
            "groups": cfg.get("groups", []),
            "apero_version": cfg.get("apero_version", ""),
            "reduction_server": cfg.get("reduction_server", ""),
            "queue_drs_uconfig": cfg.get("queue_drs_uconfig", ""),
            "disabled": disabled,
            "temporary": temporary,
        }

        for key in db_keys:
            entry[key] = app._profile_get_db(cfg, key, "")
        entry["DATABASE_SOURCE"] = app._normalize_db_source(
            entry.get("DATABASE_SOURCE", "")
        )
        entry["SCIENCE_FIBER"] = app._profile_get_general(
            cfg, "SCIENCE_FIBER", ""
        )
        entry["SCIENCE_TYPES"] = app._profile_get_general(
            cfg, "SCIENCE_TYPES", []
        )
        entry["APERO_INSTRUMENT_PROFILE"] = cfg.get(
            "APERO_INSTRUMENT_PROFILE", ""
        )

        all_paths_ok = True
        for key in path_keys:
            val = app._profile_get_path(cfg, key, "")
            entry[key] = val
            if disabled:
                entry[key + "_exists"] = True
                continue
            if key in ("PATH_TRIGGER_LOG", "PATH_CRITICAL_CHECK"):
                # Optional paths: only check existence when set, never affect
                # all_paths_ok.  TRIGGER_LOG is a file; CRITICAL_CHECK is a dir.
                if not val:
                    entry[key + "_exists"] = False
                    continue
                entry[key + "_exists"] = (
                    Path(val).is_file()
                    if key == "PATH_TRIGGER_LOG"
                    else Path(val).is_dir()
                )
                continue
            if val:
                entry[key + "_exists"] = Path(val).is_dir()
                if not entry[key + "_exists"]:
                    all_paths_ok = False
            else:
                entry[key + "_exists"] = False
                all_paths_ok = False
        entry["all_paths_ok"] = all_paths_ok

        if disabled:
            db_ok = True
            db_error = ''
        elif temporary:
            db_ok = False
            db_error = 'temporary profile needs validation before use'
        else:
            db_check = app._validate_profile_database(cfg)
            db_ok = bool(db_check.get("valid", False))
            db_error = str(db_check.get("error", "")).strip()
        entry["db_ok"] = db_ok
        entry["db_error"] = db_error

        reasons = []
        if disabled:
            reasons.append('disabled')
        if temporary:
            reasons.append('temporary')
        if not db_ok:
            reasons.append(f'db: {db_error or "connection failed"}')
        if not all_paths_ok:
            reasons.append("paths: missing or invalid directory")
        if not _optional_path_is_enabled(cfg, 'PATH_TRIGGER_LOG'):
            reasons = [r for r in reasons if 'PATH_TRIGGER_LOG' not in r]
        if not _optional_path_is_enabled(cfg, 'PATH_CRITICAL_CHECK'):
            reasons = [r for r in reasons if 'PATH_CRITICAL_CHECK' not in r]
        entry["status_reasons"] = reasons
        if reasons and not disabled:
            profile_errors.append(
                f"Instrument {instrument} profile {name}: {'; '.join(reasons)}"
            )

        profiles.append(entry)

    profiles.sort(key=lambda p: p["DISPLAY_ORDER"])

    if not profiles:
        status = {
            "level": "warning",
            "headline": "No APERO profiles configured for this instrument.",
            "details": [],
        }
    elif profile_errors:
        status = {
            "level": "error",
            "headline": f"{len(profile_errors)} profile(s) need attention.",
            "details": profile_errors,
        }
    else:
        status = {
            "level": "ok",
            "headline": "Everything ready for this instrument.",
            "details": [],
        }

    return jsonify(success=True, profiles=profiles, status=status)


def api_apero_profiles_test_tables(
    app: Any, package_dir: Path,
) -> Response | tuple[Response, int]:
    """Validate configured tables and list fiber and DPRTYPE values.

    Args:
        app: The ARI application providing authorization and DB helpers.
        package_dir: Root of the installed ``apero_ri`` package.

    Returns:
        JSON validation result with available values or an HTTP error.
    """
    user_info, perms = app._require_apero_profile_perm()
    if not user_info:
        return jsonify(success=False, error="Unauthorized"), 401

    data = request.get_json()
    if not data:
        return jsonify(success=False, error="Missing data"), 400

    table_keys = [
        "CALIB_TABLENAME",
        "FINDEX_TABLENAME",
        "LOG_TABLENAME",
        "TELLU_TABLENAME",
    ]
    preset_name = str(data.get('APERO_INSTRUMENT_PROFILE', '')).strip()
    if not _science_preset_is_v08(package_dir, preset_name):
        table_keys.extend([
            'ASTROM_TABLENAME',
            'REJECT_TABLENAME',
        ])

    resolved = app._resolve_db_payload_for_test(data)
    if not resolved.get("ok") and resolved.get("requires_tunnel_admin"):
        return jsonify(
            success=True,
            valid=False,
            requires_tunnel_admin=True,
            error=resolved.get("error", "DB tunnel required."),
            tunnel_admin_url=resolved.get("tunnel_admin_url", ""),
        )
    if not resolved.get("ok"):
        return (
            jsonify(
                success=False,
                error=resolved.get("error", "Invalid database payload"),
            ),
            400,
        )

    tables = {}
    for key in table_keys:
        val = str(data.get(key, "")).strip()
        if not val:
            return jsonify(success=False, error=f"{key} is required"), 400
        if not re.match(r"^[A-Za-z0-9_\.]+$", val):
            return (
                jsonify(success=False, error=f"Invalid table name: {key}"),
                400,
            )
        tables[key] = val

    def qtable(name: str) -> str:
        """Quote each component of a validated table name."""
        return ".".join(f"`{part}`" for part in name.split("."))

    db_params = {
        "DATABASE_MODE": resolved["mode"],
        "DATABASE_HOST": resolved["host"],
        "DATABASE_PORT": resolved["port"],
        "DATABASE_USER": resolved["username"],
        "DATABASE_PASSWORD": resolved["password"],
        "DATABASE_NAME": resolved["db_name"],
        "DATABASE_USE_SSH_TUNNEL": resolved["use_ssh_tunnel"],
        "DATABASE_SSH_CONFIG_HOST": resolved["ssh_config_host"],
        "DATABASE_SSH_LOCAL_PORT": resolved["ssh_local_port"],
        "DATABASE_SSH_REMOTE_PORT": resolved["ssh_remote_port"],
        "LOCAL_DATA_DIR": str(app._resolve_local_data_dir()),
    }

    try:
        for key in table_keys:
            query = f"SELECT 1 AS ok FROM {qtable(tables[key])} LIMIT 1"
            apero_async.database_query(db_params, query)

        findex = qtable(tables["FINDEX_TABLENAME"])
        fiber_rows = apero_async.database_query(
            db_params,
            f"""
            SELECT KW_FIBER AS value
            FROM {findex}
            WHERE KW_FIBER IS NOT NULL
                AND KW_FIBER <> ''
            GROUP BY KW_FIBER
            """,
        )
        dpr_rows = apero_async.database_query(
            db_params,
            f"""
            SELECT KW_DPRTYPE AS value
            FROM {findex}
            WHERE KW_DPRTYPE IS NOT NULL
                AND KW_DPRTYPE <> ''
            GROUP BY KW_DPRTYPE
            """,
        )

        fibers = sorted(
            {
                str(r.get("value")).strip()
                for r in fiber_rows
                if str(r.get("value", "")).strip()
            }
        )
        dprtypes = sorted(
            {
                str(r.get("value")).strip()
                for r in dpr_rows
                if str(r.get("value", "")).strip()
            }
        )

        return jsonify(
            success=True, valid=True, fibers=fibers, dprtypes=dprtypes
        )
    except Exception as exc:
        return jsonify(
            success=True, valid=False, error=str(exc), fibers=[], dprtypes=[]
        )


def build_apero_profiles_overview_status(app: Any) -> dict[str, Any]:
    """Summarize profile readiness and issues across instruments.

    Args:
        app: The ARI application providing database and path validators.

    Returns:
        Status, issue messages, profile count, and per-instrument details.
    """
    profiles_by_instrument = load_apero_profiles(enabled_only=True)
    path_keys = [
        "PATH_RAW",
        "PATH_PP",
        "PATH_RED",
        "PATH_CALIB",
        "PATH_OUT",
        "PATH_TELLU",
        "PATH_LOG",
        "PATH_LBL",
            "PATH_CHECK",
            "PATH_OTHER",
    ]
    # PATH_TRIGGER_LOG is intentionally excluded here: it is an optional path
    # (only the reduced manual-trigger checks need it) so an empty value must
    # not flag an otherwise-healthy profile as needing attention.

    issues = []
    total_profiles = 0
    per_instrument = {}

    for instrument, inst_profiles in profiles_by_instrument.items():
        if not isinstance(inst_profiles, dict):
            continue

        inst_issues = []
        inst_total = 0
        for name, cfg in inst_profiles.items():
            if not isinstance(cfg, dict):
                continue
            total_profiles += 1
            inst_total += 1

            if _profile_disabled(cfg):
                continue

            reason_parts = []

            db = app._validate_profile_database(cfg)
            if not db.get("valid", False):
                db_error = str(
                    db.get("error", "") or "connection failed"
                ).strip()
                reason_parts.append(f"Database error: {db_error}")

            invalid_paths = []
            for key in path_keys:
                path_val = str(app._profile_get_path(cfg, key, "")).strip()
                if not path_val or not Path(path_val).is_dir():
                    invalid_paths.append(key)
            if invalid_paths:
                reason_parts.append(
                    "Invalid paths: " + ", ".join(invalid_paths)
                )

            if not str(cfg.get("APERO_INSTRUMENT_PROFILE", "")).strip():
                reason_parts.append("No instrument profile selected")

            if reason_parts:
                line = (
                    f"Instrument {instrument} profile {name}: "
                    f'{" | ".join(reason_parts)}'
                )
                issues.append(line)
                inst_issues.append(line)

        per_instrument[instrument] = {
            "total_profiles": inst_total,
            "issues": inst_issues,
        }

    if issues:
        status = {
            "level": "error",
            "headline": "Some APERO profiles need attention.",
            "details": issues,
        }
    else:
        status = {
            "level": "ok",
            "headline": "All profiles across instruments ready.",
            "details": [],
        }

    return {
        "status": status,
        "issues": issues,
        "total_profiles": total_profiles,
        "per_instrument": per_instrument,
    }


def api_apero_profiles_save(
    app: Any, package_dir: Path,
) -> Response | tuple[Response, int]:
    """Validate and save an APERO profile from the JSON request.

    Args:
        app: The ARI application providing authorization and profile helpers.
        package_dir: APERO package root used to validate preset files.

    Returns:
        JSON success or validation/error response.
    """
    user_info, perms = app._require_apero_profile_perm()
    if not user_info:
        return jsonify(success=False, error="Unauthorized"), 401

    data = request.get_json()
    if not data:
        return jsonify(success=False, error="Missing data"), 400

    instrument = data.get("instrument", "").strip()
    name = data.get("name", "").strip()

    if not instrument or not name:
        return jsonify(success=False, error="Missing fields"), 400

    original_instrument = str(
        data.get('original_instrument', instrument)
    ).strip()
    moving = original_instrument != instrument
    if moving:
        params = load_parameters()
        valid = params.get('instruments', {}).get('value', [])
        if instrument not in valid:
            error = ari_lang_support.translate('Invalid instrument')
            return jsonify(success=False, error=error), 400

    if not re.match(r"^[\w\-]+$", name):
        return (
            jsonify(
                success=False, error="Name must be alphanumeric (with _ or -)"
            ),
            400,
        )

    _META_KEYS = ["apero_version", "reduction_server"]
    _apero_instrument_profile = str(
        data.get("APERO_INSTRUMENT_PROFILE", "") or ""
    ).strip()
    science_v08 = _science_preset_is_v08(
        package_dir, _apero_instrument_profile
    )
    _DB_REQUIRED_KEYS = [
        "DATABASE_USERNAME",
        "DATABASE_NAME",
        "CALIB_TABLENAME",
        "FINDEX_TABLENAME",
        "LOG_TABLENAME",
        "TELLU_TABLENAME",
    ]
    if not science_v08:
        _DB_REQUIRED_KEYS.extend([
            'ASTROM_TABLENAME',
            'REJECT_TABLENAME',
        ])
    _DB_OPTIONAL_KEYS = [
        "DATABASE_PASSWORD",
        "DATABASE_SOURCE",
        "DATABASE_LOCAL_NAME",
        "DATABASE_TUNNEL_NAME",
    ]
    _OPTIONAL_BOOL_KEYS = ["temporary", "disabled"]
    _PATH_KEYS = [
        "PATH_RAW",
        "PATH_PP",
        "PATH_RED",
        "PATH_CALIB",
        "PATH_OUT",
        "PATH_TELLU",
        "PATH_LOG",
        "PATH_LBL",
        "PATH_CHECK",
        "PATH_OTHER",
    ]
    # Optional path keys: not required, but validated as absolute when set.
    _PATH_OPTIONAL_KEYS = [
        "PATH_TRIGGER_LOG",
        "PATH_CRITICAL_CHECK",
    ]

    values = {}
    for k in _META_KEYS:
        val = data.get(k, "").strip()
        if not val:
            return jsonify(success=False, error=f"{k} is required"), 400
        values[k] = val

    db_values = {}
    for k in _DB_REQUIRED_KEYS:
        val = data.get(k, "").strip()
        if not val:
            return jsonify(success=False, error=f"{k} is required"), 400
        db_values[k] = val
    db_values["DATABASE_PASSWORD"] = data.get("DATABASE_PASSWORD", "")
    for k in _DB_OPTIONAL_KEYS:
        if k == "DATABASE_PASSWORD":
            continue
        db_values[k] = str(data.get(k, "") or "").strip()

    database_source = app._normalize_db_source(data.get("DATABASE_SOURCE", ""))
    local_name = str(data.get("DATABASE_LOCAL_NAME", "") or "").strip()
    tunnel_name = str(data.get("DATABASE_TUNNEL_NAME", "") or "").strip()

    db_values["DATABASE_SOURCE"] = database_source
    db_values["DATABASE_LOCAL_NAME"] = local_name
    db_values["DATABASE_TUNNEL_NAME"] = tunnel_name

    if database_source == "local":
        if not local_name:
            return (
                jsonify(
                    success=False,
                    error=(
                        "DATABASE_LOCAL_NAME is required "
                        "when DATABASE_SOURCE is local"
                    ),
                ),
                400,
            )
        local_defs = app._load_local_db_definitions()
        local_def = local_defs.get(local_name, {})
        if not isinstance(local_def, dict) or not local_def:
            return (
                jsonify(
                    success=False,
                    error=f"Unknown local database definition: {local_name}",
                ),
                400,
            )
        db_values.pop("DATABASE_MODE", None)
        db_values.pop("DATABASE_HOST", None)
        db_values.pop("DATABASE_PORT", None)
        db_values["DATABASE_TUNNEL_NAME"] = ""
    else:
        if not tunnel_name:
            return (
                jsonify(
                    success=False,
                    error=(
                        "DATABASE_TUNNEL_NAME is required when "
                        "DATABASE_SOURCE is db_ssh_tunnel"
                    ),
                ),
                400,
            )
        tunnels = app._load_db_tunnel_definitions()
        tunnel_def = tunnels.get(tunnel_name, {})
        if not isinstance(tunnel_def, dict) or not tunnel_def:
            return (
                jsonify(
                    success=False,
                    error=f"Unknown DB tunnel definition: {tunnel_name}",
                ),
                400,
            )
        db_values.pop("DATABASE_MODE", None)
        db_values.pop("DATABASE_HOST", None)
        db_values.pop("DATABASE_PORT", None)
        db_values["DATABASE_LOCAL_NAME"] = ""

    science_fiber = str(data.get("SCIENCE_FIBER", "")).strip()
    if not science_fiber:
        return jsonify(success=False, error="SCIENCE_FIBER is required"), 400

    path_values = {}
    for k in _PATH_KEYS:
        val = data.get(k, "").strip()
        if not val:
            return jsonify(success=False, error=f"{k} is required"), 400
        if not os.path.isabs(val):
            return (
                jsonify(success=False, error=f"{k} must be an absolute path"),
                400,
            )
        path_values[k] = val
    # Optional paths: only validated (as absolute) when a value is provided.
    for k in _PATH_OPTIONAL_KEYS:
        raw_val = data.get(k, None)
        if raw_val is None:
            path_values[k] = None
            continue
        val = str(raw_val).strip()
        if not val:
            path_values[k] = None
            continue
        if not os.path.isabs(val):
            return (
                jsonify(success=False, error=f"{k} must be an absolute path"),
                400,
            )
        path_values[k] = val

    science_types_raw = data.get("SCIENCE_TYPES", [])
    if isinstance(science_types_raw, str):
        science_types = [
            t.strip() for t in science_types_raw.split(",") if t.strip()
        ]
    else:
        science_types = [
            str(t).strip() for t in science_types_raw if str(t).strip()
        ]
    if not science_types:
        return jsonify(success=False, error="SCIENCE_TYPES is required"), 400

    all_profiles = deepcopy(
        load_apero_profiles(hydrate=False, include_temporary=True)
    )
    source_profiles = all_profiles.get(original_instrument, {})
    if moving and name not in source_profiles:
        error = ari_lang_support.translate('Profile not found')
        return jsonify(success=False, error=error), 404
    inst_profiles = all_profiles.setdefault(instrument, {})
    if moving and name in inst_profiles:
        error = ari_lang_support.translate(
            'A profile with this name already exists for that instrument.'
        )
        return jsonify(success=False, error=error), 409
    existing_profile = source_profiles.get(name, {})
    queue_config = data.get('queue_drs_uconfig',
                            existing_profile.get('queue_drs_uconfig', ''))
    values['queue_drs_uconfig'] = str(queue_config or '').strip()
    queue_config = values['queue_drs_uconfig']
    invalid_queue_config = (not posixpath.isabs(queue_config)
                            or '\x00' in queue_config)
    if queue_config and invalid_queue_config:
        return jsonify(success=False, error=str(textentry('40-513-00059'))), 400

    if name in inst_profiles:
        order = inst_profiles[name].get("DISPLAY_ORDER", 999)
    else:
        max_order = max(
            (p.get("DISPLAY_ORDER", 0) for p in inst_profiles.values()),
            default=0,
        )
        order = max_order + 1

    existing_groups = existing_profile.get('groups', [])
    existing_disabled = _profile_disabled(existing_profile)
    new_groups = data.get("groups", existing_groups)
    if not isinstance(new_groups, list):
        return jsonify(success=False, error="groups must be a list"), 400
    new_groups = [str(g).strip() for g in new_groups if str(g).strip()]
    if not new_groups:
        return (
            jsonify(success=False, error="At least one group is required"),
            400,
        )

    profile_data = dict(existing_profile) if moving else dict()
    profile_data['DISPLAY_ORDER'] = order
    profile_data['groups'] = new_groups
    profile_data['disabled'] = _to_bool(
        data.get('disabled', existing_disabled)
    )
    profile_data['temporary'] = _to_bool(data.get('temporary', False))
    profile_data.update(values)
    database = dict(profile_data.get('database', {}))
    database.update(db_values)
    if science_v08:
        database.pop('ASTROM_TABLENAME', None)
        database.pop('REJECT_TABLENAME', None)
    profile_data['database'] = database
    paths = dict(profile_data.get('paths', {}))
    paths.update(path_values)
    profile_data['paths'] = paths
    general = dict(profile_data.get('general', {}))
    general['INSTRUMENT'] = instrument
    if 'instrument' in general:
        general['instrument'] = instrument
    general['SCIENCE_FIBER'] = science_fiber
    general['SCIENCE_TYPES'] = science_types
    profile_data['general'] = general
    if _apero_instrument_profile:
        profile_data["APERO_INSTRUMENT_PROFILE"] = _apero_instrument_profile
        preset_path = (
            package_dir
            / "resources"
            / "aprofile_instruments"
            / _apero_instrument_profile
        )
        if not preset_path.is_file():
            return (
                jsonify(
                    success=False,
                    error=(
                        "Instrument profile file not found: "
                        f"{_apero_instrument_profile}"
                    ),
                ),
                400,
            )
    if moving:
        del source_profiles[name]
    inst_profiles[name] = profile_data
    all_profiles[instrument] = inst_profiles
    save_apero_profiles(all_profiles)
    audit_log.record(
        actor=user_info.get("username", ""),
        action="apero_profile.save",
        target=f"{instrument}/{name}",
    )
    app._refresh_admin_health_after_change(user_info, perms)
    return jsonify(success=True)


def api_apero_profiles_save_temporary(
    app: Any, package_dir: Path,
) -> Response | tuple[Response, int]:
    """Save the submitted temporary APERO profile draft.

    Args:
        app: The ARI application providing authorization and profile helpers.
        package_dir: APERO package root, retained for API compatibility.

    Returns:
        JSON success or authorization/error response.
    """
    user_info, perms = app._require_apero_profile_perm()
    if not user_info:
        return jsonify(success=False, error='Unauthorized'), 401

    data = request.get_json() or {}
    instrument = str(data.get('instrument', '')).strip()
    if not instrument:
        return jsonify(success=False, error='Missing instrument'), 400

    all_profiles = load_apero_profiles(hydrate=False, include_temporary=True)
    inst_profiles = all_profiles.setdefault(instrument, {})
    temp_name = '__temporary__'

    payload = dict(data)
    payload['temporary'] = True
    payload['disabled'] = True
    payload['DISPLAY_ORDER'] = 9999
    payload['groups'] = []

    inst_profiles[temp_name] = payload
    all_profiles[instrument] = inst_profiles
    save_apero_profiles(all_profiles)
    audit_log.record(
        actor=user_info.get('username', ''),
        action='apero_profile.save_temporary',
        target=f'{instrument}/{temp_name}',
    )
    app._refresh_admin_health_after_change(user_info, perms)
    return jsonify(success=True)


def api_apero_profiles_toggle_disabled(
    app: Any,
) -> Response | tuple[Response, int]:
    """Set or toggle a profile's disabled flag.

    Args:
        app: The ARI application providing authorization and profile helpers.

    Returns:
        JSON disabled state or an HTTP error response.
    """
    user_info, perms = app._require_apero_profile_perm()
    if not user_info:
        return jsonify(success=False, error='Unauthorized'), 401

    data = request.get_json() or {}
    instrument = str(data.get('instrument', '')).strip()
    name = str(data.get('name', '')).strip()
    if not instrument or not name:
        return jsonify(success=False, error='Missing fields'), 400

    all_profiles = load_apero_profiles(hydrate=False, include_temporary=True)
    inst_profiles = all_profiles.get(instrument, {})
    if name not in inst_profiles or not isinstance(inst_profiles[name], dict):
        return jsonify(success=False, error='Profile not found'), 404

    current = _profile_disabled(inst_profiles[name])
    if 'disabled' in data:
        new_value = _to_bool(data.get('disabled'))
    else:
        new_value = not current

    inst_profiles[name]['disabled'] = new_value
    all_profiles[instrument] = inst_profiles
    save_apero_profiles(all_profiles)
    audit_log.record(
        actor=user_info.get("username", ""),
        action="apero_profile.toggle_disabled",
        target=f"{instrument}/{name}",
        detail={"disabled": new_value},
    )
    app._refresh_admin_health_after_change(user_info, perms)
    return jsonify(success=True, disabled=new_value)
