#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Mock-based tests for astrometric resolver helper paths."""

from apero.core import drs_astrometrics as astro


def test_resolve_from_gaia_name_rejects_non_gaia_labels() -> None:
    """Gaia-name resolver should return None for non-Gaia input strings."""
    assert astro._resolve_from_gaia_name('GL699') is None


def test_resolve_from_gaia_name_maps_vizier_row(monkeypatch) -> None:
    """Gaia-name resolver should map VizieR row fields into result dict."""

    def _fake_vizier(adql, timeout=30, url=None):  # noqa: ANN001
        return {'data': [[10, 20, 30, 40, 50, 60, 70, 80, 90, 100]]}

    monkeypatch.setattr(astro, '_vizier_json', _fake_vizier)
    out = astro._resolve_from_gaia_name('Gaia DR3 123456')
    assert out is not None
    assert out['simbad_main_id'] == 'Gaia DR3 123456'
    assert out['gaia_source_id'] == '123456'
    assert out['ra_deg'] == '10'
    assert out['dec_deg'] == '20'


def test_resolve_from_gaia_name_uses_esa_for_dr4_and_dr1(monkeypatch) -> None:
    """DR4 and DR1 source IDs should resolve against ESA release tables."""
    queries = []

    def _fake_gaia(adql, timeout=30, url=None):  # noqa: ANN001
        queries.append(adql)
        return [dict(ra=10, dec=20, parallax=30, pmra=40, pmdec=50)]

    monkeypatch.setattr(astro, '_gaia_csv', _fake_gaia)
    for release in ('DR4', 'DR1'):
        out = astro._resolve_from_gaia_name('Gaia {0} 123'.format(release))
        assert out is not None
        assert out['gaia_release'] == release.lower()
    assert 'gaiadr4.gaia_source' in queries[0]
    assert 'gaiadr1.gaia_source' in queries[1]


def test_resolve_from_name_queries_all_gaia_releases(monkeypatch) -> None:
    """Gaia identifier lookup should include every supported release."""
    queries = []

    def _fake_simbad(adql, **kwargs):  # noqa: ANN003
        queries.append(adql)
        if len(queries) == 1:
            return {'data': [['TEST', 1, 2, 3, 4, 5, 6, 'M', 'V*',
                              10, 11, 12]]}
        return {'data': []}

    monkeypatch.setattr(astro, '_simbad_json', _fake_simbad)
    monkeypatch.setattr(astro, '_gaia_csv', lambda *args, **kwargs: [])
    monkeypatch.setattr(astro, '_gaia_json', lambda *args, **kwargs: [])
    monkeypatch.setattr(astro, '_vizier_json', lambda *args, **kwargs: None)
    astro._resolve_from_name('TEST')
    ident_query = next(query for query in queries
                       if "i2.id LIKE 'Gaia" in query)
    for release in ('DR4', 'DR3', 'EDR3', 'DR2', 'DR1'):
        assert "Gaia {0} %".format(release) in ident_query


def test_resolve_rejects_simbad_only_gaia_object(monkeypatch) -> None:
    """A Gaia-identified object must not fall back to SIMBAD astrometry."""
    queries = []

    def _fake_simbad(adql, **kwargs):  # noqa: ANN003
        queries.append(adql)
        if len(queries) == 1:
            return {'data': [['TEST', 1, 2, 3, 4, 5, 6, 'M', 'V*',
                              10, 11, 12]]}
        if "i2.id LIKE 'Gaia DR4 %'" in adql:
            return {'data': [['Gaia DR3 123']]}
        return {'data': []}

    monkeypatch.setattr(astro, '_simbad_json', _fake_simbad)
    monkeypatch.setattr(astro, '_gaia_csv', lambda *args, **kwargs: None)
    monkeypatch.setattr(astro, '_gaia_json', lambda *args, **kwargs: None)
    monkeypatch.setattr(astro, '_vizier_json', lambda *args, **kwargs: None)
    result = astro._resolve_from_name('TEST')
    assert result is not None
    assert result['needs_simbad_fallback'] is True


def test_resolve_prefers_gaia_motion(monkeypatch) -> None:
    """Keep Gaia motion rather than the different SIMBAD motion."""
    def fake_simbad(adql, **kwargs):
        if 'FROM ident i JOIN basic' in adql:
            return dict(data=[['TEST', 1, 2, 3, 4, 5, 6, 'M', 'V*',
                               10, 11, 12, 13]])
        if "i2.id LIKE 'Gaia DR4 %'" in adql:
            return dict(data=[['Gaia DR3 123']])
        return dict(data=[])

    def fake_gaia(adql, **kwargs):
        if 'dr3_neighbourhood' in adql:
            return [dict(sid='456', ra=11, dec=22, pmra=40, pmdec=50,
                         parallax=30, ref_epoch=2017.5,
                         phot_bp_mean_mag=9, phot_rp_mean_mag=8)]
        return []

    monkeypatch.setattr(astro, '_simbad_json', fake_simbad)
    monkeypatch.setattr(astro, '_gaia_json', fake_gaia)
    monkeypatch.setattr(astro, '_gaia_csv', lambda *args, **kwargs: [])
    monkeypatch.setattr(astro, '_vizier_json', lambda *args, **kwargs: None)
    monkeypatch.setattr(astro, '_propagate_to_epoch',
                        lambda *args, **kwargs: (11.0, 22.0))
    result = astro._resolve_from_name('TEST')
    assert result is not None
    assert result['pmra_masyr'] == '40'
    assert result['pmdec_masyr'] == '50'
    assert result['astrometry_source'] == 'Gaia DR4'
    entry = astro._update_yaml_from_simbad(dict(), result)
    assert entry['PMRA']['value'] == 40
    assert entry['PMRA']['source'] == 'Gaia DR4'


def test_resolve_from_name_falls_back_to_gaia_when_simbad_none(
    monkeypatch,
) -> None:
    """Top-level resolver should fallback to Gaia-name path on SIMBAD miss."""

    def _fake_simbad(*args, **kwargs):  # noqa: ANN002, ANN003
        return None

    fallback = {'simbad_main_id': 'Gaia DR3 9'}

    def _fake_gaia_name(name, gaia_url=None,  # noqa: ANN001
                        vizier_url=None):
        return fallback

    monkeypatch.setattr(astro, '_simbad_json', _fake_simbad)
    monkeypatch.setattr(astro, '_resolve_from_gaia_name', _fake_gaia_name)
    out = astro._resolve_from_name('Gaia DR3 9')
    assert out == fallback


def test_fetch_wise_by_designation_handles_missing_rows(monkeypatch) -> None:
    """WISE fetch helper should return None when VizieR yields no rows."""

    def _fake_vizier(adql, timeout=30, url=None):  # noqa: ANN001
        return {'data': []}

    monkeypatch.setattr(astro, '_vizier_json', _fake_vizier)
    out = astro._fetch_wise_by_designation('J1234+5678')
    assert out is None


def test_fetch_wise_by_designation_returns_tuple_for_valid_row(
    monkeypatch,
) -> None:
    """WISE fetch helper should return tuple when row has all fields."""

    def _fake_vizier(adql, timeout=30, url=None):  # noqa: ANN001
        row = ['id', 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        return {'data': [row]}

    monkeypatch.setattr(astro, '_vizier_json', _fake_vizier)
    out = astro._fetch_wise_by_designation('J1234+5678')
    assert isinstance(out, tuple)
    assert len(out) == 11

