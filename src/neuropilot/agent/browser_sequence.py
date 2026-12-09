"""Explicit bounded browser sequences, separate from raw neural predictions."""
import re,uuid

def browser_sequence(command,current_url):
    text=re.sub(r'^\s*(?:(?:can|could|would) you\s+)?(?:please\s+)?','',command,flags=re.I).strip()
    section=re.fullmatch(r'open (https?://[^\s,<>"\']+),?\s+(?:then\s+)?navigate to the section about ([A-Za-z0-9 _-]{1,100}) and return the final URL\.?',text,re.I)
    if section:
        return {'id':uuid.uuid4().hex[:12],'command':command,'intent':'OPEN_WEBSITE','workflow':'browser_sequence','routing':'deterministic_browser_sequence',
                'steps':[{'action':'navigate','url':section[1]},{'action':'open_result','target':section[2].strip()}]}
    continuation=re.fullmatch(r'(?:go|navigate) back(?: to the previous page)? and search for (.+?)\.?',text,re.I)
    if continuation:
        query=continuation[1].strip()
        if not current_url or not query or len(query)>300:raise ValueError('A current page and bounded search topic are required')
        return {'id':uuid.uuid4().hex[:12],'command':command,'intent':'SEARCH','workflow':'browser_sequence','routing':'deterministic_browser_sequence','steps':[{'action':'back'},{'action':'search','query':query}]}
    parts=re.split(r',\s*(?:and\s+)?|\s+(?:and\s+then|then|and)\s+(?=open\b|scroll\b|navigate\b|go\b)',text,flags=re.I)
    if len(parts)<2:return None
    # Preserve the pre-existing arXiv search/open/PDF approval workflow.
    if re.fullmatch(r'download\s+(?:the\s+)?pdf\.?',parts[-1],re.I):return None
    search=re.fullmatch(r'(?:search(?:\s+for)?|look\s+(?:up|for))\s+(.+?)',parts[0],re.I)
    if not search:return None
    opening=re.fullmatch(r'open\s+(?:the\s+)?(?:article|(?:a )?relevant abstract|(?:top|first)(?:\s+relevant)?(?:\s+search)?\s+result)\.?',parts[1],re.I)
    if not opening:return None
    topic=search[1].strip()
    if not current_url or current_url=='about:blank':raise ValueError('Choose a starting website')
    if not topic or len(topic)>300:raise ValueError('Specify one search topic of at most 300 characters')
    steps=[{'action':'search','query':topic},{'action':'open_result','target':'top result'}]
    scrolled=back=False
    for part in parts[2:]:
        scroll=re.fullmatch(r'scroll\s+(up|down)(?:\s+(\d+)\s+pixels?)?\.?',part,re.I)
        previous=re.fullmatch(r'(?:navigate|go)\s+back(?:\s+to\s+the\s+previous\s+page)?\.?',part,re.I)
        if scroll and not scrolled and not back:
            amount=int(scroll[2] or 650)
            if not 1<=amount<=5000:raise ValueError('Choose a scroll distance of 1–5,000 pixels')
            steps.append({'action':'scroll','direction':scroll[1].lower(),'amount':amount});scrolled=True
        elif previous and not back:
            steps.append({'action':'back'});back=True
        else:raise ValueError('Use: Search for TOPIC, open the first result, optionally scroll down 650 pixels, and go back. Other actions need a separate plan.')
    return {'id':uuid.uuid4().hex[:12],'command':command,'intent':'SEARCH','workflow':'browser_sequence',
        'routing':'deterministic_browser_sequence','steps':steps}
