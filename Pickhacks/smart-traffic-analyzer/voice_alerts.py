import os
import numpy as np
import sounddevice as sd
from elevenlabs.client import ElevenLabs
from dotenv import load_dotenv

load_dotenv()
el_client = ElevenLabs(api_key=os.getenv("ELEVENLABS_API_KEY"))

_MESSAGES = {
    "emergency":           "Attention: all vehicles clear the intersection.",
    "pedestrians_on_road": "Pedestrians are on the road.",
    "do_not_cross":        "Warning, do not cross.",
    "walk":                "Walk.",
    "wait":                "Wait.",
    "status":              None,   # uses details directly
}

_SAMPLE_RATE = 22050  # matches pcm_22050 output format

def play_alert(event_type: str, details: str = ""):
    text = _MESSAGES.get(event_type)
    if text is None:
        text = details
    if not text:
        return

    # Request raw PCM from ElevenLabs — no ffmpeg needed
    chunks = el_client.text_to_speech.convert(
        text=text,
        voice_id="21m00Tcm4TlvDq8ikWAM",  # Rachel (female)
        model_id="eleven_turbo_v2_5",
        output_format="pcm_22050",
    )
    audio_bytes = b"".join(chunks)
    audio_array = np.frombuffer(audio_bytes, dtype=np.int16)
    sd.play(audio_array, samplerate=_SAMPLE_RATE)
    sd.wait()
