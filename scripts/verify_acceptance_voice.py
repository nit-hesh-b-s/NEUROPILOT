"""Actual Chrome upload/transcription, explicitly synthetic; no physical-mic claim."""
import json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from final_gradio_verification import OUT

with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True);page=b.new_page(viewport={'width':1560,'height':1100})
    page.goto('http://127.0.0.1:7862/');page.get_by_text('Voice instruction',exact=True).click()
    audio=OUT/'evidence/T29_synthetic.wav';started=time.perf_counter()
    # The first hidden file input belongs to the dataframe, not the recorder.
    page.get_by_role('button',name='Upload file',exact=True).click()
    with page.expect_response(lambda response:'/upload' in response.url and response.request.method=='POST') as uploaded:
        page.locator('input[type=file][accept*="audio/"]').set_input_files(str(audio.resolve()))
    assert uploaded.value.status==200,'Audio upload failed'
    # The waveform uses a shadow audio player, not an audio[src] in the light DOM.
    page.wait_for_timeout(1500)
    page.get_by_role('button',name='Transcribe into editable instruction',exact=True).click()
    deadline=time.monotonic()+90;transcript=''
    while time.monotonic()<deadline:
        transcript=page.get_by_role('textbox',name='Instruction',exact=True).input_value()
        if transcript.strip():break
        page.wait_for_timeout(500)
    row={'test_id':'T29','audio':str(audio),'scope':'Windows SAPI synthetic WAV uploaded through Chrome to local speech recognizer; not physical microphone',
         'expected_spoken_text':'Find three recent papers about recurrent neural networks and open the best abstracts.',
         'actual_transcript':transcript,'elapsed_seconds':time.perf_counter()-started,
         'physical_microphone_status':'BLOCKED: user previously chose to skip physical-microphone testing',
         'editable':page.get_by_role('textbox',name='Instruction',exact=True).is_editable()}
    page.screenshot(path=str(OUT/'evidence/T29_synthetic_transcription.png'),full_page=True)
    (OUT/'acceptance_voice.json').write_text(json.dumps(row,indent=2),encoding='utf-8');print(json.dumps(row));b.close()
