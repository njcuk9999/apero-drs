#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for APERO 0.7 Gaia release selection."""

import urllib.error

from astropy.time import Time
import pytest

from apero.base import gaia
from apero_ri.core import object_finder
from apero_ri.core import yaml_obj_props


def test_gaia_release_registry_defaults_to_dr4() -> None:
    """DR4 should be the default and all requested releases should work."""
    assert gaia.normalize_gaia_release() == 'dr4'
    expected = dict(DR1=2015.0, DR2=2015.5, DR3=2016.0, DR4=2017.5)
    for release, epoch in expected.items():
        assert gaia.normalize_gaia_release(release) == release.lower()
        assert gaia.gaia_release_epoch(release) == epoch


def test_sync_tap_uses_sync_endpoint_and_parses_csv(monkeypatch) -> None:
    """Gaia PM lookups should avoid asynchronous TAP jobs."""
    captured = []

    class _Response:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return None

        def read(self) -> bytes:
            return b'ra,dec\n1.0,2.0\n'

    def _urlopen(request, timeout=30):  # noqa: ANN001
        captured.append(request.full_url)
        return _Response()

    monkeypatch.setattr(gaia.urllib.request, 'urlopen', _urlopen)
    rows = gaia.query_tap_csv('https://example/tap', 'SELECT 1')
    assert rows == [dict(ra='1.0', dec='2.0')]
    assert captured[0] == 'https://example/tap/sync'


def test_source_id_falls_back_to_dr4_crossmatch(monkeypatch) -> None:
    """A DR3 ESA failure should use the ARI DR4 crossmatch mirror."""
    calls = []

    def _query(url, adql, timeout=30, fallbacks=True):  # noqa: ANN001
        calls.append((url, adql))
        if len(calls) == 1:
            raise urllib.error.HTTPError('esa', 429, 'quota', {}, None)
        return [dict(sid='123', ra='1', dec='2', pmra='3', pmde='4',
                     plx='5', epoch='2016.0')]

    monkeypatch.setattr(gaia, 'query_tap_csv', _query)
    rows = gaia.query_source_id('DR3', '123')
    assert rows[0]['sid'] == '123'
    assert rows[0]['apero_gaia_release'] == 'dr4'
    assert calls[0][0] == gaia.GAIA_TAP_URLS[:1]
    assert 'gaiadr4.dr3_neighbourhood' in calls[1][1]
    assert 'n.dr3_source_id=123' in calls[1][1]


def test_source_id_uses_gaia_dr4_cone_after_crossmatch(monkeypatch) -> None:
    """A coordinate cone must return Gaia DR4 values, not SIMBAD values."""
    calls = []

    def _query(url, adql, timeout=10, fallbacks=True):  # noqa: ANN001
        calls.append(adql)
        if 'gaiadr3.gaia_source' in adql or 'dr3_neighbourhood' in adql:
            raise urllib.error.URLError('mirror timeout')
        return [dict(sid='456', ra='1.0', dec='2.0', pmra='3.0',
                     pmde='4.0', plx='5.0', epoch='2017.5')]

    monkeypatch.setattr(gaia, 'query_tap_csv', _query)
    rows = gaia.query_source_id('DR3', '123', ra=1.0, dec=2.0)
    assert rows[0]['apero_gaia_release'] == 'dr4'
    assert any('DISTANCE(1.0, 2.0, ra, dec)' in query
               for query in calls)


def test_sync_tap_falls_back_after_rate_limit(monkeypatch) -> None:
    """A 429 on ESA should be retried against the next Gaia mirror."""
    calls = []

    class _Response:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return None

        def read(self) -> bytes:
            return b'source_id\n123\n'

    def _urlopen(request, timeout=30):  # noqa: ANN001
        calls.append(request.full_url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(request.full_url, 429,
                                         'quota', {}, None)
        return _Response()

    monkeypatch.setattr(gaia.urllib.request, 'urlopen', _urlopen)
    rows = gaia.query_tap_csv(gaia.GAIA_TAP_URLS, 'SELECT 1')
    assert rows == [dict(source_id='123')]
    assert 'gea.esac.esa.int' in calls[0]
    assert 'gaia.ari.uni-heidelberg.de' in calls[1]


def test_sync_tap_propagates_rate_limit(monkeypatch) -> None:
    """A 429 on every mirror must remain distinct from an empty result."""
    def _urlopen(request, timeout=30):  # noqa: ANN001
        raise urllib.error.HTTPError(request.full_url, 429, 'quota', {}, None)

    monkeypatch.setattr(gaia.urllib.request, 'urlopen', _urlopen)
    with pytest.raises(urllib.error.HTTPError) as caught:
        gaia.query_tap_csv('https://example/tap', 'SELECT 1')
    assert caught.value.code == 429


def test_finder_query_uses_selected_release() -> None:
    """Finder queries should select the requested Gaia table and columns."""
    for release in ('dr4', 'dr3', 'dr2', 'dr1'):
        query = object_finder.GAIA_QUERY.format(
            gaia_select=gaia.GAIA_FINDER_SELECT[release],
            gaia_table=gaia.GAIA_RELEASE_TABLES[release],
            ra=1.0, dec=2.0, radius=0.1)
        assert gaia.GAIA_RELEASE_TABLES[release] in query
    dr1_query = object_finder.GAIA_QUERY.format(
        gaia_select=gaia.GAIA_FINDER_SELECT['dr1'],
        gaia_table=gaia.GAIA_RELEASE_TABLES['dr1'],
        ra=1.0, dec=2.0, radius=0.1)
    assert 'NULL AS phot_bp_mean_mag' in dr1_query


def test_finder_profile_and_yaml_epoch_defaults() -> None:
    """RI finder config and YAML fallback should use DR4 at J2017.5."""
    config = dict(GAIA_RELEASE='DR4')
    prepared = object_finder._prepare_finder_config(config, ['G'])
    assert prepared['gaia_release'] == 'dr4'
    entry = dict(APERO_NAME='TEST', RA=dict(value=1.0),
                 DEC=dict(value=2.0))
    props = yaml_obj_props.yaml_to_obj_props(entry)
    expected = Time(2017.5, format='decimalyear').jd
    assert abs(props['EPOCH [JD]'] - expected) < 1e-6
