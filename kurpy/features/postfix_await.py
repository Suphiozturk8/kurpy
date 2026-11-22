"""
name: postfix_await
origin: kurpy://builtin_module/postfix_await
priority: 300
"""

import ast
import tokenize

import kurpy.api
from kurpy.api import tokenize_string, untokenize_to_string

AWAIT_REPLACEMENT_ATTRIBUTE = '__kurpy_await__'


def code_trans(code: str) -> str:
    tokens = tokenize_string(code)
    if not tokens:
        return code
    for i, tok in enumerate(tokens):
        if i == 0:
            continue
        prev_tok = tokens[i - 1]
        if (
            tok.type == tokenize.NAME
            and tok.string == 'await'
            and prev_tok.type == tokenize.OP
            and prev_tok.string == '.'
        ):
            tokens[i] = tok._replace(string=AWAIT_REPLACEMENT_ATTRIBUTE)
    return untokenize_to_string(tokens)


class AwaitTransformer(ast.NodeTransformer):
    def visit_Attribute(self, node: ast.Attribute):
        node = self.generic_visit(node)
        if node.attr == AWAIT_REPLACEMENT_ATTRIBUTE:
            return ast.Await(value=node.value)
        else:
            return node


kurpy.api.code_transformers.add('postfix_await', code_trans)
kurpy.api.ast_transformers.add('postfix_await', AwaitTransformer)

__all__ = []
