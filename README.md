# TFT AI Advisor

[English](README.md) | [中文](README.zh.md)

A real-time AI coach for Teamfight Tactics. Press a hotkey, and Claude's vision model reads your current game state, retrieves relevant champion and trait data from a local vector database, and shows tactical advice in an overlay window.

## Motivation

TFT has a steep learning curve: economy management, trait synergies, item priorities, and a meta that shifts every patch. Existing tools (lolchess, MetaTFT) require leaving the game to look things up. I wanted something that meets you where you are — glance at the overlay, get a call, keep playing.

This is also a personal experiment: how far can you get building a useful game assistant with a general-purpose vision model and ~one file of Python?

## Demo

![Demo](demo.gif)

## How It Works

```
ONLINE (per F9 press):

  ┌─────────┐   F9    ┌──────────────┐   screenshot   ┌──────────────┐
  │  Player │────────▶│ keyboard hook│───────────────▶│ mss capture  │
  └─────────┘         └──────────────┘                └──────┬───────┘
                                                             │
                                       top-K chunks          ▼
                          ┌──────────────┐         ┌──────────────────┐
                          │  ChromaDB    │────────▶│ Claude Haiku 4.5 │
                          │  retrieval   │         │ (vision + RAG)   │
                          └──────────────┘         └────────┬─────────┘
                                                            │ advice text
                                                            ▼
                                                   ┌──────────────┐
                                                   │ PyQt5 overlay│
                                                   └──────────────┘

OFFLINE (built once, persisted to disk):

  ┌─────────────────────┐  fetch   ┌──────────────┐    embed    ┌──────────────┐
  │ Riot API +          │─────────▶│ JSON chunks  │────────────▶│ all-MiniLM-  │
  │ CommunityDragon CDN │          │ (champs +    │             │ L6-v2        │
  └─────────────────────┘          │  traits)     │             └──────┬───────┘
                                   └──────────────┘                    │
                                                                       ▼
                                                              ┌────────────────┐
                                                              │  ChromaDB      │
                                                              │  (data/chroma) │
                                                              └────────────────┘
```

One screenshot, one vector lookup, one vision call, one overlay update. That's the whole loop.

## Why RAG?

The v1 pipeline was vision-only: hand a screenshot to Claude and ask "what should I do?" That works for general TFT advice, but Claude doesn't know the S17-specific details — what numerical bonuses each trait gives at 2/4/6 breakpoints, how the eight Stargazer constellation variants differ, which trait combinations are commonly played together.

v2 adds a retrieval layer: champion and trait data fetched from Riot's API + CommunityDragon, chunked into short text records, embedded with `sentence-transformers`, and stored in a local ChromaDB collection. Before each vision call, top-K relevant chunks get pulled into the prompt as reference.

**Engineering tradeoff:** the current implementation queries ChromaDB once at startup with a broad query and caches the result, instead of querying per-press based on what the screenshot contains. The cached approach keeps latency predictable; a per-press dynamic query would be more precise but adds another round-trip before the vision call. That's a v3 problem.

## Tech Stack

- **Python 3.10+**
- **claude-agent-sdk** — agent runtime
- **Claude Haiku 4.5** — vision + reasoning
- **sentence-transformers** (`all-MiniLM-L6-v2`) — text embeddings for the knowledge base
- **ChromaDB** — local persistent vector database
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
pip install sentence-transformers chromadb
```

### 3. Build the knowledge base

Fetch S17 champion/trait data from Riot and CommunityDragon, then embed it into ChromaDB. Run these once (and re-run after a patch):

```bash
python scripts/fetch_riot_data.py    # writes data/champions_s17.json, traits_s17.json
python scripts/build_knowledge.py    # embeds + persists to data/chroma_db/
```

ChromaDB persists to `data/chroma_db/`. After this step the advisor reads from disk on startup — you don't need to rebuild unless the data changes.

### 4. Clone and run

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

- **Latency: 10–15 seconds.** RAG retrieval + a vision call on a 2560×1440 screenshot is not fast. Sometimes a round ends before advice lands.
- **RAG context is a cached broad query**, not a per-screenshot lookup. Whatever's in the prompt was decided at startup; it doesn't adapt to what's actually on screen this round.
- **Chunks are metadata-only.** Each record currently holds name / cost / traits — no detailed trait effects, no item stats, no constellation variants. So even when retrieval picks the right chunks, the model doesn't get much it couldn't already guess.
- **Unit misidentification.** Claude occasionally confuses visually similar champions or misreads gold totals. Sold slots and empty slots are sometimes misclassified. See `BUG_LOG.md` for recorded cases.
- **Hardcoded for 2560x1440.** Other resolutions will capture the wrong region.
- **Single-file script.** No tests, no config file, no packaging.

## Roadmap (next 2 weeks)

- Review `BUG_LOG.md` misidentification patterns and add targeted prompt guardrails (e.g. explicit sold-slot handling, gold-digit disambiguation).
- **Enrich chunks**: add detailed trait effects per breakpoint, Stargazer constellation variants, and item stat data. The retrieval layer is only as useful as the records it returns.
- **Dynamic per-press RAG query**: after the screenshot is parsed, build a query from the detected champions/traits and re-hit ChromaDB before the vision call, instead of relying on the startup-cached context.

That's it. No grand plans beyond those.

## Acknowledgments

Architecture, product decisions, and prompt design by me. Code implementation was pair-programmed with Claude Code — it's a good fit for single-developer tool projects like this one.
