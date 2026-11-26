"""In-app instructions describe executable grammar and real limits."""
EXAMPLES=[
('Research papers','https://arxiv.org','Find two recent papers about transformer architectures, open their abstract pages, and download the available PDFs after asking for my approval.'),
('Public datasets','https://huggingface.co/datasets','Search for sentiment-analysis datasets, find one public dataset with a CSV or Parquet file, and prepare that file for download approval.'),
('Code and documentation','https://github.com','Find three public repositories implementing LSTM text classification, list their README links, and identify any PDF documentation files.'),
('Dataset comparison','https://www.kaggle.com/datasets','Find two public image-classification datasets, compare their file formats and sizes, and prepare one supported dataset archive for approval.'),
('Article navigation','https://en.wikipedia.org','Search for convolutional neural networks, open the article, scroll down, and navigate back to the previous page.'),
('Software projects','https://github.com','Could you find three public repositories implementing speech recognition, list their README links, and identify any PDF documentation files.'),
('Tabular data','https://huggingface.co/datasets','Find two public datasets about weather forecasting and prepare one CSV file for download approval.'),
('Public reports','https://www.bing.com','Find three PDF reports about renewable energy and prepare one PDF for download approval.'),
('Spreadsheets','https://www.google.com','Find two spreadsheets about population statistics and prepare one file for download approval.'),
('Presentations','https://www.bing.com','Find two presentations about neural networks and prepare one file for download approval.'),
('Python documentation','https://docs.python.org/3/','Search for asyncio tutorials'),
('Web documentation','https://developer.mozilla.org/','Look up articles about CSS grid'),
('Public health information','https://www.who.int/','Find two PDF reports about air pollution and prepare one PDF for download approval.'),
('Education','https://www.unesco.org/','Find two documents about digital education and prepare one PDF for download approval.'),
('Public packages','https://pypi.org/','Search for data visualization'),
('Short browser sequence','https://en.wikipedia.org','Look up gradient descent, open the first result, scroll down 500 pixels, and go back.'),
]
RULES=[
'Set Starting page URL to the source you want. Use a public HTTP(S) page; the app uses an isolated automation browser, not your signed-in tabs.',
'Use one topic per instruction. Start with Find, Search for, Look up, Show me, or Give me. Please and Can/Could/Would you are accepted for public search.',
'For papers use: Find TWO recent papers about TOPIC, open their abstract pages, and download the available PDFs after asking for my approval. Papers use arXiv, regardless of the starting URL.',
'Paper count: 1-5. Public search results: 1-10. Page inspection: 1-10. These are bounded searches, not exhaustive crawling. Best/top means topic-match ranking, not independently assessed quality.',
'Recent papers use the visible Recent window (months), anchored at preview. For a specific date use published in 2025 or since 2025-01-01.',
'For files say: prepare one CSV or Parquet file for download approval. For repositories say: list their README links and identify any PDF documentation files. For Kaggle say: compare their file formats and sizes.',
'Navigation sequence: Search for TOPIC, open the first result, optionally scroll down/up 1-5000 pixels, optionally go back. Use separate commands for unrelated tasks.',
'Click Preview prediction and plan, check the topic/source/steps, then Run. Changing the instruction or settings requires another preview. Typed and edited voice instructions use the same routing.',
'Downloads require confirmation for each exact URL and destination. No approval is implied by typing download. Files stay in the approved project folder and are validated; archives are never extracted or executed.',
'Default file limit is 50 MiB; adjust it in Search and download settings before preview. Supported types: PDF, CSV, TSV, JSON, JSONL, Parquet, ZIP, GZ, DOC, DOCX, TXT, MD, RTF, ODT, XLSX, XLS, PPTX.',
'GitHub, Hugging Face and Kaggle use public metadata adapters. Other sites use their search/links; optional Bing/DuckDuckGo fallback stays scoped to the starting domain and is disclosed.',
'Examples describe supported instruction forms. Live availability is not guaranteed: DNS failures, rate limits, CAPTCHA, login, gated datasets, missing files and server errors are reported honestly. Partial results and exports remain visible.',
'The app does not automate purchases, account changes, uploads, messaging, arbitrary desktop apps or arbitrary code. Ask for a supported public search or browser action instead.',
]
def render_instruction_guide():
    import streamlit as st
    with st.popover('Instruction guide and examples'):
        st.markdown('**How to give an instruction**')
        with st.container(height=420):
            rules,examples=st.tabs(['Rules','Examples'])
            with rules:
                for number,rule in enumerate(RULES,1):
                    st.write(str(number)+'. '+rule)
            with examples:
                st.caption('The original five workflows are listed first. Examples describe supported forms; live access can vary.')
                label=st.selectbox('Choose an application',[x[0] for x in EXAMPLES],key='instruction_guide_example')
                _,url,command=next(x for x in EXAMPLES if x[0]==label)
                st.markdown('**Starting URL**')
                st.write(url)
                st.markdown('**Instruction**')
                st.write(command)
                st.caption('Copy this URL into Starting page URL and this instruction into Instruction. Change only the topic and supported options.')
        st.download_button('Download instruction guide',guide_text(),file_name='NeuroPilot-instruction-guide.txt',mime='text/plain',key='instruction_guide_download')
def guide_text():
    return 'NEUROPILOT INSTRUCTION GUIDE\n\n'+'\n\n'.join(str(i)+'. '+r for i,r in enumerate(RULES,1))+'\n\nEXAMPLES\n\n'+'\n\n'.join(a+'\n'+u+'\n'+c for a,u,c in EXAMPLES)
