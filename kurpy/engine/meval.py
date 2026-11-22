import ast
import inspect
import linecache
import sys
from collections import OrderedDict, deque
from collections.abc import Iterator
from copy import deepcopy
from importlib.abc import SourceLoader
from importlib.util import module_from_spec, spec_from_loader
from types import CodeType
from typing import Any

from kurpy.api.parse_code import ParseResult
from kurpy.system.utils import FILENAME_PREFIX

MAX_EPHEMERAL_MODULES = 512
EPHEMERAL_PREFIXES = (f'{FILENAME_PREFIX}message/', f'{FILENAME_PREFIX}eval/')

_ephemeral_modules: OrderedDict[str, None] = OrderedDict()


def register_module(filename: str, module) -> None:
    sys.modules[filename] = module
    if not filename.startswith(EPHEMERAL_PREFIXES):
        return
    _ephemeral_modules.pop(filename, None)
    _ephemeral_modules[filename] = None
    while len(_ephemeral_modules) > MAX_EPHEMERAL_MODULES:
        evicted, _ = _ephemeral_modules.popitem(last=False)
        sys.modules.pop(evicted, None)
        linecache.cache.pop(evicted, None)


def shallow_walk(node) -> Iterator:
    queue = deque([node])
    while queue:
        node = queue.popleft()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        queue.extend(ast.iter_child_nodes(node))
        yield node


class MevalLoader(SourceLoader):
    source: bytes
    code: CodeType
    filename: str

    def __init__(self, source: str, code: CodeType, filename: str):
        self.source = source.encode('utf-8')
        self.code = code
        self.filename = filename

    def is_package(self, _):
        return False

    def get_filename(self, _):
        return self.filename

    def get_data(self, _):
        return self.source

    def get_code(self, _):
        return self.code


def _with_locals(value: ast.expr | None) -> ast.Tuple:
    """Build the expression `(value, __import__('builtins').locals())`."""
    get_locals = ast.Call(
        func=ast.Attribute(
            value=ast.Call(
                func=ast.Name(id='__import__', ctx=ast.Load()),
                args=[ast.Constant(value='builtins')],
                keywords=[],
            ),
            attr='locals',
            ctx=ast.Load(),
        ),
        args=[],
        keywords=[],
    )
    return ast.Tuple(elts=[value or ast.Constant(value=None), get_locals], ctx=ast.Load())


async def meval(
    parsed: ParseResult, filename: str, saved_variables: dict, **kwargs
) -> tuple[dict, Any]:
    """Run parsed code as the body of an async function.

    Every `return` (and a trailing expression) also returns the function's
    locals, so variables assigned by the code can be kept between runs.
    """
    kwargs.update(saved_variables)

    root = deepcopy(parsed.tree)

    code = root.body
    if not code:
        return {}, None

    for node in shallow_walk(root):
        if isinstance(node, ast.Return):
            node.value = _with_locals(node.value)

    last = code[-1]
    if isinstance(last, ast.Expr):
        code[-1] = ast.copy_location(ast.Return(value=_with_locals(last.value)), last)
    else:
        code.append(ast.copy_location(ast.Return(value=_with_locals(None)), last))

    arguments = ast.arguments(
        posonlyargs=[],
        args=[],
        vararg=None,
        kwonlyargs=[ast.arg(arg=name) for name in kwargs],
        kw_defaults=[None] * len(kwargs),
        kwarg=None,
        defaults=[],
    )
    fun = ast.AsyncFunctionDef(
        name='tmp',
        args=arguments,
        body=code,
        decorator_list=[],
        returns=None,
        type_params=[],
    )
    ast.fix_missing_locations(fun)
    mod = ast.Module(body=[fun], type_ignores=[])

    comp = compile(mod, filename, 'exec')
    loader = MevalLoader(parsed.original, comp, filename)
    py_module = module_from_spec(spec_from_loader(filename, loader, origin=filename))
    register_module(filename, py_module)
    loader.exec_module(py_module)

    ret, new_locs = await py_module.tmp(**kwargs)
    for loc in list(new_locs):
        if loc in kwargs and loc not in saved_variables:
            new_locs.pop(loc)

    if inspect.isawaitable(ret):
        ret = await ret

    new_locs['_'] = ret
    return new_locs, ret
