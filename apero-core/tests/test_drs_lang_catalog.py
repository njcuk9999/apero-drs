#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Compatibility tests for layered language catalogs."""
from aperocore.drs_lang import drs_lang
from aperocore.drs_lang import drs_lang_text
from aperocore.drs_lang import drs_lang_list
from aperocore.drs_lang.tables import default_text


# =============================================================================
# Define functions
# =============================================================================
def test_language_lookup_selects_explicit_language() -> None:
    """Resolve a key in the requested language without changing globals."""
    value = drs_lang_text.textentry('C_YES', language='FR')

    assert str(value) == 'O'
    assert drs_lang_text.LanguageLookup.language == drs_lang.DEFAULT_LANG


def test_language_context_is_local_and_resets() -> None:
    """Use a context-local language for nested request-like work."""
    token = drs_lang.use_language('ES')
    try:
        assert str(drs_lang_text.textentry('C_YES')) == 'Y'
    finally:
        drs_lang.reset_language(token)

    assert str(drs_lang_text.textentry('C_YES')) == 'Y'


def test_language_lookup_layers_override_in_order() -> None:
    """Apply later catalog values over earlier ones for each language."""
    first = drs_lang_list.LanguageList('first')
    second = drs_lang_list.LanguageList('second')
    first_item = first.create('TEST_LAYERED_TEXT', kind='text')
    first_item.value.update(dict(ENG='First', FR='Premier', ES='Primero'))
    first.add(first_item)
    second_item = second.create('TEST_LAYERED_TEXT', kind='text')
    second_item.value.update(dict(ENG='Second', FR='Second', ES='Segundo'))
    second.add(second_item)

    values = drs_lang.LanguageLookup.compile_languages([first, second])

    assert values['ENG']['TEST_LAYERED_TEXT'] == 'Second'
    assert values['FR']['TEST_LAYERED_TEXT'] == 'Second'
    assert values['ES']['TEST_LAYERED_TEXT'] == 'Segundo'


def test_instrument_detector_correction_overrides(monkeypatch) -> None:
    """Load actual instrument layers after the shared detector message."""
    configured = drs_lang.base.__YAML__['LANGUAGE_MODULES']
    generic = dict(ENG='Applying detector corrections',
                   FR='Application des corrections du détecteur',
                   ES='Aplicando correcciones del detector')
    nirps = dict(ENG='Applying NIRPS detector corrections',
                 FR='Application des corrections du détecteur NIRPS',
                 ES='Aplicando correcciones del detector NIRPS')
    for instrument in ('SPIROU', 'NIRPS_HA', 'NIRPS_HE'):
        modules = configured['DEFAULT'] + configured[instrument]
        config = {'DRS_LANG_MODULES': modules, 'GLOBAL.LANGUAGE': 'ENG'}
        monkeypatch.setattr(drs_lang.base, 'load_install_yaml',
                            lambda required=False: config)
        sources = drs_lang.get_instrument_args()['lang_insts']
        values = drs_lang.LanguageLookup.compile_languages(sources)
        expected = nirps if instrument.startswith('NIRPS') else generic
        for language, text in expected.items():
            assert values[language]['40-010-00028'] == text
            progress = default_text.langlist.language_dict['40-000-00922']
            assert values[language]['40-000-00922'] == progress.value[language]


def test_shared_values_do_not_name_instruments() -> None:
    """Keep instrument names out of all shared translated values."""
    for key, item in default_text.langlist.language_dict.items():
        for language, value in item.value.items():
            for instrument in ('nirps', 'spirou'):
                assert instrument not in value.lower(), (key, language)


def test_progress_entries_are_instrument_neutral() -> None:
    """Keep every new shared progress translation instrument-neutral."""
    keys = ['40-000-{0:05d}'.format(number)
            for number in range(901, 931)]
    keys += ['40-013-{0:05d}'.format(number)
             for number in range(901, 910)]
    for key in keys:
        item = default_text.langlist.language_dict[key]
        assert set(item.value) >= {'ENG', 'FR', 'ES'}
        for value in item.value.values():
            assert 'nirps' not in value.lower()
            assert 'spirou' not in value.lower()


def test_register_language_lists_adds_package_catalog() -> None:
    """Register a package catalog after the base catalog was compiled."""
    package = drs_lang_list.LanguageList('package')
    item = package.create('TEST_PACKAGE_TEXT', kind='text')
    item.value.update(dict(ENG='Package', FR='Paquet', ES='Paquete'))
    package.add(item)

    drs_lang.register_language_lists([package])

    assert str(drs_lang_text.textentry('TEST_PACKAGE_TEXT')) == 'Package'
    assert str(drs_lang_text.textentry(
        'TEST_PACKAGE_TEXT', language='FR')) == 'Paquet'


def test_message_override_formats_exactly_once() -> None:
    """Keep literal replacement braces in fallback message values."""
    value = drs_lang_text.textentry(
        'TEST_MESSAGE_OVERRIDE', args=['{name}'], message='Value: {0}')

    assert str(value) == 'Value: {name}'


def test_runtime_layer_survives_warm_cache_language_compile(
    monkeypatch
) -> None:
    """Merge lazy base translations with runtime package overrides."""
    monkeypatch.setattr(drs_lang, 'LANG_VALUES_BY_LANGUAGE', dict())
    monkeypatch.setattr(drs_lang, 'LANG_COMPLETE_LANGUAGES', set())
    monkeypatch.setattr(drs_lang, 'REGISTERED_LANG_LISTS', list())
    package = drs_lang_list.LanguageList('package')
    item = package.create('TEST_PACKAGE_WARM_CACHE', kind='text')
    item.value.update(dict(ENG='Package', FR='Paquet', ES='Paquete'))
    package.add(item)
    drs_lang.register_language_lists([package])

    assert str(drs_lang_text.textentry(
        'TEST_PACKAGE_WARM_CACHE', language='FR')) == 'Paquet'
    assert str(drs_lang_text.textentry('C_YES', language='FR')) == 'O'


# =============================================================================
# End of code
# =============================================================================
