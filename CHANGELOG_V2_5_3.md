# V2.5.3 Fast — UI response and stacked metadata

## Changes
- `app.py`: explicit progress state at analysis start and before OCR/preview; record model, recognition, metadata, preview and total server-side elapsed time. Diagnostic tables are opt-in. Store pre-encoded preview bytes instead of the RGB array.
- `ocr_recovery.py`: resize preview to a maximum side of 900 px before drawing scaled OCR boxes; JPEG encode once. Recognition uses the unchanged OCR input resolution and pass configuration.
- `metadata_extractor.py`: allow spaced uppercase headings to be uncertain author candidates under the existing large-heading layout conditions; detect two stacked Latin name rows above a nearby translator credit and separated from a later title block; permit moderately wider gaps in established narrow stacked titles.
- `keywords.py`: include the new author evidence in the existing single-query flow, without claiming a confirmed author.

## Update
Copy these four Python files over the corresponding V2.5.2 files. Keep venv, .env and the existing launcher. No new dependencies. Restart Streamlit. The optional test file belongs in tests/.

## Validation and limits
56 non-UI unit tests passed (52 existing, 4 new); Python compilation passed. Streamlit AppTest could not be run in this environment because Streamlit is not installed. The new metadata tests use transcribed text and approximate/synthetic geometry based on screenshots, not original PaddleOCR coordinates. No live OCR/Serper or Windows/browser latency benchmark was performed. Timings measure server processing after the button event reaches the analysis branch, not upload or browser/network latency. Preview resizing trades a little display resolution for smaller payload; OCR resolution remains unchanged. New layout heuristics may still misclassify unusual covers. Raw OCR errors such as rcr remain intact. No changes to one-query default, cache, or corpus-free operation.
