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
from typing import Dict, List, Optional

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


# =============================================================================
# Define functions
# =============================================================================
def normalize_gaia_release(release: Optional[str] = None) -> str:
    """Return a supported Gaia release key.

    :param release: Release label such as ``DR4`` or ``Gaia DR2``.
    :return: Normalized key from :data:`GAIA_RELEASE_TABLES`.
    :raises ValueError: If the release is not supported.
    """
    # Accept labels copied from catalogue identifiers and profile YAML files.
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


def query_tap_csv(url: str, adql: str, timeout: int = 30
                  ) -> List[Dict[str, str]]:
    """Run one TAP ADQL query through the synchronous endpoint.

    The direct ``/sync`` request avoids astroquery's job queue and therefore
    does not consume anonymous-user asynchronous job slots.

    :param url: TAP base URL or an existing ``/sync`` endpoint.
    :param adql: ADQL query to execute.
    :param timeout: Request timeout in seconds.
    :return: CSV rows represented as string dictionaries.
    :raises urllib.error.HTTPError: For service errors such as HTTP 429.
    """
    # Normalize the endpoint so callers cannot accidentally create an async
    # UWS job by passing the base TAP URL used elsewhere in APERO.
    endpoint = str(url).rstrip('/')
    if not endpoint.endswith('/sync'):
        endpoint += '/sync'
    params = dict(REQUEST='doQuery', LANG='ADQL', FORMAT='csv',
                  QUERY=adql)
    full_url = endpoint + '?' + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        full_url, headers={'User-Agent': 'apero-gaia/0.7'})
    # Let HTTP and URL errors propagate so callers can distinguish a transient
    # quota failure from a genuine no-row response.
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read().decode('utf-8', errors='replace')
    return list(csv.DictReader(io.StringIO(payload)))


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
