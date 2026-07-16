"""
app.py
------
Streamlit UI:
1. Choose a provider (Groq or Gemini) and enter its API key.
2. Upload one or more screenshots of the Category / SubCategory / COMMENTS table.
3. Each image is sent to the vision model, which returns every row it finds
   (an image can contain 1 row or many stacked rows).
4. All rows from all images are combined and shown in a preview table.
5. Download the result as a formatted .xlsx file.

Run with:
    pip install -r requirements.txt
    streamlit run app.py
"""

import os
import tempfile

import pandas as pd
import streamlit as st

from excel_writer import save_workbook
from extractor import GEMINI_MODEL, GROQ_MODEL, ExtractedRow, extract_rows_from_image

st.set_page_config(page_title="Table Screenshot -> Excel", layout="wide")
st.title("📄➡️📊 Table Screenshot to Excel Extractor")
st.caption(
    "Upload screenshots of the Category / SubCategory / COMMENTS table. "
    "If a screenshot has multiple rows stacked in it, each one becomes its own "
    "row in the output Excel file."
)

# --- Provider + API key handling -----------------------------------------
with st.sidebar:
    st.header("Settings")
    provider = st.radio("Vision model provider", ["Groq", "Gemini"], horizontal=True)
    provider_key_name = "GROQ_API_KEY" if provider == "Groq" else "GEMINI_API_KEY"
    default_model = GROQ_MODEL if provider == "Groq" else GEMINI_MODEL

    api_key_input = st.text_input(
        f"{provider} API key",
        value=os.environ.get(provider_key_name, ""),
        type="password",
        help=f"Reads from {provider_key_name} env var by default. You can override it here.",
    )
    model_input = st.text_input("Model", value=default_model)
    include_source = st.checkbox("Include a 'Source File' column", value=False)

if not api_key_input:
    st.warning(f"Enter your {provider} API key in the sidebar to enable extraction.")
    st.stop()

# --- Upload -------------------------------------------------------------
uploaded_files = st.file_uploader(
    "Upload table screenshots",
    type=["png", "jpg", "jpeg", "webp"],
    accept_multiple_files=True,
)

if "all_rows" not in st.session_state:
    st.session_state.all_rows: list[ExtractedRow] = []

col1, col2 = st.columns([1, 1])
run_extraction = col1.button("Extract rows from uploaded images", type="primary", disabled=not uploaded_files)
clear_results = col2.button("Clear results")

if clear_results:
    st.session_state.all_rows = []

if run_extraction and uploaded_files:
    st.session_state.all_rows = []
    progress = st.progress(0.0, text="Starting...")
    for i, uploaded in enumerate(uploaded_files):
        progress.progress(i / len(uploaded_files), text=f"Reading {uploaded.name}...")
        with tempfile.NamedTemporaryFile(suffix=os.path.splitext(uploaded.name)[1], delete=False) as tmp:
            tmp.write(uploaded.read())
            tmp_path = tmp.name
        try:
            rows = extract_rows_from_image(
                tmp_path,
                provider=provider.lower(),
                api_key=api_key_input,
                model=model_input,
            )
            for r in rows:
                r.source_file = uploaded.name
            st.session_state.all_rows.extend(rows)
        except Exception as e:
            st.error(f"Failed to extract from {uploaded.name}: {e}")
        finally:
            os.unlink(tmp_path)
    progress.progress(1.0, text="Done")

# --- Preview + download --------------------------------------------------
if st.session_state.all_rows:
    st.subheader(f"Extracted {len(st.session_state.all_rows)} row(s)")
    df = pd.DataFrame(
        [
            {
                "Category": r.category,
                "SubCategory": r.subcategory,
                "COMMENTS": r.comments,
                **({"Source File": r.source_file} if include_source else {}),
            }
            for r in st.session_state.all_rows
        ]
    )
    st.dataframe(df, use_container_width=True)

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp_xlsx:
        save_workbook(st.session_state.all_rows, tmp_xlsx.name, include_source_column=include_source)
        with open(tmp_xlsx.name, "rb") as f:
            xlsx_bytes = f.read()
    os.unlink(tmp_xlsx.name)

    st.download_button(
        "Download Excel file",
        data=xlsx_bytes,
        file_name="extracted_data.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
else:
    st.info("Upload screenshots and click 'Extract rows from uploaded images' to get started.")
