#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO RI - Finder chart generation for the data portal.

Builds simulated sky images around a target from a Gaia release (DR4 by
default) with every source propagated to the observation date, plus
2MASS photometry for near-infrared bands.  Images are rendered with
matplotlib and returned as base64-encoded PNGs.

Catalogue access goes through :mod:`apero_ri.core.finder_services`,
which fails over between the main archives and their mirrors.  Each
band is handed to ``image_func`` as soon as it is ready, so the optical
chart appears while the 2MASS query is still running.

Based on apero-drs ``apero.tools.module.ari.ari_find``.

Created on 2026-04-20

@author: cook
"""
from __future__ import annotations

import base64
import concurrent.futures as futures
import importlib
import io
import sys
import threading
import time
import warnings
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
from astropy import units as uu
from astropy.coordinates import Distance, SkyCoord
from astropy.table import Table
from astropy.time import Time
from astropy.wcs import WCS
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, Rectangle
from scipy import signal

from apero.core import drs_astrometrics
from apero_ri.base import base
from apero_ri.core import finder_services

# ============================================================
# Define variables
# ============================================================
__NAME__ = 'apero_ri.core.object_finder'
__PACKAGE__ = base.__PACKAGE__
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
__release__ = base.__release__
# Log tag for the main finder chart console lines.
TAG = 'finder'
# Default Gaia release and reference epoch (decimal year)
GAIA_RELEASE = drs_astrometrics.GAIA_DEFAULT_RELEASE
GAIA_EPOCH = drs_astrometrics.gaia_release_epoch(GAIA_RELEASE)
# Release used when the configured release is unreachable everywhere.
GAIA_FALLBACK_RELEASE = 'dr3'
# 2MASS cross-match radius and nominal catalogue epoch.
TMASS_RADIUS = 2 * uu.arcsec
TMASS_EPOCH = 2000.0
# Proper-motion allowance for 2MASS field stars: the cone is centred on
# the target's own epoch-2000 position, so only field stars need margin.
TMASS_FIELD_PM = 1.0 * uu.arcsec / uu.yr
# Maximum seconds to wait for 2MASS after Gaia has answered.
TMASS_WAIT = 45.0
# Near-infrared bands that need 2MASS photometry.
IR_BANDS = ('J', 'H', 'K')
# Display names for each band.
BAND_LABELS = dict(G='Gaia G', J='2MASS J', H='2MASS H', K='2MASS K')
# Default warning threshold (arcsec) for the target/Gaia offset.
TARGET_MATCH_WARN = 1.0
# Gaia sources without motion that are looked up in DR3 (G limit, count)
DR3_FILL_GMAX = 20.0
DR3_FILL_MAX = 500
# largest G difference (mag) accepted between DR4 and DR3 entries
DR3_FILL_DG = 0.5
# radius (arcsec) for matching the target at the Gaia epoch
TARGET_EPOCH_MATCH = 2.0
# faintest peak (in noise sigma) used to draw the target
TARGET_MIN_SNR = 10.0
# Map of known catalogue sources to their reference epoch
# (decimal year).  Used when the object table does not carry
# an explicit EPOCH column.
_SOURCE_EPOCH_MAP = {
    'gaia dr4': 2017.5,
    'gaia edr3': 2016.0,
    'gaia dr3': 2016.0,
    'gaia dr2': 2015.5,
    'gaia dr1': 2015.0,
    '2mass': 2000.0,
    'hipparcos': 1991.25,
    'simbad': 2000.0,
}
# Fallback when no source is recognised
_DEFAULT_EPOCH_DECYR = GAIA_EPOCH
# ------------------------------------------------------------------
# In-memory catalog cache
# Keyed by rounded query parameters; 24-hour TTL.
# Prevents redundant network round-trips when the same object is
# viewed multiple times or by both the finder and survey sections.
# ------------------------------------------------------------------
_CAT_LOCK = threading.Lock()
_CAT_STORE: Dict[tuple, Any] = {}
_CAT_TTL = 86400.0  # seconds (24 h)


# ============================================================
# Define functions
# ============================================================
def _cat_get(key: Tuple[Any, ...]) -> Any:
    """Return cached catalog data, or None if stale/absent.

    :param key: Cache key tuple.
    :return: Cached value or ``None``.
    """
    with _CAT_LOCK:
        entry = _CAT_STORE.get(key)
    if entry is None:
        return None
    stamp, data = entry
    if time.monotonic() - stamp > _CAT_TTL:
        with _CAT_LOCK:
            _CAT_STORE.pop(key, None)
        return None
    return data


def _cat_put(key: Tuple[Any, ...], data: Any) -> None:
    """Store *data* under *key* in the catalog cache.

    :param key: Cache key tuple.
    :param data: Value to cache.
    :return: None.
    """
    with _CAT_LOCK:
        _CAT_STORE[key] = (time.monotonic(), data)


def _failure(error: str) -> Dict[str, Any]:
    """Return a failed finder payload.

    :param error: Error message shown to the user.
    :return: Payload dict with ``success=False``.
    """
    return dict(success=False, images=[], bands=[], title='',
                titles=[], error=error)


# ============================================================
# Public API
# ============================================================
def generate_finder_charts(
    obj_props: Dict[str, Any],
    preset: Dict[str, Any],
    log_func: Optional[Callable[[str], None]] = None,
    image_func: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """Generate finder chart images for all configured bands.

    :param obj_props: Object table row with RA/Dec, proper motion, etc.
    :param preset: Full instrument profile dict (from YAML).
    :param log_func: Optional callable receiving progress lines for live
        streaming output.
    :param image_func: Optional callable receiving each finished panel
        (``{'image', 'band', 'title'}``) as soon as it is rendered.
    :return: ``{'success', 'images', 'bands', 'titles', 'title',
        'error'}``; each image is a base64-encoded PNG string.
    """
    msg = finder_services.msg

    def _log(text: str) -> None:
        """Send one progress line to the optional caller logger."""
        if log_func is not None:
            log_func(text.rstrip('\n') + '\n')

    t0 = time.monotonic()
    finder_cfg = preset.get('finder')
    if not finder_cfg:
        return _failure(msg('ARI_FINDER_ERR_NO_CONFIG'))
    # resolve bands to plot
    bands = finder_cfg.get('BANDS') or list(
        finder_cfg.get('FIELD_OF_VIEW', {}).keys())
    if not bands:
        return _failure(msg('ARI_FINDER_ERR_NO_BANDS'))
    # resolve the target (object table, else SIMBAD with mirrors)
    objdict = resolve_target(obj_props, _log, TAG)
    if objdict is None:
        name = obj_props.get('OBJNAME', '?')
        return _failure(msg('ARI_FINDER_ERR_NO_COORDS', name))
    fcfg = prepare_finder_config(finder_cfg, bands)
    # propagate coordinates to now
    obs_coords, obs_time = propagate_coords(objdict, Time.now())
    _log(msg('ARI_FINDER_LOG_PROPAGATED', TAG, obs_time.iso[:16],
             _fmt_ra(obs_coords), _fmt_dec(obs_coords)))
    # ---------------------------------------------------------
    # start Gaia and 2MASS together; 2MASS is only awaited later
    # ---------------------------------------------------------
    need_2mass = any(band in IR_BANDS for band in bands)
    tmass_radius = fcfg['radius'].get('J', fcfg['radius']['G'])
    pool = futures.ThreadPoolExecutor(max_workers=2)
    gaia_args = [obs_coords, obs_time, fcfg['radius']['G'],
                 fcfg['max_pm'], fcfg['gaia_release'], _log]
    gaia_fut = pool.submit(get_gaia_sources, *gaia_args)
    tmass_fut = None
    if need_2mass:
        tmass_args = [obs_coords, obs_time, tmass_radius, fcfg['max_pm'],
                      _log]
        tmass_fut = pool.submit(query_2mass_table, *tmass_args)
    try:
        gaia_sources = gaia_fut.result()
    except Exception as exc:  # noqa: BLE001
        pool.shutdown(wait=False, cancel_futures=True)
        _log(msg('ARI_FINDER_ERR_GAIA', str(exc)))
        return _failure(msg('ARI_FINDER_ERR_GAIA', str(exc)))
    release = gaia_sources['release']
    n_gaia = len(gaia_sources['ra'])
    _log(msg('ARI_FINDER_LOG_GAIA_ROWS', TAG, release.upper(), n_gaia))
    if n_gaia == 0:
        pool.shutdown(wait=False, cancel_futures=True)
        return _failure(msg('ARI_FINDER_ERR_GAIA', 'no sources'))
    # report how well the predicted target matches Gaia (accuracy check)
    closest = int(np.argmin(gaia_sources['separation']))
    _report_target_match(gaia_sources, closest, release, finder_cfg, _log)
    # make sure the target is drawn where the marker is
    closest, notes = _ensure_target(gaia_sources, closest, objdict,
                                    obs_coords, obj_props, finder_cfg,
                                    _log)
    # seed primary-target magnitudes from the object table when absent
    for band, key in (('G', 'G_MAG'), ('J', 'J_MAG'), ('H', 'H_MAG'),
                      ('K', 'KS_MAG')):
        _seed_target_mag(gaia_sources, closest, band, obj_props.get(key))
    images: List[str] = []
    titles: List[str] = []
    done_bands: List[str] = []
    render_ctx = dict(fcfg=fcfg, obs_coords=obs_coords, obs_time=obs_time,
                      release=release, objname=objdict['OBJNAME'],
                      closest=closest, notes=notes, log=_log)
    # optical bands first: they only need Gaia
    for band in [b for b in bands if b not in IR_BANDS]:
        _render_band(band, gaia_sources, render_ctx, images, titles,
                     done_bands, image_func, mag_source='Gaia')
    # near-infrared bands once 2MASS arrives
    ir_bands = [b for b in bands if b in IR_BANDS]
    if ir_bands:
        tmass_ok = _apply_2mass(tmass_fut, gaia_sources, obs_coords,
                                obs_time, tmass_radius, fcfg, closest,
                                obj_props, _log)
        for band in ir_bands:
            if not tmass_ok:
                _log(msg('ARI_FINDER_LOG_SKIP', TAG, BAND_LABELS[band],
                         msg('ARI_FINDER_REASON_NO_2MASS')))
                continue
            _render_band(band, gaia_sources, render_ctx, images, titles,
                         done_bands, image_func, mag_source='2MASS')
    pool.shutdown(wait=False, cancel_futures=True)
    total = '{0:.1f}'.format(time.monotonic() - t0)
    _log(msg('ARI_FINDER_LOG_DONE', TAG, len(images), total))
    suptitle = _suptitle(objdict['OBJNAME'], obs_time, obs_coords,
                         gaia_sources, closest)
    return dict(success=bool(images), images=images, bands=done_bands,
                titles=titles, title=suptitle,
                error='' if images else msg('ARI_FINDER_ERR_NO_IMAGES'))


def _render_band(band: str, gaia_sources: Dict[str, Any],
                 ctx: Dict[str, Any], images: List[str],
                 titles: List[str], done_bands: List[str],
                 image_func: Optional[Callable[[Dict[str, Any]], None]],
                 mag_source: str) -> None:
    """Seed, render, and publish one band of the simulated finder chart.

    :param band: Band key (``G``, ``J``, ...).
    :param gaia_sources: Propagated Gaia sources with magnitudes.
    :param ctx: Shared render context (config, coordinates, target
        name and Gaia index, logger).
    :param images: Output list of base64 PNG strings (appended).
    :param titles: Output list of panel captions (appended).
    :param done_bands: Output list of rendered band keys (appended).
    :param image_func: Optional callback for progressive delivery.
    :param mag_source: Catalogue supplying the band magnitudes.
    :return: None.
    """
    msg = finder_services.msg
    fcfg = ctx['fcfg']
    label = BAND_LABELS.get(band, band)
    tstart = time.monotonic()
    ctx['log'](msg('ARI_FINDER_LOG_RENDER', TAG, label))
    sigma_limit = fcfg['sigma_limit'].get(band, 18)
    notes = list(ctx.get('notes', []))
    # never leave the target invisible: draw it at the display limit
    sources, faint_note = _clamp_target_mag(gaia_sources, ctx['closest'],
                                            band, label, sigma_limit,
                                            ctx['log'])
    if faint_note:
        notes.append(faint_note)
    image, wcs = seed_image(
        sources, fcfg['pixel_scale'][band], ctx['obs_coords'],
        fcfg['fwhm'][band], fcfg['fov'][band], sigma_limit, band,
        fcfg['transform_rotate'][band], fcfg['flip_x'].get(band, False),
        fcfg['flip_y'].get(band, False), fcfg['scale_factor'][band])
    # provenance line: catalogue, epochs, and magnitude source
    gaia_epoch = drs_astrometrics.gaia_release_epoch(ctx['release'])
    provenance = msg('ARI_FINDER_LABEL_SIM', ctx['release'].upper(),
                     '{0:.1f}'.format(gaia_epoch),
                     ctx['obs_time'].iso[:10], mag_source)
    provenance = '\n'.join([provenance] + notes)
    # title uses the magnitudes known at render time
    suptitle = _suptitle(ctx['objname'], ctx['obs_time'],
                         ctx['obs_coords'], gaia_sources, ctx['closest'])
    png_b64 = render_map(fcfg, image, wcs, ctx['obs_coords'], label,
                         fcfg['fov'][band], fcfg['pixel_scale'][band],
                         fcfg['scale_factor'][band], suptitle, provenance)
    caption = '{0} | {1}'.format(label, provenance.replace('\n', ' | '))
    images.append(png_b64)
    titles.append(caption)
    done_bands.append(band)
    if image_func is not None:
        image_func(dict(image=png_b64, band=band, title=caption))
    elapsed = '{0:.1f}'.format(time.monotonic() - tstart)
    ctx['log'](msg('ARI_FINDER_LOG_RENDER_DONE', TAG, label, elapsed))


def _apply_2mass(tmass_fut: Optional[futures.Future],
                 gaia_sources: Dict[str, Any], obs_coords: SkyCoord,
                 obs_time: Time, radius: Any, fcfg: Dict[str, Any],
                 closest: int, obj_props: Dict[str, Any],
                 log: Callable[[str], None]) -> bool:
    """Wait for 2MASS and cross-match its photometry onto Gaia sources.

    :param tmass_fut: Future returned by :func:`query_2mass_table`.
    :param gaia_sources: Gaia sources (updated in place).
    :param obs_coords: Target coordinates at the observation date.
    :param obs_time: Observation date.
    :param radius: Field radius used for the 2MASS query.
    :param fcfg: Parsed finder configuration.
    :param closest: Index of the Gaia source nearest the target.
    :param obj_props: Object table row (magnitude fallbacks).
    :param log: Progress logger.
    :return: True if 2MASS magnitudes were applied.
    """
    msg = finder_services.msg
    if tmass_fut is None:
        return False
    try:
        table = tmass_fut.result(timeout=TMASS_WAIT)
    except Exception as exc:  # noqa: BLE001
        reason = str(exc) or msg('ARI_FINDER_REASON_TIMEOUT')
        log(msg('ARI_FINDER_LOG_2MASS_FAIL', TAG, reason))
        return False
    fill_2mass(gaia_sources, table, fcfg['sigma_limit'], fcfg['mag_limit'])
    n_matched = int(np.sum(gaia_sources['tmass_matched']))
    log(msg('ARI_FINDER_LOG_XMATCH', TAG, n_matched,
            len(gaia_sources['ra'])))
    # re-seed target magnitudes when the target itself was unmatched
    for band, key in (('J', 'J_MAG'), ('H', 'H_MAG'), ('K', 'KS_MAG')):
        if not gaia_sources['tmass_matched'][closest]:
            gaia_sources[band][closest] = np.nan
        _seed_target_mag(gaia_sources, closest, band, obj_props.get(key))
    return True


def _seed_target_mag(gaia_sources: Dict[str, Any], closest: int,
                     band: str, seed: Any) -> None:
    """Fill a missing target magnitude from the object table.

    :param gaia_sources: Gaia sources (updated in place).
    :param closest: Index of the target's Gaia counterpart.
    :param band: Band key.
    :param seed: Object-table magnitude (any type).
    :return: None.
    """
    current = gaia_sources[band][closest]
    if np.isfinite(current):
        return
    try:
        value = float(seed)
    except (TypeError, ValueError):
        return
    if np.isfinite(value):
        gaia_sources[band][closest] = value


def _report_target_match(gaia_sources: Dict[str, Any], closest: int,
                         release: str, finder_cfg: Dict[str, Any],
                         log: Callable[[str], None]) -> None:
    """Log the offset between the predicted target and Gaia.

    A large offset means the object-table astrometry (or its epoch) is
    inconsistent with Gaia, so the chart marker may be misplaced.

    :param gaia_sources: Propagated Gaia sources.
    :param closest: Index of the nearest Gaia source.
    :param release: Gaia release used.
    :param finder_cfg: Raw finder configuration.
    :param log: Progress logger.
    :return: None.
    """
    msg = finder_services.msg
    offset = float(gaia_sources['separation'][closest]) * 3600.0
    gmag = gaia_sources['G'][closest]
    gtext = '{0:.2f}'.format(gmag) if np.isfinite(gmag) else 'n/a'
    log(msg('ARI_FINDER_LOG_TARGET_MATCH', TAG, release.upper(),
            gaia_sources['gaia_id'][closest], '{0:.2f}'.format(offset),
            gtext))
    limit = float(finder_cfg.get('TARGET_MATCH_WARN', TARGET_MATCH_WARN))
    if offset > limit:
        log(msg('ARI_FINDER_LOG_TARGET_OFFSET', TAG,
                '{0:.2f}'.format(offset), '{0:g}'.format(limit)))


def _ensure_target(gaia_sources: Dict[str, Any], closest: int,
                   objdict: Dict[str, Any], obs_coords: SkyCoord,
                   obj_props: Dict[str, Any], finder_cfg: Dict[str, Any],
                   log: Callable[[str], None]) -> Tuple[int, List[str]]:
    """Make sure the target is drawn at its predicted position.

    When no Gaia source lies near the predicted position today, the
    target is looked for at the Gaia epoch (its catalogue astrometry
    propagated back).  A match there means Gaia lacks (or disagrees on)
    the motion, so the source is moved to the predicted position.  With
    no match the target is added from the object table, so the chart
    never shows an empty marker without saying why.

    :param gaia_sources: Propagated Gaia sources (updated in place).
    :param closest: Index of the Gaia source nearest the prediction.
    :param objdict: Target astrometry from :func:`build_objdict`.
    :param obs_coords: Predicted target position now.
    :param obj_props: Object table row (magnitudes).
    :param finder_cfg: Raw finder configuration.
    :param log: Progress logger.
    :return: ``(index, notes)`` with the target's index and the panel
        notes to show.
    """
    msg = finder_services.msg
    release = gaia_sources['release']
    offset = float(gaia_sources['separation'][closest]) * 3600.0
    limit = float(finder_cfg.get('TARGET_MATCH_WARN', TARGET_MATCH_WARN))
    if offset <= limit:
        return closest, []
    # target position at the Gaia epoch from the object-table astrometry
    gaia_time = Time(gaia_sources['epoch'], format='decimalyear')
    epoch_coords, _ = propagate_coords(objdict, gaia_time)
    cat = SkyCoord(ra=gaia_sources['ra_gaia'] * uu.deg,
                   dec=gaia_sources['dec_gaia'] * uu.deg, frame='icrs')
    epoch_sep = np.array(epoch_coords.separation(cat).arcsec)
    epoch_sep[~np.isfinite(epoch_sep)] = np.inf
    best = int(np.argmin(epoch_sep))
    plx = objdict['PLX'] if objdict['PLX'] > 0 else np.nan
    astrometry = dict(ra=obs_coords.ra.deg, dec=obs_coords.dec.deg,
                      ra_gaia=epoch_coords.ra.deg,
                      dec_gaia=epoch_coords.dec.deg, pmra=objdict['PMRA'],
                      pmdec=objdict['PMDE'], parallax=plx, separation=0.0)
    if epoch_sep[best] <= TARGET_EPOCH_MATCH:
        for key, value in astrometry.items():
            gaia_sources[key][best] = value
        log(msg('ARI_FINDER_LOG_TARGET_EPOCH', TAG, release.upper(),
                gaia_sources['gaia_id'][best],
                '{0:.2f}'.format(epoch_sep[best])))
        return best, [msg('ARI_FINDER_LABEL_TARGET_EPOCH')]
    # not in Gaia: add the target from the object table
    row = dict(astrometry, gaia_id='object-table', tmass_matched=False,
               Rp=np.nan, Bp=np.nan, G=np.nan, J=np.nan, H=np.nan,
               K=np.nan)
    for key, value in row.items():
        gaia_sources[key] = np.append(gaia_sources[key], value)
    index = len(gaia_sources['ra']) - 1
    for band, key in (('G', 'G_MAG'), ('J', 'J_MAG'), ('H', 'H_MAG'),
                      ('K', 'KS_MAG')):
        _seed_target_mag(gaia_sources, index, band, obj_props.get(key))
    log(msg('ARI_FINDER_LOG_TARGET_INJECTED', TAG, release.upper(),
            '{0:.2f}'.format(offset)))
    return index, [msg('ARI_FINDER_LABEL_TARGET_INJECTED', release.upper())]


def _clamp_target_mag(gaia_sources: Dict[str, Any], closest: int,
                      band: str, label: str, sigma_limit: float,
                      log: Callable[[str], None]
                      ) -> Tuple[Dict[str, Any], str]:
    """Brighten a too-faint (or magnitude-less) target to stay visible.

    :param gaia_sources: Sources with magnitudes (not modified).
    :param closest: Index of the target.
    :param band: Band key.
    :param label: Band label for messages.
    :param sigma_limit: Magnitude giving a 1-sigma peak in this band.
    :param log: Progress logger.
    :return: ``(sources, note)``; *sources* is a shallow copy with the
        target brightened when needed, *note* is empty otherwise.
    """
    msg = finder_services.msg
    draw_limit = sigma_limit - 2.5 * np.log10(TARGET_MIN_SNR)
    mag = float(gaia_sources[band][closest])
    if np.isfinite(mag) and mag <= draw_limit:
        return gaia_sources, ''
    sources = dict(gaia_sources)
    sources[band] = np.array(gaia_sources[band], dtype=float)
    sources[band][closest] = draw_limit
    log(msg('ARI_FINDER_LOG_TARGET_FAINT', TAG, label, _fmt_mag(mag),
            '{0:.2f}'.format(draw_limit)))
    return sources, msg('ARI_FINDER_LABEL_TARGET_FAINT', _fmt_mag(mag))


def _fmt_ra(coords: SkyCoord) -> str:
    """Format RA as sexagesimal hours.

    :param coords: Sky position.
    :return: ``hh:mm:ss.sss`` string.
    """
    return coords.ra.to_string(uu.hourangle, sep=':', precision=3)


def _fmt_dec(coords: SkyCoord) -> str:
    """Format Dec as signed sexagesimal degrees.

    :param coords: Sky position.
    :return: ``+dd:mm:ss.ss`` string.
    """
    return coords.dec.to_string(uu.deg, sep=':', precision=2,
                                alwayssign=True)


def _fmt_mag(value: Any) -> str:
    """Format a magnitude for titles, or ``n/a``.

    :param value: Magnitude value.
    :return: Formatted magnitude.
    """
    try:
        fvalue = float(value)
    except (TypeError, ValueError):
        return 'n/a'
    return 'n/a' if not np.isfinite(fvalue) else '{0:.2f}'.format(fvalue)


def _suptitle(objname: str, obs_time: Time, obs_coords: SkyCoord,
              gaia_sources: Dict[str, Any], closest: int) -> str:
    """Build the figure super-title shared by all simulated panels.

    :param objname: Target name.
    :param obs_time: Observation date the chart is valid for.
    :param obs_coords: Target coordinates at that date.
    :param gaia_sources: Gaia sources with magnitudes.
    :param closest: Index of the target's Gaia counterpart.
    :return: Multi-line title text.
    """
    return (
        'Object: {0}\nDate: {1} UTC\nRA: {2}   Dec: {3}\n'
        'Gmag: {4}   Jmag: {5}'.format(
            objname, obs_time.iso[:19], _fmt_ra(obs_coords),
            _fmt_dec(obs_coords), _fmt_mag(gaia_sources['G'][closest]),
            _fmt_mag(gaia_sources['J'][closest])))


# ============================================================
# Target resolution
# ============================================================
def resolve_target(obj_props: Dict[str, Any], log: Callable[[str], None],
                   tag: str) -> Optional[Dict[str, Any]]:
    """Return target astrometry from the object table, else SIMBAD.

    :param obj_props: Object table row.
    :param log: Progress logger.
    :param tag: Log prefix tag.
    :return: Target dict (see :func:`build_objdict`) or ``None``.
    """
    msg = finder_services.msg
    objdict = build_objdict(obj_props)
    if objdict is not None:
        epoch = Time(objdict['EPOCH'], format='jd').jyear
        log(msg('ARI_FINDER_LOG_OBJECT', tag, objdict['OBJNAME'],
                '{0:.6f}'.format(objdict['RA_DEG']),
                '{0:.6f}'.format(objdict['DEC_DEG']),
                '{0:.2f}'.format(epoch)))
        return objdict
    # no coordinates in the table: resolve the name through SIMBAD
    name = str(obj_props.get('OBJNAME') or '').strip()
    if not name:
        return None
    log(msg('ARI_FINDER_LOG_SIMBAD', tag, name))
    try:
        found = finder_services.simbad_resolve(name, log, tag)
    except finder_services.ServiceError as exc:
        log(msg('ARI_FINDER_LOG_SIMBAD_FAIL', tag, str(exc)))
        return None
    if not found or not np.isfinite(found['RA']):
        log(msg('ARI_FINDER_LOG_SIMBAD_FAIL', tag, name))
        return None
    # SIMBAD positions are ICRS at epoch J2000
    props = dict(OBJNAME=name, RA_DEG=found['RA'], DEC_DEG=found['DEC'],
                 PMRA=found['PMRA'], PMDE=found['PMDE'], PLX=found['PLX'],
                 EPOCH=Time(2000.0, format='jyear').jd)
    props = {key: (0.0 if isinstance(val, float) and not np.isfinite(val)
                   else val) for key, val in props.items()}
    return build_objdict(props)


def build_objdict(obj_props: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Extract needed fields from the object table row.

    The epoch is read from the 'EPOCH [JD]' column added by the
    apero_object_table task (astrom.EPOCH).  If that column is absent we
    fall back to inferring from the RA/Dec source catalogue name.

    :param obj_props: Object table row.
    :return: Dict with OBJNAME, RA_DEG, DEC_DEG, EPOCH (JD), PLX, PMRA,
        PMDE, or ``None`` when RA/Dec are missing.
    """
    ra = _float_or(obj_props, ['RA [Deg]', 'RA_DEG'])
    dec = _float_or(obj_props, ['Dec [Deg]', 'DEC_DEG'])
    if ra is None or dec is None or not np.isfinite(ra + dec):
        return None
    # determine epoch in JD (from the astrom table)
    epoch_jd = _float_or(obj_props, ['EPOCH [JD]', 'EPOCH'])
    if epoch_jd is None or not epoch_jd > 0:
        # fallback: infer from RA/Dec source catalogue
        epoch_jd = _resolve_epoch_jd(obj_props)
    return dict(
        OBJNAME=obj_props.get('OBJNAME', 'Unknown'),
        RA_DEG=ra,
        DEC_DEG=dec,
        EPOCH=epoch_jd,
        PLX=_finite_or_zero(_float_or(obj_props, ['Plx [mas]', 'PLX'])),
        PMRA=_finite_or_zero(_float_or(obj_props,
                                       ['PMRA [mas/yr]', 'PMRA'])),
        PMDE=_finite_or_zero(_float_or(
            obj_props, ['PMDE [mas/yr]', 'PMDE', 'PMDEC [mas/yr]',
                        'PMDEC'])),
    )


def _finite_or_zero(value: Optional[float]) -> float:
    """Return *value* when finite, else 0.

    :param value: Optional float.
    :return: Finite float.
    """
    if value is None or not np.isfinite(value):
        return 0.0
    return float(value)


def _resolve_epoch_jd(obj_props: Dict[str, Any]) -> float:
    """Return the coordinate epoch in Julian Date.

    Priority order:
    1. Explicit 'EPOCH' key (assumed JD).
    2. Infer from 'RA source' / 'Dec source' catalogue name.
    3. Fall back to the configured Gaia epoch since the apero
       astrometric database is Gaia-based.

    :param obj_props: Object table row.
    :return: Epoch as a Julian Date.
    """
    # 1) explicit EPOCH (in JD)
    epoch_val = _float_or(obj_props, ['EPOCH'])
    if epoch_val is not None and epoch_val > 0:
        return epoch_val
    # 2) infer from source catalogue string
    for src_key in ('RA source', 'Dec source'):
        src = obj_props.get(src_key, '')
        if not isinstance(src, str):
            continue
        src_lower = src.strip().lower()
        for pattern, decyr in _SOURCE_EPOCH_MAP.items():
            if pattern in src_lower:
                return Time(decyr, format='decimalyear').jd
    # 3) fallback: Gaia epoch
    return Time(_DEFAULT_EPOCH_DECYR, format='decimalyear').jd


def _float_or(d: Dict[str, Any], keys: List[str]) -> Optional[float]:
    """Return the first valid float among *keys*, or None.

    :param d: Mapping to search.
    :param keys: Candidate keys in priority order.
    :return: Float value or ``None``.
    """
    for k in keys:
        v = d.get(k)
        if v is not None:
            try:
                return float(v)
            except (ValueError, TypeError):
                continue
    return None


def prepare_finder_config(cfg: Dict[str, Any],
                          bands: List[str]) -> Dict[str, Any]:
    """Parse raw YAML finder dict into typed quantities.

    :param cfg: Raw ``finder`` section of the instrument profile.
    :param bands: Bands to be plotted.
    :return: Dict of astropy quantities and scalars used by the finder.
    """
    # field of view per band
    fov: Dict[str, Any] = {}
    for band in cfg.get('FIELD_OF_VIEW', {}):
        raw = cfg['FIELD_OF_VIEW'][band]
        fov[band] = np.array(raw) * uu.arcsec
    # scale factors
    scale_factor: Dict[str, Any] = {}
    sf_cfg = cfg.get('SCALE_FACTOR', {})
    sf_bandname = list(sf_cfg.keys())[0] if sf_cfg else bands[0]
    sf_bandvalue = sf_cfg.get(sf_bandname, 1.5)
    fov_bandvalue = fov.get(
        sf_bandname, np.array([77.6, 77.6]) * uu.arcsec
    )
    for band in fov:
        if band == sf_bandname:
            scale_factor[band] = sf_bandvalue
        else:
            scale_factor[band] = (
                sf_bandvalue * (fov_bandvalue / fov[band])
            )
    # radius
    radius: Dict[str, Any] = {}
    for band in fov:
        sf = scale_factor[band]
        radius[band] = np.max(
            sf * fov[band] / np.sqrt(2)
        )
    # pixel scale
    pixel_scale: Dict[str, float] = {}
    for band, val in cfg.get('PIXEL_SCALE', {}).items():
        pixel_scale[band] = val * uu.arcsec / uu.pixel
    # rotation
    transform_rotate: Dict[str, Any] = {}
    for band, val in cfg.get('TRANSFORM_ROTATE', {}).items():
        transform_rotate[band] = val * uu.deg
    # FWHM
    fwhm: Dict[str, Any] = {}
    for band, val in cfg.get('FWHM', {}).items():
        fwhm[band] = val * uu.arcsec
    # scalar config
    max_pm = cfg.get('MAX_PM', 11) * uu.arcsec / uu.yr
    scale_size = cfg.get('SCALE_SIZE', 10) * uu.arcsec
    compass_frac = cfg.get('COMPASS_FRAC', 0.075)
    flip_x = cfg.get('FLIP_X', {})
    flip_y = cfg.get('FLIP_Y', {})

    return dict(
        fov=fov,
        scale_factor=scale_factor,
        radius=radius,
        pixel_scale=pixel_scale,
        transform_rotate=transform_rotate,
        fwhm=fwhm,
        max_pm=max_pm,
        scale_size=scale_size,
        compass_frac=compass_frac,
        flip_x=flip_x,
        flip_y=flip_y,
        sigma_limit=cfg.get('SIGMA_LIMIT', {}),
        mag_limit=cfg.get('MAG_LIMIT', -1),
        gaia_release=drs_astrometrics.normalize_gaia_release(
            cfg.get('GAIA_RELEASE')),
    )


# ---- coordinate propagation --------------------------------
def propagate_coords(objdata: Dict[str, Any],
                     obs_time: Time) -> Tuple[SkyCoord, Time]:
    """Propagate target coordinates from their catalogue epoch.

    :param objdata: Target dict from :func:`build_objdict`.
    :param obs_time: Date to propagate to.
    :return: ``(coords, obs_time)`` with coords valid at *obs_time*.
    """
    # deal with distance (negative/zero parallax)
    if objdata['PLX'] <= 0:
        distance = None
    else:
        distance = Distance(
            parallax=objdata['PLX'] * uu.mas
        )
    # build SkyCoord at the catalogue epoch
    epoch = Time(objdata['EPOCH'], format='jd')
    coords = SkyCoord(
        ra=objdata['RA_DEG'] * uu.deg,
        dec=objdata['DEC_DEG'] * uu.deg,
        distance=distance,
        pm_ra_cosdec=objdata['PMRA'] * uu.mas / uu.yr,
        pm_dec=objdata['PMDE'] * uu.mas / uu.yr,
        obstime=epoch,
    )
    # propagate to the requested observation time
    delta_time = (obs_time.jd - epoch.jd) * uu.day
    with warnings.catch_warnings(record=True) as _:
        curr_coords = coords.apply_space_motion(
            dt=delta_time
        )
    return curr_coords, obs_time


# ---- Gaia query --------------------------------------------
def get_gaia_sources(coords: SkyCoord, obstime: Time, radius: Any,
                     max_pm: Any, gaia_release: Optional[str] = None,
                     log: Optional[Callable[[str], None]] = None,
                     tag: str = TAG) -> Dict[str, Any]:
    """Query Gaia (with mirror and release fallback) and propagate.

    :param coords: Target position at *obstime*.
    :param obstime: Date the sources are propagated to.
    :param radius: Field radius (angle quantity).
    :param max_pm: Largest proper motion to allow for (angle/time).
    :param gaia_release: Preferred Gaia release key.
    :param log: Optional progress logger.
    :param tag: Log prefix tag.
    :return: Dict of numpy arrays (positions now, Gaia-epoch positions,
        photometry, motions, separation from target) plus ``release``.
    :raises finder_services.ServiceError: If no release is reachable.
    """
    msg = finder_services.msg
    log = log or (lambda text: None)
    release = drs_astrometrics.normalize_gaia_release(gaia_release)
    releases = [release]
    if release != GAIA_FALLBACK_RELEASE:
        releases.append(GAIA_FALLBACK_RELEASE)
    errors = []
    for it, rel in enumerate(releases):
        if it > 0:
            log(msg('ARI_FINDER_LOG_RELEASE_FALLBACK', tag,
                    releases[0].upper(), rel.upper()))
        try:
            table = _query_gaia_table(coords, obstime, radius, max_pm,
                                      rel, log, tag)
        except finder_services.ServiceError as exc:
            errors.append(str(exc))
            continue
        result = _gaia_table_to_sources(table, coords, obstime, rel)
        result['release'] = rel
        return result
    raise finder_services.ServiceError(' | '.join(errors))


def _query_gaia_table(coords: SkyCoord, obstime: Time, radius: Any,
                      max_pm: Any, release: str,
                      log: Callable[[str], None], tag: str) -> Table:
    """Return the raw Gaia cone table for one release (cached).

    :param coords: Target position at *obstime*.
    :param obstime: Date the chart is for.
    :param radius: Field radius (angle quantity).
    :param max_pm: Largest proper motion to allow for.
    :param release: Gaia release key.
    :param log: Progress logger.
    :param tag: Log prefix tag.
    :return: Gaia table.
    """
    msg = finder_services.msg
    gaia_time = Time(drs_astrometrics.gaia_release_epoch(release),
                     format='decimalyear')
    # widen the cone so fast movers are still caught
    delta_time = (obstime.jd - gaia_time.jd) * uu.day
    search = abs(delta_time * max_pm).to(uu.deg)
    radius_deg = (radius.to(uu.deg) + search).value
    key = ('gaia', release, round(coords.ra.deg, 3),
           round(coords.dec.deg, 3), round(radius_deg, 4))
    cached = _cat_get(key)
    if cached is not None:
        log(msg('ARI_FINDER_LOG_CACHE', tag,
                'Gaia {0}'.format(release.upper())))
        return cached
    table, _ = finder_services.gaia_cone(coords.ra.deg, coords.dec.deg,
                                         radius_deg, release, log, tag)
    if release != GAIA_FALLBACK_RELEASE:
        table = _fill_motions_from_dr3(table, release, log, tag)
    _cat_put(key, table)
    return table


def _fill_motions_from_dr3(table: Table, release: str,
                           log: Callable[[str], None], tag: str) -> Table:
    """Recover proper motions for sources a release solved by position.

    Gaia DR4 publishes two-parameter (position-only) solutions for some
    sources, including fast movers such as nearby M dwarfs.  Left with no
    motion they would be drawn where they were at the Gaia epoch, which
    can be many arcsec from where they are now.  Their DR3 five-parameter
    astrometry is propagated to the release epoch and used instead.

    :param table: Raw Gaia cone table for *release*.
    :param release: Gaia release key of *table*.
    :param log: Progress logger.
    :param tag: Log prefix tag.
    :return: Table (a copy when sources were filled).
    """
    msg = finder_services.msg
    if len(table) == 0:
        return table
    pmra = _filled_float(table['pmra'], fill=np.nan)
    gmag = _filled_float(table['phot_g_mean_mag'], fill=np.nan)
    missing = np.where(~np.isfinite(pmra) & (gmag < DR3_FILL_GMAX))[0]
    if len(missing) == 0:
        return table
    missing = missing[np.argsort(gmag[missing])][:DR3_FILL_MAX]
    ids = np.array(table['source_id'])[missing]
    try:
        dr3 = finder_services.gaia_by_source_id(ids, GAIA_FALLBACK_RELEASE,
                                                log, tag)
    except finder_services.ServiceError as exc:
        log(msg('ARI_FINDER_LOG_DR3_FILL_FAIL', tag, str(exc), len(missing),
                release.upper()))
        return table
    # DR3 rows with a full solution, keyed by source id
    if len(dr3) > 0:
        dr3 = dr3[np.isfinite(_filled_float(dr3['pmra'], fill=np.nan))]
    lookup = {int(sid): it for it, sid in enumerate(dr3['source_id'])}
    rows, dr3_rows = [], []
    for row in missing:
        it = lookup.get(int(table['source_id'][row]))
        if it is None:
            continue
        # same star only if the photometry agrees
        if abs(float(dr3['phot_g_mean_mag'][it]) - gmag[row]) > DR3_FILL_DG:
            continue
        rows.append(row)
        dr3_rows.append(it)
    if rows:
        sub = dr3[dr3_rows]
        plx = _filled_float(sub['parallax'], fill=np.nan)
        plx_safe = np.where(~np.isfinite(plx) | (plx <= 0), 1e-6, plx)
        dr3_time = Time(
            drs_astrometrics.gaia_release_epoch(GAIA_FALLBACK_RELEASE),
            format='decimalyear')
        rel_time = Time(drs_astrometrics.gaia_release_epoch(release),
                        format='decimalyear')
        dr3_coords = SkyCoord(
            ra=_filled_float(sub['ra']) * uu.deg,
            dec=_filled_float(sub['dec']) * uu.deg,
            distance=Distance(parallax=plx_safe * uu.mas),
            pm_ra_cosdec=_filled_float(sub['pmra']) * uu.mas / uu.yr,
            pm_dec=_filled_float(sub['pmdec']) * uu.mas / uu.yr,
            obstime=dr3_time, frame='icrs')
        with warnings.catch_warnings(record=True) as _:
            moved = dr3_coords.apply_space_motion(
                dt=(rel_time.jd - dr3_time.jd) * uu.day)
        table = table.copy()
        values = dict(ra=np.array(moved.ra.deg), dec=np.array(moved.dec.deg),
                      pmra=_filled_float(sub['pmra']),
                      pmdec=_filled_float(sub['pmdec']), parallax=plx)
        for col, vals in values.items():
            full = _filled_float(table[col], fill=np.nan)
            full[rows] = vals
            table[col] = full
    log(msg('ARI_FINDER_LOG_DR3_FILL', tag, release.upper(), len(rows),
            len(missing)))
    return table


def _gaia_table_to_sources(table: Table, coords: SkyCoord, obstime: Time,
                           release: str) -> Dict[str, Any]:
    """Convert a Gaia table to propagated numpy arrays.

    :param table: Raw Gaia cone table.
    :param coords: Target position at *obstime*.
    :param obstime: Date to propagate sources to.
    :param release: Gaia release key (sets the catalogue epoch).
    :return: Dict of numpy arrays.
    """
    keys = ['gaia_id', 'ra', 'dec', 'G', 'Rp', 'Bp', 'J', 'H', 'K',
            'ra_gaia', 'dec_gaia', 'pmra', 'pmdec', 'parallax',
            'separation']
    n = len(table)
    if n == 0:
        out = {k: np.array([]) for k in keys}
        out['tmass_matched'] = np.array([], dtype=bool)
        out['epoch'] = drs_astrometrics.gaia_release_epoch(release)
        return out
    gaia_time = Time(drs_astrometrics.gaia_release_epoch(release),
                     format='decimalyear')
    ra_arr = _filled_float(table['ra'], fill=np.nan)
    dec_arr = _filled_float(table['dec'], fill=np.nan)
    # properly fill masked proper motions with 0 (no PM)
    pmra_arr = _filled_float(table['pmra'], fill=0.0)
    pmdec_arr = _filled_float(table['pmdec'], fill=0.0)
    plx_arr = _filled_float(table['parallax'], fill=np.nan)
    # build distances: use tiny parallax for invalid
    bad_plx = ~np.isfinite(plx_arr) | (plx_arr <= 0)
    plx_for_dist = np.where(bad_plx, 1e-6, plx_arr)
    distances = Distance(parallax=plx_for_dist * uu.mas)
    # vectorized SkyCoord + proper motion propagation
    gaia_coords = SkyCoord(
        ra=ra_arr * uu.deg, dec=dec_arr * uu.deg, distance=distances,
        pm_ra_cosdec=pmra_arr * uu.mas / uu.yr,
        pm_dec=pmdec_arr * uu.mas / uu.yr,
        obstime=gaia_time, frame='icrs')
    with warnings.catch_warnings(record=True) as _:
        curr = gaia_coords.apply_space_motion(
            dt=(obstime.jd - gaia_time.jd) * uu.day)
    sep = coords.separation(curr)
    return {
        'gaia_id': np.array(table['source_id']).astype(str),
        'ra': np.array(curr.ra.deg),
        'dec': np.array(curr.dec.deg),
        'G': _filled_float(table['phot_g_mean_mag'], fill=np.nan),
        'Rp': _filled_float(table['phot_rp_mean_mag'], fill=np.nan),
        'Bp': _filled_float(table['phot_bp_mean_mag'], fill=np.nan),
        'J': np.full(n, np.nan),
        'H': np.full(n, np.nan),
        'K': np.full(n, np.nan),
        'tmass_matched': np.zeros(n, dtype=bool),
        'ra_gaia': ra_arr,
        'dec_gaia': dec_arr,
        'pmra': pmra_arr,
        'pmdec': pmdec_arr,
        'parallax': np.where(bad_plx, np.nan, plx_arr),
        'separation': np.array(sep.deg),
        'epoch': gaia_time.decimalyear,
    }


def _filled_float(column: Any, fill: float = 0.0) -> np.ndarray:
    """Convert a (possibly masked) column to a float array.

    Masked / invalid entries are replaced with *fill*.

    :param column: Table column or array.
    :param fill: Replacement for masked or NaN values.
    :return: Float numpy array (a copy).
    """
    arr = np.array(column, dtype=float)
    if hasattr(column, 'mask'):
        mask = np.array(column.mask, dtype=bool)
        if mask.shape == arr.shape:
            arr[mask] = fill
    # also catch any NaN that leaked through
    if np.isnan(fill):
        return arr
    arr[np.isnan(arr)] = fill
    return arr


# ---- 2MASS query -------------------------------------------
def query_2mass_table(obs_coords: SkyCoord, obs_time: Time, radius: Any,
                      max_pm: Any,
                      log: Optional[Callable[[str], None]] = None,
                      tag: str = TAG) -> Table:
    """Query 2MASS covering today's field and the target's 2MASS epoch.

    Field stars barely move, so the field must be searched around the
    target's position *now*; a fast-moving target, however, was observed
    by 2MASS (~2000) somewhere else.  The cone is centred midway between
    both positions with a radius covering the field around each.

    :param obs_coords: Target position at *obs_time*.
    :param obs_time: Observation date.
    :param radius: Field radius (angle quantity).
    :param max_pm: Largest proper motion to allow for (capped at
        :data:`TMASS_FIELD_PM` for field stars).
    :param log: Optional progress logger.
    :param tag: Log prefix tag.
    :return: Table with ra, dec, j_m, h_m, k_m, jdate columns.
    """
    msg = finder_services.msg
    log = log or (lambda text: None)
    tmass_time = Time(TMASS_EPOCH, format='decimalyear')
    dt_2mass = (tmass_time.jd - obs_time.jd) * uu.day
    with warnings.catch_warnings(record=True) as _:
        target_2000 = SkyCoord(obs_coords).apply_space_motion(dt=dt_2mass)
    now_pos = SkyCoord(obs_coords.ra, obs_coords.dec)
    then_pos = SkyCoord(target_2000.ra, target_2000.dec)
    # midpoint between the target now and at the 2MASS epoch
    half_sep = now_pos.separation(then_pos) / 2
    tmass_center = now_pos.directional_offset_by(
        now_pos.position_angle(then_pos), half_sep)
    # field stars faster than TMASS_FIELD_PM are vanishingly rare
    field_pm = min(max_pm, TMASS_FIELD_PM)
    search = abs(dt_2mass * field_pm).to(uu.deg)
    radius_deg = (radius.to(uu.deg) + half_sep.to(uu.deg) + search).value
    key = ('2mass', round(tmass_center.ra.deg, 3),
           round(tmass_center.dec.deg, 3), round(radius_deg, 4))
    cached = _cat_get(key)
    if cached is not None:
        log(msg('ARI_FINDER_LOG_CACHE', tag, '2MASS'))
        return cached
    table, _ = finder_services.tmass_cone(
        tmass_center.ra.deg, tmass_center.dec.deg, radius_deg, log, tag)
    _cat_put(key, table)
    return table


# ---- 2MASS fill --------------------------------------------
def fill_2mass(gaia_sources: Dict[str, Any], table: Table,
               sigma_limit: Dict[str, float], mag_limit: float) -> None:
    """Cross-match Gaia sources with 2MASS photometry (in place).

    Gaia sources are moved back to the mean 2MASS epoch of the field
    before matching, so high proper-motion stars match correctly.

    :param gaia_sources: Gaia sources from :func:`get_gaia_sources`.
    :param table: 2MASS table from :func:`query_2mass_table`.
    :param sigma_limit: Per-band detection limits (mag).
    :param mag_limit: Offset applied to unmatched-source magnitudes.
    :return: None.
    """
    if len(table) == 0 or len(gaia_sources['ra']) == 0:
        return
    jdates = _filled_float(table['jdate'], fill=np.nan)
    jdate_time = Time(float(np.nanmean(jdates)), format='jd')
    tmass_cat_coords = SkyCoord(
        ra=_filled_float(table['ra'], fill=np.nan) * uu.deg,
        dec=_filled_float(table['dec'], fill=np.nan) * uu.deg,
        frame='icrs')
    # propagate Gaia sources to 2MASS epoch in bulk
    gaia_time = Time(gaia_sources['epoch'], format='decimalyear')
    plx_arr = gaia_sources['parallax']
    plx_safe = np.where(~np.isfinite(plx_arr) | (plx_arr <= 0), 1e-6,
                        plx_arr)
    gaia_all = SkyCoord(
        ra=gaia_sources['ra_gaia'] * uu.deg,
        dec=gaia_sources['dec_gaia'] * uu.deg,
        distance=Distance(parallax=plx_safe * uu.mas),
        pm_ra_cosdec=gaia_sources['pmra'] * uu.mas / uu.yr,
        pm_dec=gaia_sources['pmdec'] * uu.mas / uu.yr,
        obstime=gaia_time, frame='icrs')
    with warnings.catch_warnings(record=True) as _:
        jdate_all = gaia_all.apply_space_motion(
            dt=(jdate_time.jd - gaia_time.jd) * uu.day)
    # vectorized cross-match
    idx, sep2d, _ = jdate_all.match_to_catalog_sky(tmass_cat_coords)
    matched = np.array(sep2d <= TMASS_RADIUS)
    gaia_sources['tmass_matched'] = matched
    for band, col in (('J', 'j_m'), ('H', 'h_m'), ('K', 'k_m')):
        # unmatched sources sit just below the display limit
        default = sigma_limit.get(band, 15) + mag_limit
        values = _filled_float(table[col], fill=np.nan)
        gaia_sources[band] = np.where(matched, values[idx], default)


# ---- WCS setup ---------------------------------------------
def setup_wcs(image_shape: Tuple[int, int], cent_coords: SkyCoord,
              pixel_scale: Any, rotation: Any, flip_x: bool,
              flip_y: bool) -> WCS:
    """Build a TAN WCS for the finder chart image.

    :param image_shape: Image shape ``(ny, nx)``.
    :param cent_coords: Sky position at the image centre.
    :param pixel_scale: Pixel scale (angle per pixel).
    :param rotation: Image rotation (angle quantity).
    :param flip_x: Flip the x axis (instrument orientation).
    :param flip_y: Flip the y axis (instrument orientation).
    :return: Celestial WCS.
    """
    naxis2, naxis1 = image_shape
    pix_scale = pixel_scale.to(uu.deg / uu.pixel).value
    wcs = WCS(naxis=2)
    wcs.wcs.crpix = [naxis1 / 2, naxis2 / 2]
    # apply axis flips via cdelt sign
    if flip_y:
        wcs.wcs.cdelt = np.array([pix_scale, -pix_scale])
    elif flip_x:
        wcs.wcs.cdelt = np.array([pix_scale, pix_scale])
    else:
        wcs.wcs.cdelt = np.array([-pix_scale, pix_scale])
    wcs.wcs.crval = [cent_coords.ra.deg, cent_coords.dec.deg]
    wcs.wcs.ctype = ['RA---TAN', 'DEC--TAN']
    # rotation matrix
    cos_r = float(np.cos(rotation))
    sin_r = float(np.sin(rotation))
    wcs.wcs.pc = np.array([[cos_r, -sin_r], [sin_r, cos_r]])
    return wcs


def field_geometry(pixel_scale: Any, field_of_view: Any,
                   scale_factor: float) -> Tuple[int, int]:
    """Return the simulated image size in pixels.

    :param pixel_scale: Pixel scale (angle per pixel).
    :param field_of_view: Instrument field ``[x, y]`` (angle).
    :param scale_factor: Chart size relative to the field.
    :return: ``(npixel_y, npixel_x)``.
    """
    fov_scaled = field_of_view * scale_factor
    pix = (pixel_scale * uu.pixel).to(uu.deg)
    npixel_x = int(fov_scaled[0].to(uu.deg) // pix)
    npixel_y = int(fov_scaled[1].to(uu.deg) // pix)
    return npixel_y, npixel_x


# ---- image seeding -----------------------------------------
def seed_image(gaia_sources: Dict[str, Any], pixel_scale: Any,
               obs_coords: SkyCoord, fwhm: Any, field_of_view: Any,
               sigma_limit: float, band: str, rotation: Any,
               flip_x: bool, flip_y: bool,
               scale_factor: float) -> Tuple[np.ndarray, WCS]:
    """Create a synthetic sky image with Gaussian PSFs.

    Fluxes are deposited bilinearly at each source's sub-pixel position
    and convolved once with the PSF (core plus faint halo) by FFT, which
    is exact in centroid and orders of magnitude faster than evaluating
    every PSF over the full image.

    :param gaia_sources: Propagated sources with magnitudes.
    :param pixel_scale: Pixel scale (angle per pixel).
    :param obs_coords: Image centre (target position now).
    :param fwhm: PSF FWHM (angle).
    :param field_of_view: Instrument field ``[x, y]`` (angle).
    :param sigma_limit: Magnitude giving a 1-sigma peak.
    :param band: Band key in *gaia_sources*.
    :param rotation: Image rotation (angle).
    :param flip_x: Flip the x axis.
    :param flip_y: Flip the y axis.
    :param scale_factor: Chart size relative to the field.
    :return: ``(image, wcs)`` with an arcsinh-stretched image.
    """
    npixel_y, npixel_x = field_geometry(pixel_scale, field_of_view,
                                        scale_factor)
    fwhm_pix = (fwhm.to(uu.arcsec)
                / (pixel_scale * uu.pixel).to(uu.arcsec)).value
    wcs = setup_wcs((npixel_y, npixel_x), obs_coords, pixel_scale,
                    rotation, flip_x, flip_y)
    # Gaussian sigma from FWHM; the halo is three times wider
    ew = fwhm_pix / (2 * np.sqrt(2 * np.log(2)))
    halo_rad = int(np.ceil(6 * 3 * ew))
    # PSF amplitudes from magnitudes
    with np.errstate(over='ignore', invalid='ignore'):
        amp = np.array(10 ** ((sigma_limit - gaia_sources[band]) / 2.5))
    x_src, y_src = wcs.all_world2pix(gaia_sources['ra'],
                                     gaia_sources['dec'], 0)
    # pad so halos of sources just outside the frame still contribute
    pad = halo_rad
    xs = np.array(x_src) + pad
    ys = np.array(y_src) + pad
    ny_pad, nx_pad = npixel_y + 2 * pad, npixel_x + 2 * pad
    keep = (np.isfinite(amp) & np.isfinite(xs) & np.isfinite(ys)
            & (xs >= 0) & (xs < nx_pad - 1)
            & (ys >= 0) & (ys < ny_pad - 1))
    xs, ys, amp = xs[keep], ys[keep], amp[keep]
    # bilinear deposit keeps each centroid exact at sub-pixel level
    deposit = np.zeros((ny_pad, nx_pad))
    x0 = np.floor(xs).astype(int)
    y0 = np.floor(ys).astype(int)
    fx = xs - x0
    fy = ys - y0
    np.add.at(deposit, (y0, x0), amp * (1 - fx) * (1 - fy))
    np.add.at(deposit, (y0, x0 + 1), amp * fx * (1 - fy))
    np.add.at(deposit, (y0 + 1, x0), amp * (1 - fx) * fy)
    np.add.at(deposit, (y0 + 1, x0 + 1), amp * fx * fy)
    # unit-peak PSF kernel: Gaussian core plus 1e-3 halo
    ky, kx = np.mgrid[-halo_rad:halo_rad + 1, -halo_rad:halo_rad + 1]
    r2 = kx ** 2 + ky ** 2
    kernel = (np.exp(-r2 / (2 * ew ** 2))
              + 1e-3 * np.exp(-r2 / (2 * (3 * ew) ** 2)))
    stars = signal.fftconvolve(deposit, kernel, mode='same')
    stars = stars[pad:pad + npixel_y, pad:pad + npixel_x]
    # unit-variance noise background, then arcsinh stretch for display
    rng = np.random.default_rng()
    image = stars + rng.normal(size=(npixel_y, npixel_x))
    return np.arcsinh(image), wcs


# ---- matplotlib rendering ----------------------------------
def draw_overlays(frame: Any, wcs: WCS, shape: Tuple[int, int],
                  compass_len_deg: float, scale_size: Any,
                  pixel_scale_arcsec: float, color: str) -> None:
    """Draw the N/E compass and scale bar on an image axis.

    :param frame: Matplotlib axes holding the image.
    :param wcs: Image WCS.
    :param shape: Image shape ``(ny, nx)``.
    :param compass_len_deg: Compass arm length (deg).
    :param scale_size: Scale bar length (angle quantity).
    :param pixel_scale_arcsec: Image pixel scale (arcsec/pixel).
    :param color: Overlay colour.
    :return: None.
    """
    ny, nx = shape
    # compass anchored near the lower-right corner
    ra_c, dec_c = wcs.all_pix2world(0.85 * nx, 0.15 * ny, 0)
    cos_dec = np.cos(np.radians(float(dec_c)))
    x_c, y_c = wcs.all_world2pix(ra_c, dec_c, 0)
    x_n, y_n = wcs.all_world2pix(ra_c, dec_c + compass_len_deg, 0)
    x_e, y_e = wcs.all_world2pix(ra_c + compass_len_deg / cos_dec,
                                 dec_c, 0)
    arrow_kw = dict(ha='center', va='center', color=color,
                    arrowprops=dict(arrowstyle='<-', color=color,
                                    shrinkA=0.0, shrinkB=0.0))
    frame.annotate('N', (x_c, y_c), (x_n, y_n), **arrow_kw)
    frame.annotate('E', (x_c, y_c), (x_e, y_e), **arrow_kw)
    # scale bar near the lower-left corner
    length = scale_size.to(uu.arcsec).value / pixel_scale_arcsec
    x_s, y_s = 0.1 * nx, 0.1 * ny
    frame.add_patch(FancyArrowPatch((x_s, y_s), (x_s + length, y_s),
                                    arrowstyle='-', shrinkA=0.0,
                                    shrinkB=0.0, capstyle='round',
                                    color=color, linewidth=2))
    frame.text(x_s + 0.5 * length, y_s,
               '{0:g} {1:unicode}'.format(scale_size.value,
                                          scale_size.unit),
               ha='center', va='bottom', color=color)
    frame.set_xticks([])
    frame.set_yticks([])


def new_figure(figsize: Tuple[float, float]) -> Figure:
    """Create a matplotlib figure safely from a worker thread.

    ``Figure()`` inspects ``sys.modules['IPython']``; if another server
    thread is importing IPython at that moment the half-initialised
    module raises ``AttributeError``.  Importing it here blocks on the
    per-module import lock until that import has finished.

    :param figsize: Figure size in inches.
    :return: New figure (object-oriented API, no pyplot state).
    """
    if 'IPython' in sys.modules:
        try:
            importlib.import_module('IPython')
        except Exception:  # noqa: BLE001
            # a broken IPython install must not stop chart rendering
            sys.modules.pop('IPython', None)
    return Figure(figsize=figsize)


def figure_to_b64(fig: Figure, facecolor: str = '#1a1a2e',
                  dpi: int = 100) -> str:
    """Render a matplotlib figure to a base64 PNG string.

    :param fig: Figure created with the object-oriented API.
    :param facecolor: Figure background colour.
    :param dpi: Output resolution.
    :return: Base64-encoded PNG.
    """
    # Agg canvas per figure: safe to use from worker threads.
    FigureCanvasAgg(fig)
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=dpi, bbox_inches='tight',
                facecolor=facecolor)
    return base64.b64encode(buf.getvalue()).decode('ascii')


def render_map(fcfg: Dict[str, Any], image: np.ndarray, wcs: WCS,
               obs_coords: SkyCoord, title: str, field_of_view: Any,
               pixel_scale: Any, scale_factor: float, suptitle: str,
               provenance: str) -> str:
    """Render a simulated finder chart panel to a base64 PNG.

    :param fcfg: Parsed finder configuration.
    :param image: Stretched image from :func:`seed_image`.
    :param wcs: Image WCS.
    :param obs_coords: Target position now.
    :param title: Panel title (band label).
    :param field_of_view: Instrument field ``[x, y]`` (angle).
    :param pixel_scale: Pixel scale (angle per pixel).
    :param scale_factor: Chart size relative to the field.
    :param suptitle: Figure super-title.
    :param provenance: Source and date label drawn under the image.
    :return: Base64-encoded PNG.
    """
    color = 'cyan'
    fig = new_figure((8, 8.6))
    frame = fig.add_subplot(1, 1, 1)
    frame.imshow(image, origin='lower', vmin=np.arcsinh(-3),
                 vmax=np.arcsinh(200), cmap='gist_heat',
                 interpolation='nearest')
    # current position marker
    x_curr, y_curr = wcs.all_world2pix(obs_coords.ra.deg,
                                       obs_coords.dec.deg, 0)
    frame.plot(x_curr, y_curr, marker='o', color=color, ms=30, mfc='none')
    frame.plot(x_curr, y_curr, marker='+', color=color, ms=30, mfc='none')
    # scale factors may be per-axis arrays (non-reference bands)
    compass_deg = (field_of_view * scale_factor)[1].to(uu.deg).value
    pix_arcsec = (pixel_scale * uu.pixel).to(uu.arcsec).value
    draw_overlays(frame, wcs, image.shape,
                  compass_deg * fcfg['compass_frac'], fcfg['scale_size'],
                  pix_arcsec, color)
    # instrument field of view rectangle
    pix = (pixel_scale * uu.pixel).to(uu.deg)
    npixel_x = int(field_of_view[0].to(uu.deg) // pix)
    npixel_y = int(field_of_view[1].to(uu.deg) // pix)
    x0 = image.shape[1] // 2 - npixel_x // 2
    y0 = image.shape[0] // 2 - npixel_y // 2
    frame.add_patch(Rectangle((x0, y0), npixel_x, npixel_y, linewidth=2,
                              edgecolor=color, facecolor='none', ls='--'))
    frame.set_title(title, y=1.0, pad=-14, color=color)
    fig.suptitle(suptitle, fontsize=10, color='white')
    fig.text(0.5, 0.01, provenance, ha='center', va='bottom',
             fontsize=8, color='white')
    nlines = provenance.count('\n') + 1
    fig.tight_layout(rect=(0, 0.01 + 0.02 * nlines, 1, 1))
    return figure_to_b64(fig, dpi=110)

# ============================================================
# End of code
# ============================================================
