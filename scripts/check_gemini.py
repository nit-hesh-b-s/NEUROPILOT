"""Check Gemini configuration or explicitly request a live, non-executing plan preview."""
import argparse
import json
from pathlib import Path
import os
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from neuropilot.agent.gemini_interpreter import configured,interpret,compile_decision,DEFAULT_MODEL,GeminiError

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--live',action='store_true',help='Send instruction to Google using configured key; never executes browser actions')
    p.add_argument('--instruction',default='Find two recent papers about transformer architectures, open their abstracts, and let me download the PDFs.')
    args=p.parse_args()
    if not args.live:
        print(json.dumps({'key_configured':configured(),'model':os.environ.get('NEUROPILOT_GEMINI_MODEL',DEFAULT_MODEL),
            'network_request_sent':False,'Qwen_training':False}))
        return
    try:
        info=interpret(args.instruction)
        compiled=compile_decision(info,'https://arxiv.org')
        print(json.dumps(compiled,indent=2))
    except GeminiError as exc:
        p.exit(1,str(exc)+'\n')

if __name__=='__main__':main()
