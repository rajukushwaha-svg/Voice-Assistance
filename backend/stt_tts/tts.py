import pyttsx3

engine = None


def get_engine():
    global engine
    if engine is None:
        engine = pyttsx3.init()
        engine.setProperty('rate', 150)
    return engine

def text_to_speech(text):
    try:
        speaker = get_engine()
        speaker.say(text)
        speaker.runAndWait()
        return "TTS completed"
    except Exception as exc:
        return f"TTS unavailable: {exc}"

