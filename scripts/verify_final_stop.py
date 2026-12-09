import http.server,threading,time,json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
import psutil
sys.path.insert(0,'scripts');from final_gradio_verification import execute,OUT
hit=threading.Event()
class Handler(http.server.BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  slow=self.path.startswith('/slow')
  if slow:hit.set();time.sleep(12)
  body=b'<!doctype html><h1>Controlled slow search</h1><form action="/slow"><input type="search" name="q" aria-label="Search collection"><button>Search</button></form>'
  try:self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
  except (BrokenPipeError,ConnectionResetError):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',8769),Handler);threading.Thread(target=server.serve_forever,daemon=True).start();r={'scope':'Controlled slow loopback navigation; no downloads'}
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=True);page=b.new_page(viewport={'width':1560,'height':1100})
 r['setup']=execute(page,'T26_setup','Open http://127.0.0.1:8769/','acceptance_stop',7862)
 page.get_by_role('textbox',name='Instruction',exact=True).fill('Search for solar papers.');page.get_by_role('button',name='Run instruction',exact=True).click()
 deadline=time.monotonic()+30
 while not hit.is_set() and time.monotonic()<deadline:page.wait_for_timeout(200)
 assert hit.is_set(),'Worker did not reach controlled slow page'
 owned=[]
 for proc in psutil.process_iter(['pid','name','cmdline']):
  cmd=proc.info['cmdline'] or []
  if any('run_agent_command.py' in a for a in cmd):
   try:
    path=Path(cmd[cmd.index('--request')+1]);request=json.loads(path.read_text())
    if request.get('command')=='Search for solar papers.' and request.get('current_url')=='http://127.0.0.1:8769/':owned=[proc]+proc.children(recursive=True)
   except (ValueError,OSError,psutil.Error):pass
 r['owned_processes_before']=[x.pid for x in owned];started=time.perf_counter();page.get_by_role('button',name='Stop',exact=True).click();page.wait_for_timeout(1800)
 r['stop_status']=page.get_by_role('textbox',name='Status',exact=True).input_value();r['elapsed_seconds']=time.perf_counter()-started;r['remaining_owned_processes']=[x.pid for x in owned if psutil.pid_exists(x.pid)]
 page.screenshot(path=str(OUT/'stop_button.png'),full_page=True)
 r['next_instruction']=execute(page,'stop_recovery','Open http://127.0.0.1:8766/','stop_recovery',7862,navigate=False)
 b.close()
server.shutdown();(OUT/'acceptance_stop_verification.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print('Stop:',r['stop_status'],'remaining child processes:',r['remaining_owned_processes'],'next task:',r['next_instruction']['status'])
