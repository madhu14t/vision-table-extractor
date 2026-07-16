# # """
# # extractor.py
# # ------------
# # Reads screenshots of a 3-column table (Category | SubCategory | COMMENTS)
# # using a vision-capable LLM and turns every row it finds into structured
# # data - including images that contain more than one row stacked on top of
# # each other.

# # Supports two providers (pick whichever you have an API key for):

# #   - Groq   (default model: qwen/qwen3.6-27b, also supports
# #             meta-llama/llama-4-scout-17b-16e-instruct)
# #   - Gemini (default model: gemini-3.5-flash)

# # Why a vision LLM instead of plain OCR (pytesseract/EasyOCR)?
# # Plain OCR gives you a flat blob of text with no idea which words belong to
# # which column or which row. These screenshots have merged/blank cells,
# # multi-paragraph comment blocks, and a variable number of rows per image.
# # A vision-capable LLM can look at the table structure the way a human does
# # and return clean, row-accurate JSON - which is what we need to build the
# # Excel file correctly.
# # """

# # import base64
# # import json
# # import mimetypes
# # import os
# # from dataclasses import dataclass, field

# # # Provider selection: "groq" or "gemini"
# # PROVIDER = os.environ.get("LLM_PROVIDER", "groq").lower()

# # GROQ_MODEL = os.environ.get("GROQ_MODEL", "qwen/qwen3.6-27b")
# # GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")

# # EXTRACTION_PROMPT = """You are looking at a screenshot of a spreadsheet/table with exactly
# # three columns: "Category", "SubCategory", and "COMMENTS".

# # The image may contain ONE row or MULTIPLE rows stacked vertically (each row is
# # usually separated by a horizontal line / new Category+SubCategory pair).

# # Extract EVERY row you can see in the image. For each row, return:
# # - "category": the exact text in the Category column (empty string if blank)
# # - "subcategory": the exact text in the SubCategory column (empty string if blank)
# # - "comments": the exact text in the COMMENTS column, preserving line breaks
# #   as "\\n" and preserving the text exactly as written (including IDs, UUIDs,
# #   names, dates, bullet points "-", and blank lines between paragraphs).

# # Do NOT summarize, shorten, or reword the comments. Copy them verbatim,
# # character for character, including any typos.

# # Return ONLY a JSON array, with no markdown code fences and no extra
# # commentary, in this exact shape:

# # [
# #   {"category": "...", "subcategory": "...", "comments": "..."},
# #   {"category": "...", "subcategory": "...", "comments": "..."}
# # ]

# # If the image contains only one row, return an array with one object.
# # """


# # @dataclass
# # class ExtractedRow:
# #     category: str = ""
# #     subcategory: str = ""
# #     comments: str = ""
# #     source_file: str = field(default="")


# # def _encode_image(path: str) -> tuple[str, str]:
# #     """Return (base64_data, media_type) for a local image file."""
# #     media_type, _ = mimetypes.guess_type(path)
# #     if media_type not in ("image/png", "image/jpeg", "image/webp", "image/gif"):
# #         media_type = "image/png"
# #     with open(path, "rb") as f:
# #         data = base64.standard_b64encode(f.read()).decode("utf-8")
# #     return data, media_type


# # def _clean_json_text(raw_text: str) -> str:
# #     raw_text = raw_text.strip()
# #     if raw_text.startswith("```"):
# #         raw_text = raw_text.strip("`")
# #         if raw_text.lower().startswith("json"):
# #             raw_text = raw_text[4:]
# #         raw_text = raw_text.strip()
# #     return raw_text


# # def _parse_rows(raw_text: str, source_file: str) -> list[ExtractedRow]:
# #     cleaned = _clean_json_text(raw_text)
# #     try:
# #         parsed = json.loads(cleaned)
# #     except json.JSONDecodeError as e:
# #         raise ValueError(
# #             f"Could not parse model output as JSON for {source_file}: {e}\nRaw output:\n{raw_text}"
# #         )
# #     rows = []
# #     for item in parsed:
# #         rows.append(
# #             ExtractedRow(
# #                 category=item.get("category", ""),
# #                 subcategory=item.get("subcategory", ""),
# #                 comments=item.get("comments", ""),
# #                 source_file=source_file,
# #             )
# #         )
# #     return rows


# # # --------------------------------------------------------------------------
# # # Groq backend
# # # --------------------------------------------------------------------------
# # def _extract_with_groq(path: str, api_key: str | None, model: str) -> list[ExtractedRow]:
# #     from groq import Groq

# #     client = Groq(api_key=api_key or os.environ.get("GROQ_API_KEY"))
# #     image_b64, media_type = _encode_image(path)

# #     completion = client.chat.completions.create(
# #         model=model,
# #         messages=[
# #             {
# #                 "role": "user",
# #                 "content": [
# #                     {"type": "text", "text": EXTRACTION_PROMPT},
# #                     {
# #                         "type": "image_url",
# #                         "image_url": {"url": f"data:{media_type};base64,{image_b64}"},
# #                     },
# #                 ],
# #             }
# #         ],
# #         temperature=0,
# #         max_completion_tokens=4000,
# #     )
# #     raw_text = completion.choices[0].message.content
# #     return _parse_rows(raw_text, os.path.basename(path))


# # # --------------------------------------------------------------------------
# # # Gemini backend
# # # --------------------------------------------------------------------------
# # def _extract_with_gemini(path: str, api_key: str | None, model: str) -> list[ExtractedRow]:
# #     from google import genai
# #     from google.genai import types

# #     client = genai.Client(api_key=api_key or os.environ.get("GEMINI_API_KEY"))
# #     image_b64, media_type = _encode_image(path)
# #     image_bytes = base64.standard_b64decode(image_b64)

# #     response = client.models.generate_content(
# #         model=model,
# #         contents=[
# #             types.Part.from_bytes(data=image_bytes, mime_type=media_type),
# #             EXTRACTION_PROMPT,
# #         ],
# #         config=types.GenerateContentConfig(temperature=0),
# #     )
# #     raw_text = response.text
# #     return _parse_rows(raw_text, os.path.basename(path))


# # # --------------------------------------------------------------------------
# # # Public API
# # # --------------------------------------------------------------------------
# # def extract_rows_from_image(
# #     path: str,
# #     provider: str | None = None,
# #     api_key: str | None = None,
# #     model: str | None = None,
# # ) -> list[ExtractedRow]:
# #     """
# #     Send a single image to the chosen vision LLM and return a list of
# #     ExtractedRow objects (one per row found in the screenshot).

# #     provider: "groq" or "gemini". Defaults to LLM_PROVIDER env var, or "groq".
# #     api_key: overrides GROQ_API_KEY / GEMINI_API_KEY env vars.
# #     model: overrides the default model for the chosen provider.
# #     """
# #     provider = (provider or PROVIDER).lower()
# #     if provider == "groq":
# #         return _extract_with_groq(path, api_key, model or GROQ_MODEL)
# #     elif provider == "gemini":
# #         return _extract_with_gemini(path, api_key, model or GEMINI_MODEL)
# #     else:
# #         raise ValueError(f"Unknown provider '{provider}'. Use 'groq' or 'gemini'.")


# # def extract_rows_from_images(
# #     paths: list[str],
# #     provider: str | None = None,
# #     api_key: str | None = None,
# #     model: str | None = None,
# # ) -> list[ExtractedRow]:
# #     """Run extraction over multiple images and return all rows, in order."""
# #     all_rows: list[ExtractedRow] = []
# #     for path in paths:
# #         all_rows.extend(extract_rows_from_image(path, provider=provider, api_key=api_key, model=model))
# #     return all_rows

# """
# extractor.py
# ------------
# Reads screenshots of a 3-column table (Category | SubCategory | COMMENTS)
# using a vision-capable LLM and turns every row it finds into structured
# data - including images that contain more than one row stacked on top of
# each other.

# Supports two providers (pick whichever you have an API key for):

#   - Groq   (default model: qwen/qwen3.6-27b, also supports
#             meta-llama/llama-4-scout-17b-16e-instruct)
#   - Gemini (default model: gemini-3.5-flash)

# Why a vision LLM instead of plain OCR (pytesseract/EasyOCR)?
# Plain OCR gives you a flat blob of text with no idea which words belong to
# which column or which row. These screenshots have merged/blank cells,
# multi-paragraph comment blocks, and a variable number of rows per image.
# A vision-capable LLM can look at the table structure the way a human does
# and return clean, row-accurate JSON - which is what we need to build the
# Excel file correctly.
# """

# import base64
# import json
# import mimetypes
# import os
# import time
# from dataclasses import dataclass, field

# # Provider selection: "groq" or "gemini"
# PROVIDER = os.environ.get("LLM_PROVIDER", "groq").lower()

# # Llama 4 Scout is NOT a reasoning model, so it answers directly with no
# # <think> block to worry about - more reliable for this task than Qwen.
# # Qwen (qwen/qwen3.6-27b) also works but is a reasoning model; see the
# # reasoning_effort/reasoning_format handling below if you switch to it.
# GROQ_MODEL = os.environ.get("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
# GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")

# MAX_RETRIES = 3
# RETRY_BASE_DELAY_SECONDS = 2

# EXTRACTION_PROMPT = """You are looking at a screenshot of a spreadsheet/table with exactly
# three columns: "Category", "SubCategory", and "COMMENTS".

# The image may contain ONE row or MULTIPLE rows stacked vertically (each row is
# usually separated by a horizontal line / new Category+SubCategory pair).

# Extract EVERY row you can see in the image. For each row, return:
# - "category": the exact text in the Category column (empty string if blank)
# - "subcategory": the exact text in the SubCategory column (empty string if blank)
# - "comments": the exact text in the COMMENTS column, preserving line breaks
#   as "\\n" and preserving the text exactly as written (including IDs, UUIDs,
#   names, dates, bullet points "-", and blank lines between paragraphs).

# Do NOT summarize, shorten, or reword the comments. Copy them verbatim,
# character for character, including any typos.

# Return ONLY a JSON array, with no markdown code fences and no extra
# commentary, in this exact shape:

# [
#   {"category": "...", "subcategory": "...", "comments": "..."},
#   {"category": "...", "subcategory": "...", "comments": "..."}
# ]

# If the image contains only one row, return an array with one object.
# """


# @dataclass
# class ExtractedRow:
#     category: str = ""
#     subcategory: str = ""
#     comments: str = ""
#     source_file: str = field(default="")


# def _encode_image(path: str) -> tuple[str, str]:
#     """Return (base64_data, media_type) for a local image file."""
#     media_type, _ = mimetypes.guess_type(path)
#     if media_type not in ("image/png", "image/jpeg", "image/webp", "image/gif"):
#         media_type = "image/png"
#     with open(path, "rb") as f:
#         data = base64.standard_b64encode(f.read()).decode("utf-8")
#     return data, media_type


# def _clean_json_text(raw_text: str) -> str:
#     raw_text = raw_text.strip()

#     # Some reasoning models (e.g. Qwen3 on Groq) can leak a <think>...</think>
#     # block into the content even when reasoning is requested hidden/none.
#     # Strip it defensively, then take whatever comes after it.
#     if "<think>" in raw_text:
#         if "</think>" in raw_text:
#             raw_text = raw_text.split("</think>", 1)[1].strip()
#         else:
#             # Reasoning was cut off before finishing and no JSON follows -
#             # nothing usable to parse.
#             raise ValueError(
#                 "Model response was cut off mid-reasoning before producing JSON. "
#                 "Try increasing max_completion_tokens or disabling reasoning."
#             )

#     if raw_text.startswith("```"):
#         raw_text = raw_text.strip("`")
#         if raw_text.lower().startswith("json"):
#             raw_text = raw_text[4:]
#         raw_text = raw_text.strip()

#     # If there's still stray text before/after the array, extract just the
#     # [...] portion.
#     start = raw_text.find("[")
#     end = raw_text.rfind("]")
#     if start != -1 and end != -1 and end > start:
#         raw_text = raw_text[start : end + 1]

#     return raw_text


# def _parse_rows(raw_text: str, source_file: str) -> list[ExtractedRow]:
#     cleaned = _clean_json_text(raw_text)
#     try:
#         parsed = json.loads(cleaned)
#     except json.JSONDecodeError as e:
#         raise ValueError(
#             f"Could not parse model output as JSON for {source_file}: {e}\nRaw output:\n{raw_text}"
#         )
#     rows = []
#     for item in parsed:
#         rows.append(
#             ExtractedRow(
#                 category=item.get("category", ""),
#                 subcategory=item.get("subcategory", ""),
#                 comments=item.get("comments", ""),
#                 source_file=source_file,
#             )
#         )
#     return rows


# def _with_retries(func, *args, **kwargs):
#     """Retry a provider call on transient errors (503, rate limits, timeouts)."""
#     last_error = None
#     for attempt in range(MAX_RETRIES):
#         try:
#             return func(*args, **kwargs)
#         except Exception as e:
#             last_error = e
#             msg = str(e).lower()
#             transient = any(
#                 s in msg
#                 for s in ["503", "unavailable", "rate limit", "429", "timeout", "connection", "overloaded"]
#             )
#             if not transient or attempt == MAX_RETRIES - 1:
#                 raise
#             delay = RETRY_BASE_DELAY_SECONDS * (2**attempt)
#             time.sleep(delay)
#     raise last_error  # pragma: no cover


# # --------------------------------------------------------------------------
# # Groq backend
# # --------------------------------------------------------------------------
# def _extract_with_groq(path: str, api_key: str | None, model: str) -> list[ExtractedRow]:
#     from groq import Groq

#     client = Groq(api_key=api_key or os.environ.get("GROQ_API_KEY"))
#     image_b64, media_type = _encode_image(path)

#     # qwen3.x models on Groq are reasoning models: by default they think out
#     # loud in a <think>...</think> block before answering, which can eat the
#     # whole token budget on a busy image and cut off before any JSON is
#     # produced. Ask for reasoning to be turned off / hidden so the response
#     # is just the JSON we asked for. Llama models don't need this.
#     extra_kwargs = {}
#     if "qwen" in model.lower():
#         extra_kwargs["reasoning_effort"] = "none"
#         extra_kwargs["reasoning_format"] = "hidden"

#     def _call():
#         return client.chat.completions.create(
#             model=model,
#             messages=[
#                 {
#                     "role": "user",
#                     "content": [
#                         {"type": "text", "text": EXTRACTION_PROMPT},
#                         {
#                             "type": "image_url",
#                             "image_url": {"url": f"data:{media_type};base64,{image_b64}"},
#                         },
#                     ],
#                 }
#             ],
#             temperature=0,
#             max_completion_tokens=8000,
#             **extra_kwargs,
#         )

#     completion = _with_retries(_call)
#     raw_text = completion.choices[0].message.content
#     return _parse_rows(raw_text, os.path.basename(path))


# # --------------------------------------------------------------------------
# # Gemini backend
# # --------------------------------------------------------------------------
# def _extract_with_gemini(path: str, api_key: str | None, model: str) -> list[ExtractedRow]:
#     from google import genai
#     from google.genai import types

#     client = genai.Client(api_key=api_key or os.environ.get("GEMINI_API_KEY"))
#     image_b64, media_type = _encode_image(path)
#     image_bytes = base64.standard_b64decode(image_b64)

#     def _call():
#         return client.models.generate_content(
#             model=model,
#             contents=[
#                 types.Part.from_bytes(data=image_bytes, mime_type=media_type),
#                 EXTRACTION_PROMPT,
#             ],
#             config=types.GenerateContentConfig(temperature=0),
#         )

#     response = _with_retries(_call)
#     raw_text = response.text
#     return _parse_rows(raw_text, os.path.basename(path))


# # --------------------------------------------------------------------------
# # Public API
# # --------------------------------------------------------------------------
# def extract_rows_from_image(
#     path: str,
#     provider: str | None = None,
#     api_key: str | None = None,
#     model: str | None = None,
# ) -> list[ExtractedRow]:
#     """
#     Send a single image to the chosen vision LLM and return a list of
#     ExtractedRow objects (one per row found in the screenshot).

#     provider: "groq" or "gemini". Defaults to LLM_PROVIDER env var, or "groq".
#     api_key: overrides GROQ_API_KEY / GEMINI_API_KEY env vars.
#     model: overrides the default model for the chosen provider.
#     """
#     provider = (provider or PROVIDER).lower()
#     if provider == "groq":
#         return _extract_with_groq(path, api_key, model or GROQ_MODEL)
#     elif provider == "gemini":
#         return _extract_with_gemini(path, api_key, model or GEMINI_MODEL)
#     else:
#         raise ValueError(f"Unknown provider '{provider}'. Use 'groq' or 'gemini'.")


# def extract_rows_from_images(
#     paths: list[str],
#     provider: str | None = None,
#     api_key: str | None = None,
#     model: str | None = None,
# ) -> list[ExtractedRow]:
#     """Run extraction over multiple images and return all rows, in order."""
#     all_rows: list[ExtractedRow] = []
#     for path in paths:
#         all_rows.extend(extract_rows_from_image(path, provider=provider, api_key=api_key, model=model))
#     return all_rows

"""
extractor.py
------------
Reads screenshots of a 3-column table (Category | SubCategory | COMMENTS)
using a vision-capable LLM and turns every row it finds into structured
data - including images that contain more than one row stacked on top of
each other.

Supports two providers (pick whichever you have an API key for):

  - Groq   (default model: qwen/qwen3.6-27b, also supports
            meta-llama/llama-4-scout-17b-16e-instruct)
  - Gemini (default model: gemini-3.5-flash)

Why a vision LLM instead of plain OCR (pytesseract/EasyOCR)?
Plain OCR gives you a flat blob of text with no idea which words belong to
which column or which row. These screenshots have merged/blank cells,
multi-paragraph comment blocks, and a variable number of rows per image.
A vision-capable LLM can look at the table structure the way a human does
and return clean, row-accurate JSON - which is what we need to build the
Excel file correctly.
"""

import base64
import json
import mimetypes
import os
import time
from dataclasses import dataclass, field

# Provider selection: "groq" or "gemini"
PROVIDER = os.environ.get("LLM_PROVIDER", "groq").lower()

# Llama 4 Scout is NOT a reasoning model, so it answers directly with no
# <think> block to worry about - more reliable for this task than Qwen.
# Qwen (qwen/qwen3.6-27b) also works but is a reasoning model; see the
# reasoning_effort/reasoning_format handling below if you switch to it.
GROQ_MODEL = os.environ.get("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")

MAX_RETRIES = 3
RETRY_BASE_DELAY_SECONDS = 2

EXTRACTION_PROMPT = """You are looking at a screenshot of a spreadsheet/table with exactly
three columns: "Category", "SubCategory", and "COMMENTS".

The image may contain ONE row or MULTIPLE rows stacked vertically. Rows are
separated by a thin horizontal divider line running the full width of the
table. Category and SubCategory are usually short and appear near the TOP of
each row's vertical span; the COMMENTS text for that same row can be much
longer and fills the rest of the vertical space down to the next divider
line (or the bottom of the image, for the last row).

CRITICAL - row boundaries:
- A single row's COMMENTS text is everything between the divider line above
  it and the divider line below it, even if that is many lines/paragraphs
  long (IDs, "Routes to...", "Verified HIPAA", "Issue:", "Action:",
  "Reason:", "Resolution:", "Result:", etc. can all belong to ONE row).
- Do NOT split one row's comment block into two separate JSON objects.
- Do NOT drop, skip, or summarize any line inside a row's comment block,
  even short lines like an ID/UUID or "Routes to Auto Close" near the top.
- Do NOT let text from one row leak into the next row's comments.
- Before finalizing, re-check each row's comments against the image and
  make sure nothing between its top and bottom divider lines was missed.

For each row, return:
- "category": the exact text in the Category column (empty string if blank)
- "subcategory": the exact text in the SubCategory column (empty string if blank)
- "comments": the COMPLETE exact text in the COMMENTS column for that row,
  preserving line breaks as "\\n" and preserving the text exactly as written
  (including IDs, UUIDs, names, dates, bullet points "-", and blank lines
  between paragraphs).

Do NOT summarize, shorten, or reword the comments. Copy them verbatim,
character for character, including any typos.

Return ONLY a JSON array, with no markdown code fences and no extra
commentary, in this exact shape:

[
  {"category": "...", "subcategory": "...", "comments": "..."},
  {"category": "...", "subcategory": "...", "comments": "..."}
]

If the image contains only one row, return an array with one object.
"""


@dataclass
class ExtractedRow:
    category: str = ""
    subcategory: str = ""
    comments: str = ""
    source_file: str = field(default="")


def _encode_image(path: str) -> tuple[str, str]:
    """Return (base64_data, media_type) for a local image file."""
    media_type, _ = mimetypes.guess_type(path)
    if media_type not in ("image/png", "image/jpeg", "image/webp", "image/gif"):
        media_type = "image/png"
    with open(path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode("utf-8")
    return data, media_type


def _clean_json_text(raw_text: str) -> str:
    raw_text = raw_text.strip()

    # Some reasoning models (e.g. Qwen3 on Groq) can leak a <think>...</think>
    # block into the content even when reasoning is requested hidden/none.
    # Strip it defensively, then take whatever comes after it.
    if "<think>" in raw_text:
        if "</think>" in raw_text:
            raw_text = raw_text.split("</think>", 1)[1].strip()
        else:
            # Reasoning was cut off before finishing and no JSON follows -
            # nothing usable to parse.
            raise ValueError(
                "Model response was cut off mid-reasoning before producing JSON. "
                "Try increasing max_completion_tokens or disabling reasoning."
            )

    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`")
        if raw_text.lower().startswith("json"):
            raw_text = raw_text[4:]
        raw_text = raw_text.strip()

    # If there's still stray text before/after the array, extract just the
    # [...] portion.
    start = raw_text.find("[")
    end = raw_text.rfind("]")
    if start != -1 and end != -1 and end > start:
        raw_text = raw_text[start : end + 1]

    return raw_text


def _parse_rows(raw_text: str, source_file: str) -> list[ExtractedRow]:
    cleaned = _clean_json_text(raw_text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Could not parse model output as JSON for {source_file}: {e}\nRaw output:\n{raw_text}"
        )
    rows = []
    for item in parsed:
        rows.append(
            ExtractedRow(
                category=item.get("category", ""),
                subcategory=item.get("subcategory", ""),
                comments=item.get("comments", ""),
                source_file=source_file,
            )
        )
    return rows


def _with_retries(func, *args, **kwargs):
    """Retry a provider call on transient errors (503, rate limits, timeouts)."""
    last_error = None
    for attempt in range(MAX_RETRIES):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            last_error = e
            msg = str(e).lower()
            transient = any(
                s in msg
                for s in ["503", "unavailable", "rate limit", "429", "timeout", "connection", "overloaded"]
            )
            if not transient or attempt == MAX_RETRIES - 1:
                raise
            delay = RETRY_BASE_DELAY_SECONDS * (2**attempt)
            time.sleep(delay)
    raise last_error  # pragma: no cover


# --------------------------------------------------------------------------
# Groq backend
# --------------------------------------------------------------------------
def _extract_with_groq(path: str, api_key: str | None, model: str) -> list[ExtractedRow]:
    from groq import Groq

    client = Groq(api_key=api_key or os.environ.get("GROQ_API_KEY"))
    image_b64, media_type = _encode_image(path)

    # qwen3.x models on Groq are reasoning models: by default they think out
    # loud in a <think>...</think> block before answering, which can eat the
    # whole token budget on a busy image and cut off before any JSON is
    # produced. Ask for reasoning to be turned off / hidden so the response
    # is just the JSON we asked for. Llama models don't need this.
    extra_kwargs = {}
    if "qwen" in model.lower():
        extra_kwargs["reasoning_effort"] = "none"
        extra_kwargs["reasoning_format"] = "hidden"

    def _call():
        return client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": EXTRACTION_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{media_type};base64,{image_b64}"},
                        },
                    ],
                }
            ],
            temperature=0,
            max_completion_tokens=8000,
            **extra_kwargs,
        )

    completion = _with_retries(_call)
    raw_text = completion.choices[0].message.content
    return _parse_rows(raw_text, os.path.basename(path))


# --------------------------------------------------------------------------
# Gemini backend
# --------------------------------------------------------------------------
def _extract_with_gemini(path: str, api_key: str | None, model: str) -> list[ExtractedRow]:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key or os.environ.get("GEMINI_API_KEY"))
    image_b64, media_type = _encode_image(path)
    image_bytes = base64.standard_b64decode(image_b64)

    def _call():
        return client.models.generate_content(
            model=model,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=media_type),
                EXTRACTION_PROMPT,
            ],
            config=types.GenerateContentConfig(temperature=0),
        )

    response = _with_retries(_call)
    raw_text = response.text
    return _parse_rows(raw_text, os.path.basename(path))


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------
def extract_rows_from_image(
    path: str,
    provider: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
) -> list[ExtractedRow]:
    """
    Send a single image to the chosen vision LLM and return a list of
    ExtractedRow objects (one per row found in the screenshot).

    provider: "groq" or "gemini". Defaults to LLM_PROVIDER env var, or "groq".
    api_key: overrides GROQ_API_KEY / GEMINI_API_KEY env vars.
    model: overrides the default model for the chosen provider.
    """
    provider = (provider or PROVIDER).lower()
    if provider == "groq":
        return _extract_with_groq(path, api_key, model or GROQ_MODEL)
    elif provider == "gemini":
        return _extract_with_gemini(path, api_key, model or GEMINI_MODEL)
    else:
        raise ValueError(f"Unknown provider '{provider}'. Use 'groq' or 'gemini'.")


def extract_rows_from_images(
    paths: list[str],
    provider: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
) -> list[ExtractedRow]:
    """Run extraction over multiple images and return all rows, in order."""
    all_rows: list[ExtractedRow] = []
    for path in paths:
        all_rows.extend(extract_rows_from_image(path, provider=provider, api_key=api_key, model=model))
    return all_rows