# Telegram → Obsidian Memo

A tiny bot that forwards messages sent to your Telegram bot into your Obsidian daily note, timestamped, under a configurable section header (default `# MEMOS`).

```
# MEMOS

- `14:32`
  An idea I had on the subway…

- `15:08`
  Reminder: send X that screenshot Wednesday
```

This is **not** an Obsidian plugin. It doesn't require Obsidian to be running. The bot reads and writes your vault's `.md` files directly, so memos are already in the file by the time you next open Obsidian.

---

## Who this is for

- Your vault lives on a local (or local-syncable: iCloud / Dropbox / Syncthing) path, not a web-only solution.
- You want to capture a thought from your phone **fast**, without opening the Obsidian app.
- You're OK running one macOS launchd service (auto-starts on login). No self-hosted server, no extra cloud.
- The bot is **private to you** — allowlist-only.

**Not for:** image / voice / file capture, two-way sync, multi-device shared inboxes. This project does one thing: text memos into today's daily note.

---

## Design choices

| Choice | Why |
|---|---|
| No Obsidian plugin | Works whether Obsidian is open or not. Memos are already in the file before you open the app. |
| Local launchd, no server | Zero server cost. Your bot token never leaves your Mac. Only active when your Mac is awake. |
| Token in `.env`, not in the plist | Easy to rotate. `.env` is gitignored. |
| Fail-closed allowlist | If you forget to add your Telegram user ID, the bot refuses to start — strangers who find the bot can't write into your vault. |
| Writes into your existing daily note | No separate inbox file; memos go straight into the daily-note workflow you already have. |

---

## How it works

```
Phone
   │
   │ send message
   ▼
Telegram servers
   │
   │ long polling
   ▼
Your Mac (launchd runs scripts/telegram_bot.py)
   │
   │ write .md file
   ▼
Obsidian vault: <daily_note_folder>/YYYY-MM-DD.md
   │
   │ appended under:
   ▼
# MEMOS
- `HH:MM`
  message text
```

- If today's daily note **doesn't exist yet**, the bot creates one. If `journal_template` in your config points at an existing Templater template inside the vault, the bot uses it (with `{{date:...}}` tokens expanded); otherwise it falls back to a minimal `date:` frontmatter.
- If today's note exists but has **no `# MEMOS` section**, the bot appends one at the end of the file.
- The section header is matched **exactly** (after trimming whitespace). Configurable to anything you want, as long as the file's actual header matches your config exactly.

**While your Mac is asleep:** Telegram queues undelivered messages on its servers for several hours. When your Mac wakes and the bot reconnects, it picks them up and writes each one under its **original** send time — into the daily note of that date. So going to bed mid-thought doesn't lose memos, and it doesn't put yesterday's late-night thoughts into today's note.

---

## Repo layout

```
.
├── .env.example
├── .gitignore
├── LICENSE
├── README.md                            (this file)
├── requirements.txt
├── config/
│   └── config.yaml.example
├── launchd/
│   └── com.user.memobot.plist.example
└── scripts/
    ├── memo_utils.py
    └── telegram_bot.py
```

---

## Install

### Prerequisites
- macOS (launchd is Apple-specific; for Linux you would adapt the persistence step to cron or systemd — not included here)
- Python 3.11 or later
- A Telegram account
- An Obsidian vault on a local-filesystem path

### 1. Clone and install dependencies

```bash
git clone https://github.com/mlyxz/telegram-to-obsidian.git
cd telegram-to-obsidian
pip install -r requirements.txt
```

### 2. Create your config

```bash
cp config/config.yaml.example config/config.yaml
```

Open `config/config.yaml` and fill in at minimum:

- `vault_path` — absolute path to your vault.
- `telegram_allowed_users` — your numeric Telegram user ID (the next step shows how to get it).

Every field has an inline comment explaining what it does.

### 3. Get your Telegram bot token and user ID

1. In Telegram, message **@BotFather** → `/newbot` → follow the prompts. It will hand you a token like `1234567:AAEx...`. Keep it secret.
2. Message **@userinfobot** with anything. It replies with your numeric user ID. This goes into `config.yaml` under `telegram_allowed_users`.

### 4. Set your bot token

```bash
cp .env.example .env
```

Edit `.env` and paste your token after `TELEGRAM_BOT_TOKEN=`.

### 5. Smoke test

```bash
python scripts/telegram_bot.py
```

In Telegram, send your bot any text message. It should reply `✓ HH:MM` and the memo should appear in today's daily note. `Ctrl+C` to stop.

If this works, move on to running it persistently.

---

## Run it persistently (macOS launchd)

```bash
cp launchd/com.user.memobot.plist.example ~/Library/LaunchAgents/com.user.memobot.plist
```

Open `~/Library/LaunchAgents/com.user.memobot.plist` and:

- Replace every `/ABSOLUTE/PATH/TO/REPO` with where you actually cloned the repo (e.g. `/Users/yourname/Developer/telegram-to-obsidian`).
- Check that `/usr/bin/python3` is the Python you installed the dependencies into. If you use pyenv, conda, or Homebrew Python, replace it with the output of `which python3`.

Validate and load:

```bash
plutil -lint ~/Library/LaunchAgents/com.user.memobot.plist
launchctl load ~/Library/LaunchAgents/com.user.memobot.plist
launchctl list | grep memobot       # expect: PID + exit code 0
```

Logs:

- stdout → `/tmp/memobot.log`
- stderr → `/tmp/memobot.error.log`

Stop / reload:

```bash
launchctl unload ~/Library/LaunchAgents/com.user.memobot.plist
launchctl load   ~/Library/LaunchAgents/com.user.memobot.plist
```

---

## Troubleshooting

**Bot doesn't reply when I message it.**

1. Allowlist: is your numeric user ID listed under `telegram_allowed_users` in `config/config.yaml`?
2. Token: does `cat .env` show a non-empty `TELEGRAM_BOT_TOKEN=...`?
3. Logs: `tail /tmp/memobot.error.log`.

**Bot refuses to start: "telegram_allowed_users is empty".**

That's the fail-closed safety check. Open `config/config.yaml`, find the `telegram_allowed_users:` line, remove the `#` in front of `- 123456789` and replace `123456789` with your real user ID. Mind the YAML indentation.

**Vault path not found.**

`vault_path` must be **absolute**. On macOS with iCloud-synced Obsidian, the path typically looks like:

```
/Users/<you>/Library/Mobile Documents/iCloud~md~obsidian/Documents/<vault-name>
```

The `~md~obsidian` portion is intentional — that's how macOS represents iCloud container paths. To get the exact value: in Finder, right-click your vault folder → Get Info → copy the "Where" field.

**Memo written, but it goes to the end of the file instead of under `# MEMOS`.**

Section matching is exact (after trimming whitespace). `## MEMOS`, `# Memos`, `# memos` will all miss. Either fix your daily-note template so the header is exactly `# MEMOS`, or change `memo_section_header` in `config.yaml` to match what your notes actually contain.

**`launchctl load` reports `Load failed: 5: Input/output error`.**

Usually a bad path or a syntax error in the plist. Run:

```bash
plutil -lint ~/Library/LaunchAgents/com.user.memobot.plist
ls -l /usr/bin/python3                                # or your actual python path
ls -l /ABSOLUTE/PATH/TO/REPO/scripts/telegram_bot.py  # the path you wrote into the plist
```

All three must succeed before `launchctl load` will work.

**My Mac was asleep — did I lose messages?**

No. Telegram caches undelivered messages on its servers for several hours. When the bot reconnects, it processes them in order and writes each one under its **original** send time. A memo sent at 23:50 while the Mac was asleep still lands in that day's note, not the next day's.

---

## Security notes

- **Never commit `.env`.** The bot token is equivalent to write access to your vault. Anyone who has the token (plus your bot's username, which is discoverable on Telegram) can send arbitrary messages that get written into your vault. This repo's `.gitignore` excludes `.env`; don't override that.
- **Don't put the token in the plist either.** This repo's plist example deliberately omits `EnvironmentVariables`. The script reads from `.env`. Keeping the token in one place means rotation is one edit, not many.
- **Rotate immediately on leak.** Message @BotFather → `/revoke`. The old token dies instantly. Generate a new one, update `.env`, restart the service.
- **Keep `telegram_allowed_users` real.** The fail-closed check refuses to start with an empty list, but it doesn't stop you from typing in a placeholder ID and forgetting. Put your actual numeric ID in.
- **Text only.** The bot rejects photos, voice, documents, and stickers. This is intentional — text is bounded and predictable; arbitrary attachment handling has many more ways to write files outside the vault.

---

## Limits

Stated up front so there's no confusion:

- No image / voice / video / file capture.
- No two-way sync. Edits in Obsidian do not propagate back to Telegram.
- One Mac at a time. Don't run two copies of the bot against the same token — both will fight over messages.
- Not real-time when the Mac is asleep. Messages queue at Telegram and land when the Mac wakes.
- Local-filesystem vault only. Vault paths inside Obsidian Sync's remote-only mode or other network-only setups will not work.

If you need any of those, an Obsidian plugin such as Telegram Sync, or Obsidian Sync itself, is probably a better fit.

---

## License

[MIT](LICENSE).
