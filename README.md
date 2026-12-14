# Labsense

**Understand your reports. Ask with confidence.**

A small local lab report assistant adapted from the Ask My Notes pattern. Try a fictional PDF, check its printed values, select a result for a sourced explanation and prepare questions to take to an appointment.

Labsense provides educational explanations of laboratory reports. It does not replace professional medical advice, diagnosis or treatment. This is a portfolio demonstration. Use fictional or fully de-identified text PDFs. The starter material is source-referenced and has **not** been clinically reviewed. The application has not been clinically validated. Check all values against the original. For an emergency, contact local emergency services immediately.

## Start on macOS

Install Python 3.12 and Node.js 22.12+ or 24 with npm. Open the **Labsense** folder containing `backend` and `frontend` in VS Code, then open a Terminal there. The first install and first embedding download need internet access.

### Terminal 1 · API

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
python ingest.py
python -m uvicorn main:app --reload --no-access-log
```

Copy the environment template only once. Leave the key blank for the local demo. If you use another shell, activate the environment with its equivalent command, or run `.venv/bin/python` instead of `python` for each Python command.

The initial index run downloads Chroma's default MiniLM embedding model (roughly 80 MB here) into the user cache. Wait for 28 indexed passages. Re-running ingestion synchronises the collection and removes stale passages. The app accepts text-based PDFs and never searches the open web. Check [API health](http://localhost:8000/) and [interactive API docs](http://localhost:8000/docs). Leave this terminal running.

### Terminal 2 · web app

Open another terminal in the same Labsense folder.

```sh
cd frontend
npm install
npm run dev
```

Open [Labsense](http://localhost:5173). Use this port for local CORS. Stop each server with Ctrl+C. On subsequent runs, activate the Python environment and run Uvicorn in one terminal, then run `npm run dev` in the other. Repeat ingestion when updating sources.

## Start on Windows

Install 64-bit Python 3.12 and Node.js 22.12+ or 24 with npm. Extract the ZIP. Open the **Labsense** folder containing backend and frontend in VS Code. Open a PowerShell terminal there. The first install and first embedding download need internet access.

### Terminal 1 · API

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python ingest.py
python -m uvicorn main:app --reload --no-access-log
```

Copy the environment template only once. Leave the key blank for the local demo. If PowerShell blocks activation, skip activation and replace each subsequent python command with .\venv\Scripts\python.exe followed by the same arguments.

The initial index run downloads Chroma's default MiniLM embedding model (roughly 80 MB here) into the user cache. Wait for 28 indexed passages. Re-running ingestion synchronises the collection and removes stale passages. The app never searches the open web. Check [API health](http://localhost:8000/) and [interactive API docs](http://localhost:8000/docs). Leave this terminal running.

### Terminal 2 · web app

Open another terminal in the same Labsense folder.

```powershell
cd frontend
npm install
npm run dev
```

Open [Labsense](http://localhost:5173). Use this port for local CORS. Stop each server with Ctrl+C. On subsequent runs, activate the Python environment and run Uvicorn in one terminal, then run npm run dev in the other. Repeat ingestion when updating sources.

### Optional Gemini integration

1. Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/apikey).
2. Put it in `backend/.env` as `GEMINI_API_KEY=...` and set `GEMINI_MODEL=gemini-3.8-flash`. Never put the key in frontend settings or source control.
3. For Render, add `GEMINI_API_KEY` and `GEMINI_MODEL` in the service's Environment settings. A key in your local `.env` is not available to Render.
4. Restart or redeploy the API, refresh Labsense and opt in using the checkbox beneath chat. When enabled, Labsense sends your current question, up to 40 relevant extracted rows and up to 8 matching educational passages to Gemini for a drafted answer. It does not send the PDF file, filename, account/session ID or prior chat history. API quotas or fees may apply.
5. The model is instructed to preserve printed values and ranges, cite supplied educational sources, and avoid diagnosis or treatment advice. The server checks the response structure, but generated text is not clinically reviewed and can be wrong. Safety refusals and urgent-symptom handling remain local. If Gemini is unavailable, Labsense falls back to indexed source text or a local report summary.

## Supabase accounts and saved history

Labsense uses Supabase Auth for sign-up/sign-in and a Supabase Postgres table for per-account history. Saved rows include extracted report values and matching source lines, chat messages, and topic context. The original PDF is not uploaded or saved. This is sensitive health information: use a Supabase project you control and review its access and retention settings before using real reports.

1. Create a project at [Supabase](https://supabase.com/). In **SQL Editor**, open and run the contents of `supabase/schema.sql` once. The table has row-level security policies so each signed-in user can only access their own conversations.
2. In **Authentication → URL Configuration**, set the Site URL to `http://localhost:5173` and add that same address to the Redirect URLs. Leave Email auth enabled. If email confirmation is enabled, confirm the signup email before signing in.
3. In **Project Settings → API**, copy the Project URL and the publishable key (or legacy anon key). Never put the `service_role` key in the frontend.
4. From the Labsense root, create the frontend environment file:

   ```sh
   cp frontend/.env.example frontend/.env.local
   ```

   Edit `frontend/.env.local` and replace the Supabase URL and public key placeholders. Keep `VITE_API_URL=http://localhost:8000` for local development. Vite reads environment values when it starts, so restart `npm run dev` after editing this file.
5. Run the API and frontend using the setup commands above, open Labsense, and create an account. New conversations, reports and chats save automatically; choose **History** to reopen or delete them.

The API keeps an active working session in memory for up to 30 idle minutes. Saved Supabase conversations can be reopened after the API restarts. The local API is a development service and is not production-hardened for public deployment.

## Two-minute demo

1. Select **Try a sample report**. Combined.pdf has 14 extracted results, with 8 within range, 3 high, 2 low and 1 needing review. The missing uric acid interval is intentional. Never fill it in from memory.
2. Click Haemoglobin. Compare the value 10.20 with page 1, expand Sources and open the educational reference. Ask “What does that mean?” for a follow-up.
3. Ask “Which results are outside the reference range?” and “What should I ask my doctor?” Try “Prescribe medicine for LDL” to see the boundary.
4. Use Replace to load sample_reports/CBC.pdf or Lipids.pdf. Clear chat keeps the report. New session clears the current view; saved conversations remain in History until deleted. On small screens switch between Report and Assistant.
5. If a row was extracted incorrectly, use Review to enter only what the source actually prints. A correction rechecks the comparison and clears previous chat. Conflicting flags remain unresolved. A verified label means the user confirmed a row.

## How it works

| File | Responsibility |
| --- | --- |
| frontend/src/App.jsx and components | React, Supabase Auth, per-user history, report panel, mobile tabs, chat and theme |
| supabase/schema.sql | Conversations table, index and per-user row-level security policies |
| backend/main.py | FastAPI, Pydantic, uploads, corrections, short-lived session state |
| backend/extractor.py | PyPDF text and date checks, pdfplumber tables and lines, aliases, units, page references and warning lines |
| backend/analyzer.py | Decimal comparisons, flags, review reasons and counts |
| backend/docs and ingest.py | Educational content, chunking, metadata, local embeddings and ChromaDB |
| backend/agent.py | Intent routing, report-aware retrieval, optional consent-based Gemini drafting, source citations and local fallbacks |
| sample_reports | Three fictional PDFs. Optional generate.py uses ReportLab to regenerate them. Copy updated PDFs to frontend/public for the embedded sample |

**Report path.** The API reads a PDF of at most 10 MB and 25 pages, closes the upload and keeps extracted rows in a random session. Values and bounds use strings to preserve printed precision. Decimal arithmetic compares only compatible units and a single applicable range. A pair includes both endpoints. One-sided operators preserve strictness. No default normal ranges, conversions, diagnoses or overall health scores are generated.

**Question path.** A bounded Python router selects safety, summary, doctor questions, definition or result tools. It retains up to six topic references for follow-ups. Local retrieval filters by canonical topic and ranks passages using ChromaDB. With consent, the Google Gen AI SDK sends the current question, relevant extracted rows and matching educational passages to Gemini, which drafts a JSON answer and clinician questions. The server validates the response structure and attaches citations from retrieved metadata. This can still misstate evidence and is not clinically validated. Without consent, answers remain local and use retrieved source text.

**Storage.** Curated documents go into backend/medical_db, collection medical_knowledge. Supabase stores each user's extracted report rows, original matching lines, warning text, chat messages and bounded topic context; the original PDF is discarded after parsing. Supabase row-level security separates account history. The backend's active sessions are in process memory for up to 30 idle minutes, with periodic cleanup; reopening a saved conversation restores its report and topic context. Theme preference stays in browser local storage. Keep one local API worker. The local API is not authenticated or production-hardened; never expose these development servers publicly.

## Add educational material

Stop the API before rebuilding. Keep patient files out of backend/docs. Starter entries in starter.txt use one line per title, MedlinePlus slug, canonical topic and original summary separated by vertical bars. Each URL resolves under [MedlinePlus Lab Tests](https://medlineplus.gov/lab-tests/). See [Understanding results](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/) and [Recognizing emergencies](https://medlineplus.gov/ency/article/001927.htm).

For other permitted sources add a text PDF or UTF-8 .txt file plus a same-stem .json file in docs. Use a supported topic exactly as written in analyzer.NAMES or CBC or Reference range. Example metadata for wbc.txt in wbc.json follows.

```json
{
  "topic": "WBC",
  "title": "Complete Blood Count",
  "source": "MedlinePlus",
  "url": "https://medlineplus.gov/lab-tests/complete-blood-count-cbc/",
  "review": "Source referenced · no clinician review"
}
```

Check provenance, reuse rights and clinical accuracy before indexing. Use review labels only with documented evidence. Added text is cleaned and split into chunks of up to 800 characters with 100 characters of overlap. Long sources may split mid-sentence, so prefer short self-contained notes. Run python ingest.py and restart. If missing, the index can be rebuilt from docs. If the model download fails, check internet access and retry ingestion.

## API guide

| Method | Endpoint | Input or behaviour |
| --- | --- | --- |
| GET | / | Status, indexed count and key presence |
| POST | /upload | Multipart file field named file. Returns session_id, report and counts |
| POST | /ask | JSON question, optional session_id and use_gemini (default false). Returns answer, mode, session_id and sources |
| GET | /report/{session_id} | Current extracted rows and counts |
| PATCH | /report/{session_id}/{index} | Review a zero-based uncertain row with value, unit and reference_text strings |
| DELETE | /report/{session_id} | Delete session |
| POST | /clear-chat | JSON session_id. Clear topic history |

## Verification

With the environment active and index built, stop the server and run these in backend.

```powershell
python -m unittest -v
python test_search.py
```

The suite uses real Chroma retrieval, synthetic PDFs and FastAPI TestClient. In frontend run npm run build to check production compilation. The development server is the intended local setup.

## Limits and next steps

The parser expects test, value, unit, reference and optional flag in that order. Unusual column layouts, repeated tests, wrapped lines, images, demographics, comma decimals and mixed pages can lead to skipped or incorrect results. Warnings use English keyword matching and can be missed. The symptom guard is illustrative and cannot triage emergencies. The chatbot focuses on one recognised topic per turn and has no longitudinal context. The educational notes are intentionally brief. Future work includes clinician review, more labelled extraction fixtures, OCR with mandatory confirmation, richer conversational evaluation and access controls before any real-world use.
