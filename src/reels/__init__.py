"""NCode Technologies Instagram Reels Module.

Provides end-to-end AI script generation, voiceover audio synthesis,
and motion-graphic video rendering for vertical Instagram Reels.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional

from src.reels.script import ReelScript, ReelScene, generate_reel_script
from src.reels.voice import synthesize_reel_audio
from src.reels.render import render_reel_video

logger = logging.getLogger(__name__)


def generate_full_reel(
    pillar: Optional[str] = None,
    topic: Optional[str] = None,
    out_dir: Optional[Path] = None,
    tag: str = "reel",
    voice: Optional[str] = None,
    language: str = "hinglish",
) -> Dict[str, Any]:
    """Orchestrate full reel generation from script to final MP4 video."""
    if out_dir is None:
        out_dir = Path(__file__).resolve().parent.parent.parent / "assets" / "generated"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate Script
    script = generate_reel_script(pillar=pillar, topic=topic, language=language)
    logger.info("Reel script ready: %s (%d scenes, lang=%s)", script.title, len(script.scenes), language)

    # 2. Synthesize Audio
    audio_dir = out_dir / f"{tag}_audio"
    master_wav, timed_scenes, global_words = synthesize_reel_audio(
        scenes=script.scenes,
        out_dir=audio_dir,
        voice=voice,
        language=language,
    )

    # 3. Render Video
    video_path = out_dir / f"{tag}.mp4"
    cover_path = out_dir / f"{tag}_cover.jpg"
    duration = render_reel_video(
        scenes=timed_scenes,
        master_wav=master_wav,
        global_words=global_words,
        out_mp4=video_path,
        label=script.pillar.replace("_", " ").upper(),
        cover_snapshot_path=cover_path,
    )

    return {
        "script": script,
        "video_path": video_path,
        "cover_path": cover_path,
        "duration": duration,
        "caption": script.caption,
        "hashtags": script.hashtags,
        "headline": script.headline,
        "scenes_count": len(timed_scenes),
    }


__all__ = [
    "ReelScript",
    "ReelScene",
    "generate_reel_script",
    "synthesize_reel_audio",
    "render_reel_video",
    "generate_full_reel",
]
