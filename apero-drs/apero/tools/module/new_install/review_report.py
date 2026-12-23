#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
The onboarding review report: a PDF for the APERO developers.

The report is laid out like a paper (reportlab): a title page with an
abstract, a table of contents, then numbered sections: the review summary,
the parameters changed from the base instrument, and one section per
calibration stage (what the stage does, the reviewer's mark, flags, quality
control, key values, the parameters used and the review figures). Tables and
figures are numbered and captioned. ``review.json`` holds the same data.
Neither has a file path of this computer (only file names).

Both are written to ``<workspace>/review/``: by **Download report** (with
the draft marks) and by Publish (with the approved review).

Created on 2026-12-22

@author: cook
"""
import io
import json
import re
import time
from html import escape
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from aperocore import drs_lang

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.review_report'
# the workspace folder of the report
REPORT_DIR = 'review'
# the review data copy
JSON_NAME = 'review.json'
# the quality control rows listed per stage (failed rows are always listed)
MAX_QC_ROWS = 60
# the JPEG quality of the embedded plots
JPEG_QUALITY = 90
# the page margins (points)
MARGIN = 62
# the largest plot width embedded in the report (pixels)
PLOT_PIXELS = 1400
# the colours of the report
COLOURS = dict(text='#111111', muted='#555555', accent='#1f3a68',
               bad='#b00020', warn='#a05a00', rule='#999999',
               shade='#f2f4f7', changed='#fff4e0')
# the text entries (40-530-NNNNN) of the stage names, statuses and the stage
# descriptions
STAGE_TEXT = dict(detector_static=71, preprocess=72, ref_pre_wave=73,
                  night_pre_wave=74, extract_lamps=75, static_wave=76,
                  ref_post_wave=77, night_post_wave=78)
STAGE_ABOUT = dict(detector_static=506, preprocess=507, ref_pre_wave=508,
                   night_pre_wave=509, extract_lamps=510, static_wave=511,
                   ref_post_wave=512, night_post_wave=513)
STATUS_TEXT = dict(pending=62, completed=63, skipped=64, stale=65)
# the flag texts and the flag fields they show
FLAG_TEXT = dict(not_completed=(466, ('status',)),
                 qc_failed=(467, ('count', 'names')),
                 step_failed=(468, ('step',)), step_stale=(469, ('step',)),
                 step_not_run=(470, ('step',)),
                 orders_missing=(471, ('file', 'solved', 'total')),
                 fiber_copied=(472, ('file', 'source')),
                 no_plots=(473, ()))


# =============================================================================
# Define functions
# =============================================================================
def _text(number: int, args: Optional[list] = None) -> str:
    """One onboarding text entry (40-530-NNNNN) in the configured language.

    :param number: The entry number.
    :param args: Format arguments.
    :return: The text.
    """
    return str(drs_lang.textentry(f'40-530-{number:05d}', args=args))


def _value(value) -> str:
    """A value as short text (lists and objects as JSON).

    :param value: Any JSON value.
    :return: The text.
    """
    if value is None:
        return '-'
    if isinstance(value, float):
        return f'{value:.6g}'
    if isinstance(value, (list, dict)):
        return json.dumps(value)
    return str(value)


def stage_name(stage: str) -> str:
    """The translated name of a stage.

    :param stage: Stage identifier.
    :return: The name.
    """
    return _text(STAGE_TEXT[stage]) if stage in STAGE_TEXT else stage


def status_name(status: str) -> str:
    """The translated name of a stage status.

    :param status: Stage status.
    :return: The name.
    """
    return _text(STATUS_TEXT[status]) if status in STATUS_TEXT else status


def flag_text(flag: dict) -> str:
    """The translated text of a review flag.

    :param flag: Flag (see review.stage_review).
    :return: The text.
    """
    if flag.get('code') not in FLAG_TEXT:
        return str(flag.get('code'))
    number, fields = FLAG_TEXT[flag['code']]
    args = []
    for field in fields:
        value = flag.get(field)
        if field == 'status':
            value = status_name(str(value))
        elif field == 'names':
            value = ', '.join(value or [])
        args.append(value)
    return _text(number, args=args or None)


def file_name(instrument: str) -> str:
    """The PDF name of a review report.

    :param instrument: Onboarded instrument name.
    :return: A safe file name.
    """
    safe = re.sub(r'[^A-Za-z0-9_.-]+', '_', str(instrument or 'instrument'))
    return f'{safe}_onboarding_review.pdf'


def _x(text) -> str:
    """Text escaped for a reportlab paragraph (line breaks kept).

    :param text: Any text.
    :return: The escaped text.
    """
    return escape(str(text)).replace('\n', '<br/>')


def _styles() -> Dict[str, object]:
    """The paragraph styles of the report (a paper layout).

    :return: dict of reportlab ParagraphStyle.
    """
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
    from reportlab.lib.styles import ParagraphStyle
    text = colors.HexColor(COLOURS['text'])
    muted = colors.HexColor(COLOURS['muted'])
    accent = colors.HexColor(COLOURS['accent'])
    body = ParagraphStyle('body', fontName='Times-Roman', fontSize=10,
                          leading=13, alignment=TA_JUSTIFY, textColor=text,
                          spaceAfter=6)
    return dict(
        body=body,
        title=ParagraphStyle('title', parent=body, fontName='Times-Bold',
                             fontSize=24, leading=30, alignment=TA_CENTER,
                             spaceAfter=10, textColor=accent),
        subtitle=ParagraphStyle('subtitle', parent=body, fontSize=15,
                                leading=20, alignment=TA_CENTER,
                                spaceAfter=4),
        meta=ParagraphStyle('meta', parent=body, fontSize=10.5,
                            alignment=TA_CENTER, textColor=muted,
                            spaceAfter=2),
        status=ParagraphStyle('status', parent=body, fontName='Times-Bold',
                              fontSize=11, alignment=TA_CENTER,
                              spaceBefore=8, spaceAfter=20),
        abstract_head=ParagraphStyle('abstract_head', parent=body,
                                     fontName='Times-Bold', fontSize=11,
                                     alignment=TA_CENTER, spaceAfter=4),
        abstract=ParagraphStyle('abstract', parent=body, leftIndent=36,
                                rightIndent=36, fontSize=10, leading=13.5),
        h1=ParagraphStyle('h1', parent=body, fontName='Times-Bold',
                          fontSize=15, leading=19, spaceBefore=6,
                          spaceAfter=8, alignment=0, textColor=accent),
        h2=ParagraphStyle('h2', parent=body, fontName='Times-Bold',
                          fontSize=11.5, leading=15, spaceBefore=10,
                          spaceAfter=4, alignment=0),
        caption=ParagraphStyle('caption', parent=body, fontSize=9,
                               leading=11.5, spaceBefore=4, spaceAfter=12),
        cell=ParagraphStyle('cell', parent=body, fontName='Helvetica',
                            fontSize=7.5, leading=9, alignment=0,
                            spaceAfter=0),
        cell_head=ParagraphStyle('cell_head', parent=body,
                                 fontName='Helvetica-Bold', fontSize=7.5,
                                 leading=9, alignment=0, spaceAfter=0),
        toc1=ParagraphStyle('toc1', parent=body, fontName='Times-Bold',
                            fontSize=10.5, leading=13, alignment=0,
                            spaceBefore=5, spaceAfter=0),
        toc2=ParagraphStyle('toc2', parent=body, fontSize=9, leading=10.5,
                            leftIndent=18, alignment=0, spaceAfter=0),
        flag_error=ParagraphStyle('flag_error', parent=body,
                                  textColor=colors.HexColor(COLOURS['bad']),
                                  leftIndent=12, spaceAfter=2),
        flag_warning=ParagraphStyle('flag_warning', parent=body,
                                    textColor=colors.HexColor(
                                        COLOURS['warn']),
                                    leftIndent=12, spaceAfter=2),
        flag_info=ParagraphStyle('flag_info', parent=body, textColor=muted,
                                 leftIndent=12, spaceAfter=2))


class _Report:
    """Builds the flowables of the report: numbered sections, tables and
    figures."""

    def __init__(self, root: Path, review_data: dict, decision: dict,
                 approved: bool):
        """Start a report.

        :param root: Workspace root (the plots are read from it).
        :param review_data: Review data (see review.build).
        :param decision: The marks, notes and override.
        :param approved: True when the review is approved.
        """
        self.root = root
        self.data = review_data
        self.decision = decision
        self.approved = approved
        self.styles = _styles()
        self.story: list = []
        self.section = 0
        self.subsection = 0
        self.tables = 0
        self.figures = 0

    # ------------------------------------------------------------------
    # building blocks
    # ------------------------------------------------------------------
    def paragraph(self, text: str, style: str = 'body',
                  escaped: bool = False) -> None:
        """Add a paragraph.

        :param text: The text.
        :param style: Style name (see _styles).
        :param escaped: True when the text is already reportlab markup.
        :return: None.
        """
        from reportlab.platypus import Paragraph
        self.story.append(Paragraph(text if escaped else _x(text),
                                    self.styles[style]))

    def heading(self, title: str, level: int = 1) -> None:
        """Add a numbered section (level 1) or subsection (level 2).

        :param title: The heading text.
        :param level: 1 or 2.
        :return: None.
        """
        from reportlab.platypus import CondPageBreak, Paragraph
        if level == 1:
            self.section += 1
            self.subsection = 0
            number = f'{self.section}'
            self.story.append(CondPageBreak(200))
        else:
            self.subsection += 1
            number = f'{self.section}.{self.subsection}'
            self.story.append(CondPageBreak(90))
        heading = Paragraph(f'{number}&nbsp;&nbsp;{_x(title)}',
                            self.styles[f'h{level}'])
        # the table of contents reads these (see _document)
        heading.toc_entry = (level - 1, f'{number}  {title}')
        self.story.append(heading)

    def table(self, header: List[str], rows: List[List[str]],
              widths: List[float], caption: str,
              styles: Optional[List[Optional[str]]] = None) -> None:
        """Add a numbered table (booktabs rules), caption above.

        :param header: Column titles.
        :param rows: Cell texts.
        :param widths: Column widths (fractions of the text width).
        :param caption: Caption text.
        :param styles: Per-row style: None, 'bad', 'warn', 'changed' or
                       'group' (a sub-heading row over all columns).
        :return: None.
        """
        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Table, TableStyle
        self.tables += 1
        self.story.append(Paragraph(
            f'<b>{_x(_text(504, args=[self.tables]))}</b> {_x(caption)}',
            self.styles['caption']))
        cell = self.styles['cell']
        styles = list(styles or []) + [None] * (len(rows) - len(styles or []))
        data = [[Paragraph(_x(text), self.styles['cell_head'])
                 for text in header]]
        for row, style in zip(rows, styles):
            colour = COLOURS.get(style) if style in ('bad', 'warn') else None
            if style == 'group':
                data.append([Paragraph(f'<i>{_x(text)}</i>', cell)
                             for text in row])
                continue
            data.append([Paragraph(f'<font color="{colour}">{_x(text)}</font>'
                                   if colour else _x(text), cell)
                         for text in row])
        table = Table(data, colWidths=[self.width * part for part in widths],
                      repeatRows=1, hAlign='LEFT')
        rule = colors.HexColor(COLOURS['text'])
        commands = [('LINEABOVE', (0, 0), (-1, 0), 1.0, rule),
                    ('LINEBELOW', (0, 0), (-1, 0), 0.6, rule),
                    ('LINEBELOW', (0, -1), (-1, -1), 1.0, rule),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('TOPPADDING', (0, 0), (-1, -1), 1.5),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 1.5),
                    ('LEFTPADDING', (0, 0), (-1, -1), 3),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 3)]
        for number, style in enumerate(styles, start=1):
            if style == 'changed':
                commands.append(('BACKGROUND', (0, number), (-1, number),
                                 colors.HexColor(COLOURS['changed'])))
            elif style == 'group':
                commands += [('SPAN', (0, number), (-1, number)),
                             ('BACKGROUND', (0, number), (-1, number),
                              colors.HexColor(COLOURS['shade'])),
                             ('TOPPADDING', (0, number), (-1, number), 3)]
        table.setStyle(TableStyle(commands))
        self.story.append(table)
        self.story.append(Paragraph('', self.styles['caption']))

    def figure(self, path: Path, caption: str) -> None:
        """Add a numbered figure, caption below, kept on one page.

        :param path: PNG file.
        :param caption: Caption markup (escaped).
        :return: None.
        """
        from PIL import Image as PILImage
        from reportlab.platypus import Image, KeepTogether, Paragraph
        with PILImage.open(path) as image:
            image = image.convert('RGB')
            if image.width > PLOT_PIXELS:
                image = image.resize(
                    (PLOT_PIXELS,
                     round(image.height * PLOT_PIXELS / image.width)),
                    PILImage.LANCZOS)
            buffer = io.BytesIO()
            # JPEG: reportlab embeds it as is (a much smaller report)
            image.save(buffer, format='JPEG', quality=JPEG_QUALITY)
            pixels = image.size
        buffer.seek(0)
        width = self.width
        height = width * pixels[1] / pixels[0]
        # tall plots are shrunk to leave room for the caption
        limit = self.height * 0.72
        if height > limit:
            width, height = width * limit / height, limit
        self.figures += 1
        self.story.append(KeepTogether([
            Image(buffer, width=width, height=height),
            Paragraph(f'<b>{_x(_text(505, args=[self.figures]))}</b> '
                      f'{caption}', self.styles['caption'])]))

    # ------------------------------------------------------------------
    # sections
    # ------------------------------------------------------------------
    @property
    def width(self) -> float:
        """The text width (points)."""
        from reportlab.lib.pagesizes import A4
        return A4[0] - 2 * MARGIN

    @property
    def height(self) -> float:
        """The text height (points)."""
        from reportlab.lib.pagesizes import A4
        return A4[1] - 2 * MARGIN

    def _counts(self) -> Tuple[int, int, int, int]:
        """The marked stages, errors, warnings and changed parameters.

        :return: (marked, errors, warnings, changed).
        """
        stages = self.data.get('stages') or []
        marks = self.decision.get('marks') or dict()
        marked = sum(1 for stage in stages if marks.get(stage['stage']) == 'ok')
        flags = [flag for stage in stages for flag in stage['flags']]
        errors = sum(1 for flag in flags if flag['level'] == 'error')
        warnings = sum(1 for flag in flags if flag['level'] == 'warning')
        parameters = self.data.get('parameters') or dict()
        changed = sum(len(parameters.get(key) or [])
                      for key in ('constants', 'configuration', 'static'))
        return marked, errors, warnings, changed

    def title_page(self) -> None:
        """The title, the run, the review status and the abstract.

        :return: None.
        """
        from reportlab.platypus import PageBreak, Spacer
        header = self.data.get('header') or dict()
        raw = header.get('raw') or dict()
        self.story.append(Spacer(1, 120))
        self.paragraph(_text(482), 'title')
        self.paragraph(_text(498, args=[header.get('instrument'),
                                        header.get('base_instrument')]),
                       'subtitle')
        self.story.append(Spacer(1, 12))
        self.paragraph(f"{_text(435)}: {_value(header.get('apero_version'))}",
                       'meta')
        self.paragraph(_text(483, args=[time.strftime(
            '%Y-%m-%d %H:%M %Z', time.localtime(
                header.get('generated') or time.time()))]), 'meta')
        status = _text(465) if self.approved else _text(484)
        colour = COLOURS['accent'] if self.approved else COLOURS['warn']
        self.paragraph(f'<font color="{colour}">{_x(status)}</font>',
                       'status', escaped=True)
        marked, errors, warnings, changed = self._counts()
        self.paragraph(_text(499), 'abstract_head')
        self.paragraph(_text(500, args=[
            header.get('instrument'), header.get('base_instrument'),
            header.get('apero_version'), raw.get('total', 0), marked,
            len(self.data.get('stages') or []), errors, warnings, changed]),
            'abstract')
        if self.decision.get('override'):
            self.paragraph(f'<font color="{COLOURS["bad"]}">'
                           f'{_x(_text(463))}</font>', 'abstract',
                           escaped=True)
        self.story.append(PageBreak())

    def contents(self) -> None:
        """The table of contents (filled by the second build pass).

        :return: None.
        """
        from reportlab.platypus import PageBreak, Paragraph
        from reportlab.platypus.tableofcontents import TableOfContents
        self.story.append(Paragraph(_x(_text(501)), self.styles['h1']))
        toc = TableOfContents()
        toc.levelStyles = [self.styles['toc1'], self.styles['toc2']]
        toc.dotsMinLevel = 0
        self.story.append(toc)
        self.story.append(PageBreak())

    def summary(self) -> None:
        """Section 1: the run and every stage's status, mark and flags.

        :return: None.
        """
        header = self.data.get('header') or dict()
        raw = header.get('raw') or dict()
        self.heading(_text(502))
        self.paragraph(_text(503, args=[self.tables + 2]))
        counts = ', '.join(f'{name} ({count})' for name, count in
                           (raw.get('dprtypes') or dict()).items())
        self.table([_text(442), _text(449)],
                   [[_text(433), _value(header.get('instrument'))],
                    [_text(434), _value(header.get('base_instrument'))],
                    [_text(435), _value(header.get('apero_version'))],
                    [_text(436), f"{raw.get('total', 0)}"
                                 f"{': ' + counts if counts else ''}"]],
                   [0.28, 0.72], _text(514))
        marks = self.decision.get('marks') or dict()
        notes = self.decision.get('notes') or dict()
        mark_text = dict(ok=_text(457), attention=_text(458))
        rows, styles = [], []
        for stage in self.data.get('stages') or []:
            errors = sum(1 for flag in stage['flags']
                         if flag['level'] == 'error')
            warnings = sum(1 for flag in stage['flags']
                           if flag['level'] == 'warning')
            mark = marks.get(stage['stage'])
            rows.append([f"{self.section + 2 + len(rows)}",
                         stage_name(stage['stage']),
                         status_name(stage['status']),
                         mark_text.get(mark, _text(485)),
                         f'{errors} / {warnings}'])
            styles.append('bad' if errors else
                          'warn' if mark != 'ok' else None)
        self.table([_text(515), _text(487), _text(451), _text(486),
                    _text(488)], rows, [0.08, 0.5, 0.13, 0.17, 0.12],
                   _text(516), styles)
        noted = [(stage['stage'], notes.get(stage['stage']))
                 for stage in self.data.get('stages') or []
                 if (notes.get(stage['stage']) or '').strip()]
        if noted:
            self.heading(_text(459), level=2)
            for stage, note in noted:
                self.paragraph(f'<b>{_x(stage_name(stage))}.</b> {_x(note)}',
                               escaped=True)
        if self.decision.get('override'):
            self.heading(_text(462), level=2)
            self.paragraph(f'<font color="{COLOURS["bad"]}">'
                           f'{_x(_text(463))}</font>', escaped=True)
            self.paragraph(_text(489, args=[self.decision.get(
                'override_note')]))

    def parameters(self) -> None:
        """Section 2: the parameters changed from the base instrument.

        :return: None.
        """
        parameters = self.data.get('parameters') or dict()
        self.heading(_text(437))
        self.paragraph(_text(517))
        constants = parameters.get('constants') or []
        configuration = parameters.get('configuration') or []
        statics = parameters.get('static') or []
        if not constants and not configuration and not statics:
            self.paragraph(f'<i>{_x(_text(438))}</i>', escaped=True)
            return
        if constants:
            self.table([_text(442), _text(443), _text(444), _text(445)],
                       [[row['name'], _value(row.get('base')),
                         _value(row.get('value')),
                         ', '.join(stage_name(stage)
                                   for stage in row.get('stages') or [])]
                        for row in constants],
                       [0.34, 0.18, 0.18, 0.30], _text(439))
        if configuration:
            change = dict(added=_text(478), changed=_text(479),
                          removed=_text(480))
            self.table([_text(442), _text(446), _text(443), _text(444)],
                       [[f"{row['kind']}: {row['name']}",
                         change.get(row['change'], row['change']),
                         _value(row.get('base')), _value(row.get('value'))]
                        for row in configuration],
                       [0.34, 0.12, 0.27, 0.27], _text(440))
        if statics:
            self.table([_text(442), _text(443), _text(444), _text(445)],
                       [[row['name'], _value(row.get('base')),
                         _value(row.get('value')),
                         stage_name(row.get('stage'))] for row in statics],
                       [0.34, 0.18, 0.18, 0.30], _text(441))

    def stage(self, stage: dict) -> None:
        """One section per calibration stage.

        :param stage: Stage review (see review.stage_review).
        :return: None.
        """
        name = stage['stage']
        self.heading(stage_name(name))
        if name in STAGE_ABOUT:
            self.paragraph(_text(STAGE_ABOUT[name]))
        # the review: status, attempts, mark, note and flags
        self.heading(_text(518), level=2)
        attempts = stage.get('attempts') or dict()
        mark = (self.decision.get('marks') or dict()).get(name)
        note = ((self.decision.get('notes') or dict()).get(name) or '').strip()
        mark_text = dict(ok=_text(457), attention=_text(458))
        colour = COLOURS['text'] if mark == 'ok' else COLOURS['warn']
        self.paragraph(
            f"<b>{_x(_text(451))}:</b> {_x(status_name(stage['status']))}. "
            f"{_x(_text(461, args=[attempts.get('count', 0), attempts.get('failed', 0)]))}. "
            f"<b>{_x(_text(486))}:</b> <font color=\"{colour}\">"
            f"{_x(mark_text.get(mark, _text(485)))}</font>."
            + (f" <b>{_x(_text(459))}:</b> {_x(note)}" if note else ''),
            escaped=True)
        if stage['flags']:
            for flag in stage['flags']:
                self.paragraph(f'&bull;&nbsp;{_x(flag_text(flag))}',
                               f"flag_{flag['level']}"
                               if flag['level'] in ('error', 'warning')
                               else 'flag_info', escaped=True)
        else:
            self.paragraph(f'<i>{_x(_text(519))}</i>', escaped=True)
        self._stage_qc(stage)
        self._stage_numbers(stage)
        self._stage_used(name)
        self._stage_figures(stage)

    def _stage_qc(self, stage: dict) -> None:
        """The quality control table of a stage (failed checks first).

        :param stage: Stage review.
        :return: None.
        """
        self.heading(_text(447), level=2)
        rows = sorted(stage.get('qc') or [], key=lambda row: bool(row['passed']))
        if not rows:
            self.paragraph(f'<i>{_x(_text(448))}</i>', escaped=True)
            return
        failed = sum(1 for row in rows if not row['passed'])
        shown = rows[:max(MAX_QC_ROWS, failed)]
        caption = _text(520, args=[len(rows), failed])
        if len(rows) > len(shown):
            caption += ' ' + _text(521, args=[len(shown), JSON_NAME])
        cells = []
        for row in shown:
            logic = '' if row.get('logic') == 'None' else row.get('logic')
            cells.append([row.get('step') or row.get('file') or '',
                          row['name'], _value(row['value']), logic or '',
                          _text(452) if row['passed'] else _text(453)])
        self.table([_text(477), _text(442), _text(449), _text(450),
                    _text(451)], cells, [0.18, 0.24, 0.14, 0.32, 0.12],
                   caption, [None if row['passed'] else 'bad'
                             for row in shown])

    def _stage_numbers(self, stage: dict) -> None:
        """The key values of a stage.

        :param stage: Stage review.
        :return: None.
        """
        if not stage.get('numbers'):
            return
        self.heading(_text(454), level=2)
        self.table([_text(442), _text(449), _text(522)],
                   [[f"{row['label']} ({row['key']})", _value(row['value']),
                     row['file']] for row in stage['numbers']],
                   [0.45, 0.2, 0.35], _text(523))

    def _stage_used(self, name: str) -> None:
        """Every parameter a stage runs with (changed values shaded).

        :param name: Stage identifier.
        :return: None.
        """
        used = (self.data.get('parameters') or dict()).get('used') or []
        groups = next((item['groups'] for item in used
                       if item.get('stage') == name), [])
        rows = [row for group in groups for row in group['rows']]
        if not rows:
            return
        self.heading(_text(491), level=2)
        changed = sum(1 for row in rows if row.get('changed'))
        cells, styles = [], []
        for group in groups:
            if not group['rows']:
                continue
            # a shaded sub-heading row per group
            cells.append([group.get('title') or group.get('group') or '',
                          '', '', ''])
            styles.append('group')
            for row in group['rows']:
                cells.append([row['name'], _value(row.get('value')),
                              _value(row.get('default')),
                              row.get('description') or ''])
                styles.append('changed' if row.get('changed') else None)
        self.table([_text(442), _text(449), _text(443), _text(524)], cells,
                   [0.34, 0.13, 0.13, 0.40],
                   _text(525, args=[len(rows), changed]), styles)

    def _stage_figures(self, stage: dict) -> None:
        """The review figures of a stage: what each shows and what to check.

        :param stage: Stage review.
        :return: None.
        """
        folder = (self.root / 'plots' / stage['stage']).resolve()
        plots = []
        for plot in stage.get('plots') or []:
            name = plot.get('file')
            if type(name) is not str or Path(name).name != name:
                continue
            path = folder / name
            if path.suffix == '.png' and path.is_file() \
                    and not path.is_symlink():
                plots.append((plot, path))
        if not plots and not stage.get('missing_plots'):
            return
        self.heading(_text(455), level=2)
        if plots:
            self.paragraph(_text(526))
        for plot, path in plots:
            title = ' '.join(str(plot.get('title') or plot.get('name'))
                             .split())
            if plot.get('run'):
                title = f"{plot['run']} · {title}"
            caption = f'<i>{_x(title)}.</i>'
            if plot.get('description'):
                caption += f" {_x(plot['description'])}"
            if plot.get('check'):
                caption += f" <b>{_x(_text(527))}</b> {_x(plot['check'])}"
            self.figure(path, caption)
        if stage.get('missing_plots'):
            self.paragraph(f"<i>{_x(_text(456, args=[', '.join(stage['missing_plots'])]))}</i>",
                           escaped=True)


def _document(path: Path, title: str, running: str):
    """The report document: A4, running head, page numbers and a table of
    contents (reportlab is imported here, only when a report is written).

    :param path: The PDF to write.
    :param title: PDF title.
    :param running: Running head text.
    :return: a reportlab BaseDocTemplate.
    """
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate

    class Document(BaseDocTemplate):
        """A4 report with a running head, page numbers and a table of
        contents."""

        def afterFlowable(self, flowable) -> None:
            """Register the section headings in the table of contents."""
            entry = getattr(flowable, 'toc_entry', None)
            if entry is not None:
                level, text = entry
                key = f'section-{self.seq.nextf("toc")}'
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(text, key, level=level)
                self.notify('TOCEntry', (level, _x(text), self.page, key))

    def decorate(canvas, doc) -> None:
        """Running head and page number (not on the title page)."""
        if doc.page == 1:
            return
        canvas.saveState()
        canvas.setFont('Times-Italic', 8.5)
        canvas.setFillColor(colors.HexColor(COLOURS['muted']))
        top = A4[1] - MARGIN + 14
        canvas.drawString(MARGIN, top, running)
        canvas.setStrokeColor(colors.HexColor(COLOURS['rule']))
        canvas.setLineWidth(0.4)
        canvas.line(MARGIN, top - 4, A4[0] - MARGIN, top - 4)
        canvas.setFont('Times-Roman', 9)
        canvas.drawCentredString(A4[0] / 2, MARGIN - 24, str(doc.page))
        canvas.restoreState()

    document = Document(str(path), pagesize=A4, title=title,
                        creator='apero_new_inst', leftMargin=MARGIN,
                        rightMargin=MARGIN, topMargin=MARGIN,
                        bottomMargin=MARGIN)
    frame = Frame(MARGIN, MARGIN, document.width, document.height, id='text')
    document.addPageTemplates([PageTemplate(id='page', frames=[frame],
                                            onPage=decorate)])
    return document


def write(root: Path, review_data: dict, decision: dict, approved: bool,
          folder: Optional[Path] = None) -> Tuple[Path, Path]:
    """Write the PDF report and review.json to ``<workspace>/review/``.

    :param root: Workspace root (resolved; the plots are read from it).
    :param review_data: Review data (see review.build).
    :param decision: The marks, notes and override (approved or draft).
    :param approved: True when the review is approved.
    :param folder: Where to write (default ``<workspace>/review/``).
    :return: (pdf path, json path).
    """
    folder = root / REPORT_DIR if folder is None else Path(folder)
    folder.mkdir(exist_ok=True)
    header = review_data.get('header') or dict()
    pdf_path = folder / file_name(header.get('instrument'))
    report = _Report(root, review_data, decision, approved)
    report.title_page()
    report.contents()
    report.summary()
    report.parameters()
    for stage in review_data.get('stages') or []:
        report.stage(stage)
    running = (f"{_text(482)} · {header.get('instrument')} "
               f"({header.get('base_instrument')}) · "
               f"APERO {header.get('apero_version')}")
    temporary = pdf_path.with_suffix('.pdf.tmp')
    document = _document(temporary, f"{_text(482)}: "
                                    f"{header.get('instrument')}", running)
    # two passes: the second fills the table of contents page numbers
    document.multiBuild(report.story)
    temporary.replace(pdf_path)
    json_path = folder / JSON_NAME
    copy = dict(review_data, decision=decision, approved=approved)
    copy.pop('revision', None)
    json_path.write_text(json.dumps(copy, indent=1, default=str),
                         encoding='utf-8')
    return pdf_path, json_path


# =============================================================================
# End of code
# =============================================================================
