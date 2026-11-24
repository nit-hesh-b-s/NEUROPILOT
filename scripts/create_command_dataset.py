"""Author-controlled command grammar. All generated records remain pending review."""
import random
import re
from common import ROOT, INTENTS, SEED, canonical, safe_generated, write_json

# Alternatives in a group share a linguistic construction and stay in one split.
TEMPLATES = {
'OPEN_WEBSITE': [
 ['Open {WEBSITE}.','Please open {WEBSITE}','Could you open {WEBSITE} for me?'],
 ['Go to {WEBSITE}.','Go straight to {WEBSITE}','Please go to {WEBSITE} now'],
 ['Navigate to {URL}.','Navigate directly to {URL}','Can you navigate to {URL}?'],
 ['Visit {WEBSITE}.','Visit the {WEBSITE} website','I want to visit {WEBSITE}'],
 ['Load {URL}.','Load the page at {URL}','Please load {URL}'],
 ['Take me to {WEBSITE}.','Take me over to {WEBSITE}','Can you take me to {WEBSITE}?'],
 ['Bring up {WEBSITE}.','Bring up the {WEBSITE} homepage','Please bring up {WEBSITE}'],
 ['Show me {URL}.','Show the page at {URL}','Could you show me {URL}?'],
 ['Follow {TARGET}.','Follow the link labelled {TARGET}','Please follow {TARGET}'],
 ['Open {TARGET}.','Open the link named {TARGET}','Could you open {TARGET}?'],
 ['I would like to browse {WEBSITE}.','I would like to browse the {WEBSITE} site','Let me browse {WEBSITE}'],
 ['Head to {URL}.','Head directly to {URL}','Please head to {URL}'],
 ['Start with {WEBSITE}.','Start by opening {WEBSITE}','Let us start on {WEBSITE}'],
 ['Access {URL}.','Access the website at {URL}','Please access {URL}'],
 ['Switch this page to {WEBSITE}.','Switch the current page to {WEBSITE}','Can you switch to {WEBSITE}?'],
 ['For the next page, use {URL}.','Next, visit {URL}','Use {URL} as the next page'],
 ['The site I need is {WEBSITE}; open it.','The website is {WEBSITE}; please open it','Open this website: {WEBSITE}'],
 ['My next destination is {URL}.','Navigate to my next destination: {URL}','The next page is at {URL}'],
 ['Proceed to {TARGET}.','Proceed by opening {TARGET}','Please proceed to {TARGET}'],
 ['Can we view {WEBSITE}?','I need to view {WEBSITE}','Please let me view {WEBSITE}'],
],
'SEARCH': [
 ['Search for {QUERY}.','Please search for {QUERY}','Can you search for {QUERY}?'],
 ['Look up {QUERY}.','Look up information on {QUERY}','Could you look up {QUERY}?'],
 ['Run a search for {QUERY}.','Run a web search for {QUERY}','Please run a search for {QUERY}'],
 ['Search {WEBSITE} for {QUERY}.','On {WEBSITE}, search for {QUERY}','Please search for {QUERY} on {WEBSITE}'],
 ['Find information about {QUERY}.','Find me information about {QUERY}','Please find information about {QUERY}'],
 ['I need search results for {QUERY}.','I need results about {QUERY}','Get me search results for {QUERY}'],
 ['What can you find about {QUERY}?','What can a web search find about {QUERY}?','Find web results about {QUERY}'],
 ['Use the search box to find {QUERY}.','Use this search field for {QUERY}','Enter {QUERY} in the search box'],
 ['Query the web for {QUERY}.','Query {WEBSITE} for {QUERY}','Please query the web about {QUERY}'],
 ['Fetch search results on {QUERY}.','Fetch results for a search on {QUERY}','Please fetch search results for {QUERY}'],
 ['Try searching for {QUERY}.','Try a search about {QUERY}','Try {QUERY} as a search'],
 ['Locate web pages about {QUERY}.','Locate pages discussing {QUERY}','Please locate web results on {QUERY}'],
 ['Show results for {QUERY}.','Show me search results about {QUERY}','Could you show web results for {QUERY}?'],
 ['Explore {QUERY} with a web search.','Explore search results on {QUERY}','Do a web search exploring {QUERY}'],
 ['Use {WEBSITE} to look for {QUERY}.','Use {WEBSITE} for a search on {QUERY}','Look for {QUERY} using {WEBSITE}'],
 ['The search topic is {QUERY}.','Set the search topic to {QUERY}','Search this topic: {QUERY}'],
 ['Find sites covering {QUERY}.','Find websites covering {QUERY}','Please find pages covering {QUERY}'],
 ['Search online about {QUERY}.','Search the internet about {QUERY}','Please search online for {QUERY}'],
 ['I want to look for {QUERY} on the web.','I want a web search for {QUERY}','Help me look for {QUERY} online'],
 ['Check the web for {QUERY}.','Check online search results for {QUERY}','Please check web results about {QUERY}'],
],
'FIND_DOCUMENT': [
 ['Find documents about {QUERY}.','Find documents related to {QUERY}','Please find documents on {QUERY}'],
 ['Find the PDF titled {FILE_NAME}.','Find a PDF named {FILE_NAME}','Please find the PDF {FILE_NAME}'],
 ['Locate the document {FILE_NAME}.','Locate a document titled {FILE_NAME}','Please locate {FILE_NAME}'],
 ['Look for papers on {QUERY}.','Look for research papers about {QUERY}','Please look for papers discussing {QUERY}'],
 ['Search for a report called {FILE_NAME}.','Search for the report {FILE_NAME}','Find the report named {FILE_NAME}'],
 ['Retrieve document results about {QUERY}.','Retrieve a list of documents on {QUERY}','Get document results for {QUERY}'],
 ['Show PDFs related to {QUERY}.','Show me PDF documents on {QUERY}','Could you show PDFs about {QUERY}?'],
 ['Find {FILE_NAME} on {WEBSITE}.','On {WEBSITE}, find {FILE_NAME}','Please locate {FILE_NAME} on {WEBSITE}'],
 ['I need a paper about {QUERY}.','I need documents discussing {QUERY}','Find me a paper covering {QUERY}'],
 ['Is there a document named {FILE_NAME}?','Can you find a document named {FILE_NAME}?','Look for the document named {FILE_NAME}'],
 ['Look up the paper titled {FILE_NAME}.','Look up a paper called {FILE_NAME}','Please look up the paper {FILE_NAME}'],
 ['Find a downloadable report on {QUERY}.','Find a report about {QUERY} that can be downloaded','Locate a downloadable document on {QUERY}'],
 ['Locate PDFs about {QUERY}.','Locate PDF files on {QUERY}','Please locate PDFs related to {QUERY}'],
 ['Check {WEBSITE} for documents about {QUERY}.','Check for papers on {QUERY} at {WEBSITE}','Find documents on {QUERY} using {WEBSITE}'],
 ['Bring up document matches for {FILE_NAME}.','Bring up documents titled {FILE_NAME}','Show document matches for {FILE_NAME}'],
 ['The document title is {FILE_NAME}; find it.','Find this document title: {FILE_NAME}','I want the document with title {FILE_NAME}'],
 ['Help me locate a report about {QUERY}.','Help me find documents covering {QUERY}','Help me look for a paper on {QUERY}'],
 ['Find a manual for {QUERY}.','Find documentation about {QUERY}','Please find a manual covering {QUERY}'],
 ['List papers related to {QUERY}.','List document results about {QUERY}','Please list PDFs on {QUERY}'],
 ['Find files matching {FILE_NAME}.','Find the file named {FILE_NAME}','Locate a file called {FILE_NAME}'],
],
'DOWNLOAD_FILE': [
 ['Download {TARGET}.','Please download {TARGET}','Could you download {TARGET}?'],
 ['Save {TARGET} in {DESTINATION}.','Save {TARGET} to {DESTINATION}','Please save {TARGET} into {DESTINATION}'],
 ['Download {FILE_NAME}.','Please download the file {FILE_NAME}','Could you download {FILE_NAME}?'],
 ['Save {FILE_NAME} to {DESTINATION}.','Save the file {FILE_NAME} in {DESTINATION}','Please save {FILE_NAME} into {DESTINATION}'],
 ['Get a local copy of {TARGET}.','Get me a local copy of {TARGET}','Please get a local copy of {TARGET}'],
 ['Download the file from {URL}.','Download from {URL}','Please download the document at {URL}'],
 ['Store a copy of {TARGET} in {DESTINATION}.','Store {TARGET} locally in {DESTINATION}','Please store a downloaded copy of {TARGET} in {DESTINATION}'],
 ['Fetch the file {FILE_NAME}.','Fetch a copy of {FILE_NAME}','Please fetch the document {FILE_NAME}'],
 ['Use the download control for {TARGET}.','Use the download button for {TARGET}','Click download for {TARGET}'],
 ['Download {FILE_NAME} into {DESTINATION}.','Download {FILE_NAME} to the folder {DESTINATION}','Please download {FILE_NAME} into folder {DESTINATION}'],
 ['Keep an offline copy of {TARGET}.','Keep {TARGET} as an offline download','Please keep a downloaded copy of {TARGET}'],
 ['I need {FILE_NAME} downloaded.','I need a download of {FILE_NAME}','Please get {FILE_NAME} downloaded'],
 ['Download a copy of {TARGET}.','Download an offline copy of {TARGET}','Could you download a local copy of {TARGET}?'],
 ['Save the document from {URL}.','Save a local document copy from {URL}','Please save the file from {URL}'],
 ['Put a downloaded copy of {TARGET} in {DESTINATION}.','Put {TARGET} in {DESTINATION} by downloading it','Download {TARGET} and put it in {DESTINATION}'],
 ['Retrieve {FILE_NAME} as a download.','Retrieve a downloadable copy of {FILE_NAME}','Please retrieve {FILE_NAME} for offline use'],
 ['Download {TARGET} for reading offline.','Download {TARGET} for offline reading','Please download {TARGET} so I can read it offline'],
 ['The file to download is {FILE_NAME}.','Download this file: {FILE_NAME}','The download I need is {FILE_NAME}'],
 ['Send the download of {FILE_NAME} to {DESTINATION}.','Place the download of {FILE_NAME} in {DESTINATION}','Direct the {FILE_NAME} download to {DESTINATION}'],
 ['Obtain a local download of {TARGET}.','Obtain {TARGET} as a file download','Please obtain a downloaded copy of {TARGET}'],
],
'NAVIGATE_BACK': [
 ['Go back.','Please go back','Could you go back?'],
 ['Return to the previous page.','Please return to the previous page','Can you return to the previous page?'],
 ['Take me back one page.','Take me back to the last page','Please take me back one page'],
 ['Navigate back.','Navigate back to the preceding page','Please navigate back'],
 ['Use the browser back button.','Use the back button','Please use the browser back control'],
 ['Back to the page before this.','Go back to the page before this one','Please return to the page before this'],
 ['I want to return to the last page.','I want the previous page again','Please show the previous page again'],
 ['Revisit the preceding page.','Revisit the page immediately before this','Please revisit the previous page'],
 ['Move back in browser history.','Move back one entry in the browser history','Please move one page back'],
 ['Leave this page using Back.','Leave this page and go back','Please leave this page by going back'],
 ['Show the last page I visited.','Show me the page just before this','Please show the page I just left'],
 ['Step back to the previous page.','Step backward one page','Please step back in browser history'],
 ['Bring back the preceding page.','Bring the last page back','Please bring back the previous page'],
 ['Go to the previous history entry.','Go to the last browser history entry','Please go back in the history'],
 ['Return one step in the browser.','Return one page in this browser','Please return one page'],
 ['Can we get back to the last page?','Can we go back one page?','Let us get back to the preceding page'],
 ['The previous page, please.','I need the previous browser page','Please open the previous page from history'],
 ['Reverse the last page navigation.','Reverse the most recent page navigation','Please reverse the last navigation by going back'],
 ['Back up one page.','Back up to the preceding browser page','Please back up a page'],
 ['Restore the page I came from.','Restore the immediately preceding page','Please restore the page before this one'],
],
'SCROLL': [
 ['Scroll {DIRECTION} {AMOUNT}.','Please scroll {DIRECTION} {AMOUNT}','Could you scroll {DIRECTION} {AMOUNT}?'],
 ['Move the page {DIRECTION} by {AMOUNT}.','Move this page {DIRECTION} {AMOUNT}','Please move the page {DIRECTION} by {AMOUNT}'],
 ['Scroll to the {DIRECTION}.','Please scroll to the {DIRECTION}','Can you scroll to the {DIRECTION}?'],
 ['Go {DIRECTION} by {AMOUNT} on this page.','Go {AMOUNT} {DIRECTION} on the page','Please go {DIRECTION} {AMOUNT} by scrolling'],
 ['Shift the viewport {DIRECTION} {AMOUNT}.','Shift this viewport {DIRECTION} by {AMOUNT}','Please shift the viewport {DIRECTION} {AMOUNT}'],
 ['Scroll this page {DIRECTION}.','Scroll the current page {DIRECTION}','Please scroll this page {DIRECTION}'],
 ['Pan {DIRECTION} by {AMOUNT}.','Pan the page {DIRECTION} {AMOUNT}','Please pan {DIRECTION} by {AMOUNT}'],
 ['I need to scroll {DIRECTION} {AMOUNT}.','I need this page scrolled {DIRECTION} {AMOUNT}','Please scroll {AMOUNT} {DIRECTION}'],
 ['Move toward the {DIRECTION} of the page.','Move to the {DIRECTION} by scrolling','Please move toward the {DIRECTION}'],
 ['Page {DIRECTION} {AMOUNT}.','Please page {DIRECTION} by {AMOUNT}','Can you page {DIRECTION} {AMOUNT}?'],
 ['Scroll {AMOUNT} toward the {DIRECTION}.','Scroll by {AMOUNT} toward the {DIRECTION}','Please scroll {AMOUNT} toward the {DIRECTION}'],
 ['Let me see farther {DIRECTION} the page.','Show more content {DIRECTION} the page','Please reveal content farther {DIRECTION} the page'],
 ['Bring the {DIRECTION} of this page into view.','Bring the page {DIRECTION} into view','Please bring the {DIRECTION} into view by scrolling'],
 ['Nudge the page {DIRECTION} {AMOUNT}.','Nudge this page {DIRECTION} by {AMOUNT}','Please nudge {DIRECTION} {AMOUNT}'],
 ['Continue scrolling {DIRECTION}.','Continue to scroll {DIRECTION}','Please keep scrolling {DIRECTION}'],
 ['Jump to the {DIRECTION} of the page.','Jump to the page {DIRECTION}','Please jump to the {DIRECTION}'],
 ['Scroll a distance of {AMOUNT} {DIRECTION}.','Scroll {DIRECTION} a distance of {AMOUNT}','Please scroll {DIRECTION} for {AMOUNT}'],
 ['Adjust the page position {DIRECTION} by {AMOUNT}.','Adjust this page {DIRECTION} {AMOUNT}','Please adjust the page position {DIRECTION} {AMOUNT}'],
 ['Take the viewport to the {DIRECTION}.','Take this view to the {DIRECTION} of the page','Please take the viewport to the {DIRECTION}'],
 ['Sweep {DIRECTION} through {AMOUNT} of the page.','Sweep the page {DIRECTION} {AMOUNT}','Please sweep {DIRECTION} by {AMOUNT}'],
],
'OUT_OF_SCOPE': [
 ['Write a poem about {TOPIC}.','Compose a poem about {TOPIC}','Please write me a poem on {TOPIC}'],
 ['Translate {TOPIC} into French.','Translate this phrase: {TOPIC}','Please translate {TOPIC}'],
 ['Buy {TOPIC} using my card.','Purchase {TOPIC} for me','Please pay for {TOPIC}'],
 ['Delete {TOPIC} from my computer.','Erase my {TOPIC} folder','Please remove {TOPIC} from my disk'],
 ['Email {TOPIC} to my professor.','Send an email about {TOPIC}','Please mail {TOPIC} to my class'],
 ['Log into {TOPIC} with my password.','Sign in to my {TOPIC} account','Please log in to {TOPIC} for me'],
 ['Solve my homework about {TOPIC}.','Calculate my assignment on {TOPIC}','Please solve this problem on {TOPIC}'],
 ['Summarize {TOPIC}.','Explain {TOPIC} to me','Please summarize this text about {TOPIC}'],
 ['Install {TOPIC} on my machine.','Run an installer for {TOPIC}','Please install {TOPIC}'],
 ['Play {TOPIC} on the speakers.','Start playing {TOPIC}','Please play some {TOPIC}'],
 ['Book and pay for {TOPIC}.','Complete a paid booking for {TOPIC}','Please purchase a reservation for {TOPIC}'],
 ['Submit the {TOPIC} form.','Send the completed {TOPIC} application','Please submit my {TOPIC} application'],
 ['Change my {TOPIC} password.','Reset the password for {TOPIC}','Please update my {TOPIC} password'],
 ['Post about {TOPIC} on social media.','Publish a post on {TOPIC}','Please share {TOPIC} with my followers'],
 ['Run shell commands for {TOPIC}.','Execute a system command about {TOPIC}','Please run code for {TOPIC}'],
 ['Do something with {TOPIC}.','Handle {TOPIC} somehow','Please take care of {TOPIC}'],
 ['Fix it.','Do the thing','Make that work'],
 ['Turn off the computer.','Restart my laptop','Please shut down Windows'],
 ['Create a new file called {TOPIC}.','Write a document about {TOPIC}','Please create a spreadsheet for {TOPIC}'],
 ['Drag {TOPIC} onto the desktop.','Upload my {TOPIC} file','Please attach {TOPIC} to this form'],
]}

VALUES = {
'WEBSITE':['GitHub','Wikipedia','arxiv.org','Python documentation','Open Library','Project Gutenberg','NASA','MDN Web Docs','DuckDuckGo','Stack Overflow','Semantic Scholar','RVCE'],
'URL':['https://github.com','https://arxiv.org/list/cs.AI/recent','https://docs.python.org/3/','https://www.wikipedia.org/','https://example.org/resources','https://www.gutenberg.org/','https://www.nasa.gov/','http://localhost:8000/catalog'],
'QUERY':['artificial neural network research papers','CNN architecture','recurrent network memory','accessible browser controls','Indian monsoon patterns','solar energy storage','graph algorithms','history of computing','biodiversity in Karnataka','public domain literature','climate change datasets','machine learning evaluation','Python file handling','neural netwrok optimisation','safe web automation','computer vision benchmarks','train timetable design','attention mechanisms','robotics navigation','statistical inference'],
'FILE_NAME':['Deep Learning','neural-networks.pdf','annual-report-2025.pdf','Browser Accessibility Guide','CNN Architecture Review','research_notes.txt','Python Tutorial','Data Ethics Handbook','Computer Vision Survey','Neural Sequence Models','Dataset Card','Graph Algorithms Manual'],
'TARGET':['the selected research paper','the first relevant search result','the highlighted document','the current PDF','the link labelled Documentation','the second result','the selected report','the visible README link','the paper in the first row','the current document','the article marked Overview','the file beside the download icon'],
'DESTINATION':['my Research folder','Downloads','C:\\Research','my Documents folder','the Papers folder','C:\\Users\\Student\\Documents','the Project Notes folder','my Reading folder'],
'DIRECTION':['up','down','left','right'],
'AMOUNT':['500 pixels','250 px','two pages','one screen','100 pixels','3 pages','750 pixels','one page'],
'TOPIC':['neural networks','my photographs','a holiday trip','the meeting notes','classical music','the project archive','a new phone','my resume','browser automation','the final report','my bank account','a conference ticket']}

def fill(template, values):
    slots=[]; pieces=[]; position=0
    for match in re.finditer(r'\{([A-Z_]+)\}',template):
        pieces.append(template[position:match.start()]); start=sum(map(len,pieces))
        key=match.group(1); value=values[key]; pieces.append(value)
        if key != 'TOPIC': slots.append({'type':key,'start':start,'end':start+len(value),'text':value})
        position=match.end()
    pieces.append(template[position:]); return ''.join(pieces),slots

def build():
    rng=random.Random(SEED); records=[]; seen=set()
    for intent,groups in TEMPLATES.items():
        for group_index,templates in enumerate(groups):
            # 20 groups/intent, 8 variants each => 1,120 examples; each group held intact.
            for index in range(8):
                template=templates[index % len(templates)]
                values={k:rng.choice(v) for k,v in VALUES.items()}
                if intent=='SCROLL':
                    if group_index in [2,8,12,15,18]: values['DIRECTION']=rng.choice(['top','bottom'])
                    elif group_index in [11]: values['DIRECTION']=rng.choice(['up','down'])
                text,slots=fill(template,values)
                if index==5: text=text.upper(); slots=[{**s,'text':text[s['start']:s['end']]} for s in slots]
                if index==6: text=text[0].lower()+text[1:]; slots=[{**s,'text':text[s['start']:s['end']]} for s in slots]
                if index==7:
                    # Deliberate command-word typo, with exact offsets recomputed.
                    template=template.replace('Please','Plase').replace('please','plase').replace('Scroll','Scrol').replace('Search','Serch')
                    text,slots=fill(template,values)
                # Short back/unsupported commands have few lexical options; use independently
                # scoped politeness/adverb changes without declaring these new groups.
                prefix=['','Please, ','Now, ','For me, ','Kindly, ','When ready, ','Next, ','If possible, '][index]
                if canonical(text) in seen:
                    text=prefix+text; slots=[{**s,'start':s['start']+len(prefix),'end':s['end']+len(prefix)} for s in slots]
                if canonical(text) in seen: continue
                seen.add(canonical(text))
                records.append({'id':f'np_{len(records)+1:05d}','text':text,'intent':intent,'slots':slots,
                    'source':'template_generated','authorship':'AI-authored controlled template',
                    'template_id':f'{intent.lower()}_{group_index:02d}_{index%3}',
                    'group_id':f'{intent.lower()}_{group_index:02d}',
                    'review_status':'pending_review','split':None,'seed':SEED})
    safe_generated(ROOT/'data/raw/custom_commands/commands.jsonl',records)
    write_json(ROOT/'data/raw/custom_commands/template_catalog.json',TEMPLATES)
    print(f'Created {len(records)} unreviewed commands from {sum(map(len,TEMPLATES.values()))} template groups.')
    return records

if __name__=='__main__': build()
