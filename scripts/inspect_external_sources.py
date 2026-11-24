"""Capture official external screenshot licence/robots evidence and enforce path rules."""
import urllib.robotparser
from urllib.parse import urlsplit
from common import ROOT,read_json,write_json,download,utcnow,sha256

def main():
    items=read_json(ROOT/'configs/external_sources.json');evidence=[];cache={}
    for item in items:
        parts=urlsplit(item['url']);base=f'{parts.scheme}://{parts.netloc}'
        robot_url=base+'/robots.txt'
        if base not in cache:
            path=download(robot_url,ROOT/f'data/interim/download_manifests/external_policy/{parts.netloc}-robots.txt')
            text=path.read_text(encoding='utf-8-sig');parser=urllib.robotparser.RobotFileParser();parser.parse(text.splitlines())
            # Respect explicit training-use content signals as well as crawl exclusions.
            import re
            restricted=bool(re.search(r'(?im)^\s*content-signal\s*:.*ai-train\s*=\s*no',text))
            cache[base]=(parser,restricted,path)
        parser,restricted,path=cache[base]
        if not parser.can_fetch('NeuroPilot-Academic-DatasetPreparation',item['url']) or restricted:
            raise ValueError(f'Collection denied by current policy: {item["url"]}')
        licence_path=download(item['terms_url'],ROOT/f'data/interim/download_manifests/external_policy/{item["family"]}-licence.html')
        evidence.append({'source_url':item['url'],'family':item['family'],'split':item.get('split','val'),
            'terms_url':item['terms_url'],'terms_sha256':sha256(licence_path),
            'robots_url':robot_url,'robots_sha256':sha256(path),'path_allowed':True,'inspected_at':utcnow()})
    write_json(ROOT/'reports/statistics/external_policy.json',evidence)
    print(f'Policy evidence saved for {len(evidence)} public pages.')

if __name__=='__main__':main()
