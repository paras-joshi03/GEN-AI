# LearnAdapt Phase 1 — reliability build

This release focuses on the existing local RAG learning pipeline, not Phase 2 agentic features.

## Changes
- Learner answer streaming now buffers complete lines, rejects common planning/instruction text, stops after the first Takeaway section and prevents repeated drafts.
- Default Ollama generation budget is 650 tokens (overridable via OLLAMA_ANSWER_TOKENS); answer length is bounded by OLLAMA_VISIBLE_WORDS (default 420).
- Added regression tests for repeated reasoning and instruction leakage, including fragmented model output.
- Existing quiz, mastery, ingestion and chunk-size benchmark behavior retained.

## Known limitations
- The answer filter is heuristic; an unpredictable model may still produce an incomplete or incorrect answer. There is no guarantee of reasoning-free output from a generative model.
- The current benchmark reports retrieval proxies, not RAGAS faithfulness.
- LangGraph multi-agent orchestration and RAGAS remain Phase 2 work.
- Docker configuration exists but was not run in this environment.
- Real Ollama qwen3:4b inference and browser E2E were not available here. Tests use mocks.

## Windows PowerShell
```
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
ollama list
python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
```
Visit http://127.0.0.1:8000 and test upload, Learn, Quiz, Progress, and Benchmarks.
