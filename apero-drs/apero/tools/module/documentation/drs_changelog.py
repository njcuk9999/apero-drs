#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Interactive helpers for updating APERO release and changelog files.

Created on 2019-05-01 at 17:02

@author: cook
"""

import os
import shutil
from datetime import datetime
from typing import Optional

from aperocore.base import base
from aperocore import drs_lang
from aperocore.core import drs_log
from apero.base import base as apero_base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'drs_changelog.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# Get Logging function
WLOG = drs_log.wlog
# get text entry
textentry = drs_lang.textentry
# -----------------------------------------------------------------------------
# define line parameters
VERSIONSTR_PREFIX = '__version__ = '
DATESTR_PREFIX = '__date__ = '

VERSIONSTR = "__version__ = '{0}'"
DATESTR = "__date__ = '{0}'"

NUMBER_OF_CHANGELOG_ENTRIES_LATEX = 4

# yes or no text in language
YES_OR_NO = '{0} {1} {2}'.format(textentry('Q_YES'), textentry('OR_TEXT'),
                                 textentry('Q_NO'))


# =============================================================================
# Define functions
# =============================================================================
def ask_for_new_version() -> Optional[str]:
    """Prompt for a matching, confirmed version string, or return ``None``."""
    # log current version
    # log: Current version is '{0}'
    print(textentry('40-501-00001', args=[__version__]))
    # ask if we wish to change version
    # text: New version required?
    uinput1 = str(input(textentry('40-501-00002') +
                        ' {0}:\t'.format(YES_OR_NO)))
    # if yes change the version
    if 'Y' in uinput1.upper():
        cond = True
        uinput2a = ''
        while cond:
            # ask for new version
            # text: Please Enter new version:
            uinput2a = str(input(textentry('40-501-00003')))
            # ask for new version again (must match)
            # text: Please Re-Enter new version:
            uinput2b = str(input(textentry('40-501-00004')))
            # if both versions don't match
            if uinput2a != uinput2b:
                # print that versions don't match
                # log: Versions do not match
                print(textentry('40-501-00005'))
            else:
                # print the new version
                # text: New version is '{0}'
                print(textentry('40-501-00006').format(uinput2a))
                # ask if new version is correct
                # text: Is this correct?
                qinput3 = (textentry('40-501-00007') +
                           ' {0}:\t'.format(YES_OR_NO))
                uinput3 = str(input(qinput3))
                if 'Y' in uinput3.upper():
                    cond = False
        # return new version
        return uinput2a
    else:
        # return None if we didn't want to change the version
        return None


def git_tag_head(version: str) -> None:
    """Create a Git tag for the current HEAD using ``version`` as its name."""

    os.system('git tag {0}'.format(version))


def git_remove_tag(version: str) -> None:
    """Delete the local Git tag named by ``version``."""
    os.system('git tag -d {0}'.format(version))


def git_change_log(filename: str) -> None:
    """
    Generate changelog using gitchangelog with commit dates

    Since tags are now created with GIT_COMMITTER_DATE set to commit date,
    gitchangelog will use the correct dates from the tag objects.

    :param filename: output file for the changelog
    :return:
    """
    os.system('gitchangelog > {0}'.format(filename))


def merge_unreleased_into_latest(filename: str) -> None:
    """Move unreleased entries beneath the latest tagged changelog section.

    :param filename: Changelog file to update in place.
    :return: None. Rewrites the file only when an unreleased section exists.
    """
    # Read sections delimited by RST-style underlines.
    with open(filename, 'r') as file:
        lines = file.readlines()
    unreleased_index = None
    for index, line in enumerate(lines[:-1]):
        underline = lines[index + 1].strip()
        if line.strip() == '(unreleased)' and set(underline) == {'-'}:
            unreleased_index = index
            break
    if unreleased_index is None:
        return
    # Find the first tagged section following the unreleased commit entries.
    latest_index = None
    body_start = unreleased_index + 2
    for index in range(body_start, len(lines) - 1):
        underline = lines[index + 1].strip()
        if lines[index].strip() and set(underline) == {'-'}:
            latest_index = index
            break
    if latest_index is None:
        return
    # Keep the newest entries at the top of the latest tagged section.
    unreleased_body = lines[body_start:latest_index]
    if not ''.join(unreleased_body).strip():
        return
    tagged_header = lines[latest_index:latest_index + 2]
    tagged_body = lines[latest_index + 2:]
    merged = lines[:unreleased_index]
    merged += tagged_header + unreleased_body + tagged_body
    with open(filename, 'w') as file:
        file.writelines(merged)


def update_version_file(filename: str, version: str) -> None:
    """Replace the first line of a version file with the supplied version."""
    # read the lines
    with open(filename, 'r') as f:
        lines = f.readlines()
    # make backup
    shutil.copy(filename, filename + '.backup')

    os.remove(filename)
    # edit first line
    lines[0] = 'DRS_VERSION = {0}\n'.format(version)
    # write the lines
    with open(filename, 'w') as f:
        f.writelines(lines)
    # remove backup
    os.remove(filename + '.backup')


def update_py_version(filename: str, version: str) -> None:
    """Update ``__version__`` and ``__date__`` assignments in a Python file."""
    # read the lines
    with open(filename, 'r') as f:
        lines = f.readlines()
    # make backup
    shutil.copy(filename, filename + '.backup')
    # find version and date to change
    version_it, date_it = None, None
    for it, line in enumerate(lines):
        if line.startswith(VERSIONSTR_PREFIX):
            version_it = it
        if line.startswith(DATESTR_PREFIX):
            date_it = it
    # update version
    version_string = VERSIONSTR.format(version)
    # update date
    dt = datetime.now()
    dargs = [DATESTR.strip(), dt.year, dt.month, dt.day]
    datestr = '{1:04d}-{2:02d}-{3:02d}'.format(*dargs)
    date_string = DATESTR.format(datestr)
    # get new lines
    new_lines = []
    # update lines
    for it, line in enumerate(lines):
        if it == version_it:
            new_lines += version_string + '\n'
        elif it == date_it:
            new_lines += date_string + '\n'
        else:
            new_lines.append(line)
    # write the lines
    with open(filename, 'w') as f:
        f.writelines(new_lines)
    # remove backup
    os.remove(filename + '.backup')


def preview_log(filename: str) -> None:
    """Display a changelog file in the user's pager."""
    os.system('more {0}'.format(filename))


def update_file(filename: str, prefix: str, suffix: str) -> None:
    """Replace text after each matching line prefix in a file."""
    # read the lines
    with open(filename, 'r') as f:
        lines = f.readlines()
    # storage of output lines
    outlines = []
    # find line
    for line in lines:
        # find prefix line
        if line.startswith(prefix):
            outline = prefix + suffix
        else:
            outline = line
        # add new line at end if not there
        if not outline.endswith('\n'):
            outline += '\n'
        # append to output lines
        outlines.append(outline)
    # write to file
    with open(filename, 'w') as f:
        for outline in outlines:
            f.write(outline)


def format_rst(filename: str, special: Optional[str] = None) -> None:
    """Format changelog markup in an RST file, including its HTML section."""

    n_entries = NUMBER_OF_CHANGELOG_ENTRIES_LATEX
    # ----------------------------------------------------------------------
    # read the lines
    with open(filename, 'r') as f:
        lines = f.readlines()
    # ----------------------------------------------------------------------
    # this is used to find which bits are for latex and which are for html
    #    for latex we only keep the first n_entries in the change log
    #    for html we keep the lot
    used = 0
    start = ''
    outlines = []
    # loop around in lines
    for line in lines:

        if special == 'changelog':
            if used < n_entries and line.startswith('----'):
                used += 1
            elif line.startswith('----'):
                # need to store previous line as we are going to change it
                tmp = str(outlines[-1])
                # need to add only html code
                outlines[-1] = '\n.. only:: html \n\n'
                # need to re-add last line
                outlines.append(tmp)
                # special
                special = None
                start = '\t'
        # ------------------------------------------------------------------
        # deal with special characters
        line = _special_chars(line)
        # ------------------------------------------------------------------
        # deal with line endings
        if not line.endswith('\n'):
            line += '\n'
        # append line to outlines
        outlines.append(start + line)
    # ----------------------------------------------------------------------
    # write outlines
    with open(filename, 'w') as f:
        for outline in outlines:
            f.write(outline)


def _special_chars(line: str) -> str:
    """Apply the changelog's inline-code formatting to one line."""
    # replace tabs with spaces
    line = line.replace('\t', ' ' * 4)
    # need to remove all accent quotes
    line = line.replace('`', '')
    # special chars
    punctuation = ['\n', '.', ',', '!', '?', ':', ';', '"', '\'']
    chars = ['_', '*', '.py']
    prefix = [True, True, False]
    suffix = [True, True, True]
    contains = [True, True, False]
    # get words
    words = line.split(' ')
    # loop around all words
    for wit, word in enumerate(words):
        # copy word
        newword = str(word)
        # define empty out suffix (to be filled by punctuation)
        out_suffix = ''
        # need to deal with punctuation
        while (newword != '') and (newword[-1] in punctuation):
            newword = newword[:-1]
        if (len(newword) > 0) and (len(newword) != len(word)):
            out_suffix = word.split(newword)[-1]
        elif len(newword) == 0:
            continue
        # loop around special character sets
        for cit, char in enumerate(chars):
            # skip if we don't have characters
            if char not in word:
                continue
            # deal with prefix
            if prefix[cit]:
                cond1 = word.startswith(char)
            else:
                cond1 = False
            # deal with contains
            if contains[cit]:
                cond2 = char in word
            else:
                cond2 = False
            # deal with suffix
            if suffix[cit]:
                cond3 = word.endswith(char)
            else:
                cond3 = False
            # if any are true word is special
            if cond1 or cond2 or cond3:
                newword = '`{0}`'.format(newword)
                # add back puncutation
                newword += out_suffix
                # replace word with newword
                words[wit] = newword
                # word is special do not continue loop
                break
    # make new line
    newline = ' '.join(words)
    # return line
    return newline


# =============================================================================
# End of code
# =============================================================================
