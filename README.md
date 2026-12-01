# AdaptiTutor — Local RAG Tutor

A FastAPI + HTML/CSS/JavaScript learning prototype using local Ollama `qwen3:4b`, MiniLM sentence embeddings, ChromaDB, and BKT. No paid API keys.

## Windows CMD (Python 3.12)

Extract `AdaptiTutor_FINAL.zip`, open CMD inside the `AdaptiTutor_FINAL` folder, then:

```bat
py -3.12 -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
ollama list
python -m pytest -q
python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Ollama must already be running, and `ollama list` should show `qwen3:4b`. If missing, run `ollama pull qwen3:4b`. Do not reinstall Ollama if already installed.

The first ingestion may download MiniLM weights from Hugging Face once; after caching, inference is local. For fully offline first use, pre-cache the model. Python 3.12 recommended.

## Demonstration

1. Course Material → upload PDF/TXT or paste notes → wait for indexing.
2. Expand **Inspect Indexed Chunks** to show K001, source, pages, topic, and text.
3. Learn → select Tutor/Notes/Bullet Points/To Remember and level → ask a question. Only answer content streams. `[Kxxx]` citations are attached.
4. Concept Quiz → select topic → Generate 3 questions → answer all → Submit Answers.
5. My Progress and Tutor Decisions → inspect BKT mastery and adaptive action.
6. Benchmarks → Run Chunk-Size Evaluation → compare 300/500/800/1000 words, chunk counts and lexical retrieval proxy scores. Download JSON/CSV.

## Notes and limitations

- Only local Ollama `qwen3:4b` is used for generation; `think: false` is sent. Generation latency depends on hardware.
- Chunk diagnostics show actual lengths; default chunking targets 400 words with 50 overlap. Text extraction of scanned PDFs requires OCR (not included).
- Semantic retrieval uses MiniLM embeddings and cosine similarity. ChromaDB is initialized for persistence; NumPy fallback is supported.
- A deterministic planner chooses level from mastery; the explainer uses Ollama streaming; the critic checks citation presence but does **not** independently verify every factual assertion. Quiz-Master runs on demand and retries malformed JSON up to three times.
- Quiz quality still depends on qwen3:4b. Invalid questions are rejected instead of displaying fabricated fallback quizzes.
- Benchmarks use the **same deterministic query set** and lexical retrieval proxy metrics across four chunk configurations. They do NOT measure true LLM faithfulness, answer relevance, or RAGAS. Latency is embedding + retrieval time, not generation latency. No fabricated LLM scores.
- Existing original Streamlit app remains in `app.py` as a reference, but run the new FastAPI entrypoint `app.server:app`.
- Progress, materials, chunks, and conversation are stored locally in `data/` JSON files; quizzes and history survive refresh. Browser page switching hides DOM instead of destroying it.

## Tests

```bat
python -m pytest -q
```

Tests include original v3 regressions plus mocked FastAPI ingestion, answer SSE, response style, reasoning tag suppression, malformed quiz recovery, BKT updates, and frontend structure. Real Ollama inference must be checked on your machine.

## Troubleshooting

- **Ollama offline**: run `ollama list`, check that Ollama is started, and confirm `qwen3:4b` is present.
- **Port in use**: replace `8000` with `8001` in the uvicorn command and browser URL.
- **Slow first upload**: MiniLM weights must be downloaded/cached and embeddings computed.
- **Scanned PDF**: convert to text with OCR before uploading.
- **Quiz generation fails**: qwen3:4b may output invalid JSON; retry after checking model availability.
- **Missing Python 3.12**: `py -0p` lists installed Python versions.

## Local Docker setup (optional)

`docker compose up --build` starts both web and a separate Ollama container. **Important:** this separate Ollama container does NOT automatically inherit models already downloaded by Windows Ollama. Run `docker compose exec ollama ollama pull qwen3:4b` once for the Docker volume. For existing Windows Ollama, the recommended path is the Python venv and `python -m uvicorn app.server:app --host 127.0.0.1 --port 8000`.

## Honest verification scope

The Learn endpoint uses Ollama's `think: false` and a streaming preamble gate. Quiz requests use Ollama JSON format, larger output budget and schema validation with retries. This improves reliability but cannot guarantee a small local model always generates a good quiz. The benchmark reports **retrieval proxies**, not independently validated RAGAS faithfulness. LangGraph orchestration and RAGAS judging are not yet integrated; don't describe them as implemented in a viva. Docker Compose has not been executed in this build environment. Automated tests use mocked Ollama, not actual qwen3:4b inference.

---
## Phase 2 upgrade
Phase 2 preserves the Phase 1 FastAPI/vanilla-JS application and adds a CPU-conscious agent architecture under `app/agents/`, native persistent Chroma retrieval, deterministic grounding checks, latency instrumentation, Ollama warm-model settings, optional RAGAS scaffolding, and host-Ollama-first Docker deployment.

### Recommended Windows setup (Ryzen 5 5625U / 16 GB RAM class)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
ollama list
ollama pull qwen3:4b   # only if it is not already listed
pytest -q
python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000`.

The first embedding-model load can be slower than later requests. For meaningful performance measurements, compare a cold request with repeated warm requests and use the timing data shown after each streamed answer.

### Docker
Reuse host Ollama (recommended on Windows):
```powershell
docker compose up --build
```
Optional containerized Ollama:
```powershell
docker compose -f compose.yaml -f compose.ollama.yaml up --build
```

### Advanced evaluation
Default benchmarks intentionally use lightweight retrieval proxies. Optional RAGAS is not installed by default:
```powershell
pip install -r requirements-advanced.txt
```
RAGAS/local-judge results must only be reported after runtime compatibility succeeds; unavailable metrics remain unavailable rather than being invented.
