"""Start NeuroPilot with a hidden API-key prompt in the dedicated Gemini venv."""
import argparse
import getpass
import os
from pathlib import Path
import subprocess
import sys
import warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8503)
    parser.add_argument('--use-existing-key', action='store_true')
    parser.add_argument('--frontend', choices=['streamlit','console'],default='streamlit')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('Choose a port between 1024 and 65535.')
    root = Path(__file__).resolve().parents[1]
    python = root / '.venv-gemini/Scripts/python.exe'
    if not python.is_file():
        parser.error('The dedicated .venv-gemini environment is missing.')
    key = (os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY')) if args.use_existing_key else None
    if not key:
        try:
            # Refuse getpass's echoing fallback when no secure terminal is available.
            with warnings.catch_warnings():
                warnings.simplefilter('error', getpass.GetPassWarning)
                key = getpass.getpass('Google Gemini API key (hidden; not saved): ')
        except (getpass.GetPassWarning, EOFError):
            parser.error('A normal interactive terminal is required for hidden key entry.')
    if not key or len(key) > 512 or any(ord(c) <= 32 or ord(c) > 126 for c in key):
        parser.error('No valid API key entered. The server was not started.')
    child_env = {**os.environ, 'GEMINI_API_KEY': key,
                 'YOLO_CONFIG_DIR': str(root / '.tools/ultralytics'),
                 'MPLCONFIGDIR': str(root / '.tools/matplotlib')}
    print(f'Open http://127.0.0.1:{args.port}/'+(' and select Gemini API under Instruction interpreter.' if args.frontend=='streamlit' else ' for the automatic-source console.'))
    print('Using .venv-gemini. The key stays in process memory only. Press Ctrl+C to stop.')
    print('Use a free-tier project; this launcher cannot determine Google billing settings.')
    try:
        if args.frontend=='console':
            child_env['PYTHONPATH']=str(root/'src')
            child_env['NEUROPILOT_PORT']=str(args.port)
            command=[str(python),'-m','neuropilot.agent.console']
        else:command=[str(python), '-m', 'streamlit', 'run', str(root / 'src/neuropilot/agent/app.py'),
            '--server.address', '127.0.0.1', '--server.port', str(args.port), '--server.headless', 'true',
            '--server.fileWatcherType', 'none']
        result = subprocess.run(command,cwd=root,env=child_env)
        return result.returncode
    except KeyboardInterrupt:
        return 0
    finally:
        child_env.pop('GEMINI_API_KEY', None)
        key = None


if __name__ == '__main__':
    sys.exit(main())
