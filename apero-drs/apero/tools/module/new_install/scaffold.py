#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Copy an existing instrument scaffold into an isolated workspace."""

import ast
import os
import re
import shutil
from pathlib import Path
from typing import List

from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.scaffold'
INSTRUMENT_FILES = (
    '__init__.py', 'config.py', 'constants.py', 'file_definitions.py',
    'instrument.py', 'keywords.py', 'recipe_definitions.py')

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def _append_new_definitions(path: Path, definitions: list) -> None:
    """Append generated raw and preprocessed definitions to the scaffold.

    :param path: Isolated scaffold file_definitions.py path.
    :param definitions: Validated DPRTYPE and identity-header definitions.
    :return: None.
    """
    if not definitions:
        return
    blocks = []
    for definition in definitions:
        name = definition['dprtype']
        suffix = name.lower()
        if re.fullmatch(r'[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+', name) is None:
            raise ValueError('Invalid generated file-definition name')
        raw_name = 'raw_onboarding_' + suffix
        pp_name = 'pp_onboarding_' + suffix
        hkeys = []
        for entry in definition['hkeys']:
            keyword = entry['keyword']
            if re.fullmatch(r'KW_[A-Z0-9_]+', keyword) is None:
                raise ValueError('Invalid generated keyword symbol')
            hkeys.append("{0}={1!r}".format(keyword, entry['value']))
        hkey_separator = ',\n                                  '
        hkey_text = hkey_separator.join(hkeys)
        block = (
            '\n# ----------------------------------------'
            '\n# Onboarding raw identity: {0}\n'
            '{1} = drs_finput(\'RAW_{0}\', filetype=\'.fits\', suffix=\'\',\n'
            '    inext=\'.fits\', outclass=blank_ofile,\n'
            '    instrument=__INSTRUMENT__,\n'
            '    hkeys=dict({2}),\n'
            '    description=\'Raw onboarding identity {0}\')\n'
            'raw_file.addset({1})\n\n'
            '{3} = drs_finput(\'{0}\', filetype=\'.fits\', suffix=\'_pp\',\n'
            '    intype={1}, inext=\'.fits\', outclass=general_ofile,\n'
            '    hkeys=dict(KW_DPRTYPE=\'{0}\'),\n'
            '    description=\'Preprocessed onboarding identity {0}\')\n'
            'pp_file.addset({3})\n').format(name, raw_name, hkey_text, pp_name)
        compile(block, str(path), 'exec')
        blocks.append(block)
    with path.open('a', encoding='utf-8') as stream:
        stream.write(''.join(blocks))


def plan(path: workspace.PathValue,
         protected_roots: List[workspace.PathValue], instrument: str,
         base_instrument: str, checkout: str) -> dict:
    """Describe the isolated scaffold without creating files.

    :param path: Existing onboarding workspace.
    :param protected_roots: Protected roots for workspace access.
    :param instrument: New instrument name.
    :param base_instrument: Supported source instrument.
    :param checkout: APERO source checkout.
    :return: Base identity, target directory and files to create.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    if manifest['instrument'] != instrument:
        raise ValueError('Instrument selection changed')
    if manifest['base_instrument'] != base_instrument:
        raise ValueError('Base instrument selection changed')
    root = Path(checkout).resolve(strict=True)
    source = root / 'apero-drs' / 'apero' / 'instruments'
    source = source / base_instrument.lower()
    if not source.is_dir():
        raise ValueError('Base instrument directory is unavailable')
    target = Path(path).resolve(strict=True) / 'instruments'
    target = target / instrument.lower()
    files = [str((target / name).relative_to(Path(path).resolve(strict=True)))
             for name in INSTRUMENT_FILES]
    files.append(str((target / 'ONBOARDING.md').relative_to(
        Path(path).resolve(strict=True))))
    return dict(base_instrument=base_instrument, instrument=instrument,
                directory=str(target), files=files, overwrite=False)


def apply_registry_values(path: workspace.PathValue,
                         protected_roots: List[workspace.PathValue],
                         group: str, items: list) -> None:
    """Apply confirmed source-line value edits in the isolated scaffold.

    :param path: Existing onboarding workspace.
    :param protected_roots: Protected roots for workspace access.
    :param group: Configuration group, constants or keywords.
    :param items: Confirmed item review rows from the UI.
    :return: None.
    """
    if group not in ('constants', 'keywords'):
        return
    manifest = workspace.load_manifest(path, protected_roots)
    scaffold = manifest['outputs'].get('scaffold', {})
    directory = Path(scaffold.get('directory', '')).resolve(strict=True)
    filename = 'constants.py' if group == 'constants' else 'keywords.py'
    source_path = directory / filename
    source = source_path.read_text(encoding='utf-8')
    tree = ast.parse(source)
    replacements = []
    matched = set()
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    for item in items:
        if 'value' not in item or item.get('display_name') is None:
            continue
        target = None
        expected_line = int(item.get('line') or 0)
        expected_group = item.get('group')
        for statement in tree.body:
            if not isinstance(statement, ast.Expr):
                continue
            call = statement.value
            if not isinstance(call, ast.Call) or not isinstance(
                    call.func, ast.Attribute):
                continue
            if call.func.attr != 'set' or not call.args:
                continue
            try:
                call_name = ast.literal_eval(call.args[0])
            except (SyntaxError, ValueError):
                continue
            call_group = next((entry.value for entry in call.keywords
                               if entry.arg == 'group'), None)
            try:
                call_group = (ast.literal_eval(call_group)
                              if call_group is not None else None)
            except (SyntaxError, ValueError):
                call_group = None
            same_line = expected_line and call.lineno == expected_line
            same_symbol = (call_name == item['display_name'] and
                           (group == 'keywords' or
                            call_group == expected_group))
            if same_line or same_symbol:
                target = call
                break
        if target is None:
            continue
        field = item.get('field', 'value' if group == 'constants' else 'key')
        keyword = next((entry for entry in target.keywords
                        if entry.arg == field), None)
        if keyword is None:
            continue
        start = offsets[keyword.value.lineno - 1] + keyword.value.col_offset
        end_line = keyword.value.end_lineno
        end = offsets[end_line - 1] + keyword.value.end_col_offset
        replacements.append((start, end, repr(item['value'])))
        matched.add(item['name'])
    for start, end, replacement in sorted(replacements, reverse=True):
        source = source[:start] + replacement + source[end:]
    additions = []
    for item in items:
        if item.get('name') in matched or 'value' not in item:
            continue
        display_name = item.get('display_name')
        if display_name is None:
            continue
        field = item.get('field', 'value' if group == 'constants' else 'key')
        arguments = [repr(display_name), '{0}={1!r}'.format(field,
                                                          item['value']),
                     'source=__NAME__']
        if item.get('group'):
            arguments.append('group={0!r}'.format(item['group']))
        registry = 'CDict' if group == 'constants' else 'KDict'
        additions.append('{0}.set({1})\n'.format(registry,
                                                ', '.join(arguments)))
    if additions:
        source += '\n# Added by new-instrument Configuration review.\n'
        source += ''.join(additions)
    compile(source, str(source_path), 'exec')
    source_path.write_text(source, encoding='utf-8')


def apply_file_values(path: workspace.PathValue,
                      protected_roots: List[workspace.PathValue],
                      items: list) -> None:
    """Apply confirmed raw-file hkey edits in the isolated scaffold.

    :param path: Existing onboarding workspace.
    :param protected_roots: Protected roots used to validate workspace access.
    :param items: Confirmed raw-file rows from the UI.
    :return: None.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    scaffold = manifest['outputs'].get('scaffold', {})
    directory = Path(scaffold.get('directory', '')).resolve(strict=True)
    source_path = directory / 'file_definitions.py'
    source = source_path.read_text(encoding='utf-8')
    tree = ast.parse(source)
    by_line = {int(item.get('line')): item for item in items
               if type(item.get('hkeys')) is list}
    replacements = []
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    for statement in tree.body:
        if not isinstance(statement, ast.Assign):
            continue
        item = by_line.get(statement.lineno)
        if item is None or not isinstance(statement.value, ast.Call):
            continue
        hkeys = next((keyword for keyword in statement.value.keywords
                      if keyword.arg == 'hkeys'), None)
        if hkeys is None:
            continue
        values = {row['keyword']: row['value'] for row in item['hkeys']
                  if type(row) is dict and 'keyword' in row}
        start = offsets[hkeys.value.lineno - 1] + hkeys.value.col_offset
        end = offsets[hkeys.value.end_lineno - 1] + hkeys.value.end_col_offset
        replacements.append((start, end, repr(values)))
    for start, end, replacement in sorted(replacements, reverse=True):
        source = source[:start] + replacement + source[end:]
    compile(source, str(source_path), 'exec')
    source_path.write_text(source, encoding='utf-8')


def scaffold_instrument(path: workspace.PathValue,
                       protected_roots: List[workspace.PathValue],
                       instrument: str, base_instrument: str,
                       checkout: str) -> dict:
    """Copy a base instrument directory into the isolated workspace.

    The copied files remain outside the source checkout and no APERO profile
    is modified. Instrument names are preserved as explicit scaffolding values
    until the user edits the copied source.

    :param path: Existing isolated onboarding workspace.
    :param protected_roots: Protected roots used to validate workspace access.
    :param instrument: Explicit new instrument name.
    :param base_instrument: Existing APERO base instrument name.
    :param checkout: Source checkout or installed package checkout.
    :return: Strict JSON copy manifest and copied file list.
    """
    if type(instrument) is not str or not instrument.strip():
        raise ValueError('Invalid instrument name')
    if instrument in ('.', '..') or Path(instrument).name != instrument:
        raise ValueError('Invalid instrument name')
    if base_instrument not in ('SPIROU', 'NIRPS_HA', 'NIRPS_HE'):
        raise ValueError('Unsupported base instrument')
    manifest = workspace.load_manifest(path, protected_roots)
    if manifest['instrument'] != instrument:
        raise ValueError('Instrument selection changed')
    if manifest['base_instrument'] != base_instrument:
        raise ValueError('Base instrument selection changed')

    checkout_path = Path(checkout).resolve(strict=True)
    base_name = base_instrument.lower()
    source = checkout_path / 'apero-drs' / 'apero' / 'instruments'
    source = source / base_name
    if not source.is_dir():
        raise ValueError('Base instrument directory is unavailable')

    workspace_path = Path(path).resolve(strict=True)
    target = workspace_path / 'instruments' / instrument.lower()
    resolved_target = target.resolve()
    if workspace_path not in resolved_target.parents:
        raise ValueError('Instrument scaffold must be inside workspace')
    target.mkdir(parents=True, exist_ok=True)
    existing = list(target.iterdir())
    prior = manifest['outputs'].get('scaffold')
    prior_matches = (type(prior) is dict and
                     prior.get('directory') == str(target))
    if existing and prior_matches:
        expected = set(prior.get('files', []))
        actual = {str(item.relative_to(workspace_path))
                  for item in target.rglob('*') if item.is_file()}
        if expected and actual == set(expected):
            return prior
    if existing:
        raise ValueError('Instrument scaffold target is not empty')

    copied = []
    for filename in INSTRUMENT_FILES:
        source_file = source / filename
        if not source_file.is_file():
            raise ValueError('Required base instrument file is unavailable')
        if source_file.is_symlink():
            raise ValueError('Base instrument files cannot be symbolic links')
        destination = target / filename
        shutil.copy2(source_file, destination)
        copied.append(str(destination.relative_to(workspace_path)))

    notes = target / 'ONBOARDING.md'
    notes.write_text(
        '# {0}\n\nCopied from {1}. Edit files here only; this scaffold is '
        'not installed in APERO until explicitly published.\n'.format(
            instrument, base_instrument), encoding='utf-8')
    copied.append(str(notes.relative_to(workspace_path)))
    raw_decision = manifest['steps'].get('raw', dict()).get('decision', {})
    definitions = raw_decision.get('new_file_definitions', [])
    _append_new_definitions(target / 'file_definitions.py', definitions)

    result = dict(base_instrument=base_instrument,
                  instrument=instrument, directory=str(target),
                  files=copied)
    changes = dict(outputs=dict(scaffold=result))
    workspace.update_manifest(path, protected_roots, manifest['revision'],
                              changes)
    return result


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
