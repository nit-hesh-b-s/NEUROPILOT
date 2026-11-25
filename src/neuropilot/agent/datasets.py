"""Public Kaggle metadata and explicit dataset candidates; never downloads automatically."""
import re
from urllib.parse import urlencode,urlparse
from .planner import ClarificationNeeded

KAGGLE='https://www.kaggle.com'
MAX_DATASET_BYTES=1024*1024*1024


def search_kaggle(page,query,count):
    url=KAGGLE+'/datasets?'+urlencode({'search':query})
    response=page.goto(url,wait_until='domcontentloaded',timeout=25000)
    if response and response.status in [401,403,429]:
        raise ClarificationNeeded('Kaggle denied this browser request. No download was attempted; retry later or use a permitted public link.')
    if response and response.status>=400:
        raise ClarificationNeeded('Kaggle returned HTTP '+str(response.status))
    metadata_url=KAGGLE+'/api/v1/datasets/list?'+urlencode({'search':query,'page':1,'pageSize':20})
    response=page.context.request.get(metadata_url,timeout=25000)
    if response.status in [401,403,429]:
        raise ClarificationNeeded('Kaggle public metadata is unavailable (HTTP '+str(response.status)+'). No access restrictions were bypassed.')
    if not response.ok:raise ClarificationNeeded('Kaggle dataset search returned HTTP '+str(response.status))
    try:raw=response.json()
    except Exception as exc:raise ClarificationNeeded('Kaggle returned a login or challenge page instead of dataset metadata.') from exc
    if not isinstance(raw,list):raise ClarificationNeeded('Kaggle returned an unexpected dataset response.')
    rows=[]
    for item in raw[:20]:
        ref=item.get('ref','')
        if not re.fullmatch(r'[\w.-]+/[\w.-]+',ref):continue
        rows.append({'id':ref,'title':str(item.get('title') or ref),'page_url':KAGGLE+'/datasets/'+ref,
            'download_url':KAGGLE+'/api/v1/datasets/download/'+ref,
            'bytes':int(item.get('totalBytes') or 0),'license':str(item.get('licenseName') or 'Not specified'),
            'filename':ref.replace('/','_')+'.zip','kind':'zip'})
    if not rows:raise ClarificationNeeded('No matching public datasets were returned. Try a different topic.')
    selected=[r for r in rows if 0<r['bytes']<=MAX_DATASET_BYTES][:count]
    if len(selected)<count:
        raise ClarificationNeeded(f'Found only {len(selected)} matching datasets within the 1 GiB per-file limit; requested {count}. Narrow the topic or request fewer.')
    return selected,{'method':'kaggle_public_metadata','url':metadata_url,'search_url':url,
                     'returned_matches':len(rows),'selection':'First ranked matching datasets within the 1 GiB per-file limit'}


def collect_current(page,count):
    rows=page.locator('[data-dataset] a[download],a[data-dataset][download]').evaluate_all("""es=>es.map(e=>({
        id:e.href,title:e.closest('[data-dataset]')?.querySelector('h2')?.innerText||e.innerText,
        page_url:location.href,download_url:e.href,bytes:Number(e.dataset.bytes||0),
        license:e.dataset.license||'Synthetic functional test fixture',filename:e.getAttribute('download')||'dataset.zip',kind:'zip'}))""")
    unique={}
    for row in rows:
        if urlparse(row['download_url']).netloc==urlparse(page.url).netloc and row['download_url'].split('?')[0].lower().endswith('.zip'):
            unique.setdefault(row['download_url'],row)
    if len(unique)<count:raise ClarificationNeeded(f'Only {len(unique)} explicit dataset archives matched; requested {count}.')
    return list(unique.values())[:count],{'method':'dom_dataset_links','url':page.url,'returned_matches':len(unique)}


def pending_dataset(row,folder):
    return {'url':row['download_url'],'folder':str(folder),'kind':'zip','filename':row['filename'],
        'title':row['title'],'expected_bytes':row['bytes'],'license':row['license'],
        'page_url':row['page_url'],'max_bytes':MAX_DATASET_BYTES}
