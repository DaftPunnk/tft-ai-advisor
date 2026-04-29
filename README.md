# TFT AI Advisor

A real-time AI coach for Teamfight Tactics. Press a hotkey, and Claude's vision model reads your current game state and shows tactical advice in an overlay window — no alt-tabbing, no stats sites, no interruption to your game.

## Motivation

TFT has a steep learning curve: economy management, trait synergies, item priorities, and a meta that shifts every patch. Existing tools (lolchess, MetaTFT) require leaving the game to look things up. I wanted something that meets you where you are — glance at the overlay, get a call, keep playing.

This is also a personal experiment: how far can you get building a useful game assistant with a general-purpose vision model and ~one file of Python?

## Demo

![Demo](demo.gif)

## How It Works

```
  ┌─────────┐   F9    ┌──────────────┐   screenshot   ┌──────────────┐
  │  Player │────────▶│ keyboard hook│───────────────▶│ mss capture  │
  └─────────┘         └──────────────┘                └──────┬───────┘
                                                             │
                                                             ▼
  ┌──────────────┐    advice text   ┌──────────────────────────────┐
  │ PyQt5 overlay│◀─────────────────│ Claude Opus 4.7 via agent-sdk│
  └──────────────┘                  └──────────────────────────────┘
```

One screenshot, one vision call, one overlay update. That's the whole loop.

## Tech Stack

- **Python 3.10+**
- **claude-agent-sdk** — agent runtime
- **Claude Opus 4.7** — vision + reasoning
- **mss** — fast screen capture
- **PyQt5** — frameless always-on-top overlay
- **keyboard** — global hotkeys

## Installation

This project uses `claude-agent-sdk`, which authenticates through the **Claude Code CLI**. No API key or Anthropic Console billing is required — any Claude Pro or Max subscription works.

### 1. Install Claude Code CLI

Requires Node.js 18+.

```bash
npm install -g @anthropic-ai/claude-code
```

Then log in once:

```bash
claude
```

On first run it opens a browser to authenticate with your Anthropic account. Pick the subscription option (not the API key option).

### 2. Install Python dependencies

Requires Python 3.10+.

```bash
pip install claude-agent-sdk mss PyQt5 keyboard
```

### 3. Clone and run

```bash
git clone <repo>
cd TFT_AI
python tft_advisor.py
```

The SDK picks up your Claude Code credentials automatically — no environment variables to set.

> **Display note:** screen-capture regions are hardcoded for **2560×1440**. Other resolutions will read the wrong part of the screen until the coordinates in `tft_advisor.py` are adjusted.

## Usage

Launch the script, then in-game:

| Hotkey | Action           |
| ------ | ---------------- |
| F9     | Request advice   |
| F7     | Start recording  |
| F8     | Stop recording   |
| F10    | Quit             |

The overlay appears in the top-right and stays out of the way until you ask for advice.

## Known Limitations

This is an MVP. Real issues you'll hit:

- **Latency: 3–8 seconds.** Sometimes a round ends before advice lands.
- **Unit misidentification.** Opus occasionally confuses visually similar champions or misreads gold totals. Sold slots and empty slots are sometimes misclassified. See `BUG_LOG.md` for recorded cases.
- **Hardcoded for 2560x1440.** Other resolutions will capture the wrong region.
- **Single-file script.** No tests, no config file, no packaging.

## Roadmap (next 2 weeks)

- Switch to Claude Sonnet + downscale screenshots + trim prompt → target <3s round-trip.
- Review `BUG_LOG.md` misidentification patterns and add targeted prompt guardrails (e.g. explicit sold-slot handling, gold-digit disambiguation).

That's it. No grand plans beyond those two.

## Acknowledgments

Architecture, product decisions, and prompt design by me. Code implementation was pair-programmed with Claude Code — it's a good fit for single-developer tool projects like this one.
