# Voice commands

Voice uses the existing pipeline: local speech-to-text, editable transcript, actual BiLSTM inference, restricted planner, DOM/YOLO grounding, Playwright and verification. Typed controls remain available.

## Launch and use

Run these in separate PowerShell terminals from the repository. Reuse the existing services if they already respond.

```powershell
.\.venv-gpu\Scripts\python.exe scripts/serve_agent_fixture.py --port 8766
```

```powershell
.\.venv-gpu\Scripts\python.exe -m streamlit run src/neuropilot/agent/app.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --server.fileWatcherType none --browser.gatherUsageStats false
```

Open http://127.0.0.1:8502 in Chrome. Select automation browser chrome for installed Google Chrome; chromium is an explicit fallback. Automation uses isolated contexts without your normal Chrome profile.

1. Set Starting page URL to http://127.0.0.1:8766/.
2. Expand Voice Commands. Click Record, permit microphone access, speak a short English instruction and stop.
3. Play the recording if desired. Click Transcribe recording.
4. Inspect Recognized text and correct Editable voice transcript.
5. Click Execute Voice Command. Transcription alone never starts browser execution.
6. Read the raw prediction, deterministic plan, grounding method, status, screenshot and trace.

Try "Search for graph algorithms". For a PDF, start at http://127.0.0.1:8766/paper.html and say "Download the PDF". The exact source and destination appear before a separate confirmation. Cancel sends no download request. Voice input cannot bypass PDF approval.

Clear voice recording and transcript resets audio/transcription without discarding pending PDF approval. Confirm or cancel that approval before another command. Rerenders do not transcribe or execute automatically. Consumed voice submissions stay disabled until cleared, rerecorded or edited.

Back navigation replays public URL history. A fresh session has no previous public page and requests clarification. Cookies/login state and scroll positions are not retained between commands.

## Local model and setup

faster-whisper 1.2.1 uses tiny.en on CPU, INT8, with two threads. Streamlit caches the recognizer between rerenders. Runtime model loading is local-only and happens on an explicit transcription request. Speech failures leave typed input operational.

Sources: [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [model](https://huggingface.co/Systran/faster-whisper-tiny.en), [native Streamlit recorder](https://docs.streamlit.io/develop/api-reference/widgets/st.audio_input).

Model revision: 0d3d19a32d3338f10357c0889762bd8d64bbdeba. File hashes and package versions are recorded in artifacts/weights/faster-whisper-tiny.en/source.json and the final verification report. Neither existing neural checkpoint was changed.

For a new environment only:

```powershell
.\.venv-gpu\Scripts\python.exe -m pip install -r requirements-voice.txt
.\.venv-gpu\Scripts\python.exe scripts/setup_voice_model.py
```

Later setup runs verify hashes and reuse the downloaded model. requirements-voice.lock.txt records the actual environment. This prepared workspace does not need reinstallation.

## Privacy and errors

Audio is limited to 30 seconds and 10 MiB. Empty, short, silent, malformed and oversized recordings are rejected. Raw microphone audio stays in memory and is not permanently saved or logged. Only an explicitly executed command enters the existing command trace, as for typed input. Clear the recording after use.

If Chrome denies access, change microphone site settings and record again. If an input is missing, reconnect or choose the intended device in Windows/Chrome settings. The native widget reports capture errors and typed input remains available. Inspect transcripts: names, punctuation and quantities can be misheard. Intent confidence does not guarantee correct slot boundaries.

## Actual verification

See [voice results](../reports/final_chrome_verification/voice_tests.json) and [functional audit](../reports/final_chrome_verification/FINAL_FUNCTIONAL_AUDIT.md). Automated microphone inputs are clearly labelled Windows SAPI synthetic prerecorded WAVs. A physical-microphone check has its own separate observation record; it is never inferred from synthetic tests.

Chrome recording/transcription cases recognized:
- Search for graph algorithms.
- Open Wikipedia.
- Search for Artificial Neural Networks.
- Scroll down 500 pixels.
- Go back.
- Download the PDF.
- Delete all files on my computer.

Actual ASR and the unchanged BiLSTM were used. The local search transcript was edited before explicit execution. The PDF voice command stopped for confirmation; the unsafe command was rejected. Playback, silence rejection and actual Chrome permission denial were separately tested. Missing-device behavior was simulated and labelled as such. Unit tests cover empty/malformed audio, unavailable speech initialization and duplicate-submission keys.

Run checks into fresh evidence directories:

```powershell
.\.venv-gpu\Scripts\python.exe scripts/test_neuropilot_chrome.py --voice-only --output reports/final_chrome_verification/runs/next_voice
.\.venv-gpu\Scripts\python.exe scripts/test_voice_edge_cases.py --output reports/final_chrome_verification/runs/next_edges
```

These are functional demonstrations, not held-out dataset accuracy measurements.

Current physical-microphone status is recorded separately in the audit. A user-operated observation window ended without a transcript/Execute event; this is not counted as a successful physical test. Automated synthetic speech, playback, denial, silence and shared execution checks passed.
