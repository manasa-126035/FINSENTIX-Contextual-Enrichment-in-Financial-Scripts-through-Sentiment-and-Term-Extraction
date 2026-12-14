"""Dependency-free financial text analysis and dataset helpers."""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path
from typing import Any


_TOKENS = re.compile(r"[a-z]+", re.IGNORECASE)
_NUMBER_PATTERN = re.compile(
    r"(?<![\w])(?:"
    r"[$€£]\s*\d[\d,]*(?:\.\d+)?"
    r"|\b(?:USD|EUR|GBP|INR|JPY)\s*\d[\d,]*(?:\.\d+)?"
    r"(?:\s*(?:bn|billion|mn|million|mln|thousand|k|m))?"
    r"|\d[\d,]*(?:\.\d+)?\s*(?:%|percent|per cent)"
    r"|\d[\d,]*(?:\.\d+)?(?![\w])"
    r")",
    re.IGNORECASE,
)
_COMPANY_SUFFIX_PATTERN = re.compile(
    r"\b(?:[A-Z][A-Za-z0-9&'.-]*\s+){0,3}"
    r"[A-Z][A-Za-z0-9&'.-]*\s+"
    r"(?:Inc\.?|Corp\.?|Corporation|Ltd\.?|Limited|Group|Bank|PLC|plc|"
    r"Oyj|Oy|Company|Holdings)\b"
)
_KNOWN_ORGANIZATIONS = {
    "amazon",
    "apple",
    "barclays",
    "google",
    "hsbc",
    "microsoft",
    "nokia",
    "samsung",
    "tesla",
}
_FINANCIAL_TERMS = (
    "cash flow",
    "market share",
    "net income",
    "operating profit",
    "price target",
    "interest rate",
    "stock price",
    "balance sheet",
    "revenue",
    "profit",
    "loss",
    "earnings",
    "dividend",
    "debt",
    "equity",
    "inflation",
    "layoff",
    "acquisition",
    "growth",
    "margin",
)
_POSITIVE_WORDS = {
    "beat",
    "benefit",
    "better",
    "bullish",
    "gain",
    "gains",
    "good",
    "growth",
    "improve",
    "improved",
    "increase",
    "increased",
    "leading",
    "outperform",
    "positive",
    "profit",
    "profitable",
    "record",
    "rise",
    "rose",
    "strong",
    "success",
    "up",
    "upgrade",
    "well",
}
_NEGATIVE_WORDS = {
    "bad",
    "bearish",
    "decline",
    "declined",
    "decrease",
    "decreased",
    "downgrade",
    "fall",
    "fell",
    "fraud",
    "loss",
    "negative",
    "poor",
    "risk",
    "weak",
    "weakness",
    "worse",
}
_NEGATIONS = {"cannot", "never", "no", "not", "without"}
_LABEL_ALIASES = {
    "positive": "Positive",
    "pos": "Positive",
    "neutral": "Neutral",
    "neu": "Neutral",
    "negative": "Negative",
    "neg": "Negative",
}


def _extract_numbers(text: str) -> list[dict[str, str]]:
    extracted: list[dict[str, str]] = []
    for match in _NUMBER_PATTERN.finditer(text):
        value = match.group(0).strip()
        lowered = value.lower()
        if "%" in value or "percent" in lowered or "per cent" in lowered:
            kind = "percentage"
        elif any(currency in lowered for currency in ("$", "€", "£", "usd", "eur", "gbp", "inr", "jpy")):
            kind = "currency"
        else:
            kind = "number"
        extracted.append({"value": value, "type": kind})
    return extracted


def _extract_organizations(text: str) -> list[str]:
    found = {match.group(0).strip(" ,.;:") for match in _COMPANY_SUFFIX_PATTERN.finditer(text)}
    for match in re.finditer(r"\b[A-Z][A-Za-z0-9&'.-]*\b", text):
        name = match.group(0)
        if name.casefold() in _KNOWN_ORGANIZATIONS:
            found.add(name)
    return sorted(found, key=str.casefold)


def _extract_terms(text: str) -> list[dict[str, Any]]:
    lowered = text.casefold()
    terms: list[dict[str, Any]] = []
    for term in _FINANCIAL_TERMS:
        count = len(re.findall(r"(?<!\w)" + re.escape(term) + r"(?!\w)", lowered))
        if count:
            terms.append({"term": term, "count": count})
    return terms


def _sentiment(text: str) -> tuple[str, float, float]:
    words = [token.casefold() for token in _TOKENS.findall(text)]
    positive = 0
    negative = 0
    for index, word in enumerate(words):
        if word not in _POSITIVE_WORDS and word not in _NEGATIVE_WORDS:
            continue
        negated = any(previous in _NEGATIONS for previous in words[max(0, index - 3) : index])
        is_positive = word in _POSITIVE_WORDS
        if negated:
            is_positive = not is_positive
        if is_positive:
            positive += 1
        else:
            negative += 1

    total = positive + negative
    score = (positive - negative) / total if total else 0.0
    label = "Positive" if score > 0 else "Negative" if score < 0 else "Neutral"
    confidence = 0.5 + 0.49 * abs(score) if total else 0.5
    return label, round(score, 4), round(confidence, 4)


def analyze_text(text: str) -> dict[str, Any]:
    """Return a transparent, lexicon-based analysis of one financial text."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Enter financial text to analyze.")

    sentiment, score, confidence = _sentiment(text)
    return {
        "text": text.strip(),
        "sentiment": sentiment,
        "sentiment_score": score,
        "confidence": confidence,
        "numbers": _extract_numbers(text),
        "organizations": _extract_organizations(text),
        "terms": _extract_terms(text),
    }


def _normalize_label(label: str) -> str | None:
    return _LABEL_ALIASES.get(label.strip().casefold())


def read_dataset(path: str | Path) -> list[dict[str, str]]:
    """Read financial-news rows from a delimited text file or CSV."""
    dataset_path = Path(path)
    if not dataset_path.is_file():
        raise FileNotFoundError(f"Dataset file not found: {dataset_path}")

    with dataset_path.open("r", encoding="utf-8-sig", newline="") as dataset_file:
        sample = dataset_file.read(8192)
        dataset_file.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",@\t;")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(dataset_file, dialect=dialect)
        if not reader.fieldnames:
            raise ValueError("The dataset must have a header row and at least one text column.")

        columns = {column.strip().casefold(): column for column in reader.fieldnames if column}
        text_column = next(
            (columns[name] for name in ("news", "text", "content", "financial_news", "headline") if name in columns),
            reader.fieldnames[0],
        )
        sentiment_column = next(
            (columns[name] for name in ("sentiments", "sentiment", "label", "labels") if name in columns),
            None,
        )

        rows: list[dict[str, str]] = []
        for row in reader:
            text = (row.get(text_column) or "").strip()
            if not text:
                continue
            actual = (row.get(sentiment_column) or "").strip() if sentiment_column else ""
            rows.append({"text": text, "actual_sentiment": actual})
    if not rows:
        raise ValueError("The dataset does not contain any non-empty text rows.")
    return rows


def analyze_dataset(path: str | Path) -> list[dict[str, Any]]:
    """Analyze each financial-news row and preserve any supplied label."""
    results = []
    for row in read_dataset(path):
        result = analyze_text(row["text"])
        result["actual_sentiment"] = row["actual_sentiment"]
        results.append(result)
    return results


def summarize_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Calculate sentiment counts and labeled-row accuracy for a result set."""
    counts = Counter(result["sentiment"] for result in results)
    labeled = [
        result
        for result in results
        if _normalize_label(result.get("actual_sentiment", "")) is not None
    ]
    correct = sum(
        result["sentiment"] == _normalize_label(result["actual_sentiment"])
        for result in labeled
    )
    return {
        "total": len(results),
        "sentiment_counts": {label: counts.get(label, 0) for label in ("Positive", "Neutral", "Negative")},
        "labeled_rows": len(labeled),
        "accuracy": correct / len(labeled) if labeled else None,
    }


def export_results(path: str | Path, results: list[dict[str, Any]]) -> None:
    """Write analysis results as a portable CSV file."""
    columns = (
        "text",
        "actual_sentiment",
        "sentiment",
        "sentiment_score",
        "confidence",
        "numbers",
        "organizations",
        "terms",
    )
    with Path(path).open("w", encoding="utf-8-sig", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=columns)
        writer.writeheader()
        for result in results:
            writer.writerow(
                {
                    **result,
                    "numbers": "; ".join(item["value"] for item in result["numbers"]),
                    "organizations": "; ".join(result["organizations"]),
                    "terms": "; ".join(
                        f'{item["term"]} ({item["count"]})' for item in result["terms"]
                    ),
                }
            )
