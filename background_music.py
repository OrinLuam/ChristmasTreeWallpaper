"""Loop local MP4 or PCM WAV background music on Windows."""

import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import winsound


def ffmpeg_path():
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        pass
    # The gesture environment can play music using the base Python's decoder.
    base = getattr(sys, "_base_executable", sys.executable)
    if base != sys.executable:
        result = subprocess.run(
            [base, "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
            capture_output=True, text=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode == 0 and Path(result.stdout.strip()).is_file():
            return result.stdout.strip()
    raise RuntimeError("Install FFmpeg or run python -m pip install imageio-ffmpeg to use a new MP4.")


class BackgroundMusic:
    def __init__(self, path, muted):
        self.path = path
        self.start_muted = muted
        self.playing = False
        self.playable = None
        self.temporary = None

    def playback_path(self):
        suffix = self.path.suffix.lower()
        if suffix == ".wav":
            return self.path
        if suffix != ".mp4":
            raise ValueError("Choose an MP4 or PCM WAV file")
        converted = self.path.with_suffix(".decoded.wav")
        signature = self.path.with_suffix(".sha256")
        if converted.is_file() and signature.is_file():
            digest = hashlib.sha256()
            with self.path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
            if signature.read_text(encoding="ascii").strip() == digest.hexdigest():
                return converted
        executable = ffmpeg_path()
        self.temporary = tempfile.TemporaryDirectory(prefix="christmas-music-", ignore_cleanup_errors=True)
        converted = Path(self.temporary.name) / "track.wav"
        result = subprocess.run(
            [executable, "-nostdin", "-loglevel", "error", "-i", str(self.path), "-map", "0:a:0",
             "-vn", "-c:a", "pcm_s16le", "-ar", "22050", "-ac", "2", str(converted)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "Could not decode the MP4 soundtrack")
        return converted

    def __enter__(self):
        if not self.start_muted:
            self.start()
        return self

    def start(self):
        if self.playing:
            return
        try:
            if self.playable is None:
                if not self.path.is_file():
                    raise FileNotFoundError(self.path)
                self.playable = self.playback_path().resolve()
            winsound.PlaySound(str(self.playable), winsound.SND_FILENAME | winsound.SND_ASYNC
                               | winsound.SND_LOOP | winsound.SND_NODEFAULT)
            self.playing = True
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
            self.release_track()
            print(f"Background music unavailable: {exc}", file=sys.stderr)

    def stop(self):
        if self.playing:
            winsound.PlaySound(None, 0)
            self.playing = False

    def toggle(self):
        try:
            if self.playing:
                self.stop()
            else:
                self.start()
        except (OSError, RuntimeError) as exc:
            print(f"Could not stop background music: {exc}", file=sys.stderr)
        return self.playing

    def release_track(self):
        self.playable = None
        if self.temporary is not None:
            self.temporary.cleanup()
            self.temporary = None

    def __exit__(self, *_):
        try:
            self.stop()
        except (OSError, RuntimeError):
            pass
        finally:
            self.release_track()
