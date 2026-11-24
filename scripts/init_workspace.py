"""Create the dataset layout without placeholder data or overwriting existing files."""
from common import ROOT

def main():
    paths=['data/raw/mind2web','data/raw/webui','data/raw/custom_commands','data/raw/custom_screenshots',
        'data/interim/annotation_review','data/interim/mapping_candidates','data/interim/download_manifests',
        'data/processed/nlp','data/processed/mind2web','data/processed/webui/images','data/processed/webui/preview',
        'reports/figures','reports/statistics','reports/validation','scripts','configs','docs','tests','fixtures']
    paths += [f'data/processed/vision/{kind}/{split}' for kind in ['images','labels'] for split in ['train','val','test']]
    for path in paths:(ROOT/path).mkdir(parents=True,exist_ok=True)
    print('Dataset directories ready; existing content preserved.')

if __name__=='__main__':main()
