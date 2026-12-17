#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Tests for generic progress labels and instrument language overrides."""

from pathlib import Path
from typing import Any

from aperocore.drs_lang import drs_lang
from aperocore.drs_lang.tables import default_text
from aperocore.drs_lang.tables import nirps_ha_text
from aperocore.drs_lang.tables import nirps_he_text


def test_instrument_progress_labels_override_generic_defaults(
    spirou_params: Any,
) -> None:
    """Keep shared labels generic and overlay NIRPS-specific wording."""
    assert spirou_params is not None
    assert 'viewer_entries' not in Path(default_text.__file__).read_text()
    defaults = drs_lang.LanguageLookup.compile_languages(
        [default_text.langlist])
    ha_text = drs_lang.LanguageLookup.compile_languages(
        [default_text.langlist, nirps_ha_text.langlist])
    he_text = drs_lang.LanguageLookup.compile_languages(
        [default_text.langlist, nirps_he_text.langlist])

    for key in ['40-000-00915', '40-000-00927', '40-000-00928']:
        for language in ['ENG', 'FR', 'ES']:
            assert 'NIRPS' not in defaults[language][key]

    for key in ['40-000-00927', '40-000-00928']:
        for language in ['ENG', 'FR', 'ES']:
            assert 'NIRPS' in ha_text[language][key]
            assert 'NIRPS' in he_text[language][key]

    for language in ['ENG', 'FR', 'ES']:
        assert 'NIRPS' in ha_text[language]['40-000-00915']
        assert he_text[language]['40-000-00915'] == (
            defaults[language]['40-000-00915'])