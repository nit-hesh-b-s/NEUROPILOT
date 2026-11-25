"""Explicit search/collection language, separate from the frozen BiLSTM labels."""
import re
from urllib.parse import urlparse
from .planner import safe_url

WORDS={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10}
PROVIDERS={'google.com':'google','bing.com':'bing','duckduckgo.com':'duckduckgo','github.com':'github',
           'kaggle.com':'kaggle','huggingface.co':'huggingface','en.wikipedia.org':'wikipedia'}
EXTENSIONS={
 'pdf':['.pdf'],'dataset':['.csv','.tsv','.json','.jsonl','.parquet','.zip','.gz'],
 'document':['.pdf','.doc','.docx','.txt','.md','.rtf','.odt','.xlsx','.xls','.pptx'],
 'project':['.zip','.md','.txt','.json'],
 'any':['.pdf','.doc','.docx','.txt','.md','.rtf','.odt','.xlsx','.xls','.pptx','.csv','.tsv','.json','.jsonl','.parquet','.zip','.gz']}


def provider_for(url):
    host=(urlparse(url).hostname or '').lower().removeprefix('www.')
    return next((v for k,v in PROVIDERS.items() if host==k),'website')


def parse_discovery(command,start_url,default_count=5,inspect_pages=8,max_mib=50,allow_fallback=True):
    text=command.strip()
    if not text:return None
    if re.fullmatch(r'download\s+(?:(?:the|this|current|selected)\s+)?pdf\.?',text,re.I):return None
    provider=provider_for(start_url)
    conventional=bool(re.match(r'^search\s+for\s+',text,re.I))
    explicit=bool(re.match(r'^(?:please\s+)?(?:give\s+me|show\s+me|show|get|list|look\s+for|look\s+up|find|search|collect|download)\b',text,re.I))
    if not explicit:return None
    has_resource=bool(re.search(r'\b(?:datasets?|documents?|docs?|reports?|pdfs?|files?|results?|projects?|repositories|repos|csv|zip|docx)\b',text,re.I))
    # Retain the original simple command path on its established fixture/arXiv/Wikipedia pages.
    if not has_resource and not (conventional and provider in ['google','bing','duckduckgo','github','kaggle','huggingface']):return None
    if re.search(r'\b(?:papers?|abstracts?)\b',text,re.I) and provider=='website':return None
    if re.search(r'^find\s+(?:a\s+|the\s+)?document\s+(?:about|on|for)\b',text,re.I) and provider in ['website','wikipedia']:return None
    if re.search(r'\b(?:delete|purchase|buy|pay|email|upload|execute|install|run\s+code|bypass|captcha)\b',text,re.I):
        raise ValueError('This workflow supports public search, result inspection and confirmed file saving only.')
    if len(text)>2000:raise ValueError('Use a search instruction of at most 2,000 characters.')
    count_match=re.search(r'\b(?:top|first|best)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b',text,re.I)
    if not count_match:
        count_match=re.search(r'\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:relevant\s+)?(?:results?|datasets?|documents?|docs?|pdfs?|files?|projects?)\b',text,re.I)
    count=(WORDS.get(count_match[1].lower()) or int(count_match[1])) if count_match else default_count
    if re.search(r'\b(?:the\s+)?(?:top|first)\s+(?:result|dataset|file|document|pdf)\b',text,re.I):count=1
    if not 1<=count<=10:raise ValueError('Choose between 1 and 10 results.')
    kind='dataset' if re.search(r'\bdatasets?\b',text,re.I) else 'pdf' if re.search(r'\bpdfs?\b',text,re.I) else 'project' if re.search(r'\b(?:projects?|repositories|repos)\b',text,re.I) else 'document' if re.search(r'\b(?:documents?|docs?|reports?)\b',text,re.I) else 'any'
    download=bool(re.search(r'\bdownload\b|\bsave\b',text,re.I))
    # The command's search topic precedes its explicit browser/download follow-up.
    query=re.split(r',?\s+(?:and\s+then|and|then)\s+(?=download|save|open|give|show|return)\b',text,flags=re.I,maxsplit=1)[0]
    query=re.sub(r'^(?:please\s+)?(?:give\s+me|show\s+me|show|get|list)\s+','',query,flags=re.I)
    query=re.sub(r'^(?:find|collect|download|look\s+for|look\s+up|search(?:\s+for)?)\s+','',query,flags=re.I)
    query=re.sub(r'^(?:me\s+)?(?:the\s+)?(?:(?:top|first|best|latest)\s+)?(?:(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+)?(?:relevant\s+)?(?:search\s+)?(?:results?|datasets?|documents?|docs?|reports?|pdfs?|files?)\s*(?:(?:related\s+to|relating\s+to|about|on|for|of)\s+)?','',query,flags=re.I)
    query=re.sub(r'\b(?:thoroughly|please)\b','',query,flags=re.I)
    query=re.sub(r'\s+on\s+(?:google|bing|duckduckgo|github|kaggle|hugging\s*face)(?:\.com|\.co)?\s*$','',query,flags=re.I)
    # Strip repeated resource prefixes while preserving prepositions inside topics.
    for _ in range(3):
        stripped=re.sub(r'^(?:relevant\s+)?(?:results?|datasets?|documents?|docs?|reports?|pdfs?|files?)\s*(?:(?:related\s+to|relating\s+to|about|on|for|and)\s+)?','',query,flags=re.I)
        if stripped==query:break
        query=stripped
    query=query.strip(' .,')
    if not query or len(query)>300:raise ValueError('Specify a search topic of 1–300 characters.')
    if re.search(r'\b(?:and|then)\s+(?:do|click|sign|log|write|send)\b',query,re.I):
        raise ValueError('Use a search topic followed by an optional open/download request.')
    formats=[]
    for word,ext in [('pdf','.pdf'),('csv','.csv'),('tsv','.tsv'),('docx','.docx'),('zip','.zip'),('json','.json'),('parquet','.parquet'),('xlsx','.xlsx')]:
        if re.search(r'\b'+word+r's?\b',text,re.I):formats.append(ext)
    # Generic 'docs/documents' means the document family, not only legacy .doc.
    if re.search(r'\b(?:docs?|documents?)\b',text,re.I):
        formats.extend(EXTENSIONS['document'])
    if re.search(r'\bdatasets?\b',text,re.I) and re.search(r'\b(?:pdfs?|docs?|documents?)\b',text,re.I):
        formats.extend(EXTENSIONS['dataset'])
    if not formats:formats=EXTENSIONS[kind]
    formats=list(dict.fromkeys(formats))
    return {'workflow_type':'search_collect','original_instruction':text,'query':query,'starting_url':safe_url(start_url),
        'provider':provider,'resource_kind':kind,'result_limit':count,'count_explicit':bool(count_match),
        'inspect_pages':min(10,max(1,int(inspect_pages))),'max_mib':min(1024,max(1,int(max_mib))),
        'allow_fallback':bool(allow_fallback),'download_requested':download,
        'find_files':download or kind in ['dataset','document','pdf'],'extensions':formats,
        'parser':'deterministic search goal; original BiLSTM output is recorded separately'}
