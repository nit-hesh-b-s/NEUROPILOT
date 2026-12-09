"""Vendor-neutral launcher for the existing local research workspace."""
import argparse
from pathlib import Path
import subprocess
import sys

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=7867)
    parser.add_argument('--frontend',choices=['react','console'],default='react')
    parser.add_argument('--use-existing-key',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    # Retain the established interpreter environment; do not duplicate dependencies.
    python=root/'.venv-gemini/Scripts/python.exe'
    if not python.is_file():parser.error('The existing application environment is missing.')
    if args.frontend=='react':
        command=[str(python),str(root/'scripts/start_react.py'),'--port',str(args.port)]
        if not args.use_existing_key:command.append('--ask-key')
    else:
        command=[str(python),str(root/'scripts/start_gemini.py'),'--frontend','console','--port',str(args.port)]
        if args.use_existing_key:command.append('--use-existing-key')
    try:return subprocess.call(command,cwd=root)
    except KeyboardInterrupt:return 0

if __name__=='__main__':sys.exit(main())
