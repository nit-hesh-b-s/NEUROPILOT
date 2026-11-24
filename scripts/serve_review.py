"""Serve annotation review from an absolute workspace root, independent of caller CWD."""
import argparse
import functools
import http.server
import json
from pathlib import Path
from urllib.parse import urlsplit,unquote
from common import ROOT,utcnow,write_json

class ReviewHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        path=unquote(urlsplit(self.path).path)
        if path=='/':
            self.send_response(302);self.send_header('Location','/data/interim/annotation_review/index.html');self.end_headers();return
        if path=='/health':
            body=json.dumps({'service':'neuropilot-annotation-review','workspace':str(ROOT),'status':'ok'}).encode()
            self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
        if path=='/favicon.ico':self.send_response(204);self.end_headers();return
        allowed=('/data/interim/annotation_review/','/data/raw/custom_screenshots/','/data/processed/webui/images/')
        resolved=(ROOT/path.lstrip('/')).resolve()
        if not path.startswith(allowed) or ROOT.resolve() not in resolved.parents:
            self.send_error(404,'Only review assets are served');return
        super().do_GET()
    def list_directory(self,path):
        self.send_error(404,'Directory listing disabled');return None
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        super().end_headers()

def make_server(port=8765,root=None):
    return http.server.ThreadingHTTPServer(('127.0.0.1',port),functools.partial(ReviewHandler,directory=str(root or ROOT)))

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);args=p.parse_args()
    if not (ROOT/'data/interim/annotation_review/index.html').is_file():
        raise SystemExit('Generate the interface first: python scripts/review_annotations.py')
    try:server=make_server(args.port)
    except OSError as exc:raise SystemExit(f'Cannot bind 127.0.0.1:{args.port}: {exc}. Choose another --port; no existing process was stopped.')
    import os
    url=f'http://127.0.0.1:{server.server_port}/data/interim/annotation_review/index.html'
    write_json(ROOT/'reports/validation/review_server.json',{'pid':os.getpid(),'port':server.server_port,'url':url,'root':str(ROOT),'started_at':utcnow()})
    print(f'NeuroPilot review server: {url}\nServing {ROOT}\nKeep this terminal open. Ctrl+C stops only this server.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
