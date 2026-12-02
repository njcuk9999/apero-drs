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
    assert captured[0].startswith('https://example/tap/sync?')


def test_sync_tap_propagates_rate_limit(monkeypatch) -> None:
    """A 429 must remain distinguishable from an empty query result."""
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
