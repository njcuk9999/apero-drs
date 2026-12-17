#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Format actionable onboarding errors without exposing absolute paths."""

import re
from typing import Optional, Sequence

from aperocore import drs_lang

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.diagnostics'
PATH_PATTERN = re.compile(r'(?<![\w:])/(?:[^/\s]+/)*[^/\s,:;]+')

# =============================================================================
# Define functions
# =============================================================================
def safe_error(error: Exception, paths: Optional[Sequence[str]] = None) -> str:
    """Return a specific, localized error without disclosing selected paths.

    :param error: Exception raised by a validated onboarding operation.
    :param paths: Optional explicit paths to redact before general matching.
    :return: Safe diagnosis and practical recovery direction.
    """
    detail = str(error).strip()
    if not detail:
        return str(drs_lang.textentry('40-530-00245'))
    for value in sorted(paths or [], key=len, reverse=True):
        if value:
            detail = detail.replace(str(value), '<selected path>')
    detail = PATH_PATTERN.sub('<selected path>', detail)
    detail = detail[:600]
    advice = ''
    if isinstance(error, FileNotFoundError):
        advice = ' Check that the selected file or directory still exists.'
    elif isinstance(error, PermissionError):
        advice = ' Check read/write permissions for the selected workspace.'
    elif 'protected' in detail.lower() or 'overlap' in detail.lower():
        advice = (' Choose a workspace outside the raw, profile, source, and '
                  'other protected directories.')
    elif 'stale' in detail.lower() or 'revision' in detail.lower():
        advice = ' Refresh the workspace and retry the action.'
    elif isinstance(error, ValueError):
        advice = ' Check the named field or workflow step, then retry.'
    else:
        kind = type(error).__name__
        detail = '{0}: {1}'.format(kind, detail)
        advice = (' Check the inputs and retry. If this keeps happening, '
                  'record the error details for the APERO developers.')
    message = str(drs_lang.textentry('40-530-00244', args=[detail]))
    return message + advice


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
