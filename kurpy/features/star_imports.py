"""
name: star_imports
origin: kurpy://builtin_module/star_imports
priority: 300
"""

import ast

import kurpy.api


def unwrap_star_import(module_name: str) -> list[str]:
    module = __import__(module_name, fromlist=['*'])
    if hasattr(module, '__all__'):
        names = module.__all__
    else:
        names = [name for name in dir(module) if not name.startswith('_')]
    return names


class StarImportsTransformer(ast.NodeTransformer):
    def visit_ImportFrom(self, node: ast.ImportFrom):
        node = self.generic_visit(node)
        if node.names[0].name == '*' and node.module and not node.level:
            try:
                names = unwrap_star_import(node.module)
            except ImportError:
                return node
            if not names:
                return ast.Pass()
            node.names = [ast.alias(name) for name in names]
        return node


kurpy.api.ast_transformers.add('star_imports', StarImportsTransformer)

__all__ = []
