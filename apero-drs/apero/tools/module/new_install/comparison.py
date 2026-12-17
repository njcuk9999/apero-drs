#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Compare registry source expressions without loading instrument profiles."""

import ast
from typing import Optional, Tuple

from apero import __authors__, __date__, __version__
from apero.tools.module.new_install import inventory

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.comparison'

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def compare_registries(default_constants: str, default_keywords: str,
                       instruments: list) -> dict:
    """Compare default definitions with ordered instrument source strings.

    :param default_constants: Default constants Python source text.
    :param default_keywords: Default keywords Python source text.
    :param instruments: List of (name, constants source, keywords source)
        triples. Instrument names must be distinct, nonempty strings.
    :return: JSON-compatible dict with ordered ``entries`` and ``unresolved``
        lists and an ``instruments`` list. Each entry contains ``kind``,
        ``group``, ``name``, all ordered ``definitions``, and an ``overrides``
        mapping with an ordered list for every instrument. Each override has
        its inventory ``record`` and ``expression_differences`` for explicit
        keyword arguments also present in the latest definition. Missing
        overrides are empty lists, not evidence of irrelevance. Differences
        compare exact text only, not evaluated values or requirements.
        Unmatchable operations retain their complete record, source label,
        and ``source_type`` (``default`` or ``instrument``). Operations with
        positional arguments after the name are unresolved because their
        fields and group are not resolved by the inventory. Literal string
        ``origin`` and ``classification`` inside an explicit onboarding dict
        are exposed as strings; dynamic metadata remains unclassified.
    :raises TypeError: If inputs do not have the documented types.
    :raises ValueError: If names are duplicated or a source uses constructs
        that the inventory cannot safely interpret.
    :raises SyntaxError: If a source is not valid Python.
    """
    if not isinstance(default_constants, str):
        raise TypeError('default_constants must be source text')
    if not isinstance(default_keywords, str):
        raise TypeError('default_keywords must be source text')
    if not isinstance(instruments, list):
        raise TypeError('instruments must be a list of triples')
    names = []
    for instrument in instruments:
        if not isinstance(instrument, (list, tuple)) or len(instrument) != 3:
            raise TypeError('each instrument must be a triple')
        name, constants, keywords = instrument
        if not isinstance(name, str) or not name.strip():
            raise ValueError('instrument names must be nonempty strings')
        if name != name.strip() or name in names:
            raise ValueError('ambiguous or duplicate instrument name')
        if not isinstance(constants, str) or not isinstance(keywords, str):
            raise TypeError('instrument sources must be strings')
        names.append(name)

    result = dict(instruments=names, entries=[], unresolved=[])
    identities = dict()
    unknown_defaults = []
    sources = [('CDict', default_constants), ('KDict', default_keywords)]
    for kind, source in sources:
        records = inventory.inventory_registries(source)
        for record in records:
            _metadata(record)
            if record['kind'] != kind:
                raise ValueError('registry kind does not match source')
            identity = _definition_identity(record)
            if identity is None:
                _unresolved(result, 'default', 'default', record,
                            'unknown definition')
                if record['operation'] == 'add':
                    unknown_defaults.append(record)
                continue
            if identity not in identities:
                entry = dict(kind=kind, group=identity[1], name=identity[2])
                entry['definitions'] = []
                entry['overrides'] = {name: [] for name in names}
                identities[identity] = entry
                result['entries'].append(entry)
            identities[identity]['definitions'].append(record)

    # Keep every override, including repeated sets, in its source order.
    for name, constants, keywords in instruments:
        sources = [('CDict', constants), ('KDict', keywords)]
        for kind, source in sources:
            records = inventory.inventory_registries(source)
            for record in records:
                _metadata(record)
                if record['kind'] != kind:
                    raise ValueError('registry kind does not match source')
                candidates = _candidates(record, identities, unknown_defaults)
                if len(candidates) != 1:
                    _unresolved(result, 'instrument', name, record,
                                'unmatched or ambiguous')
                    continue
                entry = identities[candidates[0]]
                default = entry['definitions'][-1]
                differences = _differences(default, record)
                override = dict(record=record,
                                expression_differences=differences)
                entry['overrides'][name].append(override)
    return result


def _metadata(record: dict) -> None:
    """Expose literal onboarding metadata without interpreting expressions.

    :param record: Inventory record to annotate.
    :return: None.
    """
    expression = record['keywords'].get('onboarding')
    if expression is None:
        return
    node = ast.parse(expression, mode='eval').body
    if isinstance(node, ast.Dict):
        pairs = list(zip(node.keys, node.values))
        if any(not isinstance(key, ast.Constant) for key, value in pairs):
            return
        pairs = [(key.value, value) for key, value in pairs]
    elif isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id != 'dict':
            return
        if node.args or any(item.arg is None for item in node.keywords):
            return
        pairs = [(item.arg, item.value) for item in node.keywords]
    else:
        return
    names = [name for name, value in pairs]
    if len(set(names)) != len(names):
        return
    for name, value in pairs:
        if name in ('origin', 'classification'):
            if isinstance(value, ast.Constant):
                if isinstance(value.value, str):
                    record[name] = value.value


def _definition_identity(record: dict) -> Optional[Tuple[str, Optional[str],
                                                          str]]:
    """Identify a declaration only when its registry group is known.

    :param record: Inventory declaration record.
    :return: Registry, group, and literal name, or None when unresolved.
    """
    if record['operation'] != 'add' or len(record['positional']) > 1:
        return None
    if record['kind'] == 'KDict':
        return ('KDict', None, record['name'])
    expression = record['group_expression']
    if record['group'] is None and expression not in (None, 'None'):
        return None
    return ('CDict', record['group'], record['name'])


def _candidates(record: dict, identities: dict, unknown_defaults: list) -> list:
    """Find all plausible matches without choosing between dotted forms.

    :param record: Instrument registry operation.
    :param identities: Known definition identities and their entries.
    :param unknown_defaults: Definitions whose group could not be resolved.
    :return: Candidate identities; an empty list also represents uncertainty.
    """
    if record['operation'] != 'set' or len(record['positional']) > 1:
        return []
    kind = record['kind']
    name = record['name']
    if kind == 'KDict':
        for unknown in unknown_defaults:
            if unknown['kind'] == kind and unknown['name'] == name:
                return []
        identity = ('KDict', None, name)
        return [identity] if identity in identities else []
    group = record['group']
    expression = record['group_expression']
    if group is None and expression not in (None, 'None'):
        return []

    # An unknown default group could conceal another valid interpretation.
    for unknown in unknown_defaults:
        if unknown['kind'] != kind:
            continue
        other = unknown['name']
        if name == other or name.endswith('.' + other):
            return []
        if other.endswith('.' + name):
            return []

    # CDict.set prefixes the group only when the name is not already dotted
    # with that group. Distinct declaration identities can share this key.
    lookup = name
    if group is not None and not name.startswith(group + '.'):
        lookup = group + '.' + name
    matches = []
    for identity in identities:
        candidate_kind, candidate_group, candidate_name = identity
        if candidate_kind != kind:
            continue
        full_name = candidate_name
        if candidate_group is not None:
            full_name = candidate_group + '.' + candidate_name
        if lookup == full_name:
            matches.append(identity)
    return matches


def _differences(default: dict, override: dict) -> dict:
    """Report exact differences only where both records supply a field.

    :param default: Latest matching default declaration.
    :param override: Instrument override operation.
    :return: Mapping of field names to original default and override text.
    """
    differences = dict()
    for field, expression in override['keywords'].items():
        if field not in default['keywords']:
            continue
        original = default['keywords'][field]
        if original != expression:
            differences[field] = dict(default=original, override=expression)
    return differences


def _unresolved(result: dict, source_type: str, source: str, record: dict,
                reason: str) -> None:
    """Retain an operation whose identity cannot be determined safely.

    :param result: Comparison being constructed.
    :param source_type: ``default`` or ``instrument``.
    :param source: Instrument name or ``default``.
    :param record: Complete inventory operation.
    :param reason: Description of the unresolved matching condition.
    :return: None.
    """
    result['unresolved'].append(dict(source_type=source_type, source=source,
                                     reason=reason, record=record))

# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================