"""Bounded Playwright execution, checked postconditions and explicit PDF approval."""
from pathlib import Path
from urllib.parse import urlparse,unquote
from datetime import datetime,timezone
import hashlib
import json
import os
import re
import time
import uuid
from .nlu import ROOT
from .planner import make_plan,validate_plan,safe_url,ClarificationNeeded,UnsupportedInstruction
from .grounding import Grounder,CONTROLS
from .trace import Trace
from .browser_session import new_context,persist

APPROVED_DOWNLOAD_ROOT=ROOT/'artifacts/downloads'


def pdf_url(url):
    return bool(re.search(r'(\.pdf(?:[?#]|$)|/pdf/)',url,re.I))


def verify_pdf(path):
    from pypdf import PdfReader
    path=Path(path)
    if not path.is_file() or path.stat().st_size==0:
        raise ValueError('Downloaded file is missing or empty')
    with path.open('rb') as stream:
        if stream.read(5)!=b'%PDF-':
            raise ValueError('Downloaded content is not a PDF')
    reader=PdfReader(str(path),strict=True)
    if reader.is_encrypted or len(reader.pages)<1:
        raise ValueError('PDF is encrypted or has no readable pages')
    return {'bytes':path.stat().st_size,'pages':len(reader.pages),'valid_pdf':True}


class AgentExecutor:
    def __init__(self,nlu,mode='hybrid',dom_disabled=False,headless=True,download_folder=None,browser_channel=None):
        self.nlu=nlu
        self.browser_channel=browser_channel or os.environ.get('NEUROPILOT_BROWSER_CHANNEL') or None
        if self.browser_channel not in [None,'chrome','chromium']:
            raise ValueError('Unsupported browser channel')
        self.browser_info=None
        self.grounder=Grounder(mode=mode,dom_disabled=dom_disabled)
        self.headless=headless
        self.folder=Path(download_folder or APPROVED_DOWNLOAD_ROOT).resolve()
        root=APPROVED_DOWNLOAD_ROOT.resolve()
        if self.folder!=root and root not in self.folder.parents:
            raise ValueError(f'Download folder must be inside approved root: {root}')
        self.mode='forced_yolo' if dom_disabled else mode

    def _capture(self,page,directory,name):
        path=Path(directory)/(name+'.png')
        try:
            page.screenshot(path=str(path),timeout=5000)
            return str(path)
        except Exception:
            return None

    def _click(self,page,choice):
        if choice['method']=='dom':
            locator=(page.locator(choice['selector']) if choice.get('selector') else page.locator(choice['selector_query']).nth(choice['index']))
            locator.scroll_into_view_if_needed(timeout=5000)
            locator.click(timeout=10000,no_wait_after=True)
        else:
            page.mouse.click(*choice['point'])

    def _check_page(self,page):
        status=self.http_status.get(page.url,200)
        snippet=page.locator('body').inner_text(timeout=5000)[:400]
        if status in [401,403,429] or re.search(r'rate exceeded|too many requests|access denied',snippet,re.I):
            raise ClarificationNeeded(f'Website denied or rate-limited the request (HTTP {status}); retry later')
        if status>=400:
            raise ValueError(f'Website returned HTTP {status}')

    def _step(self,page,context,step,trace,index,approval):
        action=step['action']
        before={'url':page.url,'scroll':page.evaluate('()=>[scrollX,scrollY]')}
        choice=None
        if action=='search' and getattr(self,'workflow',None)=='browser_sequence' and urlparse(page.url).hostname=='en.wikipedia.org':
            from urllib.parse import urlencode
            url='https://en.wikipedia.org/w/index.php?'+urlencode({'search':step['query'],'title':'Special:Search','fulltext':1})
            response=page.goto(url,wait_until='domcontentloaded',timeout=25000)
            self._check_page(page)
            links=page.locator('.mw-search-exists a,.mw-search-result-heading a')
            links.first.wait_for(timeout=15000)
            candidates=links.evaluate_all('es=>es.slice(0,5).map(e=>({text:e.innerText,href:e.href}))')
            if not candidates:raise ClarificationNeeded('Wikipedia returned no article results')
            return page,{'status':'success','grounding_method':'direct_source_search','url':page.url,
                'postcondition':{'name':'Wikipedia full-text search returned article links','passed':True,'query':step['query'],'url':page.url,'result_candidates':candidates}}
        if action=='navigate':
            url=safe_url(step['url'])
            if pdf_url(url):
                return page,self._download(context,{'url':url,'folder':str(self.folder),'plan_id':trace.plan_id},approval)
            response=page.goto(url,wait_until='domcontentloaded',timeout=20000)
            self._check_page(page)
            if urlparse(page.url).hostname!=urlparse(url).hostname:
                raise ValueError('Navigation reached an unexpected hostname')
            post={'name':'URL host matches requested website','passed':True,'url':page.url}
        elif action in ['search','open_result','download']:
            self._check_page(page)
            target=step.get('query') or step.get('target','')
            directory=trace.directory/f'step_{index}_{uuid.uuid4().hex[:4]}'
            directory.mkdir(exist_ok=True)
            choice=self.grounder.ground(page,action,target,directory)
            trace.emit('grounding',step=index,method=choice['method'],selection=choice)
            if action=='search':
                prior_text=page.locator('body').inner_text()[:50000]
                regions=page.locator('#result-heading,#results,.mw-search-results,.arxiv-result').all_inner_texts()
                from urllib.parse import unquote_plus
                already_showing=step['query'].casefold() in unquote_plus(page.url).casefold() and any(step['query'].casefold() in t.casefold() for t in regions)
                if choice['method']=='dom':
                    control=(page.locator(choice['selector']) if choice.get('selector') else page.locator(choice['selector_query']).nth(choice['index']))
                    control.fill(step['query'],timeout=10000)
                    control.press('Enter',no_wait_after=True)
                else:
                    page.mouse.click(*choice['point'])
                    page.keyboard.press('Control+A')
                    page.keyboard.type(step['query'])
                    page.keyboard.press('Enter')
                page.wait_for_function(r"""s=>{
                    const body=(document.body?.innerText||'').slice(0,50000);
                    const url=decodeURIComponent(location.href.replace(/\+/g,' ')).toLowerCase();
                    return s.already || (location.href!==s.before_url&&url.includes(s.query.toLowerCase())) ||
                        (body!==s.before_text&&body.toLowerCase().includes(s.query.toLowerCase()));
                }""",arg={'query':step['query'],'before_url':before['url'],'before_text':prior_text,
                          'already':already_showing},timeout=12000)
                page.wait_for_load_state('domcontentloaded',timeout=12000)
                self._check_page(page)
                candidates=page.locator('[data-result] h2 a,.arxiv-result .list-title a,.mw-search-result-heading a,.mw-search-exists a').evaluate_all("es=>es.slice(0,5).map(e=>({text:e.innerText,href:e.href}))")
                if getattr(trace,'intent',None)=='FIND_DOCUMENT':
                    def terms(text):
                        return {w[:-1] if w.endswith('s') and len(w)>3 else w for w in re.findall(r'\w+',text.casefold())
                                if w not in {'a','an','the','is','all','you','of','for','and','about'}}
                    wanted=terms(step['query'])
                    matching=[r for r in candidates if wanted and wanted<=terms(r['text'])]
                    if not matching:
                        title=page.locator('h1').first.inner_text() if page.locator('h1').count() else ''
                        if wanted and wanted<=terms(title):matching=[{'text':title,'href':page.url}]
                    if not matching:
                        raise ClarificationNeeded('Search completed, but no verified matching document was found. Refine the topic or inspect the returned results.')
                    candidates=matching
                post={'name':'Search query appears in results or URL','passed':True,'query':step['query'],'url':page.url,'result_candidates':candidates,'already_showing_verified_results':already_showing}
            elif action=='open_result':
                if choice.get('href'):safe_url(choice['href'])
                if pdf_url(choice.get('href','')):
                    raise ClarificationNeeded('The selected result is a PDF; use an explicitly confirmed download')
                old=page.url
                if getattr(self,'workflow',None)=='browser_sequence' and urlparse(page.url).hostname=='en.wikipedia.org' and choice.get('href'):
                    page.goto(safe_url(choice['href']),wait_until='domcontentloaded',timeout=25000)
                    trace.emit('browser_navigation',method='navigate_to_selected_dom_link',url=page.url)
                else:
                    self._click(page,choice)
                    page.wait_for_timeout(500)
                    if context.pages[-1]!=page:
                        page=context.pages[-1]
                    if page.url==old:page.wait_for_url(lambda url:str(url)!=old,timeout=15000)
                    page.wait_for_load_state('domcontentloaded',timeout=15000)
                if page.url==old:
                    raise ValueError('Opening the result did not change the page URL')
                self._check_page(page)
                post={'name':'Result opened at a new URL','passed':True,'url':page.url}
            else:
                url=choice.get('href')
                if not url:
                    raise ClarificationNeeded('The download control has no inspectable URL; specify a direct PDF link')
                result=self._download(context,{'url':safe_url(url),'folder':str(self.folder),
                                               'plan_id':trace.plan_id,'grounding':choice},approval)
                return page,result
        elif action=='back':
            if getattr(self,'seed_history_count',0)<2:
                raise ClarificationNeeded('No previous public browser history entry; open another page first')
            old=page.url
            response=page.go_back(wait_until='domcontentloaded',timeout=15000)
            if page.url==old:
                raise ClarificationNeeded('No previous browser history entry; open another page first')
            post={'name':'Browser history moved back','passed':True,'url':page.url}
        elif action=='scroll':
            direction,amount=step['direction'],step['amount']
            if direction in ['top','bottom']:
                page.evaluate("d=>scrollTo(0,d==='top'?0:document.documentElement.scrollHeight)",direction)
            else:
                dx=amount*(-1 if direction=='left' else 1) if direction in ['left','right'] else 0
                dy=amount*(-1 if direction=='up' else 1) if direction in ['up','down'] else 0
                page.mouse.wheel(dx,dy)
            page.wait_for_timeout(300)
            after=page.evaluate('()=>[scrollX,scrollY,innerWidth,innerHeight,document.documentElement.scrollWidth,document.documentElement.scrollHeight]')
            changed=before['scroll']!=after[:2]
            boundary=(direction in ['up','top'] and after[1]<=1) or (direction in ['down','bottom'] and after[1]+after[3]>=after[5]-2)
            boundary=boundary or (direction=='left' and after[0]<=1) or (direction=='right' and after[0]+after[2]>=after[4]-2)
            if not changed and not boundary:
                raise ValueError('Scrolling did not move the viewport or reach the requested boundary')
            post={'name':'Viewport moved or requested boundary satisfied','passed':True,'before_scroll':before['scroll'],'scroll':after[:2]}
        else:
            raise ValueError('Unsupported action')
        return page,{'status':'success','grounding_method':choice['method'] if choice else 'direct',
                     'postcondition':post,'url':page.url,
                     'overlay_path':choice.get('overlay_path') if choice else None}

    def _download(self,context,pending,approval):
        # A caller must explicitly confirm this URL (or a benchmark scope) and exact folder.
        if not pending.get('destination'):
            name=re.sub(r'[^A-Za-z0-9._-]','_',Path(unquote(urlparse(pending['url']).path)).name or 'document')
            if not name.lower().endswith('.pdf'):name+='.pdf'
            pending={**pending,'destination':str((self.folder/(hashlib.sha256(pending['url'].encode()).hexdigest()[:12]+'_'+name)).resolve()),
                     'max_bytes':50*1024**2}
        allowed=(approval and approval.get('confirmed') is True
                 and Path(approval.get('folder','')).resolve()==self.folder
                 and (approval.get('url')==pending['url']
                      or pending['url'] in approval.get('approved_urls',[])))
        if not allowed:
            return {'status':'confirmation_required','pending_download':pending,
                    'reason':'Confirm this PDF URL and approved destination before any download request',
                    'grounding_method':pending.get('grounding',{}).get('method','direct')}
        url=safe_url(pending['url'])
        if pending.get('stream_download'):
            from .file_downloads import approved_download
            name=Path(unquote(urlparse(url).path)).name or 'document'
            name=re.sub(r'[^A-Za-z0-9._-]','_',name)
            if not name.lower().endswith('.pdf'):name+='.pdf'
            destination=str(Path(pending.get('destination') or self.folder/(uuid.uuid4().hex[:8]+'_'+name)).resolve())
            if Path(destination).parent!=self.folder:raise ValueError('PDF destination differs from approved folder')
            result=approved_download({'url':url,'destination':destination,'extension':'.pdf','max_bytes':50*1024**2},
                {'confirmed':True,'url':url,'destination':destination})
            return {'status':'success','file_path':result['file_path'],'url':url,'grounding_method':pending.get('grounding',{}).get('method','direct'),
                'download_transport':result['download_transport'],'postcondition':{'name':'Approved, nonempty, valid PDF exists','passed':True,**result['verification']}}
        self.folder.mkdir(parents=True,exist_ok=True)
        response=context.request.get(url,timeout=30000)
        if not response.ok:
            raise ValueError(f'PDF request failed: HTTP {response.status}')
        if int(response.headers.get('content-length','0') or 0)>50*1024*1024:
            raise ValueError('PDF exceeds the 50 MiB demo download limit')
        body=response.body()
        if len(body)>50*1024*1024:
            raise ValueError('PDF exceeds the 50 MiB demo download limit')
        name=Path(unquote(urlparse(url).path)).name or 'document'
        name=re.sub(r'[^A-Za-z0-9._-]','_',name)
        if not name.lower().endswith('.pdf'):
            name+='.pdf'
        target=(self.folder/(uuid.uuid4().hex[:8]+'_'+name)).resolve()
        if self.folder not in target.parents:
            raise ValueError('Download path escaped the approved folder')
        target.write_bytes(body)
        checked=verify_pdf(target)
        return {'status':'success','grounding_method':pending.get('grounding',{}).get('method','direct'),
                'file_path':str(target),'download_transport':'playwright_context_request',
                'postcondition':{'name':'Approved, nonempty, valid PDF exists','passed':True,**checked},
                'url':url,'overlay_path':pending.get('grounding',{}).get('overlay_path')}

    def run(self,command,current_url=None,start_urls=None,approval=None,on_event=None,input_source='typed',viewport_state=None):
        trace=Trace(ROOT/'artifacts/agent_runs')
        original_emit=trace.emit
        def emit(event,**fields):
            row=original_emit(event,**fields)
            if on_event:
                on_event(row)
            return row
        trace.emit=emit
        started=time.perf_counter()
        prediction=self.nlu.predict(command)
        trace.emit('prediction',command=command,prediction=prediction,mode=self.mode,input_source=input_source)
        completed,retries,records=0,0,[]
        try:
            plan=make_plan(command,prediction,current_url=(start_urls[-1] if start_urls else current_url))
            trace.plan_id=plan['id']
            trace.intent=plan['intent']
            self.workflow=plan.get('workflow')
            trace.emit('plan',plan=plan)
        except (UnsupportedInstruction,ClarificationNeeded,ValueError) as exc:
            status='rejected' if isinstance(exc,UnsupportedInstruction) else 'clarification_required'
            result={'input_source':input_source,'status':status,'reason':str(exc),'prediction':prediction,'plan':None,
                    'steps':0,'retries':0,'interventions':int(status!='rejected'),
                    'elapsed_seconds':time.perf_counter()-started,'trace_path':str(trace.path),'screenshots':[]}
            trace.emit('finished',result=result)
            return result
        os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
        from playwright.sync_api import sync_playwright
        status,reason,pending='success',None,None
        screenshots=[]
        try:
            with sync_playwright() as p:
                browser=self._launch_browser(p)
                self.browser_info={'channel':self.browser_channel or 'chromium','version':browser.version}
                # Unexpected navigation downloads are disabled; approved PDFs use the scoped request path.
                context=new_context(browser,accept_downloads=False,viewport={'width':1440,'height':900})
                self.http_status={}
                def response_seen(response):
                    if response.request.resource_type=='document':
                        self.http_status[response.url]=response.status
                context.on('response',response_seen)
                page=context.new_page()
                page.set_default_timeout(10000)
                seed_urls=start_urls or ([current_url] if current_url and current_url!='about:blank' else [])
                self.seed_history_count=len(seed_urls)
                for url in seed_urls:
                    response=page.goto(safe_url(url),wait_until='domcontentloaded',timeout=20000)
                    if response and response.status>=400:
                        raise ValueError(f'Start-page HTTP {response.status}: {url}')
                if viewport_state and viewport_state.get('url')==page.url:
                    position=viewport_state.get('scroll',[0,0])
                    page.evaluate('p=>scrollTo(p[0],p[1])',position)
                    page.wait_for_timeout(100)
                self.browser_info['headless']=self.headless
                self.browser_info['user_agent']=page.evaluate('navigator.userAgent')
                trace.emit('browser_ready',url=page.url,browser=self.browser_info)
                for index,step in enumerate(plan['steps'],1):
                    outcome=None
                    for attempt in range(3):
                        t=time.perf_counter()
                        trace.emit('step_started',step=index,action=step,attempt=attempt+1,url=page.url)
                        try:
                            if plan.get('workflow')=='browser_sequence':
                                commands={'navigate':'Open '+step.get('url',''),'search':'Search for '+step.get('query','')+'.','open_result':'Open the first relevant search result',
                                    'scroll':'Scroll '+step.get('direction','down')+' '+str(step.get('amount',650))+' pixels.','back':'Go back.'}
                                generated=commands[step['action']]
                                raw=self.nlu.predict(generated)
                                # The explicit compound grammar supplies this action; never rewrite raw model output.
                                validate_plan(plan)
                                checked=None
                                if raw.get('accepted'):
                                    try:
                                        proposed=make_plan(generated,raw,page.url)
                                        if proposed['steps'][-1]['action']==step['action']:checked=proposed
                                    except (ValueError,ClarificationNeeded,UnsupportedInstruction):pass
                                trace.emit('generated_browser_command',command=generated,raw_bilstm=raw,
                                    neural_action_plan=checked,action=step,
                                    action_authority='accepted single-intent model' if checked else 'explicit deterministic browser-sequence grammar')
                            step_start_url=page.url
                            page,outcome=self._step(page,context,step,trace,index,approval)
                            if plan.get('workflow')=='browser_sequence':
                                if step['action']=='back':self.seed_history_count=max(1,self.seed_history_count-1)
                                elif outcome.get('postcondition',{}).get('url') and outcome['postcondition']['url']!=step_start_url:self.seed_history_count+=1
                            outcome['elapsed_seconds']=time.perf_counter()-t
                            shot=self._capture(page,trace.directory,f'step_{index}_attempt_{attempt+1}')
                            if shot:
                                screenshots.append(shot)
                            outcome['screenshot_path']=shot
                            trace.emit('step_finished',step=index,attempt=attempt+1,result=outcome)
                            if outcome['status']=='confirmation_required':
                                status='confirmation_required';reason=outcome['reason'];pending=outcome['pending_download']
                            else:
                                completed+=1
                            records.append(outcome)
                            break
                        except ClarificationNeeded as exc:
                            status,reason='clarification_required',str(exc)
                            shot=self._capture(page,trace.directory,f'clarification_{index}')
                            if shot:
                                screenshots.append(shot)
                            trace.emit('clarification',step=index,reason=reason,screenshot_path=shot)
                            break
                        except Exception as exc:
                            trace.emit('step_error',step=index,attempt=attempt+1,error=type(exc).__name__+': '+str(exc),
                                       elapsed_seconds=time.perf_counter()-t)
                            if attempt==2 or step['action']=='download' or (step['action']=='navigate' and pdf_url(step['url'])):
                                status,reason='failed',str(exc)
                                shot=self._capture(page,trace.directory,f'failed_{index}')
                                if shot:
                                    screenshots.append(shot)
                                break
                            else:
                                retries+=1
                                page.wait_for_timeout(350)
                    if status!='success':
                        break
                final_url=page.url
                viewport_state={'url':page.url,'scroll':page.evaluate('()=>[scrollX,scrollY]')}
                persist(context);browser.close()
        except Exception as exc:
            status=('clarification_required' if isinstance(exc,ClarificationNeeded) else 'failed')
            reason=type(exc).__name__+': '+str(exc)
            final_url=None
            trace.emit('browser_error',error=reason)
        if pending:
            pending['trace_path']=str(trace.path)
            pending['browser_channel']=self.browser_channel
        result={'input_source':input_source,'status':status,'reason':reason,'prediction':prediction,'plan':plan,
                'steps':completed,'retries':retries,'interventions':int(status in ['clarification_required','confirmation_required']),
                'elapsed_seconds':time.perf_counter()-started,'trace_path':str(trace.path),
                'viewport_state':viewport_state,'browser':self.browser_info,'screenshots':screenshots,'step_results':records,'final_url':final_url,'pending_download':pending}
        trace.emit('finished',result=result)
        return result

    def approve_pending(self,pending,on_event=None,confirmation_source='explicit UI action'):
        # Confirmation is required from the UI or an explicitly recorded user decision.
        from playwright.sync_api import sync_playwright
        os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
        started=time.perf_counter()
        def append(event,**fields):
            if pending.get('trace_path'):
                row={'timestamp':datetime.now(timezone.utc).isoformat(),'event':event,
                     'phase_elapsed_seconds':time.perf_counter()-started,**fields}
                with Path(pending['trace_path']).open('a',encoding='utf-8') as stream:
                    stream.write(json.dumps(row,default=str)+'\n')
        append('download_confirmed',confirmation=confirmation_source,url=pending['url'],folder=str(self.folder))
        try:
            with sync_playwright() as p:
                browser=self._launch_browser(p)
                self.browser_info={'channel':self.browser_channel or 'chromium','version':browser.version}
                context=new_context(browser,accept_downloads=False)
                result=self._download(context,pending,{'confirmed':True,'url':pending['url'],'folder':str(self.folder)})
                browser.close()
            result['elapsed_seconds']=time.perf_counter()-started
            append('download_completed',result=result)
            return result
        except Exception as exc:
            append('download_failed',error=type(exc).__name__+': '+str(exc))
            raise

    def _launch_browser(self,p):
        return p.chromium.launch(headless=self.headless,channel='chrome' if self.browser_channel=='chrome' else None)

    def verify_research_abstract(self,paper,directory):
        """Navigate for real; API metadata alone is not browser verification."""
        from .research_sources.arxiv_source import base_id
        directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
        command='Open '+paper['abstract_url'];raw=self.nlu.predict(command)
        result={'status':'failed','command':command,'raw_bilstm':raw,'expected_url':paper['abstract_url'],'grounding_method':'direct_navigation'}
        started=time.perf_counter()
        try:
            plan=make_plan(command,raw);result['plan']=plan
            if len(plan['steps'])!=1 or plan['steps'][0]!={'action':'navigate','url':paper['abstract_url']}:
                raise ValueError('NLU/planner did not validate the generated abstract navigation')
            os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.tools/browsers')
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                browser=self._launch_browser(p)
                try:
                    context=new_context(browser,accept_downloads=False,viewport={'width':1440,'height':900});page=context.new_page()
                    from playwright.sync_api import TimeoutError as BrowserTimeout
                    result['navigation_errors']=[]
                    for navigation_attempt in range(1,3):
                        result['navigation_attempts']=navigation_attempt
                        try:
                            response=page.goto(safe_url(paper['abstract_url']),wait_until='domcontentloaded',timeout=30000)
                            break
                        except BrowserTimeout as exc:
                            result['navigation_errors'].append(str(exc))
                            if navigation_attempt==2:raise
                            page.wait_for_timeout(1000)
                    result.update(visited_url=page.url,http_status=response.status if response else None,
                                  browser={'channel':self.browser_channel or 'chromium','version':browser.version,'headless':self.headless})
                    if not response or response.status>=400:raise ValueError('Abstract page HTTP '+str(result['http_status']))
                    expected=urlparse(paper['abstract_url']);actual=urlparse(page.url)
                    ident=actual.path.split('/abs/')[-1] if '/abs/' in actual.path else ''
                    if actual.netloc!=expected.netloc or base_id(ident)!=base_id(paper['arxiv_id']):
                        raise ValueError('Loaded abstract URL does not match selected paper ID')
                    meta=page.locator('meta[name="citation_arxiv_id"]').first
                    meta_id=(meta.get_attribute('content') or '').replace('arXiv:','') if meta.count() else ''
                    if meta_id and base_id(meta_id)!=base_id(paper['arxiv_id']):raise ValueError('Abstract page citation ID differs from metadata')
                    page.locator('h1').first.wait_for(timeout=10000)
                    norm=lambda t:' '.join(re.findall(r'\w+',t.casefold()))
                    heading=next((h for h in page.locator('h1').all_inner_texts() if norm(paper['title']) in norm(h)),None)
                    if heading is None:raise ValueError('Abstract page title differs from source metadata')
                    abstract=page.locator('blockquote.abstract,blockquote,[data-abstract]').first.inner_text(timeout=10000)
                    if len(abstract.strip())<20:raise ValueError('No readable abstract on actual page')
                    shot=directory/'abstract.png';page.screenshot(path=str(shot))
                    result.update(status='verified',verified_id=paper['arxiv_id'],page_title=heading,screenshot_path=str(shot))
                finally:
                    if 'context' in locals():persist(context)
                    browser.close()
        except Exception as exc:result['error']=type(exc).__name__+': '+str(exc)
        result['elapsed_seconds']=time.perf_counter()-started
        return result
