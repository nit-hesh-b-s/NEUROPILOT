"""Register initial read-only source inspections performed before the Python env existed."""
from common import ROOT,read_json,write_json,sha256,utcnow

def main():
    manifest_path=ROOT/'data/interim/download_manifests/files.json'
    manifest=read_json(manifest_path)
    mapping={
      'docs/WEBUI_COPYRIGHT.txt':'https://raw.githubusercontent.com/js0nwu/webui/main/COPYRIGHT.txt',
      'docs/WEBUI_SOURCE_README.md':'https://raw.githubusercontent.com/js0nwu/webui/main/README.md',
      'docs/MIND2WEB_SOURCE_README.md':'https://raw.githubusercontent.com/OSU-NLP-Group/Mind2Web/main/README.md',
      'docs/WEBUI_SOURCE_CRAWLER.js':'https://raw.githubusercontent.com/js0nwu/webui/main/crawler/process.js',
      'docs/WEBUI_SOURCE_DATASET.py':'https://raw.githubusercontent.com/js0nwu/webui/a66277390db23f9c8baaa21d8189ab499339db7c/models/screenrecognition/ui_datasets.py',
      'data/interim/download_manifests/Mind2Web-parquet.json':'https://datasets-server.huggingface.co/parquet?dataset=osunlp%2FMind2Web',
      'data/interim/download_manifests/Mind2Web-first-rows.json':'https://datasets-server.huggingface.co/first-rows?dataset=osunlp%2FMind2Web&config=default&split=train',
      'data/interim/download_manifests/WebUI-github-tree.json':'https://api.github.com/repos/js0nwu/webui/git/trees/main?recursive=1'
    }
    for repo in ['osunlp/Mind2Web','biglab/webui-7k-elements','biglab/webui-7k']:
        name=repo.split('/')[-1]
        mapping[f'data/interim/download_manifests/{name}-info.json']=f'https://huggingface.co/api/datasets/{repo}'
        mapping[f'data/interim/download_manifests/{name}-tree.json']=f'https://huggingface.co/api/datasets/{repo}/tree/main?recursive=true&expand=false'
    for relative,url in mapping.items():
        path=ROOT/relative;key=str(path.relative_to(ROOT))
        if not path.exists():continue
        if key in manifest:
            if manifest[key]['sha256']!=sha256(path):raise ValueError(f'Source evidence changed: {relative}')
            continue
        manifest[key]={'path':key,'url':url,'status':'complete','size':path.stat().st_size,
            'sha256':sha256(path),'bytes_transferred':path.stat().st_size,'publisher_checksum_verified':False,
            'manifest_registered_after_transfer':True,'registered_at':utcnow(),
            'note':'Downloaded using PowerShell source inspection before/while Python environment setup; completion verified locally.'}
    write_json(manifest_path,manifest)
    terms=ROOT/'data/interim/download_manifests/webui-terms-acceptance.json'
    acceptance=read_json(terms)
    acceptance.update(authorization_source='Explicit user reply in this Codex chat',
        user_reply='I accept the WebUI terms; download the subset',terms_sha256=sha256(ROOT/'docs/WEBUI_COPYRIGHT.txt'))
    write_json(terms,acceptance)
    installer=ROOT/'.tools/python-installer.exe'
    write_json(ROOT/'reports/statistics/infrastructure_downloads.json',{'python_installer':{
        'url':'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe',
        'size':installer.stat().st_size,'sha256':sha256(installer),'status':'complete',
        'note':'Existing Python 3.11.9 discovered outside PATH; virtual environment uses C:/tmp/Python311.'},
        'browser_build':'chromium_headless_shell-1223','dependency_manifest':'requirements-datasets.lock.txt',
        'budget_category':'Infrastructure; separate from raw dataset transfer budget'})

if __name__=='__main__':main()
