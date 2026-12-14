# FinSentix

FinSentix is a local desktop application for contextual analysis of financial
news. It follows the project document's workflow: users submit financial text
or a news dataset, and the application reports Positive/Neutral/Negative
sentiment, extracted numeric values, organization-name candidates, and
financial terms.

## Run

Requires Python 3.10 or later. Tkinter and SQLite are included with standard
Python distributions.

On Windows, double-click `run.bat` to start the app. It uses the project
virtual environment when available, otherwise it tries the Python launcher
or `python` on your PATH.

```powershell
.\.venv\Scripts\python.exe app.py
```

The first account registered on a fresh installation becomes the local
administrator. All later accounts are active immediately and can sign in
without administrator approval. Accounts and analysis data are stored locally
in `%LOCALAPPDATA%\FinSentix\finsentix.sqlite3`.

## Dataset format

Import a CSV or delimited text file with a header row. The text column may be
named `news`, `text`, `content`, `financial_news`, or `headline`. An optional
sentiment column may be named `sentiments`, `sentiment`, `label`, or `labels`.
Comma, tab, semicolon, and `@` delimiters are supported. Results can be
exported as CSV.

An import-ready financial sentiment dataset is included at
[`dataset/financial_news_sentiment.csv`](./dataset/financial_news_sentiment.csv).
It contains 11,931 labeled finance-related posts split into training and
validation rows. In the app, choose **Analyze dataset**, then **Import news dataset**
and select that CSV. Dataset source, license, and label mapping are documented
in [`dataset/NOTICE.md`](./dataset/NOTICE.md).

## Analysis limitations

The document mentions BERT embeddings and an LSTM model, but it does not
include a trained model or dataset. This implementation therefore uses a
small, transparent financial vocabulary and local extraction rules rather
than claiming to reproduce or train that model. Sentiment confidence is a
lexicon-derived heuristic, not a calibrated probability. Organization
recognition is also heuristic. Results are for research and decision support,
not financial advice or automated trading.
