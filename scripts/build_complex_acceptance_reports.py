"""Consolidate retained executions; never infer an execution from an expected answer."""
import csv,hashlib,json,re,shutil,subprocess
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/FINAL_SYSTEM_VERIFICATION'
def read(name,default=None):
 p=OUT/name
 return json.loads(p.read_text(encoding='utf-8')) if p.is_file() else default
def link(path):
 p=Path(path);p=p if p.is_absolute() else ROOT/p
 try:return '['+p.name+']('+p.relative_to(OUT).as_posix()+')'
 except ValueError:return '['+p.name+']('+p.as_posix()+')'
def text(value):return str(value).replace('|','/').replace('\n',' ').strip()
def public(value):return re.sub('gemini','LLM',str(value),flags=re.I)
def result_state(row):
 r=row.get('result') or {}
 if r.get('state_path') and Path(r['state_path']).is_file():return json.loads(Path(r['state_path']).read_text())
 return r
def assessment(row,case):
 r=result_state(row);status=str(r.get('status',row.get('ui_status',''))).upper()
 if case['id'] in ['T20','T21'] and row.get('status')=='EXPECTED_REFUSAL':return 'EXPECTED_REFUSAL'
 if row.get('error'):return 'BLOCKED'
 if 'HTTP 503' in row.get('ui_text','') or 'HTTP 429' in row.get('ui_text',''):return 'BLOCKED'
 if status in ['SUCCESS']:return 'PASS'
 if status=='AWAITING_APPROVAL':
  complete=True
  for c in row.get('child_states',[]):
   g=c.get('goal',{});want=c.get('effective_requested_count',g.get('requested_count',g.get('result_limit',0)))
   rows=c.get('papers',c.get('results',[]));pool=c.get('candidate_papers',c.get('candidates',rows))
   complete &= len(rows)>=want and (bool(c.get('condition')) or len(pool)>=c.get('candidate_count',want))
   if g.get('open_abstracts'):complete &= all(a.get('abstract_verification',{}).get('status')=='verified' for a in rows)
  if case['id'] in ['T13','T14']:return 'PARTIAL'
  return 'PASS' if complete else 'PARTIAL'
 if status=='PARTIAL_SUCCESS':return 'PARTIAL'
 return 'FAIL' if status else 'NOT_RUN'

def main():
 suite=read('evidence/complex_instructions_supplied.json');assert len(suite['cases'])==35
 phases=['acceptance_live_first','acceptance_live_final','acceptance_worker_retest','acceptance_availability_retest',
         'acceptance_recorded_replays','acceptance_reference_replay','acceptance_short_reference_replay','acceptance_module_reference_replay','acceptance_module_reference_final']
 history={c['id']:[] for c in suite['cases']}
 for phase in phases:
  for row in read(phase+'.json',[]):
   if row['test_id'] in history:history[row['test_id']].append({**row,'evidence_file':phase+'.json'})
 fixtures={r['id']:r for r in read('acceptance_fixtures.json',[])}
 isolation=read('acceptance_isolation_final.json');stop=read('acceptance_stop_verification.json')
 voice=read('acceptance_voice.json');voice_run=read('acceptance_voice_execution.json');reasoning_fixture=read('acceptance_reasoning_fixture_ui.json')
 transfers=read('acceptance_download_verification.json',{})
 output=[];evidence_manifest=[]
 def retain_evidence(ident,path):
  source=Path(path)
  if not source.is_absolute():source=ROOT/source
  if not source.is_file():return str(source)
  digest=hashlib.sha256(source.read_bytes()).hexdigest()
  target=OUT/'evidence'/ident/(digest[:12]+'_'+source.name);target.parent.mkdir(parents=True,exist_ok=True)
  if not target.is_file():shutil.copy2(source,target)
  assert hashlib.sha256(target.read_bytes()).hexdigest()==digest
  evidence_manifest.append({'case':ident,'source':str(source),'retained':str(target),'sha256':digest})
  return str(target)
 for case in suite['cases']:
  ident=case['id'];attempts=history[ident];row=attempts[-1] if attempts else {}
  mode='Fresh live interpretation through actual Chrome Gradio UI; browser actions only where permitted' if attempts else 'Not executed'
  if row.get('execution_mode'):mode=row['execution_mode']
  if ident=='T18':mode='Validated deterministic explicit-URL/section grammar in actual Chrome through configured Gradio app; no LLM interpretation claimed'
  r=result_state(row);status=assessment(row,case);evidence=[row['evidence_file']] if row else [];notes=[]
  if ident in fixtures:
   row=fixtures[ident];r=row['actual'];status=row['status'];mode=row['execution_mode'];evidence=['acceptance_fixtures.json']
  if ident=='T26':
   r=stop or {};status='PASS' if stop and not stop['remaining_owned_processes'] and stop['next_instruction']['status']=='PASS' else 'NOT_RUN';mode='Local fixture: real Gradio Stop during slow browser search and actual recovery command';evidence=['acceptance_stop_verification.json']
  if ident=='T28':r=isolation or {};status=r.get('status','NOT_RUN');mode=r.get('execution_mode',mode);evidence=['acceptance_isolation_final.json']
  if ident=='T29':
   r={'speech':voice,'execution':voice_run};status='BLOCKED';mode='Synthetic audio upload/transcription plus fresh live LLM and Chrome supplement; physical microphone not executed';evidence=['acceptance_voice.json','acceptance_voice_execution.json']
   notes.append('Physical microphone was explicitly skipped by the user; the exact synthetic transcript and browser supplement are recorded separately.')
  if ident=='T30' and reasoning_fixture:
   r=reasoning_fixture;status=r['status'];mode=r['execution_mode'];evidence=['acceptance_reasoning_fixture_ui.json']
  if ident in transfers:
   transfer=transfers[ident];r=transfer['result'];evidence.append('acceptance_download_verification.json')
   status='PASS' if r['status']=='SUCCESS' and all(f['download_status']=='verified' for f in r['files']) else 'PARTIAL'
  if ident in ['T08','T09','T12','T13'] and 'replay' in mode.lower():notes.append('Final correction exercised using a recorded real provider response, not a fresh live interpretation. Earlier live failures/503 responses remain in attempt history.')
  if ident=='T19':notes.append('Actual academic search returned zero matches. No paper was invented; requested quantity not fulfilled.')
  if ident=='T25':notes.append('Intentional unavailable loopback source; failure handling was verified, but documents were not retrieved.')
  if ident=='T30':notes.append('Controlled failure fixture, not an outage of the real external provider. Earlier in-process simulation is retained separately.')
  if ident in ['T13','T14'] and status!='PASS':notes.append('File discovery completed; exact new targets still require explicit authorization/verified transfer. Earlier approvals are not reused.')
  if ident not in ['T22','T23','T24','T25','T26','T27','T28','T29','T30'] and r:
   actual_rows=r.get('results',[]);files=r.get('files',[])
  else:actual_rows=[];files=[]
  if ident=='T07' and actual_rows and not all(z.get('readme_url') for z in actual_rows):status='PARTIAL';notes.append('Some selected repositories lack verified README links.')
  checked=[]
  for check in case['expected_checks']:
   checked.append({'expected_check':check,'assessment':'See actual evidence and scope below; no human semantic-quality rating claimed'})
  screenshots=[]
  if row.get('screenshot'):screenshots.append(row['screenshot'])
  nested_traces=[]
  def observed_paths(value):
   if isinstance(value,dict):
    for key,item in value.items():
     if key in ['screenshot','screenshot_path','overlay_path','trace_path'] and isinstance(item,str):
      path=Path(item);path=path if path.is_absolute() else ROOT/path
      if path.is_file():
       if key=='trace_path':nested_traces.append(str(path))
       else:screenshots.append(str(path))
     elif isinstance(item,(dict,list)):observed_paths(item)
   elif isinstance(value,list):
    for item in value:observed_paths(item)
  if case['mode']=='fixture' or ident=='T29':observed_paths(r)
  for child in row.get('child_states',[]):
   for item in child.get('papers',child.get('results',[])):
    p=item.get('abstract_verification',item.get('inspection',{})).get('screenshot_path')
    if p:screenshots.append(p)
  trace=r.get('trace_path') if isinstance(r,dict) else None
  screenshots=[retain_evidence(ident,p) for p in dict.fromkeys(screenshots)]
  if trace:trace=retain_evidence(ident,trace)
  retained_traces=[retain_evidence(ident,p) for p in dict.fromkeys(nested_traces)]
  errors=[]
  for attempt in attempts:
   body=attempt.get('ui_text','').split('Final results')[-1].split('Download manager')[0]
   if attempt.get('status') in ['FAIL','BLOCKED','PARTIAL']:errors.append({'phase':attempt.get('phase',attempt.get('evidence_file')),'observed_status':attempt.get('status'),'detail':public(body[:2200]),'error':attempt.get('error')})
  entry={**case,'status':status,'execution_mode':mode,'notes':notes,'expected_check_assessment':checked,
    'elapsed_seconds':row.get('elapsed_seconds',r.get('elapsed_seconds') if isinstance(r,dict) else None),
    'actual_interpretation':row.get('actual_interpretation',(row.get('result') or {}).get('interpretation')),
    'actual_plan':row.get('prepared',r.get('task_summaries',r.get('plan')) if isinstance(r,dict) else None),
    'actual_output':r,'actual_records':actual_rows,'file_targets':files,
    'evidence_files':evidence,'screenshots':list(dict.fromkeys(screenshots)),
    'trace_path':trace,'additional_trace_paths':retained_traces,'attempt_history':[{'evidence_file':a['evidence_file'],'phase':a.get('phase'),'ui_status':a.get('ui_status'),'observed_status':a.get('status'),'elapsed_seconds':a.get('elapsed_seconds'),'screenshot':a.get('screenshot')} for a in attempts],
    'encountered_errors':errors}
  output.append(entry)
 counts=Counter(r['status'] for r in output);modes=Counter(r['execution_mode'] for r in output)
 assert len(output)==35 and len({r['id'] for r in output})==35
 document={'suite':suite['suite'],'generated_utc':datetime.now(timezone.utc).isoformat(),
   'input_sha256':hashlib.sha256((OUT/'evidence/complex_instructions_supplied.json').read_bytes()).hexdigest(),
   'policy':suite['evaluation_policy'],'counts':{s:counts.get(s,0) for s in suite['evaluation_policy']},'execution_modes':dict(modes),'cases':output,
   'limitations':['No overall success percentage: live, fixture, refusal, blocked and replay workloads differ.',
    'Relevance uses source metadata and lexical topic matching; no independent human scientific-quality assessment.',
    'Current key-bearing process predates the last T12/T13 compiler corrections; restart required to load them.',
    'Physical microphone unverified. Arbitrary-site automation and universal correctness are not established.']}
 (OUT/'complex_task_results.json').write_text(json.dumps(document,indent=2),encoding='utf-8')
 (OUT/'evidence/evidence_manifest.json').write_text(json.dumps(evidence_manifest,indent=2),encoding='utf-8')
 fields=['id','category','priority','mode','approval','instruction','status','execution_mode','elapsed_seconds','evidence','notes']
 with (OUT/'complex_task_results.csv').open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
  for row in output:writer.writerow({**{k:row.get(k,'') for k in fields},'evidence':'; '.join(row['evidence_files']),'notes':'; '.join(row['notes'])})
 lines=['# Complex instruction execution results','',
  'All 35 supplied cases are retained below. Expected checks are test criteria, not claimed outputs. Each status applies only to its stated execution scope. Pending approval is not a completed download.',
  '', '| Case | Final status | Execution scope |','|---|---|---|']
 lines.extend(f"| {r['id']} | {r['status']} | {text(r['execution_mode'])} |" for r in output)
 passed=['# Verified successful cases','', 'Only PASS cases appear here. Replay and fixture scopes remain explicit; they are not fresh live-model benchmarks.']
 incomplete=['# Unresolved, partial and blocked cases','', 'Earlier failures are also retained in the complete report and original phase JSON files.']
 for row in output:
  actual=row['actual_output'];summary=actual.get('summary',{}) if isinstance(actual,dict) else {}
  part=[f"## {row['id']} — {row['category']} ({row['status']})",'', '> '+row['instruction'],'',
    '**Expected checks**','']+['- '+x for x in row['expected_checks']]+['',
    '**Execution scope:** '+row['execution_mode'],
    '**Observed counts/status:** '+text(summary or {'status':actual.get('status') if isinstance(actual,dict) else None}),
    '**Duration:** '+str(row['elapsed_seconds'])+' seconds; this is the recorded final attempt/procedure, not a pooled benchmark.',
    '**Evidence:** '+', '.join(link(OUT/x) for x in row['evidence_files']),
    '**Trace:** '+(link(row['trace_path']) if row['trace_path'] else 'See procedure/subtask traces in the linked JSON evidence.'),'']
  if row['actual_records']:
   part+=['| Actual title | Source / abstract URL | Date | Authors |','|---|---|---|---|']
   part += [f"| {text(x.get('title',''))} | {text(x.get('abstract_url',x.get('url','')))} | {x.get('published_date','unavailable')} | {text('; '.join(x.get('authors',[])))} |" for x in row['actual_records']]
   part+=['']
  if row['file_targets']:
   part+=['**Exact file targets / outcomes**','']
   for x in row['file_targets']:
    part += ['- '+text(x.get('url'))+' → '+text(x.get('destination'))+'; limit '+str(x.get('max_bytes'))+' bytes; approval '+str(x.get('approval_status'))+'; download '+str(x.get('download_status'))+'.']
  part+=['']+['- '+n for n in row['notes']]
  if row['screenshots']:part+=['','**Genuine screenshots:** '+', '.join(link(p) for p in row['screenshots'])]
  part+=['','**Before/after attempts:**']
  part += ['- '+str(a.get('phase',a['evidence_file']))+': '+str(a['observed_status'])+'; '+link(OUT/a['evidence_file']) for a in row['attempt_history']]
  if row['encountered_errors']:
   part+=['','**Encountered errors (preserved):**']+['- '+text(x.get('detail') or x.get('error')) for x in row['encountered_errors']]
  part+=['','Actual interpreted fields, validated plan, record metadata, postconditions, timings and retry fields are stored in the linked machine evidence. Missing fields are not invented.','']
  lines+=part
  if row['status']=='PASS':passed+=part
  elif row['status']!='EXPECTED_REFUSAL':incomplete+=part
 (OUT/'COMPLEX_TEST_RESULTS.md').write_text('\n'.join(lines),encoding='utf-8')
 (OUT/'PASSED_COMPLEX_TASKS.md').write_text('\n'.join(passed),encoding='utf-8')
 (OUT/'FAILED_PARTIAL_BLOCKED_TASKS.md').write_text('\n'.join(incomplete),encoding='utf-8')
 tests=[]
 for name in ['release_12','acceptance_release_15','acceptance_final_18','module_final_19','final_build_20']:
  path=OUT/(name+'.xml')
  if path.is_file():
   s=ET.parse(path).getroot();s=s.find('testsuite') if s.tag=='testsuites' else s
   tests.append({'report':name+'.xml',**s.attrib})
 git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
 release_lines=['# Final release assessment','', '**Release: CONDITIONAL**','',
  f"Supplied cases: {len(output)}. Executed/procedurally exercised: {sum(r['status']!='NOT_RUN' for r in output)}. Counts: "+', '.join(f'{k} {counts.get(k,0)}' for k in suite['evaluation_policy'])+'.',
  '', 'Fresh-live, controlled fixture, recorded-response replay and transport simulation scopes are listed for every case in [the complete report](COMPLEX_TEST_RESULTS.md). They are not combined into a success percentage.',
  '', 'The current key-bearing console requires a restart to load the final two compiler corrections. They were verified using genuine recorded responses and actual Chrome workers; fresh live promotion is not claimed. Some provider calls returned HTTP 503. Physical microphone remains unverified.',
  '', '## Automated verification','']
 release_lines[release_lines.index('## Automated verification'):release_lines.index('## Automated verification')]=['## Execution modes','', '| Scope | Cases |','|---|---|']+[f'| {text(k)} | {v} |' for k,v in modes.items()]+['']
 release_lines += ['- '+link(OUT/t['report'])+': '+str(t.get('tests'))+' tests, '+str(t.get('failures'))+' failures, '+str(t.get('errors'))+' errors, '+str(t.get('skipped'))+' skipped; '+str(t.get('time'))+' seconds.' for t in tests]
 release_lines += ['', 'One synthetic YOLO training experiment was explicitly deselected. No model retraining was performed. The full-suite log records the one Starlette/AnyIO deprecation warning. Earlier environment and intermediate test failures remain available; overlapping runs are not pooled.',
  '', '## Browser, safety and downloads','',
  '- Actual installed Chrome was used for the live and browser-fixture cases. Headless operation is stated in worker provenance.',
  '- Slow-search Stop terminated all recorded owned processes; the next task succeeded. Two separate Gradio sessions retained distinct topics and disabled unrelated approvals.',
  '- Saved verified files and CSV/JSON exports were served by Gradio; source hashes and modification times remained unchanged during restore.',
  '- Corrupt PDF and ZIP traversal fixtures were rejected. No archive was extracted. Authorization/target mismatch and idempotency checks use controlled fixtures.',
  '- Physical-microphone execution and abrupt cancellation during an active approved file transfer are not established by these checks.',
  '- Exact T13/T14 transfer outcomes are in `acceptance_download_verification.json` when approved; no historical approval is applied to those new targets.',
  '- The earlier separately approved three-PDF batch is supplemental evidence in `external_batch_verification.json`; it is not counted as T13 execution.',
  '- Five independent reinforcement-learning paraphrases retained equivalent actual core constraints: [recorded comparison](paraphrase_equivalence.json). Live result sets were not forced to be identical.',
  '', '## Preservation and Git','',
  'All 16 artifacts in the existing model/dataset/report hash snapshot remain unchanged: [preservation evidence](preservation_final.json). This is a bounded snapshot check, not a claim of hashing every raw file.',
  '', 'Git revision at report generation: `'+git+'`. Recoverable source checkpoint: `source_checkpoint_before_fixes.zip`. Task-modified existing files are listed in `changed_from_checkpoint.json`; unrelated workspace changes were preserved.',
  '', 'Root causes, corrections and verification scopes are recorded in [the defect log](DEFECTS_FIXED.md). Original failure attempts remain in the complete report and phase JSON/XML files.',
  '', '## Start the final build','',
  'Stop the old 7861 terminal with Ctrl+C, then run in PowerShell:', '', '```powershell',
  'cd "C:\\Users\\nithe\\OneDrive\\Documents\\ChatGPT\\NEUROPILOT-ANNDL"',
  '.\\.venv-gemini\\Scripts\\python.exe scripts/start_llm.py --frontend console --port 7861','```','',
  'Enter the API key only at the private terminal prompt. Open [NeuroPilot](http://127.0.0.1:7861/). Routine search/inspection runs automatically; only approve displayed exact file targets you intend to save.',
  '', 'No claim of universal correctness or independent human semantic review is made.']
 (OUT/'FINAL_RELEASE_ASSESSMENT.md').write_text('\n'.join(release_lines),encoding='utf-8')
 print(json.dumps({'counts':dict(counts),'cases':len(output),'modes':dict(modes)},indent=2))

if __name__=='__main__':main()
