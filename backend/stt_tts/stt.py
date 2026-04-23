import whisper
import tempfile
import os
import shutil
import subprocess
import time
import imageio_ffmpeg

model = None


def get_model():
    global model
    if model is None:
        model = whisper.load_model("base")
    return model


def speech_to_text(audio_bytes):
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path is None:
        ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    os.environ["PATH"] = os.path.dirname(ffmpeg_path) + os.pathsep + os.environ.get("PATH", "")

    fd, temp_path = tempfile.mkstemp(suffix=".wav")
    try:
        with os.fdopen(fd, "wb") as tmp:
            tmp.write(audio_bytes)

        try:
            result = get_model().transcribe(temp_path)
        except FileNotFoundError as exc:
            raise RuntimeError(
                "ffmpeg was not found while processing audio. Install ffmpeg and restart the app."
            ) from exc
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(
                "Audio decoding failed. Try a different recording or confirm ffmpeg is installed correctly."
            ) from exc
    finally:
        for _ in range(5):
            try:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                break
            except PermissionError:
                time.sleep(0.2)
    return result["text"]

