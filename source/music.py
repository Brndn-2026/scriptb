import math
import os
import shutil
import struct
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit


MAX_AUDIO_SECONDS = 15
MAX_AUDIO_BYTES = 20 * 1024 * 1024
SAMPLE_RATE = 8000
FRAME_SIZE = 800


def _note_frequencies():
    return [
        (note, 440.0 * (2 ** ((note - 69) / 12)))
        for note in range(48, 85)
    ]


def _dominant_note(samples):
    if not samples:
        return None

    rms = math.sqrt(sum(sample * sample for sample in samples) / len(samples))
    if rms < 500:
        return None

    best_note = None
    best_power = 0.0
    for note, frequency in _note_frequencies():
        coefficient = 2 * math.cos(2 * math.pi * frequency / SAMPLE_RATE)
        previous = 0.0
        previous_previous = 0.0
        for sample in samples:
            current = sample + coefficient * previous - previous_previous
            previous_previous = previous
            previous = current

        power = (
            previous * previous
            + previous_previous * previous_previous
            - coefficient * previous * previous_previous
        )
        if power > best_power:
            best_note = note
            best_power = power

    return best_note


def _download_audio(url, output_directory):
    try:
        import yt_dlp
    except ImportError as error:
        raise RuntimeError(
            "Audio URL playback requires yt-dlp. "
            "Install the optional audio requirements."
        ) from error

    options = {
        "format": "bestaudio/best",
        "outtmpl": str(Path(output_directory) / "audio.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 10,
        "retries": 1,
        "max_filesize": MAX_AUDIO_BYTES,
    }

    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            info = downloader.extract_info(url, download=False)
            if info.get("_type") in ("playlist", "multi_video"):
                raise ValueError("Playlist URLs are not supported.")
            duration = info.get("duration")
            if duration and duration > MAX_AUDIO_SECONDS:
                raise ValueError(
                    f"Audio must be {MAX_AUDIO_SECONDS} seconds or shorter."
                )
            downloader.process_ie_result(info, download=True)
    except ValueError:
        raise
    except yt_dlp.utils.DownloadError as error:
        raise RuntimeError("Could not download audio from that URL.") from error

    files = [
        path for path in Path(output_directory).glob("audio.*")
        if path.is_file() and not path.name.endswith(".part")
    ]
    if not files:
        raise RuntimeError("The audio downloader did not create an audio file.")
    if files[0].stat().st_size > MAX_AUDIO_BYTES:
        raise ValueError("The downloaded audio exceeds the 20 MB limit.")
    return files[0]


def play_url(url):
    if os.name != "nt":
        raise RuntimeError("beepmusic is supported on Windows only.")

    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("beepmusic requires an HTTPS audio or YouTube URL.")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not supported.")

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError(
            "FFmpeg was not found. Install FFmpeg and add it to PATH."
        )

    import winsound

    with tempfile.TemporaryDirectory(prefix="scriptb-audio-") as temp_dir:
        audio_file = _download_audio(url, temp_dir)
        try:
            decoded = subprocess.run(
                [
                    ffmpeg,
                    "-v", "error",
                    "-i", str(audio_file),
                    "-vn",
                    "-ac", "1",
                    "-ar", str(SAMPLE_RATE),
                    "-t", str(MAX_AUDIO_SECONDS),
                    "-f", "s16le",
                    "pipe:1",
                ],
                check=True,
                capture_output=True,
                timeout=30,
            )
        except subprocess.TimeoutExpired as error:
            raise RuntimeError("Audio decoding exceeded the 30-second limit.") from error
        except subprocess.CalledProcessError as error:
            raise RuntimeError("FFmpeg could not decode the downloaded audio.") from error

        usable_length = len(decoded.stdout) - (len(decoded.stdout) % 2)
        sample_count = usable_length // 2
        samples = struct.unpack(
            f"<{sample_count}h",
            decoded.stdout[:usable_length],
        )

        for start in range(0, len(samples), FRAME_SIZE):
            frame = samples[start:start + FRAME_SIZE]
            note = _dominant_note(frame)
            if note is None:
                time.sleep(100 / 1000)
            else:
                frequency = round(440 * (2 ** ((note - 69) / 12)))
                winsound.Beep(frequency, 100)

    return True
