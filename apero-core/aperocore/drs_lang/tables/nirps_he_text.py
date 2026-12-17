
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
# CODE NAME HERE

# CODE DESCRIPTION HERE

Created on 2024-07-29 at 09:10

@author: cook
"""
from aperocore.base import base
from aperocore.drs_lang import drs_lang_list


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.lang.tables.nirps_he_text.py'
__PACKAGE__ = base.__PACKAGE__
__INSTRUMENT__ = 'None'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
__release__ = base.__release__

# =============================================================================
# Define functions
# =============================================================================
# Get the language list
langlist = drs_lang_list.LanguageList(__NAME__)

item = langlist.create('40-010-00028', kind='all-code')
item.value['ENG'] = 'Applying NIRPS detector corrections'
item.value['FR'] = 'Application des corrections du détecteur NIRPS'
item.value['ES'] = 'Aplicando correcciones del detector NIRPS'
item.arguments = 'None'
item.comment = 'Used in: recipes/nirps_he/apero_preprocess_nirps_he.py'
langlist.add(item)

item = langlist.create('40-000-00927', kind='all-code')
item.value['ENG'] = 'Build NIRPS preprocessing reference mask'
item.value['FR'] = 'Construction du masque de référence NIRPS'
item.value['ES'] = 'Construcción de la máscara de referencia NIRPS'
item.arguments = 'None'
item.comment = 'Used in: recipes/nirps_he/apero_pp_ref_nirps_he.py'
langlist.add(item)

item = langlist.create('40-000-00928', kind='all-code')
item.value['ENG'] = 'Build NIRPS LED flat'
item.value['FR'] = 'Construction du flat LED NIRPS'
item.value['ES'] = 'Construcción del flat LED NIRPS'
item.arguments = 'None'
item.comment = 'Used in: recipes/nirps_he/apero_pp_ref_nirps_he.py'
langlist.add(item)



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
