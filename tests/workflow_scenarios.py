"""The user's exact requested workflows, reused by regression and Chrome checks."""
SCENARIOS={
'arxiv':('https://arxiv.org','Find two recent papers about transformer architectures, open their abstract pages, and download the available PDFs after asking for my approval.'),
'huggingface':('https://huggingface.co/datasets','Search for sentiment-analysis datasets, find one public dataset with a CSV or Parquet file, and prepare that file for download approval.'),
'github':('https://github.com','Find three public repositories implementing LSTM text classification, list their README links, and identify any PDF documentation files.'),
'kaggle':('https://www.kaggle.com/datasets','Find two public image-classification datasets, compare their file formats and sizes, and prepare one supported dataset archive for approval.'),
'wikipedia':('https://en.wikipedia.org','Search for convolutional neural networks, open the article, scroll down, and navigate back to the previous page.')}
