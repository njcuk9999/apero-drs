#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
# CODE NAME HERE

# CODE DESCRIPTION HERE

Created on 2019-07-26 at 09:40

@author: cook
"""
import os
import shutil
from typing import Any, Dict, List, Optional, Tuple

import apero
from aperocore import drs_lang
from aperocore.core import drs_log
from aperocore.core import drs_misc
from apero.utils import drs_startup
from apero.tools.module.documentation import drs_changelog

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero_version.py'
__INSTRUMENT__ = 'None'
__PACKAGE__ = apero.__NAME__
__version__ = apero.__version__
__authors__ = apero.__authors__
__date__ = apero.__date__
__release__ = apero.__release__
# Get Logging function
WLOG = drs_log.wlog
# Get the text types
textentry = drs_lang.textentry
# --------------------------------------------------------------------------
# Paths are relative to apero package (apero-drs/apero),
# repository root is ../../
CLOGFILENAME = '../../changelog.md'
# define documentation properties
DOC_INDEXPATH = '../../documentation/working/index.rst'
DOC_INDEX_PREFIX = 'Documentation written with version: '
DOC_CHANGELOGPATH = '../../documentation/working/main/misc/changelog.rst'


# =============================================================================
# Define functions
# =============================================================================
def ask_for_new_tag() -> Optional[Tuple[str, bool]]:
    """
    Ask user for a new tag in format major.minor.subversion

    Returns tuple: (tag_string, is_subversion_increment) or None if cancelled
    """
    # Get current version from git tags
    import subprocess
    try:
        current_tag = subprocess.check_output(
            ['git', 'describe', '--tags', '--abbrev=0'],
            stderr=subprocess.DEVNULL
        ).decode().strip()
    except:
        current_tag = '0.0.0'

    margs = [current_tag]
    # log: Current tag: {0}
    print(textentry('40-501-00019', args=margs))

    # ask if we wish to create a new tag
    uinput1 = str(input('Do you want to create a new tag? [Y]es [N]o:\t'))

    if 'Y' not in uinput1.upper():
        return None

    # Parse current tag
    parts = current_tag.split('.')
    if len(parts) == 3:
        curr_major, curr_minor, curr_sub = parts
    else:
        curr_major, curr_minor, curr_sub = '0', '0', '0'

    cond = True
    while cond:
        # ask for new tag
        # log: Enter new tag in format major.minor.subversion
        print(textentry('40-501-00024'))
        # log: (e.g., 0.8.200 for next subversion after 0.8.199)
        print(textentry('40-501-00025'))
        # log: (e.g., 0.9.001 for new minor version)
        print(textentry('40-501-00026'))
        # log: (e.g., 1.0.001 for new major version)
        print(textentry('40-501-00027'))
        new_tag = str(input('New tag: ')).strip()

        # Validate format
        tag_parts = new_tag.split('.')
        if len(tag_parts) != 3:
            # log: Error: Tag must have format major.minor.subversion
            print(textentry('40-501-00034'))
            continue

        try:
            new_major = int(tag_parts[0])
            new_minor = int(tag_parts[1])
            new_sub = int(tag_parts[2])
        except ValueError:
            # log: Error: Tag parts must be integers
            print(textentry('40-501-00043'))
            continue

        # Check if it's a subversion increment
        is_subversion = (new_major == int(curr_major) and
                        new_minor == int(curr_minor) and
                        new_sub > int(curr_sub))

        # Confirm the tag
        if is_subversion:
            margs = [current_tag, new_tag]
            # log: This is a subversion increment from {0} to {1}
            print(textentry('40-501-00035', args=margs))
            margs = [curr_major, curr_minor, int(curr_sub)+1, new_tag]
            # log: Will backfill all tags from {0}.{1}.{2} to {3}
            print(textentry('40-501-00036', args=margs))
        else:
            margs = [new_tag]
            # log: This is a major/minor version change to {0}
            print(textentry('40-501-00037', args=margs))
            margs = [new_tag]
            # log: Will create only the tag {0}
            print(textentry('40-501-00038', args=margs))

        confirm = str(input('Is this correct? [Y]es [N]o:\t'))
        if 'Y' in confirm.upper():
            return (new_tag, is_subversion)

    return None


def suggest_version_from_dates(
    current_tag: str, commit_dates: List[str]
) -> str:
    """Suggest one subversion increment per distinct commit date.

    :param current_tag: Latest tag in the current major/minor series.
    :param commit_dates: Commit dates since the current tag.
    :return: Suggested semantic-version tag.
    """
    major, minor, subversion = (
        int(part) for part in current_tag.split('.')
    )
    increments = max(len(set(commit_dates)), 1)
    suggested_subversion = subversion + increments
    return f'{major}.{minor}.{suggested_subversion:03d}'


def suggest_next_version() -> Tuple[str, str, int]:
    """Suggest the next version from distinct commit days since its tag.

    :return: Suggested tag, starting tag, and distinct commit-day count.
    """
    import subprocess

    try:
        current_tag = subprocess.check_output(
            ['git', 'describe', '--tags', '--abbrev=0'],
            stderr=subprocess.DEVNULL,
            text=True
        ).strip()
    except subprocess.CalledProcessError:
        current_tag = '0.0.0'

    parts = current_tag.split('.')
    if len(parts) != 3:
        current_tag = '0.0.0'
        parts = current_tag.split('.')

    try:
        major, minor = int(parts[0]), int(parts[1])
        int(parts[2])
    except ValueError:
        current_tag = '0.0.0'
        major, minor = 0, 0

    version_prefix = f'{major}.{minor}.'
    tags = subprocess.check_output(
        ['git', 'tag', '-l', f'{version_prefix}*'],
        text=True
    ).splitlines()

    tag_subversions = []
    for tag in tags:
        tag_parts = tag.split('.')
        if len(tag_parts) != 3:
            continue
        try:
            if (int(tag_parts[0]) == major and
                    int(tag_parts[1]) == minor):
                tag_subversions.append((int(tag_parts[2]), tag))
        except ValueError:
            continue

    if tag_subversions:
        start_subversion, start_tag = max(tag_subversions)
        commit_range_start = start_tag
    else:
        start_subversion = 0
        start_tag = f'{version_prefix}000'
        commit_range_start = subprocess.check_output(
            ['git', 'rev-list', '--max-parents=0', 'HEAD'],
            text=True
        ).strip()

    commit_dates = subprocess.check_output(
        ['git', 'log', '--format=%cs',
         f'{commit_range_start}..HEAD'],
        text=True
    ).splitlines()
    commit_day_count = len(set(commit_dates))
    starting_version = (
        f'{major}.{minor}.{start_subversion:03d}'
    )
    suggested_tag = suggest_version_from_dates(
        starting_version, commit_dates
    )
    return suggested_tag, start_tag, commit_day_count


def create_single_tag(tag: str) -> None:
    """Create an annotated git tag at HEAD using the commit date.

    :param tag: Version tag to create.
    :return: None. Creates or replaces the local git tag.
    """
    import subprocess
    import os

    # Remove tag if it exists
    subprocess.run(['git', 'tag', '-d', tag],
                  stderr=subprocess.DEVNULL)

    # Get HEAD commit date
    commit_date = subprocess.check_output(
        ['git', 'show', '-s', '--format=%cI', 'HEAD'],
        text=True
    ).strip()

    # Create new tag with commit date
    env = os.environ.copy()
    env['GIT_COMMITTER_DATE'] = commit_date

    subprocess.run(['git', 'tag', '-a', tag, '-m', f'Version {tag}'],
                  env=env, check=True)
    margs = [tag, commit_date[:10]]
    # log: Created tag: {0} with date {1}
    print(textentry('40-501-00020', args=margs))


def move_tag_to_head(tag: str) -> str:
    """Move an existing tag to HEAD and return its previous object ID.

    :param tag: Existing tag name to move.
    :return: Previous tag reference object ID, suitable for restoration.
    """
    import subprocess

    original_reference = subprocess.check_output(
        ['git', 'rev-parse', tag], text=True
    ).strip()
    create_single_tag(tag)
    return original_reference


def restore_tag_reference(tag: str, reference: str) -> None:
    """Restore an existing tag reference after a cancelled preview.

    :param tag: Tag name to restore.
    :param reference: Original annotated tag object ID.
    :return: None. Restores the exact tag object reference.
    """
    import subprocess

    subprocess.run(
        ['git', 'update-ref', f'refs/tags/{tag}', reference], check=True
    )


def backfill_subversion_tags(end_tag: str, params: Any) -> None:
    """
    Backfill all subversion tags from the last existing tag to end_tag

    :param end_tag: Final semantic-version tag for this backfill range.
    :param params: APERO parameters used for progress logging.
    :return: None. Creates local tags for intervening commits.
    """
    import subprocess

    # Parse end tag
    parts = end_tag.split('.')
    major, minor, end_sub = int(parts[0]), int(parts[1]), int(parts[2])

    # Get the last tag for this major.minor
    prefix = f'{major}.{minor}.'
    try:
        all_tags = subprocess.check_output(
            ['git', 'tag', '-l', f'{prefix}*'],
            text=True
        ).strip().split('\n')
        all_tags = [t for t in all_tags if t]  # Remove empty strings

        if all_tags:
            # Find the highest subversion
            subversions = []
            for tag in all_tags:
                try:
                    sub = int(tag.split('.')[-1])
                    subversions.append(sub)
                except:
                    pass
            start_sub = max(subversions) if subversions else 0
        else:
            start_sub = 0
    except:
        start_sub = 0

    # Get current commit
    head_commit = subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'],
        text=True
    ).strip()

    # Get the start commit (commit of the last tag)
    if start_sub > 0:
        start_tag = f'{major}.{minor}.{start_sub:03d}'
        try:
            start_commit = subprocess.check_output(
                ['git', 'rev-parse', start_tag],
                text=True
            ).strip()
        except:
            # If tag doesn't exist, use HEAD~
            start_commit = subprocess.check_output(
                ['git', 'rev-parse', 'HEAD~1'],
                text=True
            ).strip()
    else:
        # No previous tags, use first commit
        start_commit = subprocess.check_output(
            ['git', 'rev-list', '--max-parents=0', 'HEAD'],
            text=True
        ).strip()

    # Get commits between start and end (exclusive start, inclusive end)
    try:
        commits = subprocess.check_output(
            ['git', 'rev-list', '--reverse', f'{start_commit}..{head_commit}'],
            text=True
        ).strip().split('\n')
        commits = [c for c in commits if c]  # Remove empty strings
    except:
        commits = [head_commit]

    total_commits = len(commits)
    total_tags = end_sub - start_sub

    margs = [total_commits]
    # log: Found {0} commits
    WLOG(params, 'info', textentry('40-501-00021', args=margs))
    margs = [total_tags, prefix, start_sub+1, end_tag]
    # log: Creating {0} tags from {1}{2:03d} to {3}
    WLOG(params, 'info', textentry('40-501-00022', args=margs))

    if total_commits == 0:
        # warning: No commits found! Tagging HEAD only.
        WLOG(params, 'warning', textentry('10-501-00001'))
        create_single_tag(end_tag)
        return

    # Calculate spacing
    spacing = total_commits / total_tags if total_tags > 0 else 1

    # Create the tags
    for sub in range(start_sub + 1, end_sub + 1):
        tag_name = f'{major}.{minor}.{sub:03d}'

        # Calculate which commit to tag
        commit_index = int((sub - start_sub - 1) * spacing)
        if commit_index >= total_commits:
            commit_index = total_commits - 1

        commit_hash = commits[commit_index]

        # Check if tag already exists
        try:
            subprocess.run(['git', 'rev-parse', tag_name],
                         check=True, capture_output=True)
            margs = [tag_name]
            # log: Skipping {0} (already exists)
            WLOG(params, 'info', textentry('40-501-00039', args=margs))
            continue
        except:
            pass

        # Get the commit date for this commit to backdate the tag
        commit_date = subprocess.check_output(
            ['git', 'show', '-s', '--format=%cI', commit_hash],
            text=True
        ).strip()

        # Create the tag with the commit date (backdate the tag)
        # This ensures gitchangelog uses the correct date
        import os
        env = os.environ.copy()
        env['GIT_COMMITTER_DATE'] = commit_date

        subprocess.run(
            ['git', 'tag', '-a', tag_name, commit_hash,
             '-m', f'Version {tag_name}'],
            env=env,
            check=True
        )
        margs = [tag_name, commit_hash[:8], commit_date[:10]]
        # log: Created tag {0} at commit {1} with date {2}
        WLOG(params, 'info', textentry('40-501-00028', args=margs))


def remove_backfilled_tags(end_tag: str) -> None:
    """Remove generated subversion tags after a cancelled preview.

    :param end_tag: Final semantic-version tag in the generated range.
    :return: None. Deletes the generated local tags in that range.
    """
    import subprocess

    parts = end_tag.split('.')
    major, minor, end_sub = int(parts[0]), int(parts[1]), int(parts[2])

    # Get current tag to determine start
    try:
        current_tag = subprocess.check_output(
            ['git', 'describe', '--tags', '--abbrev=0'],
            stderr=subprocess.DEVNULL, text=True
        ).strip()
        curr_parts = current_tag.split('.')
        if len(curr_parts) == 3:
            start_sub = int(curr_parts[2])
        else:
            start_sub = 0
    except:
        start_sub = 0

    # Remove tags
    for sub in range(start_sub + 1, end_sub + 1):
        tag_name = f'{major}.{minor}.{sub:03d}'
        subprocess.run(['git', 'tag', '-d', tag_name],
                      stderr=subprocess.DEVNULL)


def main(**kwargs: Any) -> Any:
    """
    Main function for apero_version.py

    :param kwargs: any additional keywords

    :returns: dictionary of the local space
    :rtype: dict
    """
    # assign function calls (must add positional)
    fkwargs = dict(**kwargs)
    # ----------------------------------------------------------------------
    # deal with command line inputs / function call inputs
    recipe, params = drs_startup.setup(__NAME__, __INSTRUMENT__, fkwargs)
    # solid debug mode option
    if kwargs.get('DEBUG0000', False):
        return recipe, params
    # ----------------------------------------------------------------------
    # run main bulk of code (catching all errors)
    llmain, success = drs_startup.run(__main__, recipe, params)
    # ----------------------------------------------------------------------
    # End Message
    # ----------------------------------------------------------------------
    return drs_startup.end_main(params, llmain, recipe, success, outputs='None')


def __main__(recipe: Any, params: Any) -> Any:
    """Update the package changelog and version tags.

    :param recipe: Recipe wrapper providing execution metadata and logging.
    :param params: APERO parameters controlling package and preview mode.
    :return: Recipe-dependent result returned by the changelog workflow.
    """
    # Note: no instrument defined so do not use instrument only features

    # get current working directory
    current = os.getcwd()
    # change to apero root
    os.chdir(apero.__path__[0])
    # make sure we have update tags
    os.system('git fetch --tags')

    # get package
    package = params['DRS.PACKAGE']
    # get filename
    filename = drs_misc.get_relative_folder(package, CLOGFILENAME)
    # ----------------------------------------------------------------------
    # if in preview mode tell user
    if params['INPUTS']['PREVIEW']:
        # log: Running in preview mode
        WLOG(params, 'info', textentry('40-501-00008'))
    # ----------------------------------------------------------------------
    # read and ask for new tag
    # log: Enter new tag information
    WLOG(params, '', textentry('40-501-00023'))
    suggested_tag, start_tag, commit_day_count = suggest_next_version()
    margs = [commit_day_count, start_tag, suggested_tag]
    WLOG(params, 'info', textentry('40-501-00047', args=margs))
    # set new version using new tag-based approach
    tag_info = ask_for_new_tag()
    new_tag = None
    retagged_tag = None
    original_tag_reference = None
    is_subversion_increment = False

    if tag_info is None:
        margs = [start_tag]
        # log: No new version requested; updating current tag {0}.
        WLOG(params, 'info', textentry('40-501-00029', args=margs))
        # log: All commits through HEAD will be included in {0}.
        WLOG(params, 'info', textentry('40-501-00030', args=margs))
        original_tag_reference = move_tag_to_head(start_tag)
        retagged_tag = start_tag
    else:
        new_tag, is_subversion_increment = tag_info
        # ----------------------------------------------------------------------
        # Handle tag creation
        if is_subversion_increment:
            # For subversion increment, backfill all intermediate tags
            margs = [new_tag]
            # log: Creating subversion tags up to {0}
            WLOG(params, 'info', textentry('40-501-00040', args=margs))
            backfill_subversion_tags(new_tag, params)
        else:
            # For major/minor version change, just create the single tag
            margs = [new_tag]
            # log: Creating new tag: {0}
            WLOG(params, 'info', textentry('40-501-00041', args=margs))
            create_single_tag(new_tag)

    # ----------------------------------------------------------------------
    # create new changelog
    # log that we are updating the change log
    # log: Updating changelog
    WLOG(params, '', textentry('40-501-00010'))
    # if not in preview mode modify the changelog directly
    if not params['INPUTS']['PREVIEW']:
        drs_changelog.git_change_log(filename)
        drs_changelog.merge_unreleased_into_latest(filename)
    # else save to a tmp file
    else:
        drs_changelog.git_change_log('tmp.txt')
        drs_changelog.merge_unreleased_into_latest('tmp.txt')
        drs_changelog.preview_log('tmp.txt')

    # ----------------------------------------------------------------------
    # if we are in preview mode should we keep these changes
    if params['INPUTS']['PREVIEW']:
        # ask whether to keep changes
        uinput = input(textentry('40-501-00011') + ' [Y]es [N]o:\t')
        # if we want to keep the changes apply changes from above
        if 'Y' in uinput.upper():
            # move the tmp.txt to change log
            shutil.move('tmp.txt', filename)
        else:
            os.remove('tmp.txt')
            # remove new tags or restore the retargeted current tag
            if new_tag is not None:
                if is_subversion_increment:
                    remove_backfilled_tags(new_tag)
                else:
                    import subprocess
                    subprocess.run(['git', 'tag', '-d', new_tag],
                                 stderr=subprocess.DEVNULL)
            elif (retagged_tag is not None and
                  original_tag_reference is not None):
                restore_tag_reference(retagged_tag,
                                      original_tag_reference)
            # log: Changes cancelled, tags removed.
            WLOG(params, 'info', textentry('40-501-00042'))
            os.chdir(current)
            return locals()

    # ----------------------------------------------------------------------
    # get doc paths
    doc_clogpath = drs_misc.get_relative_folder(package, DOC_CHANGELOGPATH)
    doc_indxpath = drs_misc.get_relative_folder(package, DOC_INDEXPATH)

    # update documentation index only if new tag was created
    if new_tag is not None:
        drs_changelog.update_file(doc_indxpath, DOC_INDEX_PREFIX, new_tag)

    # copy change log to path
    shutil.copy(filename, doc_clogpath)
    # need to re-format change log to conform to rst format
    drs_changelog.format_rst(doc_clogpath)

    # push new or updated tags to the remote
    if new_tag is not None:
        # log: Pushing tags to remote...
        WLOG(params, 'info', textentry('40-501-00031'))
        os.system('git push --tags')
        margs = [new_tag]
        # log: Successfully created and pushed tag(s) up to {0}
        WLOG(params, 'info', textentry('40-501-00032', args=margs))
    else:
        # Replace only the current tag reference on the remote.
        WLOG(params, 'info', textentry('40-501-00031'))
        import subprocess
        tag_ref = f'refs/tags/{retagged_tag}'
        subprocess.run(['git', 'push', '--force', 'origin', tag_ref],
                       check=True)
        margs = [retagged_tag]
        # log: Changelog updated and current tag {0} updated remotely.
        WLOG(params, 'info', textentry('40-501-00033', args=margs))

    # go back to current directory
    os.chdir(current)

    # ----------------------------------------------------------------------
    # End of main code
    # ----------------------------------------------------------------------
    return locals()


# =============================================================================
# Start of code
# =============================================================================
if __name__ == "__main__":
    # run main with no arguments (get from command line - sys.argv)
    ll = main()

# =============================================================================
# End of code
# =============================================================================
