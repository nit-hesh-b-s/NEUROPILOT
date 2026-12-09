"""Small validated action grammar; no arbitrary code or destructive actions."""
from urllib.parse import urlparse
import jsonschema
import re
import uuid
import ipaddress

SUPPORTED=['OPEN_WEBSITE','SEARCH','FIND_DOCUMENT','DOWNLOAD_FILE','NAVIGATE_BACK','SCROLL']
STEP_SCHEMAS=[
 {'type':'object','properties':{'action':{'const':'navigate'},'url':{'type':'string','minLength':1}},'required':['action','url'],'additionalProperties':False},
 {'type':'object','properties':{'action':{'const':'search'},'query':{'type':'string','minLength':1}},'required':['action','query'],'additionalProperties':False},
 {'type':'object','properties':{'action':{'const':'open_result'},'target':{'type':'string','minLength':1}},'required':['action','target'],'additionalProperties':False},
 {'type':'object','properties':{'action':{'const':'download'},'target':{'type':'string','minLength':1}},'required':['action','target'],'additionalProperties':False},
 {'type':'object','properties':{'action':{'const':'back'}},'required':['action'],'additionalProperties':False},
 {'type':'object','properties':{'action':{'const':'scroll'},'direction':{'enum':['up','down','left','right','top','bottom']},'amount':{'type':'integer','minimum':1,'maximum':5000}},'required':['action','direction','amount'],'additionalProperties':False},
]
PLAN_SCHEMA={'type':'object','properties':{'id':{'type':'string'},'command':{'type':'string'},
 'intent':{'enum':SUPPORTED},'workflow':{'enum':['single','arxiv_pdf','browser_sequence']},'routing':{'const':'deterministic_browser_sequence'},
 'steps':{'type':'array','minItems':1,'maxItems':8,'items':{'oneOf':STEP_SCHEMAS}}},
 'required':['id','command','intent','workflow','steps'],'additionalProperties':False}


class ClarificationNeeded(ValueError):
    pass


class UnsupportedInstruction(ValueError):
    pass


def safe_url(value):
    value=value.strip()
    if not re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:',value):
        value='https://'+value
    parsed=urlparse(value)
    if parsed.scheme not in ['http','https'] or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Only ordinary HTTP(S) navigation is supported')
    try:address=ipaddress.ip_address(parsed.hostname)
    except ValueError:address=None
    if address and not address.is_global and not address.is_loopback:raise ValueError('Private/link-local navigation is not supported')
    return value


def validate_plan(plan):
    jsonschema.validate(plan,PLAN_SCHEMA)
    for step in plan['steps']:
        if step['action']=='navigate':
            safe_url(step['url'])
    return plan


def make_plan(command, prediction, current_url=None):
    from .goal_parser import parse_goal
    from .browser_sequence import browser_sequence
    sequence=browser_sequence(command,current_url)
    if sequence:return validate_plan(sequence)
    direct=re.fullmatch(r'\s*(?:open|visit|go to)\s+(https?://[^\s<>"\']+)\s*',command,re.I)
    if direct:
        # An explicit bounded navigation needs no inferred intent or slot repair.
        # The caller retains the unchanged neural prediction as provenance.
        return validate_plan({'id':uuid.uuid4().hex[:12],'command':command,'intent':'OPEN_WEBSITE','workflow':'single',
            'steps':[{'action':'navigate','url':safe_url(direct[1].rstrip('.,);'))}]})
    literal_search=re.fullmatch(r'\s*search for\s+([^\n\r]{1,300}?)\.?\s*',command,re.I)
    if literal_search and current_url and not re.search(r',|\b(?:and|then)\s+(?:open|download|save|go|navigate)\b',literal_search[1],re.I):
        query=re.sub(r'\s+on\s+(?:arxiv(?:\.org)?|wikipedia)\.?\s*$','',literal_search[1],flags=re.I).strip()
        return validate_plan({'id':uuid.uuid4().hex[:12],'command':command,'intent':'SEARCH','workflow':'single',
            'steps':[{'action':'search','query':query}]})
    routing=parse_goal(command)
    if routing['kind']=='research_collection':
        raise ClarificationNeeded('This is a research collection goal. Use the Research Collection plan rather than a single download action.')
    if routing['kind']=='clarification_required':
        raise ClarificationNeeded(routing['reason'])
    intent=prediction['intent']
    if not prediction.get('accepted') or intent=='OUT_OF_SCOPE' or intent not in SUPPORTED:
        raise UnsupportedInstruction(
                'Multiple dataset downloads are not supported by this prototype. Use short browser commands and confirmed PDF downloads; no action was executed.'
                if re.search(r'\bdatasets?\b',command,re.I) and re.search(r'\bdownload\b',command,re.I)
                else (prediction.get('reason') or 'Unsupported instruction')+'. Use a short browser command: open a URL, search, find a document, scroll, go back, or download the PDF.')
    if re.search(r'^\s*(delete|purchase|buy|pay|send email|log in|login|upload|execute)\b|\bthen\s+(delete|purchase|buy|pay|upload|execute)\b',command,re.I):
        raise UnsupportedInstruction('Action is outside the browser demo capabilities')
    slots={}
    for item in prediction.get('slots',[]):
        slots.setdefault(item['type'],[]).append(item['text'])
    first=lambda *names:next((slots[n][0] for n in names if slots.get(n)),None)
    explicit=re.search(r'https?://[^\s<>"\']+',command)
    sites={'arxiv':'https://arxiv.org','wikipedia':'https://en.wikipedia.org/wiki/Special:Search',
           'github':'https://github.com','kaggle':'https://www.kaggle.com/datasets'}
    website=first('URL','WEBSITE')
    if explicit:
        website=explicit.group().rstrip('.,);')
    elif website:
        website=next((url for name,url in sites.items() if name in website.lower()),website)
    site=next((url for name,url in sites.items() if name in command.lower()),None)
    if not explicit:
        website=site or website
    query=first('QUERY','FILE_NAME')
    # Preserve the complete explicit query even when the token head misses a boundary.
    literal=re.match(r'^\s*(?:search\s+for|find\s+(?:(?:a|the)\s+)?(?:documents?|papers?|files?)\s+(?:about|on|for))\s+(.+)$',command,re.I)
    followup=re.search(r'\bopen\s+(?:the\s+)?(?:top|first)(?:\s+relevant)?(?:\s+search)?\s+result\b.*\bdownload\b.*\bpdf\b',command,re.I)
    if literal and not followup:
        query=re.sub(r'\s+on\s+(?:arxiv(?:\.org)?|wikipedia)\.?\s*$','',literal.group(1),flags=re.I).strip().rstrip('.')
    workflow=bool(re.search(r'\bsearch\b',command,re.I) and followup)
    steps=[]
    if workflow:
        match=re.search(r'search\s+(?:for\s+)?(.+?)(?:,|\bthen\b|\band open\b)',command,re.I)
        query=(match.group(1).strip() if match else query)
        if query:
            query=re.sub(r'\s+on\s+arxiv(?:\.org)?\s*$','',query,flags=re.I)
        if not query:
            raise ClarificationNeeded('What research topic should I search for?')
        steps=[{'action':'navigate','url':'https://arxiv.org'},
               {'action':'search','query':query},
               {'action':'open_result','target':'top result'},
               {'action':'download','target':'PDF'}]
    elif intent=='OPEN_WEBSITE':
        if current_url and current_url!='about:blank' and re.fullmatch(r'\s*(?:open|visit|go to)\s+(?:(?:the|this|current)\s+)*(?:website|page)\.?\s*',command,re.I):
            website=current_url
        target=first('TARGET')
        if target and re.search(r'\b(first|top|result)\b',target,re.I) and not website:
            steps=[{'action':'open_result','target':'top result'}]
        else:
            if not website:
                website=site
            if not website:
                raise ClarificationNeeded('Which website or URL should I open?')
            steps=[{'action':'navigate','url':safe_url(website)}]
    elif intent in ['SEARCH','FIND_DOCUMENT']:
        if not query:
            raise ClarificationNeeded('What should I search for?')
        destination=site or website or current_url or 'https://arxiv.org'
        if destination=='about:blank':
            destination='https://arxiv.org'
        if not current_url or destination!=current_url:
            steps.append({'action':'navigate','url':safe_url(destination)})
        steps.append({'action':'search','query':query})
    elif intent=='DOWNLOAD_FILE':
        steps=[{'action':'download','target':first('FILE_NAME','TARGET') or 'PDF'}]
    elif intent=='NAVIGATE_BACK':
        steps=[{'action':'back'}]
    elif intent=='SCROLL':
        direction=(first('DIRECTION') or '').lower()
        if direction not in ['up','down','left','right','top','bottom']:
            raise ClarificationNeeded('Which direction should I scroll?')
        explicit_amount=re.search(r'\b(?:up|down|left|right)\s+(.+?\s+(?:pixels?|pages?|screens?))\b',command,re.I)
        amount_text=(explicit_amount.group(1) if explicit_amount else first('AMOUNT') or '650 pixels').lower()
        numeric=re.search(r'(?<!\w)-?\d+',amount_text)
        if numeric:
            number=int(numeric.group())
        else:
            words=re.findall(r'[a-z]+',amount_text)
            values=dict(zip('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(),range(20)))
            values.update(dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(),range(20,100,10))))
            number=0
            for word in words:
                if word in values: number+=values[word]
                elif word=='hundred': number=max(1,number)*100
                elif word=='thousand': number=max(1,number)*1000
                elif word not in ['and','pixel','pixels','page','pages','screen','screens']:
                    raise ClarificationNeeded('Specify an exact positive scroll amount in pixels or pages')
        if number<=0:
            raise ClarificationNeeded('Scroll amount must be positive')
        amount=number*(750 if 'page' in amount_text or 'screen' in amount_text else 1)
        steps=[{'action':'scroll','direction':direction,'amount':min(5000,max(1,amount))}]
    plan={'id':uuid.uuid4().hex[:12],'command':command,'intent':intent,
          'workflow':'arxiv_pdf' if workflow else 'single','steps':steps}
    return validate_plan(plan)
