#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Onboarding documentation: one Markdown source for the GUI and ARI.

The prose lives in Markdown files next to this module (``docs/overview.md``
and one ``docs/steps/<stage>.md`` per guided stage). The constants section
is generated here from ``instruments/default/constants.py`` (descriptions,
long descriptions, types and limits) and from the recipe/group table of
``stage_parameters``, so nothing is copied into the documentation.

Both readers use :func:`sections` / :func:`full_markdown`: the onboarding GUI
renders the sections in its Docs tab and the ARI documentation generator
expands ``<!-- onboarding-docs -->`` in the apero_new_inst description.

Markdown directives understood inside the files:

- ``<!-- onboarding-constants: RECIPE [RECIPE ...] -->`` lists the constant
  groups the recipes read, with links into the constants section (a
  constant group name instead of a recipe lists every constant of it).
- A constant or group named as inline code in the overview or a step (e.g.
  ``WAVE_FIBER`` or ``CAL.EXT``) links to its constants section.

Anchors are stable: ``step-<stage>``, ``constants``, ``const-group-<GROUP>``
and ``const-<GROUP>.<NAME>``. This module is profile-free.
"""

import re
from pathlib import Path
from typing import Dict, List, Optional

from apero import __authors__, __date__, __version__
from apero.tools.module.new_install import controller
from apero.tools.module.new_install import discovery
from apero.tools.module.new_install import inventory
from apero.tools.module.new_install import stage_parameters

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.docs'
# the Markdown sources of the documentation
DOCS_DIR = Path(__file__).resolve().parent / 'docs'
OVERVIEW_FILE = DOCS_DIR / 'overview.md'
STEP_DIR = DOCS_DIR / 'steps'
# the default constants (descriptions, types and limits)
CONSTANTS_FILE = (Path(__file__).resolve().parents[3] / 'instruments' /
                  'default' / 'constants.py')
# <!-- onboarding-constants: apero_dark_ref apero_badpix -->
CONSTANTS_DIRECTIVE = re.compile(
    r'^[ \t]*<!--\s*onboarding-constants:\s*(.*?)\s*-->[ \t]*$', re.M)
# <!-- onboarding-docs --> (the whole documentation, for ARI)
DOCS_DIRECTIVE = re.compile(r'^[ \t]*<!--\s*onboarding-docs\s*-->[ \t]*$',
                            re.M)
# the first heading of a file and its explicit anchor ("## Title {#id}")
# a constant or group name written as inline code (not already a link):
#    `WAVE_FIBER`, `CAL.EXT`, `CAL.WAVE.CCF.RV_THRES_QC`
CODE_NAME_RE = re.compile(r'(?<!\[)`([A-Z][A-Z0-9_]*(?:\.[A-Z0-9_]+)*)`(?!\]\()')
# fenced code blocks (left as they are)
FENCE_RE = re.compile(r'^```.*?^```[ \t]*$', re.M | re.S)
HEADING_RE = re.compile(r'^#{1,4}\s+(.*?)\s*(?:\{#([^\s}]+)\})?\s*$', re.M)
# constant groups read by onboarding tools that are not stage recipes (the
# static tool: detector and wavelength settings), documented with the recipe
# groups
TOOL_GROUPS = {'apero_static': ('TOOLS.STATIC', 'TOOLS.STATIC.WAVE')}


# =============================================================================
# Define functions
# =============================================================================
def step_path(stage: str) -> Path:
    """The Markdown file documenting one guided stage.

    :param stage: Stable guided-stage identifier (controller.STAGES).
    :return: Path of docs/steps/<stage>.md.
    :raises ValueError: For an unknown stage.
    """
    if stage not in controller.STAGES:
        raise ValueError('Unknown guided stage')
    return STEP_DIR / '{0}.md'.format(stage)


def anchor(kind: str, name: str = '') -> str:
    """The stable anchor of a documentation section.

    :param kind: 'step', 'constants', 'group' or 'const'.
    :param name: Stage, group or full constant name (unused for constants).
    :return: Anchor without the leading '#'.
    """
    if kind == 'step':
        return 'step-{0}'.format(name)
    if kind == 'group':
        return 'const-group-{0}'.format(name)
    if kind == 'const':
        return 'const-{0}'.format(name)
    return 'constants'


def _all_groups() -> Dict[str, tuple]:
    """The constant groups of every documented recipe and tool.

    :return: {recipe or tool: (group, ...)}.
    """
    return {**TOOL_GROUPS, **stage_parameters.RECIPE_GROUPS}


def _selection() -> Dict[str, Optional[set]]:
    """The documented constants by group, in the order recipes read them.

    :return: {group: None (the whole group) or set of full names}.
    """
    chosen: Dict[str, Optional[set]] = {
        group: None for groups in TOOL_GROUPS.values() for group in groups}
    recipes = list(stage_parameters.RECIPE_GROUPS) + [
        recipe for recipe in stage_parameters.RECIPE_CONSTANTS
        if recipe not in stage_parameters.RECIPE_GROUPS]
    for group, names in stage_parameters.selection(recipes).items():
        if group in chosen and (chosen[group] is None or names is None):
            chosen[group] = None
        elif group in chosen:
            chosen[group] = chosen[group] | names
        else:
            chosen[group] = names
    return chosen


def _recipe_order() -> List[str]:
    """Constant groups in the order recipes first read them.

    :return: Group names (each once).
    """
    return list(_selection())


def _readers() -> Dict[str, List[str]]:
    """The recipes that read each constant group (or some of it).

    :return: {group: [recipe, ...]}.
    """
    readers: Dict[str, List[str]] = dict()
    recipes = list(_all_groups()) + [
        recipe for recipe in stage_parameters.RECIPE_CONSTANTS
        if recipe not in _all_groups()]
    for recipe in recipes:
        groups = list(_all_groups().get(recipe, ()))
        for name in stage_parameters.RECIPE_CONSTANTS.get(recipe, ()):
            group = name.rsplit('.', 1)[0]
            if group not in groups:
                groups.append(group)
        for group in groups:
            readers.setdefault(group, []).append(recipe)
    return readers


def constant_groups(groups: Optional[List[str]] = None) -> List[dict]:
    """The documented constants of the onboarding stage groups.

    :param groups: Groups to list (default: every group a stage recipe
        reads, in recipe order).
    :return: [dict(group, title, recipes, rows)] where each row is
        dict(name, description, long_description, dtype, dtypei, minimum,
        maximum, options).
    """
    chosen = _selection()
    order = list(chosen) if groups is None else list(groups)
    records = inventory.inventory_registries(
        CONSTANTS_FILE.read_text(encoding='utf-8'), 'CDict')
    result = dict(default_constants=records, constants=[],
                  evaluated_constants=dict())
    rows = discovery.group_constant_review(result, set(order))
    titles = stage_parameters.group_titles(order)
    readers = _readers()
    out = []
    for group in order:
        members = []
        for row in rows:
            if row.get('group') != group:
                continue
            # a group the stages only read some constants of
            if chosen.get(group) and row['name'] not in chosen[group]:
                continue
            short = stage_parameters._plain_text(row.get('description'))
            long = stage_parameters._plain_text(row.get('long_description'))
            members.append(dict(
                name=row['name'], description=short,
                long_description=long or short,
                dtype=row.get('dtype'), dtypei=row.get('dtypei'),
                minimum=row.get('minimum'), maximum=row.get('maximum'),
                options=row.get('options')))
        if members:
            out.append(dict(group=group, title=titles.get(group, group),
                            recipes=readers.get(group, []), rows=members))
    return out


def _limits(row: dict) -> str:
    """One line with the type, element type, limits and options of a row.

    :param row: Documented constant (see constant_groups).
    :return: Markdown text.
    """
    parts = []
    if row.get('dtype'):
        dtype = str(row['dtype'])
        if row.get('dtypei'):
            dtype += ' of {0}'.format(row['dtypei'])
        parts.append('type `{0}`'.format(dtype))
    if row.get('minimum') not in (None, 'None'):
        parts.append('minimum `{0}`'.format(row['minimum']))
    if row.get('maximum') not in (None, 'None'):
        parts.append('maximum `{0}`'.format(row['maximum']))
    if row.get('options'):
        options = row['options']
        if isinstance(options, (list, tuple)):
            options = ', '.join(str(option) for option in options)
        parts.append('options `{0}`'.format(options))
    return '; '.join(parts)


def constants_markdown(groups: Optional[List[str]] = None) -> str:
    """The constants section (every documented constant, grouped).

    :param groups: Groups to list (default: every stage group).
    :return: Markdown text with stable anchors.
    """
    lines = ['## Constants {{#{0}}}'.format(anchor('constants')), '',
             'These are the constants a processing step can tune from its '
             '**Parameters** panel (the detector static step: its detector '
             'settings; the static wavelength step: its settings). A '
             'constant named in the steps above links here. Each one is declared once in '
             '`apero/instruments/default/constants.py`; the text below is '
             'read from there (the same text as the hover help in the GUI). '
             'Values are per instrument: the panel shows the value of the '
             'base instrument and any value you saved for this workspace.',
             '']
    for group in constant_groups(groups):
        lines += ['### {0} (`{1}`) {{#{2}}}'.format(
            group['title'], group['group'], anchor('group', group['group'])),
            '']
        if group['recipes']:
            lines += ['Read by: {0}.'.format(', '.join(
                '`{0}`'.format(recipe) for recipe in group['recipes'])), '']
        for row in group['rows']:
            name = row['name']
            lines += ['#### `{0}` {{#{1}}}'.format(name,
                                                   anchor('const', name)),
                      '', row['long_description'] or row['description'], '']
            limits = _limits(row)
            if limits:
                lines += ['- {0}'.format(limits), '']
    return '\n'.join(lines).rstrip('\n') + '\n'


def recipes_markdown(recipes: List[str]) -> str:
    """The constant groups read by the recipes of one step (with links).

    :param recipes: Recipe names without the instrument suffix, or constant
        group names (the group and every constant of it).
    :return: Markdown list (empty when no recipe reads stage constants).
    """
    titles = stage_parameters.group_titles(_recipe_order())
    documented = {group['group']: group for group in constant_groups()}
    lines = []
    for recipe in recipes:
        # a constant group (not a recipe): the group and each of its
        #    constants
        if recipe in documented:
            group = documented[recipe]
            links = ['[`{0}`](#{1})'.format(row['name'].rsplit('.', 1)[-1],
                                            anchor('const', row['name']))
                     for row in group['rows']]
            lines.append('- [{0}](#{1}): {2}'.format(
                group['title'], anchor('group', recipe), ', '.join(links)))
            continue
        groups = _all_groups().get(recipe, ())
        singles = stage_parameters.RECIPE_CONSTANTS.get(recipe, ())
        if not groups and not singles:
            continue
        links = ['[{0}](#{1})'.format(
            titles.get(group, group), anchor('group', group))
            for group in groups]
        # constants read from groups the recipe does not own
        links += ['[`{0}`](#{1})'.format(name, anchor('const', name))
                  for name in singles]
        lines.append('- `{0}`: {1}'.format(recipe, ', '.join(links)))
    return '\n'.join(lines)


def constant_links() -> Dict[str, str]:
    """The anchors of every documented constant and group, by name.

    A constant is found by its full name, and by its short name when no
    other documented constant has the same one.

    :return: {name: anchor}.
    """
    links: Dict[str, str] = dict()
    shorts: Dict[str, List[str]] = dict()
    for group in constant_groups():
        links[group['group']] = anchor('group', group['group'])
        for row in group['rows']:
            links[row['name']] = anchor('const', row['name'])
            shorts.setdefault(row['name'].rsplit('.', 1)[-1], []).append(
                row['name'])
    for short, names in shorts.items():
        if len(names) == 1 and short not in links:
            links[short] = anchor('const', names[0])
    return links


def link_constants(text: str, links: Optional[Dict[str, str]] = None
                   ) -> str:
    """Link the constants and groups named as inline code to their section.

    Headings, fenced code and names already in a link are left as they are.

    :param text: Markdown text.
    :param links: Output of constant_links (read when None).
    :return: Markdown text.
    """
    if links is None:
        links = constant_links()

    def _line(line: str) -> str:
        if line.lstrip().startswith('#'):
            return line
        return CODE_NAME_RE.sub(
            lambda match: '[`{0}`](#{1})'.format(
                match.group(1), links[match.group(1)])
            if match.group(1) in links else match.group(0), line)

    out = []
    position = 0
    for fence in FENCE_RE.finditer(text):
        out.append('\n'.join(_line(line) for line in
                              text[position:fence.start()].split('\n')))
        out.append(fence.group(0))
        position = fence.end()
    out.append('\n'.join(_line(line) for line in
                          text[position:].split('\n')))
    return ''.join(out)


def expand(text: str) -> str:
    """Expand the onboarding documentation directives of a Markdown text.

    :param text: Markdown text.
    :return: Markdown text with the directives replaced.
    """
    text = CONSTANTS_DIRECTIVE.sub(
        lambda match: recipes_markdown(match.group(1).split()), text)
    return DOCS_DIRECTIVE.sub(lambda match: full_markdown(), text)


def _title(text: str) -> str:
    """The title of a Markdown text (its first heading, without anchor).

    :param text: Markdown text.
    :return: Title (empty when there is no heading).
    """
    match = HEADING_RE.search(text)
    return match.group(1).strip() if match else ''


def sections() -> List[dict]:
    """The documentation sections in reading order.

    :return: [dict(id, stage, title, markdown)]: the overview, one section
        per guided stage (stage set) and the constants section.
    """
    out = []
    # the constants named in the text link to the constants section
    links = constant_links()
    overview = OVERVIEW_FILE.read_text(encoding='utf-8')
    out.append(dict(id='overview', stage=None, title=_title(overview),
                    markdown=expand(link_constants(overview, links))))
    for stage in controller.STAGES:
        text = step_path(stage).read_text(encoding='utf-8')
        out.append(dict(id=anchor('step', stage), stage=stage,
                        title=_title(text),
                        markdown=expand(link_constants(text, links))))
    constants = constants_markdown()
    out.append(dict(id=anchor('constants'), stage=None,
                    title=_title(constants), markdown=constants))
    return out


def full_markdown() -> str:
    """The whole documentation as one Markdown text (for ARI).

    :return: Markdown text.
    """
    return '\n\n'.join(section['markdown'].rstrip('\n')
                       for section in sections()) + '\n'


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print(full_markdown())

# =============================================================================
# End of code
# =============================================================================
