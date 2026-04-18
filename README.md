# Podcast Video Clipper

Automatically cuts viral clips from podcast MP4 files, with word-by-word animated captions, ready for TikTok and Instagram Reels.

## What it does

1. Transcribes the full audio with OpenAI Whisper (local, free, no API key)
2. Sends the transcript to Claude, which finds the best viral moments
3. Cuts each clip from the original video with ffmpeg
4. Burns in animated word-by-word captions (current word turns yellow)
5. Crops to vertical 9:16 (1080×1920) for Reels/TikTok

---

## Setup

### 1. Install Python dependencies

```bash
pip install openai-whisper anthropic
```

### 2. Install ffmpeg (Windows)

1. Download the latest build from https://ffmpeg.org/download.html (e.g. the "Windows builds by BtbN")
2. Extract the zip somewhere (e.g. `C:\ffmpeg`)
3. Add `C:\ffmpeg\bin` to your system PATH:
   - Search for "Environment Variables" in the Start menu
   - Under "System variables", find `Path` → Edit → New → paste `C:\ffmpeg\bin`
4. Open a new terminal and verify: `ffmpeg -version`

### 3. Set your Anthropic API key

```bat
set ANTHROPIC_API_KEY=your_key_here
```

To make it permanent, add it as a system environment variable (same dialog as PATH above).

---

## Usage

```bash
python clipper.py my_podcast.mp4
```

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--output-dir` | `./clips` | Folder to save clips |
| `--whisper-model` | `base` | `tiny` / `base` / `small` / `medium` |
| `--min-score` | `7` | Minimum viral score (1–10) to include a clip |
| `--max-clips` | `10` | Maximum number of clips to produce |

### Examples

```bash
# Basic usage
python clipper.py podcast.mp4

# Custom output folder, stricter score threshold
python clipper.py podcast.mp4 --output-dir ./output --min-score 8 --max-clips 5

# Slower but more accurate transcription
python clipper.py podcast.mp4 --whisper-model small
```

---

## Output

```
clips/
  clip_01_short_title_here.mp4
  clip_02_another_title.mp4
  ...
  summary.json       ← all clip metadata (title, score, hook, reason, timestamps)
```

---

## Troubleshooting

| Error | Fix |
|-------|-----|
| `ffmpeg not found` | Add ffmpeg/bin to PATH and restart terminal |
| `ANTHROPIC_API_KEY not set` | Run `set ANTHROPIC_API_KEY=your_key` |
| Whisper is slow | Use `--whisper-model tiny` for speed |
| No clips found | Lower `--min-score` (try 6) or check that the video has clear speech |
| Black bars on output | Normal if source is already close to 9:16; ffmpeg crops the center |
