"""Loopback-only static server for the functional agent fixture."""
import argparse
import functools
import http.server
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',type=int,default=8766)
    args=p.parse_args()
    root=Path(__file__).resolve().parents[1]/'fixtures/agent_demo'
    server=http.server.ThreadingHTTPServer(('127.0.0.1',args.port),
        functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
    print(f'Agent fixture: http://127.0.0.1:{args.port}/',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__=='__main__':
    main()
