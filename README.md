English | [Türkçe](README.tr.md)

# Kurpy

A Telegram userbot that runs the Python code you write in your own messages. Send or edit a message with code, and Kurpy shows the code, its output and the result in the same message.

```text
2 ** 10

Result
1024
```

**Documentation: https://suphiozturk8.github.io/kurpy/** (English and Turkish; all commands, settings and security notes)

## Quick start

Needs Python 3.12+ and an `api_id` / `api_hash` from [my.telegram.org](https://my.telegram.org).

```bash
git clone https://github.com/Suphiozturk8/kurpy && cd kurpy
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m kurpy
```

Then send `help()` in any chat.

## Warning

Kurpy runs code with the permissions of the user that started it, and `data/` holds your Telegram session. Keep it private. Details are in the [documentation](https://suphiozturk8.github.io/kurpy/).

## License

MIT, derived from [TGPy](https://github.com/tm-a-t/TGPy). See [LICENSE](LICENSE).
