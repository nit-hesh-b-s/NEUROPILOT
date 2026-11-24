"""Small validated action grammar; no arbitrary code or destructive actions."""
from urllib.parse import urlparse
import jsonschema
import re
import uuid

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
 'intent':{'enum':SUPPORTED},'workflow':{'enum':['single','arxiv_pdf']},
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
    return value


def validate_plan(plan):
    jsonschema.validate(plan,PLAN_SCHEMA)
    for step in plan['steps']:
        if step['action']=='navigate':
            safe_url(step['url'])
    return plan


def make_plan(command, prediction, current_url=None):
    intent=prediction['intent']
    if not prediction.get('accepted') or intent=='OUT_OF_SCOPE' or intent not in SUPPORTED:
        raise UnsupportedInstruction(prediction.get('reason') or 'Unsupported instruction')
    if re.search(r'^\s*(delete|purchase|buy|pay|send email|log in|login|upload|execute)\b|\bthen\s+(delete|purchase|buy|pay|upload|execute)\b',command,re.I):
        raise UnsupportedInstruction('Action is outside the browser demo capabilities')
    slots={}
    for item in prediction.get('slots',[]):
        slots.setdefault(item['type'],[]).append(item['text'])
    first=lambda *names:next((slots[n][0] for n in names if slots.get(n)),None)
    explicit=re.search(r'https?://[^\s<>"\']+',command)
    sites={'arxiv':'https://arxiv.org','wikipedia':'https://en.wikipedia.org/wiki/Special:Search',
           'github':'https://github.com'}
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
    literal=re.match(r'^\s*search\s+for\s+(.+)$',command,re.I)
    followup=re.search(r'\bopen\s+(?:the\s+)?(?:top|first)(?:\s+relevant)?(?:\s+search)?\s+result\b.*\bdownload\b.*\bpdf\b',command,re.I)
    if literal and not followup:
        query=re.sub(r'\s+on\s+(?:arxiv(?:\.org)?|wikipedia)\.?\s*$','',literal.group(1),flags=re.I).strip()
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
        amount_text=(first('AMOUNT') or '650 pixels').lower()
        match=re.search(r'\d+',amount_text)
        number=int(match.group()) if match else next((n for word,n in [('one',1),('two',2),('three',3)] if word in amount_text),650)
        amount=number*(750 if 'page' in amount_text or 'screen' in amount_text else 1)
        steps=[{'action':'scroll','direction':direction,'amount':min(5000,max(1,amount))}]
    plan={'id':uuid.uuid4().hex[:12],'command':command,'intent':intent,
          'workflow':'arxiv_pdf' if workflow else 'single','steps':steps}
    return validate_plan(plan)
