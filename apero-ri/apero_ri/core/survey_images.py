#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO RI - Real sky-survey cutouts around a target.

Complements the simulated Gaia finder chart with archival images
(DSS plates, 2MASS, Pan-STARRS1, SkyMapper, AllWISE).  Two groups of
panels are produced:

- ``target``: the same field, pixel grid orientation and instrument
  rotation/flip as the simulated Gaia G chart, so each survey can be
  compared directly with the finder chart.
- ``wide``: a larger north-up/east-left field showing the surroundings,
  with the target-field footprint outlined.

Every panel is labelled with its survey, observation date (exact plate
date for DSS, the 2MASS scan date, or the documented survey date range
for stacked surveys) and server, and marks the target both where it was
at the survey epoch and where it is now (propagated with its proper
motion and parallax).

All downloads run in parallel through
:mod:`apero_ri.core.finder_services` (with mirror failover); panels are
rendered and published as soon as each download completes.

Created on 2026-12-17

@author: cook
"""
from __future__ import annotations

import concurrent.futures as futures
import time
import warnings
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
from astropy import units as uu
from astropy.coordinates import SkyCoord
from astropy.time import Time
from astropy.wcs import WCS
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle
from scipy import ndimage

from apero_ri.base import base
from apero_ri.core import finder_services
from apero_ri.core import object_finder

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.core.survey_images'
__PACKAGE__ = base.__PACKAGE__
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
__release__ = base.__release__
# Log tag for survey console lines.
TAG = 'survey'
# Maximum panel size in pixels (keeps downloads and rendering fast).
MAX_PANEL_PIX = 600
# Default surveys when the instrument profile does not list any.
DEFAULT_SURVEYS = ['DSS1_RED', 'DSS2_RED', '2MASS_J', 'PS1_Z',
                   'SKYMAPPER_R']
DEFAULT_WIDE_SURVEYS = ['DSS2_RED', '2MASS_J']
# Default wide-field size (arcsec).
DEFAULT_WIDE_FOV = 600.0
# Parallel downloads.
MAX_WORKERS = 8
# Minimum fraction of finite pixels for a survey to count as covering.
MIN_COVERAGE = 0.2
# Survey definitions.
#   kind  : 'dss' (plate server, exact plate date) or 'hips' (hips2fits)
#   years : documented observation date range (decimal years); used for
#           labels of stacked surveys and when no exact date is known
#   epoch : '2mass' to take the scan date from the 2MASS catalogue
SURVEY_DEFS: Dict[str, Dict[str, Any]] = dict()
SURVEY_DEFS['DSS1_RED'] = dict(label='DSS1 red (POSS-I E / SERC)',
                               kind='dss', series='dss1_red',
                               years=(1949.0, 1990.0))
SURVEY_DEFS['DSS2_RED'] = dict(label='DSS2 red (POSS-II F / UKST R)',
                               kind='dss', series='dss2_red',
                               hips='CDS/P/DSS2/red',
                               years=(1984.0, 2000.0))
SURVEY_DEFS['DSS2_BLUE'] = dict(label='DSS2 blue (POSS-II J / UKST J)',
                                kind='dss', series='dss2_blue',
                                hips='CDS/P/DSS2/blue',
                                years=(1975.0, 2000.0))
SURVEY_DEFS['DSS2_IR'] = dict(label='DSS2 IR (POSS-II N / UKST I)',
                              kind='dss', series='dss2_ir',
                              years=(1978.0, 2002.0))
SURVEY_DEFS['2MASS_J'] = dict(label='2MASS J', kind='hips',
                              hips='CDS/P/2MASS/J', epoch='2mass',
                              years=(1997.4, 2001.2))
SURVEY_DEFS['2MASS_H'] = dict(label='2MASS H', kind='hips',
                              hips='CDS/P/2MASS/H', epoch='2mass',
                              years=(1997.4, 2001.2))
SURVEY_DEFS['2MASS_K'] = dict(label='2MASS Ks', kind='hips',
                              hips='CDS/P/2MASS/K', epoch='2mass',
                              years=(1997.4, 2001.2))
SURVEY_DEFS['PS1_I'] = dict(label='Pan-STARRS1 i (3pi stack)',
                            kind='hips', hips='CDS/P/PanSTARRS/DR1/i',
                            years=(2010.4, 2014.2))
SURVEY_DEFS['PS1_Z'] = dict(label='Pan-STARRS1 z (3pi stack)',
                            kind='hips', hips='CDS/P/PanSTARRS/DR1/z',
                            years=(2010.4, 2014.2))
SURVEY_DEFS['SKYMAPPER_R'] = dict(label='SkyMapper DR4 r (stack)',
                                  kind='hips',
                                  hips='CDS/P/SkyMapper/DR4/R',
                                  years=(2014.2, 2021.7))
SURVEY_DEFS['ALLWISE_W1'] = dict(label='AllWISE W1 (coadd)', kind='hips',
                                 hips='CDS/P/allWISE/W1',
                                 years=(2010.0, 2011.1))


# =============================================================================
# Define functions
# =============================================================================
def _failure(error: str) -> Dict[str, Any]:
    """Return a failed survey payload.

    :param error: Error message shown to the user.
    :return: Payload dict with ``success=False``.
    """
    return dict(success=False, images=[], bands=[], titles=[], groups=[],
                title='', error=error)


def generate_survey_images(
    obj_props: Dict[str, Any],
    preset: Dict[str, Any],
    log_func: Optional[Callable[[str], None]] = None,
    image_func: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """Download and render archival survey cutouts around a target.

    :param obj_props: Object table row with RA/Dec, proper motion, etc.
    :param preset: Full instrument profile dict (from YAML).
    :param log_func: Optional callable receiving progress lines.
    :param image_func: Optional callable receiving each finished panel
        (``{'image', 'band', 'group', 'title'}``) as it is rendered.
    :return: ``{'success', 'images', 'bands', 'titles', 'groups',
        'title', 'error'}`` with base64 PNG images, sorted by group and
        configured survey order.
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
    bands = finder_cfg.get('BANDS') or list(
        finder_cfg.get('FIELD_OF_VIEW', {}).keys())
    if 'G' not in finder_cfg.get('FIELD_OF_VIEW', {}):
        return _failure(msg('ARI_FINDER_ERR_NO_BANDS'))
    fcfg = object_finder.prepare_finder_config(finder_cfg, bands or ['G'])
    objdict = object_finder.resolve_target(obj_props, _log, TAG)
    if objdict is None:
        name = obj_props.get('OBJNAME', '?')
        return _failure(msg('ARI_FINDER_ERR_NO_COORDS', name))
    now = Time.now()
    now_coords, _ = object_finder.propagate_coords(objdict, now)
    # panel geometries
    target_geom = _target_geometry(fcfg, now_coords)
    wide_fov = float(finder_cfg.get('WIDE_FIELD_OF_VIEW',
                                    DEFAULT_WIDE_FOV))
    wide_geom = _wide_geometry(now_coords, wide_fov)
    jobs = _build_jobs(finder_cfg, _log)
    if not jobs:
        return _failure(msg('ARI_SURVEY_ERR_NO_IMAGES'))
    _log(msg('ARI_SURVEY_LOG_START', TAG, len(jobs)))
    pool = futures.ThreadPoolExecutor(max_workers=MAX_WORKERS)
    # 2MASS scan date for the target (only if a 2MASS image is wanted)
    tmass_fut = None
    if any(SURVEY_DEFS[key].get('epoch') == '2mass' for _, key in jobs):
        tmass_args = [now_coords, now, 60 * uu.arcsec, fcfg['max_pm'],
                      _log, TAG]
        tmass_fut = pool.submit(object_finder.query_2mass_table,
                                *tmass_args)
    # start every download at once
    fut_map = dict()
    for group, key in jobs:
        geom = target_geom if group == 'target' else wide_geom
        fut = pool.submit(_fetch_panel, key, geom, _log)
        fut_map[fut] = (group, key)
    tmass_date = None
    panels: List[Dict[str, Any]] = []
    for fut in futures.as_completed(fut_map):
        group, key = fut_map[fut]
        sdef = SURVEY_DEFS[key]
        try:
            image, info = fut.result()
        except Exception as exc:  # noqa: BLE001
            _log(msg('ARI_FINDER_LOG_SKIP', TAG, sdef['label'],
                     finder_services.msg('ARI_SURVEY_REASON_FAILED',
                                         str(exc)[:200])))
            continue
        if not _has_coverage(image):
            _log(msg('ARI_FINDER_LOG_SKIP', TAG, sdef['label'],
                     msg('ARI_SURVEY_REASON_NO_COVERAGE')))
            continue
        if sdef.get('epoch') == '2mass' and tmass_date is None:
            tmass_date = _tmass_target_date(tmass_fut, objdict, _log)
            info['date'] = tmass_date
        elif sdef.get('epoch') == '2mass':
            info['date'] = tmass_date
        tstart = time.monotonic()
        geom = target_geom if group == 'target' else wide_geom
        panel = _render_panel(key, group, image, geom, info, objdict,
                              now, now_coords, fcfg, target_geom)
        panels.append(panel)
        if image_func is not None:
            image_func(dict(image=panel['image'], band=key, group=group,
                            title=panel['title']))
        _log(msg('ARI_FINDER_LOG_RENDER_DONE', TAG, panel['title'],
                 '{0:.1f}'.format(time.monotonic() - tstart)))
    pool.shutdown(wait=False, cancel_futures=True)
    # stable order: target group first, then configured survey order
    order = {job: it for it, job in enumerate(jobs)}
    panels.sort(key=lambda p: order[(p['group'], p['band'])])
    total = '{0:.1f}'.format(time.monotonic() - t0)
    _log(msg('ARI_FINDER_LOG_DONE', TAG, len(panels), total))
    return dict(success=bool(panels),
                images=[p['image'] for p in panels],
                bands=[p['band'] for p in panels],
                titles=[p['title'] for p in panels],
                groups=[p['group'] for p in panels],
                title=str(objdict['OBJNAME']),
                error='' if panels else msg('ARI_SURVEY_ERR_NO_IMAGES'))


def _build_jobs(finder_cfg: Dict[str, Any],
                log: Callable[[str], None]) -> List[Tuple[str, str]]:
    """Return ``(group, survey_key)`` jobs from the instrument profile.

    :param finder_cfg: Raw ``finder`` section of the instrument profile.
    :param log: Progress logger (unknown keys are reported).
    :return: Ordered list of jobs.
    """
    msg = finder_services.msg
    jobs: List[Tuple[str, str]] = []
    groups = (('target', finder_cfg.get('SURVEYS', DEFAULT_SURVEYS)),
              ('wide', finder_cfg.get('WIDE_SURVEYS',
                                      DEFAULT_WIDE_SURVEYS)))
    for group, keys in groups:
        for key in keys or []:
            key = str(key).strip().upper()
            if key not in SURVEY_DEFS:
                log(msg('ARI_FINDER_LOG_SKIP', TAG, key,
                        msg('ARI_SURVEY_REASON_UNKNOWN')))
                continue
            jobs.append((group, key))
    return jobs


def _target_geometry(fcfg: Dict[str, Any],
                     center: SkyCoord) -> Dict[str, Any]:
    """Return the target-field panel geometry (matches the Gaia G chart).

    :param fcfg: Parsed finder configuration.
    :param center: Target position now.
    :return: Dict with ``wcs``, ``shape``, ``pix_arcsec``, ``fov_arcsec``.
    """
    band = 'G'
    ny, nx = object_finder.field_geometry(fcfg['pixel_scale'][band],
                                          fcfg['fov'][band],
                                          fcfg['scale_factor'][band])
    pix_arcsec = (fcfg['pixel_scale'][band] * uu.pixel).to(uu.arcsec).value
    # coarser pixels when needed: same field, fewer pixels
    factor = max(1.0, max(nx, ny) / MAX_PANEL_PIX)
    shape = (int(round(ny / factor)), int(round(nx / factor)))
    pix_arcsec *= factor
    wcs = object_finder.setup_wcs(
        shape, center, pix_arcsec * uu.arcsec / uu.pixel,
        fcfg['transform_rotate'][band], fcfg['flip_x'].get(band, False),
        fcfg['flip_y'].get(band, False))
    return dict(wcs=wcs, shape=shape, pix_arcsec=pix_arcsec,
                fov_arcsec=max(shape) * pix_arcsec)


def _wide_geometry(center: SkyCoord, fov_arcsec: float) -> Dict[str, Any]:
    """Return a north-up, east-left panel geometry.

    :param center: Target position now.
    :param fov_arcsec: Panel width (arcsec).
    :return: Dict with ``wcs``, ``shape``, ``pix_arcsec``, ``fov_arcsec``.
    """
    npix = MAX_PANEL_PIX
    pix_arcsec = fov_arcsec / npix
    wcs = WCS(naxis=2)
    wcs.wcs.crpix = [npix / 2, npix / 2]
    wcs.wcs.cdelt = [-pix_arcsec / 3600.0, pix_arcsec / 3600.0]
    wcs.wcs.crval = [center.ra.deg, center.dec.deg]
    wcs.wcs.ctype = ['RA---TAN', 'DEC--TAN']
    return dict(wcs=wcs, shape=(npix, npix), pix_arcsec=pix_arcsec,
                fov_arcsec=fov_arcsec)


def _fetch_panel(key: str, geom: Dict[str, Any],
                 log: Callable[[str], None]) -> Tuple[np.ndarray,
                                                      Dict[str, Any]]:
    """Download one survey cutout onto the panel WCS.

    DSS plates come from STScI/ESO with their native plate solution and
    exact plate date, then are resampled onto the panel WCS.  When both
    plate servers fail, a HiPS mosaic of the same survey is used (its
    plate date is then unknown and the survey date range is shown).

    :param key: Survey key in :data:`SURVEY_DEFS`.
    :param geom: Panel geometry.
    :param log: Progress logger.
    :return: ``(image, info)``; *info* holds ``date``, ``host``,
        ``plate_id``, ``survey``.
    """
    msg = finder_services.msg
    sdef = SURVEY_DEFS[key]
    wcs, shape = geom['wcs'], geom['shape']
    if sdef['kind'] == 'dss':
        # plate cutout covering the panel diagonal
        size_arcmin = min(60.0, geom['fov_arcsec'] * 1.45 / 60.0 + 0.5)
        center = wcs.wcs.crval
        try:
            outs = finder_services.dss_plate(
                sdef['series'], float(center[0]), float(center[1]),
                size_arcmin, log, TAG, sdef['label'])
            plate_img, plate_wcs, plate = outs
            return _resample(plate_img, plate_wcs, wcs, shape), plate
        except finder_services.ServiceError as exc:
            if not sdef.get('hips'):
                raise
            log(msg('ARI_SURVEY_LOG_DSS_FALLBACK', TAG, sdef['label'],
                    str(exc)[:160]))
    image = finder_services.hips_cutout(sdef['hips'], wcs, shape, log,
                                        TAG, sdef['label'])
    return image, dict(date=None, host='hips2fits', plate_id='',
                       survey='')


def _resample(image: np.ndarray, src_wcs: WCS, dst_wcs: WCS,
              shape: Tuple[int, int]) -> np.ndarray:
    """Resample an image onto another celestial WCS (cubic spline).

    :param image: Source image.
    :param src_wcs: Source WCS (may include a DSS plate solution).
    :param dst_wcs: Destination WCS.
    :param shape: Destination shape ``(ny, nx)``.
    :return: Resampled image (NaN outside the source).
    """
    ny, nx = shape
    yy, xx = np.mgrid[0:ny, 0:nx]
    ra, dec = dst_wcs.all_pix2world(xx.ravel(), yy.ravel(), 0)
    with warnings.catch_warnings():
        # plate solutions may warn about convergence at the edges
        warnings.simplefilter('ignore')
        sx, sy = src_wcs.all_world2pix(ra, dec, 0)
    out = ndimage.map_coordinates(np.array(image, dtype=float),
                                  [sy, sx], order=3, mode='constant',
                                  cval=np.nan)
    return out.reshape(shape)


def _has_coverage(image: np.ndarray) -> bool:
    """Return True if the survey covers the panel.

    :param image: Panel image.
    :return: Whether enough pixels are finite and non-constant.
    """
    finite = np.isfinite(image)
    if finite.mean() < MIN_COVERAGE:
        return False
    return bool(np.nanstd(image[finite]) > 0)


def _tmass_target_date(tmass_fut: Optional[futures.Future],
                       objdict: Dict[str, Any],
                       log: Callable[[str], None]) -> Optional[str]:
    """Return the 2MASS scan date of the target (``YYYY-MM-DD``).

    :param tmass_fut: Future returned by ``query_2mass_table``.
    :param objdict: Target dict.
    :param log: Progress logger.
    :return: Date string, or ``None`` if unavailable.
    """
    if tmass_fut is None:
        return None
    try:
        table = tmass_fut.result(timeout=object_finder.TMASS_WAIT)
    except Exception as exc:  # noqa: BLE001
        log(finder_services.msg('ARI_FINDER_LOG_2MASS_FAIL', TAG,
                                str(exc)[:160]))
        return None
    if len(table) == 0:
        return None
    # nearest 2MASS source to the target's epoch-2000 position
    pos2000, _ = object_finder.propagate_coords(
        objdict, Time(2000.0, format='jyear'))
    cat = SkyCoord(ra=np.array(table['ra'], dtype=float) * uu.deg,
                   dec=np.array(table['dec'], dtype=float) * uu.deg)
    idx = int(np.argmin(pos2000.separation(cat).arcsec))
    jdate = float(table['jdate'][idx])
    if not np.isfinite(jdate):
        return None
    return Time(jdate, format='jd').iso[:10]


def _date_info(sdef: Dict[str, Any],
               info: Dict[str, Any]) -> Tuple[Time, str]:
    """Return the epoch used for markers and its display text.

    :param sdef: Survey definition.
    :param info: Download info (may contain an exact ``date``).
    :return: ``(epoch, text)``.
    """
    msg = finder_services.msg
    if info.get('date'):
        return Time(info['date']), info['date']
    # stacked survey or unknown plate: documented range, mid-point epoch
    start, end = sdef['years']
    mid = 0.5 * (start + end)
    # whole calendar years of the documented range
    text = msg('ARI_SURVEY_DATE_RANGE', int(start), int(end),
               '{0:.1f}'.format(mid))
    return Time(mid, format='jyear'), text


def _render_panel(key: str, group: str, image: np.ndarray,
                  geom: Dict[str, Any], info: Dict[str, Any],
                  objdict: Dict[str, Any], now: Time,
                  now_coords: SkyCoord, fcfg: Dict[str, Any],
                  target_geom: Dict[str, Any]) -> Dict[str, Any]:
    """Render one survey panel with provenance and target markers.

    :param key: Survey key.
    :param group: ``target`` or ``wide``.
    :param image: Cutout on the panel WCS.
    :param geom: Panel geometry.
    :param info: Download info (date, host, plate id, survey).
    :param objdict: Target dict.
    :param now: Current time.
    :param now_coords: Target position now.
    :param fcfg: Parsed finder configuration.
    :param target_geom: Target-field geometry (outlined on wide panels).
    :return: Dict with ``image`` (base64 PNG), ``band``, ``group``,
        ``title``.
    """
    msg = finder_services.msg
    sdef = SURVEY_DEFS[key]
    wcs, shape = geom['wcs'], geom['shape']
    epoch, date_text = _date_info(sdef, info)
    then_coords, _ = object_finder.propagate_coords(objdict, epoch)
    # robust asinh stretch on the finite pixels
    finite = np.isfinite(image)
    med = np.nanmedian(image)
    mad = np.nanmedian(np.abs(image[finite] - med)) * 1.4826 or 1.0
    scaled = np.arcsinh((image - med) / mad)
    vmin, vmax = np.nanpercentile(scaled, [5.0, 99.8])
    fig = object_finder.new_figure((6.4, 7.2))
    frame = fig.add_subplot(1, 1, 1)
    frame.imshow(scaled, origin='lower', cmap='gray', vmin=vmin,
                 vmax=vmax, interpolation='nearest')
    frame.set_facecolor('black')
    now_color, then_color = 'cyan', 'yellow'
    x_now, y_now = wcs.all_world2pix(now_coords.ra.deg,
                                     now_coords.dec.deg, 0)
    x_then, y_then = wcs.all_world2pix(then_coords.ra.deg,
                                       then_coords.dec.deg, 0)
    marker = 22 if group == 'target' else 14
    frame.plot(x_then, y_then, marker='o', color=then_color,
               ms=marker * 0.7, mfc='none', mew=1.5)
    if np.hypot(x_now - x_then, y_now - y_then) > 3:
        # proper-motion vector from the survey epoch to now; added as an
        # axes patch so it is clipped to the image
        frame.add_patch(FancyArrowPatch((float(x_then), float(y_then)),
                                        (float(x_now), float(y_now)),
                                        arrowstyle='->', color=then_color,
                                        lw=1.2, shrinkA=4, shrinkB=4,
                                        mutation_scale=12))
    inside = (0 <= x_then < shape[1]) and (0 <= y_then < shape[0])
    if not inside:
        # the star had not yet reached this field at the image epoch
        offset = now_coords.separation(then_coords).arcsec
        frame.text(0.5, 0.02,
                   msg('ARI_SURVEY_LABEL_OFFPANEL',
                       '{0:.1f}'.format(epoch.jyear),
                       '{0:.0f}'.format(offset)),
                   transform=frame.transAxes, ha='center', va='bottom',
                   fontsize=8, color=then_color,
                   bbox=dict(facecolor='black', alpha=0.6, lw=0))
    frame.plot(x_now, y_now, marker='+', color=now_color, ms=marker,
               mew=1.5)
    frame.plot(x_now, y_now, marker='o', color=now_color, ms=marker,
               mfc='none', mew=1.5)
    if group == 'target':
        # instrument field of view (same as the simulated chart)
        fov = fcfg['fov']['G'].to(uu.arcsec).value / geom['pix_arcsec']
        rect = Rectangle((shape[1] / 2 - fov[0] / 2,
                          shape[0] / 2 - fov[1] / 2), fov[0], fov[1],
                         linewidth=1.5, edgecolor=now_color,
                         facecolor='none', ls='--')
        frame.add_patch(rect)
        scale_size = fcfg['scale_size']
    else:
        # outline of the target-field panel on the wide field
        ny_t, nx_t = target_geom['shape']
        corners = np.array([[0, 0], [nx_t, 0], [nx_t, ny_t], [0, ny_t]])
        cra, cdec = target_geom['wcs'].all_pix2world(corners[:, 0],
                                                     corners[:, 1], 0)
        px, py = wcs.all_world2pix(cra, cdec, 0)
        frame.add_patch(Polygon(np.column_stack([px, py]), closed=True,
                                fill=False, edgecolor=now_color, lw=1.2,
                                ls='--'))
        scale_size = 60 * uu.arcsec
    compass = geom['fov_arcsec'] / 3600.0 * fcfg['compass_frac']
    object_finder.draw_overlays(frame, wcs, shape, compass, scale_size,
                                geom['pix_arcsec'], now_color)
    frame.set_xlim(0, shape[1])
    frame.set_ylim(0, shape[0])
    title = '{0} | {1}'.format(sdef['label'], date_text)
    frame.set_title(sdef['label'], y=1.0, pad=-14, color=now_color)
    group_label = msg('ARI_SURVEY_GROUP_TARGET' if group == 'target'
                      else 'ARI_SURVEY_GROUP_WIDE')
    fig.suptitle('{0}: {1}'.format(objdict['OBJNAME'], group_label),
                 fontsize=10, color='white')
    # provenance and marker legend
    plate = ''
    if info.get('plate_id'):
        plate = ' ({0} {1})'.format(info.get('survey', ''),
                                    info['plate_id']).replace('( ', '(')
    source_line = msg('ARI_SURVEY_LABEL_SOURCE', sdef['label'] + plate,
                      date_text, info.get('host', ''))
    marker_line = msg('ARI_SURVEY_LABEL_MARKERS',
                      '{0:.1f}'.format(epoch.jyear), now.iso[:10])
    fig.text(0.5, 0.035, source_line, ha='center', va='bottom',
             fontsize=7.5, color='white')
    fig.text(0.5, 0.005, marker_line, ha='center', va='bottom',
             fontsize=7.5, color='white')
    fig.subplots_adjust(left=0.02, right=0.98, top=0.93, bottom=0.07)
    png = object_finder.figure_to_b64(fig, dpi=100)
    return dict(image=png, band=key, group=group, title=title)

# =============================================================================
# End of code
# =============================================================================
