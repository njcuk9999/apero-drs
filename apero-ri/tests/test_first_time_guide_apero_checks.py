import json

from apero_ri.application import page_view_helpers


def test_apero_checks_setup_status_marks_complete_when_ready(tmp_path):
    local_data_dir = tmp_path / "ari"
    astrom_dir = local_data_dir / "apero-assets" / "astrometrics"
    astrom_dir.mkdir(parents=True)
    (astrom_dir / "example.yaml").write_text(
        "APERO_NAME: demo\n",
        encoding="utf-8",
    )
    (local_data_dir / "api_config.json").write_text(
        json.dumps({"server": "https://example.test", "token": "abc"}),
        encoding="utf-8",
    )

    status = page_view_helpers._build_apero_checks_setup_status(
        data_dir=str(local_data_dir)
    )

    assert status["complete"] is True
    assert status["status"] == "ok"


def test_apero_checks_setup_status_requires_config_and_astrom_dir(tmp_path):
    local_data_dir = tmp_path / "ari"
    astrom_dir = local_data_dir / "apero-assets" / "astrometrics"
    astrom_dir.mkdir(parents=True)

    status = page_view_helpers._build_apero_checks_setup_status(
        data_dir=str(local_data_dir)
    )

    assert status["complete"] is False
    assert status["status"] == "pending"
    assert "api_config.json" in status["message"]


def test_apero_checks_guide_step_uses_resolved_data_dir_and_api_access_link():
    class DummyApp:
        def _get_admin_health(self, **kwargs):
            return {}, None, None

        def _build_admin_db_tunnel_context(self, *args, **kwargs):
            return {"db_tunnels": [], "db_local_databases": []}

        def _resolve_local_data_dir(self):
            return "/tmp/ari-test"

    steps = page_view_helpers._build_first_time_guide_steps(
        DummyApp(), None, []
    )
    step = next(
        item for item in steps
        if item["page_id"] == "home.admin_portal.apero_checks_policy"
    )

    astrom_text = step["sub_steps"][1]["text"]
    assert "/tmp/ari-test/apero-assets/astrometrics" in astrom_text
    assert "/tmp/ari-test/api_config.json" in step["sub_steps"][2]["text"]
    api_link = step["sub_steps"][2]["link"]["endpoint"]
    assert api_link == "home_admin_portal_api_config"


def test_ssh_machines_are_first_and_must_pass_unattended_tests(
    tmp_path, monkeypatch,
):
    """SSH setup leads the guide and saved definitions alone are not ready."""
    from apero_ri.core import managed_ssh

    class DummyApp:
        def _get_admin_health(self, **kwargs):
            return {}, None, None

        def _build_admin_db_tunnel_context(self, *args, **kwargs):
            return {'db_tunnels': [], 'db_local_databases': []}

        def _resolve_local_data_dir(self):
            return tmp_path

    monkeypatch.setenv('ARI_DIR', str(tmp_path))
    managed_ssh.save(dict(venus=dict(hostname='venus.example', user='cook'),
                          titan=dict(hostname='titan.example', user='client',
                                     jump='venus')))
    steps = page_view_helpers._build_first_time_guide_steps(
        DummyApp(), None, [])
    assert steps[0]['page_id'] == 'home.admin_portal.manage_ssh'
    assert steps[0]['complete'] is False
    assert '2 of 2' in steps[0]['message']
    positions = {step['page_id']: step['step_number'] for step in steps}
    assert positions['home.admin_portal.sshfs_management'] < positions[
        'home.admin_portal.apero_profiles']
    assert positions['home.admin_portal.database_setup'] < positions[
        'home.admin_portal.apero_profiles']
    assert positions['home.admin_portal.apero_profiles'] < positions[
        'home.admin_portal.apero_queue_setup']

    monkeypatch.setattr(managed_ssh, 'load', lambda: dict(
        connections=dict(venus=dict(), titan=dict()),
        bindings=dict(venus=dict(ok=True), titan=dict(ok=True))))
    refreshed = page_view_helpers._build_first_time_guide_steps(
        DummyApp(), None, [])
    assert refreshed[0]['complete'] is True


def test_geolite_guide_step_reports_install_status(tmp_path):
    class DummyApp:
        def _get_admin_health(self, **kwargs):
            return {}, None, None

        def _build_admin_db_tunnel_context(self, *args, **kwargs):
            return {"db_tunnels": [], "db_local_databases": []}

        def _resolve_local_data_dir(self):
            return tmp_path

    steps = page_view_helpers._build_first_time_guide_steps(
        DummyApp(), None, []
    )
    step = next(item for item in steps
                if item["title"] == "GeoLite Location Database")
    assert step["endpoint"] == "home_admin_portal_geoip_database"
    assert step["complete"] is False
    text = step["sub_steps"][0]["text"]
    assert "this running ARI site" in text
    assert "apero_ri_setup --force" not in text

    database = tmp_path / "cache" / "geoip" / "GeoLite2-City.mmdb"
    database.parent.mkdir(parents=True)
    database.touch()
    steps = page_view_helpers._build_first_time_guide_steps(
        DummyApp(), None, []
    )
    step = next(item for item in steps
                if item["title"] == "GeoLite Location Database")
    assert step["complete"] is True
    assert step["message"] == "A GeoLite2 City database is installed."
