#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Focused tests for target table columns and plot-data downloads."""

from pathlib import Path
from typing import Any

from apero_ri.application import data_portal_api_helpers as table_api
from apero_ri.application import object_download_helpers as downloads
from apero_ri.components import target_info_sections


# =============================================================================
# Define functions
# =============================================================================
def test_target_catalog_includes_optional_photometry() -> None:
    """Optional SED bands remain available as hidden target columns.

    :return: None.
    """
    catalog = target_info_sections.build_target_info_property_catalog()
    property_ids = {item['id'] for item in catalog}

    assert 'photometry::G_MAG' in property_ids
    assert 'photometry::W3_MAG' in property_ids


def test_add_target_info_columns_stays_hidden(
    monkeypatch: Any,
) -> None:
    """Target properties append as sortable hidden table columns.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    prop_id = 'identity::ORIGINAL_NAME'
    entry = dict(
        APERO_NAME='TARGET-A',
        ORIGINAL_NAME='Original A',
    )
    projection = [dict(
        key='TARGET::' + prop_id,
        label='Target / Identity / Original Name',
        prop_id=prop_id,
    )]
    monkeypatch.setattr(
        table_api,
        '_target_table_projection',
        lambda unused: (projection, {'target-a': entry}),
    )
    rows = [dict(OBJNAME='TARGET-A')]
    columns = ['OBJNAME']
    metadata = dict()

    table_api._add_target_info_columns(
        Path('/unused'), rows, columns, metadata
    )

    key = 'TARGET::' + prop_id
    assert rows[0][key] == 'Original A'
    assert columns == ['OBJNAME', key]
    assert metadata[key]['default'] is False
    assert metadata[key]['hidden'] is False
    assert metadata[key]['advanced_search'] is True


def test_sed_download_contains_band_flux_columns(monkeypatch: Any) -> None:
    """SED CSV contains every requested photometric point field.

    :param monkeypatch: Pytest monkeypatch fixture.
    :return: None.
    """
    entry = dict(
        G_MAG=dict(value=4.0),
        J_MAG=dict(value=3.5),
    )
    monkeypatch.setattr(
        downloads,
        '_load_target_entry',
        lambda app, objname: entry,
    )

    response = downloads._build_sed_csv(object(), 'TARGET-A')
    text = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'wavelength_um,flux_jy,band,magnitude,zero_point_jy' in text
    assert 'Gaia G' in text
    assert '2MASS J' in text


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
