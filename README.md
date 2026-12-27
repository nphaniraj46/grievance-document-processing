# AI-Powered Document Processing and Grievance Classification System

**Fictional examples only. Never enter real grievances, Aadhaar details, identity documents or personal information.** There is no automatic redaction. Hosted processing is not private. Session data is ephemeral.

## Portfolio demo

| | Standalone demo | Local workflow |
| --- | --- | --- |
| Entry point | `streamlit_app.py` | `dashboard.py` and `api.py` |
| Input | Four bundled PNGs or invented text up to 600 characters | PNG/JPEG uploads or manual text |
| Processing | Direct Python calls inside Streamlit | Loopback FastAPI service |
| Review | One case in session memory | SQLite queue and trends |
| Summary | Extractive only | Extractive by default, optional per-case external request |

Select Willow Court, run OCR, compare the draft with the page and classify it. Confirm or override the prediction. Try typing “Our electricity supply stops every evening.” to see how the prediction changes. Clear the session afterward.

The standalone app shares only a model trained on the synthetic CSV. It never caches visitor text or writes cases to disk. Drafts, predictions and decisions belong to one Streamlit session and can disappear on reload, disconnect or restart. Changing the sample or clearing the session discards the case. Text reaches the hosting service. Session isolation cannot guarantee confidentiality or control platform logs, memory retention or browser history.

Only bundled images go to OpenCV and Tesseract. The OCR wrapper cleans up temporary files after success and handled failures. A process crash may interrupt cleanup. Text entry works if OCR is unavailable. The standalone app does not import the API, SQLite store or LLM client and has no external summary action even if credentials exist.

### Preview and future deployment

Preview from the project root with the existing Windows environment.

```powershell
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

1. After publication is authorized, review the Git file list and publish the reviewed branch to GitHub. Keep the four PNGs, CSV and `.streamlit/config.toml`. Never upload the entire working directory.
2. In Streamlit Community Cloud create an app from the repository, choose `main` and set the entry point to `streamlit_app.py`. Target Python 3.12 if offered. Leave secrets empty. No Uvicorn process or custom port is needed.
3. Root `requirements.txt` supplies Streamlit, headless OpenCV and the common Python stack. Root `packages.txt` requests Linux `tesseract-ocr` and `tesseract-ocr-eng`. Linux should find `tesseract` on PATH. Do not use the Windows wheel lock or configure a Windows path on Linux.
4. After deployment check build logs, run all four samples and compare two independent browser sessions. Verify that neither sees the other’s draft or review. Check reset and the text-only path before sharing.

The Linux build and current hosting options have not been verified online. Dependency ranges are not a tested Linux lock. The platform controls its own bind address. For local use explicitly supply `--server.address 127.0.0.1` as shown.

### Offline verification

Run `python -B -m unittest -v test_hosted test_dashboard test_demo` from the local development environment. **17 tests passed with zero failures or skips** on Windows using installed packages. Coverage included real sample OCR, simulated engine failure and temporary file cleanup, two independent AppTest sessions, review, reset, validation, manual fallback and local workflow tests using in-process or mocked HTTP. Hosted tests guarded against HTTPX requests and SQLite connections. No server was started for this run. The live loopback test is separate. Community Cloud, Linux wheels, browser rendering and concurrent hosted traffic remain untested.

## Local FastAPI workflow

1. Start both processes below and open [Grievance desk](http://127.0.0.1:8501).
2. In **New grievance**, select `samples/water.png` and click **Extract text and replace draft**. Compare the draft with the source and correct any OCR mistakes. To try the text path without OCR, type “Our drinking water supply stopped yesterday. Please restore service in Willow Court.”
3. Click **Classify and save**. Open **Review queue** and select the case number. Check the full text, summary, predicted label and score. Confirm a category or override it, optionally add notes and save. Use **Other** for an unsupported issue.
4. Try the remaining sample pages. Filter the queue by pending status, score or category. **Trends** shows daily intake, current categories and override count. Review decisions change the category counts but preserve predictions.

## Interview walkthrough

“I built a local review desk for fictional complaints. OpenCV separates text from the page background. Tesseract reads the words, and a person can fix recognition errors before saving. TF-IDF weights informative words and pairs of words, and logistic regression scores four categories. The dashboard shows the prediction alongside the original text so a reviewer can correct it. SQLite preserves both decisions. In my small evaluation, two road complaints were mistaken for sanitation, which is why I show the reviewer the full text.”

### A two-minute demo

1. Upload `samples/water.png` and extract the text. Point out the difference between the page preview and the editable draft. Add “The issue continues today.” on a new line. This tests that an edit survives saving.
2. Save and open the case in **Review queue**. The tested draft scored 82.86% for Water. That score describes the classifier's preference among four categories. It says nothing about OCR accuracy. The short summary leaves out the final sentence, so read the full text before deciding.
3. To demonstrate a correction, choose **Other** with the note “Demo override”. Filter by **Reviewed** and show how **Trends** changes. The original Water prediction remains visible. Restore Water after the demonstration.
4. For a second example, type “xyzxyz”. The vectorizer finds no known words and the app returns **Unclassified**. Explain why the reviewer still needs to handle complaints outside the training vocabulary.
5. Close by distinguishing the four clean demo pages from the separate 12-row evaluation. A useful next experiment would measure OCR errors on noisy fictional scans and compare downstream classification before and after human corrections.

## Windows setup and compatibility

This workspace has a project-local Python 3.14.10 environment and a local setting for the installed Tesseract engine. Run PowerShell from this directory. No activation or PATH edit is needed. The tests include a temporary loopback server and use fictional data.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip check
& $py -B -m unittest -v
& $py -B train.py
```

For a new local development environment use `python -m pip install -r requirements-local.txt` inside a virtual environment. It includes the common stack plus FastAPI, Uvicorn, Pydantic and HTTPX. The original Windows environment used 50 binary wheels. `windows-314.lock` records their versions and SHA-256 hashes for Windows x64 only.

To recreate the environment in a fresh copy without a .venv, use the following commands. The initial install used requirements.txt. The generated lock has not been reinstalled independently. These steps require access to PyPI.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip --isolated --disable-pip-version-check install --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r windows-314.lock
```

### Windows Security and dashboard compatibility

The first run failed when Streamlit's bar chart imported Altair, which loaded jsonschema and referencing. Windows Application Control blocked `rpds.cp314-win_amd64.pyd` because Windows could not confirm its publisher. A successful pip check only verifies package dependency compatibility. It cannot verify whether Windows will allow a native module to load.

The dashboard now renders category and daily shares with native Streamlit progress bars and explicit counts. The dashboard test checks both bars. The blocked module is still installed and Windows protections remain unchanged. Other features importing rpds, including Altair charts, may still fail on this machine. Do not disable protection or unblock the file.

### Tesseract configuration and Windows Security

The API and OCR tests use `TESSERACT_CMD` if set, then the single executable path in `runtime/tesseract-path.txt` (UTF-8, ignored by Git), then the command on PATH. This workspace already has the local file. Only use a trusted executable. To configure another checkout with the same current-user installation layout, run these commands in the API terminal. Adjust the directory for a different installation.

```powershell
$env:TESSERACT_CMD = Read-Host 'Full path to the installed tesseract.exe'
& $env:TESSERACT_CMD --list-langs
```

The installed executable reported **5.5.6.20261219** and listed **eng** and **osd**. The OCR path uses English, single-block segmentation (`--psm 6`). It does not use orientation detection. The [official installer](https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.6) was unsigned. Its previously verified SHA-256 was `094084a2c183be3b2d834ae5e15a942ebb85695ea164b1364e50d650c931d7e8`. Keep Tesseract in its own dedicated directory because its uninstaller can remove that entire directory.

Windows Code Integrity events **3077 and 3033** recorded Tesseract being denied permission to load `libcurl-4.dll`. The version command exited successfully, and the local PNG OCR tests below passed with the existing policy. This verifies the tested local workflow only. The blocked DLL remains unavailable and Windows may display a warning. No URL input, network features or other libcurl-dependent behavior was tested. Leave the protections in place. If local OCR stops working, check the configured path and English data, then use manual entry and seek an administrator's review of the event.

### Start locally

In terminal 1, start the API. Leave both LLM variables unset for a local-only demo.

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

In terminal 2, from the same folder, start the dashboard.

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8501
```

Keep both terminals open. Stop each with Ctrl+C. Check terminal 1 for import errors, port conflicts or database write errors. After a timeout, refresh the queue before retrying a save to avoid duplicates.

## Local design and data handling

- Streamlit passes an explicitly selected PNG or JPEG to the loopback FastAPI `POST /ocr` route as base64 JSON. Limit each file to 5 MiB and 12 megapixels. Pillow checks format and orientation. OpenCV blurs grayscale pixels and applies Otsu thresholding. Tesseract reads one English block with a 20-second timeout. The wrapper may use temporary local files. No image is stored in SQLite.
- The reviewer edits the OCR output before saving. Selecting another upload does not replace the draft until extraction. `POST /cases` accepts up to 6,000 characters. Unicode normalization, punctuation filtering and whitespace cleanup feed word unigram/bigram TF-IDF and logistic regression. A local summary takes the first two sentences or lines of at least four words, falling back to cleaned text, capped at 280 characters.
- SQLite stores the submitted text, source, original prediction, score, summary and method, timestamps, latest review and notes in `runtime/cases.sqlite3`. `GET /cases` returns all records. `POST /cases/{id}/review` replaces the latest decision. Reviews never retrain the model. For a fresh demo, stop the API and move the database to a backup location inside the workspace.
- All cases start pending. The 55% flag is a display heuristic. Scores are uncalibrated model probabilities, unrelated to OCR quality. No vocabulary overlap yields **Unclassified** with a zero sentinel. Ambiguous complaints can still score highly.

### Optional external summary for the local API only

Leave `LLM_API_KEY` and `LLM_MODEL` unset for local use. To enable the control, supply both through the backend process environment using your own secret management and a compatible OpenAI Chat Completions model. Never commit credentials. No dotenv file is loaded.

Configuration alone sends nothing. For each request, inspect the saved case, expand **Optional external summary**, check the case-specific consent box and press **Send text to OpenAI**. The backend requires JSON boolean `consent=true` on `POST /cases/{id}/summary`. The request includes the full saved text, a summarization instruction and model options. Images, review notes and other records are excluded. Provider costs and data retention may apply. A timeout does not prove the provider received nothing. Missing configuration, HTTP errors, timeouts or invalid responses produce a local summary. A new request replaces the previous summary. Verify generated statements against the original text.

## Training, evaluation and tests

Run `python train.py` using the chosen environment. It prints and writes `runtime/evaluation.json` with class metrics, macro and weighted averages and a confusion matrix (true rows, predicted columns in the reported label order). The 48 hand-written English examples in `data/grievances.csv` have 12 rows each for Electricity, Roads, Sanitation and Water. A stratified split with seed 42 reserves three examples per class. Vocabulary, IDF and classifier are fitted only on the other 36 examples. The API independently fits all 48 at startup. No serialized model is required.

On the inspected Python 3.14.10 environment, the text-only evaluation classified **10 of 12** held-out examples correctly (83.33% accuracy, macro F1 0.8125). Two Roads examples were predicted as Sanitation. This tiny split shares wording with training data and does not measure OCR quality, real-world performance or generalization to other languages.

### Earlier local integration run on 27 December 2026

**14 tests passed, 0 failed, 0 skipped** with the project-local path file and no environment override. Dependency checks passed. To repeat just the real OCR and dashboard integration checks, run `.\.venv\Scripts\python.exe -B -m unittest -v test_demo.Core.test_real_ocr test_local_flow`. Check skip counts if Tesseract is unavailable.

`test_local_flow.py` drives Streamlit AppTest widgets against a real Uvicorn/FastAPI process running in a background thread on a temporary 127.0.0.1 port. The dashboard uses `GRIEVANCE_API_PORT` for that test and defaults to 8000. Every OCR result matched the source text from `samples.ps1` after whitespace normalization. The water draft was edited after comparison and before classification.

| Fictional page | Predicted category | Model score |
| --- | --- | ---: |
| electricity.png | Electricity | 82.99% |
| roads.png | Roads | 79.06% |
| sanitation.png | Sanitation | 72.60% |
| water.png with extra sentence | Water | 82.86% |

The exercise checked invalid-image rejection (HTTP 422), editable OCR, local summary creation, saving, trend bars, a review note and override, the Reviewed filter and persistence after reopening isolated SQLite storage. It shuts down the API and removes its temporary database. These examples are functional checks, not a representative OCR benchmark.

A separate headless Streamlit server returned HTTP 200 for both `/_stcore/health` and `/`. A listener was still present immediately after the launcher exited. Follow-up checks found zero remaining Python listeners or dashboard processes. The interactive flow used AppTest, so actual browser rendering and browser upload transport remain unverified. The live LLM was never called. External responses and timeouts were mocked. The suite emitted a Streamlit bare-mode context warning and a Starlette HTTPX TestClient deprecation warning.

## Scope

Single-page printed English images only. No PDF, handwriting, layout analysis or multilingual support. Poor scans, mixed issues and unfamiliar wording can mislead the classifier. Local summaries may miss later details. SQLite is plaintext, the queue loads all rows, and there is no authentication, audit history, access control or concurrency protection for competing reviews. Any local client able to call the API can submit consent. Keep it on a trusted local machine with fictional inputs. This demo is unsuitable for operational grievance handling.
