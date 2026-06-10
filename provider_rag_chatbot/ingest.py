from pathlib import Path
from src.rag_engine import ProviderRAG

if __name__ == "__main__":
    rag = ProviderRAG(data_dir=Path("data"), storage_dir=Path("storage"))
    rag.build()
    print(f"Built index with {len(rag.chunks)} chunks.")
    print("Index saved to storage/tfidf_index.joblib")
