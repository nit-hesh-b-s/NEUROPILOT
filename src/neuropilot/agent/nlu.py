"""Read-only CPU BiLSTM inference with validation-calibrated abstention."""
from pathlib import Path
import sys
import json
import re
import hashlib
import time
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import torch
from bilstm_training import load_checkpoint
from nlp_metrics import entities
from common import read_json, read_jsonl, write_json, sha256

# Keep runtime tokenization identical to the retained training pipeline without
# importing its dataset schemas and annotation-review tools during app startup.
TOKEN_PATTERN = re.compile(r'\w+|[^\w\s]', re.UNICODE)


def normalize_scope(text):
    # Site scope is routing metadata, not an intent. Keep the original command in every trace.
    if re.match(r'^\s*(search|find)\b',text,re.I):
        return re.sub(r'\s+on\s+(?:arxiv(?:\.org)?|wikipedia)\.?\s*$','',text,flags=re.I)
    return text


class NLU:
    def __init__(self, checkpoint=None, calibration_path=None):
        selected = ROOT / 'artifacts/phase2/selection.json'
        name = read_json(selected).get('bilstm', {}).get('selected_run', 'bilstm_s2') if selected.exists() else 'bilstm_s2'
        self.path = Path(checkpoint or ROOT / 'artifacts/phase2' / name / 'best.pt')
        torch.set_num_threads(2)
        self.model, self.checkpoint = load_checkpoint(self.path, 'cpu')
        self.model.eval()
        self.sha256 = sha256(self.path)
        self.vocab = self.checkpoint['vocabulary']
        self.intents = {i:n for n,i in self.checkpoint['intent_to_id'].items()}
        self.tags = {i:n for n,i in self.checkpoint['slot_to_id'].items()}
        self.calibration_path = Path(calibration_path or ROOT / 'artifacts/agent/calibration.json')
        self.calibration = self.calibrate()
        self.threshold = self.calibration['threshold']

    @torch.inference_mode()
    def _logits(self, texts):
        matches = [list(TOKEN_PATTERN.finditer(t)) for t in texts]
        ids = [torch.tensor([self.vocab.get(m.group().casefold(),1) for m in row]) for row in matches]
        lengths = torch.tensor([len(i) for i in ids])
        padded = torch.nn.utils.rnn.pad_sequence(ids, batch_first=True, padding_value=0)
        return matches, self.model(padded, lengths)

    def calibrate(self, target_precision=0.95):
        path = ROOT / 'data/processed/training_tiered/nlp/val.jsonl'
        identity = {'checkpoint_sha256':self.sha256,'validation_sha256':sha256(path),
                    'target_precision':target_precision,'normalization':'trailing_known_site_scope_v1'}
        if self.calibration_path.exists():
            cached = read_json(self.calibration_path)
            if all(cached.get(k)==v for k,v in identity.items()):
                return cached
        rows = read_jsonl(path)
        _, (logits, _) = self._logits([normalize_scope(r['text']) for r in rows])
        confidence, predicted = logits.softmax(-1).max(-1)
        conf, pred = confidence.tolist(), predicted.tolist()
        correct = [p==r['intent_id'] for p,r in zip(pred,rows)]
        candidates = []
        for threshold in sorted(set([0.0]+conf)):
            indices = [i for i,c in enumerate(conf) if c>=threshold and self.intents[pred[i]]!='OUT_OF_SCOPE']
            if len(indices) >= max(10, len(rows)//5):
                precision = sum(correct[i] for i in indices)/len(indices)
                if precision >= target_precision:
                    candidates.append((len(indices), -threshold, precision, threshold))
        if candidates:
            accepted, _, precision, threshold = max(candidates)
        else:
            accepted, precision, threshold = 0, None, 1.01
        result = {**identity,'threshold':threshold,'validation_records':len(rows),
                  'accepted_records':accepted,'accepted_precision':precision,
                  'coverage':accepted/len(rows),'label_tier':'silver',
                  'method':'max validation coverage with target accepted intent precision; OOS always rejected'}
        write_json(self.calibration_path,result)
        return result

    @torch.inference_mode()
    def predict(self, text):
        start=time.perf_counter()
        if not text.strip():
            return {'intent':'OUT_OF_SCOPE','slots':[],'confidence':0.0,'accepted':False,
                    'reason':'Empty instruction','threshold':self.threshold}
        original_text=text
        text=normalize_scope(text)
        tokens=list(TOKEN_PATTERN.finditer(text))
        if not tokens or not any(c.isalnum() for c in text):
            return {'intent':'OUT_OF_SCOPE','slots':[],'confidence':0.0,'accepted':False,
                    'reason':'Instruction has no recognizable tokens','threshold':self.threshold}
        if len(tokens)>self.checkpoint['config']['max_tokens']:
            return {'intent':'OUT_OF_SCOPE','slots':[],'confidence':0.0,'accepted':False,
                    'reason':'Instruction exceeds trained token limit','threshold':self.threshold}
        matches,(intent_logits,slot_logits)=self._logits([text])
        probs=intent_logits.softmax(-1)[0]
        intent_id=int(probs.argmax())
        intent=self.intents[intent_id]
        confidence=float(probs[intent_id])
        tag_probs=slot_logits.softmax(-1)[0,:len(tokens)]
        tags=[self.tags[int(t)] for t in tag_probs.argmax(-1)]
        spans,invalid=entities(tags)
        slots=[]
        for kind,a,b in sorted(spans,key=lambda s:s[1]):
            lo,hi=tokens[a].start(),tokens[b-1].end()
            slots.append({'type':kind,'text':text[lo:hi],'start':lo,'end':hi,
                          'confidence':float(tag_probs[a:b].max(-1).values.mean())})
        accepted=intent!='OUT_OF_SCOPE' and confidence>=self.threshold
        return {'intent':intent,'slots':slots,'confidence':confidence,'threshold':self.threshold,
                'accepted':accepted,'reason':None if accepted else ('Unsupported intent' if intent=='OUT_OF_SCOPE' else 'Below validation-calibrated threshold'),
                'invalid_bio_transitions':invalid,'checkpoint_sha256':self.sha256,
                'normalized_input':text,'original_input':original_text,
                'elapsed_seconds':time.perf_counter()-start}
