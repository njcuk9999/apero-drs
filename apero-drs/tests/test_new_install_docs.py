#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test the onboarding documentation (one Markdown source, GUI and ARI)."""

import json
import re

from aperocore.gui import webapp
from apero.tools.module.documentation import ari_docs
from apero.tools.module.new_install import controller
from apero.tools.module.new_install import docs
from apero.tools.module.new_install import gui
from apero.tools.module.new_install import stage_parameters


def _ids_and_links(html: str) -> tuple:
    """The element ids and the same-page link targets of rendered html.

    :param html: Rendered documentation.
    :return: (set of ids, set of '#' link targets).
    """
    return (set(re.findall(r' id="([^"]+)"', html)),
            set(re.findall(r'href="#([^"]+)"', html)))


def test_every_stage_has_a_step_file() -> None:
    """Each guided stage is documented and starts with its anchor."""
    for stage in controller.STAGES:
        path = docs.step_path(stage)
        assert path.is_file(), stage
        first = path.read_text(encoding='utf-8').lstrip().splitlines()[0]
        assert first.startswith('## ')
        assert first.endswith('{#' + docs.anchor('step', stage) + '}')
    # no step file for a stage that does not exist
    names = {path.stem for path in docs.STEP_DIR.glob('*.md')}
    assert names == set(controller.STAGES)


def test_sections_render_and_links_resolve() -> None:
    """The GUI sections render with anchors and every link resolves."""
    sections = docs.sections()
    assert sections[0]['id'] == 'overview'
    assert sections[-1]['id'] == docs.anchor('constants')
    assert [section['stage'] for section in sections[1:-1]] == list(
        controller.STAGES)
    html = ''.join(webapp.render_markdown(section['markdown'])
                   for section in sections)
    ids, links = _ids_and_links(html)
    assert links and links <= ids
    for section in sections:
        assert section['id'] in ids
    # directives are expanded, never shown
    assert '<!--' not in ''.join(section['markdown'] for section in sections)


def test_constants_section_is_generated() -> None:
    """Constants come from constants.py with their long description."""
    markdown = docs.constants_markdown()
    anchor = docs.anchor('const', 'PP.HOTPIX_BOXSIZE')
    assert '{#' + anchor + '}' in markdown
    # each stage group and the detector settings are listed
    groups = {group for groups in stage_parameters.RECIPE_GROUPS.values()
              for group in groups} | {'TOOLS.STATIC', 'TOOLS.STATIC.WAVE'}
    for group in groups:
        assert '{#' + docs.anchor('group', group) + '}' in markdown, group
    # names are not repeated with their group
    assert 'PP.PP.' not in markdown
    # the long description is used when there is one
    led = markdown.split('{#const-TOOLS.STATIC.LED_THRESHOLD}')[1]
    assert 'fraction of the median illumination' in led.split('####')[0]


def test_constants_directive_links_groups() -> None:
    """The constants directive lists the groups a recipe reads."""
    text = docs.expand('<!-- onboarding-constants: apero_loc apero_static '
                       'unknown_recipe -->')
    assert '`apero_loc`' in text and '(#const-group-CAL.LOC)' in text
    assert '(#const-group-TOOLS.STATIC)' in text
    assert 'unknown_recipe' not in text


def test_constants_directive_lists_a_group() -> None:
    """A group name in the directive links the group and each constant."""
    text = docs.expand('<!-- onboarding-constants: TOOLS.STATIC.WAVE -->')
    assert '(#const-group-TOOLS.STATIC.WAVE)' in text
    assert '[`WAVE_FIBER`](#const-TOOLS.STATIC.WAVE.WAVE_FIBER)' in text


def test_constants_named_in_the_text_link_to_their_section() -> None:
    """Inline-code constant and group names link to the constants section
    (full names, unique short names and groups; not headings, fenced code,
    existing links or other names)."""
    links = docs.constant_links()
    text = docs.link_constants(
        '## `WAVE_FIBER` heading\n'
        'Use `WAVE_FIBER`, `CAL.EXT`, `CAL.WAVE.CCF.RV_THRES_QC` and '
        '`DARK_DARK`; [`FIBERS`](#x) stays.\n'
        '```\n`WAVE_TOL`\n```\n', links)
    lines = text.split('\n')
    assert lines[0] == '## `WAVE_FIBER` heading'
    assert '[`WAVE_FIBER`](#const-TOOLS.STATIC.WAVE.WAVE_FIBER)' in lines[1]
    assert '[`CAL.EXT`](#const-group-CAL.EXT)' in lines[1]
    assert ('[`CAL.WAVE.CCF.RV_THRES_QC`]'
            '(#const-CAL.WAVE.CCF.RV_THRES_QC)') in lines[1]
    assert '`DARK_DARK`;' in lines[1] and '[`FIBERS`](#x)' in lines[1]
    assert lines[3] == '`WAVE_TOL`'
    # the static wavelength step links its settings
    section = [item for item in docs.sections()
               if item['id'] == docs.anchor('step', 'static_wave')][0]
    assert '(#const-TOOLS.STATIC.WAVE.INDEPENDENT)' in section['markdown']


def test_ari_description_expands_the_same_docs() -> None:
    """The ARI apero_new_inst fragment renders the GUI documentation."""
    meta, body = ari_docs.read_description('default', ari_docs.KIND_DEV_TOOLS,
                                           'apero_new_inst')
    assert isinstance(meta, dict)
    assert '<!-- onboarding-docs -->' not in body
    assert docs.full_markdown() in body


def test_gui_serves_rendered_sections() -> None:
    """The GUI docs route returns every section rendered to html."""
    response = gui.OnboardingApp().documentation(None)
    sections = json.loads(response.body)['sections']
    assert [section['id'] for section in sections] == [
        section['id'] for section in docs.sections()]
    step = sections[1]
    assert step['stage'] == controller.STAGES[0]
    assert '<h3 id="{0}">'.format(step['id']) in step['html']
