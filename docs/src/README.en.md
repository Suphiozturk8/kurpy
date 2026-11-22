English | [Türkçe](README.tr.md)

# Kurpy

Kurpy is a Telegram userbot that runs the Python code you write in your own messages. Send or edit a message that contains code, and Kurpy rewrites it to show the code, its output and the result in the same message.

> **Status:** Kurpy is under active development (version 1.1.2). Commands and settings may still change between versions.

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Installation](#installation)
- [First run](#first-run)
- [Usage](#usage)
- [Command reference](#command-reference)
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

Message rules:

| Write | Effect |
| --- | --- |
| `code;` | Runs the code but hides the result. |
| `# raw`, `# file`, `# saved` on the last line | Sends the output as a plain message, as a file, or to Saved Messages. |
| `// text` | Sends the text without running it. |
| `cancel()` / `iptal()` | Cancels the Kurpy message you reply to (or the latest one) and ignores it from then on. |
| `stop()` / `durdur()` | Stops running code. |
| `expression.await` | A shortcut for `await expression`. |

Names you can use in your code: `msg` (the current message), `orig` (the message you replied to), `client` (the Kurigram client), `ctx`, `exc` (the last error), `_`, `__`, `___` (the last results) and `Out` (the result history).

Output longer than 3000 characters is sent as `output.txt`, with a short preview in the message. Send `help()` in any chat for the built-in help, or `help("topic")` for one category or command.

## Command reference

These tables are the same as the built-in help (`help()`).

<details>
<summary><b>Basics</b>: Running code and message rules</summary>

| Command | Description |
| --- | --- |
| `<code>` | Send or edit a message with Python code. The value of the last expression is shown. |
| `<code>;` | Prevents the result from being shown. To redirect the output add # raw (plain message), # file (file) or # saved (Saved Messages) as a comment on the last line. |
| `// <text>` | Sends the message without running it. |
| `cancel()` | Cancels the Kurpy message you replied to (or the latest one) and ignores it. iptal() also works. Plain text without parentheses is not treated as a command. |
| `stop()` | Stops running code. durdur() also works. |
| `<expression>.await` | A shortcut for await. |

</details>

<details>
<summary><b>Variables</b>: Objects available in your code</summary>

| Command | Description |
| --- | --- |
| `msg` | The message the code is in. |
| `orig` | The message you replied to. None if there is no reply. |
| `client` | The Kurigram client. |
| `ctx` | Context: ctx.msg, ctx.is_module, ctx.is_manual_output. |
| `exc` | The last error. None if there is none. |

</details>

<details>
<summary><b>Commands</b>: Built-in functions</summary>

| Command | Description |
| --- | --- |
| `ping()` | Shows that Kurpy is running, with its version. |
| `help(topic)` | Shows this help. |
| `run()` | Runs the code in the message you replied to. |
| `restart(message)` | Restarts Kurpy. |
| `update()` | Downloads the latest version and restarts. Works only with a git installation. |

</details>

<details>
<summary><b>Tools</b>: System, chat and file actions</summary>

| Command | Description |
| --- | --- |
| `sh(command)` | Runs a terminal command and shows its output. The command is stopped if it runs too long. |
| `sysinfo()` | Shows system, Python, memory, disk and uptime information. |
| `info(target)` | Shows the IDs of the chat, the message and its sender. Reply to a message to inspect that one. With a target, shows that user or chat. |
| `purge(count, chat)` | Deletes the given number of your latest messages in this chat or the given chat (up to 200). |
| `upload(path, caption, delete, chat)` | Sends a file from the computer to this chat or the given chat. In scheduled jobs pass chat. |
| `download(message, name)` | Downloads the media of the message you replied to, or of the given message, into data/downloads. |
| `downloads()` | Lists downloaded files. Files are in the data/downloads folder. |
| `downloads.remove(index)` | Deletes the given file. Pass its index or file name. |
| `downloads.clear()` | Deletes all downloaded files. |

</details>

<details>
<summary><b>Management</b>: History, snippets, settings, log and backup</summary>

| Command | Description |
| --- | --- |
| `history()` | Lists the code you ran last. Previous results are in Out (for example Out[-1]). |
| `snippets()` | Lists saved snippets. Snippets run only when you call them. |
| `snippets.save(name, code)` | Saves code as a snippet. Without code, the replied message is used. |
| `snippets.run(name, *args)` | Runs a saved snippet. Extra arguments arrive in the code as args and kwargs. |
| `snippets.show(name)` | Shows the code of a snippet. |
| `snippets.remove(name)` | Deletes a snippet. |
| `snippets.export(name)` | Sends the snippet as a .py file. Without a name it zips all of them. |
| `snippets.load()` | Imports snippets from the .py or .zip file you reply to. |
| `settings(key, value)` | Shows or changes settings. API credentials cannot be changed. |
| `settings.edit()` | Lets you edit settings step by step with a numbered list. |
| `log(lines)` | Shows the last lines of the Kurpy log (up to 5000). |
| `alias()` | Lists aliases. An alias is your own function: typing name() runs its code. |
| `alias.add(name, code)` | Adds or updates an alias. Without code, the replied message is used. Arguments arrive in the args list inside the code. |
| `alias.remove(name)` | Deletes an alias. |
| `alias.show(name)` | Shows the code of an alias. |
| `every()` | Lists scheduled jobs. Jobs carry on where they left off when Kurpy is stopped and started again. |
| `every.add(name, interval, code)` | Adds a job that runs code at an interval or on a cron schedule. Without code the replied message is used. Its output is not shown; write code that sends a message. In the code, `chat` is the id of the chat the job was added in (`msg` does not exist in jobs). |
| `every.remove(name)` | Deletes a job. |
| `every.pause(name)` | Pauses a job. |
| `every.resume(name)` | Resumes a paused job. |
| `every.show(name)` | Shows the state, run count and last error of a job. |
| `every.run(name)` | Runs a job once right now and shows its output. The schedule is not changed. |
| `backup()` | Zips settings, modules and snippets and sends them to your Saved Messages. The session file is not included. |

</details>

<details>
<summary><b>Modules</b>: Persistent code that runs at every startup</summary>

| Command | Description |
| --- | --- |
| `modules()` | Lists modules. |
| `modules.add(name, code)` | Saves code as a module. Without code, the replied message is used. |
| `modules.remove(name)` | Deletes a module. |
| `modules.share(name)` | Sends the module to the chat as a .py file. The recipient can reply to the file and run modules.add(). |
| `modules.install(source)` | Installs a module from a GitHub repo (user/repo) or a .py address. A code preview is shown; confirm with yes(). |
| `modules.update()` | Updates modules installed remotely. If anything changed, confirm with yes(). |

</details>

<details>
<summary><b>Output and variables</b>: Images, tables, variables and result history</summary>

| Command | Description |
| --- | --- |
| `show(object)` | Shows an object richly: image, matplotlib figure, table or JSON. |
| `plot(x, y)` | Draws a chart and sends it as an image. With no arguments it sends the current matplotlib figure. |
| `trace()` | Sends the full trace of the last error as traceback.txt. |
| `vars()` | Lists your own variables with type, size and preview. With an argument it works like Python vars. |
| `vars.remove(name)` | Removes a variable. |
| `vars.clear()` | Removes all user variables. |
| `vars.save()` | Saves variables to disk. When core.persist_vars is on they are saved automatically and loaded at startup. |
| `vars.load()` | Loads saved variables. |
| `Out[n]` | Result history. Out[3] is result number 3, Out[-1] the latest. _ , __ and ___ are the last three results. |

</details>

<details>
<summary><b>Developer tools</b>: Installing packages, code checks, timing and inspection</summary>

| Command | Description |
| --- | --- |
| `pip(package)` | Installs a package. It is suggested when a module is missing. |
| `pip.list(query)` | Lists installed packages. |
| `pip.remove(package)` | Removes a package. |
| `check(code)` | Checks syntax and undefined names without running. Without code the replied message is used. |
| `fmt(code)` | Formats code with ruff or black and shows it. Without code the replied message is used. |
| `timeit(code)` | Measures the time of code or a function. |
| `profile(code)` | Profiles code and shows the slowest calls. |
| `doc(object)` | Shows the signature, documentation, location and source code. |
| `inspect(object)` | Lists the fields and methods of an object. The functions of the Python inspect module also work. |
| `progress(count, total)` | Shows a live progress bar in the message. |
| `progress_callback(label)` | Returns a function usable as Pyrogram's progress parameter. download() and upload() use it. |
| `track(items)` | Shows a progress bar in a loop. Also works with async for. |

</details>

<details>
<summary><b>Working environment</b>: Directory, virtual environment and isolated runs</summary>

| Command | Description |
| --- | --- |
| `cd(path)` | Changes the persistent working directory for sh(), py() and upload(). With no argument it shows the current one. |
| `cwd()` | Returns the working directory. |
| `venv(path)` | Activates a virtual environment. sh(), py() and pip() use it. With no argument it shows the state. |
| `venv.off()` | Deactivates the virtual environment. |
| `venv.new(path)` | Creates a new virtual environment and activates it. |
| `py(code)` | Runs code in a separate Python process (with the active virtual environment). Without code the replied message is used. |
| `isolated(code)` | Runs code with memory, CPU and file limits, in a temporary folder with a clean environment. It cannot reach Kurpy variables. |

</details>

<details>
<summary><b>Network and AI</b>: HTTP, translation, shortening, QR and AI</summary>

| Command | Description |
| --- | --- |
| `http.get(url)` | Sends an HTTP request and returns a response with status, text and json(). |
| `http.post(url, json=...)` | Sends a POST request. |
| `fetch(url)` | Fetches the content of a URL as text. JSON is pretty-printed. |
| `tr(text, to)` | Translates text. Without a language the interface language is used. |
| `short(url)` | Shortens a URL. |
| `qr(text)` | Sends a QR code image. Needs the qrcode package. |
| `ask(question)` | Asks the AI. If you reply to a message it becomes the context. The key must be in secrets as ANTHROPIC_API_KEY or OPENAI_API_KEY. |
| `fix()` | Shows the last error and its code to the AI and asks for the cause and a fix. |

</details>

<details>
<summary><b>Safety</b>: Secrets and the confirmation step</summary>

| Command | Description |
| --- | --- |
| `secrets()` | Lists the names of saved secrets. A value is read as secrets.NAME in code and is masked in output. |
| `secrets.set(name, value)` | Saves a secret and deletes the message that contains the value. |
| `secrets.get(name)` | Returns a secret. |
| `secrets.remove(name)` | Removes a secret. |
| `yes()` | Runs the destructive action that is waiting for confirmation (rm -rf, a long purge, a remote module install). |
| `no()` | Cancels the action that is waiting for confirmation. |

</details>

<details>
<summary><b>Triggers</b>: Code that runs on incoming messages</summary>

| Command | Description |
| --- | --- |
| `on()` | Lists triggers. Triggers run code on incoming messages; in the code msg is the triggering message. |
| `on.message(name, pattern, code)` | Runs code on an incoming message whose text matches the regular expression. In the code match is the match. |
| `on.mention(name, code)` | Runs code on an incoming message that mentions you. |
| `on.reply(name, code)` | Runs code when someone replies to your message. |
| `on.remove(name)` | Removes a trigger. |
| `on.pause(name)` | Pauses a trigger. |
| `on.resume(name)` | Resumes a trigger. |
| `on.show(name)` | Shows the state and last error of a trigger. |

</details>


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
| `core.pretty_output` | `true` | Shows long dictionaries and lists as indented JSON. |
| `core.confirm_dangerous` | `true` | Asks for `yes()` before destructive shell commands, `purge()` of more than 20 messages and `downloads.clear()`. Remote module installs always ask. |
| `core.max_output_kb` | `1024` | Printed output allowed per run in KB; the code is stopped above it (`0` = no limit). |
| `core.shell_max_kb` | `2048` | Output kept from `sh()`, `py()`, `isolated()` and `pip` in KB (`0` = no limit). |
| `core.max_module_kb` | `256` | Size limit for downloaded modules and imported snippets in KB (`0` = no limit). |
| `core.max_memory_mb` | `0` | Stops code run from a message when Kurpy's own memory use goes above this many MB (`0` = off). Needs Linux or the `psutil` package. Also the memory limit of `isolated()` (1024 MB when `0`). |
| `core.persist_vars` | `false` | Saves your variables automatically and loads them at startup. |
| `core.disabled_modules` | `[]` | Built-in features not to load, by file name in `kurpy/features` (for example `["web"]`). Takes effect after a restart. `upload()` and `download()` need `progress`, `update()` needs `restart`. |
| `ai.provider` | `anthropic` | AI provider for `ask()` and `fix()`: `anthropic` or `openai`. |
| `ai.model` | `claude-sonnet-5-5` | Model name sent to the provider. |
| `ai.base_url` | empty | Custom API address, for example an OpenAI-compatible server (`https://host/v1`). |
| `ai.max_tokens` | `1500` | Maximum length of an AI answer. |
| `ai.max_context` | `6000` | Characters of the replied message sent as context (`0` = no limit). |

`core.api_id`, `core.api_hash` and `core.proxy` cannot be shown or changed from chat; edit `data/config.yml` by hand. `core.proxy` accepts what Kurigram accepts, for example `socks5://user:pass@127.0.0.1:1080` or a mapping such as `{scheme: socks5, hostname: 127.0.0.1, port: 1080}`.

The AI commands read the key from the secret or environment variable `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`. Save it with `secrets.set("ANTHROPIC_API_KEY", "...")`; the message that contains the key is deleted.

### Environment variables

| Variable | Description |
| --- | --- |
| `KURPY_API_ID` | Overrides `core.api_id`. |
| `KURPY_API_HASH` | Overrides `core.api_hash`. |
| `KURPY_LANG` | Interface language (`tr` or `en`); also saved as `core.language`. |
| `KURPY_DATA` | Location of the data folder (default: `data` in the project folder). |

## Data folder

Kurpy keeps everything it stores in `data/` (or `KURPY_DATA`). The folder is created with private permissions and is ignored by git. The main files:

| Path | Contents |
| --- | --- |
| `config.yml` | Settings, including your API credentials |
| `kurpy.session` | The Telegram login session |
| `kurpy.log` | The log (rotated at 512 KB) |
| `secrets.json` | Values saved with `secrets.set()` |
| `history.json`, `jobs.json`, `triggers.json`, `aliases.json` | Code history, scheduled jobs, triggers and aliases |
| `modules/`, `snippets/` | Your modules and snippets as `.py` files |
| `downloads/` | Files saved with `download()` |
| `workdir/` | Kurpy's working directory; relative paths in your code start here |
| `vars.pkl` | Variables saved with `vars.save()` or `core.persist_vars` |

`backup()` sends a zip of this folder to your Saved Messages. It includes `config.yml` but leaves out the session, `secrets.json`, `vars.pkl`, logs, `downloads/` and `workdir/`.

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
