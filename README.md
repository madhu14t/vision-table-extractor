# Table Screenshot → Excel Extractor

Upload screenshots of a `Category | SubCategory | COMMENTS` table (like the
Cresta/CS call-log screenshots) and get a clean `.xlsx` file back — one row
per row visible in the image, even when a single screenshot contains several
stacked rows.

Works with **Groq** or **Gemini** — pick whichever you have an API key for.

## Why a vision LLM instead of classic OCR?

Plain OCR engines (Tesseract, EasyOCR) return a flat stream of text with no
concept of "this text belongs to the Category column of row 2." These
screenshots have merged cells, multi-paragraph comment blocks, colored/bold
text, and a variable number of rows per image. A vision-capable model reads
the table the way a person would and returns structured JSON per row, which
is what makes accurate row-splitting possible.

## Setup

```bash
cd table_extractor
python -m venv venv && source venv/bin/activate   # optional but recommended
pip install -r requirements.txt
```

Get an API key from whichever provider you'll use:
- **Groq** (free tier available): https://console.groq.com/keys
- **Gemini** (free tier available): https://aistudio.google.com/apikey

```bash
export GROQ_API_KEY=gsk_...     # if using Groq
# or
export GEMINI_API_KEY=AI...     # if using Gemini
```

## Option A — Web UI (Streamlit)

```bash
streamlit run app.py
```

In the sidebar, pick **Groq** or **Gemini**, paste your API key (or leave it
blank to use the environment variable), then:
1. Drag & drop one or more screenshots.
2. Click **Extract rows from uploaded images**.
3. Preview the combined table.
4. Click **Download Excel file**.

## Option B — Command line (batch mode, no UI)

```bash
# Groq
python cli.py --provider groq --images shot1.png shot2.png --out extracted_data.xlsx

# Gemini
python cli.py --provider gemini --images shot1.png shot2.png --out extracted_data.xlsx
```

Add `--include-source` to append a column showing which image each row came from.
Add `--model` to override the default model (see table below).

## Default models

| Provider | Default model | Notes |
|---|---|---|
| Groq | `qwen/qwen3.6-27b` | Current Groq multimodal vision model. `meta-llama/llama-4-scout-17b-16e-instruct` also works and is set via `--model` / `GROQ_MODEL` env var. |
| Gemini | `gemini-3.5-flash` | Fast and inexpensive; good accuracy for this kind of structured screenshot. |

Groq and Gemini both change their model lineups fairly often — if a model
name stops working, check the provider's docs and pass the new name with
`--model` (CLI) or the "Model" field (UI), or set `GROQ_MODEL` /
`GEMINI_MODEL` as an environment variable.

## Files

| File | Purpose |
|---|---|
| `extractor.py` | Calls Groq or Gemini's vision API on one image, returns a list of rows (`ExtractedRow`) |
| `excel_writer.py` | Turns a list of `ExtractedRow` into a formatted `.xlsx` (`openpyxl`) |
| `app.py` | Streamlit web UI |
| `cli.py` | Command-line batch runner |
| `requirements.txt` | Python dependencies |

## Notes / tuning

- **Multiple rows per image**: the prompt in `extractor.py` explicitly tells
  the model to return one JSON object per row it sees, so a screenshot with
  3 stacked rows produces 3 rows in the Excel file automatically.
- **Verbatim text**: the prompt asks the model to copy comments exactly
  (including IDs, names, bullet points) rather than summarizing.
- **Accuracy**: for very large batches, spot-check a few rows against the
  source image the first time you run it on a new screenshot style. If a
  particular table layout trips it up, tightening `EXTRACTION_PROMPT` in
  `extractor.py` is the place to do it.
- **Switching providers mid-project**: `extractor.py` is the only file that
  knows about Groq/Gemini specifics — everything downstream just consumes
  `ExtractedRow` objects, so adding a third provider (e.g. OpenAI) means
  adding one more `_extract_with_x()` function there.
- **Cost/rate limits**: each image = one API call. For large batches,
  consider adding concurrency (e.g. `concurrent.futures.ThreadPoolExecutor`)
  around `extract_rows_from_image` in `extractor.py`.
