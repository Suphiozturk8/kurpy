import ast
import logging
import tokenize
from dataclasses import dataclass

import kurpy.api
from kurpy.api.transformers import ast_transformers, code_transformers
from kurpy.i18n import t

logger = logging.getLogger(__name__)

SIMPLE_OPERANDS = (ast.Constant, ast.Name, ast.Attribute)


@dataclass
class ParseResult:
    is_code: bool = False
    uses_orig: bool = False
    original: str = ''
    transformed: str = ''
    tree: ast.AST | None = None
    exc: Exception | None = None
    quiet: bool = False


def _is_node_unknown_variable(node: ast.AST, locs: set[str]) -> bool:
    if isinstance(node, ast.Attribute):
        return _is_node_unknown_variable(node.value, locs)
    return isinstance(node, ast.Name) and node.id not in locs


def _is_node_suspicious_binop(node: ast.AST, locs: set[str]) -> bool:
    if _is_node_unknown_variable(node, locs):
        return True
    if not isinstance(node, (ast.BoolOp, ast.BinOp, ast.Compare)):
        return False
    if isinstance(node, ast.Compare):
        return _is_node_unknown_variable(node.left, locs) or any(
            _is_node_unknown_variable(x, locs) for x in node.comparators
        )
    return any(
        _is_node_suspicious_binop(operand, locs)
        for operand in ((node.left, node.right) if isinstance(node, ast.BinOp) else node.values)
    )


def _is_bare_callable_name(node: ast.AST) -> bool:
    if not isinstance(node, ast.Name):
        return False
    value = kurpy.api.variables.get(node.id)
    return callable(value) and not isinstance(value, type)


def _ignore_node_simple(node: ast.AST, locs: set[str]) -> bool:
    return isinstance(node, ast.Constant) or _is_node_unknown_variable(node, locs)


def _ignore_statement(statement: ast.AST, locs: set[str]) -> bool:
    if isinstance(statement, ast.Expr) and _is_bare_callable_name(statement.value):
        return True
    return _ignore_node(statement, locs)


def _ignore_node(node: ast.AST, locs: set[str]) -> bool:
    if isinstance(node, ast.Expr):
        return _ignore_node(node.value, locs)
    if _ignore_node_simple(node, locs) or _is_node_suspicious_binop(node, locs):
        return True
    if isinstance(node, ast.UnaryOp):
        return isinstance(node.operand, SIMPLE_OPERANDS)
    if isinstance(node, ast.Starred):
        return isinstance(node.value, SIMPLE_OPERANDS)
    if isinstance(node, ast.Tuple):
        return any(_ignore_node(elt, locs) for elt in node.elts)
    if isinstance(node, ast.Call):
        return _ignore_node(node.func, locs) and any(_ignore_node(arg, locs) for arg in node.args)
    if isinstance(node, ast.AnnAssign):
        return (
            node.value is None
            and _ignore_node(node.target, locs)
            and _ignore_node(node.annotation, locs)
        )
    return False


async def parse_code(text: str, ignore_simple: bool = True) -> ParseResult:
    result = ParseResult(original=text)

    text = await code_transformers.apply(text)
    result.transformed = text

    try:
        tree = ast.parse(text, '', 'exec')
    except (SyntaxError, ValueError) as e:
        result.exc = e
        return result

    tree = await ast_transformers.apply(tree)
    result.tree = tree

    if ignore_simple:
        locs = {*kurpy.api.variables, *kurpy.api.constants, 'msg', 'print', 'orig'}
        if all(_ignore_statement(body_item, locs) for body_item in tree.body):
            return result

    result.is_code = True

    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == 'orig':
            result.uses_orig = True
            break

    tokens = kurpy.api.tokenize_string(result.transformed)
    if tokens is None:
        raise RuntimeError(t('error.tokenize_failed'))
    for token in reversed(tokens):
        if token.type in (
            tokenize.ENDMARKER,
            tokenize.NL,
            tokenize.NEWLINE,
            tokenize.COMMENT,
        ):
            continue
        if token.type == tokenize.OP and token.string == ';':
            result.quiet = True
        break

    return result


__all__ = ['ParseResult', 'parse_code']
