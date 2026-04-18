# Podcast Clipper – Claude Code Project

## Project Overview
A CLI tool that takes a podcast MP4, transcribes it with Whisper, finds high-value viral moments using Claude AI, cuts the clips with ffmpeg, and burns in animated word-by-word captions. Output is vertical 9:16 clips ready for TikTok/Instagram Reels.

## Tech Stack
- Python 3.10+
- `openai-whisper` – local transcription, no API key
- `anthropic` – Claude API for clip reasoning
- `ffmpeg` – video cutting and caption burning (must be in PATH)

## Environment Variables
```
ANTHROPIC_API_KEY=your_key_here
```

## Project Structure
```
podcast-clipper/
  clipper.py        ← main script
  README.md
  clips/            ← output folder (auto-created)
  temp/             ← temp ASS subtitle files (auto-deleted)
```

## How to Run
```bash
python clipper.py input_video.mp4
python clipper.py input_video.mp4 --output-dir ./output --min-score 8 --max-clips 5
```

## Key Implementation Rules

### Whisper
- Always use `word_timestamps=True`
- Default model: `base` (fast, CPU-friendly)
- Preserve `[laughter]`, `[applause]` tokens – these are primary signals

### Claude API
- Model: `claude-opus-4-5`
- Always ask for JSON only – no markdown, no preamble
- If JSON parse fails: retry once with stricter prompt
- Clip score threshold: >= 7 (out of 10)
- Clip length: 30–90 seconds
- No overlapping clips

### ffmpeg
- Video codec: `libx264`, audio: `aac`
- Crop to 9:16 (1080x1920) centered
- Add 1.5s buffer before/after each clip
- Burn captions with `-vf ass=file.ass`

### Captions (ASS format)
- Word-by-word highlight: current word = yellow, rest = white
- Font: Arial Bold, size 22
- Position: bottom third, centered
- Black outline on text

### Output Naming
- `clip_01_short_title_here.mp4`
- `summary.json` with all clip metadata

## Error Handling Rules
- ffmpeg not in PATH → print install instructions, exit cleanly
- ANTHROPIC_API_KEY missing → print setup instructions, exit cleanly
- Claude returns bad JSON → retry once, then skip with warning
- Clip timestamps out of bounds → skip with warning, continue

## Do Not
- Do not use paid APIs other than Anthropic
- Do not store temporary files permanently
- Do not hardcode API keys
- Do not process clips that overlap
- Do not output horizontal video – always crop to 9:16