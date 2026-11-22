"""
name: devtools
origin: kurpy://builtin_module/devtools
priority: 690
"""

import asyncio
import cProfile
import inspect as stdlib_inspect
import io
import pstats
import timeit as stdlib_timeit
from time import perf_counter

import kurpy.api
from kurpy.api.module_proxy import CallableModule
from kurpy.i18n import t

try:
    import profile as stdlib_profile
except ImportError:
    stdlib_profile = None

PREVIEW_LENGTH = 50
AUTORANGE_SECONDS = 0.2


def _namespace() -> dict:
    return {**kurpy.api.constants, **kurpy.api.variables}


def _preview(value) -> str:
    try:
        text = repr(value).replace('\n', ' ')
    except Exception:
        return '?'
    if len(text) > PREVIEW_LENGTH:
        text = text[:PREVIEW_LENGTH].rstrip() + '...'
    return text


def _signature(value) -> str:
    try:
        return str(stdlib_inspect.signature(value))
    except (TypeError, ValueError):
        return '(...)'


def doc(obj) -> str:
    name = (
        getattr(obj, '__qualname__', None) or getattr(obj, '__name__', None) or type(obj).__name__
    )
    signature = _signature(obj) if callable(obj) else ''
    lines = [f'{name}{signature}']
    text = stdlib_inspect.getdoc(obj)
    lines.append(text if text else t('doc.no_doc'))
    try:
        file = stdlib_inspect.getsourcefile(obj)
        _, line = stdlib_inspect.getsourcelines(obj)
        if file:
            lines.append(t('doc.defined_in', file=file, line=line))
    except (TypeError, OSError):
        pass
    try:
        source = stdlib_inspect.getsource(obj).splitlines()
    except (TypeError, OSError):
        source = []
    if source:
        lines.append('')
        lines.append('\n'.join(source))
    return '\n'.join(lines)


def inspect_object(obj) -> str:
    fields = []
    methods = []
    for name in dir(obj):
        if name.startswith('_'):
            continue
        try:
            value = getattr(obj, name)
        except Exception as e:
            fields.append(f'{name}: <{type(e).__name__}>')
            continue
        if callable(value):
            methods.append(f'{name}{_signature(value)}')
        else:
            fields.append(f'{name}: {type(value).__name__} = {_preview(value)}')
    lines = [t('inspect.header', type=type(obj).__name__)]
    if fields:
        lines.append(t('inspect.fields', count=len(fields)))
        lines.extend(fields)
    if methods:
        lines.append(t('inspect.methods', count=len(methods)))
        lines.extend(methods)
    if not fields and not methods:
        lines.append(t('inspect.empty'))
    return '\n'.join(lines)


def _format_seconds(seconds: float) -> str:
    if seconds < 1e-6:
        return f'{seconds * 1e9:.1f} ns'
    if seconds < 1e-3:
        return f'{seconds * 1e6:.1f} us'
    if seconds < 1:
        return f'{seconds * 1e3:.2f} ms'
    return f'{seconds:.3f} s'


async def _time_async(function, number, repeat):
    count = number or 1
    while True:
        started = perf_counter()
        for _ in range(count):
            await function()
        elapsed = perf_counter() - started
        if number or elapsed >= AUTORANGE_SECONDS or count >= 1_000_000:
            break
        count *= 10
    best = elapsed
    for _ in range(max(0, repeat - 1)):
        started = perf_counter()
        for _ in range(count):
            await function()
        best = min(best, perf_counter() - started)
    return count, best / count


async def timeit_code(target, number: int | None = None, repeat: int = 5):
    repeat = max(1, int(repeat))
    if number is not None:
        number = max(1, int(number))
    if callable(target):
        if stdlib_inspect.iscoroutinefunction(target):
            count, best = await _time_async(target, number, repeat)
            return t(
                'timeit.result',
                number=count,
                repeat=repeat,
                time=_format_seconds(best),
            )
        timer = stdlib_timeit.Timer(target)
    else:
        try:
            timer = stdlib_timeit.Timer(str(target), globals=_namespace())
        except SyntaxError as e:
            return t('timeit.syntax', reason=e)

    def work():
        count = number or timer.autorange()[0]
        return count, min(timer.repeat(repeat, count)) / count

    count, best = await asyncio.to_thread(work)
    return t('timeit.result', number=count, repeat=repeat, time=_format_seconds(best))


async def profile_code(target, top: int = 15):
    profiler = cProfile.Profile()
    if isinstance(target, str):
        try:
            code = compile(target, '<profile>', 'exec')
        except SyntaxError as e:
            return t('profile.syntax', reason=e)
        namespace = _namespace()
        profiler.enable()
        try:
            exec(code, namespace)
        finally:
            profiler.disable()
    else:
        profiler.enable()
        try:
            value = target()
            if stdlib_inspect.isawaitable(value):
                await value
        finally:
            profiler.disable()
    stream = io.StringIO()
    stats = pstats.Stats(profiler, stream=stream).strip_dirs().sort_stats('cumulative')
    stats.print_stats(max(1, int(top)))
    return stream.getvalue().strip()


kurpy.api.variables['inspect'] = CallableModule(stdlib_inspect, inspect_object)
kurpy.api.variables['timeit'] = CallableModule(stdlib_timeit, timeit_code)
kurpy.api.variables['profile'] = CallableModule(stdlib_profile, profile_code)

__all__ = ['doc']
