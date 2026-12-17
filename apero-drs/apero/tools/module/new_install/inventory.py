#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Extract ordered calibration sequence occurrences without executing source."""

import ast
import bisect
import io
import tokenize
from typing import Any, Dict, List, Optional, Set, Union

from apero import __authors__, __date__, __version__

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.inventory'
SEQUENCES = ('ref_seq', 'calib_seq')

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def inventory_sequences(source: str) -> dict:
    """Inventory literal module-level sequence additions in source order.

    :param source: Python source text, not a filename.
    :return: A dict keyed by ``ref_seq`` and ``calib_seq``. Each value is an
        ordered list of occurrences with ``sequence``, zero-based ``ordinal``,
        ``recipe`` source expression, one-based ``line``, ``positional`` list
        (including the recipe), ``keywords`` dict of argument expressions,
        ``phase`` and ``onboarding`` (both None when absent). Expressions
        retain their original text; onboarding metadata must be literal and
        contain a supported phase, a boolean optional flag, and optionally
        a list of prerequisite names. Missing prerequisites remain unknown.
        Recipe expressions must be bare names or string literals. Calls must
        be direct, unconditional module-level additions. Nested calls are
        restricted to keyword-only ``dict(...)`` expressions. The conventional
        module-level ``sequences`` list may register the sequence objects, but
        must not be accessed again in the source.
    :raises SyntaxError: If the input is not valid Python.
    :raises ValueError: If a declaration is missing or the source uses an
        unsupported dynamic, indirect, or conditional construct.
    """
    tree = ast.parse(source)
    inventory: Dict[str, List[dict]] = {name: [] for name in SEQUENCES}
    declared = set()
    accepted_calls = set()
    accepted_targets = set()

    # Only unconditional module-level declarations and additions have a
    # meaningful static order; nested calls are checked separately below.
    for statement in tree.body:
        if isinstance(statement, ast.Assign):
            targets = [target.id for target in statement.targets
                       if isinstance(target, ast.Name)]
            for name in SEQUENCES:
                if name not in targets:
                    continue
                value = statement.value
                valid = isinstance(value, ast.Call)
                valid = valid and isinstance(value.func, ast.Attribute)
                valid = valid and value.func.attr == 'DrsRunSequence'
                valid = valid and len(statement.targets) == 1
                valid = valid and bool(value.args)
                if not valid or name in declared:
                    raise ValueError(f'Unsupported declaration of {name}')
                identifier = value.args[0]
                if not isinstance(identifier, ast.Constant):
                    raise ValueError(f'Nonliteral sequence name: {name}')
                if identifier.value != name:
                    raise ValueError(f'Mismatched sequence name: {name}')
                for argument in value.args:
                    _check_expression(argument)
                for keyword in value.keywords:
                    if keyword.arg is None:
                        raise ValueError(f'Unsupported declaration of {name}')
                    _check_expression(keyword.value)
                declared.add(name)
                accepted_targets.add(id(statement.targets[0]))
        if not isinstance(statement, ast.Expr):
            continue
        call = statement.value
        if not isinstance(call, ast.Call):
            continue
        if not isinstance(call.func, ast.Attribute):
            continue
        owner = call.func.value
        if not isinstance(owner, ast.Name) or owner.id not in SEQUENCES:
            continue
        name = owner.id
        if name not in declared or call.func.attr != 'add':
            raise ValueError(f'Unsupported sequence call at line {call.lineno}')
        inventory[name].append(_occurrence(source, name, call,
                                           len(inventory[name])))
        accepted_calls.add(id(call))

    # Reject calls hidden in a branch, loop, function, or another expression.
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Attribute):
            owner = node.func.value
            if isinstance(owner, ast.Name) and owner.id in SEQUENCES:
                if id(node) not in accepted_calls:
                    raise ValueError(f'Unsupported sequence call at line '
                                     f'{node.lineno}')
    if declared != set(SEQUENCES):
        raise ValueError('Both ref_seq and calib_seq must be declared')
    _check_references(tree, accepted_targets, accepted_calls)
    return inventory


def inventory_registries(source: str, legacy_kind: str = '') -> list:
    """Inventory explicit registry declarations and legacy object overrides.

    :param source: Python source text; it is parsed but never executed.
    :param legacy_kind: Select ``CDict`` or ``KDict`` for legacy self-copy
        objects, or an empty string to accept only named registry operations.
    :return: Source-ordered, JSON-compatible records. Each contains ``kind``,
        ``operation``, ``name``, ``line``, ``positional``, ``keywords``,
        ``group``, ``group_expression``, ``classification`` and ``origin``.
        Legacy copy operations include ``copy_source``; subsequent overrides
        contain the latest ``copy`` record if one exists. Uncopied uppercase
        legacy object overrides are recorded without a copy. Attribute
        assignments have their attribute as a keyword. Repeated copies remain
        separate operations. A duplicate definition includes ``shadows_line``
        identifying the previous definition replaced by the registry.
        A literal group or preceding literal ``cgroup`` assignment is
        resolved; other group expressions are retained but unknown.
    :raises SyntaxError: If the input is not valid Python.
    :raises ValueError: If a relevant operation cannot be inventoried safely.
    """
    if legacy_kind not in ('', 'CDict', 'KDict'):
        raise ValueError('legacy_kind must be CDict, KDict, or empty')
    tree = ast.parse(source)
    records = []
    source_info = _registry_source(source)
    accepted = set()
    accepted_attributes = set()
    copies = dict()
    definitions = set()
    definition_lines = dict()
    group = None
    legacy_names = set()
    if legacy_kind:
        for node in ast.walk(tree):
            if not isinstance(node, ast.Attribute):
                continue
            owner = node.value
            if not isinstance(owner, ast.Name) or not owner.id.isupper():
                continue
            mutation = isinstance(node.ctx, (ast.Store, ast.Del))
            if mutation or node.attr in ('set', 'add', 'copy'):
                legacy_names.add(owner.id)

    # A complete reference audit below rejects hidden mutations and aliases.
    for statement in tree.body:
        if isinstance(statement, ast.Assign):
            if len(statement.targets) == 1:
                target = statement.targets[0]
                if isinstance(target, ast.Name) and target.id == 'cgroup':
                    value = statement.value
                    if isinstance(value, ast.Constant):
                        if isinstance(value.value, str):
                            group = value.value
                        else:
                            group = None
                    else:
                        group = None
                    accepted.add(id(target))
                if isinstance(target, ast.Name):
                    if target.id in ('CDict', 'KDict'):
                        if target.id in definitions:
                            raise ValueError('Duplicate registry declaration')
                        value = statement.value
                        if not isinstance(value, ast.Call):
                            raise ValueError('Unsupported registry declaration')
                        func = value.func
                        constructor = ('ConstantsDict' if target.id == 'CDict'
                                       else 'KeywordDict')
                        is_constructor = False
                        is_copy = False
                        if isinstance(func, ast.Attribute):
                            is_constructor = func.attr == constructor
                            registry = func.value
                            if isinstance(registry, ast.Attribute):
                                is_copy = (func.attr == 'copy'
                                           and registry.attr == target.id)
                            if is_copy:
                                accepted_attributes.add(id(registry))
                        if not is_constructor and not is_copy:
                            raise ValueError('Unsupported registry declaration')
                        _registry_arguments(source_info, value)
                        definitions.add(target.id)
                        accepted.add(id(target))
                if isinstance(target, ast.Attribute):
                    owner = target.value
                    value = statement.value
                    is_title = (isinstance(owner, ast.Name)
                                and owner.id in ('CDict', 'KDict')
                                and target.attr == 'title')
                    if is_title and isinstance(owner, ast.Name):
                        if not isinstance(value, ast.Call):
                            continue
                        func = value.func
                        if isinstance(func, ast.Attribute):
                            title_owner = func.value
                            if isinstance(title_owner, ast.Name):
                                valid = (func.attr == 'yaml_title'
                                         and title_owner.id == owner.id)
                                if valid:
                                    _registry_arguments(source_info, value)
                                    accepted.update((id(owner),
                                                     id(title_owner)))
                if legacy_kind and isinstance(target, ast.Name):
                    value = statement.value
                    if isinstance(value, ast.Call):
                        func = value.func
                        if isinstance(func, ast.Attribute):
                            owner = func.value
                            is_copy = (isinstance(owner, ast.Name)
                                       and owner.id.isupper()
                                       and target.id.isupper())
                            if is_copy and isinstance(owner, ast.Name):
                                if func.attr != 'copy':
                                    continue
                                copy_args = _registry_arguments(source_info,
                                                                value)
                                record_args = [legacy_kind, 'copy', target.id,
                                               value.lineno,
                                               copy_args['positional'],
                                               copy_args['keywords'], group]
                                copy_record = _registry_record(*record_args)
                                copy_record['copy_source'] = owner.id
                                copies[target.id] = copy_record
                                records.append(copy_record)
                                accepted.update((id(target), id(owner)))
                if legacy_kind and isinstance(target, ast.Attribute):
                    owner = target.value
                    if isinstance(owner, ast.Name) and owner.id in legacy_names:
                        expression = _registry_expression(source_info,
                                                          statement.value,
                                                          statement)
                        keywords = {target.attr: expression}
                        record = _registry_record(legacy_kind, 'set', owner.id,
                                                  statement.lineno, [],
                                                  keywords, group)
                        if owner.id in copies:
                            record['copy'] = copies[owner.id]
                        records.append(record)
                        accepted.add(id(owner))
        if not isinstance(statement, ast.Expr):
            continue
        call = statement.value
        if not isinstance(call, ast.Call):
            continue
        if not isinstance(call.func, ast.Attribute):
            continue
        owner = call.func.value
        if not isinstance(owner, ast.Name):
            continue
        kind = owner.id if owner.id in ('CDict', 'KDict') else legacy_kind
        is_registry = owner.id in ('CDict', 'KDict')
        is_legacy = owner.id in legacy_names and bool(legacy_kind)
        if not is_registry and not is_legacy:
            continue
        operation = call.func.attr
        if owner.id == 'CDict' and operation == 'add_group':
            _registry_arguments(source_info, call)
            accepted.add(id(owner))
            continue
        if operation not in ('add', 'set'):
            raise ValueError(f'Unsupported registry call at line {call.lineno}')
        call_args = _registry_arguments(source_info, call)
        positional = call_args['positional']
        keywords = call_args['keywords']
        if is_legacy:
            if operation != 'set':
                raise ValueError(f'Unsupported legacy call at line '
                                 f'{call.lineno}')
            name = owner.id
        else:
            names = [keyword.value for keyword in call.keywords
                     if keyword.arg == 'name']
            if call.args and names:
                raise ValueError(f'Duplicate registry name at line '
                                 f'{call.lineno}')
            name_node = call.args[0] if call.args else None
            if names:
                name_node = names[0]
            if not isinstance(name_node, ast.Constant):
                raise ValueError(f'Nonliteral registry name at line '
                                 f'{call.lineno}')
            name = name_node.value
            if not isinstance(name, str):
                raise ValueError(f'Nonliteral registry name at line '
                                 f'{call.lineno}')
        record_args = [kind, operation, name, call.lineno, positional,
                       keywords, group]
        record = _registry_record(*record_args)
        if operation == 'add':
            # CDict storage is GROUP.NAME; the same leaf name in a different
            # group is a distinct constant. KDict storage uses the name alone.
            expression = record['group_expression']
            known_group = expression in (None, 'None') or record['group']
            if kind == 'KDict' or known_group:
                definition = (kind, name, record['group'] if kind == 'CDict'
                              else None)
                if definition in definition_lines:
                    record['shadows_line'] = definition_lines[definition]
                definition_lines[definition] = call.lineno
        if owner.id in copies:
            record['copy'] = copies[owner.id]
        records.append(record)
        accepted.add(id(owner))

    # Any other registry or tracked legacy object reference could hide work.
    tracked = legacy_names | set(copies) | {'CDict', 'KDict'}
    for node in ast.walk(tree):
        if isinstance(node, ast.alias) and node.name in ('CDict', 'KDict'):
            raise ValueError('Imported registry aliases are unsupported')
        if isinstance(node, ast.Attribute):
            if node.attr in ('CDict', 'KDict'):
                if id(node) not in accepted_attributes:
                    raise ValueError(f'Unsupported registry alias at line '
                                     f'{node.lineno}')
        if isinstance(node, ast.Name) and node.id in tracked:
            if id(node) not in accepted:
                raise ValueError(f'Unsupported registry reference at line '
                                 f'{node.lineno}')
        if isinstance(node, ast.Name) and node.id == 'cgroup':
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                if id(node) not in accepted:
                    raise ValueError(f'Unsupported cgroup mutation at line '
                                     f'{node.lineno}')
    return records


def _registry_source(source: str) -> dict:
    """Index source tokens and matching brackets for exact expression spans.

    :param source: Original Python source text.
    :return: UTF-8 source, line offsets, token boundaries, and bracket pairs.
    """
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line.encode('utf-8')))
    starts = []
    ends = []
    pairs = dict()
    stack = []
    ignored = (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
               tokenize.DEDENT, tokenize.COMMENT, tokenize.ENDMARKER)
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type in ignored:
            continue
        start_line, start_column = token.start
        end_line, end_column = token.end
        start = offsets[start_line - 1]
        start += len(lines[start_line - 1][:start_column].encode('utf-8'))
        end = offsets[end_line - 1]
        end += len(lines[end_line - 1][:end_column].encode('utf-8'))
        starts.append(start)
        ends.append(end)
        if token.type == tokenize.OP and token.string in ('(', '[', '{'):
            stack.append(start)
        if token.type == tokenize.OP and token.string in (')', ']', '}'):
            pairs[stack.pop()] = end
    return dict(data=source.encode('utf-8'), offsets=offsets, starts=starts,
                ends=ends, pairs=pairs)


def _registry_expression(source_info: dict, node: ast.expr,
                         container: Union[ast.Call, ast.Assign]) -> str:
    """Capture an expression including surrounding grouping parentheses.

    :param source_info: Token index produced from the original source.
    :param node: Expression node to capture.
    :param container: Enclosing call or assignment, excluding its delimiters.
    :return: Exact UTF-8 source expression, including grouping and comments.
    """
    offsets = source_info['offsets']
    assert node.end_lineno is not None and node.end_col_offset is not None
    assert container.end_lineno is not None
    assert container.end_col_offset is not None
    start = offsets[node.lineno - 1] + node.col_offset
    end = offsets[node.end_lineno - 1] + node.end_col_offset
    if isinstance(container, ast.Call):
        assert container.func.end_lineno is not None
        assert container.func.end_col_offset is not None
        lower = offsets[container.func.end_lineno - 1]
        lower += container.func.end_col_offset
        upper = offsets[container.end_lineno - 1] + container.end_col_offset - 1
    else:
        lower = offsets[container.lineno - 1] + container.col_offset
        upper = offsets[container.end_lineno - 1] + container.end_col_offset
    starts = source_info['starts']
    ends = source_info['ends']
    while True:
        before = bisect.bisect_right(ends, start) - 1
        after = bisect.bisect_left(starts, end)
        if before < 0 or after >= len(starts):
            break
        opening = starts[before]
        closing = ends[after]
        if opening <= lower or closing > upper:
            break
        if source_info['data'][opening:opening + 1] != b'(':
            break
        if source_info['pairs'].get(opening) != closing:
            break
        start, end = opening, closing
    return source_info['data'][start:end].decode('utf-8')


def _registry_arguments(source_info: dict, call: ast.Call) -> dict:
    """Capture call arguments without interpreting their expressions.

    :param source_info: Token index produced from the original source.
    :param call: Call whose explicit arguments are to be captured.
    :return: Positional and keyword expression strings.
    :raises ValueError: If argument expansion obscures the call contents.
    """
    positional = []
    keywords = dict()
    for argument in call.args:
        if isinstance(argument, ast.Starred):
            raise ValueError(f'Starred argument at line {call.lineno}')
        expression = _registry_expression(source_info, argument, call)
        positional.append(expression)
    for keyword in call.keywords:
        if keyword.arg is None or keyword.arg in keywords:
            raise ValueError(f'Unsupported keyword at line {call.lineno}')
        expression = _registry_expression(source_info, keyword.value, call)
        keywords[keyword.arg] = expression
    return dict(positional=positional, keywords=keywords)


def _registry_record(kind: str, operation: str, name: str, line: int,
                     positional: list, keywords: dict,
                     group: Optional[str]) -> dict:
    """Build a record without interpreting values or classifying requirements.

    :param kind: Registry kind, ``CDict`` or ``KDict``.
    :param operation: Explicit ``add``, ``set``, or legacy ``copy``.
    :param name: Literal registry name or explicitly copied legacy name.
    :param line: One-based operation line number.
    :param positional: Original positional argument expressions.
    :param keywords: Original keyword argument expressions.
    :param group: Most recent literal cgroup value, or None.
    :return: JSON-compatible operation record.
    """
    group_expression = keywords.get('group')
    resolved_group = None
    if group_expression is not None:
        try:
            group_node = ast.parse(group_expression, mode='eval').body
        except SyntaxError:
            group_node = None
        if isinstance(group_node, ast.Name) and group_node.id == 'cgroup':
            resolved_group = group
        elif isinstance(group_node, ast.Constant):
            if isinstance(group_node.value, str):
                resolved_group = group_node.value
    record: Dict[str, Any] = dict(kind=kind, operation=operation, name=name,
                                  line=line)
    record['positional'] = positional
    record['keywords'] = keywords
    record['group'] = resolved_group
    record['group_expression'] = group_expression
    record['classification'] = None
    record['origin'] = None
    return record


def _check_references(tree: ast.Module, targets: Set[int],
                      calls: Set[int]) -> None:
    """Reject references that could hide mutations behind aliases or branches.

    :param tree: Parsed source module.
    :param targets: Ids of accepted declaration targets.
    :param calls: Ids of accepted direct sequence calls.
    :return: None.
    :raises ValueError: If a sequence reference is not explicitly supported.
    """
    parents = {id(child): node for node in ast.walk(tree)
               for child in ast.iter_child_nodes(node)}
    top_level = {id(statement) for statement in tree.body}
    registry_targets = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Name) or node.id not in SEQUENCES:
            continue
        if id(node) in targets:
            continue
        parent = parents[id(node)]
        grandparent = parents.get(id(parent))
        if isinstance(parent, ast.Attribute) and parent.value is node:
            if isinstance(grandparent, ast.Call):
                if grandparent.func is parent and id(grandparent) in calls:
                    continue
            metadata = parent.attr in ('schematic', 'description_file',
                                       'disabled', 'description',
                                       'long_description')
            if metadata and isinstance(parent.ctx, ast.Store):
                if isinstance(grandparent, ast.Assign):
                    if id(grandparent) in top_level:
                        continue
        if isinstance(parent, ast.List) and isinstance(grandparent, ast.Assign):
            assignment = grandparent
            direct = assignment.value is parent and id(assignment) in top_level
            if direct and len(assignment.targets) == 1:
                target = assignment.targets[0]
                if isinstance(target, ast.Name) and target.id == 'sequences':
                    registry_targets.add(id(target))
                    continue
        raise ValueError(f'Unsupported sequence reference at line '
                 f'{node.lineno}')
    if len(registry_targets) > 1:
        raise ValueError('Multiple sequence registries are unsupported')
    if registry_targets:
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == 'sequences':
                if id(node) not in registry_targets:
                    raise ValueError(f'Sequence registry access at line '
                                     f'{node.lineno}')


def _occurrence(source: str, sequence: str, call: ast.Call,
                ordinal: int) -> dict:
    """Build one occurrence, rejecting expressions that obscure its contents.

    :param source: Original Python source text.
    :param sequence: Owning sequence variable.
    :param call: Direct ``add`` call node.
    :param ordinal: Zero-based position in the owning sequence.
    :return: Source-preserving occurrence record.
    :raises ValueError: If the call contains an unsupported expression.
    """
    if not call.args or isinstance(call.args[0], ast.Starred):
        raise ValueError(f'Missing positional recipe at line {call.lineno}')
    recipe = call.args[0]
    is_string = isinstance(recipe, ast.Constant) and isinstance(recipe.value,
                                                                 str)
    if not isinstance(recipe, ast.Name) and not is_string:
        raise ValueError(f'Unsupported recipe expression at line {call.lineno}')
    positional = []
    keywords = dict()
    onboarding = None
    for argument in call.args:
        _check_expression(argument)
        positional.append(ast.get_source_segment(source, argument))
    for keyword in call.keywords:
        if keyword.arg is None or keyword.arg in keywords:
            raise ValueError(f'Unsupported keyword at line {call.lineno}')
        _check_expression(keyword.value)
        keywords[keyword.arg] = ast.get_source_segment(source, keyword.value)
        if keyword.arg == 'onboarding':
            onboarding = _onboarding_metadata(keyword.value)
    occurrence = dict()
    occurrence['sequence'] = sequence
    occurrence['ordinal'] = ordinal
    occurrence['recipe'] = ast.get_source_segment(source, recipe)
    occurrence['line'] = call.lineno
    occurrence['positional'] = positional
    occurrence['keywords'] = keywords
    occurrence['phase'] = None if onboarding is None else onboarding['phase']
    occurrence['onboarding'] = onboarding
    return occurrence


def _onboarding_metadata(expression: ast.AST) -> Optional[dict]:
    """Parse and validate explicit onboarding metadata without executing it.

    :param expression: None, a literal dict, or a keyword-only ``dict`` call.
    :return: Independent metadata, or None for an unclassified occurrence.
    :raises ValueError: If metadata is dynamic or unsupported.
    """
    if isinstance(expression, ast.Constant) and expression.value is None:
        return None
    if isinstance(expression, ast.Dict):
        pairs = list(zip(expression.keys, expression.values))
    elif isinstance(expression, ast.Call):
        if not isinstance(expression.func, ast.Name):
            raise ValueError('Unsupported onboarding metadata')
        if expression.func.id != 'dict' or expression.args:
            raise ValueError('Unsupported onboarding metadata')
        pairs = [(ast.Constant(value=keyword.arg), keyword.value)
                 for keyword in expression.keywords]
    else:
        raise ValueError('Unsupported onboarding metadata')
    metadata = dict()
    for key_node, value_node in pairs:
        if key_node is None:
            raise ValueError('Unsupported onboarding metadata expansion')
        try:
            key = ast.literal_eval(key_node)
            value = ast.literal_eval(value_node)
        except (ValueError, TypeError, SyntaxError):
            raise ValueError('Nonliteral onboarding metadata') from None
        if not isinstance(key, str) or key in metadata:
            raise ValueError('Invalid onboarding metadata field')
        metadata[key] = value
    # Prerequisites are optional, but omission must not imply an empty list.
    fields = set(metadata)
    if not {'phase', 'optional'} <= fields:
        raise ValueError('Unsupported onboarding metadata fields')
    if fields - {'phase', 'optional', 'prerequisites'}:
        raise ValueError('Unsupported onboarding metadata fields')
    if metadata['phase'] not in ('pre_wave', 'post_wave', 'excluded'):
        raise ValueError('Unsupported onboarding phase')
    if not isinstance(metadata['optional'], bool):
        raise ValueError('Onboarding optional must be boolean')
    if 'prerequisites' in metadata:
        prerequisites = metadata['prerequisites']
        if not isinstance(prerequisites, list):
            raise ValueError('Onboarding prerequisites must be a list')
        # Reject malformed and duplicate names before recording the list.
        seen = set()
        for prerequisite in prerequisites:
            if not isinstance(prerequisite, str) or not prerequisite:
                raise ValueError('Invalid onboarding prerequisite')
            if prerequisite in seen:
                raise ValueError('Duplicate onboarding prerequisite')
            seen.add(prerequisite)
    return metadata


def _check_expression(expression: ast.AST) -> None:
    """Reject expansions and nested calls except explicit ``dict`` literals.

    :param expression: Argument expression to validate without evaluating it.
    :return: None.
    :raises ValueError: If the expression contains an unsupported construct.
    """
    for node in ast.walk(expression):
        if isinstance(node, ast.Starred):
            raise ValueError(f'Starred argument at line {node.lineno}')
        if isinstance(node, ast.Dict) and None in node.keys:
            raise ValueError(f'Dict expansion at line {node.lineno}')
        if isinstance(node, ast.Call):
            is_dict = isinstance(node.func, ast.Name) and node.func.id == 'dict'
            has_expansion = any(key.arg is None for key in node.keywords)
            if not is_dict or node.args or has_expansion:
                raise ValueError(f'Dynamic call at line {node.lineno}')

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================