"""Download the requested tiny.en speech model once, recording immutable provenance."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib
import importlib.metadata
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from neuropilot.agent.voice import MODEL_DIR


def main():
    manifest=MODEL_DIR/'source.json'
    if manifest.exists():
        source=json.loads(manifest.read_text(encoding='utf-8'))
        for name,digest in source['files'].items():
            assert hashlib.sha256((MODEL_DIR/name).read_bytes()).hexdigest()==digest,name
        print('Verified existing local speech model:',MODEL_DIR)
        return
    from huggingface_hub import HfApi,snapshot_download
    repo='Systran/faster-whisper-tiny.en'
    revision=HfApi(token=False).model_info(repo).sha
    MODEL_DIR.mkdir(parents=True,exist_ok=True)
    snapshot_download(repo_id=repo,revision=revision,local_dir=str(MODEL_DIR),token=False,
        allow_patterns=['config.json','model.bin','tokenizer.json','vocabulary.*','preprocessor_config.json'],
        max_workers=2)
    required=['config.json','model.bin','tokenizer.json','vocabulary.txt']
    for name in required:
        assert (MODEL_DIR/name).is_file(),name
    source={'source':'https://huggingface.co/'+repo,'revision':revision,
        'downloaded_at':datetime.now(timezone.utc).isoformat(),'model':'tiny.en',
        'device':'cpu','compute_type':'int8',
        'packages':{name:importlib.metadata.version(name) for name in ['faster-whisper','ctranslate2','huggingface-hub']},
        'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in MODEL_DIR.iterdir() if p.is_file()}}
    manifest.write_text(json.dumps(source,indent=2),encoding='utf-8')
    print(json.dumps(source,indent=2))


if __name__=='__main__':
    main()
