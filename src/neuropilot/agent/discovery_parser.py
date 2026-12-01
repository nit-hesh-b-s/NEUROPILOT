"""Bounded topic/action parsing; learned labels remain separate and unchanged."""
import re
from urllib.parse import urlparse
from .planner import safe_url
WORDS={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10}
PROVIDERS={'google.com':'google','bing.com':'bing','duckduckgo.com':'duckduckgo','github.com':'github','kaggle.com':'kaggle','huggingface.co':'huggingface','en.wikipedia.org':'wikipedia'}
EXTENSIONS={'pdf':['.pdf'],'dataset':['.csv','.tsv','.json','.jsonl','.parquet','.zip','.gz'],'document':['.pdf','.doc','.docx','.txt','.md','.rtf','.odt','.xlsx','.xls','.pptx','.zip'],'project':['.zip','.md','.txt','.json'],'any':['.pdf','.doc','.docx','.txt','.md','.rtf','.odt','.xlsx','.xls','.pptx','.csv','.tsv','.json','.jsonl','.parquet','.zip','.gz']}
NUMBER=r'\d+|one|two|three|four|five|six|seven|eight|nine|ten'
RESOURCE=r'repositories|repos|projects?|results?|datasets?|documents?|docs?|reports?|pdfs?|files?|articles?|tutorials?|manuals?|guides?|spreadsheets?|presentations?'
ACTION=r'find|list|identify|compare|prepare|open|download|save|give|show|return'

def provider_for(url):
    host=(urlparse(url).hostname or '').lower().removeprefix('www.')
    return PROVIDERS.get(host,'website')

def _count(match,default):
    if not match:return default
    value=match[1].casefold()
    return WORDS[value] if value in WORDS else int(value)

def parse_discovery(command,start_url,default_count=5,inspect_pages=8,max_mib=50,allow_fallback=True):
    original=command.strip()
    text=re.sub(r'^(?:(?:can|could|would) you\s+)?(?:please\s+)?','',original,flags=re.I)
    provider=provider_for(start_url)
    from .browser_sequence import browser_sequence
    if browser_sequence(text,start_url):return None
    if not text or re.fullmatch(r'download\s+(?:(?:the|this|current|selected)\s+)?pdf\.?',text,re.I):return None
    verb=r'give\s+me|show\s+me|show|get|list|look\s+for|look\s+up|find|search|collect|download'
    if not re.match(r'^(?:please\s+)?(?:'+verb+r')\b',text,re.I):return None
    public_site=(urlparse(start_url).hostname or '').lower() not in ['localhost','127.0.0.1','::1','arxiv.org','export.arxiv.org']
    if not re.search(r'\b(?:'+RESOURCE+r'|csv|zip|docx)\b',text,re.I) and not (re.match(r'^(?:search(?:\s+for)?|look\s+(?:up|for))\s+',text,re.I) and public_site):return None
    if re.search(r'\b(?:papers?|abstracts?)\b',text,re.I) and provider=='website':return None
    if re.search(r'^find\s+(?:a\s+|the\s+)?document\s+(?:about|on|for)\b',text,re.I) and provider in ['website','wikipedia']:return None
    if re.search(r'\b(?:delete|purchase|buy|pay|email|upload|execute|install|run\s+code|bypass|captcha)\b',text,re.I):raise ValueError('Only public search, inspection and confirmed file saving are supported.')
    if len(text)>2000:raise ValueError('Use a search instruction of at most 2,000 characters.')
    split=r',\s*(?:and\s+)?(?=(?:'+ACTION+r')\b)|\s+(?:and\s+then|and|then)\s+(?=(?:'+ACTION+r')\b)'
    clauses=re.split(split,text,flags=re.I);head=clauses[0];tail=' '.join(clauses[1:])
    query=re.sub(r'^(?:please\s+)?(?:give\s+me|show\s+me|show|get|list|find|collect|download|look\s+for|look\s+up|search(?:\s+for)?)\s+','',head,flags=re.I)
    leading=re.match(r'^(?:the\s+)?(?:(?:top|first|best|latest)\s+)?('+NUMBER+r')\b',query,re.I)
    secondary=re.search(r'\bfind\s+('+NUMBER+r')\s+(?:public\s+)?(?:'+RESOURCE+r')\b',tail,re.I)
    count_match=leading or secondary;count=_count(count_match,default_count)
    file_count=re.search(r'\b(?:prepare|download|save)\s+('+NUMBER+r')\s+(?:(?:public|supported|relevant)\s+)*(?:dataset\s+)?(?:files?|archives?|datasets?|pdfs?)\b',tail,re.I)
    top=bool(re.search(r'\b(?:top|first)\s+(?:result|dataset|file|document|pdf)\b',tail,re.I))
    if not count_match and top:count=1
    file_limit=_count(file_count,1 if top or secondary else None)
    if not 1<=count<=10 or file_limit is not None and not 1<=file_limit<=10:raise ValueError('Choose between 1 and 10 results/files.')
    kind='project' if re.search(r'\b(?:projects?|repositories|repos)\b',head,re.I) else 'dataset' if re.search(r'\bdatasets?\b',head,re.I) else 'pdf' if re.search(r'\bpdfs?\b',head,re.I) else 'document' if re.search(r'\b(?:documents?|docs?|reports?|manuals?|guides?|spreadsheets?|presentations?)\b',head,re.I) else 'any'
    prefix=r'^(?:me\s+)?(?:the\s+)?(?:(?:top|first|best|latest)\s+)?(?:(?:'+NUMBER+r')\s+)?(?:(?:public|relevant|open-source)\s+)*(?:search\s+)?'
    query=re.sub(prefix,'',query,flags=re.I)
    for _ in range(3):
        stripped=re.sub(r'^(?:'+RESOURCE+r')\s*(?:(?:related\s+to|relating\s+to|about|on|for|of|implementing|and)\s+)?','',query,flags=re.I)
        if stripped==query:break
        query=stripped
    query=re.sub(r'\s+(?:datasets?|documents?|docs?|reports?|articles?|tutorials?|manuals?|guides?|spreadsheets?|presentations?)\s*$','',query,flags=re.I)
    query=re.sub(r'\b(?:thoroughly|please)\b','',query,flags=re.I)
    query=re.sub(r'\s+on\s+(?:google|bing|duckduckgo|github|kaggle|hugging\s*face)(?:\.com|\.co)?\s*$','',query,flags=re.I).strip(' .,')
    if not query or len(query)>300:raise ValueError('Specify a search topic of 1-300 characters.')
    if re.search(r'\b(?:and|then)\s+(?:do|click|sign|log|write|send)\b',query,re.I):raise ValueError('Unsupported follow-up operation.')
    formats=[]
    for word,ext in [('pdf','.pdf'),('csv','.csv'),('tsv','.tsv'),('docx','.docx'),('zip','.zip'),('json','.json'),('parquet','.parquet'),('xlsx','.xlsx'),('xls','.xls'),('pptx','.pptx'),('txt','.txt'),('markdown','.md'),('jsonl','.jsonl'),('rtf','.rtf'),('odt','.odt')]:
        if re.search(r'\b'+word+r's?\b',text,re.I):formats.append(ext)
    if re.search(r'\bDOC\b',text) or re.search(r'\bdoc\s+files?\b',text,re.I):formats.append('.doc')
    if not formats and re.search(r'\b(?:docs?|documents?)\b',text,re.I):formats.extend(EXTENSIONS['document'])
    if re.search(r'\bdatasets?\b',text,re.I) and re.search(r'\b(?:pdfs?|docs?|documents?)\b',text,re.I):formats.extend(EXTENSIONS['dataset'])
    if re.search(r'\barchives?\b',tail,re.I):formats.append('.zip')
    if not formats and re.search(r'\bspreadsheets?\b',head,re.I):formats=['.xlsx','.xls','.csv','.tsv']
    if not formats and re.search(r'\bpresentations?\b',head,re.I):formats=['.pptx','.pdf']
    if not formats:formats=EXTENSIONS[kind]
    download=bool(re.search(r'\bdownload\b|\bsave\b|\bprepare\b.*\bapproval\b',text,re.I))
    readme=bool(re.search(r'\breadme\b',tail,re.I))
    return {'workflow_type':'search_collect','original_instruction':original,'query':query,'starting_url':safe_url(start_url),
        'provider':provider,'resource_kind':kind,'result_limit':count,'count_explicit':bool(count_match),
        'inspect_pages':min(10,max(1,int(inspect_pages))),'max_mib':min(1024,max(1,int(max_mib))),
        'allow_fallback':bool(allow_fallback),'download_requested':download,
        'find_files':download or kind in ['dataset','document','pdf'] or readme or bool(re.search(r'\bidentify\b',tail,re.I)),
        'extensions':list(dict.fromkeys(formats)),'public_only':bool(re.search(r'\bpublic\b',text,re.I)),
        'include_readme':readme,'compare_files':bool(re.search(r'\bcompare\b',tail,re.I)),'file_limit':file_limit,
        'parser':'deterministic search goal; original BiLSTM output is recorded separately'}
