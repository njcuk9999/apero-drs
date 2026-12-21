#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Inventory isolated instrument definitions and recipe sources."""

import ast
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from aperocore import drs_lang
from apero.tools.module.new_install import comparison
from apero.tools.module.new_install import file_inventory
from apero.tools.module.new_install import inventory
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.discovery'

# =============================================================================
# Define functions
# =============================================================================
def _source(path: Path) -> str:
    """Read one explicitly selected Python source file.

    :param path: Source file expected below a validated checkout.
    :return: UTF-8 source text.
    :raises ValueError: If the path is not a regular Python file.
    """
    if path.suffix != '.py' or not path.is_file() or path.is_symlink():
        raise ValueError('Expected a regular Python source file')
    return path.read_text(encoding='utf-8')


def _literal(expression: Any) -> Any:
    """Decode a safe literal expression while retaining unknown source.

    :param expression: Source expression from an inventory record.
    :return: Decoded JSON-compatible value or original expression text.
    """
    if not isinstance(expression, str):
        return expression
    try:
        value = ast.literal_eval(expression)
    except (SyntaxError, ValueError):
        try:
            value = _safe_value(ast.parse(expression, mode='eval').body, {})
        except (SyntaxError, TypeError, ValueError):
            return expression
    if isinstance(value, (str, int, float, bool, list, dict)) or value is None:
        return value
    return expression


def _registry_fields(records: list) -> dict:
    """Merge source-ordered registry definitions by qualified name.

    :param records: Default-registry operations.
    :return: Final keyword metadata per registry name and group.
    """
    fields = dict()
    for record in records:
        name = str(record.get('name'))
        group = record.get('group')
        identifier = (name, group)
        current = dict(fields.get(identifier, {}))
        current.update(record.get('keywords', {}))
        fields[identifier] = current
    return fields


def _safe_value(node: Any, bindings: Dict[str, Any]) -> Any:
    """Evaluate a restricted literal expression with module-name bindings.

    :param node: Parsed AST expression.
    :param bindings: Already resolved simple module bindings.
    :return: JSON-compatible value, or the original expression unavailable.
    :raises ValueError: If the expression would execute nonliteral code.
    """
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in bindings:
            raise ValueError('Unresolved name')
        return bindings[node.id]
    if isinstance(node, ast.List):
        return [_safe_value(item, bindings) for item in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_safe_value(item, bindings) for item in node.elts)
    if isinstance(node, ast.Set):
        return {_safe_value(item, bindings) for item in node.elts}
    if isinstance(node, ast.Dict):
        output = dict()
        for key, value in zip(node.keys, node.values):
            if key is None:
                raise ValueError('Dictionary expansion is not supported')
            output[_safe_value(key, bindings)] = _safe_value(value, bindings)
        return output
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _safe_value(node.left, bindings)
        right = _safe_value(node.right, bindings)
        return left + right
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_safe_value(node.operand, bindings)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return +_safe_value(node.operand, bindings)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if node.func.attr == 'format':
            template = _safe_value(node.func.value, bindings)
            args = [_safe_value(item, bindings) for item in node.args]
            kwargs = {item.arg: _safe_value(item.value, bindings)
                      for item in node.keywords if item.arg is not None}
            if isinstance(template, str):
                return template.format(*args, **kwargs)
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and
            node.func.id == 'dict' and not node.args):
        return {item.arg: _safe_value(item.value, bindings)
                for item in node.keywords if item.arg is not None}
    raise ValueError('Nonliteral expression')


def _safe_bindings(source: str) -> dict:
    """Resolve simple module assignments used by registry/file definitions.

    :param source: Python source for the selected base instrument module.
    :return: Mapping of safe variable names to evaluated values.
    """
    bindings: Dict[str, Any] = dict()
    tree = ast.parse(source)
    for statement in tree.body:
        targets = statement.targets if isinstance(statement, ast.Assign) else []
        if len(targets) == 1 and isinstance(targets[0], ast.Name):
            try:
                bindings[targets[0].id] = _safe_value(statement.value, bindings)
            except (TypeError, ValueError):
                continue
        if len(targets) == 1 and isinstance(targets[0], ast.Subscript):
            owner = targets[0].value
            if not isinstance(owner, ast.Name) or owner.id not in bindings:
                continue
            if not isinstance(bindings[owner.id], dict):
                continue
            try:
                key = _safe_value(targets[0].slice, bindings)
                value = _safe_value(statement.value, bindings)
                bindings[owner.id][key] = value
            except (TypeError, ValueError):
                continue
    return bindings


def _resolved_registry_values(source: str, kind: str) -> dict:
    """Resolve safe instrument registry values by qualified name.

    :param source: Instrument constants or keywords source.
    :param kind: Registry kind, CDict or KDict.
    :return: Mapping of ``group.name`` or keyword symbol to value.
    """
    bindings = _safe_bindings(source)
    values = dict()
    records = inventory.inventory_registries(source, kind)
    for record in records:
        if record.get('operation') not in ('set', 'add'):
            continue
        field = 'key' if record.get('kind') == 'KDict' else 'value'
        expression = record.get('keywords', {}).get(field)
        if expression is None:
            continue
        try:
            value = _safe_value(ast.parse(str(expression), mode='eval').body,
                                bindings)
        except (SyntaxError, TypeError, ValueError):
            value = _literal(expression)
        group = record.get('group')
        name = str(record.get('name'))
        key = '{0}.{1}'.format(group, name) if group else name
        values[key] = value
        if kind == 'KDict':
            values[name] = value
    return values


def _registry_review(default_records: list, base_records: list,
                     base_values: dict, identity_names: set,
                     raw_only: bool = False,
                     groups: Optional[set] = None) -> list:
    """Select actionable metadata rows with evaluated base values.

    :param default_records: Default CDict/KDict operations.
    :param base_records: Base-instrument registry operations.
    :param base_values: Evaluated base override values.
    :param identity_names: Selected raw identity keyword names.
    :param raw_only: Limit to raw/onboarding/identity keyword relevance.
    :param groups: Select every constant of these groups instead of the
        constants marked for onboarding (stage parameters).
    :return: Stable per-name rows for the configuration UI.
    """
    definitions = _registry_fields(default_records)
    if raw_only:
        for record in base_records:
            name = str(record.get('name'))
            identifier = next((key for key in definitions if key[0] == name),
                              (name, None))
            merged = dict(definitions.get(identifier, {}))
            merged.update(record.get('keywords', {}))
            definitions[identifier] = merged
    else:
        for record in base_records:
            identifier = (str(record.get('name')), record.get('group'))
            if identifier in definitions:
                definitions[identifier].update(record.get('keywords', {}))
            elif record.get('operation') == 'add':
                definitions[identifier] = dict(record.get('keywords', {}))
    selected = dict()
    for (name, group), keywords in definitions.items():
        onboarding = _literal(keywords.get('onboarding'))
        user = _literal(keywords.get('user', 'False')) is True
        required = _literal(keywords.get('not_none', 'False')) is True
        raw_group = group == 'raw' or _literal(keywords.get('group')) == 'raw'
        key = '{0}.{1}'.format(group, name) if group else name
        base_value = base_values.get(key)
        declared_value = _literal(keywords.get('key'))
        candidate_values = (base_value, declared_value)
        identity = (name in identity_names or
                    any(isinstance(value, str) and value in identity_names
                        for value in candidate_values))
        explicit = onboarding not in (None, False, 'None')
        if groups is not None:
            actionable = group in groups
        elif raw_only:
            actionable = explicit or user or required or identity or raw_group
        else:
            actionable = explicit
        if onboarding is False and groups is None:
            actionable = False
        if not actionable:
            continue
        key = '{0}.{1}'.format(group, name) if group else name
        field = 'key' if raw_only else 'value'
        fallback = _literal(keywords.get(field, keywords.get('default')))
        value = base_values.get(key, fallback)
        dtype = _literal(keywords.get('dtype'))
        if value is not None and not _plain_type(value, dtype):
            dtype = type(value).__name__
        current = dict(
            name=key, display_name=name, group=group,
            line=next((record.get('line') for record in reversed(base_records)
                       if record.get('name') == name and
                       (raw_only or record.get('group') == group)), None),
            field=field, value=value,
            comment=_literal(keywords.get('comment', '')),
            description=_literal(keywords.get('description', '')),
            long_description=_literal(keywords.get('long_description',
                                                   keywords.get('description',
                                                                ''))),
            options=_literal(keywords.get('options', [])),
            dtype='str' if raw_only else dtype,
            dtypei=_literal(keywords.get('dtypei')),
            minimum=_literal(keywords.get('minimum')),
            maximum=_literal(keywords.get('maximum')),
            length=_literal(keywords.get('length')),
            onboarding=onboarding if explicit else False,
            required=required, confirmed=False, included=True)
        selected[key] = current
    return [selected[name] for name in sorted(selected)]


def _description_fragment(root: Path, instrument: str, kind: str,
                          name: str) -> str:
    """Read the same hand-written description source used by APERO RI.

    :param root: APERO checkout root.
    :param instrument: Base instrument name.
    :param kind: Description kind, such as recipes or sequences.
    :param name: Definition name without extension.
    :return: Markdown body, with front matter removed.
    """
    base = root / 'documentation' / 'descriptions'
    candidates = [base / instrument.lower() / kind / (name + '.md'),
                  base / 'default' / kind / (name + '.md')]
    for path in candidates:
        if not path.is_file():
            continue
        text = path.read_text(encoding='utf-8')
        if text.startswith('---'):
            parts = text.split('---', 2)
            if len(parts) == 3:
                text = parts[2]
        text = re.sub(r'^\s*<!--\s*include:[^>]+-->\s*$', '', text,
                      flags=re.MULTILINE)
        return text.strip()
    return ''


def _summary(long_description: str) -> str:
    """The one-line summary of a hand-written description.

    The first paragraph (usually a markdown heading), without heading marks.
    Placeholder pages (an "Undocumented" admonition) have no summary.

    :param long_description: Markdown description body.
    :return: Plain summary text, or an empty string.
    """
    first = (long_description or '').strip().split('\n\n', 1)[0].strip()
    if first.startswith('!!!'):
        return ''
    return re.sub(r'^\s*#+\s*', '', first).strip()


def _recipe_rows(source: str, root: Path, instrument: str) -> list:
    """Inventory APERO recipe names and APERO RI descriptions.

    :param source: Base instrument recipe_definitions.py source.
    :param root: APERO checkout root.
    :param instrument: Base instrument name.
    :return: Stable recipe rows with short and long identifiers.
    """
    tree = ast.parse(source)
    bindings = _safe_bindings(source)
    recipes = dict()
    for statement in tree.body:
        if not isinstance(statement, ast.Assign) or len(statement.targets) != 1:
            continue
        target = statement.targets[0]
        if not isinstance(target, ast.Name) or not isinstance(
                statement.value, ast.Call):
            continue
        func = statement.value.func
        constructor = (func.id if isinstance(func, ast.Name) else
                       func.attr if isinstance(func, ast.Attribute) else '')
        if constructor == 'DrsRecipe':
            metadata = {entry.arg: _literal(ast.unparse(entry.value))
                        for entry in statement.value.keywords
                        if entry.arg == 'disabled'}
            recipes[target.id] = dict(variable=target.id,
                                      line=statement.lineno,
                                      input_dprtypes=[], **metadata)
    for statement in tree.body:
        if not isinstance(statement, ast.Assign) or len(statement.targets) != 1:
            continue
        target = statement.targets[0]
        if not isinstance(target, ast.Attribute) or not isinstance(
                target.value, ast.Name) or target.value.id not in recipes:
            continue
        row = recipes[target.value.id]
        value = statement.value
        if target.attr == 'description' and (isinstance(value, ast.Call) and
              isinstance(value.func, ast.Name) and
              value.func.id == 'textentry' and value.args and
              isinstance(value.args[0], ast.Constant)):
            row[target.attr] = str(drs_lang.textentry(value.args[0].value))
            row['description_key'] = value.args[0].value
        elif isinstance(value, (ast.Constant, ast.Name, ast.Call, ast.List)):
            try:
                row[target.attr] = _safe_value(value, bindings)
            except (TypeError, ValueError):
                pass
            else:
                # a later written description replaces the help text entry
                if target.attr == 'description':
                    row.pop('description_key', None)
        elif (target.attr == 'description' and isinstance(value, ast.Call) and
              isinstance(value.func, ast.Name) and value.func.id == 'textentry'
              and value.args and isinstance(value.args[0], ast.Constant)):
            row[target.attr] = str(drs_lang.textentry(value.args[0].value))
    output = []
    for statement in tree.body:
        if not isinstance(statement, ast.Expr) or not isinstance(
                statement.value, ast.Call):
            continue
        call = statement.value
        if not isinstance(call.func, ast.Attribute) or not isinstance(
                call.func.value, ast.Name):
            continue
        owner = call.func.value.id
        if owner not in recipes:
            continue
        for node in ast.walk(call):
            generic_files = ('raw_file', 'pp_file')
            if isinstance(node, ast.Attribute) and node.attr.startswith(
                ('raw_', 'pp_')) and node.attr not in generic_files:
                dprtype = node.attr.split('_', 1)[1].upper()
                if dprtype not in recipes[owner]['input_dprtypes']:
                    recipes[owner]['input_dprtypes'].append(dprtype)
    for row in recipes.values():
        if type(row.get('name')) is not str:
            continue
        shortname = row.get('shortname', row['variable'])
        long_description = row.get('long_description') or _description_fragment(
            root, instrument, 'recipes', Path(row['name']).stem)
        # a written description (e.g. edited during onboarding) wins; a
        #    help text entry needs the instrument tables (unresolved, it
        #    returns its own key), so the description page comes first
        description = row.get('description', '')
        if type(description) is not str:
            description = ''
        if 'description_key' in row or not description:
            text_entry = description
            description = _summary(long_description)
            if not description and text_entry != row.get('description_key'):
                description = text_entry
        output.append(dict(name=row['name'], variable=row['variable'],
                           shortname=shortname, description=description,
                           long_description=long_description,
                           disabled=row.get('disabled', False),
                           input_dprtypes=row['input_dprtypes'],
                           line=row.get('line'), confirmed=False,
                           included=not row.get('disabled', False)))
    return sorted(output, key=lambda item: item['name'])


def _sequence_rows(source: str, root: Path, instrument: str) -> list:
    """Inventory complete registered APERO sequences and their recipes.

    :param source: Base instrument recipe_definitions.py source.
    :param root: APERO checkout root.
    :param instrument: Base instrument name.
    :return: Sequence rows with ordered recipe shortnames.
    """
    tree = ast.parse(source)
    sequences = dict()
    recipes = dict()
    for statement in tree.body:
        if not isinstance(statement, ast.Assign) or len(statement.targets) != 1:
            continue
        target = statement.targets[0]
        if not isinstance(target, ast.Name) or not isinstance(
                statement.value, ast.Call):
            continue
        call = statement.value
        if isinstance(call.func, ast.Attribute):
            constructor = call.func.attr
        elif isinstance(call.func, ast.Name):
            constructor = call.func.id
        else:
            continue
        if constructor == 'DrsRunSequence' and call.args and isinstance(
                call.args[0], ast.Constant):
            metadata = {entry.arg: _literal(ast.unparse(entry.value))
                        for entry in call.keywords}
            sequences[target.id] = dict(variable=target.id,
                                        name=call.args[0].value,
                                        line=statement.lineno, recipes=[],
                                        **metadata)
        elif constructor == 'DrsRecipe':
            recipes[target.id] = target.id
    for statement in tree.body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target = statement.targets[0]
            if isinstance(target, ast.Attribute) and isinstance(
                    target.value, ast.Name) and target.value.id in sequences:
                metadata_fields = ('disabled', 'description',
                                   'long_description')
                if target.attr in metadata_fields:
                    sequences[target.value.id][target.attr] = _literal(
                        ast.unparse(statement.value))
            if isinstance(target, ast.Attribute) and isinstance(
                    target.value, ast.Name) and target.attr == 'shortname':
                recipes[target.value.id] = _literal(
                    ast.unparse(statement.value))
    for statement in tree.body:
        if not isinstance(statement, ast.Expr) or not isinstance(
                statement.value, ast.Call):
            continue
        call = statement.value
        if not isinstance(call.func, ast.Attribute):
            continue
        owner = call.func.value
        if (call.func.attr != 'add' or not isinstance(owner, ast.Name) or
                owner.id not in sequences or not call.args):
            continue
        recipe = ast.unparse(call.args[0])
        recipe = recipes.get(recipe, recipe)
        keyword_name = next((item.value for item in call.keywords
                             if item.arg == 'name'), None)
        if isinstance(keyword_name, ast.Constant):
            recipe = keyword_name.value
        sequences[owner.id]['recipes'].append(str(recipe))
    output = []
    for row in sequences.values():
        description = row.get('long_description') or _description_fragment(
            root, instrument, 'sequences', row['name'])
        row.update(description=_summary(row.get('description') or
                                         description),
                   long_description=description, confirmed=False,
                   included=not row.get('disabled', False))
        output.append(row)
    return sorted(output, key=lambda item: item['name'])


def _raw_file_rows(files: dict, source: str, reviewed_types: set,
                   keyword_values: Optional[dict] = None) -> list:
    """Build unresolved raw-file rows from base source definitions.

    :param files: File inventory for the base instrument.
    :param source: Base file_definitions.py source.
    :param reviewed_types: DPRTYPEs already identified in raw review.
    :param keyword_values: APERO keyword identifier to FITS card mapping.
    :return: Raw file definitions that still require onboarding review.
    """
    bindings = _safe_bindings(source)
    output = []
    for item in files.get('constructions', []):
        variable = str(item.get('variable') or '')
        if variable == 'raw_file' or not variable.startswith('raw_'):
            continue
        positional = item.get('positional', [])
        if not positional:
            continue
        name = _literal(positional[0])
        if not isinstance(name, str) or not name.startswith('RAW_'):
            continue
        fields = {row.get('name'): row.get('value')
                  for row in item.get('keywords', [])}
        hkeys_text = fields.get('hkeys', 'dict()')
        try:
            hkeys = _safe_value(ast.parse(hkeys_text, mode='eval').body,
                                bindings)
        except (SyntaxError, TypeError, ValueError):
            hkeys = {}
        dprtype = hkeys.get('KW_DPRTYPE', name[4:])
        if dprtype in reviewed_types:
            continue
        try:
            # parenthesised: implicit concatenation over several lines
            description = _safe_value(ast.parse(
                '(' + fields.get('description', "''") + ')',
                mode='eval').body, bindings)
        except (SyntaxError, TypeError, ValueError):
            description = _literal(fields.get('description', ''))
        output.append(dict(name=name, variable=variable, line=item.get('line'),
                           dprtype=dprtype, description=description,
                              hkeys=[dict(keyword=key,
                                    header_key=(keyword_values or {}).get(key),
                                    value=value)
                                  for key, value in hkeys.items()],
                           confirmed=False, included=True))
    return sorted(output, key=lambda item: item['name'])


def _literal_dict(expression: Any) -> dict:
    """Decode a direct ``dict(...)`` keyword expression safely.

    :param expression: Source expression from file inventory.
    :return: Literal keyword values, or an empty mapping.
    """
    if not isinstance(expression, str):
        return {}
    try:
        node = ast.parse(expression, mode='eval').body
    except SyntaxError:
        return {}
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
        return {}
    if node.func.id != 'dict':
        return {}
    output = {}
    for keyword in node.keywords:
        if keyword.arg is None:
            continue
        try:
            output[keyword.arg] = ast.literal_eval(keyword.value)
        except (SyntaxError, ValueError):
            output[keyword.arg] = ast.unparse(keyword.value)
    return output


def _core_constant_review(result: dict, manifest: dict) -> list:
    """Select constants explicitly marked for instrument onboarding.

    :param result: Persisted source discovery result.
    :param manifest: Validated onboarding manifest.
    :return: Bounded list of inherited core constants with evaluated values.
    """
    default_records = result.get('default_constants', [])
    base_records = result.get('constants', result.get('base_constants', []))
    values = result.get('evaluated_constants', {})
    rows = _registry_review(default_records, base_records, values, set())
    return sorted(rows, key=lambda item: (item.get('group') or '',
                                          item['name']))


def group_constant_review(result: dict, groups: set) -> list:
    """Every constant of the given groups with its base-instrument value.

    :param result: Persisted source discovery result.
    :param groups: Constant groups (e.g. {'CAL.LOC'}).
    :return: Review rows (as for the configuration review), sorted by
        group then name.
    """
    default_records = result.get('default_constants', [])
    base_records = result.get('constants', result.get('base_constants', []))
    values = result.get('evaluated_constants', {})
    rows = _registry_review(default_records, base_records, values, set(),
                            groups=set(groups))
    return sorted(rows, key=lambda item: (item.get('group') or '',
                                          item['name']))


def configuration_review(result: dict, manifest: dict) -> dict:
    """Create item-level review data from persisted source discovery.

    :param result: Persisted source discovery result.
    :param manifest: Validated onboarding manifest.
    :return: Plain JSON review groups for constants, keywords, files,
        recipes and sequences.
    """
    raw_decision = manifest.get('steps', {}).get('raw', {}).get('decision', {})
    identity_names = set(raw_decision.get('identity_cards', []))
    constants = _core_constant_review(result, manifest)
    keyword_values = result.get('evaluated_keywords', {})
    keywords = _registry_review(result.get('default_keywords', []),
                                result.get('keywords', result.get(
                                    'base_keywords', [])),
                                keyword_values, identity_names, raw_only=True)
    reviewed_types = set(raw_decision.get('dprtypes', []))
    files = result.get('raw_file_review', [])
    files = [dict(item) for item in files
             if item.get('dprtype') not in reviewed_types]
    recipes = [dict(item) for item in result.get('recipe_review', [])]
    defined = reviewed_types | {item.get('dprtype') for item in files}
    for recipe in recipes:
        recipe['missing_dprtypes'] = [name for name in recipe.get(
            'input_dprtypes', []) if name not in defined]
    sequences = [dict(item) for item in result.get('sequence_review', [])]
    return dict(constants=constants, keywords=keywords, files=files,
                recipes=recipes, sequences=sequences,
                missing_dprtypes=[])


def _plain_type(value: Any, dtype: Any) -> bool:
    """Return whether one review value matches its declared CDict type.

    :param value: Parsed JSON-compatible value.
    :param dtype: CDict dtype expression as a string.
    :return: Whether the value is valid for the declared type.
    """
    dtype = str(dtype or '').replace('<class ', '').replace('>', '')
    dtype = dtype.split("'")[-2] if "'" in dtype else dtype.split('.')[-1]
    if value is None:
        return True
    if dtype == 'int':
        return type(value) is int
    if dtype == 'float':
        return type(value) in (int, float)
    if dtype == 'str':
        return type(value) is str
    if dtype == 'bool':
        return type(value) is bool
    if dtype == 'list':
        return type(value) is list
    if dtype == 'dict':
        return type(value) is dict
    return True


def validate_review_items(review: dict, items: dict) -> dict:
    """Validate confirmed item edits against source-discovery metadata.

    :param review: Persisted source discovery review rows.
    :param items: User-supplied confirmed rows grouped by configuration type.
    :return: Normalized reviewed items.
    :raises ValueError: If any item is unknown, unconfirmed, or invalid.
    """
    normalized = dict()
    for group in ('constants', 'keywords', 'files', 'recipes', 'sequences'):
        expected = {row['name']: row for row in review.get(group, [])}
        supplied = items.get(group)
        if type(supplied) is not list or len(supplied) != len(expected):
            raise ValueError('Configuration item review is incomplete')
        if len({item.get('name') for item in supplied
                if type(item) is dict}) != len(expected):
            raise ValueError('Configuration items must have unique names')
        rows = []
        for item in supplied:
            if type(item) is not dict or (item.get('confirmed') is not True
                                         and item.get('included') is not False):
                raise ValueError('Every configuration item must be confirmed')
            source = expected.get(item.get('name'))
            if source is None:
                raise ValueError('Unknown configuration item')
            row = dict(source)
            allowed = ['value', 'confirmed', 'included', 'hkeys', 'disabled']
            if group in ('recipes', 'sequences'):
                allowed.extend(['shortname', 'description', 'recipes'])
            elif group == 'constants':
                allowed.extend(['description', 'dtype', 'dtypei', 'minimum',
                                'maximum', 'length', 'options'])
            elif group == 'keywords':
                allowed.extend(['description', 'comment'])
            elif group == 'files':
                allowed.append('description')
            row.update({key: item[key] for key in allowed if key in item})
            for field in ('description', 'comment', 'shortname'):
                if field in item and type(item[field]) is not str:
                    raise ValueError('Definition text must be a string')
            if group == 'recipes':
                row['original_shortname'] = source.get('shortname')
            if item.get('included') is False:
                rows.append(row)
                continue
            if group == 'files':
                hkeys = row.get('hkeys')
                if type(hkeys) is not list or any(
                        type(entry) is not dict or
                        not str(entry.get('keyword', '')).startswith('KW_') or
                        not re.fullmatch(r'[A-Z0-9 _-]{1,80}',
                            str(entry.get('header_key', '')).upper()) or
                        type(entry.get('value')) not in (str, list)
                        for entry in hkeys):
                    raise ValueError(
                        'File rules need an APERO key, FITS card and '
                        'accepted value')
            if group in ('constants', 'keywords'):
                value = row.get('value')
                dtype = row.get('dtype') if group == 'constants' else 'str'
                if dtype not in (None, 'str', 'int', 'float', 'bool', 'list',
                                 'dict', 'path'):
                    raise ValueError('Choose a supported parameter type')
                if not _plain_type(value, dtype):
                    raise ValueError('Invalid {0} value type'.format(
                        item.get('name')))
                dtypei = row.get('dtypei')
                if dtypei == '':
                    dtypei = None
                    row['dtypei'] = None
                if dtypei not in (None, '', 'str', 'int', 'float', 'bool',
                                  'list', 'dict'):
                    raise ValueError('Choose a supported element type')
                if type(value) is list and dtypei and any(
                        not _plain_type(entry, dtypei) for entry in value):
                    raise ValueError('Invalid {0} value element'.format(
                        item.get('name')))
                if type(value) is dict and dtypei and any(
                        not _plain_type(entry, dtypei)
                        for entry in value.values()):
                    raise ValueError('Invalid {0} value element'.format(
                        item.get('name')))
                length = row.get('length')
                if length is not None and (type(length) is not int or
                                           length < 0):
                    raise ValueError('Length must be a nonnegative integer')
                if length is not None and type(value) in (list, dict):
                    if len(value) != length:
                        raise ValueError('Invalid configuration value length')
                options = row.get('options')
                if options is not None and type(options) is not list:
                    raise ValueError('Options must be a list or None')
                if options and value not in options:
                    raise ValueError('Invalid configuration option')
                for bound in ('minimum', 'maximum'):
                    bound_value = row.get(bound)
                    if bound_value is not None and type(bound_value) not in (
                            int, float):
                        raise ValueError('Bounds must be numbers or None')
                numbers = (value if type(value) is list else
                           list(value.values()) if type(value) is dict else
                           [value])
                for entry in numbers:
                    if (row.get('minimum') is not None and
                            type(entry) in (int, float) and
                            entry < row['minimum']):
                        raise ValueError('Configuration value below minimum')
                    if (row.get('maximum') is not None and
                            type(entry) in (int, float) and
                            entry > row['maximum']):
                        raise ValueError('Configuration value above maximum')
                metadata = ('description', 'dtype', 'dtypei', 'minimum',
                            'maximum', 'length', 'options', 'comment')
                row['metadata_changes'] = [key for key in metadata
                                           if key in item and
                                           row.get(key) != source.get(key)]
            rows.append(row)
        normalized[group] = rows
    return normalized


def is_current(result: Any) -> bool:
    """Return whether a persisted discovery uses the current review schema.

    :param result: Persisted discovery payload from an onboarding workspace.
    :return: Whether all metadata required by Configuration is available.
    """
    required = {
        'default_constants', 'base_constants', 'default_keywords',
        'base_keywords', 'evaluated_constants', 'evaluated_keywords',
        'recipe_review', 'sequence_review', 'raw_file_review'
    }
    return (type(result) is dict and result.get('schema_version') == 2
            and required <= set(result))


def discover(path: workspace.PathValue,
             protected_roots: List[workspace.PathValue],
             checkout: str) -> dict:
    """Inventory base and isolated instrument sources without importing them.

    The discovery is deliberately syntax-only. Dynamic values, unresolved file
    associations and instrument requirements remain explicit in the returned
    inventory instead of being evaluated or guessed.

    :param path: Existing isolated onboarding workspace.
    :param protected_roots: Roots protecting workspace operations.
    :param checkout: APERO source checkout or installed source tree.
    :return: Plain JSON source inventory and difference records.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    root = Path(checkout).resolve(strict=True)
    apero = root / 'apero-drs' / 'apero'
    if not apero.is_dir():
        raise ValueError('APERO source checkout is unavailable')

    base = manifest['base_instrument'].lower()
    base_dir = apero / 'instruments' / base
    scaffold = manifest['outputs'].get('scaffold')
    if type(scaffold) is not dict or type(scaffold.get('directory')) is not str:
        raise ValueError('Instrument scaffold must be created first')
    isolated_dir = Path(scaffold['directory']).resolve(strict=True)
    workspace_dir = Path(path).resolve(strict=True)
    if workspace_dir not in isolated_dir.parents:
        raise ValueError('Scaffold is outside the onboarding workspace')

    default_dir = apero / 'instruments' / 'default'
    default_constants = _source(default_dir / 'constants.py')
    default_keywords = _source(default_dir / 'keywords.py')
    base_constants = _source(base_dir / 'constants.py')
    base_keywords = _source(base_dir / 'keywords.py')
    isolated_constants = _source(isolated_dir / 'constants.py')
    isolated_keywords = _source(isolated_dir / 'keywords.py')

    base_recipes = apero / 'recipes' / base
    recipe_files = []
    if base_recipes.is_dir():
        for recipe in sorted(base_recipes.glob('*.py')):
            if recipe.name.startswith('__') or recipe.is_symlink():
                continue
            recipe_files.append(dict(name=recipe.stem, path=str(recipe)))

    recipe_definition_source = _source(base_dir / 'recipe_definitions.py')
    isolated_sequence_source = _source(isolated_dir / 'recipe_definitions.py')
    file_definition_source = _source(base_dir / 'file_definitions.py')
    isolated_file_source = _source(isolated_dir / 'file_definitions.py')

    base_file_inventory = file_inventory.inventory_files(
        file_definition_source)
    recipe_review = _recipe_rows(isolated_sequence_source, root,
                                 manifest['base_instrument'])
    sequence_review = _sequence_rows(isolated_sequence_source, root,
                                     manifest['base_instrument'])
    reviewed_types = set(manifest.get('steps', {}).get('raw', {}).get(
        'decision', {}).get('dprtypes', []))
    isolated_file_inventory = file_inventory.inventory_files(
        isolated_file_source)
    evaluated_keywords = _resolved_registry_values(isolated_keywords, 'KDict')
    raw_file_review = _raw_file_rows(isolated_file_inventory,
                                     isolated_file_source, reviewed_types,
                                     evaluated_keywords)
    result = dict(schema_version=2,
                  base_instrument=manifest['base_instrument'],
                  instrument=manifest['instrument'],
                  scaffold=dict(directory=str(isolated_dir),
                                files=sorted(item.name
                                             for item in isolated_dir.iterdir()
                                             if item.is_file())),
                  recipes=recipe_files,
                  recipe_review=recipe_review,
                  sequence_review=sequence_review,
                  raw_file_review=raw_file_review,
                  default_constants=inventory.inventory_registries(
                      default_constants, 'CDict'),
                  default_keywords=inventory.inventory_registries(
                      default_keywords, 'KDict'),
                  base_constants=inventory.inventory_registries(base_constants,
                                                                'CDict'),
                  base_keywords=inventory.inventory_registries(base_keywords,
                                                               'KDict'),
                  evaluated_constants=_resolved_registry_values(
                      isolated_constants, 'CDict'),
                  evaluated_keywords=evaluated_keywords,
                  sequences=inventory.inventory_sequences(
                      isolated_sequence_source),
                  base_sequences=inventory.inventory_sequences(
                      recipe_definition_source),
                  files=file_inventory.inventory_files(isolated_file_source),
                  base_files=base_file_inventory,
                  constants=inventory.inventory_registries(isolated_constants,
                                                           'CDict'),
                  keywords=inventory.inventory_registries(isolated_keywords,
                                                          'KDict'),
                  comparison=comparison.compare_registries(
                      default_constants, default_keywords,
                      [(manifest['instrument'], isolated_constants,
                        isolated_keywords),
                       (manifest['base_instrument'], base_constants,
                        base_keywords)]))
    return result


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
