#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Publish an onboarded instrument into the APERO source checkout.

The onboarding runs every recipe as the base instrument (with the workspace
profile's tuned values); publishing makes the new instrument a real APERO
instrument, like SPIROU or NIRPS_HE:

* new files: ``instruments/<new>/`` (the workspace scaffold, renamed), the
  recipes ``recipes/<new>/`` and ``tools/recipes/<new>/`` (the base
  instrument's, renamed), ``runfiles_<new>.py`` and ``<new>_static.yaml``
  (the static settings used by the onboarding);
* edited files: the instrument lists (``apero/info.yaml`` DRS.INSTRUMENTS,
  ``instruments/select.py``), the reference night (``drs_run_ini.py``) and
  the language tables (``aperocore/info.yaml`` LANGUAGE_MODULES);
* assets (git ignored): ``apero-assets/<new>/`` (the workspace assets: the
  base instrument's plus the files the onboarding made).

``dry_run`` builds all text files in ``<workspace>/publish/staging/`` (the
user can view and edit them: edits are kept in ``publish/edits/``) and the
plan ``publish/plan.json``. ``apply`` copies the plan into the checkout
(backing up every edited file) and ``undo`` takes it out again.

Created on 2026-12-22

@author: cook
"""
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

from apero.tools.module.new_install import controller


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.publish'
# the workspace folder of the publication
PUBLISH_DIR = 'publish'
STAGING_DIR = 'staging'
EDITS_DIR = 'edits'
BACKUP_DIR = 'backup'
PLAN_FILE = 'plan.json'
RECORD_FILE = 'published.json'
# the checkout folders (relative to the checkout root)
DRS = 'apero-drs/apero'
CORE = 'apero-core/aperocore'
# the instrument files copied from the workspace scaffold
INSTRUMENT_FILES = ('__init__.py', 'config.py', 'constants.py',
                    'file_definitions.py', 'instrument.py', 'keywords.py',
                    'recipe_definitions.py')
# asset files never published: products of raw files (quick-look
#   extractions), temporary files and old asset archives
ASSET_EXCLUDE = (re.compile(r'_pp_'), re.compile(r'\.tmp$'),
                 re.compile(r'_assets\.tar\.gz$'))
# text files the dry run can show and edit (others: FITS or binary)
TEXT_SUFFIXES = ('.py', '.yaml', '.yml', '.ini', '.md', '.txt', '.json',
                 '.csv', '.dat', '.mas', '.lis', '.cfg')
# the largest text file shown in the editor (bytes)
MAX_TEXT = 2 * 1024 * 1024
# the git branch of a publication
BRANCH = 'onboarding_{0}'


# =============================================================================
# Define functions
# =============================================================================
def publish_root(root: Path) -> Path:
    """The publication folder of a workspace.

    :param root: Workspace root.
    :return: ``<workspace>/publish``.
    """
    return Path(root) / PUBLISH_DIR


def class_name(instrument: str) -> str:
    """The Python class name of an instrument (SPIROU_TEST -> SpirouTest).

    :param instrument: Instrument name.
    :return: CamelCase class name.
    """
    return ''.join(part.capitalize() for part in str(instrument).split('_')
                   if part)


def base_class_name(checkout: Path, base: str) -> str:
    """The class name of the base instrument (from its instrument.py).

    :param checkout: Checkout root.
    :param base: Base instrument name.
    :return: The class name.
    """
    source = (checkout / DRS / 'instruments' / base.lower() /
              'instrument.py').read_text(encoding='utf-8')
    found = re.search(r'^class (\w+)\(instrument_mod\.Instrument\)', source,
                      re.MULTILINE)
    if found is None:
        raise ValueError('Base instrument class is unavailable')
    return found.group(1)


def names(manifest: dict, checkout: Path) -> Dict[str, str]:
    """The names a publication renames (base -> new).

    :param manifest: Validated onboarding manifest.
    :param checkout: Checkout root.
    :return: dict(new, NEW, base, BASE, Class, BaseClass, night, branch).
    """
    new = str(manifest['instrument'])
    base = str(manifest['base_instrument'])
    return dict(new=new.lower(), NEW=new.upper(), base=base.lower(),
                BASE=base.upper(), Class=class_name(new),
                BaseClass=base_class_name(checkout, base),
                night=Path(manifest['inputs']['raw_root']).name,
                branch=BRANCH.format(new.lower()))


def rename_code(text: str, name: Dict[str, str]) -> str:
    """Rename the base instrument in Python source of a copied file.

    The module paths, the instrument name strings, the class, the recipe
    names (``apero_x_<base>``) and the default data paths are renamed. Asset
    file names (``static_dark_<base>.fits``...) are kept: the published
    constants and file definitions name them, and they are published with
    these names.

    :param text: Source text.
    :param name: The names (see names).
    :return: The renamed text.
    """
    base, new = re.escape(name['base']), name['new']
    rules = [
        (rf'\bapero\.instruments\.{base}\b', f'apero.instruments.{new}'),
        (rf'\bapero\.tools\.recipes\.{base}\b', f'apero.tools.recipes.{new}'),
        (rf"(['\"]){base}\.file_definitions(['\"])",
         rf'\g<1>{new}.file_definitions\g<2>'),
        (rf"(['\"]){re.escape(name['BASE'])}(['\"])",
         rf"\g<1>{name['NEW']}\g<2>"),
        (rf"(['\"]){base}(['\"])", rf'\g<1>{new}\g<2>'),
        (rf"\b((?:apero|runfiles|instruments\.runfiles)_\w*?){base}\b",
         rf'\g<1>{new}'),
        (rf"\b(\w+_run)_{base}\b", rf'\g<1>_{new}'),
        (rf'\b{re.escape(name["BaseClass"])}\b', name['Class']),
        (rf'/drs/{base}/', f'/drs/{new}/'),
        (r"^(INSTRUMENT_NAME = )'[^']*'", rf"\g<1>'{name['NEW']}'"),
        (rf'(definitions for |parameters for |constants for |keywords for '
         rf'|recipe for |calibration checks\.?\s*for |Run selected )'
         rf'{re.escape(name["BASE"])}\b', rf"\g<1>{name['NEW']}"),
    ]
    for pattern, replacement in rules:
        text = re.sub(pattern, replacement, text, flags=re.MULTILINE)
    return text


def kept_references(text: str, base: str,
                    new: str) -> List[Tuple[int, str]]:
    """The code lines that still name the base instrument after renaming.

    :param text: Renamed source.
    :param base: Base instrument name.
    :param new: New instrument name (which may contain the base name).
    :return: list of (line number, line).
    """
    kept = []
    pattern = re.compile(re.escape(base), re.IGNORECASE)
    own = re.compile(re.escape(new) + '|' + re.escape(class_name(new)),
                     re.IGNORECASE)
    for number, line in enumerate(text.splitlines(), start=1):
        code = own.sub('', line.split('#')[0])
        if pattern.search(code):
            kept.append((number, line.strip()))
    return kept


def _config_text(text: str, name: Dict[str, str]) -> str:
    """The new config.py: renamed, with OBS.INSTRUMENT_BASE set.

    :param text: Workspace scaffold config.py.
    :param name: The names.
    :return: The published config.py.
    """
    text = rename_code(text, name)
    line = re.search(r"^CDict\.set\('INSTRUMENT', value='[^']*'.*?\)\n",
                     text, re.MULTILINE | re.DOTALL)
    if line is None:
        raise ValueError('The scaffold config.py does not set INSTRUMENT')
    addition = ("# The instrument this one was onboarded from "
                "(apero_new_inst)\n"
                f"CDict.set('INSTRUMENT_BASE', value='{name['BASE']}', "
                "source=__NAME__, group=cgroup)\n")
    return text[:line.end()] + '\n' + addition + text[line.end():]


def _onboarding_md(name: Dict[str, str], version: str) -> str:
    """The ONBOARDING.md of the published instrument.

    :param name: The names.
    :param version: APERO version.
    :return: Markdown text.
    """
    return (f"# {name['NEW']}\n\n"
            f"Onboarded with `apero_new_inst` from {name['BASE']} "
            f"(APERO {version}, {time.strftime('%Y-%m-%d')}).\n\n"
            f"- Reference night: `{name['night']}`\n"
            f"- Instrument class: `{name['Class']}` "
            f"(`OBS.INSTRUMENT_BASE = '{name['BASE']}'`)\n"
            f"- Recipes: copied from {name['BASE']} and renamed\n"
            f"- Assets: `apero-assets/{name['new']}/`\n\n"
            "The onboarding review report (PDF) is attached to the pull "
            "request.\n")


def _static_yaml(root: Path, name: Dict[str, str]) -> str:
    """The static settings of the new instrument (the onboarding ones).

    The detector settings come from the detector static stage, the
    wavelength settings from the static wavelength stage.

    :param root: Workspace root.
    :param name: The names.
    :return: YAML text.
    """
    detector = root / 'runs' / 'detector_static.yaml'
    wave = root / 'runs' / 'static_wave.yaml'
    if not detector.is_file() or not wave.is_file():
        raise ValueError('The static settings of the onboarding are '
                         'unavailable (run the static stages first)')
    detector_values = yaml.safe_load(detector.read_text(encoding='utf-8'))
    static = yaml.safe_load(wave.read_text(encoding='utf-8'))
    static['mode'] = 'All'
    static['detector'] = detector_values['detector']
    for key in ('raw_dark_files', 'raw_led_files', 'engineering_flat'):
        static['files'][key] = detector_values['files'].get(key)
    header = (f"# Static calibration settings of {name['NEW']}\n"
              f"# (apero_new_inst: the settings of its onboarding, based on "
              f"{name['BASE']}; reference night {name['night']})\n")
    return header + yaml.safe_dump(static, sort_keys=False)


def _insert_before(text: str, anchor: str, lines: List[str]) -> str:
    """Insert lines before the first line that starts with an anchor.

    :param text: File text.
    :param anchor: Start of the anchor line.
    :param lines: Lines to insert.
    :return: The new text.
    """
    found = re.search(rf'^{re.escape(anchor)}', text, re.MULTILINE)
    if found is None:
        raise ValueError(f'Anchor not found: {anchor}')
    return (text[:found.start()] + ''.join(line + '\n' for line in lines) +
            text[found.start():])


def _registered(name: Dict[str, str]) -> ValueError:
    """The conflict of an instrument the checkout already registers.

    :param name: The names.
    :return: The error to raise.
    """
    return ValueError(f"{name['NEW']} is already registered")


def _edit_info_yaml(text: str, name: Dict[str, str]) -> str:
    """apero/info.yaml: add the instrument to DRS.INSTRUMENTS.

    :param text: Current text.
    :param name: The names.
    :return: The new text.
    """
    block = re.search(r'^DRS\.INSTRUMENTS:\n((?:[ \t]+-[^\n]*\n)+)', text,
                      re.MULTILINE)
    if block is None:
        raise ValueError('DRS.INSTRUMENTS is not in apero/info.yaml')
    items = block.group(1)
    indent = re.match(r'([ \t]+)-', items).group(1)
    if re.search(rf"^{indent}- {re.escape(name['NEW'])}\s*$", items,
                 re.MULTILINE):
        raise _registered(name)
    none = re.search(rf'^{indent}- None\s*$', items, re.MULTILINE)
    entry = f"{indent}- {name['NEW']}\n"
    if none is None:
        items = items + entry
    else:
        items = items[:none.start()] + entry + items[none.start():]
    return text[:block.start(1)] + items + text[block.end(1):]


def _edit_select(text: str, name: Dict[str, str]) -> str:
    """instruments/select.py: import and register the instrument class.

    :param text: Current text.
    :param name: The names.
    :return: The new text.
    """
    if f"INSTRUMENTS['{name['NEW']}']" in text:
        raise _registered(name)
    text = _insert_before(text, '# New imports here', [
        f"from apero.instruments.{name['new']}.instrument import "
        f"{name['Class']}"])
    return _insert_before(text, '# New instruments here', [
        f"# Add the {name['NEW']} instrument (onboarded from {name['BASE']})",
        f"INSTRUMENTS['{name['NEW']}'] = {name['Class']}"])


def _edit_run_ini(text: str, name: Dict[str, str]) -> str:
    """drs_run_ini.py: the default reference night of the instrument.

    :param text: Current text.
    :param name: The names.
    :return: The new text.
    """
    lines = list(re.finditer(r"^DEFAULT_REF_OBSDIR\['[^']+'\] = .*\n", text,
                             re.MULTILINE))
    if not lines:
        raise ValueError('DEFAULT_REF_OBSDIR is not in drs_run_ini.py')
    if f"DEFAULT_REF_OBSDIR['{name['NEW']}']" in text:
        raise _registered(name)
    end = lines[-1].end()
    return (text[:end] + f"DEFAULT_REF_OBSDIR['{name['NEW']}'] = "
                         f"'{name['night']}'\n" + text[end:])


def _edit_language(text: str, name: Dict[str, str]) -> str:
    """aperocore/info.yaml: the instrument uses the base language tables.

    :param text: Current text.
    :param name: The names.
    :return: The new text.
    """
    block = re.search(rf"^([ \t]+){re.escape(name['BASE'])}:\n"
                      rf"((?:\1[ \t]+-[^\n]*\n)+)", text, re.MULTILINE)
    if block is None:
        raise ValueError('The base language modules are not in '
                         'aperocore/info.yaml')
    if re.search(rf"^{block.group(1)}{re.escape(name['NEW'])}:\s*$", text,
                 re.MULTILINE):
        raise _registered(name)
    entry = f"{block.group(1)}{name['NEW']}:\n{block.group(2)}"
    return text[:block.end()] + entry + text[block.end():]


# the edited checkout files: (path, edit function)
EDITS = ((f'{DRS}/info.yaml', _edit_info_yaml),
         (f'{DRS}/instruments/select.py', _edit_select),
         (f'{DRS}/tools/module/processing/drs_run_ini.py', _edit_run_ini),
         (f'{CORE}/info.yaml', _edit_language))


def _sha(path: Path) -> str:
    """The sha256 of a file.

    :param path: File.
    :return: Hex digest.
    """
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def _view(path: str, size: int) -> str:
    """How the dry run shows a file.

    :param path: File name.
    :param size: Size in bytes.
    :return: 'text', 'fits' or 'binary'.
    """
    lower = path.lower()
    if re.search(r'\.(fits|fit|fts)(\.gz)?$', lower):
        return 'fits'
    if lower.endswith(TEXT_SUFFIXES) and size <= MAX_TEXT:
        return 'text'
    return 'binary'


def _safe_relative(relative: str) -> str:
    """Check a checkout-relative path (no absolute path, no '..').

    :param relative: Path relative to the checkout.
    :return: The path.
    """
    if (type(relative) is not str or not relative or relative.startswith('/')
            or '\\' in relative or
            any(part in ('', '.', '..') for part in relative.split('/'))):
        raise ValueError('Invalid publication path')
    return relative


def _code_files(root: Path, checkout: Path,
                name: Dict[str, str], version: str) -> List[dict]:
    """The new text files (content and origin).

    :param root: Workspace root.
    :param checkout: Checkout root.
    :param name: The names.
    :param version: APERO version.
    :return: list of dict(path, text, origin, group).
    """
    new, base = name['new'], name['base']
    scaffold = root / 'instruments' / new
    files = []
    for filename in INSTRUMENT_FILES:
        source = scaffold / filename
        if not source.is_file():
            raise ValueError(f'The scaffold has no {filename}')
        text = source.read_text(encoding='utf-8')
        text = (_config_text(text, name) if filename == 'config.py'
                else rename_code(text, name))
        files.append(dict(path=f'{DRS}/instruments/{new}/{filename}',
                          text=text, origin='scaffold', group='instrument'))
    files.append(dict(path=f'{DRS}/instruments/{new}/ONBOARDING.md',
                      text=_onboarding_md(name, version),
                      origin='generated', group='instrument'))
    for folder, group in (('recipes', 'recipes'),
                          ('tools/recipes', 'tools')):
        source_dir = checkout / DRS / folder / base
        for source in sorted(source_dir.glob('*.py')):
            target = source.name
            if target != '__init__.py':
                if not source.stem.endswith('_' + base):
                    continue
                target = source.stem[:-len(base)] + new + '.py'
            files.append(dict(
                path=f'{DRS}/{folder}/{new}/{target}', group=group,
                text=rename_code(source.read_text(encoding='utf-8'), name),
                origin=f'{folder}/{base}/{source.name}'))
        if group == 'tools' and not (source_dir / '__init__.py').is_file():
            files.append(dict(path=f'{DRS}/{folder}/{new}/__init__.py',
                              text='', origin='generated', group=group))
    runfile = (checkout / DRS / 'tools' / 'module' / 'processing' /
               'instruments' / f'runfiles_{base}.py')
    files.append(dict(
        path=f'{DRS}/tools/module/processing/instruments/runfiles_{new}.py',
        text=rename_code(runfile.read_text(encoding='utf-8'), name),
        origin=f'runfiles_{base}.py', group='processing'))
    files.append(dict(
        path=f'{DRS}/tools/module/static/yamls/{new}_static.yaml',
        text=_static_yaml(root, name), origin='onboarding', group='static'))
    return files


def _rename_run_file(text: str, name: Dict[str, str]) -> str:
    """A run file of the assets (reset/runs): recipes and reference night.

    :param text: Run file text.
    :param name: The names.
    :return: The new text.
    """
    text = re.sub(rf"\b(apero_\w+?)_{re.escape(name['base'])}\.py\b",
                  rf"\g<1>_{name['new']}.py", text)
    return re.sub(r"^(REF_OBS_DIR\s*[:=]\s*)['\"]?[^'\"\n#]*['\"]?",
                  rf"\g<1>'{name['night']}'", text, flags=re.MULTILINE)


def _asset_files(root: Path, checkout: Path,
                 name: Dict[str, str]) -> Tuple[List[dict], List[dict]]:
    """The assets of the new instrument (workspace assets in the base
    instrument's asset folders).

    :param root: Workspace root.
    :param checkout: Checkout root.
    :param name: The names.
    :return: (assets: dict(path, source, status, size, text?), excluded:
             dict(path, reason)).
    """
    base_assets = checkout / DRS / 'apero-assets' / name['base']
    workspace_assets = root / 'profile_data' / 'assets'
    if not base_assets.is_dir() or not workspace_assets.is_dir():
        raise ValueError('The asset folders are unavailable')
    target = f"{DRS}/apero-assets/{name['new']}"
    assets, excluded = [], []
    readme = base_assets / 'README.md'
    if readme.is_file():
        assets.append(dict(path=f'{target}/README.md', source=None,
                           status='renamed', size=0,
                           text=re.sub(re.escape(name['base']), name['NEW'],
                                       readme.read_text(encoding='utf-8'),
                                       flags=re.IGNORECASE)))
    for folder in sorted(item.name for item in base_assets.iterdir()
                         if item.is_dir()):
        source_dir = workspace_assets / folder
        if not source_dir.is_dir():
            source_dir = base_assets / folder
        for source in sorted(source_dir.rglob('*')):
            if not source.is_file() or source.is_symlink():
                continue
            relative = source.relative_to(source_dir).as_posix()
            path = f'{target}/{folder}/{relative}'
            if any(rule.search(source.name) for rule in ASSET_EXCLUDE) or \
                    any(part.startswith('.') for part in relative.split('/')):
                excluded.append(dict(path=path, reason='intermediate'))
                continue
            original = base_assets / folder / relative
            if not original.is_file():
                status = 'new'
            elif (original.stat().st_size == source.stat().st_size and
                  _sha(original) == _sha(source)):
                status = 'base'
            else:
                status = 'changed'
            entry = dict(path=path, source=str(source), status=status,
                         size=source.stat().st_size)
            if folder == 'reset' and relative.startswith('runs/') and \
                    source.suffix in ('.yaml', '.ini'):
                entry['text'] = _rename_run_file(
                    source.read_text(encoding='utf-8'), name)
                entry['status'] = 'renamed'
            assets.append(entry)
    return assets, excluded


def _uncommitted(checkout: Path, paths: List[str]) -> List[str]:
    """The paths with uncommitted changes (git status).

    :param checkout: Checkout root.
    :param paths: Checkout-relative paths.
    :return: The changed ones.
    """
    try:
        result = subprocess.run(['git', 'status', '--porcelain', '--'] +
                                paths, cwd=str(checkout), text=True,
                                capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return []
    return sorted(line[3:].strip() for line in result.stdout.splitlines()
                  if line.strip())


def dry_run(root: Path, manifest: dict, checkout: Path,
            version: str) -> dict:
    """Build the publication in the workspace (nothing is written to the
    checkout) and describe it.

    :param root: Workspace root.
    :param manifest: Validated onboarding manifest.
    :param checkout: Checkout root (a git checkout).
    :param version: APERO version.
    :return: The plan (see plan.json).
    """
    if not (checkout / '.git').exists():
        raise ValueError('Publishing needs an APERO git checkout')
    if load_record(root) is not None:
        raise ValueError('The instrument is published already (undo it '
                         'to change it)')
    name = names(manifest, checkout)
    folder = publish_root(root)
    staging = folder / STAGING_DIR
    edits = folder / EDITS_DIR
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    files, conflicts, kept = [], [], []

    def stage(path: str, text: str) -> Tuple[str, bool]:
        """Write a staged text file (the user's edit wins)."""
        edited = edits / path
        if edited.is_file():
            text = edited.read_text(encoding='utf-8')
        out = staging / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding='utf-8')
        return text, edited.is_file()

    for item in _code_files(root, checkout, name, version):
        text, edited = stage(item['path'], item['text'])
        if (checkout / item['path']).exists():
            conflicts.append(dict(path=item['path'], reason='exists'))
        if item['path'].endswith('.py'):
            kept += [dict(path=item['path'], line=line, text=content)
                     for line, content in kept_references(
                         text, name['base'], name['new'])]
        files.append(dict(path=item['path'], kind='new', group=item['group'],
                          origin=item['origin'], edited=edited,
                          size=len(text.encode('utf-8')), view='text'))
    for path, edit in EDITS:
        current = checkout / path
        if not current.is_file():
            conflicts.append(dict(path=path, reason='missing'))
            continue
        before = current.read_text(encoding='utf-8')
        try:
            after = edit(before, name)
        except ValueError as error:
            conflicts.append(dict(path=path, reason=str(error)))
            continue
        if after == before:
            conflicts.append(dict(path=path, reason='unchanged'))
        text, edited = stage(path, after)
        files.append(dict(path=path, kind='edit', group='registration',
                          origin='checkout', edited=edited,
                          size=len(text.encode('utf-8')), view='text',
                          sha=_sha(current)))
    if (checkout / DRS / 'apero-assets' / name['new']).exists():
        conflicts.append(dict(path=f"{DRS}/apero-assets/{name['new']}",
                              reason='exists'))
    assets, excluded = _asset_files(root, checkout, name)
    for asset in assets:
        entry = dict(path=asset['path'], kind='asset', group='assets',
                     status=asset['status'], size=asset['size'],
                     view=_view(asset['path'], asset['size']), edited=False)
        if 'text' in asset:
            text, edited = stage(asset['path'], asset['text'])
            entry.update(size=len(text.encode('utf-8')), view='text',
                         edited=edited, staged=True)
        else:
            entry['source'] = asset['source']
        files.append(entry)
    edited_paths = [item['path'] for item in files if item['kind'] == 'edit']
    plan = dict(
        id=hashlib.sha256(json.dumps(
            [files, name], sort_keys=True).encode()).hexdigest()[:16],
        created=time.time(), instrument=name['NEW'], base=name['BASE'],
        names=name, checkout=str(checkout), files=files, excluded=excluded,
        conflicts=conflicts, kept=kept,
        uncommitted=_uncommitted(checkout, [path for path, _ in EDITS]),
        totals=dict(
            new=sum(1 for item in files if item['kind'] == 'new'),
            edit=len(edited_paths),
            assets=sum(1 for item in files if item['kind'] == 'asset'),
            asset_bytes=sum(item['size'] for item in files
                            if item['kind'] == 'asset'),
            onboarding=sum(1 for item in files if item.get('status') in
                           ('new', 'changed'))))
    (folder / PLAN_FILE).write_text(json.dumps(plan, indent=1),
                                    encoding='utf-8')
    return plan


def load_plan(root: Path) -> Optional[dict]:
    """The latest dry run of a workspace.

    :param root: Workspace root.
    :return: The plan, or None.
    """
    path = publish_root(root) / PLAN_FILE
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding='utf-8'))


def load_record(root: Path) -> Optional[dict]:
    """The publication record (what apply wrote), if published.

    :param root: Workspace root.
    :return: The record, or None.
    """
    path = publish_root(root) / RECORD_FILE
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding='utf-8'))


def _entry(plan: dict, relative: str) -> dict:
    """One file of a plan.

    :param plan: The plan.
    :param relative: Checkout-relative path.
    :return: The file entry.
    """
    relative = _safe_relative(relative)
    for item in plan['files']:
        if item['path'] == relative:
            return item
    raise ValueError('The file is not part of the publication')


def view_path(root: Path, relative: str) -> Path:
    """The file to show for a published path (the staged text, or the
    asset source).

    :param root: Workspace root.
    :param relative: Checkout-relative path.
    :return: An existing file.
    """
    plan = load_plan(root)
    if plan is None:
        raise ValueError('Run the dry run first')
    item = _entry(plan, relative)
    if item.get('source'):
        path = Path(item['source'])
    else:
        path = publish_root(root) / STAGING_DIR / item['path']
    if not path.is_file() or path.is_symlink():
        raise ValueError('The file is unavailable')
    return path


def read_file(root: Path, relative: str) -> dict:
    """A staged text file for the viewer / editor (with the changes of an
    edited checkout file).

    :param root: Workspace root.
    :param relative: Checkout-relative path.
    :return: dict(path, kind, view, text, editable, edited, diff).
    """
    plan = load_plan(root)
    if plan is None:
        raise ValueError('Run the dry run first')
    item = _entry(plan, relative)
    result = dict(path=item['path'], kind=item['kind'], view=item['view'],
                  edited=item.get('edited', False), size=item['size'],
                  editable=False, text=None, diff=None)
    if item['view'] != 'text':
        return result
    text = view_path(root, relative).read_text(encoding='utf-8')
    result.update(text=text, editable=not item.get('source'))
    if item['kind'] == 'edit':
        current = Path(plan['checkout']) / item['path']
        before = current.read_text(encoding='utf-8').splitlines(True)
        result['diff'] = ''.join(difflib.unified_diff(
            before, text.splitlines(True), fromfile='a/' + item['path'],
            tofile='b/' + item['path']))
    return result


def save_edit(root: Path, relative: str, text: Optional[str]) -> dict:
    """Keep (or with text=None drop) the user's edit of a staged file.

    The edit replaces the generated text in every later dry run.

    :param root: Workspace root.
    :param relative: Checkout-relative path.
    :param text: The new text, or None to go back to the generated text.
    :return: dict(path, edited).
    """
    plan = load_plan(root)
    if plan is None:
        raise ValueError('Run the dry run first')
    item = _entry(plan, relative)
    if item['view'] != 'text' or item.get('source'):
        raise ValueError('This file cannot be edited')
    edit = publish_root(root) / EDITS_DIR / item['path']
    if text is None:
        if edit.is_file():
            edit.unlink()
        return dict(path=item['path'], edited=False)
    if type(text) is not str or len(text.encode('utf-8')) > MAX_TEXT:
        raise ValueError('Invalid text')
    if item['path'].endswith('.py'):
        compile(text, item['path'], 'exec')
    elif item['path'].endswith(('.yaml', '.yml')):
        yaml.safe_load(text)
    edit.parent.mkdir(parents=True, exist_ok=True)
    edit.write_text(text, encoding='utf-8')
    return dict(path=item['path'], edited=True)


def apply(root: Path, checkout: Path, plan_id: str) -> dict:
    """Copy a dry run into the checkout.

    Refused when the dry run is not the latest, a new file exists already,
    or an edited file changed since the dry run. Edited files are backed up
    (see undo). On an error, what was written is taken out again.

    :param root: Workspace root.
    :param checkout: Checkout root.
    :param plan_id: The dry run the user checked.
    :return: The publication record.
    """
    plan = load_plan(root)
    if plan is None or plan['id'] != plan_id:
        raise ValueError('The dry run changed: check it again')
    if load_record(root) is not None:
        raise ValueError('The instrument is published already')
    if Path(plan['checkout']) != checkout:
        raise ValueError('The checkout changed: run the dry run again')
    if plan['conflicts']:
        raise ValueError('The dry run has conflicts')
    folder = publish_root(root)
    staging = folder / STAGING_DIR
    backup = folder / BACKUP_DIR
    for item in plan['files']:
        target = checkout / _safe_relative(item['path'])
        if item['kind'] == 'edit':
            if _sha(target) != item['sha']:
                raise ValueError(f"{item['path']} changed since the dry run")
        elif target.exists():
            raise ValueError(f"{item['path']} exists")
    if backup.exists():
        shutil.rmtree(backup)
    written: List[str] = []
    created_dirs: List[str] = []
    try:
        for item in plan['files']:
            target = checkout / item['path']
            parent = target.parent
            missing = []
            while not parent.exists():
                missing.append(parent)
                parent = parent.parent
            for directory in reversed(missing):
                directory.mkdir()
                created_dirs.append(str(directory.relative_to(checkout)))
            if item['kind'] == 'edit':
                saved = backup / item['path']
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, saved)
            source = (Path(item['source']) if item.get('source')
                      else staging / item['path'])
            temporary = target.with_name(target.name + '.publish.tmp')
            shutil.copy2(source, temporary)
            if item['kind'] == 'edit':
                shutil.copymode(backup / item['path'], temporary)
            os.replace(temporary, target)
            written.append(item['path'])
    except BaseException:
        _remove(root, checkout, plan, written, created_dirs)
        raise
    record = dict(plan=plan['id'], time=time.time(), checkout=str(checkout),
                  instrument=plan['instrument'],
                  files=[dict(path=item['path'], kind=item['kind'],
                              sha=_sha(checkout / item['path'])
                              if item['kind'] != 'asset' else None)
                         for item in plan['files']],
                  directories=created_dirs)
    (folder / RECORD_FILE).write_text(json.dumps(record, indent=1),
                                      encoding='utf-8')
    return record


def _remove(root: Path, checkout: Path, plan: dict, written: List[str],
            directories: List[str]) -> List[str]:
    """Take published files out of the checkout (edited files are restored
    from the backup).

    :param root: Workspace root.
    :param checkout: Checkout root.
    :param plan: The plan.
    :param written: The published paths.
    :param directories: The folders the publication created.
    :return: The paths that could not be restored.
    """
    kinds = {item['path']: item['kind'] for item in plan['files']}
    backup = publish_root(root) / BACKUP_DIR
    failed = []
    for path in reversed(written):
        target = checkout / path
        try:
            if kinds.get(path) == 'edit':
                shutil.copy2(backup / path, target)
            elif target.is_file():
                target.unlink()
        except OSError:
            failed.append(path)
    for directory in sorted(directories, key=len, reverse=True):
        folder = checkout / directory
        # caches written by imports of the published modules
        cache = folder / '__pycache__'
        if cache.is_dir():
            shutil.rmtree(cache, ignore_errors=True)
        try:
            folder.rmdir()
        except OSError:
            failed.append(directory)
    return failed


def undo(root: Path, checkout: Path) -> dict:
    """Take a publication out of the checkout (before it is committed).

    An edited file is restored only if nobody changed it since.

    :param root: Workspace root.
    :param checkout: Checkout root.
    :return: dict(removed, failed).
    """
    record = load_record(root)
    plan = load_plan(root)
    if record is None or plan is None:
        raise ValueError('Nothing is published')
    if Path(record['checkout']) != checkout:
        raise ValueError('The publication is in another checkout')
    if load_steps(root)['commit']['status'] == 'done':
        raise ValueError('The publication is committed: undo it with git')
    for item in record['files']:
        target = checkout / item['path']
        if item['sha'] and target.is_file() and _sha(target) != item['sha']:
            raise ValueError(f"{item['path']} changed since the publication")
    written = [item['path'] for item in record['files']]
    failed = _remove(root, checkout, plan, written, record['directories'])
    if not failed:
        (publish_root(root) / RECORD_FILE).unlink()
        for name in (STEPS_FILE, 'verify.json'):
            if (publish_root(root) / name).is_file():
                (publish_root(root) / name).unlink()
    return dict(removed=len(written) - len(failed), failed=failed)


def verify(root: Path, checkout: Path, profile: Path,
           timeout: float = 600) -> dict:
    """Check the published instrument in a new Python process (see
    publish_verify), which imports APERO from the checkout.

    :param root: Workspace root.
    :param checkout: Checkout root.
    :param profile: Onboarding profile folder (DRS_UCONFIG).
    :param timeout: Seconds before the check is stopped.
    :return: The report (dict(checks, mismatches, ok, time)).
    """
    record = load_record(root)
    plan = load_plan(root)
    if record is None or plan is None:
        raise ValueError('Publish the instrument first')
    options = dict(instrument=plan['instrument'], base=plan['base'],
                   checkout=str(checkout),
                   profile=str(profile),
                   assets=str(checkout / DRS / 'apero-assets' /
                              plan['names']['new']))
    env = dict(os.environ)
    env['DRS_UCONFIG'] = str(profile)
    env['PYTHONPATH'] = os.pathsep.join(
        [str(checkout / 'apero-drs'), str(checkout / 'apero-core')] +
        ([env['PYTHONPATH']] if env.get('PYTHONPATH') else []))
    env['MPLBACKEND'] = 'Agg'
    command = [sys.executable, '-m',
               'apero.tools.module.new_install.publish_verify',
               json.dumps(options)]
    started = time.time()
    try:
        result = subprocess.run(command, cwd=str(publish_root(root)), env=env,
                                text=True, capture_output=True,
                                timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ValueError('The check took too long')
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    try:
        report = json.loads(lines[-1])
    except (IndexError, ValueError):
        tail = (result.stderr or result.stdout).strip().splitlines()[-8:]
        report = dict(ok=False, mismatches=[], checks=[dict(
            name='start', ok=False, detail='\n'.join(tail))])
    report['time'] = time.time()
    report['seconds'] = round(time.time() - started, 1)
    (publish_root(root) / 'verify.json').write_text(
        json.dumps(report, indent=1), encoding='utf-8')
    set_step(root, 'verify', 'done' if report.get('ok') else 'failed')
    return report


def load_verify(root: Path) -> Optional[dict]:
    """The latest check of the published instrument.

    :param root: Workspace root.
    :return: The report, or None.
    """
    path = publish_root(root) / 'verify.json'
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding='utf-8'))


def messages(plan: dict, review_data: Optional[dict] = None) -> dict:
    """The commit message and the pull request text of a publication.

    :param plan: The dry run.
    :param review_data: The review (see review.build), for its summary.
    :return: dict(title, commit, pr).
    """
    name = plan['names']
    totals = plan['totals']
    title = (f"[APERO+APEROCORE.NEW_INST] Add the {name['NEW']} instrument "
             f"(onboarded from {name['BASE']})")
    commit = (f"{title}\n\n"
              f"Instrument, recipes, run files and static settings of "
              f"{name['NEW']}, made with apero_new_inst from "
              f"{name['BASE']} (reference night {name['night']}). "
              f"Registers it in DRS.INSTRUMENTS, select.py, drs_run_ini.py "
              f"and the language modules. Assets (apero-assets/"
              f"{name['new']}) are uploaded with apero_assets.py.\n")
    lines = [f"## {name['NEW']}", '',
             f"Onboarded with `apero_new_inst` from **{name['BASE']}** "
             f"(reference night `{name['night']}`).", '',
             '### Files', '',
             f"- {totals['new']} new files: `instruments/{name['new']}/`, "
             f"`recipes/{name['new']}/`, `tools/recipes/{name['new']}/`, "
             f"`runfiles_{name['new']}.py`, `{name['new']}_static.yaml`",
             f"- {totals['edit']} registrations: " + ', '.join(
                 f"`{item['path']}`" for item in plan['files']
                 if item['kind'] == 'edit'),
             f"- assets: {totals['assets']} files "
             f"({totals['asset_bytes'] / 1e6:.0f} MB, "
             f"{totals['onboarding']} made by the onboarding), uploaded "
             "with `apero_assets.py update-remote`", '']
    if review_data:
        stages = review_data.get('stages') or []
        decision = (review_data.get('decision') or dict())
        marks = decision.get('marks') or dict()
        flags = review_data.get('summary', dict()).get('flags', dict())
        parameters = review_data.get('parameters') or dict()
        changed = sum(len(parameters.get(key) or [])
                      for key in ('constants', 'configuration', 'static'))
        lines += ['### Review', '',
                  f"- {sum(1 for stage in stages if marks.get(stage['stage']) == 'ok')}"
                  f" of {len(stages)} stages marked as looking right",
                  f"- {flags.get('error', 0)} errors, "
                  f"{flags.get('warning', 0)} warnings",
                  f"- {changed} parameters changed from {name['BASE']}"]
        if decision.get('override'):
            lines.append('- **Approved despite failed quality control:** '
                         + str(decision.get('override_note') or ''))
        lines.append('')
    lines += ['The onboarding review report (PDF) is attached.', '']
    return dict(title=title, commit=commit, pr='\n'.join(lines))


def _git(checkout: Path, arguments: List[str],
         timeout: float = 120) -> subprocess.CompletedProcess:
    """Run git in the checkout.

    :param checkout: Checkout root.
    :param arguments: git arguments.
    :param timeout: Seconds.
    :return: The finished process.
    """
    return subprocess.run(['git'] + arguments, cwd=str(checkout), text=True,
                          capture_output=True, timeout=timeout)


def _compare_url(remote: str, base: str, branch: str) -> Optional[str]:
    """The GitHub page that opens a pull request (when gh is unavailable).

    :param remote: The origin URL.
    :param base: Target branch.
    :param branch: Publication branch.
    :return: The URL, or None for another host.
    """
    found = re.match(r'^(?:git@github\.com:|https://github\.com/)'
                     r'([^/]+)/(.+?)(?:\.git)?$', remote.strip())
    if found is None:
        return None
    return (f'https://github.com/{found.group(1)}/{found.group(2)}/compare/'
            f'{base}...{branch}?expand=1')


def git_state(checkout: Path, plan: dict) -> dict:
    """The git state the publication steps start from.

    :param checkout: Checkout root.
    :param plan: The dry run.
    :return: dict(current, branch, branch_exists, origin, base, gh,
             compare_url).
    """
    branch = plan['names']['branch']
    current = _git(checkout, ['rev-parse', '--abbrev-ref', 'HEAD'])
    exists = _git(checkout, ['rev-parse', '--verify', '--quiet',
                             f'refs/heads/{branch}'])
    origin = _git(checkout, ['remote', 'get-url', 'origin'])
    head = _git(checkout, ['symbolic-ref', '--short',
                           'refs/remotes/origin/HEAD'])
    base = (head.stdout.strip().split('/', 1)[-1] if head.returncode == 0
            else 'main')
    remote = origin.stdout.strip() if origin.returncode == 0 else ''
    return dict(current=current.stdout.strip(), branch=branch,
                branch_exists=exists.returncode == 0, origin=remote,
                base=base, gh=shutil.which('gh') is not None,
                compare_url=_compare_url(remote, base, branch)
                if remote else None)


def published_paths(plan: dict) -> List[str]:
    """The git tracked files of a publication (assets are not tracked).

    :param plan: The dry run.
    :return: Checkout-relative paths.
    """
    return [item['path'] for item in plan['files'] if item['kind'] != 'asset']


def git_steps(root: Path, checkout: Path, plan: dict) -> List[dict]:
    """The git steps of a publication with their commands.

    :param root: Workspace root.
    :param checkout: Checkout root.
    :param plan: The dry run.
    :return: list of dict(step, argv: [list], command: text).
    """
    state = git_state(checkout, plan)
    branch = state['branch']
    folder = publish_root(root)
    paths = published_paths(plan)
    steps = [dict(step='branch', argv=[
        ['git', 'checkout', branch] if state['branch_exists']
        else ['git', 'checkout', '-b', branch]])]
    steps.append(dict(step='commit', argv=[
        ['git', 'add', '--'] + paths,
        ['git', 'commit', '-F', str(folder / 'commit_message.txt'), '--']
        + paths]))
    steps.append(dict(step='push', argv=[
        ['git', 'push', '-u', 'origin', branch]]))
    title = messages(plan)['title']
    if state['gh']:
        pr = [['gh', 'pr', 'create', '--base', state['base'], '--head',
               branch, '--title', title, '--body-file',
               str(folder / 'pull_request.md')]]
    else:
        pr = []
    steps.append(dict(step='pr', argv=pr, url=state['compare_url']))

    for step in steps:
        commands = [shlex.join(argv) for argv in step['argv']]
        step['command'] = (f'cd {shlex.quote(str(checkout))} && ' +
                           ' && '.join(commands)) if commands else ''
    return steps


def write_messages(root: Path, texts: dict) -> None:
    """Keep the (edited) commit message and pull request text for git.

    :param root: Workspace root.
    :param texts: dict(commit, pr).
    :return: None.
    """
    folder = publish_root(root)
    for key, filename in (('commit', 'commit_message.txt'),
                          ('pr', 'pull_request.md')):
        text = texts.get(key)
        if type(text) is not str or not text.strip():
            raise ValueError('The commit message and the pull request text '
                             'are required')
        (folder / filename).write_text(text, encoding='utf-8')


def run_git_step(root: Path, checkout: Path, step: str) -> dict:
    """Run one git step of the publication (the user's explicit action).

    :param root: Workspace root.
    :param checkout: Checkout root.
    :param step: 'branch', 'commit', 'push' or 'pr'.
    :return: dict(step, ok, output, command).
    """
    plan = load_plan(root)
    if plan is None or load_record(root) is None:
        raise ValueError('Publish the instrument first')
    steps = {item['step']: item for item in git_steps(root, checkout, plan)}
    if step not in steps:
        raise ValueError('Unknown git step')
    item = steps[step]
    if not item['argv']:
        raise ValueError('This step has no command here')
    if step == 'commit':
        current = _git(checkout, ['rev-parse', '--abbrev-ref', 'HEAD'])
        if current.stdout.strip() != plan['names']['branch']:
            raise ValueError('Check out the publication branch first')
    output = []
    ok = True
    for argv in item['argv']:
        result = subprocess.run(argv, cwd=str(checkout), text=True,
                                capture_output=True, timeout=600)
        output.append(f'$ {" ".join(argv[:4])}...\n' if len(argv) > 6
                      else f'$ {" ".join(argv)}\n')
        output.append((result.stdout + result.stderr).strip())
        if result.returncode != 0:
            ok = False
            break
    text = '\n'.join(part for part in output if part)
    set_step(root, step, 'done' if ok else 'failed', text)
    return dict(step=step, ok=ok, command=item['command'], output=text)


def assets_command(checkout: Path, profile: Path) -> dict:
    """The command that uploads the assets (apero_assets.py update-remote).

    The upload sends the whole ``apero-assets`` folder (all instruments) and
    rewrites ``apero-drs/apero/data/checksums.yaml``, which is then
    committed too.

    :param checkout: Checkout root.
    :param profile: The profile whose upload settings are used.
    :return: dict(argv, env, command, indir).
    """
    indir = str(checkout / DRS / 'apero-assets') + os.sep
    script = checkout / DRS / 'tools' / 'recipes' / 'dev' / 'apero_assets.py'

    argv = [sys.executable, str(script), 'update-remote', f'--indir={indir}']
    return dict(argv=argv, env=dict(DRS_UCONFIG=str(profile)), indir=indir,
                command=(f'DRS_UCONFIG={shlex.quote(str(profile))} '
                         f'apero_assets.py update-remote '
                         f'--indir={shlex.quote(indir)}'))


# the publication steps after the copy (each done or skipped)
STEPS = ('verify', 'branch', 'commit', 'push', 'pr', 'assets')
STEPS_FILE = 'steps.json'
ASSETS_LOG = 'assets.log'
# the running asset uploads (workspace root -> process)
UPLOADS: Dict[str, subprocess.Popen] = dict()


def check_available(workspace_path: str, roots: List[str]) -> None:
    """Refuse publishing until the review is approved (the publish stage
    can be completed).

    :param workspace_path: Workspace path.
    :param roots: Exact protected roots of the workspace.
    :return: None.
    :raises ValueError: If the publish stage is not available yet.
    """
    state = controller.progress(workspace_path, roots)
    visible = {item['id']: item for item in state['steps']}
    if 'publish' not in visible or not visible['publish']['can_complete']:
        raise ValueError('Publish is available once the review is approved')


def load_steps(root: Path) -> Dict[str, dict]:
    """The state of the publication steps.

    :param root: Workspace root.
    :return: dict(step: dict(status, time, output)).
    """
    path = publish_root(root) / STEPS_FILE
    saved = (json.loads(path.read_text(encoding='utf-8'))
             if path.is_file() else dict())
    return {step: saved.get(step) or dict(status='pending')
            for step in STEPS}


def set_step(root: Path, step: str, status: str, output: str = '') -> dict:
    """Record a publication step (done, skipped, failed, running, pending).

    :param root: Workspace root.
    :param step: One of STEPS.
    :param status: The status.
    :param output: Command output (kept short).
    :return: All steps.
    """
    if step not in STEPS or status not in ('done', 'skipped', 'failed',
                                           'running', 'pending'):
        raise ValueError('Invalid publication step')
    steps = load_steps(root)
    steps[step] = dict(status=status, time=time.time(),
                       output=str(output)[-20000:])
    (publish_root(root) / STEPS_FILE).write_text(json.dumps(steps, indent=1),
                                                 encoding='utf-8')
    return steps


def completion(root: Path) -> dict:
    """The publish decision (refused until the instrument is published and
    every step is done or skipped).

    :param root: Workspace root.
    :return: dict(published, plan, instrument, steps).
    """
    record = load_record(root)
    if record is None:
        raise ValueError('Publish the instrument first')
    steps = load_steps(root)
    waiting = [step for step, state in steps.items()
               if state['status'] not in ('done', 'skipped')]
    if waiting:
        raise ValueError('Steps not done or skipped: ' + ', '.join(waiting))
    return dict(published=True, plan=record['plan'],
                instrument=record['instrument'],
                steps={step: state['status'] for step, state in steps.items()})


def start_assets(root: Path, checkout: Path, profile: Path) -> dict:
    """Start the asset upload (apero_assets.py update-remote) in the
    background; its output goes to ``publish/assets.log``.

    :param root: Workspace root.
    :param checkout: Checkout root.
    :param profile: The profile whose upload settings are used.
    :return: The assets step state.
    """
    if load_record(root) is None:
        raise ValueError('Publish the instrument first')
    key = str(root)
    running = UPLOADS.get(key)
    if running is not None and running.poll() is None:
        raise ValueError('The upload is running')
    command = assets_command(checkout, profile)
    env = dict(os.environ, **command['env'])
    env['PYTHONPATH'] = os.pathsep.join(
        [str(checkout / 'apero-drs'), str(checkout / 'apero-core')] +
        ([env['PYTHONPATH']] if env.get('PYTHONPATH') else []))
    log = open(publish_root(root) / ASSETS_LOG, 'w', encoding='utf-8')
    try:
        UPLOADS[key] = subprocess.Popen(
            command['argv'], cwd=str(publish_root(root)), env=env,
            stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    finally:
        log.close()
    return set_step(root, 'assets', 'running')['assets']


def assets_state(root: Path) -> dict:
    """The asset upload step, updated when its process ended.

    :param root: Workspace root.
    :return: dict(status, time, output).
    """
    state = load_steps(root)['assets']
    log = publish_root(root) / ASSETS_LOG
    tail = (log.read_text(encoding='utf-8', errors='replace')[-6000:]
            if log.is_file() else '')
    process = UPLOADS.get(str(root))
    if state['status'] == 'running':
        if process is None:
            # the GUI restarted during the upload: its end is unknown
            state = set_step(root, 'assets', 'failed', tail)['assets']
        elif process.poll() is not None:
            status = 'done' if process.returncode == 0 else 'failed'
            state = set_step(root, 'assets', status, tail)['assets']
    if state['status'] == 'running':
        state = dict(state, output=tail)
    return state


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
