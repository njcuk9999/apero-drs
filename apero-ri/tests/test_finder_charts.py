#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for finder charts, survey images, and their redundant services.

All network services are replaced by deterministic fakes, so these tests
never contact Gaia, 2MASS, SIMBAD, CDS, STScI, or ESO.
"""
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pytest
from astropy import units as uu
from astropy.coordinates import SkyCoord
from astropy.table import Table
from astropy.time import Time
from flask import Flask
from flask.testing import FlaskClient

from apero.dev import get_base_params
from aperocore.drs_lang import textentry
from apero_ri.application import data_portal_api_helpers
from apero_ri.core import finder_services
from apero_ri.core import object_finder
from apero_ri.core import survey_images

# =============================================================================
# Define variables
# =============================================================================
# Default parameters load DRS_UCONFIG without an APERO profile.
_PARAMS = get_base_params('SPIROU')
# Core modules whose language keys must all exist.
_CORE_DIR = Path(object_finder.__file__).parent
_MODULES = ['finder_services.py', 'object_finder.py', 'survey_images.py']
# Minimal finder configuration (two bands, SPIRou-like geometry).
_FINDER_CFG = dict(
    GAIA_RELEASE='DR4', BANDS=['G', 'J'],
    FIELD_OF_VIEW=dict(G=[77.6, 77.6], J=[18.2, 18.2]),
    SCALE_FACTOR=dict(G=1.5), PIXEL_SCALE=dict(G=0.1514, J=0.1514),
    TRANSFORM_ROTATE=dict(G=232.6, J=322.6), FWHM=dict(G=2.0, J=2.0),
    SIGMA_LIMIT=dict(G=18, J=15, H=15, K=15), MAG_LIMIT=-1, MAX_PM=11,
    SCALE_SIZE=10, COMPASS_FRAC=0.075, FLIP_X=dict(G=True, J=True),
    FLIP_Y=dict(G=False, J=False), SURVEYS=['DSS2_RED', '2MASS_J',
                                            'PS1_Z'],
    WIDE_SURVEYS=['DSS2_RED'], WIDE_FIELD_OF_VIEW=300)
# Target at the Gaia DR4 epoch with zero motion, so positions are static.
_PROPS = {'OBJNAME': 'TESTSTAR', 'RA [Deg]': 150.0, 'Dec [Deg]': 20.0,
          'PMRA [mas/yr]': 0.0, 'PMDE [mas/yr]': 0.0, 'Plx [mas]': 10.0,
          'EPOCH [JD]': Time(2017.5, format='decimalyear').jd}


# =============================================================================
# Define functions
# =============================================================================
def _gaia_table(*args: Any, **kwargs: Any) -> tuple:
    """Return a fake Gaia cone result: the target plus two neighbours.

    :param args: Ignored positional arguments of ``gaia_cone``.
    :param kwargs: Ignored keyword arguments of ``gaia_cone``.
    :return: ``(table, host)``.
    """
    table = Table(dict(
        source_id=[1, 2, 3], ra=[150.0, 150.005, 149.995],
        dec=[20.0, 20.004, 19.996], parallax=[10.0, 1.0, np.nan],
        pmra=[0.0, 1.0, np.nan], pmdec=[0.0, -1.0, np.nan],
        phot_g_mean_mag=[9.0, 14.0, 16.0],
        phot_rp_mean_mag=[8.5, 13.5, 15.5],
        phot_bp_mean_mag=[9.5, 14.5, 16.5]))
    return table, 'fake-gaia'


def _tmass_table(*args: Any, **kwargs: Any) -> tuple:
    """Return a fake 2MASS cone result matching the fake Gaia sources.

    :param args: Ignored positional arguments of ``tmass_cone``.
    :param kwargs: Ignored keyword arguments of ``tmass_cone``.
    :return: ``(table, host)``.
    """
    jdate = Time('2000-05-28').jd
    table = Table(dict(ra=[150.0, 150.005], dec=[20.0, 20.004],
                       j_m=[7.0, 12.5], h_m=[6.5, 12.0], k_m=[6.2, 11.8],
                       jdate=[jdate, jdate]))
    return table, 'fake-2mass'


def _no_dr3(*args: Any, **kwargs: Any) -> Table:
    """Return an empty Gaia DR3 source-id result.

    :param args: Ignored positional arguments of ``gaia_by_source_id``.
    :param kwargs: Ignored keyword arguments of ``gaia_by_source_id``.
    :return: Empty table.
    """
    return Table(names=['source_id', 'ra', 'dec', 'pmra', 'pmdec',
                        'parallax', 'phot_g_mean_mag'])


def _fast_mover_props(**extra: Any) -> Dict[str, Any]:
    """Return a target moving 1 arcsec/yr east, catalogued at 2016.0.

    :param extra: Extra object-table columns.
    :return: Object-table row.
    """
    props = dict(_PROPS, **{'PMRA [mas/yr]': 1000.0,
                            'EPOCH [JD]': Time(2016.0,
                                               format='decimalyear').jd})
    props.update(extra)
    return props


def _fast_mover_epoch_ra() -> float:
    """Return the fast mover's RA at the Gaia DR4 epoch (2017.5).

    :return: RA in degrees.
    """
    return 150.0 + 1.5 / 3600.0 / np.cos(np.deg2rad(20.0))


@pytest.fixture(autouse=True)
def _clear_catalog_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    """Empty the catalogue cache and stub the DR3 motion lookup.

    :param monkeypatch: Fixture replacing the DR3 source-id service.
    :return: None.
    """
    object_finder._CAT_STORE.clear()
    monkeypatch.setattr(finder_services, 'gaia_by_source_id', _no_dr3)


def test_language_keys_exist() -> None:
    """Every ``ARI_*`` message used by the finder modules is defined.

    :return: None.
    """
    keys = set()
    for name in _MODULES:
        text = (_CORE_DIR / name).read_text()
        keys.update(re.findall(r"'(ARI_(?:FINDER|SURVEY)_[A-Z0-9_]+)'",
                               text))
    api_text = Path(data_portal_api_helpers.__file__).read_text()
    keys.update(re.findall(r"'(ARI_FINDER_[A-Z0-9_]+)'", api_text))
    assert keys
    for key in sorted(keys):
        # unknown keys come back as the bare key
        assert str(textentry(key, args=['a'] * 6)) != key, key


def test_hedged_fetch_uses_mirror_when_primary_is_slow() -> None:
    """A slow primary is hedged and the mirror's answer is used.

    :return: None.
    """
    lines: List[str] = []

    def _fetch(url: str, timeout: float) -> str:
        """Primary sleeps; mirror answers immediately."""
        if url.endswith('primary'):
            time.sleep(1.0)
            return 'primary'
        return 'mirror'

    start = time.monotonic()
    outs = finder_services.hedged_fetch(
        'svc', ['https://a/primary', 'https://b/mirror'], _fetch,
        lines.append, 'test', timeout=5, hedge_delay=0.1)
    assert outs == ('mirror', 'https://b/mirror')
    assert time.monotonic() - start < 0.9
    assert any('also trying mirror' in line for line in lines)


def test_hedged_fetch_fails_over_and_raises() -> None:
    """A failing endpoint falls over to the next; all failing raises.

    :return: None.
    """
    def _fetch(url: str, timeout: float) -> str:
        """Fail everywhere except the host named ``good``."""
        if 'good' not in url:
            raise OSError('down')
        return 'ok'

    outs = finder_services.hedged_fetch(
        'svc', ['https://bad/x', 'https://good/x'], _fetch,
        lambda line: None, 'test', hedge_delay=5)
    assert outs[0] == 'ok'
    with pytest.raises(finder_services.ServiceError):
        finder_services.hedged_fetch(
            'svc', ['https://bad/x', 'https://bad2/x'], _fetch,
            lambda line: None, 'test', hedge_delay=5)


@pytest.mark.parametrize('value, expected', [
    ('1991-06-16T07:80:00', '1991-06-16'),
    ('1991/06/17', '1991-06-17'),
    ('10/07/50', '1950-07-10'),
    ('', None),
    (None, None),
])
def test_parse_plate_date(value: Any, expected: Any) -> None:
    """DSS plate dates from STScI and ESO parse to ISO dates.

    :param value: Raw ``DATE-OBS`` header value.
    :param expected: Expected ISO date or ``None``.
    :return: None.
    """
    assert finder_services.parse_plate_date(value) == expected


def test_seed_image_places_source_at_wcs_position() -> None:
    """A seeded star peaks at the pixel its WCS position maps to.

    :return: None.
    """
    fcfg = object_finder.prepare_finder_config(_FINDER_CFG, ['G'])
    center = SkyCoord(150.0 * uu.deg, 20.0 * uu.deg)
    star = SkyCoord(150.004 * uu.deg, 20.003 * uu.deg)
    sources = dict(ra=np.array([star.ra.deg]),
                   dec=np.array([star.dec.deg]), G=np.array([8.0]))
    image, wcs = object_finder.seed_image(
        sources, fcfg['pixel_scale']['G'], center, fcfg['fwhm']['G'],
        fcfg['fov']['G'], 18, 'G', fcfg['transform_rotate']['G'], True,
        False, fcfg['scale_factor']['G'])
    x_exp, y_exp = wcs.all_world2pix(star.ra.deg, star.dec.deg, 0)
    y_pk, x_pk = np.unravel_index(np.argmax(image), image.shape)
    assert abs(x_pk - float(x_exp)) <= 1.0
    assert abs(y_pk - float(y_exp)) <= 1.0


def test_generate_finder_charts_streams_bands(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """Both bands render, G first, with provenance captions.

    :param monkeypatch: Fixture replacing the network services.
    :return: None.
    """
    monkeypatch.setattr(finder_services, 'gaia_cone', _gaia_table)
    monkeypatch.setattr(finder_services, 'tmass_cone', _tmass_table)
    lines: List[str] = []
    items: List[Dict[str, Any]] = []
    result = object_finder.generate_finder_charts(
        _PROPS, dict(finder=_FINDER_CFG), log_func=lines.append,
        image_func=items.append)
    assert result['success'], result['error']
    assert result['bands'] == ['G', 'J']
    assert [item['band'] for item in items] == ['G', 'J']
    assert 'Gaia DR4' in result['titles'][0]
    assert 'magnitudes: 2MASS' in result['titles'][1]
    log_text = ''.join(lines)
    assert '0.00 arcsec' in log_text
    assert '2/3' in log_text


def test_generate_finder_charts_without_2mass(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """When 2MASS is down the G chart is still produced.

    :param monkeypatch: Fixture replacing the network services.
    :return: None.
    """
    def _down(*args: Any, **kwargs: Any) -> None:
        """Simulate every 2MASS mirror failing."""
        raise finder_services.ServiceError('all 2MASS mirrors down')

    monkeypatch.setattr(finder_services, 'gaia_cone', _gaia_table)
    monkeypatch.setattr(finder_services, 'tmass_cone', _down)
    lines: List[str] = []
    result = object_finder.generate_finder_charts(
        _PROPS, dict(finder=_FINDER_CFG), log_func=lines.append)
    assert result['success']
    assert result['bands'] == ['G']
    assert 'Skipping 2MASS J' in ''.join(lines)


def test_generate_finder_charts_gaia_release_fallback(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """If DR4 is unreachable everywhere, DR3 is used and labelled.

    :param monkeypatch: Fixture replacing the network services.
    :return: None.
    """
    def _gaia(ra: float, dec: float, radius: float, release: str,
              *args: Any, **kwargs: Any) -> tuple:
        """Fail for DR4 only."""
        if release == 'dr4':
            raise finder_services.ServiceError('dr4 down')
        return _gaia_table()

    monkeypatch.setattr(finder_services, 'gaia_cone', _gaia)
    monkeypatch.setattr(finder_services, 'tmass_cone', _tmass_table)
    result = object_finder.generate_finder_charts(
        _PROPS, dict(finder=_FINDER_CFG))
    assert result['success']
    assert 'Gaia DR3' in result['titles'][0]


def test_dr4_sources_without_motion_use_dr3(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """A position-only DR4 target takes its DR3 motion and matches.

    :param monkeypatch: Fixture replacing the network services.
    :return: None.
    """
    def _gaia(*args: Any, **kwargs: Any) -> tuple:
        """DR4 target at its 2017.5 position with no motion."""
        table, host = _gaia_table()
        table['ra'][0] = _fast_mover_epoch_ra()
        table['pmra'][0] = np.nan
        table['pmdec'][0] = np.nan
        return table, host

    def _dr3(source_ids: Any, release: str, *args: Any,
             **kwargs: Any) -> Table:
        """DR3 five-parameter solution of the target at 2016.0."""
        assert release == 'dr3'
        assert 1 in [int(sid) for sid in source_ids]
        return Table(dict(source_id=[1], ra=[150.0], dec=[20.0],
                          pmra=[1000.0], pmdec=[0.0], parallax=[10.0],
                          phot_g_mean_mag=[9.1]))

    monkeypatch.setattr(finder_services, 'gaia_cone', _gaia)
    monkeypatch.setattr(finder_services, 'gaia_by_source_id', _dr3)
    monkeypatch.setattr(finder_services, 'tmass_cone', _tmass_table)
    lines: List[str] = []
    result = object_finder.generate_finder_charts(
        _fast_mover_props(), dict(finder=_FINDER_CFG),
        log_func=lines.append)
    log_text = ''.join(lines)
    assert result['success'], result['error']
    assert 'filled from Gaia DR3' in log_text
    assert 'source 1 is 0.00 arcsec' in log_text
    assert 'object table' not in log_text


def test_target_matched_at_gaia_epoch(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """With no motion anywhere, the target is found at the Gaia epoch.

    :param monkeypatch: Fixture replacing the network services.
    :return: None.
    """
    def _gaia(*args: Any, **kwargs: Any) -> tuple:
        """DR4 target at its 2017.5 position with no motion."""
        table, host = _gaia_table()
        table['ra'][0] = _fast_mover_epoch_ra()
        table['pmra'][0] = np.nan
        table['pmdec'][0] = np.nan
        return table, host

    monkeypatch.setattr(finder_services, 'gaia_cone', _gaia)
    monkeypatch.setattr(finder_services, 'tmass_cone', _tmass_table)
    lines: List[str] = []
    result = object_finder.generate_finder_charts(
        _fast_mover_props(), dict(finder=_FINDER_CFG),
        log_func=lines.append)
    assert result['success'], result['error']
    assert 'Target identified as Gaia DR4 source 1' in ''.join(lines)
    assert 'catalogue epoch' in result['titles'][0]


def test_target_missing_from_gaia_is_drawn(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """A target absent from Gaia is drawn from the object table.

    Without a G magnitude it is drawn at the display limit, and both
    facts are stated in the log and on the panel.

    :param monkeypatch: Fixture replacing the network services.
    :return: None.
    """
    monkeypatch.setattr(finder_services, 'gaia_cone', _gaia_table)
    monkeypatch.setattr(finder_services, 'tmass_cone', _tmass_table)
    props = dict(_PROPS, **{'RA [Deg]': 150.003, 'J_MAG': 11.0})
    lines: List[str] = []
    result = object_finder.generate_finder_charts(
        props, dict(finder=_FINDER_CFG), log_func=lines.append)
    log_text = ''.join(lines)
    assert result['success'], result['error']
    assert 'Target not found in Gaia DR4' in log_text
    assert 'Gaia G: target magnitude (n/a)' in log_text
    assert 'not in Gaia DR4' in result['titles'][0]
    assert 'display limit' in result['titles'][0]
    # the J magnitude is known and bright enough: no clamp note
    assert 'display limit' not in result['titles'][1]
    assert 'Jmag: 11.00' in result['title']


def test_clamp_target_mag_keeps_input() -> None:
    """Clamping brightens only a copy of the target magnitude.

    :return: None.
    """
    sources = dict(G=np.array([np.nan, 25.0, 12.0]))
    lines: List[str] = []
    for index in (0, 1):
        out, note = object_finder._clamp_target_mag(
            sources, index, 'G', 'Gaia G', 18.0, lines.append)
        assert out['G'][index] == pytest.approx(15.5)
        assert note
    out, note = object_finder._clamp_target_mag(
        sources, 2, 'G', 'Gaia G', 18.0, lines.append)
    assert out is sources and not note
    assert np.isnan(sources['G'][0]) and sources['G'][1] == 25.0


def test_generate_survey_images_groups_and_dates(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """Survey panels keep order, carry dates, and skip no-coverage.

    :param monkeypatch: Fixture replacing the network services.
    :return: None.
    """
    def _dss(series: str, ra: float, dec: float, size: float,
             *args: Any, **kwargs: Any) -> tuple:
        """Return a noise plate with a simple TAN WCS and a plate date."""
        geom = survey_images._wide_geometry(
            SkyCoord(ra * uu.deg, dec * uu.deg), size * 60.0)
        rng = np.random.default_rng(1)
        image = rng.normal(size=geom['shape'])
        plate = dict(date='1991-06-16', plate_id='A0BG',
                     survey='POSSII-F', host='fake-dss')
        return image, geom['wcs'], plate

    def _hips(hips_id: str, wcs: Any, shape: tuple,
              *args: Any, **kwargs: Any) -> np.ndarray:
        """Return noise for 2MASS and NaNs (no coverage) for PS1."""
        if 'PanSTARRS' in hips_id:
            return np.full(shape, np.nan)
        return np.random.default_rng(2).normal(size=shape)

    monkeypatch.setattr(finder_services, 'dss_plate', _dss)
    monkeypatch.setattr(finder_services, 'hips_cutout', _hips)
    monkeypatch.setattr(finder_services, 'tmass_cone', _tmass_table)
    lines: List[str] = []
    result = survey_images.generate_survey_images(
        _PROPS, dict(finder=_FINDER_CFG), log_func=lines.append)
    assert result['success'], result['error']
    assert result['bands'] == ['DSS2_RED', '2MASS_J', 'DSS2_RED']
    assert result['groups'] == ['target', 'target', 'wide']
    assert result['titles'][0].endswith('1991-06-16')
    assert result['titles'][1].endswith('2000-05-28')
    assert 'no survey coverage' in ''.join(lines)


def test_survey_stream_endpoint_emits_events(
        app: Flask, client: FlaskClient,
        monkeypatch: pytest.MonkeyPatch) -> None:
    """The SSE endpoint sends a first log line, images, and a result.

    :param app: Isolated ARI application fixture.
    :param client: Flask client for the isolated application.
    :param monkeypatch: Fixture replacing context and generator.
    :return: None.
    """
    ctx = dict(instrument='SPIROU', profile_id='p', profile_data={},
               objname='TESTSTAR', obj_props=_PROPS,
               preset=dict(finder=_FINDER_CFG))

    def _fake_generator(obj_props: Dict[str, Any], preset: Dict[str, Any],
                        log_func: Any = None,
                        image_func: Any = None) -> Dict[str, Any]:
        """Emit one log line and one image, then finish."""
        log_func('[survey] working\n')
        image_func(dict(image='AAAA', band='DSS2_RED', group='target',
                        title='DSS2 red | 1991-06-16'))
        return dict(success=True, images=['AAAA'], bands=['DSS2_RED'],
                    titles=['DSS2 red | 1991-06-16'], groups=['target'],
                    title='TESTSTAR', error='')

    monkeypatch.setattr(data_portal_api_helpers, '_image_set_context',
                        lambda app_obj: (True, ctx))
    monkeypatch.setattr(data_portal_api_helpers, '_image_set_generator',
                        lambda section: _fake_generator)
    response = client.get('/api/data-portal/survey-images-stream'
                          '?profile_id=p&objname=TESTSTAR&_ts=1')
    body = response.get_data(as_text=True)
    events = [json.loads(chunk[len('data: '):])
              for chunk in body.split('\n\n')
              if chunk.startswith('data: ')]
    assert response.mimetype == 'text/event-stream'
    assert body.startswith(': ')
    assert events[0]['type'] == 'log'
    assert 'Request received' in events[0]['text']
    types = [evt['type'] for evt in events[1:]]
    assert types == ['log', 'log', 'image', 'done']
    assert 'Loading chart modules' in events[1]['text']
    assert events[-1]['result']['groups'] == ['target']


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
