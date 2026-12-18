#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO RI - Redundant network access for finder charts and survey images.

Every external service used by the finder pages is reached through an
ordered list of equivalent endpoints (main server then mirrors).  Queries
are *hedged*: the first endpoint is tried, and if it has not answered
within a short delay (or fails) the next mirror is started in parallel.
The first successful answer wins, so a slow or dead server costs at most
the hedge delay instead of hanging the request.

Services:

- Gaia archive TAP (``drs_astrometrics.GAIA_TAPS``: ESA, then the ARI
  Heidelberg mirror)
- 2MASS point sources (IRSA cone search, IRSA TAP, VizieR CDS/CfA)
- SIMBAD TAP (main server and mirrors from ``drs_simbad``)
- HiPS cutouts through hips2fits (CDS alasky and its u-strasbg alias)
- Digitized Sky Survey plates (STScI, then ESO)

Created on 2026-12-17

@author: cook
"""
from __future__ import annotations

import concurrent.futures as futures
import io
import json
import re
import time
import warnings
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import requests
from astropy.io import fits
from astropy.table import Table
from astropy.wcs import WCS

from apero.core import drs_astrometrics
from aperocore.core import drs_simbad
from aperocore.drs_lang import textentry
from apero_ri.base import base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_ri.core.finder_services'
__PACKAGE__ = base.__PACKAGE__
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
__release__ = base.__release__
# Identify ARI politely to the public archives.
USER_AGENT = 'apero-ri-finder/1.0'
# Connect timeout (s): a dead host must fail fast so the mirror starts.
CONNECT_TIMEOUT = 5.0
# Seconds before a slow endpoint is hedged with the next mirror.
HEDGE_DELAY = 6.0
# noinspection SqlNoDataSourceInspection,SqlDialectInspection
GAIA_ADQL = (
    'SELECT source_id,ra,dec,parallax,pmra,pmdec,phot_g_mean_mag,'
    'phot_rp_mean_mag,phot_bp_mean_mag FROM {table} WHERE '
    "1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra},{dec},{rad}))")
# 2MASS: IRSA simple cone search is ~20x faster than IRSA TAP.
TMASS_SCS_URL = 'https://irsa.ipac.caltech.edu/SCS'
TMASS_TAP_URL = 'https://irsa.ipac.caltech.edu/TAP/sync'
TMASS_VIZIER_URLS = ['https://vizier.cds.unistra.fr/viz-bin/asu-tsv',
                     'https://vizier.cfa.harvard.edu/viz-bin/asu-tsv']
# noinspection SqlNoDataSourceInspection,SqlDialectInspection
TMASS_ADQL = (
    'SELECT ra,dec,j_m,h_m,k_m,jdate FROM fp_psc WHERE '
    "1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra},{dec},{rad}))")
# hips2fits services (CDS alasky and its legacy-domain alias).
HIPS2FITS_URLS = [
    'https://alasky.cds.unistra.fr/hips-image-services/hips2fits',
    'https://alasky.u-strasbg.fr/hips-image-services/hips2fits']
# DSS plate servers: STScI then ESO (same plates, independent hosts).
STSCI_DSS_URL = 'https://archive.stsci.edu/cgi-bin/dss_search'
ESO_DSS_URL = 'https://archive.eso.org/dss/dss/image'
# DSS survey keys on each server, per plate series.
DSS_STSCI_KEYS = dict(dss1_red='poss1_red', dss2_red='poss2ukstu_red',
                      dss2_blue='poss2ukstu_blue', dss2_ir='poss2ukstu_ir')
DSS_ESO_KEYS = dict(dss1_red='DSS1', dss2_red='DSS2-red',
                    dss2_blue='DSS2-blue', dss2_ir='DSS2-infrared')
# noinspection SqlNoDataSourceInspection,SqlDialectInspection
SIMBAD_ADQL = (
    'SELECT TOP 1 b.ra, b.dec, b.pmra, b.pmdec, b.plx_value '
    'FROM basic AS b JOIN ident AS i ON i.oidref = b.oid '
    "WHERE i.id = '{name}'")


# =============================================================================
# Define classes
# =============================================================================
class ServiceError(RuntimeError):
    """Raised when every endpoint for a service has failed."""


# =============================================================================
# Define functions
# =============================================================================
def msg(key: str, *args: Any) -> str:
    """Return a language-database message as plain text.

    :param key: Language-database entry key.
    :param args: Positional values substituted into the entry.
    :return: The formatted message in the active language.
    """
    # Text objects format lazily; str() applies the active language.
    return str(textentry(key, args=list(args)))


def host_of(url: str) -> str:
    """Return host and first path segment of a URL for log lines.

    The path segment distinguishes services sharing one host (e.g.
    ``irsa.ipac.caltech.edu/SCS`` and ``irsa.ipac.caltech.edu/TAP``).

    :param url: Full URL.
    :return: ``host/segment``, or the input when it has no scheme.
    """
    # Keep the host and the first path component only.
    match = re.match(r'^[a-z]+://([^/]+)(/[^/?]*)?', str(url))
    if not match:
        return str(url)
    return match.group(1) + (match.group(2) or '')


def hedged_fetch(service: str, endpoints: Sequence[Any],
                 fetch_one: Callable[[Any, float], Any],
                 log: Callable[[str], None], tag: str,
                 timeout: float = 30.0,
                 hedge_delay: float = HEDGE_DELAY) -> Tuple[Any, Any]:
    """Query equivalent endpoints with hedging and return the first success.

    The first endpoint starts immediately.  When it has not answered
    within ``hedge_delay`` seconds, or fails, the next endpoint is started
    while the earlier one keeps running.  The first successful result is
    returned; remaining requests are abandoned.

    :param service: Human-readable service name for log messages.
    :param endpoints: Ordered endpoints (URLs or small tuples).
    :param fetch_one: Callable ``(endpoint, timeout) -> result`` that
        raises on failure.
    :param log: Callable receiving one log line per event.
    :param tag: Log prefix tag (e.g. ``finder`` or ``survey``).
    :param timeout: Per-endpoint read timeout in seconds.
    :param hedge_delay: Seconds to wait before starting the next mirror.
    :return: ``(result, endpoint)`` from the first successful endpoint.
    :raises ServiceError: If every endpoint fails.
    """
    # One worker per endpoint so hedged requests genuinely overlap.
    pool = futures.ThreadPoolExecutor(max_workers=max(1, len(endpoints)))
    pending: Dict[Any, Tuple[Any, float]] = dict()
    errors: List[str] = []
    next_idx = 0

    def _launch() -> None:
        """Start the next endpoint and record its start time."""
        nonlocal next_idx
        endpoint = endpoints[next_idx]
        next_idx += 1
        log(msg('ARI_FINDER_LOG_QUERY', tag, service,
                host_of(_endpoint_url(endpoint)), int(timeout)))
        future = pool.submit(fetch_one, endpoint, timeout)
        pending[future] = (endpoint, time.monotonic())

    try:
        _launch()
        while pending:
            # Only wait for the hedge delay while mirrors remain unused.
            more = next_idx < len(endpoints)
            wait_for = hedge_delay if more else None
            done, _ = futures.wait(list(pending), timeout=wait_for,
                                   return_when=futures.FIRST_COMPLETED)
            if not done:
                # The running endpoint is slow: start the next mirror too.
                slow_ep = list(pending.values())[-1][0]
                log(msg('ARI_FINDER_LOG_MIRROR', tag, service,
                        host_of(_endpoint_url(slow_ep)),
                        host_of(_endpoint_url(endpoints[next_idx]))))
                _launch()
                continue
            for future in done:
                endpoint, start = pending.pop(future)
                elapsed = '{0:.1f}'.format(time.monotonic() - start)
                try:
                    result = future.result()
                except Exception as exc:  # noqa: BLE001
                    # Record the failure and fall through to the mirrors.
                    errors.append('{0}: {1}'.format(
                        host_of(_endpoint_url(endpoint)), exc))
                    log(msg('ARI_FINDER_LOG_QUERY_FAIL', tag, service,
                            host_of(_endpoint_url(endpoint)), elapsed,
                            _short_error(exc)))
                    continue
                log(msg('ARI_FINDER_LOG_QUERY_OK', tag, service,
                        host_of(_endpoint_url(endpoint)), elapsed))
                return result, endpoint
            # Everything running has failed: start the next mirror now.
            if not pending and next_idx < len(endpoints):
                _launch()
    finally:
        # Never block on abandoned (slow) mirrors.
        pool.shutdown(wait=False, cancel_futures=True)
    raise ServiceError('; '.join(errors) or service)


def _endpoint_url(endpoint: Any) -> str:
    """Return the URL part of an endpoint description.

    :param endpoint: URL string or tuple whose first item is the URL.
    :return: URL string.
    """
    # Some services pair the URL with a per-server parameter.
    if isinstance(endpoint, (tuple, list)):
        return str(endpoint[0])
    return str(endpoint)


def _short_error(exc: BaseException) -> str:
    """Return a one-line, bounded error description.

    :param exc: Exception raised by a request.
    :return: Error text of at most 160 characters.
    """
    # Long HTML error pages must not flood the console.
    text = ' '.join(str(exc).split())
    return text[:160] or type(exc).__name__


def _get(url: str, params: Dict[str, Any], timeout: float,
         post: bool = False) -> requests.Response:
    """Issue one HTTP request with bounded connect and read timeouts.

    :param url: Endpoint URL.
    :param params: Query or form parameters.
    :param timeout: Read timeout in seconds.
    :param post: Send parameters as a form POST instead of a GET.
    :return: Successful response object.
    :raises requests.RequestException: On network or HTTP errors.
    """
    # The connect timeout is short so a dead host fails over quickly.
    kwargs = dict(timeout=(CONNECT_TIMEOUT, timeout),
                  headers={'User-Agent': USER_AGENT})
    if post:
        response = requests.post(url, data=params, **kwargs)
    else:
        response = requests.get(url, params=params, **kwargs)
    response.raise_for_status()
    return response


def _read_csv(content: bytes, delimiter: str = ',') -> Table:
    """Parse CSV/TSV bytes from a TAP or cone-search service.

    :param content: Raw response body.
    :param delimiter: Column delimiter.
    :return: Parsed table (possibly empty).
    :raises ValueError: If the body is an HTML error page.
    """
    # Some services answer errors with an HTML page and status 200.
    head = content[:300].lower()
    if b'<html' in head or b'<!doctype' in head:
        raise ValueError('HTML error page instead of a table')
    text = content.decode('utf-8', errors='replace')
    # An empty result is a header line only.
    if len(text.strip().splitlines()) < 2:
        names = text.strip().split(delimiter) if text.strip() else []
        return Table(names=names)
    return Table.read(text, format='ascii.csv', delimiter=delimiter,
                      fast_reader=False)


# -----------------------------------------------------------------------------
# Gaia
# -----------------------------------------------------------------------------
def gaia_cone(ra: float, dec: float, radius_deg: float, release: str,
              log: Callable[[str], None], tag: str,
              timeout: float = 30.0) -> Tuple[Table, str]:
    """Run a Gaia cone query on the archive and its mirror.

    :param ra: Cone centre right ascension (deg).
    :param dec: Cone centre declination (deg).
    :param radius_deg: Cone radius (deg).
    :param release: Normalized Gaia release key (e.g. ``dr4``).
    :param log: Callable receiving progress lines.
    :param tag: Log prefix tag.
    :param timeout: Per-endpoint read timeout in seconds.
    :return: ``(table, host)`` with the Gaia rows and answering host.
    :raises ServiceError: If no endpoint answers.
    """
    # Build the ADQL once; ESA and Heidelberg share the table names.
    table_name = drs_astrometrics.GAIA_RELEASE_TABLES[release]
    adql = GAIA_ADQL.format(table=table_name, ra=ra, dec=dec,
                            rad=radius_deg)

    def _one(url: str, tmo: float) -> Table:
        """Query one Gaia TAP endpoint."""
        params = dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv',
                      QUERY=adql)
        return _read_csv(_get(url, params, tmo, post=True).content)

    service = 'Gaia {0}'.format(release.upper())
    # ESA archive first, then the Heidelberg mirror
    table, url = hedged_fetch(service, drs_astrometrics.GAIA_TAPS, _one,
                              log, tag, timeout=timeout)
    return table, host_of(url)


def gaia_by_source_id(source_ids: Sequence[Any], release: str,
                      log: Callable[[str], None], tag: str,
                      timeout: float = 30.0) -> Table:
    """Return Gaia astrometry for specific source ids in one release.

    Used to recover proper motions and parallaxes for sources that a
    newer release only solved with two parameters (position only).

    :param source_ids: Gaia source identifiers (integers or strings).
    :param release: Normalized Gaia release key (e.g. ``dr3``).
    :param log: Callable receiving progress lines.
    :param tag: Log prefix tag.
    :param timeout: Per-endpoint read timeout in seconds.
    :return: Table with source_id, ra, dec, pmra, pmdec, parallax and
        phot_g_mean_mag (sources absent from *release* are omitted).
    :raises ServiceError: If no endpoint answers.
    """
    # integers only: the ids are interpolated into the ADQL
    id_list = ','.join(str(int(sid)) for sid in source_ids)
    table_name = drs_astrometrics.GAIA_RELEASE_TABLES[release]
    adql = ('SELECT source_id,ra,dec,pmra,pmdec,parallax,phot_g_mean_mag '
            'FROM {0} WHERE source_id IN ({1})'.format(table_name, id_list))

    def _one(url: str, tmo: float) -> Table:
        """Query one Gaia TAP endpoint."""
        params = dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv',
                      QUERY=adql)
        return _read_csv(_get(url, params, tmo, post=True).content)

    service = 'Gaia {0} (source ids)'.format(release.upper())
    table, _ = hedged_fetch(service, drs_astrometrics.GAIA_TAPS, _one, log,
                            tag, timeout=timeout)
    return table


# -----------------------------------------------------------------------------
# 2MASS
# -----------------------------------------------------------------------------
def tmass_cone(ra: float, dec: float, radius_deg: float,
               log: Callable[[str], None], tag: str,
               timeout: float = 30.0) -> Tuple[Table, str]:
    """Return 2MASS PSC sources (ra, dec, j_m, h_m, k_m, jdate).

    :param ra: Cone centre right ascension (deg).
    :param dec: Cone centre declination (deg).
    :param radius_deg: Cone radius (deg).
    :param log: Callable receiving progress lines.
    :param tag: Log prefix tag.
    :param timeout: Per-endpoint read timeout in seconds.
    :return: ``(table, host)`` with normalized column names.
    :raises ServiceError: If no endpoint answers.
    """
    # Fastest service first; VizieR copies are the last resort.
    endpoints = [(TMASS_SCS_URL, 'scs'), (TMASS_TAP_URL, 'tap')]
    endpoints += [(url, 'vizier') for url in TMASS_VIZIER_URLS]

    def _one(endpoint: Tuple[str, str], tmo: float) -> Table:
        """Query one 2MASS service and normalize its columns."""
        url, kind = endpoint
        if kind == 'scs':
            params = dict(table='fp_psc', RA=ra, DEC=dec, SR=radius_deg,
                          format='csv')
            table = _read_csv(_get(url, params, tmo).content)
        elif kind == 'tap':
            params = dict(QUERY=TMASS_ADQL.format(ra=ra, dec=dec,
                                                  rad=radius_deg),
                          FORMAT='csv')
            table = _read_csv(_get(url, params, tmo, post=True).content)
        else:
            table = _vizier_2mass(url, ra, dec, radius_deg, tmo)
        # Keep only the columns the finder uses.
        keep = ['ra', 'dec', 'j_m', 'h_m', 'k_m', 'jdate']
        missing = [col for col in keep if col not in table.colnames]
        if missing and len(table) > 0:
            raise ValueError('missing 2MASS columns {0}'.format(missing))
        if len(table) == 0:
            return Table(names=keep)
        return table[keep]

    table, endpoint = hedged_fetch('2MASS', endpoints, _one, log, tag,
                                   timeout=timeout)
    return table, host_of(endpoint[0])


def _vizier_2mass(url: str, ra: float, dec: float, radius_deg: float,
                  timeout: float) -> Table:
    """Query 2MASS PSC (II/246) through a VizieR ASU server.

    :param url: VizieR ``asu-tsv`` endpoint.
    :param ra: Cone centre right ascension (deg).
    :param dec: Cone centre declination (deg).
    :param radius_deg: Cone radius (deg).
    :param timeout: Read timeout in seconds.
    :return: Table with finder column names.
    """
    # Request bare TSV with no header comments for simple parsing.
    params = {'-source': 'II/246/out', '-c': '{0} {1}'.format(ra, dec),
              '-c.rd': radius_deg, '-out.max': 20000, '-out.form': '|',
              '-out': 'RAJ2000,DEJ2000,Jmag,Hmag,Kmag,JD'}
    text = _get(url, params, timeout).content.decode('utf-8', 'replace')
    if '<html' in text[:300].lower():
        raise ValueError('HTML error page instead of a table')
    # Drop comments, the units line, and the dashed separator.
    rows = [line for line in text.splitlines()
            if line.strip() and not line.startswith('#')]
    data = [line.split('\t') for line in rows[3:]]
    names = ['ra', 'dec', 'j_m', 'h_m', 'k_m', 'jdate']
    if not data:
        return Table(names=names)
    columns = list(zip(*data))
    out = Table()
    for name, column in zip(names, columns):
        out[name] = np.array([_to_float(val) for val in column])
    return out


def _to_float(value: str) -> float:
    """Convert a catalogue cell to float, mapping blanks to NaN.

    :param value: Raw cell text.
    :return: Float value or NaN.
    """
    try:
        return float(value)
    except (TypeError, ValueError):
        return float('nan')


# -----------------------------------------------------------------------------
# SIMBAD
# -----------------------------------------------------------------------------
def simbad_resolve(name: str, log: Callable[[str], None], tag: str,
                   timeout: float = 20.0) -> Optional[Dict[str, float]]:
    """Resolve a target name with SIMBAD, failing over across mirrors.

    :param name: Target identifier.
    :param log: Callable receiving progress lines.
    :param tag: Log prefix tag.
    :param timeout: Per-endpoint read timeout in seconds.
    :return: Dict with RA/DEC (deg), PMRA/PMDE (mas/yr), PLX (mas), or
        ``None`` when the name is unknown.
    :raises ServiceError: If no SIMBAD server answers.
    """
    # Escape quotes so the identifier cannot break the ADQL literal.
    adql = SIMBAD_ADQL.format(name=str(name).replace("'", "''"))
    # main server and mirrors, last responding server first
    urls = drs_simbad.ordered_simbad_urls(drs_simbad.SIMBAD_TAP_URLS)

    def _one(url: str, tmo: float) -> Table:
        """Query one SIMBAD TAP server."""
        sync = url.rstrip('/') + '/sync'
        params = dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv',
                      QUERY=adql)
        return _read_csv(_get(sync, params, tmo, post=True).content)

    table, url = hedged_fetch('SIMBAD', urls, _one, log, tag,
                              timeout=timeout)
    # Prefer the answering mirror for the next SIMBAD query.
    drs_simbad.remember_simbad_url(drs_simbad.SIMBAD_TAP_URLS, url)
    if len(table) == 0:
        return None
    row = table[0]
    return dict(RA=_to_float(row['ra']), DEC=_to_float(row['dec']),
                PMRA=_to_float(row['pmra']), PMDE=_to_float(row['pmdec']),
                PLX=_to_float(row['plx_value']))


# -----------------------------------------------------------------------------
# Images
# -----------------------------------------------------------------------------
def hips_cutout(hips_id: str, wcs: WCS, shape: Tuple[int, int],
                log: Callable[[str], None], tag: str, service: str,
                timeout: float = 30.0) -> np.ndarray:
    """Fetch a HiPS survey resampled onto an exact WCS via hips2fits.

    :param hips_id: HiPS identifier (e.g. ``CDS/P/2MASS/J``).
    :param wcs: Target celestial WCS.
    :param shape: Output image shape ``(ny, nx)``.
    :param log: Callable receiving progress lines.
    :param tag: Log prefix tag.
    :param service: Survey label for log lines.
    :param timeout: Per-endpoint read timeout in seconds.
    :return: 2-D float image on ``wcs`` (NaN where not covered).
    :raises ServiceError: If no endpoint answers.
    """
    # hips2fits accepts a JSON WCS header so pixels match our WCS exactly.
    header = wcs.to_header()
    header['NAXIS1'] = int(shape[1])
    header['NAXIS2'] = int(shape[0])
    wcs_json = json.dumps({key: header[key] for key in header})
    params = dict(hips=hips_id, wcs=wcs_json, format='fits')

    def _one(url: str, tmo: float) -> np.ndarray:
        """Fetch the cutout from one hips2fits host."""
        content = _get(url, params, tmo).content
        if not content.startswith(b'SIMPLE'):
            raise ValueError('hips2fits did not return FITS')
        with fits.open(io.BytesIO(content)) as hdul:
            data = np.array(hdul[0].data, dtype=float)
        # Colour HiPS come back as cubes; keep the first plane.
        if data.ndim == 3:
            data = data[0]
        return data

    image, _ = hedged_fetch(service, HIPS2FITS_URLS, _one, log, tag,
                            timeout=timeout)
    return image


def dss_plate(series: str, ra: float, dec: float, size_arcmin: float,
              log: Callable[[str], None], tag: str, service: str,
              timeout: float = 30.0) -> Tuple[np.ndarray, WCS, Dict[str, Any]]:
    """Fetch a DSS plate cutout with its native plate WCS and date.

    :param series: Plate series key (``dss1_red``, ``dss2_red``, ...).
    :param ra: Cutout centre right ascension (deg).
    :param dec: Cutout centre declination (deg).
    :param size_arcmin: Cutout width and height (arcmin).
    :param log: Callable receiving progress lines.
    :param tag: Log prefix tag.
    :param service: Survey label for log lines.
    :param timeout: Per-endpoint read timeout in seconds.
    :return: ``(image, wcs, plate)`` where *plate* holds ``date``
        (``YYYY-MM-DD`` or ``None``), ``plate_id``, ``survey``, ``host``.
    :raises ServiceError: If no plate server answers.
    """
    endpoints = [(STSCI_DSS_URL, 'stsci'), (ESO_DSS_URL, 'eso')]

    def _one(endpoint: Tuple[str, str], tmo: float) -> Tuple[Any, ...]:
        """Fetch the plate cutout from STScI or ESO."""
        url, kind = endpoint
        size = '{0:.2f}'.format(size_arcmin)
        if kind == 'stsci':
            params = dict(v=DSS_STSCI_KEYS[series], r=ra, d=dec,
                          e='J2000', h=size, w=size, f='fits')
        else:
            params = {'ra': ra, 'dec': dec, 'equinox': 'J2000',
                      'x': size, 'y': size,
                      'mime-type': 'application/x-fits',
                      'Sky-Survey': DSS_ESO_KEYS[series]}
        content = _get(url, params, tmo).content
        if not content.startswith(b'SIMPLE'):
            raise ValueError('DSS server did not return FITS')
        with fits.open(io.BytesIO(content)) as hdul:
            data = np.array(hdul[0].data, dtype=float)
            header = hdul[0].header.copy()
        with warnings.catch_warnings():
            # DSS plate-solution headers trigger harmless FITSFixed warnings.
            warnings.simplefilter('ignore')
            plate_wcs = WCS(header)
        plate = dict(date=parse_plate_date(header.get('DATE-OBS')),
                     plate_id=str(header.get('PLATEID', '') or '').strip(),
                     survey=str(header.get('SURVEY', '') or '').strip(),
                     host=host_of(url))
        return data, plate_wcs, plate

    result, _ = hedged_fetch(service, endpoints, _one, log, tag,
                             timeout=timeout)
    return result


def parse_plate_date(value: Any) -> Optional[str]:
    """Parse a DSS ``DATE-OBS`` value to ``YYYY-MM-DD``.

    STScI writes ``YYYY-MM-DDThh:mm:ss`` (with occasionally invalid
    minute fields) while ESO writes ``YYYY/MM/DD`` or ``DD/MM/YY``; only
    the calendar date is kept.

    :param value: Raw header value.
    :return: ISO date string, or ``None`` if unparseable.
    """
    text = str(value or '').strip()
    # ISO-like: YYYY-MM-DD or YYYY/MM/DD (time part ignored).
    match = re.match(r'^(\d{4})[-/](\d{2})[-/](\d{2})', text)
    if match:
        return '{0}-{1}-{2}'.format(*match.groups())
    # Legacy FITS: DD/MM/YY (all DSS plates are 19xx).
    match = re.match(r'^(\d{2})/(\d{2})/(\d{2})$', text)
    if match:
        day, month, year = match.groups()
        return '19{0}-{1}-{2}'.format(year, month, day)
    return None

# =============================================================================
# End of code
# =============================================================================
