# Telegram Remove Chat Automatic

Telegram Cleanup Assistant is a local Python utility for cleaning up a personal
Telegram account. It can preview targeted dialogs, delete private chats, leave
groups/channels, and skip groups/channels that you own by default.

This tool uses Telegram's user API through Telethon. It is intended for your own
account only.

## Features

- Dry-run mode by default.
- Delete private chat history.
- Optionally revoke private chat history for both sides when Telegram allows it.
- Leave groups and channels you do not own.
- Skip groups/channels you created unless `--include-owned` is used.
- Skip Saved Messages unless `--include-saved` is used.
- Multi-pass cleanup with a final remaining-dialog report.
- Windows helper scripts for PowerShell and Command Prompt.

## Setup

Create an API app at <https://my.telegram.org/apps>, then copy your `api_id` and
`api_hash`.

```powershell
python -m pip install -r requirements.txt
```

Optional but recommended: copy `.env.example` to `.env`, then fill:

```env
TELEGRAM_API_ID=123456
TELEGRAM_API_HASH=your_api_hash_here
TELEGRAM_PHONE=+6281234567890
```

If `.env` is missing, the script asks for credentials at runtime. Never commit
your `.env` file or `.session` files.

## Preview Without Deleting

```powershell
python .\telegram_cleanup.py
```

Preview only the first 10 dialogs:

```powershell
python .\telegram_cleanup.py --limit 10
```

## Run Cleanup

One-command cleanup on PowerShell:

```powershell
.\run_delete_all.ps1
```

One-command cleanup on Command Prompt:

```cmd
run_delete_all.bat
```

The helper command does this:

- Deletes private chats.
- Uses `--revoke-private` so Telegram deletes private history for both sides
  when allowed.
- Leaves groups/channels owned by other people.
- Skips groups/channels that you created.

Manual delete mode:

```powershell
python .\telegram_cleanup.py --delete
```

Lewati prompt konfirmasi manual:

```powershell
python .\telegram_cleanup.py --delete --yes
```

Delete only private chats and request both-side deletion when possible:

```powershell
python .\telegram_cleanup.py --scope private --revoke-private --delete
```

## Options

Available scopes:

- `all`
- `private`
- `groups`
- `channels`

Useful flags:

- `--delete`: perform real cleanup.
- `--yes`: skip the final confirmation prompt.
- `--revoke-private`: request both-side deletion for private chats.
- `--include-saved`: include Saved Messages.
- `--include-owned`: include groups/channels you created.
- `--passes 3`: repeat cleanup passes. Default is `3`.
- `--delay 1.0`: delay between delete/leave requests.

## Safety Notes

- This is destructive. Export important Telegram data first.
- Private chats can reappear if the other person messages you again. Block the
  user separately if you want to prevent future messages.
- Leaving groups/channels removes your membership from groups/channels you do
  not own.
- Telegram may rate-limit large cleanups; the script waits on flood limits.
- `.env`, `*.session`, and `*.session-journal` are ignored by `.gitignore`.
