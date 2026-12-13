English | [Türkçe](README.tr.md)

# Kurpy

Kurpy is a Telegram userbot that runs the Python code you write in your own messages. Send or edit a message that contains code, and Kurpy rewrites it to show the code, its output and the result in the same message.

> **Status:** Kurpy is under active development (version 1.2.0). Commands and settings may still change between versions.

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Installation](#installation)
- [First run](#first-run)
- [Running in the background](#running-in-the-background)
- [Usage](#usage)
- [Command reference](#command-reference)
- [Writing modules](#writing-modules)
- [Configuration](#configuration)
- [Data folder](#data-folder)
- [Security notes](#security-notes)
- [Project structure](#project-structure)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

## What it does

Kurpy logs in as your own Telegram account, not as a bot. Every message you send is checked, and if it looks like Python code it is run on the computer where Kurpy is running:

```text
2 ** 10

Result
1024
Time: 0.001 s
```

Plain sentences such as `hello world` are not run, so you can keep chatting normally.

Main features:

- **Code in chat:** top-level `await`, variables kept between messages, a live output preview for long-running code, and an error view that hides Kurpy's own stack frames.
- **Rich output:** images, matplotlib figures, pandas tables (as CSV when they are large) and long output sent as a file.
- **Built-in commands:** shell commands, file upload and download, message cleanup, chat info, system info, package installation, code checks, formatting, timing and profiling.
- **Automation:** scheduled jobs (intervals or cron, with friendly forms such as `"weekdays 08:30"`) and triggers that run code on incoming messages, mentions or replies.
- **Reuse:** snippets, aliases, a code history, persistent modules that run at every start, and module installation from GitHub.
- **Safety:** secrets that are masked in output, a confirmation step before destructive actions, phone number masking, and output, time and memory limits.
- **Two languages:** the interface and the built-in help are available in Turkish and English.

## Requirements

| Requirement | Details |
| --- | --- |
| Python | 3.12 or newer (tested with 3.12 and 3.14) |
| Telegram | An account and your own `api_id` / `api_hash` from [my.telegram.org](https://my.telegram.org) |
| Operating system | Tested on Linux. macOS, Windows and Android (Termux) are handled in the code but are not covered by the tests. |
| Dependencies | [Kurigram](https://github.com/kurigram-org/kurigram) (Telegram client) and [PyYAML](https://pypi.org/project/PyYAML/) |

## Installation

Kurpy runs from a source checkout; it keeps its data in a `data` folder next to the code.

```bash
git clone https://github.com/Suphiozturk8/kurpy
cd kurpy
python3 -m venv .venv            # use python3.12 or newer if python3 is older
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Optional: Kurigram warns at startup when no optimised crypto library is installed. Installing its `fast` extra removes the warning and speeds up the connection:

```bash
pip install "kurigram[fast]"
```

Instead of cloning, you can install Kurpy as a command. An installed copy keeps its data in your user data folder (see [Data folder](#data-folder)) and cannot use `update()`:

```bash
pipx install git+https://github.com/Suphiozturk8/kurpy
kurpy
```

## First run

```bash
python -m kurpy
```

The setup asks, in order:

1. The interface language (Türkçe or English).
2. Your `api_id` and `api_hash`. Create them at [my.telegram.org](https://my.telegram.org) → *API development tools*; any app title and short name will do.
3. Your phone number, the login code Telegram sends you and, if enabled, your two-step verification password.

Kurpy then starts and writes `Kurpy is running. Press Ctrl+C to stop.` to the terminal. Later starts skip the setup. Stop Kurpy with `Ctrl+C` (or `SIGTERM`).

The first login needs an interactive terminal. After that you can run Kurpy under any process manager, for example systemd, tmux or screen.

## Running in the background

The first login needs an interactive terminal. After that Kurpy can run unattended. The repository contains a `Dockerfile`, a `docker-compose.yml` and an example systemd unit in `deploy/kurpy.service`.

With Docker, log in once, stop Kurpy with `Ctrl+C` when it says it is running, and then start it in the background. The data lives in the `kurpy-data` volume:

```bash
docker compose run --rm kurpy
docker compose up -d
```

With systemd, copy `deploy/kurpy.service`, change `User`, `WorkingDirectory` and `ExecStart` to match your setup, and enable it:

```bash
sudo cp deploy/kurpy.service /etc/systemd/system/
sudo systemctl enable --now kurpy
```

## Usage

Send a message with Python code in any chat. Kurpy only reacts to messages you send yourself (not forwarded ones or messages sent through bots). Edit the message to run the code again.

```python
await msg.reply('Hello')
```

```python
import asyncio

for i in track(range(5)):
    await asyncio.sleep(1)
```

The message rules (`code;`, `// text`, `cancel()`, `stop()` and the others) and the names you can use in your code (`msg`, `orig`, `client`, `ctx`, `exc`, `Out`) are listed in the command reference below.

Output longer than 3000 characters is sent as `output.txt`, and the message only says so. Send `help()` in any chat for the built-in help, or `help("topic")` for one category or command.

## Command reference

The command list is generated from the built-in help (`help()`), so it is always the same as `help()`.

## Writing modules

A module is one Python file. Put it in `data/modules`, or install it from GitHub with `modules.install("owner/repo")`. It starts with a YAML docstring that holds its `name` (`priority` is optional, lower numbers load first) and it exports the names users can call:

```python
"""
name: hello
"""


def hello(who='world'):
    return f'Hello, {who}!'


__all__ = ['hello']
```

To share a module:

- Put the file in a public GitHub repository and give the repository a short description.
- Add the topic `kurpy-module` to the repository, so that `modules.search()` finds it.
- Tell people to install it with `modules.install("owner/repo")`. They see a preview of the code and confirm before anything runs.

## Configuration

Settings are stored in `data/config.yml`. Change them from chat with `settings("key", value)`, reset one with `settings("key", reset=True)`, or edit them step by step with `settings.edit()`.

| Setting | Default | Description |
| --- | --- | --- |
| `core.language` | `tr` | Interface language: `tr` or `en`. |
| `core.log_level` | `INFO` | Log level: `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL`. |
| `core.initial_edit_delay` | `0` | Seconds to wait before a message is marked as running. |
| `core.eval_timeout` | `0` | Time limit for code, jobs and triggers in seconds (`0` = no limit). |
| `core.shell_timeout` | `60` | Default time limit for `sh()`, `py()` and `isolated()` in seconds. |
| `core.mask_phone` | `true` | Replaces your phone number in output with a fake one. |
| `core.mask_saved_messages` | `false` | Also hides secrets and your phone number in your Saved Messages. By default they are only hidden in other chats, because only you see Saved Messages. |
| `core.pretty_output` | `true` | Shows long dictionaries and lists as indented JSON. |
| `core.confirm_dangerous` | `true` | Asks for `yes()` before destructive shell commands, `purge()` of more than 20 messages and `downloads.clear()`. Remote module installs always ask. |
| `core.max_output_kb` | `1024` | Printed output allowed per run in KB; the code is stopped above it (`0` = no limit). |
| `core.shell_max_kb` | `2048` | Output kept from `sh()`, `py()`, `isolated()` and `pip` in KB (`0` = no limit). |
| `core.max_module_kb` | `256` | Size limit for downloaded modules and imported snippets in KB (`0` = no limit). |
| `core.max_memory_mb` | `0` | Stops code run from a message when Kurpy's own memory use goes above this many MB (`0` = off). Needs Linux or the `psutil` package. Also the memory limit of `isolated()` (1024 MB when `0`). |
| `core.persist_vars` | `false` | Saves your variables automatically and loads them at startup. |
| `core.disabled_modules` | `[]` | Built-in features not to load, by file name in `kurpy/features` (for example `["web"]`). Takes effect after a restart. `upload()` and `download()` need `progress`, `update()` needs `restart`. |
| `core.log_chat` | empty | Chat that receives Kurpy's own notices (failed jobs and triggers, skipped jobs, the failure summary) and backups: a chat id such as `-1001234567890` or a `@username`. Empty means your Saved Messages. If the chat cannot be reached, Saved Messages is used instead. |
| `core.failure_digest_hours` | `0` | `0` sends a message for every failed job or trigger. A number of hours collects the failures and sends one summary that many hours after the first one (a job that is paused after repeated failures is still reported at once). |
| `core.flood_max_wait` | `60` | When Telegram asks Kurpy to slow down, waits and tries again if the wait is at most this many seconds (`0` = never wait). |
| `core.timezone` | empty | Time zone for cron schedules and times such as `daily 09:00`, for example `Europe/Istanbul` (empty = the computer's time zone). |
| `core.help_auto_delete` | `true` | Deletes help messages automatically after a delay (`help()` and `help.timer()` change it from chat). |
| `core.help_delete_after` | `60` | Seconds before a help message is deleted, from 5 to 86400. |
| `ai.provider` | `anthropic` | AI provider for `ask()` and `fix()`: `anthropic`, `openai`, `gemini` or `ollama`. For all but `anthropic` also set `ai.model`. |
| `ai.model` | `claude-sonnet-5-5` | Model name sent to the provider. |
| `ai.base_url` | empty | Custom API address, for example an OpenAI-compatible server (`https://host/v1`). |
| `ai.max_tokens` | `1500` | Maximum length of an AI answer. |
| `ai.max_context` | `6000` | Characters of the replied message sent as context (`0` = no limit). |
| `ai.memory` | `0` | How many earlier question and answer pairs of a chat `ask()` sends along (`0` = off). Kept in memory only; `ask.reset()` clears them. |
| `ai.stream` | `false` | Shows the answer of `ask()` while it is being written instead of at the end. |

`core.api_id`, `core.api_hash` and `core.proxy` cannot be shown or changed from chat; edit `data/config.yml` by hand. `core.proxy` accepts what Kurigram accepts, for example `socks5://user:pass@127.0.0.1:1080` or a mapping such as `{scheme: socks5, hostname: 127.0.0.1, port: 1080}`.

The AI commands read the key from the secret or environment variable `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `GEMINI_API_KEY` (`ollama` needs none; it uses `http://localhost:11434/v1` unless you set `ai.base_url`). Save it with `secrets.set("ANTHROPIC_API_KEY", "...")`; the message that contains the key is deleted.

### Environment variables

| Variable | Description |
| --- | --- |
| `KURPY_API_ID` | Overrides `core.api_id`. |
| `KURPY_API_HASH` | Overrides `core.api_hash`. |
| `KURPY_LANG` | Interface language (`tr` or `en`); also saved as `core.language`. |
| `KURPY_DATA` | Location of the data folder (default: `data` in the project folder, or your user data folder for an installed copy). |

## Data folder

Kurpy keeps everything it stores in `data/` (or `KURPY_DATA`). An installed copy (not a source checkout) uses `~/.local/share/kurpy` on Linux, `~/Library/Application Support/kurpy` on macOS and `%APPDATA%\kurpy` on Windows instead. The folder and the session file are given private permissions, and the folder is ignored by git. The main files:

| Path | Contents |
| --- | --- |
| `config.yml` | Settings, including your API credentials |
| `kurpy.session` | The Telegram login session |
| `kurpy.log` | The log (rotated at 512 KB) |
| `secrets.json` | Values saved with `secrets.set()` |
| `history.json`, `jobs.json`, `triggers.json`, `aliases.json`, `pending_deletions.json` | Code history, scheduled jobs, triggers, aliases and messages waiting to be deleted |
| `modules/`, `snippets/` | Your modules and snippets as `.py` files |
| `downloads/` | Files saved with `download()` |
| `workdir/` | Kurpy's working directory; relative paths in your code start here |
| `vars.pkl` | Variables saved with `vars.save()` or `core.persist_vars` |

`backup()` sends a zip of this folder to your Saved Messages (or to `core.log_chat`), and `restore()` loads such a zip back when you reply to it. It includes `config.yml` but leaves out the session, `secrets.json`, `vars.pkl`, logs, `downloads/` and `workdir/`.

## Security notes

- Kurpy runs code with the permissions of the user that started it. Anyone who can send messages from your account can run commands on that computer.
- The session file gives full access to your Telegram account. Keep the `data` folder private and never commit or share it.
- Secrets are stored as plain text in `secrets.json`. They are masked in Kurpy's output and logs, but anyone who can read the data folder can read them.
- The confirmation step (`yes()` / `no()`) catches common destructive commands. It is a safety net, not a sandbox.
- `isolated()` limits memory, CPU time and file size and uses a clean environment, but it is not a security sandbox. On Windows the limits are not applied.
- Remote modules run with full access. Read the code preview before you confirm `modules.install()` or `modules.update()`.
- `vars.load()` and `core.persist_vars` use `pickle`. Only load a `vars.pkl` file you created yourself.

## Project structure

```text
kurpy/
├── kurpy/
│   ├── __main__.py   # entry point for python -m kurpy
│   ├── main.py       # setup, login, start and shutdown
│   ├── api/          # helpers for your code and modules (kurpy.api)
│   ├── engine/       # running code, message layout, scheduler, triggers
│   ├── features/     # built-in commands, loaded as modules at startup
│   ├── i18n/         # translations and help texts (tr, en)
│   ├── storage/      # files in the data folder
│   └── system/       # paths, logging, process helpers
├── tests/
├── pyproject.toml
└── requirements.txt
```

Built-in features in `kurpy/features` and your own modules in `data/modules` are loaded the same way. Each file starts with a YAML docstring (`name`, `origin`, `priority`) and exports its commands through `__all__` or `kurpy.api.variables`.

## Troubleshooting

| Problem | Solution |
| --- | --- |
| `Kurpy requires Python 3.12 or newer` | Create the virtual environment with Python 3.12 or newer. |
| `Telegram rejected the api_id or api_hash` | Check both values in `data/config.yml` or in the environment variables. |
| `The session is invalid or has been terminated` | The session was ended from another device. Delete `data/kurpy.session` and start Kurpy again. |
| `Could not connect to the Telegram servers` | Check your internet connection and `core.proxy`. |
| `config.yml could not be read` | The file has a YAML error. Fix the line in the message and start again. |
| `The setup needs an interactive terminal` | Run `python -m kurpy` once in a terminal to log in. |
| Startup warning about an optimised crypto library | Optional: `pip install "kurigram[fast]"`. |
| A message is not run | Kurpy skips text that does not look like code, such as plain words or a single number. |
| `Edit the message again to run the code` | You edited a message that Kurpy has no record of, for example one sent while Kurpy was not running. Edit it once more to run it. |
| `update()` says Kurpy must be installed from git | `update()` runs `git pull` and only works in a git clone. |

The log is in `data/kurpy.log`. Send `log(50)` in chat to see its last lines, or set `core.log_level` to `DEBUG` for more detail.

## Contributing

Bug reports and pull requests are welcome.

```bash
pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
```

Please keep these in mind:

- User-facing text goes through `t()` and must exist in both `kurpy/i18n/locales/en` and `kurpy/i18n/locales/tr`. The tests check that keys, placeholders and help entries match.
- A new or changed command needs an entry in both `help.yml` files and in both READMEs. The command tables in the READMEs follow the built-in help.
- Keep the import order in `kurpy/__init__.py` and `kurpy/api/__init__.py`: the packages import each other while they are being initialised.

## License

MIT, derived from [TGPy](https://github.com/tm-a-t/TGPy). See [LICENSE](LICENSE).
