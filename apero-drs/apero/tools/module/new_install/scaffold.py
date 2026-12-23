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


def add_definition(path: workspace.PathValue,
                   protected_roots: List[workspace.PathValue],
                   group: str, values: dict) -> None:
    """Create one reviewed definition within the isolated instrument.

    :param path: Onboarding workspace.
    :param protected_roots: Protected filesystem roots.
    :param group: Configuration group receiving the new definition.
    :param values: Validated UI constructor fields.
    :return: None. Writes source only inside the workspace.
    """
    if group not in ('constants', 'keywords', 'files', 'recipes', 'sequences'):
        raise ValueError('Unknown definition group')
    manifest = workspace.load_manifest(path, protected_roots)
    root = Path(path).resolve(strict=True)
    directory = Path(manifest['outputs']['scaffold']['directory']).resolve(
        strict=True)
    if root not in directory.parents:
        raise ValueError('Scaffold is outside the workspace')
    name = values.get('name', '')
    if type(name) is not str or not re.fullmatch(r'[A-Za-z_]\w{1,79}', name):
        raise ValueError('Definition name must be a Python identifier')
    description = values.get('description', '')
    if type(description) is not str or len(description) > 8000:
        raise ValueError('Invalid definition description')
    blocks = []
    recipe_path = None
    if group in ('constants', 'keywords'):
        registry = 'CDict' if group == 'constants' else 'KDict'
        dtype = values.get('dtype', 'str')
        dtypei = values.get('dtypei')
        types = ('str', 'int', 'float', 'bool', 'list', 'dict')
        if dtype not in types or (dtypei and dtypei not in types):
            raise ValueError('Invalid definition dtype')
        if group == 'keywords' and not name.startswith('KW_'):
            raise ValueError('Keyword identifiers must start with KW_')
        filename = group + '.py'
        arguments = [repr(name), 'source=__NAME__', 'onboarding=True',
                     'description={0!r}'.format(description),
                     'group={0!r}'.format(values.get('group') or None)]
        if group == 'keywords':
            arguments.extend(['key={0!r}'.format(values.get('value', 'NULL')),
                              'dtype={0}'.format(dtype),
                              'comment={0!r}'.format(
                                  values.get('comment', ''))])
        else:
            arguments.extend(['value={0!r}'.format(values.get('value')),
                              'dtype={0}'.format(dtype)])
            if dtypei:
                arguments.append('dtypei={0}'.format(dtypei))
            for field in ('minimum', 'maximum', 'length', 'options'):
                if values.get(field) is not None:
                    arguments.append('{0}={1!r}'.format(field, values[field]))
        blocks.append('{0}.add({1})\n'.format(
            registry, ',\n          '.join(arguments)))
    elif group == 'files':
        filename = 'file_definitions.py'
        if not name.startswith('RAW_'):
            raise ValueError('Raw file names must start with RAW_')
        hkey_rows = values.get('hkeys', [])
        if type(hkey_rows) is not list or any(
            type(row) is not dict or
            not str(row.get('keyword', '')).startswith('KW_') or
            not re.fullmatch(r'[A-Z0-9 _-]{1,80}',
                     str(row.get('header_key', '')).upper())
            for row in hkey_rows):
            raise ValueError('File header rules must use KW_ identifiers')
        hkeys = dict()
        header_keys = dict()
        for row in hkey_rows:
            keyword = row['keyword']
            if (keyword in header_keys and
                    header_keys[keyword] != row['header_key']):
                raise ValueError('One APERO keyword cannot map to two '
                                 'FITS cards')
            header_keys[keyword] = row['header_key']
            value = row.get('value')
            if keyword not in hkeys:
                hkeys[keyword] = value
            elif type(hkeys[keyword]) is list:
                hkeys[keyword].append(value)
            else:
                hkeys[keyword] = [hkeys[keyword], value]
        variable = name.lower()
        blocks.append("{0} = drs_finput({1!r}, filetype='.fits',\n"
                      "    suffix='', outclass=blank_ofile,\n"
                      '    instrument=__INSTRUMENT__, hkeys={2!r},\n'
                      '    description={3!r})\n'
                      'raw_file.addset({0})\n'.format(
                          variable, name, hkeys, description))
        keyword_path = directory / 'keywords.py'
        keyword_source = keyword_path.read_text(encoding='utf-8')
        for keyword, header_key in header_keys.items():
            if keyword not in keyword_source:
                raise ValueError('Define the APERO keyword before using it')
            keyword_source += '\nKDict.set({0!r}, key={1!r})\n'.format(
                keyword, header_key)
        compile(keyword_source, str(keyword_path), 'exec')
        keyword_path.write_text(keyword_source, encoding='utf-8')
    else:
        filename = 'recipe_definitions.py'
        if group == 'recipes':
            if not name.startswith('apero_'):
                raise ValueError('Recipe names must start with apero_')
            shortname = values.get('shortname', '')
            if not re.fullmatch(r'[A-Za-z_]\w{1,79}', str(shortname)):
                raise ValueError('A recipe shortname is required')
            blocks.append('{0} = DrsRecipe(__INSTRUMENT__, disabled=True)\n'
                          '{0}.name = {1!r}\n{0}.shortname = {2!r}\n'
                          '{0}.description = {3!r}\n'
                          'recipes.append({0})\n'.format(
                              name, name + '.py', shortname, description))
            recipe_path = root / 'recipes' / manifest['instrument'].lower()
            recipe_path.mkdir(parents=True, exist_ok=True)
            recipe_path = recipe_path / (name + '.py')
        else:
            recipes = values.get('recipes', [])
            if type(recipes) is not list or any(
                    not re.fullmatch(r'[A-Za-z_]\w{1,79}', str(recipe))
                    for recipe in recipes):
                raise ValueError('Invalid sequence recipe selection')
            blocks.append('{0} = DrsRunSequence({0!r}, __INSTRUMENT__,\n'
                          '    disabled=True, description={1!r})\n'.format(
                              name, description))
            blocks.extend('{0}.add({1})\n'.format(name, recipe)
                          for recipe in recipes)
    target = directory / filename
    source = target.read_text(encoding='utf-8')
    registry_name = 'CDict' if group == 'constants' else 'KDict'
    if group in ('constants', 'keywords'):
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Call) and node.args and isinstance(
                    node.func, ast.Attribute) and isinstance(
                    node.func.value, ast.Name):
                same_registry = node.func.value.id == registry_name
                same_name = (isinstance(node.args[0], ast.Constant)
                             and node.args[0].value == name)
                if same_registry and same_name:
                    raise ValueError('Definition already exists')
    elif any(isinstance(node, ast.Name) and node.id == name
             for node in ast.walk(ast.parse(source))):
        raise ValueError('Definition already exists')
    updated = source + '\n' + ''.join(blocks)
    if group == 'sequences':
        tree = ast.parse(source)
        registry = next((statement for statement in tree.body
                         if isinstance(statement, ast.Assign)
                         and any(isinstance(target, ast.Name)
                                 and target.id == 'sequences'
                                 for target in statement.targets)
                         and isinstance(statement.value, ast.List)), None)
        if registry is None:
            raise ValueError('Sequence registry is unavailable')
        original = ast.get_source_segment(source, registry)
        updated = updated.replace(original, '', 1)
        existing = [ast.unparse(item) for item in registry.value.elts]
        updated += '\nsequences = [{0}]\n'.format(', '.join(existing + [name]))
    compile(updated, str(target), 'exec')
    if recipe_path is not None and recipe_path.exists():
        raise ValueError('Recipe source already exists')
    target.write_text(updated, encoding='utf-8')
    if recipe_path is not None:
        banner = '# ' + '=' * 77 + '\n'
        template = ('#!/usr/bin/env python\n# -*- coding: utf-8 -*-\n'
                    '"""Unfinished onboarding recipe; enable when ready."""\n'
                    'from typing import Any\n\nimport apero\n\n'
                    + banner + '# Define variables\n' + banner +
                    '__NAME__ = {0!r}\n'.format(
                        'apero.recipes.{0}.{1}'.format(
                            manifest['instrument'].lower(), name)) +
                    '__version__ = apero.__version__\n'
                    '__authors__ = apero.__authors__\n'
                    '__date__ = apero.__date__\n\n'
                    + banner + '# Define classes\n' + banner + '\n'
                    + banner + '# Define functions\n' + banner +
                    'def main(**kwargs: Any) -> dict:\n'
                    '    """Run the recipe when its code is ready.\n\n'
                    '    :param kwargs: Recipe arguments.\n'
                    '    :return: Recipe results.\n'
                    '    """\n'
                    '    raise NotImplementedError(__NAME__)\n\n'
                    + banner + '# Start of code\n' + banner +
                    "if __name__ == '__main__':\n    main()\n\n"
                    + banner + '# End of code\n' + banner)
        recipe_path.write_text(template, encoding='utf-8')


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
    for item in items:
        changes = item.get('metadata_changes', [])
        if not changes:
            continue
        arguments = [repr(item['display_name']), 'source=__NAME__']
        if item.get('group'):
            arguments.append('group={0!r}'.format(item['group']))
        cleared = []
        for field in changes:
            value = item.get(field)
            if value is None:
                arguments.append('{0}=None'.format(field))
                cleared.append(field)
            elif field in ('dtype', 'dtypei'):
                arguments.append('{0}={1}'.format(field, value))
            else:
                arguments.append('{0}={1!r}'.format(field, value))
        registry = 'CDict' if group == 'constants' else 'KDict'
        additions.append('{0}.set({1})\n'.format(registry,
                                                ', '.join(arguments)))
        storage_name = item['display_name']
        if group == 'constants' and item.get('group'):
            storage_name = '{0}.{1}'.format(item['group'], storage_name)
        for field in cleared:
            additions.append('{0}.storage[{1!r}].{2} = None\n'.format(
                registry, storage_name, field))
    if additions:
        source += '\n# Added by new-instrument Configuration review.\n'
        source += ''.join(additions)
    compile(source, str(source_path), 'exec')
    source_path.write_text(source, encoding='utf-8')


def apply_recipe_decisions(path: workspace.PathValue,
                           protected_roots: List[workspace.PathValue],
                           items: dict) -> None:
    """Persist enabled/disabled decisions for recipes and sequences.

    :param path: Onboarding workspace.
    :param protected_roots: Protected filesystem roots.
    :param items: Validated configuration items by group.
    :return: None. Updates the isolated recipe registry.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    directory = Path(manifest['outputs']['scaffold']['directory'])
    target = directory / 'recipe_definitions.py'
    source = target.read_text(encoding='utf-8')
    blocks = []
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    replacements = []
    recipes = {}
    sequences = {item.get('variable'): item for item in items['sequences']}
    recipe_rows = {item.get('variable'): item for item in items['recipes']}
    shortnames = {name: item.get('variable') for item in items['recipes']
                  for name in (item.get('shortname'),
                               item.get('original_shortname')) if name}
    selected_occurrences = {
        variable: set(item.get('recipes', []))
        for variable, item in sequences.items()}
    sequence_found = {variable: set() for variable in sequences}
    for statement in tree.body:
        if (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Name)):
            target_name = statement.targets[0].id
            value = statement.value
            if isinstance(value, ast.Call) and value.args:
                constructor = (value.func.id if isinstance(value.func, ast.Name)
                               else value.func.attr
                               if isinstance(value.func, ast.Attribute) else '')
                if constructor == 'DrsRecipe':
                    recipes[target_name] = target_name
        if (not isinstance(statement, ast.Expr) or
                not isinstance(statement.value, ast.Call)):
            continue
        call = statement.value
        if not isinstance(call.func, ast.Attribute) or call.func.attr != 'add':
            continue
        owner = call.func.value
        if not isinstance(owner, ast.Name) or owner.id not in sequences:
            continue
        recipe_name = ast.unparse(call.args[0]) if call.args else ''
        selected_recipe = recipe_rows.get(recipe_name)
        shortname = None
        name_arg = next((arg.value for arg in call.keywords
                         if arg.arg == 'name'), None)
        if isinstance(name_arg, ast.Constant):
            shortname = name_arg.value
        if shortname is None and selected_recipe is not None:
            shortname = selected_recipe.get('original_shortname')
        if shortname is None:
            shortname = recipe_name
        if (shortname is not None and
            shortname in selected_occurrences[owner.id]):
            sequence_found[owner.id].add(shortname)
        else:
            start = offsets[statement.lineno - 1]
            end = offsets[statement.end_lineno]
            replacements.append((start, end, ''))
    for group in ('recipes', 'sequences'):
        for item in items[group]:
            variable = item.get('variable')
            if not variable or not variable.isidentifier():
                continue
            disabled = (item.get('included') is False
                        or item.get('disabled') is True)
            blocks.append('{0}.disabled = {1!r}\n'.format(variable, disabled))
            if group == 'recipes':
                if item.get('shortname'):
                    blocks.append('{0}.shortname = {1!r}\n'.format(
                        variable, item['shortname']))
                if item.get('description') is not None:
                    blocks.append('{0}.description = {1!r}\n'.format(
                        variable, item['description']))
            elif item.get('description') is not None:
                blocks.append('{0}.description = {1!r}\n'.format(
                    variable, item['description']))
    for variable, selected in selected_occurrences.items():
        for shortname in sorted(selected - sequence_found[variable]):
            recipe_variable = shortnames.get(shortname)
            if recipe_variable:
                blocks.append('{0}.add({1}, name={2!r})\n'.format(
                    variable, recipe_variable, shortname))
    for start, end, replacement in sorted(replacements, reverse=True):
        source = source[:start] + replacement + source[end:]
    source += '\n' + ''.join(blocks)
    compile(source, str(target), 'exec')
    target.write_text(source, encoding='utf-8')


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
        description = next((keyword for keyword in statement.value.keywords
                            if keyword.arg == 'description'), None)
        if description is not None and 'description' in item:
            start = offsets[description.value.lineno - 1]
            start += description.value.col_offset
            end = offsets[description.value.end_lineno - 1]
            end += description.value.end_col_offset
            replacements.append((start, end, repr(item['description'])))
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
    # never an existing APERO instrument (or an invalid module name)
    workspace.check_new_instrument(instrument)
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
        if expected and expected <= actual:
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
