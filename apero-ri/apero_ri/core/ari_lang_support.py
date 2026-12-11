#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ARI interface language support helpers.

Text shown in the ARI web interface is written in English in templates and
resolved through the registered ARI language catalog. The active language
comes from (in order):
the ``ari_lang`` cookie (set by the language switcher), the browser
``Accept-Language`` header, then English.

Created on 2026-10-28

@author: cook
"""
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from flask import Response, make_response, redirect, request
from markupsafe import Markup, escape

from aperocore.drs_lang import textentry
from apero_ri.lang.tables import ari_ui_text

# =============================================================================
# Define variables
# =============================================================================
# cookie that stores the user's explicit language choice
LANG_COOKIE = "ari_lang"
# one year (seconds)
LANG_COOKIE_AGE = 365 * 24 * 3600
# browser language code -> APERO language code (first entry is the default)
LANGUAGES = {"en": "ENG", "fr": "FR", "es": "ES"}
DEFAULT_LANG = "en"
# label shown in the language switcher (always in its own language)
LANGUAGE_NAMES = {"en": "English", "fr": "Français", "es": "Español"}

# =============================================================================
# Define functions
# =============================================================================
def load_table(force: bool = False) -> Dict[str, Dict[str, str]]:
    """Return the legacy English-keyed view of the registered catalog.

    :param force: bool, retained for compatibility; catalog data is static
    :return: dict, English text -> translated values
    """
    table = dict()
    for english, key in ari_ui_text.UI_KEYS.items():
        item = ari_ui_text.langlist.language_dict[key]
        table[english] = dict(FR=item.value['FR'], ES=item.value['ES'])
    return table


def get_language() -> str:
    """
    Work out the language for the current request.

    :return: str, browser-style language code (one of LANGUAGES)
    """
    cookie = request.cookies.get(LANG_COOKIE, "")
    if cookie in LANGUAGES:
        return cookie
    best = request.accept_languages.best_match(list(LANGUAGES))
    return best if best in LANGUAGES else DEFAULT_LANG


def translate(text: str, lang: Optional[str] = None, **kwargs: Any) -> str:
    """
    Translate an English interface string.

    Missing translations fall back to the English text. ``kwargs`` are
    substituted with ``str.format`` after translation.

    :param text: str, the English text (also the lookup key)
    :param lang: str or None, language code; None uses the request language
    :param kwargs: values for any ``{name}`` fields in the text

    :return: str, the translated (and formatted) text
    """
    if lang is None:
        lang = get_language()
    value = str(text)
    key = ari_ui_text.UI_KEYS.get(value)
    if key is None:
        if kwargs:
            return value.format(**kwargs)
        return value
    catalog_language = LANGUAGES.get(lang, LANGUAGES[DEFAULT_LANG])
    format_kwargs = kwargs or None
    return str(textentry(key, kwargs=format_kwargs,
                         language=catalog_language))


def language_options() -> List[Dict[str, str]]:
    """
    Language choices for the language switcher.

    :return: list of dicts with keys code and name
    """
    return [dict(code=code, name=LANGUAGE_NAMES[code]) for code in LANGUAGES]


def _safe_next(target: str) -> str:
    """
    Only allow redirects back to a local path (avoid open redirects).

    :param target: str, the requested redirect target

    :return: str, a local path to redirect to
    """
    if not target or '\\' in target:
        return "/"
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        target = parsed.path or "/"
        if parsed.query:
            target += "?" + parsed.query
    if not target.startswith("/") or target.startswith("//"):
        return "/"
    return target


def set_language_view(lang: str) -> Response:
    """
    Store the chosen interface language in a cookie and go back.

    :param lang: str, browser-style language code

    :return: flask response redirecting to the ``next`` local path
    """
    target = _safe_next(request.args.get("next", ""))
    response = make_response(redirect(target))
    if lang in LANGUAGES:
        response.set_cookie(LANG_COOKIE, lang, max_age=LANG_COOKIE_AGE,
                            samesite="Lax", secure=request.is_secure,
                            httponly=True)
    return response


def context() -> Dict[str, Any]:
    """
    Template globals for the active request.

    :return: dict with ``_`` (translate), current_lang and ari_languages
    """
    lang = get_language()

    def _gettext(text: str, **kwargs: Any) -> Markup:
        """Translate text and safely format its placeholders.

        :param text: Source-language text to translate.
        :param kwargs: Values used to format translated placeholders.
        :return: Escaped translated text as Markup.
        """
        # escape the translated text; placeholder values are escaped too
        # unless they are already Markup (e.g. ``'<code>x</code>'|safe``)
        value = escape(translate(text, lang))
        if kwargs:
            value = value.format(**kwargs)
        return value

    return {"_": _gettext, "current_lang": lang,
            "ari_languages": language_options()}

