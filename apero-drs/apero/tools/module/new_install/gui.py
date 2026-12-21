#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Provide a restricted, profile-free onboarding application."""

import argparse
import base64
import html
import json
import os
import re
import secrets
import socket
import stat
import threading
import time
import webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, cast
from urllib.parse import urlsplit

import apero as base
import psutil
from aperocore.gui import progress_tree
from aperocore.gui import webapp
from aperocore import drs_lang
from apero.tools.module.new_install import cli
from apero.tools.module.new_install import controller
from apero.tools.module.new_install import diagnostics
from apero.tools.module.new_install import docs
from apero.tools.module.new_install import execution
from apero.tools.module.new_install import raw
from apero.tools.module.new_install import runner
from apero.tools.module.new_install import stage_parameters
from apero.tools.module.new_install import workflow
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.gui'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
STATIC = Path(__file__).parent / 'static'
MAX_BODY = 1024 * 1024
MAX_DRAFT = 512 * 1024
# the most progress file bytes read for a stage step tree
PROGRESS_READ_LIMIT = 4 * 1024 * 1024
# newest part of a stage plot stream index that is read (one plot set per
#    preprocessed file)
PLOT_INDEX_BYTES = 8 * 1024 * 1024
# newest part of one recipe log shown on the page
RUN_LOG_BYTES = 512 * 1024
BASES = ('SPIROU', 'NIRPS_HA', 'NIRPS_HE')
# a run of a run list in the progress tree: 'ID00001 SHORTNAME file ...'
RUN_ITEM_KEY = re.compile(r'^ID\d+\s+(\S+)')

# =============================================================================
# Define classes
# =============================================================================
class OnboardingApp(webapp.GuiApp):
    """Keep the shared framework's powerful default API unavailable."""

    app_static_dir = str(STATIC)

    def __init__(self) -> None:
        """Create a fresh token and register only the onboarding API.

        :return: None.
        """
        self.token = secrets.token_urlsafe(32)
        self.server: Optional[ThreadingHTTPServer] = None
        self._active_job_dir: Optional[str] = None
        # when each stage's process was first seen ended but not yet recorded
        self.finishing: Dict[str, float] = dict()
        super().__init__()

    def _add_core_routes(self) -> None:
        """Do not register filesystem, process, job, or figure routes.

        :return: None.
        """

    def job_dir(self) -> Optional[str]:
        """Return the job log directory of the validated opened workspace.

        :return: Private workspace jobs directory, or None before opening.
        """
        return self._active_job_dir

    def add_routes(self) -> None:
        """Register the three explicitly supported operations.

        :return: None.
        """
        self.add_post('/api/create', self.create)
        self.add_post('/api/reset-workspace', self.reset_workspace)
        self.add_post('/api/open', self.open_workspace)
        self.add_post('/api/draft', self.draft)
        self.add_post('/api/scan', self.scan)
        self.add_post('/api/header-index', self.header_index)
        self.add_post('/api/directories', self.directories)
        self.add_post('/api/workspace-info', self.workspace_info)
        self.add_post('/api/prepare', self.prepare)
        self.add_post('/api/add-definition', self.add_definition)
        self.add_post('/api/input-files', self.input_files)
        self.add_post('/api/revalidate', self.revalidate)
        self.add_post('/api/transition', self.transition)
        self.add_post('/api/run-stage', self.run_stage)
        self.add_post('/api/stage-parameters', self.stage_parameters)
        self.add_post('/api/docs', self.documentation)
        self.add_post('/api/stage-log', self.stage_log)
        self.add_post('/api/stop-stage', self.stop_stage)
        self.add_post('/api/file-run', self.file_run)
        self.add_post('/api/step-run', self.step_run)
        self.add_post('/api/stage-plot', self.stage_plot)
        self.add_post('/api/stage-figure', self.stage_figure)
        self.add_post('/api/figure/send', self.api_figure_send)
        self.add_post('/api/figure/close', self.api_figure_close)
        self.add_post('/api/shutdown', self.shutdown)

    def render_page(self) -> str:
        """Render translated labels and a token, without any selected paths.

        :return: The localized HTML document.
        """
        page = (STATIC / 'index.html').read_text(encoding='utf-8')
        page = page.replace('XX_CSRF_XX', html.escape(self.token, quote=True))
        for number in range(44, 389):
            label = html.escape(cli._text(number), quote=True)
            page = page.replace(f'XX_T{number}_XX', label)
        page = page.replace(
            '</head>',
            '<script src="/static/core/gui_core.js"></script>'
            '<script src="/static/core/gui_files.js"></script></head>')
        # the shared plot viewer (apero_queue's interactive lightbox)
        page = page.replace('</body>', webapp.lightbox_html() + '</body>')
        return page

    def handle(self, request: webapp.Request) -> webapp.Response:
        """Restrict dispatch, validate every POST token and sanitize errors.

        :param request: Parsed framework request.
        :return: Restricted response.
        """
        try:
            if request.method == 'POST':
                supplied = request.body.get('csrf')
                if type(supplied) is not str or not supplied.isascii():
                    return webapp.Response.error(cli._text(58), 403)
                if not secrets.compare_digest(supplied, self.token):
                    return webapp.Response.error(cli._text(58), 403)
                route = self.post_routes.get(request.route)
                if route is None:
                    return webapp.Response.error(cli._text(59), 404)
                return route(request)
            if request.method == 'GET':
                figure_assets = ('/api/figure/mpl.js', '/api/figure/mpl.css')
                if request.route in figure_assets:
                    return self.api_figure_asset(request)
                if request.route == '/api/figure/poll':
                    return self.api_figure_poll(request)
                if request.route.startswith('/_images/'):
                    return super().handle(request)
                if request.route in ('/', '/index.html'):
                    return webapp.Response.html(self.render_page())
                assets = ('/static/core/gui_base.css',
                          '/static/core/gui_core.js',
                          '/static/core/gui_files.js',
                          '/static/app/onboarding.css',
                          '/static/app/onboarding.js',
                          '/static/app/apero_icon.ico')
                if request.route in assets:
                    if request.route == '/static/app/apero_icon.ico':
                        package = Path(__file__).resolve().parents[3]
                        icon = (package / 'tools' / 'module' / 'processing' /
                                'gui' / 'static' / 'apero_icon.ico')
                        if not icon.is_file():
                            icon = (package / 'setup' / 'gui' / 'static' /
                                    'apero_icon.ico')
                        if not icon.is_file():
                            return webapp.Response.error('not found', 404)
                        return webapp.Response(icon.read_bytes(),
                                               'image/x-icon')
                    return self._static(request.route)
            return webapp.Response.error(cli._text(59), 404)
        except Exception as error:
            if 'Unsupported workspace manifest version' in str(error):
                return webapp.Response.error(cli._text(279), 409)
            if request.route == '/api/create':
                message = '{0} {1}'.format(
                    cli._text(66), diagnostics.safe_error(error))
            else:
                message = diagnostics.safe_error(error)
            return webapp.Response.error(message, 400)

    def directories(self, request: webapp.Request) -> webapp.Response:
        """List real subdirectories for the workspace path pickers.

        The endpoint lists names and resolves paths only. It never reads files,
        follows directory symlinks, creates directories or permits writes.

        :param request: CSRF-authenticated path request.
        :return: Bounded directory path, parent and child directories.
        :raises ValueError: If the requested path is missing or not a directory.
        """
        value = request.body.get('path', '')
        if type(value) is not str or len(value) > 4096 or '\x00' in value:
            raise ValueError
        selected = Path(value).expanduser() if value else Path.home()
        if not selected.is_absolute():
            selected = Path.cwd() / selected
        selected = Path(os.path.abspath(str(selected)))
        current = Path(selected.anchor)
        for part in selected.parts[1:]:
            current = current / part
            info = current.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                raise ValueError
        entries = []
        files = []
        include_files = request.body.get('include_files', False)
        if type(include_files) is not bool:
            raise ValueError('File selection option must be a boolean')
        truncated = False
        names = sorted(selected.iterdir(), key=lambda item: item.name.lower())
        for entry in names:
            if entry.is_symlink():
                continue
            try:
                if entry.is_dir():
                    entries.append(dict(name=entry.name, path=str(entry)))
                elif (include_files and entry.is_file() and
                      entry.name.lower().endswith(('.fits', '.fits.gz'))):
                    files.append(dict(name=entry.name, path=str(entry)))
            except OSError:
                continue
            if len(entries) == 2000:
                truncated = True
                break
        parent = str(selected.parent) if selected.parent != selected else None
        return webapp.Response.json(dict(path=str(selected), parent=parent,
                         entries=entries, files=files[:2000],
                         truncated=truncated))

    def workspace_info(self, request: webapp.Request) -> webapp.Response:
        """Inspect an existing directory before collecting workspace inputs.

        :param request: Authenticated request containing the directory path.
        :return: Directory state and validated saved workspace metadata.
        """
        import aperocore

        selected = request.body.get('workspace')
        if type(selected) is not str or not selected.strip():
            raise ValueError('Select a workspace directory first')
        protected: list[workspace.PathValue] = [
            cli._checkout(), str(Path(base.__file__).resolve().parent),
            str(Path(aperocore.__file__).resolve().parent)]
        path = workspace._paths(selected, protected)
        try:
            with workspace._workspace_dir(path, create=False) as directory:
                entries = set(os.listdir(directory))
        except FileNotFoundError:
            return webapp.Response.json(dict(status='missing'))
        if not entries:
            return webapp.Response.json(dict(status='empty'))
        if workspace.MANIFEST not in entries:
            return webapp.Response.json(dict(status='nonempty'))
        manifest = workspace.load_manifest(path, protected)
        saved = manifest.get('inputs', {})
        raw_root, roots = cli._roots(saved.get('raw_root', ''),
                                     saved.get('protected_roots', []))
        manifest = workspace.load_manifest(path, roots)
        if manifest['inputs'] != dict(raw_root=raw_root,
                                      protected_roots=roots):
            raise ValueError('Saved workspace inputs changed; check the '
                             'raw directory and protected roots')
        return webapp.Response.json(dict(
            status='workspace', workspace_id=manifest['workspace_id'],
            instrument=manifest['instrument'],
            base_instrument=manifest['base_instrument'], raw=raw_root,
            protected_roots=roots))

    def create(self, request: webapp.Request) -> webapp.Response:
        """Create an initial workspace with its validated selection recorded.

        :param request: Validated token and explicit workspace inputs.
        :return: Initial visible navigation state or a safe diagnostic.
        """
        try:
            options = _options(request.body)
            raw_path = Path(options.raw)
            if not raw_path.exists() or not raw_path.is_dir():
                return webapp.Response.error(cli._text(173), 400)
            workspace_path = Path(options.workspace).absolute()
            if not workspace_path.parent.exists():
                return webapp.Response.error(cli._text(172), 400)
            raw_root, roots = cli._roots(options.raw, options.protect)
            init_args = [options.workspace, roots, raw_root,
                         options.instrument, options.base]
            controller.initialize(*init_args)
        except ValueError as error:
            reason = str(error)
            if 'overlaps a protected root' in reason:
                return webapp.Response.error(cli._text(171), 400)
            if 'must be empty' in reason:
                try:
                    existing = workspace.load_manifest(options.workspace, roots)
                except (OSError, ValueError):
                    return webapp.Response.error(cli._text(170), 400)
                return webapp.Response.json(dict(
                    error=cli._text(189), code='existing-workspace',
                    workspace_id=existing['workspace_id'],
                    instrument=existing['instrument'],
                    base_instrument=existing['base_instrument'],
                    raw=existing['inputs'].get('raw_root'),
                    protected_roots=existing['inputs'].get('protected_roots')),
                    409)
            return webapp.Response.error(cli._text(174), 400)
        except FileNotFoundError:
            return webapp.Response.error(cli._text(172), 400)
        except OSError:
            return webapp.Response.error(cli._text(174), 400)
        job_dir = Path(options.workspace).resolve(strict=True) / 'jobs'
        job_dir.mkdir(mode=0o700, exist_ok=True)
        self._active_job_dir = str(job_dir)
        return webapp.Response.json(_progress(options))

    def reset_workspace(self, request: webapp.Request) -> webapp.Response:
        """Reset an explicitly confirmed onboarding workspace identity.

        :param request: Existing workspace identity and fresh form values.
        :return: Fresh visible workspace state or a safe diagnostic.
        """
        confirmation = request.body.get('confirmation')
        expected_id = request.body.get('workspace_id')
        if confirmation != 'RESET' or type(expected_id) is not str:
            return webapp.Response.error(cli._text(190), 400)
        try:
            options = _options(request.body)
            raw_root, roots = cli._roots(options.raw, options.protect)
            controller.reset(options.workspace, roots, expected_id, raw_root,
                             options.instrument, options.base)
            job_dir = Path(options.workspace).resolve(strict=True) / 'jobs'
            job_dir.mkdir(mode=0o700, exist_ok=True)
            self._active_job_dir = str(job_dir)
            return webapp.Response.json(_progress(options))
        except (OSError, ValueError):
            return webapp.Response.error(cli._text(191), 400)

    def draft(self, request: webapp.Request) -> webapp.Response:
        """Save a bounded UI draft in the validated workspace manifest.

        :param request: Open workspace identity, revision and plain draft.
        :return: New revision or sanitized validation failure.
        """
        options = _options(request.body)
        progress = _progress(options)
        revision = request.body.get('revision')
        expected_id = request.body.get('workspace_id')
        state = request.body.get('state')
        if (type(revision) is not int or revision != progress['revision'] or
                expected_id != progress['workspace_id']):
            return webapp.Response.error(cli._text(206), 409)
        if type(state) is not dict:
            return webapp.Response.error(cli._text(174), 400)
        if len(json.dumps(state)) > MAX_DRAFT:
            return webapp.Response.error(cli._text(280), 413)
        selected_headers = state.get('selected_headers', [])
        classifications = state.get('classifications', {})
        if (type(selected_headers) is not list or len(selected_headers) > 64 or
                type(classifications) is not dict or
                len(classifications) > 1000):
            return webapp.Response.error(cli._text(174), 400)
        raw_root, roots, manifest = cli._verified_manifest(options)
        if manifest['outputs'].get('ui_draft') == state:
            return webapp.Response.json(dict(
                revision=manifest['revision'],
                workspace_id=manifest['workspace_id']))
        outputs = dict(manifest['outputs'])
        outputs['ui_draft'] = state
        updated = workspace.update_manifest(
            options.workspace, roots, revision, dict(outputs=outputs))
        return webapp.Response.json(dict(revision=updated['revision'],
                                         workspace_id=updated['workspace_id']))

    def open_workspace(self, request: webapp.Request) -> webapp.Response:
        """Open a workspace using the exact stored identity and roots.

        :param request: Validated token and explicit workspace inputs.
        :return: Visible navigation state.
        """
        options = _options(request.body)
        result = _progress(options)
        raw_root, roots, manifest = cli._verified_manifest(options)
        result['ui_draft'] = manifest['outputs'].get('ui_draft', {})
        job_dir = Path(options.workspace).resolve(strict=True) / 'jobs'
        job_dir.mkdir(mode=0o700, exist_ok=True)
        self._active_job_dir = str(job_dir)
        return webapp.Response.json(result)

    def header_index(self, request: webapp.Request) -> webapp.Response:
        """Index header metadata for searchable raw-file identification.

        :param request: Workspace identity and revision request.
        :return: Bounded header names, comments, examples and DPRTYPE options.
        """
        options = _options(request.body)
        progress = _progress(options)
        stages = {step['id']: step['status'] for step in progress['steps']}
        if stages.get('workspace') != 'completed' or 'raw' not in stages:
            raise ValueError
        if request.body.get('revision') != progress['revision']:
            raise ValueError
        if request.body.get('workspace_id') != progress['workspace_id']:
            raise ValueError
        raw_root, roots, manifest = cli._verified_manifest(options)
        if manifest['revision'] != progress['revision']:
            raise ValueError
        scan_args = [raw_root, [], cli.SCAN_MAX_FILES, cli.SCAN_MAX_DEPTH,
                     cli.SCAN_MAX_HEADER_BYTES]
        result = raw.scan_raw(*scan_args, index_only=True)
        index: dict[str, dict] = dict()
        for record in result['records']:
            seen = set()
            for card in record['cards']:
                name = card['name'].upper()
                if not name.strip():
                    continue
                item = index.setdefault(
                    name, dict(name=name, occurrences=0, files=0,
                               comments=[], examples=[]))
                comment = card.get('comment', '')
                if comment and comment not in item['comments']:
                    if len(item['comments']) < 3:
                        item['comments'].append(comment)
                if 'value' in card and card['value'] not in item['examples']:
                    if len(item['examples']) < 3:
                        item['examples'].append(card['value'])
                item['occurrences'] += 1
                if name not in seen:
                    item['files'] += 1
                    seen.add(name)
        result['cards'] = sorted(index.values(), key=lambda item: item['name'])
        result['dprtypes'] = workflow.dprtypes(options.base)
        for record in result['records']:
            record.pop('cards', None)
        return webapp.Response.json(result)

    def scan(self, request: webapp.Request) -> webapp.Response:
        """Inspect raw cards only while the previously opened state matches.

        :param request: Inputs, revision, workspace identity and card names.
        :return: Bounded raw scanner observations.
        """
        options = _options(request.body)
        # Check the opened workspace before each bounded, read-only scan.
        progress = _progress(options)
        stages = {step['id']: step['status'] for step in progress['steps']}
        if stages.get('workspace') != 'completed' or 'raw' not in stages:
            raise ValueError
        revision = request.body.get('revision')
        if type(revision) is not int or revision != progress['revision']:
            raise ValueError
        if request.body.get('workspace_id') != progress['workspace_id']:
            raise ValueError
        cards = request.body.get('cards')
        if type(cards) is not list or not 1 <= len(cards) <= 64:
            raise ValueError
        if any(type(card) is not str or len(card) > 80 for card in cards):
            raise ValueError
        raw_root, roots, manifest = cli._verified_manifest(options)
        if manifest['revision'] != revision:
            raise ValueError
        if manifest['workspace_id'] != progress['workspace_id']:
            raise ValueError
        scan_args = [raw_root, cards, cli.SCAN_MAX_FILES, cli.SCAN_MAX_DEPTH,
                     cli.SCAN_MAX_HEADER_BYTES]
        return webapp.Response.json(raw.scan_raw(*scan_args))

    def prepare(self, request: webapp.Request) -> webapp.Response:
        """Prepare one explicitly selected guided stage.

        :param request: Existing workspace inputs, revision and stage options.
        :return: Stage preparation JSON with the new manifest revision.
        """
        options = _options(request.body)
        progress = _progress(options)
        revision = request.body.get('revision')
        stage = request.body.get('stage')
        if type(stage) is not str:
            raise ValueError
        if type(revision) is not int or revision != progress['revision']:
            if stage == 'configuration':
                return webapp.Response.error(cli._text(206), 409)
            raise ValueError
        stage_options = request.body.get('options', dict())
        if type(stage_options) is not dict:
            raise ValueError
        if stage in ('scaffold', 'configuration'):
            stage_options = dict(stage_options)
            stage_options['checkout'] = cli._checkout()
        raw_root, roots, manifest = cli._verified_manifest(options)
        try:
            result = workflow.prepare_stage(options.workspace, roots,
                                            stage, stage_options)
        except ValueError as error:
            reason = str(error)
            if stage == 'scaffold':
                if 'not empty' in reason:
                    return webapp.Response.error(cli._text(219), 400)
                if 'unavailable' in reason or 'checkout' in reason.lower():
                    return webapp.Response.error(cli._text(220), 400)
                if 'Stale workspace revision' in reason:
                    return webapp.Response.error(cli._text(206), 409)
                return webapp.Response.error(diagnostics.safe_error(error), 400)
            if stage != 'configuration':
                raise
            if 'Stale workspace revision' in reason:
                return webapp.Response.error(cli._text(206), 409)
            if 'scaffold' in reason.lower():
                return webapp.Response.error(cli._text(207), 400)
            if 'not ready' in reason.lower():
                return webapp.Response.error(cli._text(208), 400)
            return webapp.Response.error(diagnostics.safe_error(error), 400)
        review = result.get('result', {}).get('review', {})
        _review_documentation(review)
        return webapp.Response.json(result)

    def input_files(self, request: webapp.Request) -> webapp.Response:
        """List FITS files for an explicit engineering-flat selection.

        :param request: Validated workspace and selected directory.
        :return: Bounded names and absolute file paths; no file contents.
        """
        options = _options(request.body)
        raw_root, roots, manifest = cli._verified_manifest(options)
        selected = request.body.get('path', options.raw)
        if type(selected) is not str:
            raise ValueError('A directory is required')
        root = Path(selected).expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ValueError('A directory is required')
        if not root.is_relative_to(Path(raw_root).resolve(strict=True)):
            raise ValueError('Choose a directory below the selected raw root')
        raw_root = Path(raw_root).resolve(strict=True)
        raw_decision = manifest.get('steps', {}).get('raw', {}).get(
            'decision', {})
        classifications = raw_decision.get('classifications', {})
        files = [dict(name=item.name, path=str(item),
                      relative=str(item.relative_to(raw_root)),
                      dprtype=classifications.get(
                          item.relative_to(raw_root).as_posix(),
                          classifications.get(item.name)))
                 for item in sorted(root.iterdir())
                 if item.is_file() and not item.is_symlink()
                 and item.name.lower().endswith(('.fits', '.fits.gz'))][:500]
        return webapp.Response.json(dict(path=str(root), files=files))

    def add_definition(self, request: webapp.Request) -> webapp.Response:
        """Create a definition only in the currently reviewed scaffold.

        :param request: Validated workspace and constructor values.
        :return: Refreshed configuration review and manifest revision.
        """
        from apero.tools.module.new_install import scaffold
        from apero.tools.module.new_install import discovery

        options = _options(request.body)
        raw_root, roots, manifest = cli._verified_manifest(options)
        if request.body.get('revision') != manifest['revision']:
            raise ValueError('Stale workspace revision')
        configuration = manifest.get('steps', {}).get('configuration', {})
        if configuration.get('status') == 'completed':
            raise ValueError('Reopen Configuration before adding definitions')
        values = request.body.get('values')
        if type(values) is not dict:
            raise ValueError('Definition fields are required')
        scaffold.add_definition(options.workspace, roots,
                                request.body.get('group'), values)
        result = discovery.discover(options.workspace, roots, cli._checkout())
        outputs = dict(manifest['outputs'])
        outputs['discovery'] = result
        updated = workspace.update_manifest(options.workspace, roots,
                                            manifest['revision'],
                                            dict(outputs=outputs))
        result['review'] = discovery.configuration_review(result, updated)
        _review_documentation(result['review'])
        return webapp.Response.json(dict(result=result,
                                         revision=updated['revision']))

    def revalidate(self, request: webapp.Request) -> webapp.Response:
        """Revalidate a persisted raw snapshot against the same root.

        :param request: Existing workspace inputs and revision.
        :return: Equal status and the saved/current raw observations.
        """
        options = _options(request.body)
        progress = _progress(options)
        revision = request.body.get('revision')
        if type(revision) is not int or revision != progress['revision']:
            raise ValueError
        raw_root, roots, manifest = cli._verified_manifest(options)
        return webapp.Response.json(workflow.revalidate_raw(
            options.workspace, roots))

    def run_stage(self, request: webapp.Request) -> webapp.Response:
        """Launch one prepared, allowlisted APERO execution stage.

        :param request: Validated workspace, revision, stage and stage options.
        :return: Shared JobManager launch status and prepared command metadata.
        """
        options = _options(request.body)
        progress = _progress(options)
        revision = request.body.get('revision')
        stage = request.body.get('stage')
        stage_options = request.body.get('options', dict())
        if type(revision) is not int:
            raise ValueError
        if revision != progress['revision']:
            # the page refreshes its revision and asks again
            return webapp.Response.error(cli._text(355), 409)
        if type(stage) is not str or type(stage_options) is not dict:
            raise ValueError
        raw_root, roots, manifest = cli._verified_manifest(options)
        state = controller.progress(options.workspace, roots)
        visible = {item['id']: item for item in state['steps']}
        if stage not in visible or not visible[stage]['can_complete']:
            raise ValueError
        try:
            prepared = runner.prepare(
                options.workspace, roots, stage,
                stage_options.get('include_optional'), stage_options)
        except ValueError as error:
            if 'excluded definitions:' in str(error):
                names = str(error).split(':', 1)[1].strip()
                message = drs_lang.textentry('40-530-00243', args=[names])
                return webapp.Response.error(str(message), 400)
            if 'Detector setup requires' in str(error):
                return webapp.Response.error(cli._text(241), 400)
            if 'checkpoint' in str(error).lower():
                return webapp.Response.error(cli._text(301), 400)
            if 'Wavelength setup requires' in str(error):
                return webapp.Response.error(cli._text(304), 400)
            if 'stage parameter' in str(error).lower():
                return webapp.Response.error(cli._text(371), 400)
            if stage == 'static_wave':
                return webapp.Response.error(cli._text(315), 400)
            if stage != 'detector_static':
                raise
            reason = str(error)
            if 'Profile target is incomplete' in reason:
                return webapp.Response.error(cli._text(227), 400)
            if 'template is unavailable' in reason:
                return webapp.Response.error(cli._text(228), 400)
            if 'not ready for execution' in reason:
                return webapp.Response.error(cli._text(229), 400)
            return webapp.Response.error(cli._text(230), 400)
        result = runner.launch(self.jobs, prepared, options.workspace, roots)
        if result.get('started'):
            current = workspace.load_manifest(options.workspace, roots)
            result['revision'] = current['revision']
            result['command'] = prepared['display']
            result['stage'] = stage
        return webapp.Response.json(result)

    def stop_stage(self, request: webapp.Request) -> webapp.Response:
        """Stop the running job of one execution stage (to run it again).

        The attempt is recorded failed when the process ends; the stage is
        not approved.

        :param request: Validated workspace identity and stage.
        :return: dict(success, message) from the shared JobManager.
        """
        options = _options(request.body)
        _progress(options)
        stage = request.body.get('stage')
        if stage not in execution.EXECUTION_STAGES:
            raise ValueError
        cli._verified_manifest(options)
        result = self.jobs.stop(stage)
        if not result.get('success'):
            return webapp.Response.error(cli._text(381), 400)
        return webapp.Response.json(result)

    def file_run(self, request: webapp.Request) -> webapp.Response:
        """The latest plots and recipe log of one preprocessed file.

        :param request: Validated workspace identity, stage and file.
        :return: dict(file, plots, log): plots are the newest streamed
            figures of the file's latest run; log is dict(path, lines,
            truncated) of the newest recipe log naming the file, or None.
        """
        options = _options(request.body)
        progress = _progress(options)
        stage = request.body.get('stage')
        name = request.body.get('file')
        if stage != 'preprocess' or type(name) is not str:
            raise ValueError
        raw_root, roots, manifest = cli._verified_manifest(options)
        if name not in runner.preprocess_files(manifest):
            raise ValueError
        workspace = Path(options.workspace).resolve(strict=True)
        plots = [entry for entry in
                 _stage_plot_entries(workspace / 'plots' / stage)
                 if name in _plot_entry_files(entry)]
        log = None
        path = runner.preprocess_file_log(workspace / 'profile_data', name)
        if path is not None:
            read = webapp.read_log(webapp.empty_log(), str(path), -1, True,
                                   max_bytes=RUN_LOG_BYTES)
            log = dict(path=str(path), truncated=read['truncated'],
                       lines=read['text'].splitlines())
        return webapp.Response.json(dict(revision=progress['revision'],
                                         file=name, plots=plots, log=log))

    def step_run(self, request: webapp.Request) -> webapp.Response:
        """The plots and recipe logs of the latest run of one recipe step.

        :param request: Validated workspace identity, stage, step key and
            optional log index (0 = newest).
        :return: dict(key, plots, logs, log): plots are the streamed
            figures of the step's latest run; logs the paths of its recipe
            logs (newest first); log is dict(path, lines, truncated) of the
            chosen one, or None.
        """
        options = _options(request.body)
        progress = _progress(options)
        stage = request.body.get('stage')
        key = request.body.get('key')
        index = request.body.get('log_index', 0)
        if (stage not in execution.EXECUTION_STAGES or stage == 'preprocess'
                or type(key) is not str or type(index) is not int
                or index < 0):
            raise ValueError
        raw_root, roots, manifest = cli._verified_manifest(options)
        steps = {step['key']: step for step in
                 runner.processing_step_states(manifest, stage)}
        if key not in steps:
            raise ValueError
        step = steps[key]
        instrument = manifest['base_instrument']
        workspace = Path(options.workspace).resolve(strict=True)
        plots = [entry for entry in
                 _stage_plot_entries(workspace / 'plots' / stage)
                 if _plot_entry_step(entry, step, instrument)]
        logs = runner.step_logs(workspace / 'profile_data', instrument, step)
        log = None
        if index < len(logs):
            read = webapp.read_log(webapp.empty_log(), str(logs[index]), -1,
                                   True, max_bytes=RUN_LOG_BYTES)
            log = dict(path=str(logs[index]), truncated=read['truncated'],
                       lines=read['text'].splitlines())
        return webapp.Response.json(dict(
            revision=progress['revision'], key=key, plots=plots,
            logs=[path.name for path in logs], log_index=index, log=log))

    def stage_log(self, request: webapp.Request) -> webapp.Response:
        """Return the tail and status of one onboarding stage job.

        :param request: Validated workspace identity and stage.
        :return: Shared JobManager log and process status.
        """
        options = _options(request.body)
        progress = _progress(options)
        stage = request.body.get('stage')
        if type(stage) is not str:
            raise ValueError
        result = self.jobs.get(stage)
        result['revision'] = progress['revision']
        workspace = Path(options.workspace).resolve(strict=True)
        plot_root = workspace / 'plots' / stage
        plots = []
        if plot_root.is_dir():
            for path in sorted(plot_root.glob('*.png'))[-20:]:
                plots.append(path.name)
        result['plots'] = plots
        plot_entries = _stage_plot_entries(plot_root)
        result['plot_entries'] = plot_entries[-200:]
        data_root = workspace / 'profile_data'
        patterns = {
            'detector_static': (data_root / 'assets' / 'engineering',
                                '*.fits'),
            'preprocess': (data_root / 'tmp', '*.fits'),
            'static_wave': (data_root / 'assets' / 'calib',
                            'static_*wave_ref_*.fits'),
        }
        source, pattern = patterns.get(stage, (data_root / 'red', '*.fits'))
        outputs = []
        if source.is_dir():
            for path in sorted(source.rglob(pattern))[-200:]:
                outputs.append(str(path))
        result['outputs'] = outputs
        raw_root, roots, manifest = cli._verified_manifest(options)
        prepared = manifest['outputs'].get('attempts', {}).get(
            stage, {}).get('prepared', {})
        result['runfiles'] = ([prepared['runfile']]
                             if prepared.get('runfile') else [])
        # the job manager reports the process ended before its completion
        #    is recorded (a new revision): keep the page polling until then,
        #    and report the revision of this same manifest read
        recorded = manifest['outputs'].get('attempts', {}).get(
            stage, {}).get('status')
        finishing = (result.get('returncode') is not None
                     and not result.get('running') and recorded == 'running')
        if not finishing:
            self.finishing.pop(stage, None)
        elif time.time() - self.finishing.setdefault(stage, time.time()) < 30:
            # (bounded: a completion that failed to save must not keep the
            #    page polling for ever)
            result['running'] = True
        # the job manager only knows the jobs of this server: after a
        #    restart, report the latest recorded attempt instead
        if not result.get('running') and 'returncode' not in result:
            result.update(_recorded_job(manifest, stage))
        result['revision'] = manifest['revision']
        result['failed'] = recorded == 'failed'
        # stages without checkpoints never resume an earlier attempt: show
        #    only the figures of the latest attempt (not those of older runs)
        history = manifest['outputs'].get('attempts', {}).get(
            stage, {}).get('history', [])
        started = history[-1].get('started') if history else None
        if (type(started) in (int, float) and stage in
                execution.EXECUTION_STAGES and not runner.stage_steps(stage)):
            result['plots'] = [name for name in result['plots']
                               if (plot_root / name).stat().st_mtime
                               >= started]
            result['plot_entries'] = [
                entry for entry in result['plot_entries']
                if type(entry.get('time')) in (int, float)
                and entry['time'] >= started]
        # the step tree of the latest run and the saved checkpoints
        result['tree'] = []
        result['steps'] = []
        result['checkpoints'] = []
        if stage in execution.EXECUTION_STAGES:
            events = _latest_run_events(workspace / 'progress' /
                                        (stage + '.jsonl'))
            result['tree'] = progress_tree.from_events([], events)
            result['steps'] = runner.stage_steps(stage)
            result['checkpoints'] = runner.list_stage_checkpoints(workspace,
                                                                  stage)
            result['partial'] = runner.attempt_is_partial(manifest, stage)
            result['recipe_steps'] = _recipe_step_plots(
                runner.processing_step_states(manifest, stage),
                plot_entries, manifest['base_instrument'])
            # preprocessing runs file by file
            if stage == 'preprocess':
                result['file_steps'] = _file_step_states(
                    runner.preprocess_file_states(manifest, data_root),
                    result['tree'], plot_entries)
        return webapp.Response.json(result)

    def documentation(self, request: webapp.Request) -> webapp.Response:
        """Return the onboarding documentation rendered to html.

        The sections come from the package Markdown (``docs/``) and the
        default constants, the same source as the ARI apero_new_inst page.

        :param request: Unused (the documentation needs no workspace).
        :return: dict(sections=[dict(id, stage, title, html)]).
        """
        _ = request
        sections = []
        for section in docs.sections():
            sections.append(dict(
                id=section['id'], stage=section['stage'],
                title=section['title'],
                html=webapp.render_markdown(section['markdown'])))
        return webapp.Response.json(dict(sections=sections))

    def stage_parameters(self, request: webapp.Request) -> webapp.Response:
        """Return the tunable constants and recipe steps of a stage.

        :param request: Validated workspace identity and stage.
        :return: dict(steps, groups, base_instrument) (empty lists for
            stages without recipe steps).
        """
        options = _options(request.body)
        progress = _progress(options)
        stage = request.body.get('stage')
        if stage not in execution.EXECUTION_STAGES:
            raise ValueError
        raw_root, roots, manifest = cli._verified_manifest(options)
        steps = runner.processing_step_states(manifest, stage)
        review = runner.stage_parameters.review(manifest, steps)
        # the hover help of each constant (its rendered long description)
        _review_documentation(dict(constants=[
            row for group in review['groups'] for row in group['rows']]))
        return webapp.Response.json(dict(
            revision=progress['revision'], steps=steps,
            groups=review['groups'],
            base_instrument=manifest['base_instrument']))

    def stage_plot(self, request: webapp.Request) -> webapp.Response:
        """Return one bounded PNG from the validated stage plot directory.

        :param request: Validated workspace, stage and basename.
        :return: Base64 PNG payload.
        """
        options = _options(request.body)
        progress = _progress(options)
        stage = request.body.get('stage')
        filename = request.body.get('filename')
        if stage not in execution.EXECUTION_STAGES or type(filename) is not str:
            raise ValueError
        if Path(filename).name != filename or not filename.endswith('.png'):
            raise ValueError
        root = Path(options.workspace).resolve(strict=True) / 'plots' / stage
        path = root / filename
        if not path.is_file() or path.is_symlink():
            raise ValueError
        data = path.read_bytes()
        if len(data) > 8 * 1024 * 1024:
            raise ValueError
        return webapp.Response.json(dict(
            revision=progress['revision'], filename=filename,
            image='data:image/png;base64,' +
            base64.b64encode(data).decode('ascii')))

    def stage_figure(self, request: webapp.Request) -> webapp.Response:
        """Open only figures recorded by this stage's APERO plot stream.

        :param request: Validated workspace, stage and streamed PNG basename.
        :return: Shared Matplotlib browser session.
        """
        from aperocore.gui import mpl_view

        options = _options(request.body)
        cli._verified_manifest(options)
        stage = request.body.get('stage')
        filename = request.body.get('filename')
        if stage not in execution.EXECUTION_STAGES:
            raise ValueError('Invalid stage')
        if type(filename) is not str or Path(filename).name != filename:
            raise ValueError('Invalid figure name')
        root = Path(options.workspace).resolve(strict=True) / 'plots' / stage
        entries = _plot_index(root)
        entry = next((item for item in reversed(entries)
                      if item.get('file') == filename), {})
        figure = entry.get('figure')
        if not figure or Path(figure).name != figure:
            raise ValueError('Interactive figure is unavailable')
        target = root / figure
        if target.is_symlink() or not target.is_file():
            raise ValueError('Interactive figure is unavailable')
        return webapp.Response.json(mpl_view.open_figure(str(target),
                                                        [str(root)]))

    def shutdown(self, request: webapp.Request) -> webapp.Response:
        """Stop the local onboarding HTTP server after authentication.

        :param request: Validated shutdown request.
        :return: Success response before the server closes.
        """
        server = getattr(self, 'server', None)
        if server is None:
            raise ValueError
        thread = threading.Thread(target=server.shutdown, daemon=True)
        thread.start()
        return webapp.Response.json(dict(success=True))

    def transition(self, request: webapp.Request) -> webapp.Response:
        """Record an explicit guided-stage transition.

        :param request: Existing workspace inputs, revision and transition.
        :return: Updated manifest data with navigation result.
        """
        options = _options(request.body)
        progress = _progress(options)
        revision = request.body.get('revision')
        if type(revision) is not int or revision != progress['revision']:
            raise ValueError
        stage = request.body.get('stage')
        status = request.body.get('status')
        decision = request.body.get('decision')
        if type(stage) is not str or type(status) is not str:
            raise ValueError
        if type(decision) is not dict:
            raise ValueError
        raw_root, roots, manifest = cli._verified_manifest(options)
        if stage == 'raw' and status == 'completed':
            try:
                updated = workflow.complete_raw(options.workspace, roots,
                                                revision, decision)
            except ValueError as error:
                reason = str(error)
                if 'changed' in reason:
                    return webapp.Response.error(cli._text(223), 409)
                if 'multiple identities' in reason:
                    return webapp.Response.error(cli._text(215), 400)
                if ('cover required inputs' in reason or
                        'required inputs' in reason):
                    return webapp.Response.error(cli._text(224), 400)
                if ('registered identity headers' in reason or
                        'Invalid new APERO DPRTYPE' in reason or
                        'not used by an identity group' in reason):
                    return webapp.Response.error(cli._text(225), 400)
                if ('classifications' in reason.lower() or
                        'name a DPRTYPE' in reason or
                        'classification is not an APERO DPRTYPE' in reason):
                    return webapp.Response.error(cli._text(226), 400)
                return webapp.Response.error(diagnostics.safe_error(error), 400)
        elif stage == 'configuration' and status == 'completed':
            try:
                updated = workflow.complete_configuration(
                    options.workspace, roots, revision, decision)
            except ValueError as error:
                return webapp.Response.error(diagnostics.safe_error(error), 400)
        elif stage in execution.EXECUTION_STAGES and status == 'completed':
            # a run stopped at a checkpoint has not made every output
            if runner.attempt_is_partial(manifest, stage):
                return webapp.Response.error(cli._text(303), 400)
            updated = execution.complete(options.workspace, roots, revision,
                                         stage, decision)
        else:
            updated = controller.transition(options.workspace, roots, revision,
                                            stage, status, decision)
        return webapp.Response.json(updated)

# =============================================================================
# Define functions
# =============================================================================
def _recorded_job(manifest: dict, stage: str) -> dict:
    """The end of the latest recorded attempt of a stage.

    Used when the job manager has no job for the stage (the GUI server was
    restarted after the run): the manifest keeps the return code and the
    job log stays in the attempt's log directory.

    :param manifest: Validated onboarding manifest.
    :param stage: Guided execution stage.
    :return: dict(returncode, lines) of the latest finished attempt, or an
        empty dict when no attempt has finished.
    """
    attempt = manifest['outputs'].get('attempts', {}).get(stage, {})
    history = attempt.get('history') or []
    latest = history[-1] if history else {}
    if (type(latest) is not dict
            or latest.get('attempt_id') != attempt.get('attempt_id')
            or type(latest.get('returncode')) is not int):
        return dict()
    out = dict(returncode=latest['returncode'], lines=[])
    log_dir = (latest.get('prepared') or {}).get('log_dir')
    started = latest.get('started')
    if type(log_dir) is str and Path(log_dir).is_dir():
        logs = [path for path in Path(log_dir).glob(
            'onboarding-{0}-*.log'.format(stage))
            if type(started) not in (int, float)
            or path.stat().st_mtime >= started]
        if logs:
            newest = max(logs, key=lambda path: path.stat().st_mtime)
            out['lines'] = webapp.job_tail(str(newest), 400, keep_ansi=True)
    return out


def _run_item_files(name: str) -> List[str]:
    """The files of one run of a run list, from its progress step name.

    :param name: Progress step name; a run of the run list is named
        'ID00001 SHORTNAME file.fits ...'.
    :return: The file names (empty for any other step).
    """
    words = str(name).split()
    if len(words) < 3 or not words[0].startswith('ID'):
        return []
    return [word for word in words[2:] if not word.startswith('+')]


def _file_step_states(steps: List[dict], tree: List[dict],
                      plots: Optional[List[dict]] = None) -> List[dict]:
    """Mark the files the latest run is running or failed on.

    :param steps: Preprocessing file states (dict(key, file, status)).
    :param tree: Progress tree of the latest run; each run of the run list
        is a step named 'ID00001 SHORTNAME file.fits ...'.
    :param plots: Streamed plot entries of the stage (any run).
    :return: The same steps; a file whose run step is running or failed
        takes that status, and plots counts the latest streamed figures
        of the file.
    """
    found = dict()
    pending = list(tree)
    while pending:
        node = pending.pop()
        pending.extend(node.get('children') or [])
        if node.get('status') not in ('running', 'failed'):
            continue
        for name in _run_item_files(node.get('name', '')):
            found[name] = node['status']
    counts: Dict[str, int] = dict()
    for entry in plots or []:
        for name in _plot_entry_files(entry):
            counts[name] = counts.get(name, 0) + 1
    return [dict(step, status=found.get(step['file'], step['status']),
                 plots=counts.get(step['file'], 0)) for step in steps]


def _plot_entry_step(entry: dict, step: dict, instrument: str) -> bool:
    """Whether a streamed plot belongs to the latest run of a recipe step.

    :param entry: Plot entry (see _stage_plot_entries).
    :param step: Processing step state (key, recipe, started, finished).
    :param instrument: Base instrument name.
    :return: True if the plot was drawn during the step's latest run by
        its recipe (a run-list item 'ID00000 KEY ...' or the first recipe
        module of the plot's step path).
    """
    started, finished = step.get('started'), step.get('finished')
    when = entry.get('time')
    if type(started) not in (int, float) or type(when) not in (int, float):
        return False
    if when < started or (type(finished) in (int, float)
                          and when > finished + 5):
        return False
    for part in entry.get('step', {}).get('path', []):
        match = RUN_ITEM_KEY.match(part)
        if match:
            return match.group(1) == step['key']
        if part.startswith('apero.recipes.'):
            module = part.rsplit('.', 1)[-1]
            return stage_parameters._recipe_name(
                module, instrument) == step['recipe']
    return False


def _recipe_step_plots(steps: List[dict], plots: List[dict],
                       instrument: str) -> List[dict]:
    """Count the streamed plots of each recipe step's latest run.

    :param steps: Processing step states (see processing_step_states).
    :param plots: Streamed plot entries of the stage.
    :param instrument: Base instrument name.
    :return: The same steps with ``plots`` (a count).
    """
    return [dict(step, plots=sum(1 for entry in plots
                                 if _plot_entry_step(entry, step,
                                                     instrument)))
            for step in steps]


def _plot_entry_files(entry: dict) -> List[str]:
    """The run-list files of the run that streamed one plot.

    :param entry: Plot entry (see _stage_plot_entries).
    :return: File names of its run (empty outside a run list).
    """
    for part in entry.get('step', {}).get('path', []):
        names = _run_item_files(part)
        if names:
            return names
    return []


def _plot_index(plot_root: Path) -> List[dict]:
    """Read the bounded tail of a stage plot stream index.

    :param plot_root: Stage plot stream directory.
    :return: The decoded index lines (dicts), oldest first.
    """
    index = plot_root / 'index.jsonl'
    if not index.is_file() or index.is_symlink():
        return []
    # long runs (one plot set per file) outgrow a small bound: read only
    #    the newest complete lines
    text = webapp.read_log(webapp.empty_log(), str(index), -1, True,
                           max_bytes=PLOT_INDEX_BYTES)['text']
    entries = []
    for line in text.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if type(entry) is dict:
            entries.append(entry)
    return entries


def _plot_step_context(path: List[str]) -> tuple:
    """The steps inside a run a streamed plot was made in.

    The parts naming the run itself (``Recipe``, ``Process run list``, the
    run item and the top recipe module) are left out, so a re-run of the
    same recipe (queued or not) gives the same context.

    :param path: Step path of the plot.
    :return: tuple of step names, e.g. ('Check quality for fiber group C',).
    """
    context = []
    top_module = True
    for part in path:
        if part == 'Recipe':
            continue
        if part == 'Process run list' or RUN_ITEM_KEY.match(part):
            top_module = False
            continue
        if top_module and part.startswith('apero.recipes.'):
            top_module = False
            continue
        context.append(part)
    return ('',) + tuple(context)


def _stage_plot_entries(plot_root: Path) -> List[dict]:
    """The latest streamed figure of each plot, with the step it belongs to.

    Every run streams its figures again: only the newest copy of a plot
    (same function and title, same files for a run of a run list and same
    step inside the run) is listed.

    :param plot_root: Stage plot stream directory.
    :return: dict(file, title, name, func, description, interactive, step,
             time), oldest first. ``interactive`` marks plots whose
             pickled figure was kept (opened through /api/stage-figure).
    """
    latest: Dict[tuple, dict] = dict()
    for entry in _plot_index(plot_root):
        filename = entry.get('file')
        if (type(filename) is not str or Path(filename).name != filename
                or not (plot_root / filename).is_file()):
            continue
        step = entry.get('step')
        path = step.get('path') if type(step) is dict else None
        if type(path) is not list or any(type(part) is not str
                                         for part in path):
            path = []
        key = (str(entry.get('func') or ''), str(entry.get('title') or ''),
               str(entry.get('name') or ''))
        # each run of a run list keeps its own copy (one per file), and so
        # does each step of a run (e.g. one figure per fiber group)
        run = tuple(_plot_entry_files(dict(step=dict(path=path))))
        run += _plot_step_context(path)
        latest.pop(key + run, None)
        figure = entry.get('figure')
        interactive = (figure == filename[:-4] + '.mplfig'
                       and (plot_root / figure).is_file())
        description = entry.get('description')
        if type(description) is not str:
            description = ''
        latest[key + run] = dict(file=filename, title=key[1] or filename,
                           name=key[2], func=key[0],
                           description=description[:2048],
                           interactive=interactive, step=dict(path=path),
                           time=entry.get('time'))
    return list(latest.values())


def _review_documentation(review: dict) -> None:
    """Render source documentation with bounded hover previews.

    :param review: Configuration rows grouped by definition type.
    :return: None. Adds safe HTML to the response-only review rows.
    """
    for group in ('constants', 'keywords', 'files', 'recipes', 'sequences'):
        for item in review.get(group, []):
            documentation = str(item.get('long_description') or item.get(
                'description', ''))
            item['documentation_html'] = webapp.render_markdown(documentation)
            preview = documentation[:420]
            if len(documentation) > 420:
                preview += ' ...'
            item['tooltip_html'] = webapp.render_markdown(preview)


def _options(body: dict) -> argparse.Namespace:
    """Validate the explicit inputs before invoking the CLI safety checks.

    :param body: Decoded request object.
    :return: Namespace accepted by the existing root verification helpers.
    :raises ValueError: If any input is missing or malformed.
    """
    values = dict()
    for key in ('workspace', 'raw', 'instrument', 'base'):
        value = body.get(key)
        if type(value) is not str or not value.strip() or len(value) > 4096:
            raise ValueError
        values[key] = value
    protected = body.get('protect')
    if type(protected) is not list or not 0 <= len(protected) <= 64:
        raise ValueError
    if any(type(item) is not str or not item.strip() or len(item) > 4096
           for item in protected):
        raise ValueError
    if values['base'] not in BASES:
        raise ValueError
    values['protect'] = protected
    return argparse.Namespace(**values)


def _latest_run_events(path: Path) -> list:
    """Read the progress events of the latest run of a stage.

    The stage progress file collects every attempt; only the events after
    the last run start belong to the latest run. Large files are read from
    their end only.

    :param path: Stage progress file (JSON lines).
    :return: Event dictionaries of the latest run (empty when unavailable).
    """
    if not path.is_file() or path.is_symlink():
        return []
    try:
        with path.open('rb') as handle:
            size = handle.seek(0, os.SEEK_END)
            handle.seek(max(0, size - PROGRESS_READ_LIMIT))
            data = handle.read().decode('utf-8', errors='replace')
    except OSError:
        return []
    lines = data.splitlines()
    # the first line may be cut when the file was read from its end
    if size > PROGRESS_READ_LIMIT:
        lines = lines[1:]
    events = []
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if type(event) is not dict:
            continue
        if event.get('event') == 'run_start':
            events = []
        events.append(event)
    return events


def _progress(options: argparse.Namespace) -> dict:
    """Read exact-root workspace state and only expose controller-visible data.

    :param options: Validated workspace and root options.
    :return: Identity, revision and visible stage statuses.
    :raises ValueError: If identity, roots or revision do not match.
    """
    raw_root, roots, manifest = cli._verified_manifest(options)
    if manifest['instrument'] != options.instrument:
        raise ValueError
    if manifest['base_instrument'] != options.base:
        raise ValueError
    result = controller.progress(options.workspace, roots)
    if result['revision'] != manifest['revision']:
        raise ValueError
    attempts = manifest['outputs'].get('attempts', {})
    steps = []
    for step in result['steps']:
        history = attempts.get(step['id'], {}).get('history', [])
        activity = []
        for attempt in history[-20:]:
            prepared = attempt.get('prepared', {})
            activity.append(dict(
                attempt_id=attempt.get('attempt_id'),
                status=attempt.get('status'),
                started=attempt.get('started'),
                finished=attempt.get('finished'),
                returncode=attempt.get('returncode'),
                command=prepared.get('display'),
                runfile=prepared.get('runfile')))
        steps.append(dict(id=step['id'], status=step['status'],
                          decision=step['decision'],
                          blocked_by=step['blocked_by'], activity=activity))
    return dict(workspace_id=result['workspace_id'],
                revision=result['revision'], steps=steps)


def _handler(app: OnboardingApp) -> type:
    """Wrap the framework handler to enforce the standalone HTTP boundary.

    :param app: Restricted application instance.
    :return: Handler class for the shared HTTP server.
    """
    parent = webapp.make_handler(app)

    class Handler(parent):
        """Validate HTTP authority, origin and size before dispatch."""

        def _dispatch(self, method: str) -> None:
            """Dispatch without the framework's unconditional shutdown hook.

            :param method: HTTP method.
            :return: None.
            """
            server = cast(ThreadingHTTPServer, self.server)
            send = getattr(self, '_send')
            authority = '127.0.0.1:' + str(server.server_port)
            origin = self.headers.get('Origin')
            if self.headers.get('Host') != authority:
                send(webapp.Response.error(cli._text(59), 403))
                return
            if origin is not None and origin != 'http://' + authority:
                send(webapp.Response.error(cli._text(59), 403))
                return
            try:
                parsed = urlsplit(self.path)
                # only the figure poll takes a query (?id=&wait=, read by
                #    the shared mpl.js transport)
                polled = method == 'GET' and parsed.path == '/api/figure/poll'
                if parsed.fragment or (parsed.query and not polled):
                    raise ValueError
                body: Any = None
                if method == 'POST':
                    length = int(self.headers.get('Content-Length', '0'))
                    content = self.headers.get('Content-Type', '')
                    if length > MAX_BODY:
                        send(webapp.Response.error(cli._text(280), 413))
                        return
                    if length <= 0:
                        raise ValueError
                    if content.split(';', 1)[0].strip() != 'application/json':
                        raise ValueError
                    body = json.loads(self.rfile.read(length))
                    if type(body) is not dict:
                        raise ValueError
                request = webapp.Request(method, self.path, body,
                                         self.client_address[0])
                response = app.handle(request)
            except Exception:
                response = webapp.Response.error(cli._text(59), 400)
            response.headers['Cache-Control'] = 'no-store'
            response.headers['X-Content-Type-Options'] = 'nosniff'
            response.headers['Referrer-Policy'] = 'no-referrer'
            # matplotlib's mpl.js (interactive figures) lays out its
            #    canvases with style attributes; inline scripts stay blocked
            response.headers['Content-Security-Policy'] = (
                "default-src 'none'; script-src 'self'; style-src 'self'; "
                "style-src-attr 'unsafe-inline'; img-src 'self' data:; "
                "connect-src 'self'; base-uri 'none'; "
                "frame-ancestors 'none'")
            send(response)

    return Handler


def _free_port(port: int, timeout: float = 10.0) -> bool:
    """Terminate current-user processes listening on the requested port.

    :param port: Local TCP port, or zero when no process should be targeted.
    :param timeout: Maximum seconds to wait before and after escalation.
    :return: Whether no owned process still reports as running.
    """
    if port == 0:
        return True
    own_user = psutil.Process().username()
    processes = []
    for connection in psutil.net_connections(kind='tcp'):
        local = connection.laddr
        pid = connection.pid
        if (not pid or pid == os.getpid() or not local or
                local.port != port or connection.status != psutil.CONN_LISTEN):
            continue
        try:
            process = psutil.Process(pid)
            if process.username() == own_user:
                processes.append(process)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    for process in processes:
        try:
            process.terminate()
        except psutil.NoSuchProcess:
            pass
    _, alive = psutil.wait_procs(processes, timeout=timeout / 2)
    for process in alive:
        try:
            process.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(alive, timeout=timeout / 2)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                listener.bind(('127.0.0.1', port))
                return True
            except OSError:
                time.sleep(0.05)
    return False


def serve(port: int, headless: bool = False, kill: bool = False) -> None:
    """Serve locally until interrupted, opening a browser only after binding.

    :param port: Requested port, including zero for an ephemeral port.
    :param headless: Suppress browser launch when true.
    :param kill: Stop owned listeners on the requested port before binding.
    :return: None after the server stops.
    :raises ValueError: If the port is outside the TCP port range.
    :raises OSError: If a requested listener cannot be stopped.
    """
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError
    if kill and not _free_port(port):
        raise OSError
    app = OnboardingApp()
    server = ThreadingHTTPServer(('127.0.0.1', port), _handler(app))
    app.server = server
    url = 'http://127.0.0.1:' + str(server.server_port) + '/'
    try:
        print(cli._text(43).format(url), flush=True)
        if not headless:
            webbrowser.open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.jobs.shutdown()

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================