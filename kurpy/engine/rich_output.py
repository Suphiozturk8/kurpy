import io
import json
import logging
import sys
from dataclasses import dataclass
from typing import Any

from pyrogram import errors, types

from kurpy import app
from kurpy.api.config import config
from kurpy.i18n import t

logger = logging.getLogger(__name__)

MAX_TABLE_ROWS = 30
MAX_TABLE_COLUMNS = 12
PRETTY_MIN_LENGTH = 60

IMAGE_SIGNATURES = (
    (b'\x89PNG\r\n\x1a\n', 'png'),
    (b'\xff\xd8\xff', 'jpg'),
    (b'GIF87a', 'gif'),
    (b'GIF89a', 'gif'),
)


@dataclass
class Rendered:
    text: str | None
    sent: bool = False


def image_extension(data: bytes) -> str | None:
    for signature, extension in IMAGE_SIGNATURES:
        if data.startswith(signature):
            return extension
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'webp'
    return None


def _send_kwargs(message) -> dict:
    return {
        'message_thread_id': message.message_thread_id,
        'reply_parameters': types.ReplyParameters(message_id=message.id),
    }


def _named(data: bytes, name: str) -> io.BytesIO:
    file = io.BytesIO(data)
    file.name = name
    return file


async def send_image(message, data: bytes, extension: str = 'png') -> bool:
    name = f'image.{extension}'
    try:
        await app.client.send_photo(message.chat.id, _named(data, name), **_send_kwargs(message))
        return True
    except errors.RPCError:
        logger.warning(t('log.image_photo_failed'), exc_info=True)
    try:
        await app.client.send_document(
            message.chat.id,
            _named(data, name),
            file_name=name,
            **_send_kwargs(message),
        )
        return True
    except errors.RPCError:
        logger.warning(t('log.image_failed'), exc_info=True)
        return False


async def send_file(message, data: bytes, name: str) -> bool:
    try:
        await app.client.send_document(
            message.chat.id,
            _named(data, name),
            file_name=name,
            **_send_kwargs(message),
        )
        return True
    except errors.RPCError:
        logger.warning(t('log.file_failed', name=name), exc_info=True)
        return False


def _pil_png(image) -> bytes:
    if image.mode not in ('1', 'L', 'LA', 'P', 'RGB', 'RGBA'):
        image = image.convert('RGB')
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    return buffer.getvalue()


def _figure_png(figure) -> bytes:
    buffer = io.BytesIO()
    figure.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
    pyplot = sys.modules.get('matplotlib.pyplot')
    if pyplot is not None:
        pyplot.close(figure)
    return buffer.getvalue()


def _is_instance(module_name: str, attribute: str, value: Any) -> bool:
    module = sys.modules.get(module_name)
    cls = getattr(module, attribute, None) if module else None
    return isinstance(cls, type) and isinstance(value, cls)


async def _render_image(message, data: bytes, extension: str) -> Rendered:
    if await send_image(message, data, extension):
        return Rendered(t('rich.image_sent'), sent=True)
    return Rendered(t('rich.image_failed'))


async def _render_table(message, value) -> Rendered:
    rows = len(value)
    columns = len(value.columns) if hasattr(value, 'columns') else 1
    text = value.to_string(max_rows=MAX_TABLE_ROWS, max_cols=MAX_TABLE_COLUMNS)
    if rows <= MAX_TABLE_ROWS and columns <= MAX_TABLE_COLUMNS:
        return Rendered(text)
    csv = value.to_csv().encode('utf-8')
    sent = await send_file(message, csv, 'table.csv')
    note = t('rich.table_csv', rows=rows, columns=columns) if sent else ''
    return Rendered(f'{text}\n\n{note}'.rstrip(), sent=sent)


def _render_json(value) -> str | None:
    plain = repr(value)
    if len(plain) <= PRETTY_MIN_LENGTH:
        return None
    try:
        return json.dumps(value, indent=2, ensure_ascii=False, default=repr)
    except (TypeError, ValueError):
        return None


async def render(value: Any, message) -> Rendered:
    if value is None:
        return Rendered(None)
    try:
        if isinstance(value, (bytes, bytearray)):
            extension = image_extension(bytes(value))
            if extension:
                return await _render_image(message, bytes(value), extension)
        elif _is_instance('PIL.Image', 'Image', value):
            return await _render_image(message, _pil_png(value), 'png')
        elif _is_instance('matplotlib.figure', 'Figure', value):
            return await _render_image(message, _figure_png(value), 'png')
        elif _is_instance('matplotlib.axes', 'Axes', value):
            return await _render_image(message, _figure_png(value.figure), 'png')
        elif _is_instance('pandas', 'DataFrame', value) or _is_instance('pandas', 'Series', value):
            return await _render_table(message, value)
        elif config.flag('core.pretty_output') and isinstance(value, (dict, list)):
            text = _render_json(value)
            if text is not None:
                return Rendered(text)
    except Exception:
        logger.warning(t('log.render_failed'), exc_info=True)
    return Rendered(str(value))


__all__ = ['Rendered', 'image_extension', 'render', 'send_file', 'send_image']
