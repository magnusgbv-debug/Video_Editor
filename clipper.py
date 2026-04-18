#!/usr/bin/env python3
"""
Podcast Video Clipper
Transcribes a podcast MP4, finds viral moments with Claude, cuts clips, burns captions.
Optionally renders Kurzgesagt-style Remotion animations and overlays them on clips.
Usage: python clipper.py input_video.mp4 [options]
"""

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import whisper
import anthropic

try:
    import cv2
    _CV2_AVAILABLE = True
except ImportError:
    _CV2_AVAILABLE = False

try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision
    _MEDIAPIPE_AVAILABLE = True
except ImportError:
    _MEDIAPIPE_AVAILABLE = False

try:
    import numpy as np
    from scipy.signal import savgol_filter
    _SCIPY_AVAILABLE = True
except ImportError:
    _SCIPY_AVAILABLE = False


# ---------------------------------------------------------------------------
# Dependency checks
# ---------------------------------------------------------------------------

def check_dependencies() -> str:
    """Verify ffmpeg and ANTHROPIC_API_KEY are available. Returns the API key."""
    if not shutil.which("ffmpeg"):
        print("ERROR: ffmpeg not found in PATH.")
        print("  Download from: https://ffmpeg.org/download.html")
        print("  Windows: extract the zip, add the 'bin' folder to your PATH.")
        sys.exit(1)

    if not shutil.which("ffprobe"):
        print("ERROR: ffprobe not found in PATH (it comes with ffmpeg).")
        sys.exit(1)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY environment variable not set.")
        print("  Set it with:  set ANTHROPIC_API_KEY=your_key_here")
        sys.exit(1)

    return api_key


def check_remotion_available(project_root: Path) -> tuple[bool, str]:
    """
    Check if Node.js, npx, and the remotion-animations project are ready.
    Returns (available, npx_cmd).
    """
    npx_cmd = "npx.cmd" if sys.platform == "win32" else "npx"

    if not shutil.which("node"):
        print("  [animations] Node.js not found – animations disabled.")
        print("               Install from: https://nodejs.org")
        return False, npx_cmd

    if not shutil.which(npx_cmd):
        print("  [animations] npx not found – animations disabled.")
        return False, npx_cmd

    remotion_dir = project_root / "remotion-animations"
    if not (remotion_dir / "package.json").exists():
        print("  [animations] remotion-animations/package.json not found – animations disabled.")
        return False, npx_cmd

    if not (remotion_dir / "node_modules").exists():
        print("  [animations] Installing Remotion dependencies (first-time setup)...")
        result = subprocess.run(
            ["npm", "install"],
            cwd=str(remotion_dir),
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print(f"  [animations] npm install failed:\n  {result.stderr[-400:]}")
            return False, npx_cmd
        print("  [animations] Remotion dependencies installed.")

    return True, npx_cmd


# ---------------------------------------------------------------------------
# Sounds folder scan
# ---------------------------------------------------------------------------

def scan_sounds_folder(project_root: Path) -> list[str]:
    """
    Scan the sounds/ folder for .mp3 and .wav files.
    Returns a list of absolute file paths, or [] with a warning if empty/missing.
    """
    sounds_dir = project_root / "sounds"
    if not sounds_dir.exists():
        print("  [music] sounds/ folder not found – music mixing disabled.")
        return []
    files = sorted(
        str(p) for p in sounds_dir.iterdir()
        if p.suffix.lower() in (".mp3", ".wav")
    )
    if not files:
        print("  [music] sounds/ folder is empty – music mixing disabled.")
    else:
        print(f"  [music] Found {len(files)} sound file(s): {[Path(f).name for f in files]}")
    return files


# ---------------------------------------------------------------------------
# Transcription
# ---------------------------------------------------------------------------

def transcribe_video(video_path: str, model_size: str) -> dict:
    """Transcribe video audio using Whisper with per-word timestamps."""
    print(f"\n[1/5] Transcribing audio with Whisper ({model_size} model)...")

    model = whisper.load_model(model_size)
    result = model.transcribe(video_path, word_timestamps=True)

    segments = []
    for seg in result["segments"]:
        words = []
        for w in seg.get("words", []):
            words.append({
                "word": w["word"],
                "start": float(w["start"]),
                "end": float(w["end"]),
            })
        segments.append({
            "start": float(seg["start"]),
            "end": float(seg["end"]),
            "text": seg["text"].strip(),
            "words": words,
        })

    print(f"    Transcribed {len(segments)} segments.")
    return {"segments": segments, "text": result["text"]}


def build_transcript_text(transcription: dict) -> str:
    """Build plain-text transcript with timestamps for Claude."""
    lines = []
    for seg in transcription["segments"]:
        m_s, s_s = divmod(int(seg["start"]), 60)
        m_e, s_e = divmod(int(seg["end"]), 60)
        lines.append(f"[{m_s:02d}:{s_s:02d} - {m_e:02d}:{s_e:02d}] {seg['text']}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Claude analysis
# ---------------------------------------------------------------------------

def analyze_with_claude(
    transcript_text: str, api_key: str, min_score: int, max_clips: int,
    sound_files: list[str] | None = None,
) -> list:
    """Use Claude to find high-value viral clip moments and detect animation opportunities."""
    print("\n[2/5] Analyzing transcript with Claude...")

    client = anthropic.Anthropic(api_key=api_key)

    system_prompt = (
        "You are a professional social media video editor specializing in viral TikTok and Instagram Reels. "
        "Your job is to find the best clip moments from podcast transcripts and identify visual animation opportunities. "
        "Return ONLY a valid JSON array — no markdown, no preamble, no explanation."
    )

    sound_names = [Path(f).name for f in (sound_files or [])]
    music_field = ""
    music_instructions = ""
    if sound_names:
        music_field = (
            '\n- "music_file": string — filename of the best matching background music from the list below\n'
            '  (pick based on mood/energy of the clip, e.g. upbeat for hype moments, calm for emotional ones)'
        )
        music_instructions = f"\n\nAVAILABLE MUSIC FILES (pick one per clip):\n" + "\n".join(f"  - {n}" for n in sound_names)
    else:
        music_field = '\n- "music_file": null'

    user_prompt = f"""Analyze this podcast transcript and identify the best viral clip moments.

TRANSCRIPT:
{transcript_text}{music_instructions}

Return a JSON array. Each object must have exactly these fields:
- "start_time": float (seconds)
- "end_time": float (seconds)
- "title": string (catchy title, max 6 words)
- "hook": string (1-sentence hook for caption overlay at clip start)
- "reason": string (why this clip has viral potential)
- "score": integer 1-10 (estimated viral potential)
- "tiktok_bio": string (max 150 chars — engaging caption with 3-5 relevant hashtags for TikTok/Reels)
- "youtube_bio": string (max 300 chars — more descriptive caption with 5-8 hashtags for YouTube Shorts){music_field}
- "animation": object or null — if a visual animation would enhance this clip, provide:
    - "type": one of "stat_highlight" | "bullet_list" | "comparison_bar" | "step_sequence" | "key_phrase" | "lower_third" | "waveform_pulse"
    - "animation_start_offset": float (seconds from clip start_time when animation appears — set this EXACTLY to when the relevant words are spoken in the transcript)
    - "animation_duration": float (how long it stays visible in seconds, default 3-5 based on content length)
    - "data": object whose shape depends on type:
        stat_highlight → {{"value": "87%", "label": "of users prefer it"}}
        bullet_list    → {{"items": ["Point one", "Point two", "Point three"]}}
        comparison_bar → {{"left": {{"label": "A", "value": 30}}, "right": {{"label": "B", "value": 70}}, "title": "optional"}}
        step_sequence  → {{"steps": ["Do this", "Then that", "Finally this"], "title": "optional"}}
        key_phrase     → {{"text": "The exact quotable line from the speaker"}}
        lower_third    → {{"name": "Person Name", "title": "Their Role"}}
        waveform_pulse → {{"label": "optional label text"}}
    Set "animation": null if no animation adds value for this clip.

Animation detection signals:
- Number, percentage, or dollar figure → stat_highlight
- Enumerated list ("first... second... finally...") → bullet_list
- Explicit comparison ("X vs Y", "better than", "unlike") → comparison_bar
- Step-by-step instruction ("step 1", "how to", "the process is") → step_sequence
- Standalone high-impact quotable sentence → key_phrase
- Guest introduction or notable name drop → lower_third

Rules:
- Each clip must be 30-90 seconds long
- Only include clips with score >= {min_score}
- Maximum {max_clips} clips
- Clips must NOT overlap
- Prioritize: moments near [laughter]/[applause] tokens, surprising statements, strong opinions,
  controversial takes, relatable/emotional moments, clips that stand alone without prior context
- Return ONLY the JSON array, nothing else"""

    def try_parse(text: str) -> list:
        text = text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```[a-z]*\n?", "", text)
            text = re.sub(r"\n?```$", "", text)
        return json.loads(text)

    response = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=4096,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    raw = response.content[0].text

    try:
        clips = try_parse(raw)
    except (json.JSONDecodeError, ValueError):
        print("    JSON parse failed – retrying with stricter prompt...")
        retry_msg = (
            "Your previous response could not be parsed as JSON. "
            "Return ONLY a raw JSON array starting with [ and ending with ]. "
            "No other text whatsoever."
        )
        response = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=4096,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_prompt},
                {"role": "assistant", "content": raw},
                {"role": "user", "content": retry_msg},
            ],
        )
        raw = response.content[0].text
        try:
            clips = try_parse(raw)
        except (json.JSONDecodeError, ValueError) as exc:
            print(f"    WARNING: Could not parse Claude response after retry: {exc}")
            return []

    anim_count = sum(1 for c in clips if c.get("animation"))
    print(f"    Found {len(clips)} clip candidates ({anim_count} with animations).")
    return clips


# ---------------------------------------------------------------------------
# Remotion animation rendering
# ---------------------------------------------------------------------------

# Maps Claude animation type → Remotion composition ID
_COMPOSITION_MAP = {
    "stat_highlight":  "StatHighlight",
    "bullet_list":     "BulletList",
    "comparison_bar":  "ComparisonBar",
    "step_sequence":   "StepSequence",
    "key_phrase":      "KeyPhrase",
    "lower_third":     "LowerThird",
    "waveform_pulse":  "WaveformPulse",
}


def render_animation(
    clip: dict,
    index: int,
    temp_dir: Path,
    npx_cmd: str,
    remotion_dir: Path,
) -> Path | None:
    """
    Render the Remotion animation for a clip.
    Returns path to the rendered MP4, or None if skipped/failed.
    """
    anim = clip.get("animation")
    if not anim or anim.get("type") in (None, "none"):
        return None

    composition = _COMPOSITION_MAP.get(anim["type"])
    if not composition:
        print(f"        WARNING: Unknown animation type '{anim['type']}', skipping.")
        return None

    duration_sec = float(anim.get("animation_duration", anim.get("duration", 5)))
    props = {
        **anim.get("data", {}),
        "durationSec": duration_sec,
    }

    props_path = temp_dir / f"clip_{index:02d}_anim_props.json"
    out_path = temp_dir / f"clip_{index:02d}_anim.webm"

    with open(props_path, "w", encoding="utf-8") as f:
        json.dump(props, f, indent=2)

    # Print props for debugging
    print(f"        Props JSON ({props_path}):")
    with open(props_path, "r", encoding="utf-8") as f:
        props_contents = f.read()
    print(props_contents)

    # Verify the JSON file was written correctly before calling Remotion
    try:
        json.loads(props_contents)
    except json.JSONDecodeError as e:
        print(f"        WARNING: Failed to write valid props JSON for clip {index}: {e}")
        return None

    # Convert to absolute path and use forward slashes (required by Remotion on Windows)
    props_path_str = os.path.abspath(props_path).replace("\\", "/")
    out_path_str = os.path.abspath(out_path).replace("\\", "/")

    cmd = [
        npx_cmd, "remotion", "render",
        str(remotion_dir / "src" / "index.ts"),
        composition,
        out_path_str,
        "--props", props_path_str,
        "--image-format", "png",
        "--codec", "vp8",
        "--pixel-format", "yuva420p",
        "--fps-override", "60",
        "--concurrency", "1",
        "--log", "verbose",
        "--chromium-flags=--allow-file-access-from-files",
    ]

    print(f"        Remotion command: {' '.join(cmd)}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(remotion_dir),
            timeout=180,
        )
    except subprocess.TimeoutExpired:
        print(f"        WARNING: Remotion render timed out for clip {index}, skipping animation.")
        return None

    if result.stdout:
        print(f"        Remotion stdout:\n{result.stdout}")
    if result.stderr:
        print(f"        Remotion stderr:\n{result.stderr}")

    if result.returncode != 0:
        print(f"        WARNING: Remotion render failed for clip {index} (exit code {result.returncode}).")
        return None

    if not out_path.exists():
        print(f"        WARNING: Remotion produced no output for clip {index}.")
        return None

    file_size = out_path.stat().st_size
    if file_size == 0:
        print(f"        WARNING: Remotion output is empty (0 bytes) for clip {index}.")
        out_path.unlink(missing_ok=True)
        return None

    print(f"        Animation file: {out_path.name} ({file_size:,} bytes)")
    return out_path


# ---------------------------------------------------------------------------
# Video utilities
# ---------------------------------------------------------------------------

def get_video_duration(video_path: str) -> float:
    """Return video duration in seconds via ffprobe."""
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", video_path],
        capture_output=True, text=True,
    )
    info = json.loads(result.stdout)
    return float(info["format"]["duration"])


def get_audio_duration(audio_path: str) -> float | None:
    """Return audio file duration in seconds via ffprobe, or None on failure."""
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", audio_path],
            capture_output=True, text=True,
        )
        info = json.loads(result.stdout)
        return float(info["format"]["duration"])
    except Exception:
        return None


def get_video_dimensions(video_path: str) -> tuple[int, int]:
    """Return (width, height) of video via ffprobe."""
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams",
         "-select_streams", "v:0", video_path],
        capture_output=True, text=True,
    )
    info = json.loads(result.stdout)
    stream = info["streams"][0]
    return int(stream["width"]), int(stream["height"])


_FACE_DETECTOR_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_detector/"
    "blaze_face_short_range/float16/1/blaze_face_short_range.tflite"
)
_FACE_DETECTOR_MODEL_NAME = "blaze_face_short_range.tflite"


def _get_face_detector_model(temp_dir: Path) -> str | None:
    """Return local path to the MediaPipe face detector model, downloading if needed."""
    model_path = temp_dir / _FACE_DETECTOR_MODEL_NAME
    if model_path.exists():
        return str(model_path)
    try:
        print(f"        Downloading face detector model...")
        temp_dir.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(_FACE_DETECTOR_MODEL_URL, model_path)
        return str(model_path)
    except Exception as exc:
        print(f"        WARNING: Could not download face detector model: {exc}")
        if model_path.exists():
            model_path.unlink(missing_ok=True)
        return None


def smart_reframe_clip(
    video_path: str, clip_start: float, clip_end: float,
    video_w: int, video_h: int,
    temp_dir: Path | None = None,
) -> tuple[list[int], float] | None:
    """
    Compute per-frame crop x positions using mediapipe face tracking.

    Returns (per_frame_x_list, fps) where per_frame_x_list[i] is the clamped
    crop x for output frame i (0-indexed from clip_start).
    Returns None to signal fallback to a static centered crop.

    Features:
    - All detected faces per frame are enclosed in one bounding box; crop
      centers on the midpoint of that box.
    - Exponential moving average (alpha=0.15) smoothing gives organic motion
      that is fast to follow but smooth in execution.
    - Scene-cut detection: if the raw face center jumps > 30 % of video width
      in a single frame, the EMA snaps immediately to the new position.
    - Dead zone: movements < 2 % of video width are ignored to suppress
      micro-jitter when the subject is mostly still.
    - When no face is detected the last EMA position is held.
    - x is always clamped to [0, video_w - crop_w].
    - Falls back (returns None) when mediapipe or cv2 is not installed.
    """
    crop_w = int(video_h * 9 / 16)
    default_x = (video_w - crop_w) // 2

    if not _MEDIAPIPE_AVAILABLE or not _CV2_AVAILABLE:
        return None

    model_dir = temp_dir if temp_dir is not None else Path("./clips/temp")
    model_path = _get_face_detector_model(model_dir)
    if model_path is None:
        return None

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return None

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    cap.set(cv2.CAP_PROP_POS_MSEC, clip_start * 1000)

    SCENE_CUT_THRESHOLD = 0.30
    EMA_ALPHA = 0.03
    DEAD_ZONE = 0.02 * video_w

    raw_x: list[int | None] = []

    base_options = mp_python.BaseOptions(model_asset_path=model_path)
    options = mp_vision.FaceDetectorOptions(
        base_options=base_options,
        min_detection_confidence=0.5,
    )
    detector = mp_vision.FaceDetector.create_from_options(options)

    try:
        while True:
            if cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0 > clip_end + 0.1:
                break
            ret, frame = cap.read()
            if not ret:
                break
            if cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0 > clip_end + 0.5:
                break

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = detector.detect(mp_image)

            if result.detections:
                xmin_px = float(video_w)
                xmax_px = 0.0
                for det in result.detections:
                    bb = det.bounding_box
                    x0 = max(0.0, float(bb.origin_x))
                    x1 = min(float(video_w), float(bb.origin_x + bb.width))
                    xmin_px = min(xmin_px, x0)
                    xmax_px = max(xmax_px, x1)
                center_x = int((xmin_px + xmax_px) / 2)
                x = max(0, min(center_x - crop_w // 2, video_w - crop_w))
                raw_x.append(x)
            else:
                raw_x.append(None)
    finally:
        cap.release()
        detector.close()

    if not raw_x:
        return None

    # Step 1: fill None values (no face detected) by holding last known position.
    first_detected = next((x for x in raw_x if x is not None), default_x)
    filled: list[int] = []
    last = first_detected
    for x in raw_x:
        if x is not None:
            last = x
        filled.append(last)

    # Step 2: apply cinema-smooth filtering.
    if _SCIPY_AVAILABLE and len(filled) > 181:
        # Savitzky-Golay filter: preserves sharp scene cuts while crushing
        # micro-jitter.  window=181 frames (~3s at 60fps), polyorder=3.
        arr = np.array(filled, dtype=float)
        smoothed = savgol_filter(arr, window_length=181, polyorder=3)
        # Second light EMA pass for extra smoothness.
        EMA2_ALPHA = 0.08
        ema2 = float(smoothed[0])
        double_smoothed = []
        for v in smoothed:
            ema2 = EMA2_ALPHA * v + (1 - EMA2_ALPHA) * ema2
            double_smoothed.append(ema2)
        final_x = [max(0, min(int(round(v)), video_w - crop_w)) for v in double_smoothed]
    else:
        # Fallback: slow EMA (alpha=0.03 = very cinematic, ~33-frame lag).
        ema = float(first_detected)
        prev_raw = first_detected
        final_x = []
        for x, raw in zip(filled, raw_x):
            if raw is not None:
                delta = abs(x - prev_raw)
                if delta > SCENE_CUT_THRESHOLD * video_w:
                    ema = float(x)              # snap on hard scene cut
                elif delta >= DEAD_ZONE:
                    ema = EMA_ALPHA * x + (1 - EMA_ALPHA) * ema
                prev_raw = x
            final_x.append(max(0, min(int(ema), video_w - crop_w)))

    return final_x, fps


def sanitize_title(title: str) -> str:
    """Convert title to a safe filename slug (max 40 chars)."""
    slug = title.lower()
    slug = re.sub(r"[^a-z0-9\s-]", "", slug)
    slug = re.sub(r"\s+", "_", slug.strip())
    slug = re.sub(r"_+", "_", slug)
    return slug[:40].strip("_")


# ---------------------------------------------------------------------------
# ASS subtitle generation
# ---------------------------------------------------------------------------

def seconds_to_ass_time(seconds: float) -> str:
    """Convert float seconds to ASS timestamp H:MM:SS.cc"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds % 1) * 100))
    if cs == 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


_STOPWORDS = {
    "the","and","is","a","to","of","in","it","was","are","be","have","that","for",
    "on","with","he","she","they","we","you","i","this","but","from","or","an","by",
    "at","as","had","not","his","her","do","did","so","if","up","out","about","then",
    "when","what","there","which","will","been","their","has","more","its","me","him",
    "us","my","your","our","am","were","just","also","like","would","could","should",
    "than","into","over","after","before","can","no","one","all","get","got","go",
    "went","come","came","see","say","said","know","think","now","very","really",
    "well","yeah","okay","right","actually","basically","literally","gonna","wanna",
}

_BASE_FS = 38
_KW_FS = 42


def _is_keyword(word: str) -> bool:
    clean = word.strip(".,!?;:\"'()[]").lower()
    return len(clean) > 5 and clean not in _STOPWORDS


def generate_ass_subtitles(all_words: list, clip_start: float, clip_end: float) -> str:
    """
    Generate ASS subtitle content with:
    - Center-screen placement (Alignment=5)
    - All text white
    - Bold + larger font on keyword words (heuristic: >5 chars, not stopword)
    Colors in ASS use &HAABBGGRR& format.  White = &H00FFFFFF&  Black = &H00000000&
    """
    # Collect words inside this clip, shift to clip-relative time
    clip_words = []
    for w in all_words:
        w_start = float(w["start"])
        w_end = float(w["end"])
        if w_start >= clip_start - 0.1 and w_end <= clip_end + 0.5:
            clip_words.append({
                "word": w["word"].strip(),
                "start": max(0.0, w_start - clip_start),
                "end": max(0.0, w_end - clip_start),
            })

    if not clip_words:
        return ""

    # Group words into display lines of 5
    LINE_SIZE = 5
    lines = [clip_words[i: i + LINE_SIZE] for i in range(0, len(clip_words), LINE_SIZE)]

    # Alignment=5 → middle-center; Bold=0 (keywords use inline \b1)
    header = """\
[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,38,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,3,0,5,54,54,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def _format_word(w: dict) -> str:
        if _is_keyword(w["word"]):
            return f"{{\\b1\\fs{_KW_FS}}}{w['word']}{{\\b0\\fs{_BASE_FS}}}"
        return w["word"]

    events = []
    for line_words in lines:
        for i, current in enumerate(line_words):
            t_start = current["start"]
            t_end = line_words[i + 1]["start"] if i + 1 < len(line_words) else line_words[-1]["end"]
            if t_end <= t_start:
                t_end = t_start + 0.1

            parts = [_format_word(w) for w in line_words]
            text = " ".join(parts)
            events.append(
                f"Dialogue: 0,"
                f"{seconds_to_ass_time(t_start)},"
                f"{seconds_to_ass_time(t_end)},"
                f"Default,,0,0,0,,{text}"
            )

    return header + "\n".join(events) + "\n"


def escape_ass_path(path: str) -> str:
    """Escape a file path for use in the ffmpeg ass= filter (Windows-safe)."""
    path = str(path).replace("\\", "/")
    # Escape the colon after the Windows drive letter
    path = re.sub(r"^([A-Za-z]):/", r"\1\\:/", path)
    return path


# ---------------------------------------------------------------------------
# Clipping
# ---------------------------------------------------------------------------

def cut_clip(
    video_path: str,
    clip: dict,
    index: int,
    output_dir: str,
    transcription: dict,
    video_duration: float,
    animation_path: Path | None = None,
    music_path: str | None = None,
) -> str | None:
    """Cut a single clip, burn in captions, optionally overlay animation and mix music. Returns output path or None."""
    START_BUFFER = 1.5
    END_BUFFER = 4.0
    start = max(0.0, clip["start_time"] - START_BUFFER)
    end = min(video_duration, clip["end_time"] + END_BUFFER)
    clip_dur = end - start

    if start >= end or clip_dur < 3:
        print(f"    WARNING: Clip {index} has invalid timestamps, skipping.")
        return None

    title_slug = sanitize_title(clip.get("title", f"clip_{index:02d}"))
    output_filename = f"clip_{index:02d}_{title_slug}.mp4"
    output_path = os.path.join(output_dir, output_filename)

    # Collect all words from transcription
    all_words = []
    for seg in transcription["segments"]:
        all_words.extend(seg.get("words", []))

    # Write temp ASS file
    ass_content = generate_ass_subtitles(all_words, start, end)
    temp_dir = Path(output_dir) / "temp"
    temp_dir.mkdir(exist_ok=True)
    ass_path = temp_dir / f"clip_{index:02d}.ass"

    use_captions = bool(ass_content)
    if use_captions:
        with open(ass_path, "w", encoding="utf-8") as f:
            f.write(ass_content)

    # Build 9:16 crop filter with per-frame face tracking
    video_w, video_h = get_video_dimensions(video_path)
    crop_w = int(video_h * 9 / 16)
    default_x = (video_w - crop_w) // 2

    reframe = smart_reframe_clip(video_path, start, end, video_w, video_h, temp_dir=temp_dir)

    if reframe is not None:
        per_frame_x, clip_fps = reframe
        smoother = "savgol" if _SCIPY_AVAILABLE else "ema(α=0.03)"
        print(f"        crop: mediapipe face tracking ({len(per_frame_x)} frames, {clip_fps:.1f}fps, {smoother})")

        cmd_path = temp_dir / f"clip_{index:02d}.txt"
        with open(cmd_path, "w", encoding="utf-8") as cf:
            for frame_i, fx in enumerate(per_frame_x):
                t = frame_i / clip_fps
                cf.write(f"{t:.6f} crop x {fx};\n")

        first_x = per_frame_x[0]
        escaped_cmd = escape_ass_path(cmd_path)
        base_filter = (
            f"sendcmd=f='{escaped_cmd}',"
            f"crop={crop_w}:{video_h}:{first_x}:0,"
            f"scale=1080:1920"
        )
    else:
        if not _MEDIAPIPE_AVAILABLE:
            print(f"        crop: centered (mediapipe not installed – pip install mediapipe)")
        else:
            print(f"        crop: centered (no face detected)")
        base_filter = f"crop={crop_w}:{video_h}:{default_x}:0,scale=1080:1920"
        cmd_path = None

    # Fresco color filter — desaturate, warm tone, contrast lift, soft glow, vignette
    fresco_filter = (
        "hue=s=0.85,"
        "colorbalance=rs=0.05:gs=0.02:bs=-0.05,"
        "eq=contrast=1.1:brightness=0.03:saturation=0.85,"
        "unsharp=5:5:0.3:5:5:0,"
        "vignette=PI/4"
    )
    base_filter = base_filter + "," + fresco_filter

    cap_filter = f",ass='{escape_ass_path(ass_path)}'" if use_captions else ""

    # Determine what optional inputs we have
    use_animation = (
        animation_path is not None
        and animation_path.exists()
        and animation_path.stat().st_size > 0
        and clip.get("animation")
    )
    use_music = music_path is not None and os.path.isfile(music_path)

    # Build input list; track input indices
    cmd_base = ["ffmpeg", "-y", "-ss", str(start), "-to", str(end), "-i", video_path]
    next_idx = 1
    anim_idx = None
    music_idx = None

    if use_animation:
        cmd_base += ["-i", str(animation_path)]
        anim_idx = next_idx
        next_idx += 1

    music_ss = 0.0
    if use_music:
        music_dur = get_audio_duration(music_path)
        if music_dur and music_dur > clip_dur + 5:
            music_ss = random.uniform(0, music_dur - clip_dur - 2)
        cmd_base += ["-ss", f"{music_ss:.2f}", "-i", music_path]
        music_idx = next_idx
        next_idx += 1

    if use_animation or use_music:
        # Build filter_complex
        filters = []

        if use_animation:
            anim = clip["animation"]
            anim_start = float(anim.get("animation_start_offset", anim.get("start_offset", 0))) + START_BUFFER
            anim_dur = float(anim.get("animation_duration", anim.get("duration", 5)))
            anim_end = anim_start + anim_dur
            fade_d = 0.4
            fade_out_st = max(anim_start, anim_end - fade_d)

            filters.append(f"[0:v]{base_filter}{cap_filter}[base]")
            filters.append(f"[{anim_idx}:v]setpts=PTS+{anim_start}/TB[ov_d]")
            filters.append(f"[ov_d]fade=t=in:st={anim_start}:d={fade_d}[ov_fi]")
            filters.append(f"[ov_fi]fade=t=out:st={fade_out_st}:d={fade_d}[ov_f]")
            filters.append(
                f"[base][ov_f]overlay=0:0:enable='between(t,{anim_start},{anim_end})'[v]"
            )
            print(f"        animation: {anim['type']} @ +{anim.get('animation_start_offset', 0):.1f}s "
                  f"for {anim_dur:.1f}s")
        else:
            filters.append(f"[0:v]{base_filter}{cap_filter}[v]")

        if use_music:
            afade_out_st = max(0.0, clip_dur - 1.5)
            filters.append(
                f"[{music_idx}:a]volume=0.15,"
                f"afade=t=in:d=0.5,"
                f"afade=t=out:st={afade_out_st:.2f}:d=1.5[mus]"
            )
            filters.append("[0:a][mus]amix=inputs=2:duration=first[a]")
            print(f"        music: {Path(music_path).name} (ss={music_ss:.1f}s, vol=15%)")
        else:
            filters.append("[0:a]acopy[a]")

        filter_complex = ";".join(filters)
        cmd = cmd_base + [
            "-filter_complex", filter_complex,
            "-map", "[v]",
            "-map", "[a]",
            "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-movflags", "+faststart",
            "-preset", "fast",
            output_path,
        ]
    else:
        # Simple path: no animation, no music
        vf = f"{base_filter}{cap_filter}"
        cmd = cmd_base + [
            "-vf", vf,
            "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-movflags", "+faststart",
            "-preset", "fast",
            output_path,
        ]

    print(f"        ffmpeg cmd: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if ass_path.exists():
        ass_path.unlink()
    if cmd_path is not None and cmd_path.exists():
        cmd_path.unlink()

    if result.returncode != 0:
        print(f"    WARNING: ffmpeg failed for clip {index}.")
        print(f"    stderr: {result.stderr[-500:]}")
        return None

    return output_path


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def print_summary_table(clips_results: list):
    print("\n" + "=" * 80)
    print("CLIP SUMMARY")
    print("=" * 80)
    print(f"{'#':<4} {'Title':<26} {'Dur':>7}  {'Score':>5}  {'Anim':<14}  {'Music':<18}  File")
    print("-" * 80)
    for item in clips_results:
        clip = item["clip"]
        duration = clip["end_time"] - clip["start_time"]
        title = clip.get("title", "Unknown")[:24]
        score = clip.get("score", "?")
        anim = clip.get("animation")
        anim_label = anim["type"] if anim else "-"
        music_label = (clip.get("music_file") or "-")[:16]
        fname = Path(item["output_path"]).name if item["output_path"] else "FAILED"
        print(f"{item['index']:<4} {title:<26} {duration:>5.1f}s  {score:>5}  {anim_label:<14}  {music_label:<18}  {fname}")
    print("=" * 80)

    # Print bios
    for item in clips_results:
        if not item["output_path"]:
            continue
        clip = item["clip"]
        tiktok = clip.get("tiktok_bio", "")
        youtube = clip.get("youtube_bio", "")
        if tiktok or youtube:
            print(f"\n  [{item['index']}] {clip.get('title', '')}")
            if tiktok:
                print(f"      TikTok : {tiktok}")
            if youtube:
                print(f"      YouTube: {youtube}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Cut viral clips from podcast videos with animated captions and Remotion overlays."
    )
    parser.add_argument("input_video", help="Input MP4 video file")
    parser.add_argument("--output-dir", default="./clips", help="Output directory (default: ./clips)")
    parser.add_argument(
        "--whisper-model", default="base", choices=["tiny", "base", "small", "medium"],
        help="Whisper model size (default: base)",
    )
    parser.add_argument("--min-score", type=int, default=7, help="Minimum viral score 1-10 (default: 7)")
    parser.add_argument("--max-clips", type=int, default=10, help="Maximum clips to produce (default: 10)")
    parser.add_argument(
        "--no-remotion", action="store_true",
        help="Disable Remotion animation overlays even if Node.js is available",
    )
    args = parser.parse_args()

    # Prompt for animations before doing any work
    try:
        _anim_ans = input("Do you want animations? (yes/no): ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        _anim_ans = "no"
    _skip_animations = _anim_ans in ("no", "n")

    if not os.path.isfile(args.input_video):
        print(f"ERROR: Input file not found: {args.input_video}")
        sys.exit(1)

    api_key = check_dependencies()

    # Determine project root (directory containing this script)
    project_root = Path(__file__).parent

    # Check Remotion availability
    remotion_available = False
    npx_cmd = "npx.cmd" if sys.platform == "win32" else "npx"
    if not args.no_remotion and not _skip_animations:
        remotion_available, npx_cmd = check_remotion_available(project_root)
    remotion_dir = project_root / "remotion-animations"

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Scan sounds folder
    sound_files = scan_sounds_folder(project_root)
    # Build a lookup: filename → full path
    sound_file_map = {Path(f).name: f for f in sound_files}

    print("\nPodcast Video Clipper")
    print(f"  Input : {args.input_video}")
    print(f"  Output: {output_dir}")
    print(f"  Whisper model: {args.whisper_model}  |  Min score: {args.min_score}  |  Max clips: {args.max_clips}")
    print(f"  Animations: {'enabled (Remotion)' if remotion_available else 'disabled'}")
    print(f"  Music: {len(sound_files)} file(s) available")

    # 1 – Transcribe
    transcription = transcribe_video(args.input_video, args.whisper_model)

    # 2 – Analyze
    transcript_text = build_transcript_text(transcription)
    clips = analyze_with_claude(transcript_text, api_key, args.min_score, args.max_clips, sound_files=sound_files)

    if not clips:
        print("\nNo clips found. Exiting.")
        sys.exit(0)

    # Validate clips
    video_duration = get_video_duration(args.input_video)
    valid_clips = []
    for clip in clips:
        try:
            start = float(clip["start_time"])
            end = float(clip["end_time"])
            length = end - start
            if start < 0 or end > video_duration + 5:
                print(f"    WARNING: '{clip.get('title')}' timestamps out of bounds, skipping.")
                continue
            if not (30 <= length <= 120):
                if length < 10 or length > 180:
                    print(f"    WARNING: '{clip.get('title')}' length {length:.0f}s outside range, skipping.")
                    continue
            valid_clips.append(clip)
        except (KeyError, ValueError, TypeError) as exc:
            print(f"    WARNING: Malformed clip data, skipping: {exc}")

    # Sort by score, take top N
    valid_clips.sort(key=lambda c: c.get("score", 0), reverse=True)
    valid_clips = valid_clips[: args.max_clips]

    print(f"\n[3/5] Rendering animations for {len(valid_clips)} clips...")

    # Render Remotion animations (if available)
    temp_dir = output_dir / "temp"
    temp_dir.mkdir(exist_ok=True)

    animation_paths: list[Path | None] = []
    for i, clip in enumerate(valid_clips, 1):
        anim = clip.get("animation")
        if not remotion_available or not anim:
            animation_paths.append(None)
            continue
        print(f"    [{i}/{len(valid_clips)}] Rendering {anim.get('type', '?')} animation...")
        anim_path = render_animation(clip, i, temp_dir, npx_cmd, remotion_dir)
        animation_paths.append(anim_path)
        if anim_path:
            print(f"        Rendered: {anim_path.name}")

    print(f"\n[4/5] Cutting {len(valid_clips)} clips...")

    clips_results = []
    for i, (clip, anim_path) in enumerate(zip(valid_clips, animation_paths), 1):
        print(f"    [{i}/{len(valid_clips)}] {clip.get('title', 'Unknown')}  (score: {clip.get('score')})")
        # Resolve music file: map filename returned by Claude to full path
        music_filename = clip.get("music_file")
        music_path = sound_file_map.get(music_filename) if music_filename else None
        if music_filename and not music_path:
            print(f"        WARNING: music file '{music_filename}' not found in sounds/, skipping music.")
        output_path = cut_clip(
            args.input_video, clip, i, str(output_dir), transcription, video_duration,
            animation_path=anim_path,
            music_path=music_path,
        )
        clips_results.append({"index": i, "clip": clip, "output_path": output_path})

    # Remove temp dir
    if temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)

    # 5 – Save summary.json
    print("\n[5/5] Saving summary...")
    summary_data = []
    for item in clips_results:
        summary_data.append({
            **item["clip"],
            "output_file": Path(item["output_path"]).name if item["output_path"] else None,
        })
    summary_path = output_dir / "summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2, ensure_ascii=False)
    print(f"    Saved: {summary_path}")

    print_summary_table(clips_results)

    successful = sum(1 for r in clips_results if r["output_path"])
    print(f"\nDone! {successful}/{len(valid_clips)} clips created in: {output_dir}\n")


if __name__ == "__main__":
    main()
