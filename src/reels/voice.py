"""Voice synthesis engine for NCode Technologies Reels.

Supports:
1. Gemini TTS with the 'Charon' prebuilt voice (or configured GEMINI_VOICE).
2. Microsoft Edge-TTS neural voices (free, fast) including:
   - 'hi-IN-MadhurNeural' / 'en-IN-PrabhatNeural' for Hindi-English mix (Hinglish).
   - 'en-US-ChristopherNeural' / 'en-US-GuyNeural' for International English.
3. Sub-second word-boundary timestamp extraction for synced karaoke captions.
4. Offline fallback tone synthesis for test isolation.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import re
import ssl
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

GEM_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_VOICE = os.environ.get("GEMINI_VOICE", "Charon")
DEFAULT_EDGE_VOICE = "en-US-ChristopherNeural"
DEFAULT_HINGLISH_VOICE = "hi-IN-MadhurNeural"

# Voice Polish & Tone Tuning
VOICE_RATE = os.environ.get("VOICE_RATE", "+5%")      # Punchy, energetic Reels pace
VOICE_PITCH = os.environ.get("VOICE_PITCH", "-4Hz")    # Deep, warm, authoritative chest tone

# Broadcast Audio DSP Filter: Bass warmth + mud cut + presence boost + compression + limiting
AUDIO_DSP_FILTER = (
    "highpass=f=70,"
    "equalizer=f=110:t=q:w=1:g=4,"
    "equalizer=f=320:t=q:w=1.2:g=-2,"
    "equalizer=f=3200:t=q:w=1.5:g=3,"
    "acompressor=threshold=-20dB:ratio=3:attack=5:release=90:makeup=3,"
    "alimiter=limit=0.95"
)


def clean_for_tts(text: str) -> str:
    """Strip emojis, markdown asterisks/tags, and odd symbols while preserving Devanagari."""
    text = re.sub(r"[\*\_#`~]", "", text)
    text = re.sub(r"[^\w\s\u0900-\u097F,.?!'\-%:।]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def estimate_words(text: str, dur: float) -> List[Tuple[float, float, str]]:
    """Proportionally distribute word timings across duration when TTS timestamps are absent."""
    words = [w for w in text.split() if w]
    if not words:
        return []
    lead = 0.1
    tail = 0.2
    effective_dur = max(dur - lead - tail, 0.4)
    weights = [len(w) + 2 for w in words]
    tot = float(sum(weights))
    out: List[Tuple[float, float, str]] = []
    t = lead
    for w, k in zip(words, weights):
        d = effective_dur * (k / tot)
        out.append((round(t, 3), round(t + d * 0.9, 3), w))
        t += d
    return out


def get_audio_duration(path: str | Path) -> float:
    """Use ffprobe to query exact audio duration in seconds."""
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", str(path),
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(r.stdout.strip())
    except Exception as e:
        logger.warning("ffprobe failed on %s: %s. Using fallback duration.", path, e)
        return 3.0


# ---------------------------------------------------------------------------
# Gemini TTS (Charon Voice)
# ---------------------------------------------------------------------------

def _gemini_tts_direction(text: str, language: str = "hinglish") -> str:
    """Prompt template recommended for energetic, fast-paced Hinglish Charon voice."""
    return (
        "Read the following in an energetic, confident YouTube-narrator style.\n"
        "Fast-paced but clear, upbeat tone, natural Hinglish pronunciation\n"
        "(Hindi words pronounced in Hindi, English words in neutral Indian English).\n"
        "Short pauses between sentences. Slight excitement on key phrases.\n\n"
        f"Transcript:\n{text}"
    )


def try_gemini_tts(
    text: str,
    out_path: Path,
    voice_name: str = "Charon",
    language: str = "hinglish",
) -> Optional[Tuple[float, List[Tuple[float, float, str]]]]:
    """Attempt speech synthesis via Gemini TTS API using Charon/Puck/Fenrir voice."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    # Priority order: 2.5 Flash TTS for reliable high-rate output, then 2.5 Pro / 2.0
    models = [
        "gemini-2.5-flash-preview-tts",
        "gemini-2.5-pro-preview-tts",
        "gemini-2.0-flash",
        "gemini-1.5-flash",
    ]
    prompt = _gemini_tts_direction(text, language=language)

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.9,
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {
                        "voiceName": voice_name or "Charon",
                    }
                }
            },
        },
    }

    try:
        import certifi
        ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ssl_ctx = ssl.create_default_context()

    for model in models:
        url = f"{GEM_URL}/models/{model}:generateContent?key={api_key}"
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30, context=ssl_ctx) as resp:
                data = json.loads(resp.read().decode())
                cand = (data.get("candidates") or [{}])[0]
                part = cand.get("content", {}).get("parts", [{}])[0].get("inlineData", {})
                b64 = part.get("data")
                if b64:
                    raw_audio = base64.b64decode(b64)
                    temp_pcm = out_path.with_suffix(".raw")
                    temp_pcm.write_bytes(raw_audio)

                    # Convert PCM/WAV to target audio file via ffmpeg
                    rate_m = re.search(r"rate=(\d+)", part.get("mimeType", ""))
                    sample_rate = rate_m.group(1) if rate_m else "24000"
                    cmd = [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-f", "s16le", "-ar", sample_rate, "-ac", "1",
                        "-i", str(temp_pcm),
                        "-ar", "44100", "-ac", "2", str(out_path),
                    ]
                    subprocess.run(cmd, check=True)
                    if temp_pcm.exists():
                        temp_pcm.unlink()

                    dur = get_audio_duration(out_path)
                    words = estimate_words(text, dur)
                    logger.info("Synthesized audio via Gemini TTS (Voice: %s, %.1fs)", voice_name, dur)
                    return dur, words
        except Exception as e:
            logger.debug("Gemini TTS %s failed: %s", model, e)
            continue

    return None


# ---------------------------------------------------------------------------
# Edge-TTS Neural Synthesis
# ---------------------------------------------------------------------------

async def _edge_tts_stream(
    text: str,
    voice: str,
    out_file: Path,
    rate: str = VOICE_RATE,
    pitch: str = VOICE_PITCH,
) -> List[Tuple[float, float, str]]:
    """Stream audio from Edge-TTS with rate, pitch, and capture WordBoundary events."""
    import edge_tts  # type: ignore

    try:
        communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    except TypeError:
        communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)

    words: List[Tuple[float, float, str]] = []
    with open(out_file, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                st = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                words.append((round(st, 3), round(st + dur, 3), chunk["text"]))
    return words


def synthesize_scene_audio(
    text: str,
    out_path: Path,
    speech_text: Optional[str] = None,
    voice: Optional[str] = None,
    language: str = "hinglish",
    offline_fallback: bool = True,
) -> Tuple[float, List[Tuple[float, float, str]]]:
    """Synthesize voice for a scene.
    
    1. Tries Gemini TTS with 'Charon' (temperature 0.9, fast-paced Indian Hinglish YouTube style).
    2. Falls back to Microsoft Edge-TTS neural voice:
       - 'hi-IN-MadhurNeural' for Hinglish (tuned with +5% speed and -4Hz deep tone)
       - 'en-US-ChristopherNeural' for English
    3. Offline tone fallback if network is unavailable.
    """
    cleaned_caption = clean_for_tts(text) or "NCode Technologies"
    # Use speech_text (mixed Devanagari Hindi + English) if provided, else roman caption
    spoken_text = clean_for_tts(speech_text) if speech_text else cleaned_caption

    out_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Try Gemini TTS (Charon voice)
    try:
        res = try_gemini_tts(spoken_text, out_path, voice_name=voice or "Charon", language=language)
        if res:
            dur, _ = res
            return dur, estimate_words(cleaned_caption, dur)
    except Exception as e:
        logger.warning("Gemini TTS attempt skipped: %s", e)

    # 2. Try Edge-TTS
    if not voice or voice in ("Charon", "Puck", "Fenrir"):
        edge_voice = DEFAULT_HINGLISH_VOICE if language == "hinglish" else DEFAULT_EDGE_VOICE
    else:
        edge_voice = voice

    temp_mp3 = out_path.with_suffix(".mp3")
    try:
        words = asyncio.run(_edge_tts_stream(spoken_text, edge_voice, temp_mp3, rate=VOICE_RATE, pitch=VOICE_PITCH))
        dur = get_audio_duration(temp_mp3)
        if dur > 0.2:
            # Map words to on-screen Roman caption
            if speech_text and speech_text != text:
                caption_words = estimate_words(cleaned_caption, dur)
            else:
                caption_words = words or estimate_words(cleaned_caption, dur)

            # Apply Broadcast DSP Filter chain for warmth, punch, and clarity
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(temp_mp3),
                "-af", AUDIO_DSP_FILTER,
                "-ar", "44100", "-ac", "2",
                str(out_path),
            ]
            subprocess.run(cmd, check=True)
            if temp_mp3.exists() and temp_mp3 != out_path:
                temp_mp3.unlink()
            logger.info("Synthesized audio via Edge-TTS (Voice: %s, Rate: %s, Pitch: %s, %.1fs)", edge_voice, VOICE_RATE, VOICE_PITCH, dur)
            return dur, caption_words
    except Exception as e:
        logger.warning("Edge-TTS synthesis error (%s): %s", spoken_text[:30], e)

    # 3. Offline Fallback
    if offline_fallback:
        words_count = len(cleaned_caption.split())
        dur = max(2.0, min(6.0, words_count * 0.45 + 0.6))
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-t", f"{dur:.3f}", str(out_path),
        ]
        subprocess.run(cmd, check=True)
        words = estimate_words(cleaned_caption, dur)
        return dur, words

    raise RuntimeError(f"Voice generation failed for: {spoken_text}")


def synthesize_reel_audio(
    scenes: list,
    out_dir: Path,
    voice: Optional[str] = None,
    language: str = "hinglish",
) -> Tuple[Path, list, List[Tuple[float, float, str]]]:
    """Synthesize audio for all scenes and combine into a single master WAV."""
    out_dir.mkdir(parents=True, exist_ok=True)
    wav_files: List[Path] = []
    timed_scenes: list = []
    global_words: List[Tuple[float, float, str]] = []

    current_time = 0.0
    for idx, sc in enumerate(scenes):
        scene_dict = sc.model_dump() if hasattr(sc, "model_dump") else dict(sc)
        narration = scene_dict.get("narration", "")
        speech_text = scene_dict.get("speech")
        scene_wav = out_dir / f"scene_{idx:02d}.wav"

        dur, local_words = synthesize_scene_audio(
            text=narration,
            out_path=scene_wav,
            speech_text=speech_text,
            voice=voice,
            language=language,
        )
        # Snappy, seamless 0.04s inter-scene gap for high-retention pacing
        dur_padded = round(dur + 0.04, 3)

        scene_dict["start"] = current_time
        scene_dict["dur"] = dur_padded
        timed_scenes.append(scene_dict)

        for st, en, w in local_words:
            global_words.append((round(current_time + st, 3), round(current_time + en, 3), w))

        wav_files.append(scene_wav)
        current_time = round(current_time + dur_padded, 3)

    concat_list = out_dir / "concat_list.txt"
    with open(concat_list, "w") as f:
        for p in wav_files:
            f.write(f"file '{p.resolve()}'\n")

    master_wav = out_dir / "master_audio.wav"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2",
        str(master_wav),
    ]
    subprocess.run(cmd, check=True)

    return master_wav, timed_scenes, global_words
