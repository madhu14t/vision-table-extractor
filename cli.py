"""
cli.py
------
Batch mode, no UI. Point it at a folder of screenshots and get one Excel file.

Usage (Groq):
    export GROQ_API_KEY=gsk_...
    python cli.py --provider groq --images img1.png img2.png --out output.xlsx

Usage (Gemini):
    export GEMINI_API_KEY=AI...
    python cli.py --provider gemini --images img1.png img2.png --out output.xlsx
"""

import argparse

from excel_writer import save_workbook
from extractor import extract_rows_from_images


def main():
    parser = argparse.ArgumentParser(description="Extract table rows from screenshots into an Excel file.")
    parser.add_argument("--images", nargs="+", required=True, help="Paths to screenshot images (in order).")
    parser.add_argument("--out", default="extracted_data.xlsx", help="Output .xlsx path.")
    parser.add_argument(
        "--provider",
        choices=["groq", "gemini"],
        default="groq",
        help="Which vision model provider to use (default: groq).",
    )
    parser.add_argument("--model", default=None, help="Override the default model for the chosen provider.")
    parser.add_argument("--api-key", default=None, help="Override the GROQ_API_KEY/GEMINI_API_KEY env var.")
    parser.add_argument(
        "--include-source",
        action="store_true",
        help="Add a 'Source File' column showing which image each row came from.",
    )
    args = parser.parse_args()

    rows = extract_rows_from_images(
        args.images, provider=args.provider, api_key=args.api_key, model=args.model
    )
    print(f"Extracted {len(rows)} row(s) from {len(args.images)} image(s) using {args.provider}.")

    save_workbook(rows, args.out, include_source_column=args.include_source)
    print(f"Saved: {args.out}")


if __name__ == "__main__":
    main()
