"""Isolated UI failure fixture; no real credential or external reasoning request."""
import http.server,json,os,sys,threading,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent import console,gemini_interpreter as gi

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length','0')))
        if self.path=='/503':code=503;body=b'{"error":"Intentional controlled fixture outage"}'
        else:
            code=200;body=json.dumps({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"unsafe_action":"execute"}'}]}}]}).encode()
        self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

server=http.server.ThreadingHTTPServer(('127.0.0.1',8771),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
os.environ['GEMINI_API_KEY']='controlled-local-fixture-not-a-real-credential'
def fixture_interpret(command):
    route='/invalid' if 'invalid schema' in command.lower() else '/503'
    def opener(req,timeout):
        local=urllib.request.Request('http://127.0.0.1:8771'+route,data=req.data,headers={'Content-Type':'application/json'})
        return urllib.request.urlopen(local,timeout=timeout)
    return gi.interpret(command,opener=opener)
console.interpret=fixture_interpret
console.build_app().queue().launch(server_name='127.0.0.1',server_port=7863)
