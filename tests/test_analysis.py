import csv
import tempfile
import unittest
from pathlib import Path

from finsentix.analysis import (
    analyze_dataset,
    analyze_text,
    export_results,
    read_dataset,
    summarize_results,
)


class AnalysisTests(unittest.TestCase):
    def test_extracts_sentiment_numbers_organizations_and_terms(self):
        result = analyze_text("Tesla reported strong revenue growth of 12% and EUR 3.1 million profit.")

        self.assertEqual(result["sentiment"], "Positive")
        self.assertEqual(result["sentiment_score"], 1.0)
        self.assertEqual(result["organizations"], ["Tesla"])
        self.assertEqual(
            [(item["value"], item["type"]) for item in result["numbers"]],
            [("12%", "percentage"), ("EUR 3.1 million", "currency")],
        )
        self.assertEqual(
            {item["term"] for item in result["terms"]},
            {"revenue", "growth", "profit"},
        )

    def test_negation_flips_polarity_and_neutral_text_stays_neutral(self):
        self.assertEqual(analyze_text("The results were not good.")["sentiment"], "Negative")
        self.assertEqual(analyze_text("The company announced its quarterly report.")["sentiment"], "Neutral")

    def test_empty_text_is_rejected(self):
        with self.assertRaises(ValueError):
            analyze_text("  ")

    def test_dataset_import_summary_and_csv_export(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "news.txt"
            output = Path(directory) / "results.csv"
            source.write_text(
                "financial_news@sentiments\n"
                "Apple reported strong profit of $10.50@positive\n"
                "The company reported a loss@negative\n",
                encoding="utf-8",
            )

            results = analyze_dataset(source)
            summary = summarize_results(results)
            export_results(output, results)

            self.assertEqual(summary["total"], 2)
            self.assertEqual(summary["labeled_rows"], 2)
            self.assertEqual(summary["accuracy"], 1.0)
            with output.open(encoding="utf-8-sig", newline="") as csv_file:
                exported = list(csv.DictReader(csv_file))
            self.assertEqual(len(exported), 2)
            self.assertEqual(exported[0]["actual_sentiment"], "positive")

    def test_included_financial_news_dataset_is_importable(self):
        dataset_path = Path(__file__).resolve().parents[1] / "dataset" / "financial_news_sentiment.csv"
        rows = read_dataset(dataset_path)

        self.assertEqual(len(rows), 11931)
        self.assertEqual(
            {row["actual_sentiment"] for row in rows},
            {"Negative", "Neutral", "Positive"},
        )
        self.assertIn(rows[0]["actual_sentiment"], {"Negative", "Neutral", "Positive"})


if __name__ == "__main__":
    unittest.main()
