"""Refresh official, pinned metadata without fetching dataset payloads."""
from common import ROOT, download, read_json, write_json, utcnow
REPOS = ['osunlp/Mind2Web','biglab/webui-7k-elements','biglab/webui-7k']

def main():
    snapshots = []
    for repo in REPOS:
        name = repo.split('/')[-1]
        folder = ROOT/'data/interim/download_manifests/source_snapshots'/name
        info = read_json(download(f'https://huggingface.co/api/datasets/{repo}',folder/'info.json'))
        revision = info['sha']
        tree = read_json(download(f'https://huggingface.co/api/datasets/{repo}/tree/{revision}?recursive=true&limit=1000',folder/'tree.json'))
        download(f'https://huggingface.co/datasets/{repo}/raw/{revision}/README.md',folder/'README.md')
        snapshots.append({'repository':repo,'revision':revision,'inspected_at':utcnow(),
                          'files':tree,'gated':info.get('gated'), 'card':info.get('cardData')})
    write_json(ROOT/'reports/statistics/sources.json',snapshots)
    # A pinned conversion revision is necessary because refs/convert/parquet can change.
    folder = ROOT/'data/interim/download_manifests/source_snapshots/Mind2Web'
    revision=read_json(download('https://huggingface.co/api/datasets/osunlp/Mind2Web/revision/refs%2Fconvert%2Fparquet',folder/'conversion.json'))['sha']
    download(f'https://huggingface.co/api/datasets/osunlp/Mind2Web/tree/{revision}?recursive=true&limit=1000',folder/'conversion-tree.json')
    download('https://datasets-server.huggingface.co/parquet?dataset=osunlp%2FMind2Web',folder/'parquet.json')
    print('Saved source metadata and revisions; no WebUI payload downloaded.')

if __name__ == '__main__': main()
