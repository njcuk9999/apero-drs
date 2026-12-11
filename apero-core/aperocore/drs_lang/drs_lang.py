#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
# CODE NAME HERE

# CODE DESCRIPTION HERE

Created on 2024-07-29 at 08:53

@author: cook

only from:
    - apero.base.base
    - apero.base.drs_base
    - apero.base.drs_db
"""
import contextvars
import importlib
from typing import Any, Dict, List, Optional

from aperocore.base import base
from aperocore.drs_lang import drs_lang_list

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.lang.drs_lang.py'
__PACKAGE__ = base.__PACKAGE__
__INSTRUMENT__ = 'None'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
__release__ = base.__release__
# -----------------------------------------------------------------------------
# Languge error code
LANG_ERROR_CODE = '00-000-00014'
# Supported languages
SUPPORTED_LANGUAGES = base.LANGUAGES
# default language
DEFAULT_LANG = base.DEFAULT_LANG
# compiled language list
LANG_VALUES = dict()
LANG_COMMENTS = dict()
LANG_ARGS = dict()
LANG_KINDS = dict()
LANG_SOURCES = dict()
LANG_VALUES_BY_LANGUAGE = dict()
LANG_COMPLETE_LANGUAGES = set()
REGISTERED_LANG_LISTS = list()
_CONFIGURED_LANGUAGE = DEFAULT_LANG
_ACTIVE_LANGUAGE: contextvars.ContextVar[Optional[str]] = (
    contextvars.ContextVar('apero_language', default=None)
)
# get classes from drs_lang_list
DrsLanguageError = drs_lang_list.DrsLanguageError
LanguageList = drs_lang_list.LanguageList
LanguageItem = drs_lang_list.LanguageItem


# =============================================================================
# Define Language function
# =============================================================================
class LanguageLookup:
    """
    Class to get text in the correct language from the lanuage lists
    """
    def __init__(self, lang_insts: Optional[List[LanguageList]] = None,
                 langauge: str = DEFAULT_LANG,
                 mode: str = 'value') -> None:
        """Prepare the shared language lookup tables.

        :param lang_insts: ordered language sources; later sources override
            earlier ones
        :param langauge: language code to compile, preserving the legacy name
        :param mode: ``'value'`` for text only, otherwise include metadata
        """
        global _CONFIGURED_LANGUAGE
        self.language: str = langauge
        _CONFIGURED_LANGUAGE = self.language
        self.lang_insts = lang_insts or []
        if mode == 'full' and not self.lang_insts:
            lkwargs = get_instrument_args()
            self.lang_insts = lkwargs['lang_insts']
            self.language = lkwargs['langauge']
        if self.lang_insts and self.language is not None:
            if mode == 'value' and not LANG_VALUES:
                self._compile()
            elif mode == 'full':
                self._full_compile()
        elif LANG_VALUES:
            LANG_COMPLETE_LANGUAGES.add(self.language)
        # get lang
        self.lang_values = LANG_VALUES
        self.lang_comments = LANG_COMMENTS
        self.lang_args = LANG_ARGS
        self.lang_kinds = LANG_KINDS
        self.lang_sources = LANG_SOURCES

    def _compile(self) -> None:
        """
        Compile a single language list from all language instances, by this
        point the code is running and we only have one language from one
        set of sources where lower sources overwrite higher sources
        (i.e. instrument values overwrite default values)

        This should only be in memory once and does not need to be run multiple
        times
        """
        global LANG_VALUES
        compiled = self.compile_languages(self.lang_insts)
        LANG_VALUES_BY_LANGUAGE.clear()
        LANG_VALUES_BY_LANGUAGE.update(compiled)
        LANG_COMPLETE_LANGUAGES.update(SUPPORTED_LANGUAGES)
        values = compiled.get(self.language, compiled[DEFAULT_LANG])
        LANG_VALUES.update(values)

    @staticmethod
    def compile_languages(
        lang_insts: List[LanguageList]
    ) -> Dict[str, Dict[str, str]]:
        """Compile ordered language layers for every supported language.

        :param lang_insts: Language sources in override order.
        :return: Values indexed first by language and then by entry key.
        """
        compiled = {language: dict() for language in SUPPORTED_LANGUAGES}
        for lang_inst in lang_insts:
            for key, item in lang_inst.language_dict.items():
                if item is None:
                    continue
                for language in SUPPORTED_LANGUAGES:
                    if language in item.value:
                        value = item.value[language]
                    else:
                        value = item.value[DEFAULT_LANG]
                    compiled[language][key] = value
        return compiled

    def _ensure_language(self, language: str) -> None:
        """Lazily compile translations not present in the warm-value cache."""
        if language not in SUPPORTED_LANGUAGES:
            raise DrsLanguageError(
                'Language "{0}" is not supported.'.format(language))
        if language in LANG_COMPLETE_LANGUAGES:
            return
        lkwargs = get_instrument_args()
        lang_insts = lkwargs['lang_insts'] + REGISTERED_LANG_LISTS
        compiled = self.compile_languages(lang_insts)
        LANG_VALUES_BY_LANGUAGE.update(compiled)
        LANG_COMPLETE_LANGUAGES.update(SUPPORTED_LANGUAGES)

    def _full_compile(self) -> None:
        """
        Compile all values and metadata from the configured language lists.
        point the code is running and we only have one language from one
        set of sources where lower sources overwrite higher sources
        (i.e. instrument values overwrite default values)

        This should only be in memory once and does not need to be run multiple
        times
        """
        global LANG_VALUES
        global LANG_COMMENTS
        global LANG_KINDS
        global LANG_SOURCES
        global LANG_ARGS
        compiled = self.compile_languages(self.lang_insts)
        LANG_VALUES_BY_LANGUAGE.update(compiled)
        LANG_COMPLETE_LANGUAGES.update(SUPPORTED_LANGUAGES)
        LANG_VALUES.update(compiled.get(self.language,
                                      compiled[DEFAULT_LANG]))
        # loop around all language instances
        for lang_inst in self.lang_insts:
            name = lang_inst.name
            for key in lang_inst.language_dict:
                # get item
                item = lang_inst.language_dict[key]
                # deal with no item
                if item is None:
                    continue
                # push comments
                comment = item.comment
                LANG_COMMENTS[key] = comment
                # push kind
                kind = item.kind
                LANG_KINDS[key] = kind
                # push args
                args = item.arguments
                LANG_ARGS[key] = args
                # push source
                source = name
                LANG_SOURCES[key] = source

    def __getitem__(self, key: str, required: bool = True,
                    language: Optional[str] = None) -> Any:
        """
        Get a value (after compiling)
        """
        selected = language or active_language()
        if selected == self.language:
            values = LANG_VALUES
        else:
            self._ensure_language(selected)
            values = LANG_VALUES_BY_LANGUAGE.get(selected, dict())
        # get key from language values
        value = values.get(key, None)
        # deal with no value
        if value is None and not required:
            return None
        elif value is None:
            emsg = 'Key "{0}" not found in language lists.'
            eargs = [key]
            raise DrsLanguageError(emsg.format(*eargs))
        # return value
        else:
            return value

    def get(self, key: str, kind: str = 'value', required: bool = True,
            language: Optional[str] = None) -> Any:
        """
        Get a value or comment (after compiling)
        """
        if kind == 'value':
            return self.__getitem__(key, required=required, language=language)
        elif kind == 'comment':
            return LANG_COMMENTS.get(key, None)
        else:
            return None


class LanguageTable:
    def __init__(self, lang_insts: Optional[List[LanguageList]] = None,
                 langauge: str = DEFAULT_LANG) -> None:
        """Build a table view using the already-compiled language values.

        :param lang_insts: retained for compatibility; compiled globals
            provide the table contents
        :param langauge: selected language code, retained on the instance
        """
        self.language: str = langauge
        self.table = None
        # make the table
        self.make_table()

    def make_table(self) -> List[List[str]]:
        """
        Collect each compiled key, value, and comment into a row.

        :return: rows containing the language key, translated value, comment
        """
        # storage for table
        table = []
        # loop around all keys
        for key in LANG_VALUES:
            # get value and comment
            value = LANG_VALUES[key]
            comment = LANG_COMMENTS[key]
            # append to table
            table.append([key, value, comment])
        # return table
        return table


def active_language() -> str:
    """Return the context-local language or the configured default."""
    language = _ACTIVE_LANGUAGE.get()
    if language is None:
        language = _CONFIGURED_LANGUAGE
    return language


def use_language(language: str) -> contextvars.Token:
    """Set a context-local language and return its reset token."""
    if language not in SUPPORTED_LANGUAGES:
        raise DrsLanguageError(
            'Language "{0}" is not supported.'.format(language))
    return _ACTIVE_LANGUAGE.set(language)


def reset_language(token: contextvars.Token) -> None:
    """Restore the language represented by a context token."""
    _ACTIVE_LANGUAGE.reset(token)


def register_language_lists(lang_insts: List[LanguageList]) -> None:
    """Register ordered package catalogs as runtime override layers."""
    REGISTERED_LANG_LISTS.extend(lang_insts)
    compiled = LanguageLookup.compile_languages(lang_insts)
    for language, values in compiled.items():
        LANG_VALUES_BY_LANGUAGE.setdefault(language, dict()).update(values)
    LANG_VALUES.update(compiled[_CONFIGURED_LANGUAGE])
    for lang_inst in lang_insts:
        for key, item in lang_inst.language_dict.items():
            LANG_COMMENTS[key] = item.comment
            LANG_ARGS[key] = item.arguments
            LANG_KINDS[key] = item.kind
            LANG_SOURCES[key] = lang_inst.name


def register_language_modules(module_names: List[str]) -> None:
    """Import and register package-owned language catalog modules."""
    lang_insts = []
    for module_name in module_names:
        try:
            module = importlib.import_module(module_name)
            lang_insts.append(module.langlist)
        except Exception as error:
            emsg = 'Language module "{0}" not found. \n\t{1}: {2}'
            eargs = [module_name, type(error), str(error)]
            raise DrsLanguageError(emsg.format(*eargs))
    register_language_lists(lang_insts)


def get_instrument_args() -> Dict[str, Any]:
    """
    Get the arguments for the Language class for the current instrument

    :return kwargs: dict, the arguments for the Language class
    """
    # load the install yaml
    iparams = base.load_install_yaml(required=False) or dict()
    if not iparams:
        emsg = 'Could not load language configuration.'
        raise DrsLanguageError(emsg)
    # get module names for instrument
    lang_mod_names = iparams['DRS_LANG_MODULES']
    # storage of language lists for instrument
    lang_lists = []
    # loop around modules
    for module_name in lang_mod_names:
        try:
            # import the language table module
            modinst = importlib.import_module(module_name)
            # Get the language list from the module
            # noinspection PyUnresolvedReferences
            langlist = modinst.langlist
            # append to list of language lists
            lang_lists.append(langlist)

        except Exception as e:
            emsg = 'Language module "{0}" not found. \n\t{1}: {2}'
            eargs = [module_name, type(e), str(e)]
            raise DrsLanguageError(emsg.format(*eargs))

    # store as dictionary
    lang_kwargs = dict(lang_insts=lang_lists,
                       langauge=iparams['GLOBAL.LANGUAGE'])
    # return the arguments for the Language class
    return lang_kwargs


# =============================================================================
# Start of code
# =============================================================================
# Main code here
if __name__ == "__main__":
    # ----------------------------------------------------------------------
    # print 'Hello World!'
    print("Hello World!")

# =============================================================================
# End of code
# =============================================================================
