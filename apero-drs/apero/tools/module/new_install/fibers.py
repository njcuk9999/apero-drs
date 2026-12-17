#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Inventory fiber declarations and methods without executing their source."""

import ast
import json
from typing import Any, Optional, Union

from apero import __authors__, __date__, __version__

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.fibers'
FIBER_ROLES = ('sci', 'ref', 'cal')
KEY_METHODS = ('FIBER_KINDS', 'FIBER_DPRTYPE', 'FIBER_LOCALISATION')

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def audit_fibers(recipe_source: str, instrument_source: str,
                 recipe_path: str, instrument_path: str) -> dict:
    """Inventory and compare explicit fiber declarations in supplied sources.

    :param recipe_source: Recipe definition source text, never executed.
    :param instrument_source: Instrument or pseudo-constant source text.
    :param recipe_path: Caller-supplied recipe source identifier for references.
    :param instrument_path: Caller-supplied method source identifier.
    :return: JSON-compatible assignments, methods, and structured issues.
        Comparisons use only unambiguous literal string and list declarations;
        method bodies are evidence for inspection, not evaluated conclusions.
    :raises SyntaxError: If either supplied source is invalid Python.
    """
    recipe_tree = ast.parse(recipe_source, filename=recipe_path)
    instrument_tree = ast.parse(instrument_source, filename=instrument_path)
    assignments = []
    methods = []
    issues = []

    # Keep every direct declaration, including repeated and dynamic values.
    for statement in recipe_tree.body:
        if isinstance(statement, ast.Assign):
            targets = statement.targets
            value = statement.value
        elif isinstance(statement, ast.AnnAssign):
            targets = [statement.target]
            value = statement.value
        else:
            continue
        for target in targets:
            if not isinstance(target, ast.Name):
                continue
            if 'fiber' not in target.id.lower():
                continue
            record = _assignment(recipe_source, recipe_path, target.id,
                                 statement, value)
            assignments.append(record)
            if not record['literal_known']:
                issues.append(_issue('unresolved_expression', [record]))

    # Search class bodies without importing either legacy or current modules.
    _collect_methods(instrument_tree.body, instrument_source, instrument_path,
                     '', methods)
    method_names = {item['name'] for item in methods}
    for name in KEY_METHODS:
        if name not in method_names:
            reference = dict(path=instrument_path, line=None, name=name)
            issues.append(dict(kind='missing_method', references=[reference]))

    # A missing, repeated, or nonliteral declaration cannot prove a mismatch.
    for role in FIBER_ROLES:
        singular = role + '_fiber'
        plural = role + '_fibers'
        singles = [item for item in assignments if item['name'] == singular]
        plurals = [item for item in assignments if item['name'] == plural]
        related = singles + plurals
        if len(singles) != 1 or len(plurals) != 1:
            issue = _issue('unresolved_pair', related)
            issue['role'] = role
            issue['path'] = recipe_path
            issues.append(issue)
            continue
        single = singles[0]
        multiple = plurals[0]
        if not single['literal_known'] or not multiple['literal_known']:
            issue = _issue('unresolved_pair', related)
            issue['role'] = role
            issue['path'] = recipe_path
            issues.append(issue)
            continue
        values = multiple['literal']
        valid = isinstance(single['literal'], str) and isinstance(values, list)
        if valid:
            valid = all(isinstance(item, str) for item in values)
        if not valid:
            issue = _issue('unresolved_pair', related)
            issue['role'] = role
            issue['path'] = recipe_path
            issues.append(issue)
        elif single['literal'] not in values:
            issues.append(_issue('singular_plural_conflict', related))

    return dict(assignments=assignments, methods=methods, issues=issues)


def _assignment(source: str, path: str, name: str,
                statement: Union[ast.Assign, ast.AnnAssign],
                value: Optional[ast.AST]) -> dict:
    """Preserve one declaration and its safely serializable literal, if any.

    :param source: Original recipe source text.
    :param path: Caller-supplied source identifier.
    :param name: Declared identifier.
    :param statement: Assignment AST node.
    :param value: Assigned expression, or None for an annotation alone.
    :return: JSON-compatible source record.
    """
    expression = ast.get_source_segment(source, value) if value else None
    literal = None
    known = False
    if value is not None:
        try:
            candidate = ast.literal_eval(value)
            if _json_literal(candidate):
                literal = json.loads(json.dumps(candidate, allow_nan=False))
                known = True
        except (ValueError, TypeError, SyntaxError, MemoryError,
            RecursionError):
            pass
    return dict(name=name, path=path, line=statement.lineno,
                expression=expression, literal_known=known, literal=literal)


def _json_literal(value: Any) -> bool:
    """Check that a literal can be represented in JSON without key changes.

    :param value: Literal returned by ast.literal_eval.
    :return: True for JSON values and tuples convertible to JSON arrays.
    """
    if value is None or isinstance(value, (str, bool, int, float)):
        return True
    if isinstance(value, (list, tuple)):
        return all(_json_literal(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(key, str) and _json_literal(item)
                   for key, item in value.items())
    return False


def _collect_methods(body: list, source: str, path: str, owner: str,
                     methods: list) -> None:
    """Collect exact FIBER_ definitions from module and class bodies.

    :param body: Module or class AST body.
    :param source: Original instrument source text.
    :param path: Caller-supplied source identifier.
    :param owner: Dotted enclosing class name, if any.
    :param methods: Output list populated in source order.
    :return: None.
    """
    lines = source.splitlines(keepends=True)
    for node in body:
        if isinstance(node, ast.ClassDef):
            name = owner + '.' + node.name if owner else node.name
            _collect_methods(node.body, source, path, name, methods)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.name.startswith('FIBER_'):
                continue
            start = node.lineno
            if node.decorator_list:
                start = node.decorator_list[0].lineno
            text = ''.join(lines[start - 1:node.end_lineno])
            methods.append(dict(name=node.name, owner=owner, path=path,
                                line=node.lineno, start_line=start,
                                end_line=node.end_lineno, source=text))


def _issue(kind: str, records: list) -> dict:
    """Build an issue with references to its supporting declarations.

    :param kind: Stable machine-readable issue category.
    :param records: Assignment records relevant to the issue.
    :return: JSON-compatible issue with names and source references.
    """
    references = [dict(path=item['path'], line=item['line'], name=item['name'])
                  for item in records]
    return dict(kind=kind, references=references)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================