# Included dataset

`financial_news_sentiment.csv` is adapted from the Twitter Financial News
sentiment dataset published by `zeroshot`:

- Source: <https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment>
- Dataset card: <https://huggingface.co/datasets/zeroshot/twitter-financial-news-sentiment/raw/main/README.md>
- License declared by the dataset card: MIT
- The source CSVs and their license metadata were checked on December 14, 2026.

The source provides finance-related posts labeled `0` (Bearish), `1`
(Bullish), or `2` (Neutral). This project combines the source training and
validation CSVs, maps those labels to `Negative`, `Positive`, and `Neutral`,
and keeps the original split in the `split` column. The downloaded files
contained 9,543 training rows and 2,388 validation rows (11,931 total).
Dataset content has otherwise been retained for import compatibility.

Please review the source dataset card and license before redistributing this
dataset or using it for a different purpose.
