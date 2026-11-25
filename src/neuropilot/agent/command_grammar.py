"""Explicit bounded browser grammar. This never changes or fabricates neural predictions."""
import re
from urllib.parse import urlparse,parse_qs

SITES={'kaggle':'https://www.kaggle.com/datasets','wikipedia':'https://en.wikipedia.org/wiki/Special:Search',
       'arxiv':'https://arxiv.org','github':'https://github.com','google':'https://www.google.com',
       'duckduckgo':'https://duckduckgo.com'}
NUMBERS={'one':1,'two':2,'three':3,'four':4,'five':5}
START=r'(?:try\s+)?(?:finding|find|search(?:ing)?|look|download|open|go|navigate|visit|scroll|delete|buy|purchase|pay|log\s+in|login|upload|send|email|run|shell|execute)\b'


def site_url(text):
    from .planner import safe_url,ClarificationNeeded
    value=re.sub(r'^(?:the\s+)?|(?:\s+(?:website|site))$','',text.strip(),flags=re.I).strip().rstrip('.')
    key=re.sub(r'\.(?:org|com)$','',value.lower()).removeprefix('www.')
    if key in SITES:return SITES[key]
    value=safe_url(value)
    host=urlparse(value).hostname
    if '.' not in host and host!='localhost':
        raise ClarificationNeeded('Please provide the full website URL, for example https://example.com.')
    return value


def number(text):
    from .planner import ClarificationNeeded
    value=NUMBERS.get(text.lower(),int(text) if text.isdigit() else 0)
    if not 1<=value<=5:raise ClarificationNeeded('Request between 1 and 5 datasets at a time.')
    return value


def scroll_amount(text):
    from .planner import ClarificationNeeded
    text=(text or '650 pixels').lower().strip()
    match=re.fullmatch(r'(-?\d+)\s*(pixels?|px|pages?|screens?)?',text)
    unit='pixels'
    if match:n=int(match.group(1));unit=match.group(2) or unit
    else:
        words=text.replace('-',' ').split()
        values=dict(zip('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(),range(20)))
        values.update(dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(),range(20,100,10))))
        n=0
        for word in words:
            if word in values:n+=values[word]
            elif word=='hundred':n=max(n,1)*100
            elif word=='thousand':n=max(n,1)*1000
            elif word in ['pixel','pixels','px','page','pages','screen','screens']:unit=word
            elif word!='and':raise ClarificationNeeded('Use an exact scroll amount such as 500 pixels or one page.')
    if n<=0:raise ClarificationNeeded('Scroll amount must be positive.')
    return min(5000,n*(750 if unit.startswith(('page','screen')) else 1))


def explicit_plan(command,prediction,current_url=None):
    from .planner import ClarificationNeeded,UnsupportedInstruction
    text=re.sub(r'^\s*(?:please\s+|can you\s+|could you\s+)','',command,flags=re.I).strip().rstrip('.,!?')
    if not text:return None
    # Split only before action verbs; conjunctions inside topics remain intact.
    clauses=re.split(r'(?:,\s*|\s+(?:and\s+then|and|then)\s+)(?='+START+')',text,flags=re.I)
    recognized=re.match(r'^(?:open|go\s+to|navigate\s+to|visit|search|find|try\s+finding|look\s+for|scroll|back|previous\s+page|download)\b',text,re.I)
    if not recognized:return None
    if prediction.get('reason')=='Instruction exceeds trained token limit' or len(text)>2000:
        raise UnsupportedInstruction('This request is too long. Split it into shorter browser instructions.')
    steps=[];intent=None;dataset_query=None
    destination=current_url if current_url and current_url!='about:blank' else None
    dataset_count=next((number(m.group(1)) for c in clauses if (m:=re.fullmatch(r'download\s+(\d+|one|two|three|four|five)\s+(?:datasets?|of them)',c,re.I))),3)
    for raw in clauses:
        clause=re.sub(r'^(?:please\s+|try\s+)','',raw.strip(),flags=re.I).strip().rstrip('.,!?')
        if re.match(r'^(?:delete|buy|purchase|pay|log\s+in|login|upload|send|email|run|shell|execute)\b',clause,re.I):
            raise UnsupportedInstruction('This action is not supported. Browser navigation, search, scrolling and confirmed downloads are available.')
        if re.fullmatch(r'(?:go\s+back|navigate\s+back|back|previous\s+page|go\s+to\s+(?:the\s+)?previous\s+page)',clause,re.I):
            steps.append({'action':'back'});intent=intent or 'NAVIGATE_BACK';continue
        if re.fullmatch(r'open\s+(?:the\s+)?(?:first|top)(?:\s+relevant)?(?:\s+search)?\s+result',clause,re.I):
            steps.append({'action':'open_result','target':'top result'});intent=intent or 'OPEN_WEBSITE';continue
        m=re.fullmatch(r'(?:go\s+to|navigate\s+to|open|visit)\s+(.+)',clause,re.I)
        if m:
            destination=site_url(m.group(1));steps.append({'action':'navigate','url':destination})
            intent=intent or 'OPEN_WEBSITE';continue
        m=re.fullmatch(r'scroll\s+(?:to\s+)?(up|down|left|right|top|bottom)(?:\s+(.+))?',clause,re.I)
        if m:
            steps.append({'action':'scroll','direction':m.group(1).lower(),'amount':scroll_amount(m.group(2))})
            intent=intent or 'SCROLL';continue
        m=re.fullmatch(r'(?:find(?:ing)?|search(?:ing)?(?:\s+for)?|look(?:ing)?\s+for)\s+(.+)',clause,re.I)
        if m:
            body=m.group(1).strip()
            scope=re.search(r'\s+on\s+(kaggle(?:\.com)?|wikipedia|arxiv(?:\.org)?|https?://\S+)$',body,re.I)
            if scope:destination=site_url(scope.group(1));body=body[:scope.start()].strip()
            datasets=re.match(r'datasets?(?:\s+(?:related\s+to|about|for|on|matching))?\s+(.+)$',body,re.I)
            if datasets:
                dataset_query=datasets.group(1).strip().strip('"')
                if not dataset_query:raise ClarificationNeeded('What topic should the datasets cover?')
                is_local=destination and urlparse(destination).hostname in ['127.0.0.1','localhost']
                if not is_local:destination=SITES['kaggle']
                if not steps and destination and destination!=current_url:
                    steps.append({'action':'navigate','url':destination})
                steps.append({'action':'dataset_search','query':dataset_query,'count':dataset_count,
                              'provider':'current' if is_local else 'kaggle'})
                intent='FIND_DOCUMENT';continue
            if re.fullmatch(r'datasets?',body,re.I):raise ClarificationNeeded('What topic should the datasets cover?')
            query=re.sub(r'^(?:documents?|papers?|files?)\s+(?:about|on|for)\s+','',body,flags=re.I).strip().strip('"')
            if not query:raise ClarificationNeeded('What should I search for?')
            destination=destination or SITES['arxiv']
            if not steps and destination!=current_url:steps.append({'action':'navigate','url':destination})
            steps.append({'action':'search','query':query});intent=intent or ('FIND_DOCUMENT' if clause.lower().startswith('find') else 'SEARCH');continue
        m=re.fullmatch(r'download\s+(\d+|one|two|three|four|five)\s+(?:datasets?|of them)',clause,re.I)
        if m:
            count=number(m.group(1))
            if not dataset_query:
                query=parse_qs(urlparse(destination or '').query).get('search',[None])[0]
                if not query:raise ClarificationNeeded('First search for datasets, or include the topic in this request.')
                steps.append({'action':'dataset_search','query':query,'count':count,'provider':'kaggle'})
            steps.append({'action':'request_datasets','count':count});intent='FIND_DOCUMENT';continue
        m=re.fullmatch(r'download\s+(?:(?:the|this|that|a)\s+)?(pdf|zip|file|document|dataset)(?:\s+(?:file|document))?',clause,re.I)
        if m:
            steps.append({'action':'download','target':m.group(1).upper()});intent=intent or 'DOWNLOAD_FILE';continue
        if len(clauses)==1:return None
        raise ClarificationNeeded('I could not safely interpret this part: '+clause+'. Split it into an explicit browser command.')
    if not steps:return None
    if len(steps)>8:raise ClarificationNeeded('Use at most eight browser actions in one request.')
    actions=[s['action'] for s in steps]
    workflow='single'
    if 'dataset_search' in actions:workflow='dataset_workflow'
    elif len(steps)>1:
        workflow='arxiv_pdf' if actions==['navigate','search','open_result','download'] and urlparse(steps[0].get('url','')).hostname=='arxiv.org' else 'multi_step'
    return {'intent':intent,'workflow':workflow,'steps':steps,
        'interpretation':{'source':'neural_with_explicit_arguments' if prediction.get('accepted') and prediction.get('intent')==intent else 'explicit_browser_grammar',
                          'neural_accepted':bool(prediction.get('accepted')),
                          'note':'The raw BiLSTM prediction is unchanged. This plan follows explicit supported command syntax.'}}
