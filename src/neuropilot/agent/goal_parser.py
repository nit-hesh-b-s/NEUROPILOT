"""Deterministic, bounded routing; never a replacement BiLSTM prediction."""
import calendar
from datetime import date
import re

WORDS=dict(zip('one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split(),range(1,21)))
EXAMPLE='Find three research papers about CNN-based image classification published recently, open their abstracts, download the available PDFs, and give me a list of the downloaded papers.'


def research_request(text):
    return bool(re.search(r'\b(?:find|search|collect)\b',text,re.I) and
        re.search(r'\bpapers?\b',text,re.I) and
        re.search(r'\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|latest|newest|recent|recently|abstracts|pdfs|report|list)\b',text,re.I))


def parse_goal(text,recent_months=12,today=None):
    """Return explicit routing evidence; omitted count asks rather than inventing one."""
    text=text.strip()
    if not research_request(text):
        compound=bool(re.search(r'\bsearch\b.*\bopen\b.*\b(?:top|first)\b.*\bdownload\b.*\bpdf\b',text,re.I))
        return {'kind':'supported_compound' if compound else 'simple','parser':'deterministic'}
    fail=lambda reason:{'kind':'clarification_required','parser':'deterministic','reason':reason}
    if not isinstance(recent_months,int) or isinstance(recent_months,bool) or not 1<=recent_months<=60:
        return fail('Recent window must be 1–60 months.')
    if len(text)>1500:return fail('Research instruction is too long; specify one topic and 1–20 papers.')
    if re.search(r'\b(?:email|upload|purchase|delete|pay|pubmed|kaggle|wikipedia|scholar)\b',text,re.I):
        return fail('Only arXiv paper collection, abstract navigation and confirmed PDF downloads are supported.')
    m=re.match(r'^(?:find|collect|search(?:\s+for)?)\s+(?:the\s+)?(?:(?:latest|newest|recent)\s+)?(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)?\s*(?:recent\s+)?(?:research\s+)?papers?\s+(?:about|on)\s+(.+)$',text,re.I)
    if not m:return fail('Use: Find three research papers about TOPIC, open their abstracts, and download their PDFs.')
    if not m[1]:return fail('How many papers should I collect? Specify 1–20.')
    count=WORDS.get(m[1].lower(),int(m[1]) if m[1].isdigit() else 0)
    if not 1<=count<=20:return fail('Choose between 1 and 20 papers.')
    body=m[2].rstrip('. ')
    # Split only outside quoted titles/topics.
    pattern=r'"[^"]*"|\'[^\']*\'|\bpublished\b|\bsince\b|,\s*(?:and\s+)?(?=open|download|give|generate|sort by)|\s+(?:and\s+)?(?=open their abstracts|open their abstract pages|download (?:their|the|available)|give me|generate a)'
    boundary=None
    for token in re.finditer(pattern,body,re.I):
        if not token.group().startswith(('"',"'")):
            boundary=token.start();break
    topic=(body[:boundary] if boundary is not None else body).strip(' ,')
    tail=body[boundary:] if boundary is not None else ''
    topic=re.sub(r'\s+on\s+arxiv(?:\.org)?$','',topic,flags=re.I).strip()
    if not topic or len(topic)>250:return fail('Specify one research topic of at most 250 characters.')
    today=today or date.today()
    recent=bool(re.search(r'\brecent(?:ly)?\b',text,re.I))
    newest=(recent or bool(re.search(r'\b(?:latest|newest)\b',text,re.I))) and not re.search(r'\bsort by relevance\b',text,re.I)
    constraint=None;start=None;end=today
    explicit=re.search(r'\bsince\s+(\d{4}-\d{2}-\d{2})\b',tail,re.I)
    year=re.search(r'\bpublished\s+in\s+(\d{4})\b',tail,re.I)
    months=re.search(r'\blast\s+(\d+)\s+months?\b',tail,re.I)
    if explicit:
        try:start=date.fromisoformat(explicit[1])
        except ValueError:return fail('Invalid since date.')
        constraint={'type':'since','value':explicit[1]}
    elif year:
        y=int(year[1])
        if not 1900<=y<=today.year:return fail('Publication year must not be in the future.')
        start=date(y,1,1);end=min(today,date(y,12,31));constraint={'type':'year','value':y}
    elif recent or months:
        n=int(months[1]) if months else recent_months
        if not 1<=n<=60:return fail('Recent window must be 1–60 months.')
        total=today.year*12+today.month-1-n
        y,month=divmod(total,12);month+=1
        start=date(y,month,min(today.day,calendar.monthrange(y,month)[1]))
        constraint={'type':'relative','value':'recently' if not months else months[0],'months':n,'default_used':not bool(months)}
    if start and start>today:return fail('The date window starts in the future.')
    # Reject unknown action clauses instead of truncating them.
    rest=tail
    rest=re.sub(r'\bsort by (?:relevance|newest)\b','',rest,flags=re.I)
    rest=re.sub(r'\bpublished\s+(?:recently|recent|in\s+\d{4}|(?:in\s+)?the\s+last\s+\d+\s+months?)\b','',rest,flags=re.I)
    rest=re.sub(r'\bsince\s+\d{4}-\d{2}-\d{2}\b','',rest,flags=re.I)
    rest=re.sub(r'\bopen\s+(?:their|the)\s+abstracts?(?:\s+pages?)?\b','',rest,flags=re.I)
    rest=re.sub(r'\bdownload\s+(?:(?:the|their|available)\s+)*pdfs?\b','',rest,flags=re.I)
    rest=re.sub(r'\b(?:after\s+(?:asking\s+for|receiving)|with)\s+(?:my|user)\s+approval\b','',rest,flags=re.I)
    rest=re.sub(r'\bgive\s+me\s+a\s+list\s+of\s+(?:(?:the|downloaded|selected)\s+)*papers\b','',rest,flags=re.I)
    rest=re.sub(r'\bgenerate\s+(?:a\s+)?(?:collection\s+)?report\b','',rest,flags=re.I)
    if re.sub(r'\band\b|[\s,.]','',rest,flags=re.I):return fail('An action or date constraint is unsupported. Use explicit abstract, PDF and report clauses.')
    goal={'workflow_type':'research_collection','topic':topic,'requested_count':count,'source':'arxiv',
          'date_constraint':constraint,'date_range':{'start':start.isoformat() if start else None,'end':end.isoformat(),'anchored_today':today.isoformat()},
          'sort_order':'newest' if newest else 'relevance',
          'open_abstracts':bool(re.search(r'\bopen\b.*\babstracts?\b',tail,re.I)),
          'download_pdfs':bool(re.search(r'\bdownload\b.*\bpdfs?\b',tail,re.I)),
          'generate_report':bool(re.search(r'\b(?:list|report)\b',tail,re.I))}
    return {'kind':'research_collection','parser':'deterministic','goal':goal}
