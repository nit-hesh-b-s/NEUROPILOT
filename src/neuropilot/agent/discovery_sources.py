"""Public metadata adapters and real browser search; blocked pages never become results."""
import json
import re
import time
from urllib.parse import urlencode,urlparse,urljoin,parse_qs,unquote,quote
from .file_downloads import open_url,extension
from .discovery_parser import provider_for


def get_json(url):
    try:
        with open_url(url,timeout=20) as response:
            body=response.read(6*1024*1024+1)
            if len(body)>6*1024*1024:raise ValueError('Metadata response exceeded 6 MiB')
            return json.loads(body)
    except Exception as exc:raise ValueError(f'Metadata request failed ({type(exc).__name__}: {exc}); {url}') from exc


def groups(query,kind='any'):
    query=re.sub(r'convolutional\s+neural\s+networks?','cnn',query,flags=re.I)
    words=re.findall(r'[a-z0-9]+',query.casefold())
    noise={'a','an','the','of','on','in','to','for','and','or','about','related','relevant','based','top','best','result','results',
           'project','projects','repository','repositories','repo','repos','dataset','datasets','document','documents','docs','pdf','pdfs','file','files','report','reports'}
    result=[]
    for w in words:
        if w in noise:continue
        if w=='mcp':g=['mcp','model context protocol']
        elif w=='cnn':
            g=['cnn','convolutional neural network','convolutional network']
            if kind=='dataset':g+=['image classification','computer vision','image']
        else:g=[w[:-1] if w.endswith('s') and len(w)>4 else w]
        if g not in result:result.append(g)
    return result


def relevance(row,goal):
    title=row.get('title','').casefold()
    body=' '.join([title,row.get('snippet',''),row.get('evidence_text','')]).casefold()
    wanted=groups(goal['query'],goal['resource_kind'])
    matched=[g for g in wanted if any(re.search(r'(?<!\w)'+re.escape(t)+r's?(?!\w)',body) for t in g)]
    ratio=len(matched)/max(1,len(wanted))
    score=sum(3 if any(t in title for t in g) else 1 for g in matched)
    return score,ratio,matched


def ranked(rows,goal):
    unique={}
    for row in rows:
        if not row.get('url') or not row.get('title'):continue
        score,ratio,matched=relevance(row,goal)
        if ratio<.5:continue
        row={**row,'relevance_score':score,'term_coverage':ratio,'matched_groups':matched}
        if row['url'] not in unique or score>unique[row['url']]['relevance_score']:unique[row['url']]=row
    return sorted(unique.values(),key=lambda x:(x['relevance_score'],x['term_coverage'],-x.get('source_rank',999)),reverse=True)


def api_search(provider,goal):
    q=goal['query'];rows=[]
    if provider=='github':
        q=re.sub(r'\b(?:projects?|repositories|repos)\b','',q,flags=re.I).strip()
        url='https://api.github.com/search/repositories?'+urlencode({'q':q,'per_page':30})
        data=get_json(url)
        for i,r in enumerate(data.get('items',[])):
            full=r.get('full_name','')
            if not re.fullmatch(r'[\w.-]+/[\w.-]+',full):continue
            branch=r.get('default_branch','main')
            rows.append({'title':full,'url':r['html_url'],'snippet':r.get('description') or '',
                'source':'GitHub API','source_rank':i,'resource_type':'repository','stars':r.get('stargazers_count'),
                'license':(r.get('license') or {}).get('spdx_id'),'repo':full,'branch':branch,
                'files':[{'url':'https://github.com/'+full+'/archive/refs/heads/'+quote(branch,safe='')+'.zip',
                    'title':full+' source archive','extension':'.zip','source_page':r['html_url'],'size_bytes':None}]})
    elif provider=='kaggle':
        url='https://www.kaggle.com/api/v1/datasets/list?'+urlencode({'search':q,'pageSize':30,'sortBy':'relevance'})
        data=get_json(url)
        if not isinstance(data,list):raise ValueError('Kaggle did not return a dataset list')
        for i,r in enumerate(data):
            ref=r.get('ref','')
            if not re.fullmatch(r'[\w.-]+/[\w.-]+',ref):continue
            tags=' '.join(t.get('name','') for t in r.get('tags',[]))
            page=r.get('url') or 'https://www.kaggle.com/datasets/'+ref
            rows.append({'title':r.get('title') or ref,'url':page,'snippet':r.get('subtitle') or r.get('description') or '',
                'evidence_text':tags,'source':'Kaggle API','source_rank':i,'resource_type':'dataset',
                'dataset_ref':ref,'license':r.get('licenseName'),'reported_uncompressed_bytes':r.get('totalBytes'),
                'files':[{'url':'https://www.kaggle.com/api/v1/datasets/download/'+ref,
                    'title':r.get('title') or ref,'extension':'.zip','source_page':page,'size_bytes':None}]})
    elif provider=='huggingface':
        # Hub search indexes repository names; try a second explicit topic term if the full phrase has no hits.
        queries=[q]
        normalized=re.sub(r'convolutional\s+neural\s+networks?','cnn',q,flags=re.I)
        meaningful=[w for w in re.findall(r'[A-Za-z0-9-]+',normalized) if w.lower() not in ['based','dataset','datasets']]
        if meaningful:queries.append('image-classification' if meaningful[0].lower()=='cnn' else meaningful[0])
        data=[]
        for term in dict.fromkeys(queries):
            url='https://huggingface.co/api/datasets?'+urlencode({'search':term,'limit':30,'sort':'downloads','direction':-1,'full':'true'})
            part=get_json(url)
            if not isinstance(part,list):raise ValueError('Hub did not return a dataset list')
            data.extend(part)
            if data:break
        for i,r in enumerate(data):
            ident=r.get('id','')
            if not re.fullmatch(r'[\w.-]+/[\w.-]+',ident):continue
            page='https://huggingface.co/datasets/'+ident
            rows.append({'title':ident,'url':page,'snippet':str(r.get('description') or '')[:3000],
                'evidence_text':' '.join(r.get('tags',[])),'source':'Hugging Face API','source_rank':i,'resource_type':'dataset',
                'dataset_ref':ident,'gated':r.get('gated',False),'files':[]})
    else:raise ValueError('Unknown metadata adapter')
    return {'provider':provider,'request_url':url,'rows':rows[:30],'retrieved':len(rows),
        'incomplete_results':data.get('incomplete_results',False) if isinstance(data,dict) else False}


def dataset_files(row,extensions):
    if row['source']=='Hugging Face API':
        ident=row['dataset_ref']
        info=get_json('https://huggingface.co/api/datasets/'+quote(ident,safe='/'))
        sha=info.get('sha')
        if not sha:raise ValueError('Hub dataset revision is missing')
        files=[]
        for sibling in info.get('siblings',[])[:300]:
            name=sibling.get('rfilename','')
            ext=extension(name)
            if ext not in extensions:continue
            files.append({'url':'https://huggingface.co/datasets/'+quote(ident,safe='/')+'/resolve/'+sha+'/'+quote(name,safe='/')+'?download=true',
                'title':name,'extension':ext,'source_page':row['url'],'revision':sha,'size_bytes':sibling.get('size')})
        return files[:20]
    return row.get('files',[])


def search_url(provider,query,page=0):
    if provider=='google':return 'https://www.google.com/search?'+urlencode({'q':query,'num':10,'start':page*10})
    if provider=='bing':return 'https://www.bing.com/search?'+urlencode({'q':query,'first':page*10+1})
    if provider=='duckduckgo':return 'https://html.duckduckgo.com/html/?'+urlencode({'q':query})
    if provider=='wikipedia':return 'https://en.wikipedia.org/w/index.php?'+urlencode({'search':query,'title':'Special:Search','fulltext':1})
    raise ValueError('No browser search URL for this source')


def blocked(page,status):
    text=page.locator('body').inner_text(timeout=8000)[:12000]
    if '/sorry/' in page.url or re.search(r'unusual traffic|verify you are human|complete the security check|confirm you are human|solve.*captcha|access denied|too many requests',text,re.I):
        return 'Website requested human verification or denied automated access'
    if status in [401,403,429]:return 'Website denied access (HTTP '+str(status)+')'
    return None


def result_links(page,provider):
    if provider=='google':selector='a:has(h3)'
    elif provider=='bing':selector='li.b_algo h2 a'
    elif provider=='duckduckgo':selector='a.result__a'
    elif provider=='wikipedia':selector='.mw-search-exists a,.mw-search-result-heading a'
    else:selector='[data-result] h2 a,[data-search-result] a,.search-result h2 a,.search-result h3 a,main h2 a,main h3 a'
    rows=page.locator(selector).evaluate_all("""es=>es.slice(0,40).map((a,i)=>{
        const box=a.closest('[data-result],[data-search-result],.b_algo,.result,.mw-search-result,.search-result,article')||a.parentElement?.parentElement;
        return {title:(a.innerText||'').trim(),url:a.href,snippet:(box?.innerText||'').slice(0,1800),source_rank:i};
    })""")
    for row in rows:
        u=row['url']
        if provider=='google' and urlparse(u).path=='/url':u=(parse_qs(urlparse(u).query).get('q') or parse_qs(urlparse(u).query).get('url') or [u])[0]
        if provider=='duckduckgo':u=(parse_qs(urlparse(u).query).get('uddg') or [u])[0]
        if provider=='bing' and '/ck/a' in u:
            import base64
            encoded=(parse_qs(urlparse(u).query).get('u') or [''])[0]
            if encoded.startswith('a1'):
                try:u=base64.urlsafe_b64decode(encoded[2:]+'='*(-len(encoded[2:])%4)).decode()
                except (ValueError,UnicodeDecodeError):continue
        row.update(url=u,source=provider+' browser search',resource_type='web result',files=[])
    return [r for r in rows if r['title'] and urlparse(r['url']).scheme in ['http','https']]


def browser_search(page,goal,provider,agent,trace):
    query=goal['query']+(' filetype:pdf' if goal['resource_kind']=='pdf' else '')
    rows=[];shots=[]
    if provider in ['google','bing','duckduckgo','wikipedia']:
        for index in range(2 if provider in ['google','bing'] else 1):
            url=search_url(provider,query,index)
            response=page.goto(url,wait_until='domcontentloaded',timeout=25000)
            # Search pages can redirect after DOMContentLoaded; wait for the actual result region.
            selector={'google':'a:has(h3)','bing':'li.b_algo h2 a','duckduckgo':'a.result__a','wikipedia':'.mw-search-result-heading a,.mw-search-exists a'}[provider]
            try:page.locator(selector).first.wait_for(timeout=9000)
            except Exception:pass
            reason=blocked(page,response.status if response else 0)
            shot=agent._capture(page,trace.directory,provider+'_search_'+str(index))
            if shot:shots.append(shot)
            if reason:raise ValueError(provider+': '+reason)
            found=result_links(page,provider)
            if not found:raise ValueError(provider+': no readable search results were returned')
            rows.extend(found)
            if len(rows)>=goal['result_limit']*2:break
    else:
        response=page.goto(goal['starting_url'],wait_until='domcontentloaded',timeout=25000)
        reason=blocked(page,response.status if response else 0)
        if reason:raise ValueError(reason)
        before_url=page.url;before_body=page.locator('body').inner_text()[:50000]
        search_submitted=False
        try:
            choice=agent.grounder.ground(page,'search',query,trace.directory)
            trace.emit('grounding',method=choice['method'],selection=choice)
            if choice['method']=='dom':
                control=page.locator(choice['selector']) if choice.get('selector') else page.locator(choice['selector_query']).nth(choice['index'])
                control.fill(query);control.press('Enter')
            else:
                page.mouse.click(*choice['point']);page.keyboard.press('Control+A');page.keyboard.type(query);page.keyboard.press('Enter')
            page.wait_for_function('s=>location.href!==s.url||(document.body.innerText||"").slice(0,50000)!==s.body',arg={'url':before_url,'body':before_body},timeout=8000)
            page.wait_for_load_state('domcontentloaded',timeout=15000)
            search_submitted=True
        except Exception as exc:
            trace.emit('site_search_unavailable',error=str(exc))
        rows=result_links(page,'website')
        # Document directories can be useful even when they have no dedicated result wrapper.
        if not rows:
            rows=page.locator('main a[href],article a[href]').evaluate_all("es=>es.slice(0,60).map((a,i)=>({title:(a.innerText||'').trim(),url:a.href,snippet:(a.parentElement?.innerText||'').slice(0,600),source_rank:i}))")
            for r in rows:r.update(source='starting website',resource_type='web result',files=[])
        shot=agent._capture(page,trace.directory,'website_search')
        if shot:shots.append(shot)
    return {'provider':provider,'request_url':page.url,'rows':rows[:30],'retrieved':len(rows),'screenshots':shots,'search_submitted':search_submitted if provider=='website' else True}


def inspect_page(page,row,goal,agent,trace,index):
    """Inspect HTML only; direct file URLs become pending targets, never navigations."""
    direct=extension(row['url'])
    if direct:
        return {'status':'direct_file','files':[{'url':row['url'],'title':row['title'],'extension':direct,'source_page':row['url'],'size_bytes':None}]}
    # HEAD prevents navigating an unrecognised attachment before approval.
    with open_url(row['url'],method='HEAD',timeout=12) as response:
        mime=response.headers.get('Content-Type','').lower()
        ext=extension(row['url'],response.headers.get('Content-Disposition',''),mime)
        if ext and 'html' not in mime:
            return {'status':'direct_file','files':[{'url':row['url'],'title':row['title'],'extension':ext,'source_page':row['url'],'size_bytes':response.headers.get('Content-Length')}]}
        if mime and not any(t in mime for t in ['html','xhtml']):raise ValueError('Landing page is not readable HTML')
    response=page.goto(row['url'],wait_until='domcontentloaded',timeout=20000)
    reason=blocked(page,response.status if response else 0)
    if reason:raise ValueError(reason)
    text=page.locator('body').inner_text()[:60000]
    augmented={**row,'evidence_text':text}
    score,coverage,matched=relevance(augmented,goal)
    if coverage<.5:raise ValueError('Loaded page does not contain enough matching topic terms')
    links=page.locator('a[href]').evaluate_all("""es=>es.slice(0,500).map(a=>({url:a.href,title:(a.innerText||a.getAttribute('aria-label')||'').trim(),download:a.getAttribute('download')||''}))""")
    files=[]
    for link in links:
        if urlparse(link['url']).scheme not in ['http','https']:continue
        ext=extension(link['url'],link['download'])
        if ext in goal['extensions']:
            files.append({'url':link['url'],'title':link['download'] or link['title'] or row['title'],
                'extension':ext,'source_page':page.url,'size_bytes':None})
        elif re.search(r'\bdownload\b',link['title'],re.I):
            try:
                with open_url(link['url'],method='HEAD',timeout=8) as head:
                    ext=extension(link['url'],head.headers.get('Content-Disposition',''),head.headers.get('Content-Type',''))
                    if ext in goal['extensions']:files.append({'url':link['url'],'title':link['title'],'extension':ext,'source_page':page.url,'size_bytes':head.headers.get('Content-Length')})
            except Exception:pass
        if len(files)>=20:break
    shot=agent._capture(page,trace.directory,'inspected_'+str(index))
    return {'status':'verified_html','visited_url':page.url,'title':page.title(),'matched_groups':matched,
            'snippet':text[:500],'files':files,'screenshot_path':shot,'relevance_score':score}
