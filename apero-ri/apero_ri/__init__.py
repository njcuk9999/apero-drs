#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Force non-interactive backend before any other import
# can pull in matplotlib.pyplot with TkAgg (crashes Flask)
import matplotlib

from aperocore.drs_lang import drs_lang

matplotlib.use('Agg')

drs_lang.register_language_modules([
    'apero_ri.lang.tables.ari_text',
    'apero_ri.lang.tables.ari_ui_text',
])
