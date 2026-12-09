"""Start the additive React console; existing Gradio launcher remains unchanged."""
import argparse,getpass,os,sys,warnings
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=7865);p.add_argument('--ask-key',action='store_true');a=p.parse_args()
    if not 1024<=a.port<=65535:p.error('Choose a port between 1024 and 65535.')
    if a.ask_key:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error',getpass.GetPassWarning)
                key=getpass.getpass('External reasoning API key (hidden; not saved): ')
        except (getpass.GetPassWarning,EOFError):p.error('Use a normal interactive terminal for hidden key entry.')
        if not key or len(key)>512 or any(ord(c)<=32 or ord(c)>126 for c in key):p.error('Invalid key format.')
        os.environ['GEMINI_API_KEY']=key
    if not (Path(__file__).resolve().parents[1]/'frontend/dist/index.html').exists():p.error('Build frontend first: cd frontend; npm run build')
    import uvicorn
    print(f'NeuroPilot React: http://127.0.0.1:{a.port} (local only)')
    uvicorn.run('neuropilot.agent.react_api:app',host='127.0.0.1',port=a.port,log_level='warning')
if __name__=='__main__':main()
