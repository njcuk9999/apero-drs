#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Inventory file-definition source without importing instrument modules."""

import ast
from typing import Any, Dict, List, Set, Union

from apero import __version__, __date__, __authors__

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.file_inventory'

FILE_CLASSES = ('DrsInputFile', 'DrsFitsFile', 'DrsNpyFile', 'DrsOutFile',
                'DrsLBLFile', 'DrsFileGroup')
FILE_ALIASES = ('drs_input', 'drs_finput', 'drs_fitsfile', 'drs_fnpy',
                'drs_ninput', 'drs_oinput', 'drs_linput')
ASSOCIATIONS = ('addset', 'append', 'extend', 'insert', 'add', 'update')
# These names are declared classes in apero.core.drs_out_file.
OUTPUT_CLASSES = ('BlankOutFile', 'GeneralOutFile', 'DebugOutFile',
                  'SetOutFile', 'LBLOutFile', 'PostOutFile', 'CalibOutFile',
                  'RefCalibOutFile', 'TelluOutFile', 'RefTelluOutFile',
                  'TelluSetOutFile', 'StaticFile')

# =============================================================================
# Define classes
# =============================================================================
class _Inventory(ast.NodeVisitor):
    """Collect source expressions and flag operations requiring interpretation.

    :param source: Python source text to inventory.
    :param tree: Parsed syntax tree used to identify nested calls.
    """

    def __init__(self, source: str, tree: ast.Module) -> None:
        self.source = source
        self.source_bytes = source.encode('utf-8')
        self.line_offsets = [0]
        for line in self.source_bytes.splitlines(keepends=True):
            self.line_offsets.append(self.line_offsets[-1] + len(line))
        self.conditions: List[str] = []
        self.aliases: Set[str] = set(FILE_CLASSES + FILE_ALIASES)
        self.parents = {child: parent for parent in ast.walk(tree)
                        for child in ast.iter_child_nodes(parent)}
        # A shadowed builtin or a mutated module alias is not trusted.
        nodes = list(ast.walk(tree))
        self.dict_shadowed = any(
            (isinstance(node, ast.Name) and node.id == 'dict'
             and isinstance(node.ctx, (ast.Store, ast.Del)))
            or (isinstance(node, ast.arg) and node.arg == 'dict')
            or (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                  ast.ClassDef)) and node.name == 'dict')
            or (isinstance(node, ast.alias)
                and (node.asname or node.name.split('.')[0]) in ('dict', '*'))
            for node in nodes)
        output_aliases = set()
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.module == 'apero.core':
                for alias in node.names:
                    if alias.name == 'drs_out_file':
                        output_aliases.add(alias.asname or alias.name)
        self.output_aliases = set()
        for alias in output_aliases:
            references = [node for node in nodes
                          if isinstance(node, ast.Name) and node.id == alias]
            safe = True
            for reference in references:
                parent = self.parents.get(reference)
                if not isinstance(parent, ast.Attribute):
                    safe = False
                    continue
                while isinstance(parent, (ast.Attribute, ast.Subscript)):
                    if not isinstance(parent.ctx, ast.Load):
                        safe = False
                    parent = self.parents.get(parent)
            shadowed = any(
                (isinstance(node, ast.arg) and node.arg == alias)
                or (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                      ast.ClassDef)) and node.name == alias)
                or (isinstance(node, ast.alias) and node.name == '*')
                for node in nodes)
            imports = [node for node in nodes if isinstance(node, ast.alias)
                       and (node.asname or node.name.split('.')[0]) == alias]
            if safe and not shadowed and len(imports) == 1:
                self.output_aliases.add(alias)
        self.active_output_aliases = set()
        self.result: Dict[str, Any] = dict(constructions=[], associations=[],
                                           bindings=[], unresolved=[])

    def structural_dict(self, node: ast.Call) -> bool:
        """Recognize direct builtin dictionary construction without expansion.

        :param node: Call expression to classify.
        :return: Whether its dictionary structure is explicit.
        """
        return (not self.dict_shadowed and isinstance(node.func, ast.Name)
                and node.func.id == 'dict' and not node.args
                and all(keyword.arg is not None for keyword in node.keywords))

    def output_constructor(self, node: ast.Call) -> bool:
        """Recognize an explicitly imported, unmodified output class.

        :param node: Call expression to classify.
        :return: Whether its constructor is trusted by source syntax.
        """
        func = node.func
        return (isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id in self.active_output_aliases
                and func.attr in OUTPUT_CLASSES)

    def text(self, node: ast.AST) -> str:
        """Return the original text of a syntax node.

        :param node: Node originating in the parsed source.
        :return: Source expression or statement, including original formatting.
        """
        lineno = getattr(node, 'lineno', None)
        col_offset = getattr(node, 'col_offset', None)
        end_lineno = getattr(node, 'end_lineno', None)
        end_col_offset = getattr(node, 'end_col_offset', None)
        if not isinstance(lineno, int) or not isinstance(col_offset, int):
            return ''
        if not isinstance(end_lineno, int):
            return ''
        if not isinstance(end_col_offset, int):
            return ''
        start = self.line_offsets[lineno - 1] + col_offset
        end = self.line_offsets[end_lineno - 1] + end_col_offset
        return self.source_bytes[start:end].decode('utf-8')

    def record(self, node: ast.AST) -> dict:
        """Build the common source location and conditional context.

        :param node: Node originating in the parsed source.
        :return: JSON-compatible common record.
        """
        return dict(line=getattr(node, 'lineno'), source=self.text(node),
                    conditions=list(self.conditions))

    def unresolved(self, node: ast.AST, reason: str) -> None:
        """Record an operation whose complete meaning is not statically known.

        :param node: Node responsible for the uncertainty.
        :param reason: Description of the unresolved behavior.
        :return: None.
        """
        entry = self.record(node)
        entry['reason'] = reason
        self.result['unresolved'].append(entry)

    def arguments(self, call: ast.Call) -> dict:
        """Preserve exact argument expressions, including dynamic expansions.

        :param call: Constructor or association call.
        :return: Positional and ordered keyword expression records.
        """
        positional = [self.text(arg) for arg in call.args]
        keywords = [dict(name=keyword.arg, value=self.text(keyword.value),
                 source=self.text(keyword))
                    for keyword in call.keywords]
        return dict(positional=positional, keywords=keywords)

    def scoped(self, label: str, statements: list) -> None:
        """Visit a nested block while retaining its controlling source.

        :param label: Source description of the enclosing block.
        :param statements: Statements in that block.
        :return: None.
        """
        self.conditions.append(label)
        for statement in statements:
            self.visit(statement)
        self.conditions.pop()

    def visit_If(self, node: ast.If) -> None:
        """Record both branches without evaluating the condition.

        :param node: Conditional statement.
        :return: None.
        """
        test = self.text(node.test)
        self.visit(node.test)
        self.scoped('if ' + test, node.body)
        self.scoped('else of if ' + test, node.orelse)

    def visit_For(self, node: ast.For) -> None:
        """Visit a for loop.

        :param node: Loop statement.
        :return: None.
        """
        self._visit_for(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        """Visit an asynchronous for loop.

        :param node: Loop statement.
        :return: None.
        """
        self._visit_for(node)

    def _visit_for(self, node: Union[ast.For, ast.AsyncFor]) -> None:
        """Record a loop body without expanding its iterations.

        :param node: Loop statement.
        :return: None.
        """
        label = 'for ' + self.text(node.target) + ' in ' + self.text(node.iter)
        self.unresolved(node, 'dynamic loop')
        self.visit(node.iter)
        self.scoped(label, node.body)
        self.scoped('else of ' + label, node.orelse)

    def visit_While(self, node: ast.While) -> None:
        """Record a while loop without evaluating its test.

        :param node: Loop statement.
        :return: None.
        """
        label = 'while ' + self.text(node.test)
        self.unresolved(node, 'dynamic loop')
        self.scoped(label + ' test', [node.test])
        self.scoped(label, node.body)
        self.scoped('else of ' + label, node.orelse)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        """Visit a function definition.

        :param node: Function definition.
        :return: None.
        """
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        """Visit an asynchronous function definition.

        :param node: Function definition.
        :return: None.
        """
        self._visit_function(node)

    def _visit_function(self, node: Union[ast.FunctionDef,
                                          ast.AsyncFunctionDef]) -> None:
        """Keep function-local operations distinct from module execution.

        :param node: Function definition.
        :return: None.
        """
        for expression in node.decorator_list + node.args.defaults:
            self.visit(expression)
        for expression in node.args.kw_defaults:
            if expression is not None:
                self.visit(expression)
        self.scoped('function ' + node.name, node.body)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        """Keep class-body operations distinct from module-level operations.

        :param node: Class definition.
        :return: None.
        """
        for expression in node.decorator_list + node.bases:
            self.visit(expression)
        for keyword in node.keywords:
            self.visit(keyword.value)
        self.scoped('class ' + node.name, node.body)

    def visit_Try(self, node: ast.Try) -> None:
        """Visit a try statement.

        :param node: Try statement.
        :return: None.
        """
        self._visit_try(node)

    def visit_TryStar(self, node: ast.TryStar) -> None:
        """Visit a try statement with exception groups.

        :param node: Try statement.
        :return: None.
        """
        self._visit_try(node)

    def _visit_try(self, node: Union[ast.Try, ast.TryStar]) -> None:
        """Retain exception-controlled operations without selecting a branch.

        :param node: Try statement.
        :return: None.
        """
        self.unresolved(node, 'exception-dependent control flow')
        self.scoped('try', node.body)
        for handler in node.handlers:
            if handler.type is not None:
                self.visit(handler.type)
            exception = self.text(handler.type) if handler.type else ''
            label = 'except ' + exception
            self.scoped(label, handler.body)
        self.scoped('try else', node.orelse)
        self.scoped('finally', node.finalbody)

    def visit_With(self, node: ast.With) -> None:
        """Visit a with statement.

        :param node: With statement.
        :return: None.
        """
        self._visit_with(node)

    def visit_AsyncWith(self, node: ast.AsyncWith) -> None:
        """Visit an asynchronous with statement.

        :param node: With statement.
        :return: None.
        """
        self._visit_with(node)

    def _visit_with(self, node: Union[ast.With, ast.AsyncWith]) -> None:
        """Retain context-manager-controlled operations.

        :param node: With statement.
        :return: None.
        """
        self.unresolved(node, 'context-manager control flow')
        label = 'with ' + ', '.join(self.text(item) for item in node.items)
        for item in node.items:
            self.visit(item.context_expr)
        self.scoped(label, node.body)

    def visit_Match(self, node: ast.Match) -> None:
        """Retain each pattern-matching branch without selecting one.

        :param node: Match statement.
        :return: None.
        """
        self.unresolved(node, 'pattern-dependent control flow')
        self.visit(node.subject)
        for case in node.cases:
            label = 'match ' + self.text(node.subject)
            label += ' case ' + self.text(case.pattern)
            if case.guard is not None:
                label += ' if ' + self.text(case.guard)
                self.scoped(label + ' guard', [case.guard])
            self.scoped(label, case.body)

    def visit_IfExp(self, node: ast.IfExp) -> None:
        """Retain the control context of conditional expressions.

        :param node: Conditional expression.
        :return: None.
        """
        self.visit(node.test)
        test = self.text(node.test)
        self.scoped('if ' + test, [node.body])
        self.scoped('else of if ' + test, [node.orelse])

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        """Mark expressions whose evaluation can short-circuit.

        :param node: Boolean operation.
        :return: None.
        """
        self.visit(node.values[0])
        label = 'short-circuit ' + self.text(node)
        self.scoped(label, node.values[1:])

    def visit_Lambda(self, node: ast.Lambda) -> None:
        """Mark lambda bodies as deferred instead of module execution.

        :param node: Lambda expression.
        :return: None.
        """
        for expression in node.args.defaults:
            self.visit(expression)
        for expression in node.args.kw_defaults:
            if expression is not None:
                self.visit(expression)
        self.scoped('lambda', [node.body])

    def visit_ListComp(self, node: ast.AST) -> None:
        """Mark comprehensions as dynamic, including their nested calls.

        :param node: Comprehension or generator expression.
        :return: None.
        """
        self.unresolved(node, 'dynamic comprehension')
        self.conditions.append('comprehension ' + self.text(node))
        self.generic_visit(node)
        self.conditions.pop()

    visit_SetComp = visit_ListComp
    visit_DictComp = visit_ListComp
    visit_GeneratorExp = visit_ListComp

    def visit_Assign(self, node: ast.Assign) -> None:
        """Inventory bindings and direct file construction assignments.

        :param node: Assignment statement.
        :return: None.
        """
        value = node.value
        targets = [self.text(target) for target in node.targets]
        entry = self.record(node)
        entry['targets'] = targets
        entry['value'] = self.text(value)
        self.result['bindings'].append(entry)
        class_alias = (isinstance(value, ast.Attribute)
                       and value.attr in FILE_CLASSES)
        alias_copy = isinstance(value, ast.Name) and value.id in self.aliases
        if class_alias or alias_copy:
            for target in node.targets:
                if isinstance(target, ast.Name):
                    self.aliases.add(target.id)
            if self.conditions:
                self.unresolved(node, 'conditional constructor alias')
        else:
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in self.aliases:
                    self.unresolved(node, 'constructor alias reassignment')
        if isinstance(value, ast.Call):
            constructor = self.text(value.func)
            name = ''
            if isinstance(value.func, ast.Attribute):
                name = value.func.attr
            known = constructor in self.aliases or name in FILE_CLASSES
            if known:
                entry = self.record(node)
                entry.update(self.arguments(value))
                entry['variable'] = targets[0] if len(targets) == 1 else None
                entry['targets'] = targets
                entry['constructor'] = constructor
                entry['origin'] = 'unknown'
                entry['requirement'] = 'unknown'
                self.result['constructions'].append(entry)
                simple = len(node.targets) == 1
                simple = simple and isinstance(node.targets[0], ast.Name)
                if self.conditions or not simple:
                    reason = 'conditional or ambiguous construction'
                    self.unresolved(node, reason)
        if any(not isinstance(target, ast.Name) for target in node.targets):
            self.unresolved(node, 'dynamic assignment target')
        self.visit(value)
        for target in node.targets:
            self.visit(target)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        """Flag annotated assignments for which the simple binding API differs.

        :param node: Annotated assignment statement.
        :return: None.
        """
        self.unresolved(node, 'annotated assignment')
        self.generic_visit(node)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        """Flag mutations that can alter registries or constructor aliases.

        :param node: Augmented assignment statement.
        :return: None.
        """
        self.unresolved(node, 'augmented assignment')
        self.generic_visit(node)

    def visit_Delete(self, node: ast.Delete) -> None:
        """Flag deletion of bindings or registry elements.

        :param node: Delete statement.
        :return: None.
        """
        self.unresolved(node, 'deleted binding or registry element')
        self.generic_visit(node)

    def visit_Starred(self, node: ast.Starred) -> None:
        """Flag dynamic expansion in calls, collections, and assignments.

        :param node: Starred expression.
        :return: None.
        """
        self.unresolved(node, 'dynamic positional expansion')
        self.generic_visit(node)

    def visit_keyword(self, node: ast.keyword) -> None:
        """Flag dynamic keyword expansion in any call.

        :param node: Call keyword.
        :return: None.
        """
        if node.arg is None:
            self.unresolved(node, 'dynamic keyword expansion')
        self.generic_visit(node)

    def visit_Dict(self, node: ast.Dict) -> None:
        """Flag dynamic mapping expansion in dictionary expressions.

        :param node: Dictionary expression.
        :return: None.
        """
        for key, value in zip(node.keys, node.values):
            if key is None:
                self.unresolved(value, 'dynamic mapping expansion')
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        """Capture explicit associations, including nested or conditional ones.

        :param node: Call expression.
        :return: None.
        """
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr in ASSOCIATIONS:
            entry = self.record(node)
            entry.update(self.arguments(node))
            entry['owner'] = self.text(func.value)
            entry['operation'] = func.attr
            self.result['associations'].append(entry)
            parent = self.parents.get(node)
            if self.conditions or not isinstance(parent, ast.Expr):
                self.unresolved(node, 'conditional or nested association')
            if func.attr not in ('addset', 'append'):
                self.unresolved(node, 'dynamic association operation')
        elif isinstance(func, ast.Name) and func.id in ('exec', 'eval'):
            self.unresolved(node, 'dynamic code execution in source')
        else:
            name = func.attr if isinstance(func, ast.Attribute) else ''
            known = self.text(func) in self.aliases or name in FILE_CLASSES
            parent = self.parents.get(node)
            direct = isinstance(parent, ast.Assign) and parent.value is node
            if known and not direct:
                self.unresolved(node, 'constructor outside direct assignment')
                self.arguments(node)
            elif self.structural_dict(node):
                # Preserve nested dictionaries as bindings without evaluating
                # values; their nested calls are still visited independently.
                if not direct:
                    entry = self.record(node)
                    entry['targets'] = []
                    entry['value'] = self.text(node)
                    self.result['bindings'].append(entry)
                if self.conditions:
                    self.unresolved(node, 'conditional dictionary construction')
            elif (isinstance(parent, ast.Assign) and direct
                and self.output_constructor(node)):
                # The assignment binding retains the source and arguments;
                # it does not infer the output's semantics or requirements.
                simple = len(parent.targets) == 1
                simple = simple and isinstance(parent.targets[0], ast.Name)
                if self.conditions or not simple:
                    self.unresolved(parent, 'conditional output binding')
            elif not known:
                reason = 'unclassified assigned call' if direct else None
                self.unresolved(node, reason or 'unclassified call')
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        """Flag wildcard imports that can introduce unknown constructors.

        :param node: Import statement.
        :return: None.
        """
        if any(alias.name == '*' for alias in node.names):
            self.unresolved(node, 'wildcard import')
        if (node.module == 'apero.core'
                and isinstance(self.parents.get(node), ast.Module)):
            for alias in node.names:
                name = alias.asname or alias.name
                if alias.name == 'drs_out_file' and name in self.output_aliases:
                    self.active_output_aliases.add(name)
        for alias in node.names:
            if alias.name in FILE_CLASSES:
                self.aliases.add(alias.asname or alias.name)
                if self.conditions:
                    self.unresolved(node, 'conditional constructor import')


# =============================================================================
# Define functions
# =============================================================================
def inventory_files(source: str) -> dict:
    """Extract source-level file declarations and associations in order.

    Expressions are not evaluated. Bindings preserve supporting filter, fiber,
    and list expressions; constructions retain ordered arguments; associations
    retain their owner and arguments. All records have source lines and control
    contexts. Origin and requirement are always unknown: names and groups do
    not establish whether an input is raw or required. Unresolved records mark
    dynamic or ambiguous syntax, including conditionally executed operations.
    This is not a proof of runtime completeness or calibration requirements.

    :param source: Python source text, not a path.
    :return: JSON-compatible dict of constructions, associations, bindings,
        and unresolved records, each ordered by source location.
    :raises SyntaxError: If the input is not valid Python.
    """
    tree = ast.parse(source)
    visitor = _Inventory(source, tree)
    visitor.visit(tree)
    for entries in visitor.result.values():
        entries.sort(key=lambda entry: entry['line'])
    return visitor.result


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================