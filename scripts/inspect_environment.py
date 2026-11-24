"""Record reproducible environment facts without disclosing user secrets."""
import importlib.metadata
import os
import platform
import shutil
import subprocess
import sys
from common import ROOT,write_json,utcnow

def main():
    packages={}
    for name in ['datasets','huggingface_hub','pandas','numpy','pyarrow','Pillow','playwright','PyYAML','tqdm','jsonschema','pytest','ImageHash']:
        try:packages[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:packages[name]=None
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True);browser_version=browser.version;browser.close()
    write_json(ROOT/'reports/statistics/environment.json',{'timestamp':utcnow(),'python':sys.version,
        'python_executable':sys.executable,'base_python':sys.base_prefix,'operating_system':platform.platform(),
        'free_disk_bytes':shutil.disk_usage(ROOT).free,'git':subprocess.check_output(['git','--version'],text=True).strip(),
        'packages':packages,'chromium':browser_version,'workspace':str(ROOT),'project_reports_found':[]})

if __name__=='__main__':main()
