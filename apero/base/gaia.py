#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Shared Gaia release metadata for APERO and APERO RI.

Created on 2026-12-02

@author: cook
"""
import csv
import io
import urllib.parse
import urllib.request
from typing import Dict, List, Optional, Union

import requests

from apero.base import base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.base.gaia'
__INSTRUMENT__ = 'None'
__PACKAGE__ = base.__PACKAGE__
__version__ = base.__version__
__author__ = base.__author__
__date__ = base.__date__
__release__ = base.__release__

# New release-independent queries use DR4 unless a profile overrides it.
GAIA_DEFAULT_RELEASE = 'dr4'
# Official TAP partners in preference order. ARI was verified with DR4 data.
GAIA_TAP_URLS = [
    'https://gea.esac.esa.int/tap-server/tap',
    'https://gaia.ari.uni-heidelberg.de/tap',
]
# Native Gaia Archive table names shared by all source and cone queries.
GAIA_RELEASE_TABLES: Dict[str, str] = dict()
GAIA_RELEASE_TABLES['dr4'] = 'gaiadr4.gaia_source'
GAIA_RELEASE_TABLES['dr3'] = 'gaiadr3.gaia_source'
GAIA_RELEASE_TABLES['edr3'] = 'gaiaedr3.gaia_source'
GAIA_RELEASE_TABLES['dr2'] = 'gaiadr2.gaia_source'
GAIA_RELEASE_TABLES['dr1'] = 'gaiadr1.gaia_source'
# Coordinate propagation must use the epoch belonging to the selected table.
GAIA_RELEASE_EPOCHS: Dict[str, float] = dict()
GAIA_RELEASE_EPOCHS['dr4'] = 2017.5
GAIA_RELEASE_EPOCHS['dr3'] = 2016.0
GAIA_RELEASE_EPOCHS['edr3'] = 2016.0
GAIA_RELEASE_EPOCHS['dr2'] = 2015.5
GAIA_RELEASE_EPOCHS['dr1'] = 2015.0
# DR1 has no BP/RP mean photometry; aliases keep the finder result shape fixed.
GAIA_FINDER_SELECT: Dict[str, str] = dict()
GAIA_FINDER_SELECT['dr4'] = (
    'source_id as source_id,ra,dec,parallax,pmra,pmdec,'
    'phot_g_mean_mag,phot_rp_mean_mag,phot_bp_mean_mag,'
    'phot_g_mean_flux,phot_rp_mean_flux,phot_bp_mean_flux')
GAIA_FINDER_SELECT['dr3'] = GAIA_FINDER_SELECT['dr4']
GAIA_FINDER_SELECT['edr3'] = GAIA_FINDER_SELECT['dr4']
GAIA_FINDER_SELECT['dr2'] = GAIA_FINDER_SELECT['dr4']
GAIA_FINDER_SELECT['dr1'] = (
    'source_id as source_id,ra,dec,parallax,pmra,pmdec,'
    'phot_g_mean_mag,NULL AS phot_rp_mean_mag,'
    'NULL AS phot_bp_mean_mag,phot_g_mean_flux,'
    'NULL AS phot_rp_mean_flux,NULL AS phot_bp_mean_flux')
# VizieR mirrors retain older releases with their historical column names.
GAIA_VIZIER_TABLES: Dict[str, str] = dict()
GAIA_VIZIER_TABLES['dr3'] = '"I/355/gaiadr3"'
GAIA_VIZIER_TABLES['edr3'] = '"I/350/gaiaedr3"'
GAIA_VIZIER_TABLES['dr2'] = '"I/345/gaia2"'
GAIA_VIZIER_TABLES['dr1'] = '"I/337/gaia"'
VIZIER_TAP_URL = 'https://tapvizier.cds.unistra.fr/TAPVizieR/tap'


# =============================================================================
# Define functions
# =============================================================================
def normalize_gaia_release(release: Optional[str] = None) -> str:
    """Return a supported Gaia release key.

    :param release: Release label such as ``DR4`` or ``Gaia DR2``.
    :return: Normalized key from :data:`GAIA_RELEASE_TABLES`.
    :raises ValueError: If the release is not supported.
    """
    # Accept labels copied from catalogue identifiers and profile YAML
    # files.
    release_name = str(release or GAIA_DEFAULT_RELEASE).strip().lower()
    release_name = release_name.replace('gaia', '').replace(' ', '')
    # Reject an unsupported release before a caller constructs an ADQL query.
    if release_name not in GAIA_RELEASE_TABLES:
        supported = ', '.join(GAIA_RELEASE_TABLES)
        raise ValueError('Unsupported Gaia release {0}; use {1}'.format(
            release, supported))
    return release_name


def gaia_release_epoch(release: Optional[str] = None) -> float:
    """Return the reference epoch in Julian years for a Gaia release.

    :param release: Release label accepted by :func:`normalize_gaia_release`.
    :return: Catalogue reference epoch in Julian years.
    """
    # Normalize here so every propagation path accepts the same label forms.
    return GAIA_RELEASE_EPOCHS[normalize_gaia_release(release)]


def query_tap_csv(url: Union[str, List[str]], adql: str, timeout: int = 30,
                  fallbacks: bool = True) -> List[Dict[str, str]]:
    """Run one TAP ADQL query with ordered endpoint failover.

    The direct ``/sync`` request avoids astroquery's job queue and therefore
    does not consume anonymous-user asynchronous job slots.

    :param url: TAP URL or ordered URL list; configured defaults are appended.
    :param adql: ADQL query to execute.
    :param timeout: Request timeout in seconds.
    :param fallbacks: Append the configured official Gaia fallback endpoints.
    :return: CSV rows represented as string dictionaries.
    :raises urllib.error.HTTPError: For service errors such as HTTP 429.
    """
    # Keep a caller-provided primary first, then append official fallbacks.
    requested = [url] if isinstance(url, str) else list(url)
    candidates = requested + GAIA_TAP_URLS if fallbacks else requested
    endpoints: List[str] = []
    for candidate in candidates:
        endpoint = str(candidate).rstrip('/')
        if not endpoint.endswith('/sync'):
            endpoint += '/sync'
        if endpoint not in endpoints:
            endpoints.append(endpoint)
    params = dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv', QUERY=adql)
    body = urllib.parse.urlencode(params).encode('utf-8')
    last_error: Optional[Exception] = None
    # POST is accepted by both ESA and the verified ARI mirror. It also keeps
    # ADQL source IDs out of URLs and avoids any asynchronous job endpoint.
    for endpoint in endpoints:
        request = urllib.request.Request(
            endpoint, data=body, method='POST',
            headers={'User-Agent': 'apero-gaia/0.7'})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = response.read().decode('utf-8', errors='replace')
            # A real TAP CSV has a header; reject partner login/error HTML so
            # it triggers the next endpoint rather than appearing as zero rows.
            if '<html' in payload[:200].lower():
                raise OSError('Gaia TAP endpoint returned HTML')
            return list(csv.DictReader(io.StringIO(payload)))
        except (urllib.error.HTTPError, urllib.error.URLError, OSError) as exc:
            # 429 and transient server/network errors try the next mirror.
            last_error = exc
            continue
    if last_error is not None:
        raise last_error
    raise OSError('No Gaia TAP endpoints configured')


def query_tap_json(url: Union[str, List[str]], adql: str, timeout: int = 120
                   ) -> List[Dict[str, object]]:
    """Run synchronous TAP JSON and reconstruct rows from TAP metadata.

    :param url: TAP endpoint URL or ordered endpoint list.
    :param adql: ADQL query to execute.
    :param timeout: Request timeout in seconds.
    :return: One dictionary per TAP row.
    """
    requested = [url] if isinstance(url, str) else list(url)
    endpoints: List[str] = []
    for candidate in requested:
        endpoint = str(candidate).rstrip('/')
        if not endpoint.endswith('/sync'):
            endpoint += '/sync'
        if endpoint not in endpoints:
            endpoints.append(endpoint)
    last_error: Optional[Exception] = None
    for endpoint in endpoints:
        try:
            response = requests.post(
                endpoint,
                data={'REQUEST': 'doQuery', 'LANG': 'ADQL',
                      'FORMAT': 'json', 'QUERY': adql},
                timeout=timeout)
            response.raise_for_status()
            payload = response.json()
            columns = [item['name'] for item in payload['metadata']]
            rows: List[Dict[str, object]] = []
            for row in payload['data']:
                if isinstance(row, dict):
                    rows.append(dict(row))
                else:
                    rows.append(dict(zip(columns, row)))
            return rows
        except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
            last_error = exc
            continue
    if last_error is not None:
        raise last_error
    raise OSError('No Gaia TAP endpoints configured')


def query_source_id(release: str, source_id: str,
                    timeout: int = 120) -> List[Dict[str, object]]:
    """Resolve a Gaia source ID using native TAP and VizieR fallback.

    :param release: Gaia release label such as ``dr3`` or ``DR4``.
    :param source_id: Decimal Gaia source identifier.
    :param timeout: Per-endpoint request timeout in seconds.
    :return: Normalized PM row dictionaries, or an empty list when not found.
    """
    normalized = normalize_gaia_release(release)
    if normalized == 'dr3':
        join_adql = (
            'SELECT TOP 1 g.source_id as sid, g.ra, g.dec, g.pmra, '
            'g.pmdec as pmde, g.parallax as plx, g.ref_epoch as epoch '
            'FROM gaiadr4.dr3_neighbourhood AS n '
            'JOIN gaiadr4.gaia_source AS g ON g.source_id=n.source_id '
            'WHERE n.dr3_source_id={0}'
        ).format(source_id)
        join_rows = query_tap_json(GAIA_TAP_URLS, join_adql,
                                    timeout=timeout)
        if join_rows:
            join_rows[0]['apero_gaia_release'] = 'dr4'
            return join_rows
        adql = (
            'SELECT TOP 1 source_id as sid, ra, dec, pmra, pmdec as pmde, '
            'parallax as plx, ref_epoch as epoch FROM gaiadr3.gaia_source '
            'WHERE source_id={0}'
        ).format(source_id)
        rows = query_tap_json(GAIA_TAP_URLS, adql, timeout=timeout)
        if rows:
            rows[0]['apero_gaia_release'] = normalized
            return rows
        return []
    if normalized == 'edr3':
        adql = (
            'SELECT TOP 1 source_id as sid, ra, dec, pmra, pmdec as pmde, '
            'parallax as plx, ref_epoch as epoch FROM {0} '
            'WHERE source_id={1}'
        ).format(GAIA_RELEASE_TABLES[normalized], source_id)
        rows = query_tap_json(GAIA_TAP_URLS, adql, timeout=timeout)
        if rows:
            rows[0]['apero_gaia_release'] = normalized
            return rows
        return []
    native_query = (
        'SELECT TOP 1 source_id as sid, ra, dec, pmra, pmdec as pmde, '
        'parallax as plx, ref_epoch as epoch FROM {0} '
        'WHERE source_id={1}'
    ).format(GAIA_RELEASE_TABLES[normalized], source_id)
    rows = query_tap_json(GAIA_TAP_URLS, native_query, timeout=timeout)
    if rows:
        row = rows[0]
        row['apero_gaia_release'] = normalized
        return [row]
    # DR3/EDR3 were handled by their exact source-ID mapping above.
    if normalized in ('dr3', 'edr3'):
        return []
    # VizieR is a source-ID fallback for historical DR1/DR2 rows only.
    table = GAIA_VIZIER_TABLES.get(normalized)
    if table is None:
        return []
    epoch = GAIA_RELEASE_EPOCHS[normalized]
    vizier_query = (
        'SELECT TOP 1 Source as sid, RA_ICRS as ra, DE_ICRS as dec, '
        'pmRA as pmra, pmDE as pmde, Plx as plx, {0} as epoch '
        'FROM {1} WHERE Source={2}'
    ).format(epoch, table, source_id)
    return query_tap_csv(VIZIER_TAP_URL, vizier_query, timeout=timeout,
                          fallbacks=False)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
