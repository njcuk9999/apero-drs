#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Compatibility tests for layered language catalogs."""
from aperocore.drs_lang import drs_lang
from aperocore.drs_lang import drs_lang_text
from aperocore.drs_lang import drs_lang_list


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
