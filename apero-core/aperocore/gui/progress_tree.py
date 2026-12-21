#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Shared planned and runtime step trees for browser status views."""
from typing import Any, Dict, List, Optional

import aperocore as base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'aperocore.gui.progress_tree.py'
__version__ = base.__version__
__date__ = base.__date__
__authors__ = base.__authors__

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def new_node(name: str, path: List[str], planned: bool,
             loop: bool = False, desc: Optional[str] = None,
             template: Optional[List[Dict[str, Any]]] = None,
             func: Optional[str] = None) -> Dict[str, Any]:
    """Create a status-tree node.

    :param name: Step name.
    :param path: Step names from the tree root.
    :param planned: Whether the step appears in the plan.
    :param loop: Whether children are a per-item template.
    :param desc: Optional planned description.
    :param template: Planned children to repeat for each loop item.
    :param func: Dotted path of the function performing the work.
    :return: Mutable tree node with pending status.
    """
    return dict(name=name, path=path, planned=planned, loop=loop,
                desc=desc, func=func, src_file=None, src_line=None,
                template=template or [], status='pending',
                started=None, ended=None, error=None, done=None,
                total=None, detail=None, children=[])


def plan_nodes(plan: List[Dict[str, Any]], prefix: List[str]
               ) -> List[Dict[str, Any]]:
    """Expand a plan into pending nodes, retaining loop templates.

    :param plan: Planned step dictionaries.
    :param prefix: Names of the parent steps.
    :return: Tree nodes in plan order.
    """
    nodes = []
    if len(prefix) >= 100:
        return nodes
    for entry in plan or []:
        if not isinstance(entry, dict) or not entry.get('name'):
            continue
        name = str(entry['name'])
        path = prefix + [name]
        children = entry.get('children') or []
        if entry.get('loop'):
            tree_node = new_node(name, path, True, loop=True,
                                 desc=entry.get('desc'), template=children,
                                 func=entry.get('func'))
        else:
            tree_node = new_node(name, path, True, desc=entry.get('desc'),
                                 func=entry.get('func'))
            tree_node['children'] = plan_nodes(children, path)
        nodes.append(tree_node)
    return nodes


def child(parent: Dict[str, Any], name: str) -> Dict[str, Any]:
    """Get or create a child, expanding a loop template for new items.

    :param parent: Parent tree node or root with a children list.
    :param name: Child step name.
    :return: Existing or newly appended child.
    """
    for entry in parent['children']:
        if entry['name'] == name:
            return entry
    path = list(parent.get('path') or []) + [name]
    if parent.get('loop'):
        entry = new_node(name, path, True)
        entry['item'] = True
        entry['children'] = plan_nodes(parent['template'], path)
    else:
        entry = new_node(name, path, False)
    parent['children'].append(entry)
    return entry


def find(root: Dict[str, Any], path: List[str]) -> Dict[str, Any]:
    """Find or create a step by its path.

    :param root: Tree root or stage with children.
    :param path: Names from the root to the requested step.
    :return: The requested mutable node.
    """
    current_node = root
    for name in path:
        current_node = child(current_node, str(name))
    return current_node


def add_items(tree_node: Dict[str, Any], items: Optional[List[Any]]) -> None:
    """Add announced loop items in order.

    :param tree_node: Loop or parent node.
    :param items: Item names, or None.
    :return: None; the tree is modified in place.
    """
    for item in items or []:
        child(tree_node, str(item))


def apply_event(root: Dict[str, Any], event: Dict[str, Any],
                kind: str, path: List[str]) -> None:
    """Apply one normalized step event to a tree.

    :param root: Tree root or stage with children.
    :param event: Recorded progress event.
    :param kind: Normalized step event name.
    :param path: Step path relative to the root.
    :return: None; the tree is updated in place.
    """
    tree_node = find(root, path)
    items = event.get('items')
    if not isinstance(items, list):
        items = None
    if kind == 'step_start':
        tree_node.update(status='running', started=event.get('time'),
                         ended=None, error=None, done=None,
                         total=event.get('total'), detail=None,
                         src_file=event.get('src_file'),
                         src_line=event.get('src_line'))
        if isinstance(event.get('func'), str):
            tree_node['func'] = event['func']
        add_items(tree_node, items)
    elif kind == 'step_items':
        add_items(tree_node, items)
    elif kind == 'step_end':
        tree_node.update(status=event.get('status', 'complete'),
                         ended=event.get('time'), error=event.get('error'))
        if tree_node['total'] and tree_node['status'] == 'complete':
            tree_node['done'] = tree_node['total']
    elif kind == 'step_advance':
        tree_node.update(done=event.get('done'),
                         total=event.get('total') or tree_node['total'],
                         detail=event.get('detail'))


def from_events(plan: List[Dict[str, Any]], events: List[Dict[str, Any]]
                ) -> List[Dict[str, Any]]:
    """Build a tree from a plan and ordered generic progress events.

    :param plan: Initial planned steps.
    :param events: Ordered generic progress events.
    :return: Tree with planned and observed steps merged.
    """
    for event in events:
        if event.get('event') == 'plan' and isinstance(event.get('plan'), list):
            plan = event['plan']
    root = dict(path=[], children=plan_nodes(plan, []))
    outcome = None
    step_kinds = ['step_start', 'step_end', 'step_advance', 'step_items']
    for event in events:
        kind = event.get('event')
        if kind == 'run_end':
            outcome = event
        if kind not in step_kinds:
            continue
        path = event.get('path')
        if not isinstance(path, list) or not path or len(path) > 100:
            continue
        if not all(isinstance(name, str) for name in path):
            continue
        apply_event(root, event, kind, path)
    if outcome is not None:
        status = str(outcome.get('status', 'complete'))
        finish_tree(root['children'], status, status)
    count(root['children'])
    return root['children']


def finish_tree(children: List[Dict[str, Any]], parent_status: str,
                run_status: str) -> None:
    """Settle unfinished and unstarted nodes after a run ends.

    :param children: Children of the current parent.
    :param parent_status: Parent's final status.
    :param run_status: Overall run status.
    :return: None; statuses are updated in place.
    """
    for entry in children:
        if entry['status'] == 'running' and run_status != 'running':
            entry['status'] = ('unknown' if run_status == 'unknown'
                               else 'failed')
        if entry['status'] == 'pending' and parent_status in [
                'complete', 'failed', 'not run', 'stopped', 'skipped']:
            entry['status'] = 'not run'
        finish_tree(entry['children'], entry['status'], run_status)


def count(children: List[Dict[str, Any]]) -> Dict[str, int]:
    """Count runnable leaves, annotating parent nodes with their totals.

    :param children: Root nodes to count.
    :return: Mapping with done and total leaf counts.
    """
    done, total = 0, 0
    for entry in children:
        if entry['children']:
            subtotal = count(entry['children'])
            entry['leaves_done'] = subtotal['done']
            entry['leaves_total'] = subtotal['total']
            done += subtotal['done']
            total += subtotal['total']
        elif entry['status'] != 'not run':
            total += 1
            done += 1 if entry['status'] in ['complete', 'skipped',
                                             'restored'] else 0
    return dict(done=done, total=total)


def current(children: List[Dict[str, Any]]) -> List[str]:
    """Get the path of the innermost running step.

    :param children: Root nodes to search.
    :return: Running step names, or an empty list.
    """
    for entry in reversed(children):
        if entry['status'] == 'running':
            return [entry['name']] + current(entry['children'])
    return []


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================