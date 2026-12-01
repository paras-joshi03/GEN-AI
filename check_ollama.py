from core.llm_service import LLMService
llm = LLMService()
print(llm.status)
if not llm.available:
    raise SystemExit("Ollama/model not ready. Run: ollama pull qwen3:4b")
print("Configured model ready:", llm.model)
