"""Official Atom API, small cache, one connection and >=3s between API requests."""
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode,urlparse
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

ATOM={'a':'http://www.w3.org/2005/Atom'}
LIVE_ENDPOINT='https://export.arxiv.org/api/query'
FIXTURE_ENDPOINT='http://127.0.0.1:8766/research/api'
DEFAULT_CACHE=Path(__file__).resolve().parents[4]/'artifacts/research_cache'


class SourceError(ValueError):
    pass


def base_id(value):
    return re.sub(r'v\d+$','',value)


def topic_groups(topic):
    groups=[]
    for phrase,word in re.findall(r'"([^"]+)"|([A-Za-z0-9]+)',topic):
        term=(phrase or word).casefold()
        if term in {'based','about','the','a','an','and','on','of','for'}:continue
        group=['cnn','convolutional neural network','convolutional network'] if term=='cnn' else [term]
        if group not in groups:groups.append(group)
    if not groups:raise SourceError('The topic has no searchable terms')
    return groups


def search_query(goal):
    groups=topic_groups(goal['topic'])
    safe=lambda s:re.sub(r'[^a-z0-9 ]',' ',s).strip()
    query=' AND '.join('('+' OR '.join('all:"'+safe(w)+'"' for w in group)+')' for group in groups)
    window=goal['date_range']
    if window['start']:
        query+=' AND submittedDate:['+window['start'].replace('-','')+'0000 TO '+window['end'].replace('-','')+'2359]'
    return query


def parse_atom(body,fixture=False):
    try:root=ET.fromstring(body)
    except ET.ParseError as exc:raise SourceError('Invalid arXiv Atom response: '+str(exc)) from exc
    if root.tag!='{http://www.w3.org/2005/Atom}feed':raise SourceError('Response is not an Atom feed')
    rows=[];excluded=[]
    for entry in root.findall('a:entry',ATOM):
        value=lambda name:' '.join((entry.findtext('a:'+name,default='',namespaces=ATOM)).split())
        raw=value('id');paper_id=raw.split('/abs/')[-1] if '/abs/' in raw else ''
        if '/api/errors' in raw:raise SourceError('arXiv API error: '+(value('summary') or value('title')))
        if not (re.fullmatch(r'TEST\.\d+',paper_id) if fixture else re.fullmatch(r'(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?',paper_id)):
            excluded.append({'id':raw,'reason':'Invalid paper identifier / API error entry'});continue
        title=value('title');abstract=value('summary')
        try:
            published=date.fromisoformat(value('published')[:10]).isoformat()
            updated=date.fromisoformat(value('updated')[:10]).isoformat()
        except ValueError:
            excluded.append({'id':paper_id,'reason':'Missing/invalid date'});continue
        if not title or not abstract:
            excluded.append({'id':paper_id,'reason':'Missing title or abstract'});continue
        authors=[e.findtext('a:name',default='',namespaces=ATOM) for e in entry.findall('a:author',ATOM)]
        pdf=None
        for link in entry.findall('a:link',ATOM):
            if link.get('title')=='pdf' or link.get('type')=='application/pdf':
                href=link.get('href','');parsed=urlparse(href)
                if fixture:
                    allowed=parsed.hostname=='127.0.0.1' and parsed.port==8766 and parsed.path.startswith('/research/pdf/')
                else:
                    allowed=parsed.hostname=='arxiv.org' and parsed.path.startswith('/pdf/') and base_id(parsed.path[5:].removesuffix('.pdf'))==base_id(paper_id)
                if allowed and parsed.scheme in ['http','https'] and not parsed.username:
                    pdf=href if fixture else 'https://arxiv.org'+parsed.path
                break
        rows.append({'arxiv_id':paper_id,'title':title,'authors':authors,'abstract':abstract,
                     'published_date':published,'updated_date':updated,
                     'abstract_url':raw if fixture else 'https://arxiv.org/abs/'+paper_id,
                     'pdf_url':pdf,'source':'LOCAL FICTIONAL TEST FIXTURE' if fixture else 'arxiv'})
    dedup={}
    for row in rows:
        k=base_id(row['arxiv_id'])
        if k not in dedup or row['updated_date']>dedup[k]['updated_date']:dedup[k]=row
    return list(dedup.values()),excluded


def select_papers(rows,goal):
    groups=topic_groups(goal['topic']);qualified=[];excluded=[]
    window=goal['date_range']
    for row in rows:
        when=row['published_date']
        if (window['start'] and when<window['start']) or when>window['end']:
            excluded.append({'id':row['arxiv_id'],'reason':'Initial submission date outside displayed window'});continue
        title=row['title'].casefold();body=title+' '+row['abstract'].casefold()
        matches=[any(re.search(r'(?<!\w)'+re.escape(term)+r's?(?!\w)',body) for term in group) for group in groups]
        if not all(matches):
            excluded.append({'id':row['arxiv_id'],'reason':'Not all explicit topic term groups matched'});continue
        score=sum(2 if any(term in title for term in group) else 1 for group in groups)
        qualified.append({**row,'relevance_score':score,'matched_term_groups':groups})
    key=(lambda r:(r['published_date'],r['relevance_score'])) if goal['sort_order']=='newest' else (lambda r:(r['relevance_score'],r['published_date']))
    qualified.sort(key=key,reverse=True)
    return qualified[:goal['requested_count']],qualified,excluded


class ArxivSource:
    def __init__(self,fixture=False,cache_dir=None):
        self.fixture=fixture;self.cache=Path(cache_dir or DEFAULT_CACHE)
        self.endpoint=FIXTURE_ENDPOINT if fixture else LIVE_ENDPOINT

    def search(self,goal):
        query=search_query(goal)
        url=self.endpoint+'?'+urlencode({'search_query':query,'start':0,'max_results':min(100,max(30,goal['requested_count']*5)),
            'sortBy':'submittedDate' if goal['sort_order']=='newest' else 'relevance','sortOrder':'descending'})
        self.cache.mkdir(parents=True,exist_ok=True)
        target=self.cache/(hashlib.sha256(url.encode()).hexdigest()+'.json')
        cached=False;body=None
        if target.exists() and time.time()-target.stat().st_mtime<900:
            body=json.loads(target.read_text(encoding='utf-8'))['body'].encode('utf-8');cached=True
        if body is None:
            cooldown=self.cache/'rate_limit_until.txt'
            if cooldown.exists() and float(cooldown.read_text())>time.time():
                raise SourceError('arXiv is in a rate-limit cooldown. Retry after '+str(int(float(cooldown.read_text())-time.time())+1)+' seconds.')
            lock=self.cache/'api.lock'
            try:stream=lock.open('x')
            except FileExistsError as exc:raise SourceError('Another metadata request is in progress; retry after it finishes') from exc
            try:
                stream.write(str(time.time()));stream.close()
                stamp=self.cache/'last_request.txt'
                if not self.fixture and stamp.exists():time.sleep(max(0,3-(time.time()-float(stamp.read_text()))))
                if not self.fixture:stamp.write_text(str(time.time()))
                request=urllib.request.Request(url,headers={'User-Agent':'NeuroPilot-academic-prototype/1.0','Accept':'application/atom+xml'})
                try:
                    with urllib.request.urlopen(request,timeout=20) as response:
                        body=response.read(2*1024*1024+1)
                        if len(body)>2*1024*1024:raise SourceError('Metadata response exceeded the 2 MiB limit')
                except urllib.error.HTTPError as exc:
                    if exc.code==429:
                        retry=exc.headers.get('Retry-After','60')
                        try:seconds=max(60,int(retry))
                        except ValueError:seconds=60
                        (self.cache/'rate_limit_until.txt').write_text(str(time.time()+seconds))
                        raise SourceError(f'arXiv temporarily rate-limited metadata requests (HTTP 429). Retry after {seconds} seconds; no paper records were invented.') from exc
                    raise SourceError(f'arXiv metadata request failed: HTTP {exc.code}; URL: {url}') from exc
                except (OSError,TimeoutError) as exc:raise SourceError(f'arXiv metadata request failed: {type(exc).__name__}: {exc}; URL: {url}') from exc
                # Validate before caching; failed service responses must not become a paper list.
                parse_atom(body,fixture=self.fixture)
                target.write_text(json.dumps({'url':url,'body':body.decode('utf-8')}),encoding='utf-8')
            finally:
                stream.close();lock.unlink(missing_ok=True)
        rows,rejected=parse_atom(body,fixture=self.fixture)
        papers,candidates,excluded=select_papers(rows,goal)
        return {'source':'LOCAL FICTIONAL TEST FIXTURE' if self.fixture else 'arxiv','query_url':url,
            'cached':cached,'retrieved_count':len(rows),'papers':papers,'candidates':candidates,
            'excluded':rejected+excluded,
            'ranking':'All explicit topic term groups must match title/abstract. Title match=2, abstract-only=1; '+('initial submission date first.' if goal['sort_order']=='newest' else 'score first, initial submission date breaks ties.'),
            'date_semantics':'published_date is the initial arXiv submission date, not journal publication.'}
