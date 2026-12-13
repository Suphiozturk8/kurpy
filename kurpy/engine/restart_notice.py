from textwrap import dedent


def notice_code(chat_id: int, message_id: int, text: str) -> str:
    return dedent(
        f"""
        async def __kurpy_restart_notice():
            from kurpy.api.parse_kurpy_message import parse_kurpy_message
            from kurpy.engine.message_design import edit_message

            msg = await client.get_messages({chat_id}, {message_id})
            if not msg or msg.empty or not (parsed := parse_kurpy_message(msg)).is_kurpy_message:
                return
            await edit_message(msg, parsed.code, {text!r})

        await __kurpy_restart_notice()
        del __kurpy_restart_notice
        """
    )


__all__ = ['notice_code']
