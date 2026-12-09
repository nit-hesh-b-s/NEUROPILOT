"""Public metadata adapters and real browser search; blocked pages never become results."""
import json
import re
import time
from urllib.parse import urlencode,urlparse,urljoin,parse_qs,unquote,quote
from .file_downloads import open_url,extension
from .discovery_parser import provider_for


SOURCE_EVIDENCE={}

def get_json(url):
    import hashlib
    from pathlib import Path
    cache=Path(__file__).resolve().parents[3]/'artifacts/discovery_metadata'
    target=cache/(hashlib.sha256(url.encode()).hexdigest()+'.json')
    old=None;acquired=None
    if target.is_file():
        record=json.loads(target.read_text(encoding='utf-8'))
        if isinstance(record,dict) and record.get('_neuropilot_metadata_cache') is True:
            old=record['data'];acquired=record['fetched_at']
        else:old=record;acquired=target.stat().st_mtime
        if time.time()-acquired<600:
            SOURCE_EVIDENCE[url]={'cached':True,'fetched_at':acquired,'stale_fallback':False}
            return old
    cooldown=target.with_suffix('.cooldown')
    if old is not None and time.time()-acquired<86400 and cooldown.exists() and float(cooldown.read_text())>time.time():
        SOURCE_EVIDENCE[url]={'cached':True,'fetched_at':acquired,'stale_fallback':True,'reason':'Recent source timeout; using previously acquired metadata for the exact same query'}
        return old
    try:
        started=time.monotonic()
        with open_url(url,timeout=12) as response:
            chunks=[];total=0;read=getattr(response,'read1',response.read)
            while True:
                if time.monotonic()-started>35:raise ValueError('Metadata request exceeded the 35-second total deadline')
                chunk=read(65536)
                if not chunk:break
                total+=len(chunk)
                if total>6*1024*1024:raise ValueError('Metadata response exceeded 6 MiB')
                chunks.append(chunk)
            result=json.loads(b''.join(chunks))
        acquired=time.time();cache.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps({'_neuropilot_metadata_cache':True,'url':url,'fetched_at':acquired,'data':result}),encoding='utf-8')
        SOURCE_EVIDENCE[url]={'cached':False,'fetched_at':acquired,'stale_fallback':False}
        return result
    except Exception as exc:
        cache.mkdir(parents=True,exist_ok=True);cooldown.write_text(str(time.time()+300))
        if old is not None and time.time()-acquired<86400:
            SOURCE_EVIDENCE[url]={'cached':True,'fetched_at':acquired,'stale_fallback':True,'reason':str(exc)}
            return old
        raise ValueError(f'Metadata request failed ({type(exc).__name__}: {exc}); {url}') from exc


def groups(query,kind='any'):
    query=re.sub(r'convolutional\s+neural\s+networks?','cnn',query,flags=re.I)
    query=re.sub(r'recurrent\s+neural\s+networks?','rnn',query,flags=re.I)
    query=re.sub(r'sentiment[-_ ]analysis','sentiment',query,flags=re.I)
    words=re.findall(r'[a-z0-9]+',query.casefold())
    noise={'a','an','the','of','on','in','to','for','and','or','about','related','relevant','based','top','best','result','results',
           'project','projects','repository','repositories','repo','repos','dataset','datasets','document','documents','docs','pdf','pdfs','file','files','report','reports'}
    if kind=='document':noise|={'section','sections','reference','documentation','official','page','pages'}
    result=[]
    for w in words:
        if w in noise:continue
        if w=='sentiment':g=['sentiment','sentiment-analysis','sentiment_analysis','sentiment classification']
        elif w=='mcp':g=['mcp','model context protocol']
        elif w=='cnn':
            g=['cnn','convolutional neural network','convolutional network']
            if kind=='dataset':g+=['image classification','computer vision','image']
        elif w=='rnn':g=['rnn','recurrent neural network']
        else:g=[w[:-1] if w.endswith('s') and len(w)>4 else w]
        if g not in result:result.append(g)
    return result


def relevance(row,goal):
    title=row.get('title','').casefold()
    evidence=' '.join([row.get('title',''),row.get('snippet',''),row.get('evidence_text','')])
    official_doc=goal['resource_kind']=='document' and urlparse(row.get('url','')).hostname=='docs.python.org'
    if official_doc:evidence+=' '+urlparse(row['url']).path
    body=re.sub(r'[_/-]+',' ',re.sub(r'([a-z])([A-Z])',r'\1 \2',evidence).casefold())
    wanted=groups(goal['query'],goal['resource_kind'])
    matched=[g for g in wanted if any(re.search(r'(?<!\w)'+re.escape(t)+r's?(?!\w)',body) for t in g)]
    ratio=len(matched)/max(1,len(wanted))
    score=sum(3 if any(t in title for t in g) and not (official_doc and g==['asyncio']) else 1 for g in matched)
    return score,ratio,matched


def ranked(rows,goal):
    unique={}
    for row in rows:
        if not row.get('url') or not row.get('title'):continue
        score,ratio,matched=relevance(row,goal)
        if ratio<(.75 if goal['resource_kind'] in ['document','pdf'] else .5):continue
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
            if r.get('private'):continue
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
            if r.get('isPrivate'):continue
            ref=r.get('ref','')
            if not re.fullmatch(r'[\w.-]+/[\w.-]+',ref):continue
            tags=' '.join(t.get('name','') for t in r.get('tags',[]))
            page=r.get('url') or 'https://www.kaggle.com/datasets/'+ref
            rows.append({'title':r.get('title') or ref,'url':page,'snippet':r.get('subtitle') or r.get('description') or '',
                'evidence_text':tags,'source':'Kaggle API','source_rank':i,'resource_type':'dataset',
                'dataset_ref':ref,'license':r.get('licenseName'),'source_reported_bytes':r.get('totalBytes'),
                'files':[{'url':'https://www.kaggle.com/api/v1/datasets/download/'+ref,
                    'title':r.get('title') or ref,'extension':'.zip','source_page':page,'size_bytes':r.get('totalBytes')}]})
    elif provider=='huggingface':
        # Hub search indexes repository names; try a second explicit topic term if the full phrase has no hits.
        queries=[q]
        normalized=re.sub(r'convolutional\s+neural\s+networks?','cnn',q,flags=re.I)
        normalized=re.sub(r'recurrent\s+neural\s+networks?','rnn',normalized,flags=re.I)
        meaningful=[w for w in re.findall(r'[A-Za-z0-9-]+',normalized) if w.lower() not in ['based','dataset','datasets']]
        if meaningful:queries.append('image-classification' if meaningful[0].lower()=='cnn' else meaningful[0])
        data=[]
        for term in dict.fromkeys(queries):
            url='https://huggingface.co/api/datasets?'+urlencode({'search':term,'limit':max(10,min(30,goal['result_limit']*3)),'full':'true'})
            part=get_json(url)
            if not isinstance(part,list):raise ValueError('Hub did not return a dataset list')
            data.extend(part)
            if data:break
        for i,r in enumerate(data):
            if r.get('private') or goal.get('public_only') and r.get('gated') not in [False,None,'false']:continue
            ident=r.get('id','')
            if not re.fullmatch(r'[\w.-]+/[\w.-]+',ident):continue
            page='https://huggingface.co/datasets/'+ident
            rows.append({'title':ident,'url':page,'snippet':str(r.get('description') or '')[:3000],
                'evidence_text':' '.join(r.get('tags',[])),'source':'Hugging Face API','source_rank':i,'resource_type':'dataset',
                'dataset_ref':ident,'dataset_revision':r.get('sha'),'gated':r.get('gated',False),'files':[]})
    else:raise ValueError('Unknown metadata adapter')
    return {'provider':provider,'request_url':url,'rows':rows[:30],'retrieved':len(rows),
        'incomplete_results':data.get('incomplete_results',False) if isinstance(data,dict) else False,'metadata_evidence':SOURCE_EVIDENCE.get(url,{})}


def dataset_files(row,extensions):
    if row['source']=='Hugging Face API':
        ident=row['dataset_ref'];sha=row.get('dataset_revision')
        if not sha:
            info=get_json('https://huggingface.co/api/datasets/'+quote(ident,safe='/'))
            sha=info.get('sha')
        if not sha:raise ValueError('Hub dataset revision is missing')
        row['dataset_revision']=sha
        listing=get_json('https://huggingface.co/api/datasets/'+quote(ident,safe='/')+'/tree/'+quote(sha,safe='')+'?recursive=true&limit=1000')
        if not isinstance(listing,list):raise ValueError('Hub file tree did not return a file list')
        files=[]
        for entry in listing[:1000]:
            name=entry.get('path','');ext=extension(name)
            if entry.get('type')!='file' or ext not in extensions:continue
            files.append({'url':'https://huggingface.co/datasets/'+quote(ident,safe='/')+'/resolve/'+sha+'/'+quote(name,safe='/')+'?download=true',
                'title':name,'extension':ext,'source_page':row['url'],'revision':sha,
                'size_bytes':entry.get('size') or (entry.get('lfs') or {}).get('size')})
        row.update(file_listing_scope='First file-tree page, up to 1,000 entries',dataset_file_inventory=[
            {'name':f['title'],'bytes':f['size_bytes'],'extension':f['extension']} for f in files],
            file_formats=sorted({f['extension'] for f in files}))
        return sorted(files,key=lambda f:f['size_bytes'] if isinstance(f['size_bytes'],int) else float('inf'))[:30]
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
    else:selector='[data-result] h2 a,[data-search-result] a,.search-result h2 a,.search-result h3 a,#search-results li a,.search li a,main h2 a,main h3 a'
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


def scoped_query(goal,provider):
    query=goal['query']+(' filetype:pdf' if goal['resource_kind']=='pdf' else '')
    if goal['provider']=='website' and provider in ['bing','duckduckgo']:
        query='site:'+urlparse(goal['starting_url']).hostname+' '+query
    return query


def browser_search(page,goal,provider,agent,trace):
    query=scoped_query(goal,provider)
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
            if goal['provider']=='website':
                host=(urlparse(goal['starting_url']).hostname or '').lower().removeprefix('www.')
                found=[r for r in found if (urlparse(r['url']).hostname or '').lower().removeprefix('www.')==host or (urlparse(r['url']).hostname or '').lower().endswith('.'+host)]
            if not found:raise ValueError(provider+': no readable search results were returned')
            rows.extend(found)
            if len(rows)>=goal['result_limit']*2:break
    else:
        response=page.goto(goal['starting_url'],wait_until='domcontentloaded',timeout=25000)
        reason=blocked(page,response.status if response else 0)
        if reason:raise ValueError(reason)
        topic_indexes=page.locator('a[href]').evaluate_all("es=>es.filter(a=>/(?:genindex|py-modindex)\\.html(?:$|#)/.test(a.href)).map(a=>a.href)")
        documentation_indexes=page.locator('a[href]').evaluate_all("es=>es.filter(a=>/\\bdownload/i.test(a.innerText)).map(a=>({url:a.href,title:a.innerText.trim()}))") if goal['resource_kind'] in ['document','pdf'] else []
        before_url=page.url;before_body=page.locator('body').inner_text()[:50000]
        search_submitted=False;search_error=None
        try:
            # Many documentation sites duplicate a hidden mobile search input.
            # Use a unique visible, editable field; preserve ambiguity refusal otherwise.
            forms=page.locator('form').evaluate_all("""fs=>fs.filter(f=>(f.method||'get').toLowerCase()==='get' && f.querySelector('input[name="q"]')).map(f=>f.action)""")
            actions={u for u in forms if urlparse(u).netloc==urlparse(page.url).netloc and urlparse(u).path.endswith(('search.html','/search'))}
            if len(actions)==1:
                target=next(iter(actions))
                page.goto(target+('?' if '?' not in target else '&')+urlencode({'q':query}),wait_until='domcontentloaded',timeout=25000)
                trace.emit('grounding',method='dom_search_form_navigation',url=page.url)
            else:
                fields=page.locator('input[type="search"],input[name="q"],input[name="query"],[role="searchbox"]')
                visible=[i for i in range(fields.count()) if fields.nth(i).is_visible() and fields.nth(i).is_editable()]
                if len(visible)==1:
                    choice={'method':'dom','selector_query':'input[type="search"],input[name="q"],input[name="query"],[role="searchbox"]','index':visible[0]}
                else:choice=agent.grounder.ground(page,'search',query,trace.directory)
                trace.emit('grounding',method=choice['method'],selection=choice)
                if choice['method']=='dom':
                    control=page.locator(choice['selector']) if choice.get('selector') else page.locator(choice['selector_query']).nth(choice['index'])
                    control.fill(query);control.press('Enter')
                else:
                    page.mouse.click(*choice['point']);page.keyboard.press('Control+A');page.keyboard.type(query);page.keyboard.press('Enter')
            page.wait_for_function('s=>location.href!==s.url||(document.body.innerText||"").slice(0,50000)!==s.body',arg={'url':before_url,'body':before_body},timeout=8000)
            page.wait_for_load_state('domcontentloaded',timeout=15000)
            search_submitted=True
            try:page.locator('#search-results li a,.search li a,[data-result] h2 a,.search-result h2 a').first.wait_for(timeout=12000)
            except Exception:pass
        except Exception as exc:
            search_error=str(exc)
            trace.emit('site_search_unavailable',error=search_error)
        rows=result_links(page,'website')
        for r in rows:r['documentation_indexes']=documentation_indexes
        # Document directories can be useful even when they have no dedicated result wrapper.
        if not rows:
            rows=page.locator('main a[href],article a[href]').evaluate_all("es=>es.slice(0,60).map((a,i)=>({title:(a.innerText||'').trim(),url:a.href,snippet:(a.parentElement?.innerText||'').slice(0,600),source_rank:i}))")
            for r in rows:r.update(source='starting website',resource_type='web result',files=[])
        if (urlparse(goal['starting_url']).hostname=='docs.python.org' and not ranked(rows,goal)):
            # Sphinx search is client-rendered and may yield no rows. Inspect actual
            # same-origin index links observed on the official page, never invented URLs.
            module_links=[]
            for index_url in list(dict.fromkeys(topic_indexes))[:2]:
                response=page.goto(index_url,wait_until='domcontentloaded',timeout=25000)
                reason=blocked(page,response.status if response else 0)
                if reason:raise ValueError(reason)
                observed=page.locator('main a[href],.body a[href]').evaluate_all("es=>es.slice(0,12000).map((a,i)=>({title:a.innerText.trim(),url:a.href,snippet:(a.closest('li,td,dd')?.innerText||a.innerText).slice(0,1600),source_rank:i}))")
                observed=[{**r,'source':'official documentation index','resource_type':'web result','files':[],'documentation_indexes':documentation_indexes} for r in observed if r['title'] and urlparse(r['url']).hostname=='docs.python.org']
                first=groups(goal['query'],'document')[0][0]
                module_links.extend(r['url'] for r in observed if urlparse(r['url']).path.rsplit('/',1)[-1]==first+'.html')
                rows=ranked(observed,goal)
                trace.emit('documentation_index_inspected',url=page.url,matching=len(rows),search_submitted=False)
                if rows:break
            # A module index lists modules, while topic sections live one hop
            # below them. Follow only module URLs actually observed above.
            if not rows:
                for module_url in list(dict.fromkeys(module_links))[:2]:
                    response=page.goto(module_url,wait_until='domcontentloaded',timeout=25000)
                    reason=blocked(page,response.status if response else 0)
                    if reason:raise ValueError(reason)
                    observed=page.locator('main a[href],.body a[href]').evaluate_all("es=>es.map((a,i)=>({title:a.innerText.trim(),url:a.href,snippet:(a.closest('li,td,dd')?.innerText||a.innerText).slice(0,1600),source_rank:i}))")
                    observed=[{**r,'source':'official module reference','resource_type':'web result','files':[],'documentation_indexes':documentation_indexes} for r in observed if r['title'] and urlparse(r['url']).hostname=='docs.python.org']
                    rows=ranked(observed,goal)
                    trace.emit('documentation_module_inspected',url=page.url,matching=len(rows))
                    if rows:break
        shot=agent._capture(page,trace.directory,'website_search')
        if shot:shots.append(shot)
    return {'provider':provider,'request_url':page.url,'rows':rows[:30],'retrieved':len(rows),'screenshots':shots,'search_submitted':search_submitted if provider=='website' else True,'search_error':search_error if provider=='website' else None}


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
        if re.search(r'\b(?:license|licence|copyright|privacy|terms of use)\b',link['title'],re.I):continue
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
    # Official docs often link to a separate HTML download index. Follow only
    # observed same-origin links with explicit documentation/download labels.
    if not files and goal['find_files'] and goal['resource_kind'] in ['document','pdf']:
        indexes=list(dict.fromkeys(l['url'] for l in links+row.get('documentation_indexes',[]) if urlparse(l['url']).netloc==urlparse(page.url).netloc
            and re.search(r'\bdownload(?:s|ing)?\b',l['title'],re.I)))[:2]
        for index_url in indexes:
            try:
                with open_url(index_url,method='HEAD',timeout=8) as head:
                    if 'html' not in head.headers.get('Content-Type','').lower():continue
                extra=page.context.new_page()
                try:
                    response=extra.goto(index_url,wait_until='domcontentloaded',timeout=20000)
                    if blocked(extra,response.status if response else 0):continue
                    for link in extra.locator('a[href]').evaluate_all("es=>es.map(a=>({url:a.href,title:a.innerText.trim()}))"):
                        ext=extension(link['url'])
                        if ext in goal['extensions'] and re.search(r'\b(?:pdf|documentation|docs|archive)\b',link['title']+' '+link['url'],re.I):
                            files.append({'url':link['url'],'title':link['title'] or row['title'],'extension':ext,
                                'source_page':index_url,'size_bytes':None,'scope_note':'Official documentation bundle; may include material beyond the requested module'})
                        if len(files)>=5:break
                finally:extra.close()
            except Exception:continue
            if files:break
    headings=page.locator('main h1,main h2,main h3,.body h1,.body h2,.body h3').all_inner_texts()[:30]
    shot=agent._capture(page,trace.directory,'inspected_'+str(index))
    return {'status':'verified_html','visited_url':page.url,'title':page.title(),'matched_groups':matched,
            'snippet':text[:500],'section_headings':headings,'files':files,'screenshot_path':shot,'relevance_score':score}

def enrich_source(row,goal):
    """Attach observed README/file metadata; never synthesize missing documentation."""
    if row['source']=='GitHub API' and (goal.get('include_readme') or goal['find_files']):
        repo=row['repo'];branch=row['branch']
        if goal.get('include_readme'):
            try:
                info=get_json('https://api.github.com/repos/'+repo+'/readme')
                row.update(readme_url=info.get('html_url'),readme_download_url=info.get('download_url'),readme_status='found')
                if info.get('encoding')=='base64' and int(info.get('size',0))<1024*1024:
                    import base64
                    content=base64.b64decode(info.get('content','')).decode('utf-8',errors='replace')
                    row['evidence_text']=row.get('evidence_text','')+' '+content[:30000]
            except Exception as exc:row.update(readme_status='unavailable',readme_error=str(exc))
        if goal['find_files']:
            try:
                tree=get_json('https://api.github.com/repos/'+repo+'/git/trees/'+quote(branch,safe='')+'?recursive=1')
                entries=tree.get('tree',[])[:50000];files=[]
                for item in entries:
                    name=item.get('path','');ext=extension(name)
                    if item.get('type')=='blob' and ext in goal['extensions']:
                        files.append({'url':'https://raw.githubusercontent.com/'+repo+'/'+quote(branch,safe='')+'/'+quote(name,safe='/'),
                            'title':name,'extension':ext,'source_page':row['url'],'size_bytes':item.get('size')})
                row.update(documentation_files=files[:30],tree_truncated=bool(tree.get('truncated')) or len(tree.get('tree',[]))>50000,
                    documentation_scan_status='completed',repository_tree_url='https://api.github.com/repos/'+repo+'/git/trees/'+quote(branch,safe='')+'?recursive=1')
                row['files']=row.get('files',[])+files[:30]
            except Exception as exc:row.update(documentation_scan_status='failed',documentation_scan_error=str(exc))
    elif row['source']=='Kaggle API' and (goal.get('compare_files') or goal['find_files']):
        ref=row['dataset_ref']
        try:
            data=get_json('https://www.kaggle.com/api/v1/datasets/list/'+ref)
            if data.get('errorMessage'):raise ValueError(data['errorMessage'])
            listed=[{'name':r.get('name'),'bytes':r.get('totalBytes'),'extension':extension(r.get('name','')) or __import__('pathlib').Path(r.get('name','')).suffix.lower()}
                    for r in data.get('datasetFiles',[])[:500]]
            row.update(dataset_file_inventory=listed,listed_file_count=len(listed),
                listed_file_bytes=sum(r['bytes'] for r in listed if isinstance(r['bytes'],int)),
                file_formats=sorted({r['extension'] or '(no extension)' for r in listed}),
                file_listing_complete=not bool(data.get('nextPageToken')),
                file_listing_url='https://www.kaggle.com/api/v1/datasets/list/'+ref)
        except Exception as exc:row.update(file_listing_error=str(exc),file_formats=[],file_listing_complete=False)
    return row
