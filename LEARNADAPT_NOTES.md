# LearnAdapt: changes and verification

This build patches the existing FastAPI prototype. It is not a fully autonomous LangGraph multi-agent tutor and does not implement RAGAS. The evaluation metrics are **retrieval proxies only**, not LLM-judged faithfulness or answer relevance. No cloud API is used.

## Fixed
- The word-based chunker now enforces maximum chunk sizes, even for one enormous paragraph. For 1807 words with 10% overlap, 300/500/800/1000 produce 7/4/3/2 chunks in the regression fixture.
- Ollama's answer generation budget increases from 650 to 1800 tokens (configurable via `OLLAMA_ANSWER_TOKENS`). Ollama length termination is surfaced as an error instead of silently claiming success.
- The Learn response filter buffers only a short suffix while streaming student-facing text. It continues to reject recognizable planning lines and think tags. The small local model can still generate unexpected planning prose; this is not a mathematical guarantee.
- Benchmark re-chunking uses reconstructed indexed text and stores the shared evaluation questions in `data/benchmark_details.json`. Fake faithfulness/answer relevance proxies are now explicitly null instead of duplicated from retrieval relevance.
- Docker Compose adds a model-pull service. Initial pull can take a long time and requires internet; Docker daemon and model inference were not tested in this environment.
- Quiz logic and BKT are preserved.

## Run on Windows PowerShell
```
py -3.12 -m venv venv
.\\venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
ollama list
python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
```
Or with Docker installed: `docker compose up --build`.

## Verify manually
Upload course material, inspect Kxxx chunks, ask a question, confirm final answer and citations, generate quiz, submit, view mastery, then run benchmark. Browser and real local qwen3 inference must be tested on the user's machine.
