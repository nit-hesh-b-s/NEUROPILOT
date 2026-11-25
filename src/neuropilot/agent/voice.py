"""Local, in-memory speech recognition. No browser actions or audio logging."""
from pathlib import Path
import hashlib
import io
import time

ROOT=Path(__file__).resolve().parents[3]
MODEL_DIR=ROOT/'artifacts/weights/faster-whisper-tiny.en'
MAX_AUDIO_BYTES=10*1024*1024
MAX_AUDIO_SECONDS=30


class SpeechError(ValueError):
    pass


def audio_digest(data):
    return hashlib.sha256(data).hexdigest()


def decode_recording(data):
    if not data:
        raise SpeechError('The recording is empty. Record a spoken instruction first.')
    if len(data)>MAX_AUDIO_BYTES:
        raise SpeechError('Recording exceeds the 10 MiB limit. Record at most 30 seconds.')
    try:
        from faster_whisper.audio import decode_audio
        samples=decode_audio(io.BytesIO(data),sampling_rate=16000)
    except Exception as exc:
        raise SpeechError('Audio could not be decoded. Use the recorder or a valid WAV recording.') from exc
    import numpy as np
    duration=len(samples)/16000
    if duration<0.2:
        raise SpeechError('Recording is too short. Speak a complete instruction.')
    if duration>MAX_AUDIO_SECONDS:
        raise SpeechError('Recording exceeds 30 seconds. Use a shorter instruction.')
    if not np.isfinite(samples).all() or float(np.sqrt(np.mean(samples**2)))<0.002:
        raise SpeechError('No audible speech detected. Check the microphone and record again.')
    return samples,duration


class SpeechRecognizer:
    def __init__(self,model_dir=MODEL_DIR):
        model_dir=Path(model_dir)
        if not (model_dir/'source.json').is_file():
            raise SpeechError('Local speech model is unavailable. Run scripts/setup_voice_model.py; typed commands still work.')
        try:
            from faster_whisper import WhisperModel
            self.model=WhisperModel(str(model_dir),device='cpu',compute_type='int8',
                                   cpu_threads=2,num_workers=1,local_files_only=True)
        except Exception as exc:
            raise SpeechError('Speech recognition could not initialize. Typed commands remain available. '+type(exc).__name__) from exc

    def transcribe(self,data):
        started=time.perf_counter()
        samples,duration=decode_recording(data)
        try:
            segments,info=self.model.transcribe(samples,language='en',beam_size=3,
                initial_prompt='Browser instructions. Kaggle, arXiv, Wikipedia, convolutional neural networks, datasets, PDFs.',
                vad_filter=True,condition_on_previous_text=False,temperature=0)
            text=' '.join(s.text.strip() for s in segments if s.text.strip()).strip()
        except Exception as exc:
            raise SpeechError('Speech recognition failed; retry the recording or use typed input. '+type(exc).__name__) from exc
        if not text or not any(c.isalnum() for c in text):
            raise SpeechError('No speech was recognized. Record again or type the instruction.')
        return {'text':text,'audio_sha256':audio_digest(data),'duration_seconds':duration,
                'elapsed_seconds':time.perf_counter()-started,'model':'tiny.en',
                'device':'cpu','compute_type':'int8'}


def submission_key(audio_sha,transcript,context):
    """A completed voice submission stays consumed until audio, text or context changes."""
    import json
    return hashlib.sha256(json.dumps([audio_sha,transcript.strip(),context],sort_keys=True).encode()).hexdigest()
