"""
name: quality
origin: kurpy://builtin_module/quality
priority: 695
"""

import ast
import asyncio
import builtins
import importlib.util
import shutil
import sys

import kurpy.api
from kurpy import app
from kurpy.api.code_tools import code_or_reply
from kurpy.i18n import t

EXTRA_NAMES = {'msg', 'orig', 'client', 'ctx', 'exc', 'args', 'kwargs', 'match', 'trigger'}
FORMAT_TIMEOUT = 30.0


async def _source(code):
    return await code_or_reply(code, app.ctx.msg, 'error.code_or_reply')


def _defined_names(tree: ast.AST) -> set[str]:
    defined = set(dir(builtins)) | EXTRA_NAMES
    defined |= set(kurpy.api.variables) | set(kurpy.api.constants)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            defined.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, ast.arg):
            defined.add(node.arg)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                defined.add((alias.asname or alias.name).split('.')[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            defined.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            defined.update(node.names)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            defined.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            defined.add(node.rest)
    return defined


def undefined_names(tree: ast.AST) -> list[tuple[str, int]]:
    defined = _defined_names(tree)
    found: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id not in defined:
            found.setdefault(node.id, node.lineno)
    return sorted(found.items(), key=lambda item: item[1])


def unused_imports(tree: ast.AST) -> list[tuple[str, int]]:
    used = {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Load, ast.Del))
    }
    used |= {
        node.value.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
    }
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        for alias in node.names:
            if alias.name == '*':
                continue
            name = (alias.asname or alias.name).split('.')[0]
            if name not in used:
                found.append((name, node.lineno))
    return sorted(found, key=lambda item: item[1])


async def check(code=None):
    text, error = await _source(code)
    if error:
        return error
    parsed = await kurpy.api.parse_code(text, ignore_simple=False)
    if not parsed.is_code:
        exc = parsed.exc
        if isinstance(exc, SyntaxError):
            lines = [t('check.syntax', line=exc.lineno or 1, reason=exc.msg)]
            if exc.text:
                lines.append(exc.text.rstrip())
            return '\n'.join(lines)
        return t('check.invalid')
    problems = undefined_names(parsed.tree)
    unused = unused_imports(parsed.tree)
    if not problems and not unused:
        return t('check.ok')
    items = [t('check.undefined', name=name, line=line) for name, line in problems]
    items += [t('check.unused_import', name=name, line=line) for name, line in unused]
    return t('check.problems', count=len(items), items='\n'.join(items))


def _formatter() -> list[str] | None:
    if importlib.util.find_spec('ruff') is not None:
        return [sys.executable, '-m', 'ruff', 'format', '--stdin-filename', 'code.py', '-']
    if executable := shutil.which('ruff'):
        return [executable, 'format', '--stdin-filename', 'code.py', '-']
    if importlib.util.find_spec('black') is not None:
        return [sys.executable, '-m', 'black', '-q', '-']
    if executable := shutil.which('black'):
        return [executable, '-q', '-']
    return None


async def fmt(code=None):
    text, error = await _source(code)
    if error:
        return error
    argv = _formatter()
    if argv is None:
        return t('fmt.unavailable')
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await asyncio.wait_for(proc.communicate(text.encode('utf-8')), FORMAT_TIMEOUT)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        return t('fmt.timeout')
    except OSError as e:
        return t('fmt.failed', details=e)
    if proc.returncode:
        return t('fmt.failed', details=err.decode('utf-8', errors='replace').strip())
    return out.decode('utf-8').rstrip()


__all__ = ['check', 'fmt']
