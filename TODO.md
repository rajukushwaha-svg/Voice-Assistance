# VoiceBot Python-Only Streamlit Refactor TODO (Approved: Pure Python, no JS)

## Pending Steps (0/8)
- [ ] Step 1: Update backend/requirements.txt (+ pydantic-settings, streamlit)

- [ ] Step 2: Fix backend/config.py (pydantic v2 BaseSettings import)

- [ ] Step 3: Fix backend/ai/evaluator.py (OpenAI client update, import fix)

- [ ] Step 4: Create backend/streamlit_app.py (Streamlit UI: start interview, text/STT input, eval, TTS, DB)

- [ ] Step 5: Update README.md (Python-only: streamlit run)

- [ ] Step 6: Delete frontend/ directory

- [ ] Step 7: Reinstall deps: cd backend && venv\\Scripts\\activate && pip install -r requirements.txt

- [ ] Step 8: Test: streamlit run backend/streamlit_app.py (localhost:8501)

## Run Command (after complete):
cd backend
venv\Scripts\activate
set OPENAI_API_KEY=your_openai_api_key_here
streamlit run streamlit_app.py

## Completed (Previous Non-Docker Refactor)
All prior steps [x] done.

