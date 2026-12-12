# SwarLekh

Hotkey-driven voice dictation for Windows: press a combo, speak, and get
clean text (or well-structured notes) pasted at your cursor — powered by
Groq for both transcription (Whisper) and cleanup (GPT-OSS 20B).

## What it does

Say **"transcribe"** or **"voice dictation"** at the start of what you say
for word-for-word cleanup: filler words, false starts, and exact repetition
are removed and punctuation is added, but grammar is left exactly as
spoken and nothing is paraphrased. Say **"take notes"** instead to have a
rambling stream of thoughts turned into a compact plain-text bullet list —
a heading appears only over two or more points on the same subject, and
single points are listed first. Each point keeps your exact wording,
nothing is summarized or blended together. If you forget the trigger
phrase, it defaults to transcribe mode. For example, "take notes, book the
lab, the laser needs a new mount, the mount has to fit the old table" gives
something like:

```
- Book the lab.

Laser mount:
- The laser needs a new mount.
- The mount has to fit the old table.
```

If you take something back out loud ("the battery, no, not battery, the
cell is the power"), only what you meant is typed: "The cell is the
power." This works best with a clear cue such as "no, not …", "no wait"
or "sorry, I mean".

A misheard or garbled word is kept exactly as transcribed rather than
"corrected" to something that merely sounds plausible, and a genuinely
unclear segment is flagged with `[UNCLEAR]` rather than guessed at. Times,
numbers, and currency amounts are converted to a consistent format
(24-hour time, digits, `$`/`€`/`£`) using fixed rules rather than left to
the AI to guess.

## Installation

You'll need a free Groq API key (console.groq.com) — you'll be prompted
for it on first launch. The free plan's per-minute and per-day limits apply
(see your account's limits page).

### Option A — one-click installer

> **Note:** release v1.0.0 (September 2026) still uses Mistral for cleanup,
> which no longer offers free API access, so it asks for a second key and
> pastes the raw transcript without one. Until a newer release is published,
> use Option B or C.

1. Download `SwarLekh-Setup.exe` from the
   [latest release](https://github.com/badhan-kv/SwarLekh/releases/latest).
2. Run it. No admin rights needed, no Python required. It installs to
   your user profile, adds a Start Menu entry, and offers optional
   Desktop and "launch at login" shortcuts.
3. Launch SwarLekh from the Start Menu.

**Uninstalling**: run the uninstaller from Add/Remove Programs. Your
saved hotkey, save location, and dictation history survive a reinstall.

### Option B — from source (Python required)

```
pip install -r requirements.txt
python tray.py
```

A small window pops up asking for your API key the first time. To have
SwarLekh start automatically, create a shortcut pointing at `pythonw.exe`
(not `python.exe`) with argument `tray.py`, and place it in
`%APPDATA%\Microsoft\Windows\Start Menu\Programs\` (for Start Menu
access) and/or its `Startup\` subfolder (to auto-start at login).

### Option C — build the standalone exe yourself

```
pip install -r requirements.txt -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1
```
This builds the exe with Nuitka and then the installer (requires
[Inno Setup 6](https://jrsoftware.org/isinfo.php)); the installer lands in
`installer_output\`.

## Using it

Tap your hotkey (**Ctrl+Win** by default) to toggle recording on/off
hands-free, or hold it to record only while held (push-to-talk). Clicking
the tray icon does the same as a quick tap. Change the hotkey any time via
the tray menu's **"Change hotkey..."** — press and hold your desired
combination, release, and it's saved immediately.

The tray icon shows the state: **indigo** = idle, **red** = recording,
**amber with a ring** = transcribing/cleaning up. If the cleanup step fails
(rate limit, network), the raw transcript is pasted instead and a
notification explains why; a recording with no speech also shows a
notification. Diagnostics (with timestamps) go to
`%LOCALAPPDATA%\SwarLekh\swarlekh.log`.

Other tray menu options: **"Edit API Key..."** to update your Groq
key, and **"Change save location..."** to choose where transcripts are
saved.

## Where your data lives

- **API key**: Windows Credential Manager, never a plaintext file. Each
  Windows account's key is private to that login. View or remove it
  under Control Panel → Credential Manager → Windows Credentials → entries
  named "SwarLekh".
  If you upgraded from a version that used Mistral, its stored key is no
  longer used and you can delete that entry.
- **Settings** (hotkey, save location): `%LOCALAPPDATA%\SwarLekh\config.json`.
- **Dictation history**: saved locally as JSON records, kept for 30 days
  by default, in the folder you choose (or a default `history/` folder).
- Nothing is uploaded anywhere except Groq's API: the
  audio for transcription, then the transcript for cleanup.

## Privacy & security notes

- The key is sent only as an `Authorization` header to Groq's official
  API endpoints over HTTPS — never logged or written anywhere else.
- The clipboard briefly holds your dictated text to paste it, then is
  restored to whatever it held before — dictated text doesn't linger in
  Windows Clipboard History or Cloud Clipboard sync.
- A rejected API key is cleared automatically rather than retried
  indefinitely, and you'll simply be prompted again.
- Dependencies are version-pinned for reproducible installs.
- The global hotkey listener only tracks which keys are currently held, to
  detect your combo — it does not log or store keystrokes anywhere.

## Known limitations

- The hotkey → microphone → paste flow requires a live desktop session
  (it can't run in a headless environment).
- Cleanup depends on a language model and can get things wrong:
  - a correction phrased with "scratch that" may come out garbled;
  - notes mode may put two points about the same subject apart;
  - the check for dropped words does not notice a dropped repeat of words
    that appear elsewhere in the same dictation.
- Groq's free plan limits how much you can dictate per minute and per day.
  Over the limit, cleanup is skipped and the raw transcript is pasted; if
  transcription itself is limited, the dictation fails with a notification.
- When cleanup is skipped, times and amounts are pasted as transcribed.

## Development

```
pip install -r requirements.txt -r requirements-build.txt
python -m pytest -q
python tools/cleanup_live_check.py
```

`cleanup_live_check.py` sends fixed test sentences to Groq with your stored
key and prints the cleaned results; use it after changing a prompt or model
(`--help` lists the options).

## Planned / possible future features

- A phone/mobile client — the transcription/cleanup pipeline itself is
  plain Python with no Windows-specific code, so it could be reused by a
  client on another platform.

## License

Copyright (c) 2026 Khushaldas Vasant Badhan. All rights reserved.
