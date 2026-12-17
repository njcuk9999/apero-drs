#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Read declared recipe progress steps without importing recipe modules."""
import ast
import os
import re
from functools import lru_cache
from typing import Any, Callable, Dict, List, Optional, Tuple

from aperocore import progress
from apero.base import base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.processing.drs_queue_progress_plan'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
RECIPE_NAME = re.compile(r'^apero_[a-z0-9_]+(?:\.py)?$')
FUNCTION_NAME = re.compile(
    r'^(?:(?:apero|aperocore)(?:\.[A-Za-z_]\w*)+|'
    r'lbl\.recipes\.lbl_(?:compute|compile|template|mask|reset)\.main)$')
MAX_SOURCE_BYTES = 2 * 1024 * 1024


# =============================================================================
# Define classes
# =============================================================================


# =============================================================================
# Define functions
# =============================================================================
def _recipe_file(recipe: str, source_root: str) -> Optional[str]:
    """Find the installed instrument recipe without importing it.

    :param recipe: Queue recipe name, optionally ending in .py.
    :param source_root: APERO package root.
    :return: Canonical recipe file path, or None for an invalid recipe.
    """
    if not RECIPE_NAME.fullmatch(recipe):
        return None
    name = recipe[:-3] if recipe.endswith('.py') else recipe
    directory = os.path.realpath(os.path.join(source_root, 'recipes'))
    try:
        instruments = os.listdir(directory)
    except OSError:
        return None
    for instrument in sorted(instruments, key=len, reverse=True):
        if not instrument.isidentifier() or not name.endswith('_' + instrument):
            continue
        candidate = os.path.realpath(os.path.join(directory, instrument,
                                                  name + '.py'))
        if os.path.commonpath([directory, candidate]) != directory:
            continue
        if os.path.isfile(candidate):
            return candidate
    return None


@lru_cache(maxsize=256)
def _declarations(path: str, modified: int, size: int
                  ) -> Tuple[Dict[str, Any], ...]:
    """Parse progress declarations, cached until the recipe file changes.

    :param path: Canonical recipe source path.
    :param modified: File modification time in nanoseconds.
    :param size: File size in bytes.
    :return: Ordered progress declarations with source lines and labels.
    """
    _ = modified
    if size > MAX_SOURCE_BYTES:
        return ()
    try:
        with open(path, 'r', encoding='utf-8') as stream:
            tree = ast.parse(stream.read(MAX_SOURCE_BYTES + 1))
    except (OSError, UnicodeError, SyntaxError, ValueError, RecursionError):
        return ()
    main = next((node for node in tree.body
                 if isinstance(node, ast.FunctionDef)
                 and node.name == '__main__'), None)
    if main is None:
        return ()
    declarations = []
    for call in ast.walk(main):
        if not isinstance(call, ast.Call) or not call.args:
            continue
        if not isinstance(call.func, ast.Attribute):
            continue
        if not isinstance(call.func.value, ast.Name):
            continue
        if call.func.value.id != 'progress' or call.func.attr not in [
                'mark', 'start', 'start_child', 'step']:
            continue
        # A literal function is reviewable and never needs to be evaluated.
        function = None
        for keyword in call.keywords:
            if keyword.arg != 'func':
                continue
            if not isinstance(keyword.value, ast.Constant):
                continue
            value = keyword.value.value
            if isinstance(value, str) and FUNCTION_NAME.fullmatch(value):
                function = value
        # Dynamic fiber/file labels are announced by the running recipe; a
        # guessed placeholder would create a second, misleading pending row.
        label = None
        for inner in ast.walk(call.args[0]):
            if not isinstance(inner, ast.Call) or len(inner.args) != 1:
                continue
            if not isinstance(inner.func, ast.Name):
                continue
            if inner.func.id != 'textentry':
                continue
            if any(keyword.arg == 'args' for keyword in inner.keywords):
                continue
            key = inner.args[0]
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                label = key.value
        declarations.append(dict(line=call.lineno, end=call.end_lineno,
                                 label=label, func=function))
    declarations.sort(key=lambda item: item['line'])
    return tuple(declarations)


def recipe_declarations(recipe: str, source_root: str
                        ) -> Tuple[Optional[str], Tuple[Dict[str, Any], ...]]:
    """Read the source-backed declarations for one installed recipe.

    :param recipe: Queue recipe name.
    :param source_root: APERO package root.
    :return: Canonical source path and declarations, or an empty result.
    """
    path = _recipe_file(recipe, source_root)
    if path is None:
        return None, ()
    try:
        info = os.stat(path)
    except OSError:
        return None, ()
    return path, _declarations(path, info.st_mtime_ns, info.st_size)


def pending_plan(declarations: Tuple[Dict[str, Any], ...],
                 textentry: Callable[..., Any]) -> List[dict]:
    """Build pending rows for steps whose labels are known before execution.

    :param declarations: Progress declarations read from recipe source.
    :param textentry: APERO language lookup for step labels.
    :return: Recipe-rooted plan, or an empty list if no labels are known.
    """
    nodes: List[dict] = []
    by_label: Dict[str, dict] = dict()
    for declaration in declarations:
        key = declaration['label']
        if not key:
            continue
        label = str(textentry(key))
        function = declaration['func']
        if label in by_label:
            # Identically named phases may call different functions.  Their
            # actual work function is supplied by the runtime event instead.
            if by_label[label]['func'] != function:
                by_label[label]['func'] = None
            continue
        node = progress.node(label, func=function)
        by_label[label] = node
        nodes.append(node)
    return [progress.node('Recipe', *nodes)] if nodes else []


def event_function(event: Dict[str, Any], path: Optional[str],
                   declarations: Tuple[Dict[str, Any], ...]) -> Optional[str]:
    """Validate a recorded function against its exact recipe source call.

    :param event: A recorded progress event.
    :param path: Expected canonical recipe file, or None.
    :param declarations: Source-backed progress declarations.
    :return: Verified work function, or None when the event does not match.
    """
    source, line, function = (event.get('src_file'), event.get('src_line'),
                              event.get('func'))
    if path is None or not isinstance(source, str) or not isinstance(line, int):
        return None
    if os.path.realpath(source) != path or not isinstance(function, str):
        return None
    for declaration in declarations:
        if declaration['line'] <= line <= declaration['end']:
            if declaration['func'] == function:
                return function
    return None


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================