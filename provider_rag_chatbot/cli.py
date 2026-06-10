import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent / "src"))
from src.rag_engine import ProviderRAG

rag = ProviderRAG(data_dir=Path("data"), storage_dir=Path("storage"))
rag.load()

print("Provider Practice RAG Chatbot CLI. Type 'exit' to quit.")
while True:
    q = input("\nQuestion: ").strip()
    if q.lower() in {"exit", "quit"}:
        break
    result = rag.answer(q)
    print("\nAnswer:")
    print(result["answer"])
    print("\nTop sources:")
    for s in result["sources"][:3]:
        print(f"- {s['source']} / {s['section']} score={s['score']:.3f}")
