from __future__ import annotations

from pathlib import Path
from typing import Any
import json
import os

import joblib
from dotenv import load_dotenv
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .parsers import load_all, DocumentChunk
from .structured_qa import answer_structured


class ProviderRAG:
    def __init__(self, data_dir: str | Path = "data", storage_dir: str | Path = "storage"):
        self.data_dir = Path(data_dir)
        self.storage_dir = Path(storage_dir)
        self.index_path = self.storage_dir / "tfidf_index.joblib"
        self.chunks: list[dict[str, Any]] = []
        self.vectorizer: TfidfVectorizer | None = None
        self.matrix = None

    def build(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        parsed = load_all(self.data_dir)
        self.chunks = [{"text": c.text, "source": c.source, "section": c.section, "metadata": c.metadata} for c in parsed]
        if not self.chunks:
            raise RuntimeError(f"No supported files found in {self.data_dir.resolve()}")

        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=50000)
        self.matrix = self.vectorizer.fit_transform([c["text"] for c in self.chunks])
        joblib.dump({"vectorizer": self.vectorizer, "matrix": self.matrix, "chunks": self.chunks}, self.index_path)

    def load(self) -> None:
        if not self.index_path.exists():
            self.build()
            return
        obj = joblib.load(self.index_path)
        self.vectorizer = obj["vectorizer"]
        self.matrix = obj["matrix"]
        self.chunks = obj["chunks"]

    def retrieve(self, question: str, k: int = 6) -> list[dict[str, Any]]:
        if self.vectorizer is None or self.matrix is None:
            self.load()
        q_vec = self.vectorizer.transform([question])
        sims = cosine_similarity(q_vec, self.matrix).ravel()
        top_idx = sims.argsort()[::-1][:k]
        results = []
        for idx in top_idx:
            item = dict(self.chunks[int(idx)])
            item["score"] = float(sims[int(idx)])
            results.append(item)
        return results

    def answer(self, question: str, k: int = 6, use_llm: bool = True) -> dict[str, Any]:
        # 1) Exact structured lookup, best for provider/office questions.
        structured = answer_structured(question, self.data_dir)
        retrieved = self.retrieve(question, k=k)
        if structured:
            return {"answer": structured, "mode": "structured_lookup", "sources": retrieved}

        # 2) RAG retrieval plus optional LLM generation.
        context = "\n\n---\n\n".join(
            f"Source: {r['source']} | Section: {r['section']} | Score: {r['score']:.3f}\n{r['text']}"
            for r in retrieved
        )
        prompt = f"""
You are a helpful practice/provider documentation assistant.
Answer using only the context below. If the answer is not present, say you do not know based on the provided documents.
Be concise and include source names when useful.

Question: {question}

Context:
{context}
""".strip()

        llm_answer = None
        if use_llm:
            load_dotenv()
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key:
                try:
                    from openai import OpenAI
                    client = OpenAI(api_key=api_key)
                    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
                    resp = client.chat.completions.create(
                        model=model,
                        messages=[{"role": "user", "content": prompt}],
                        temperature=0.0,
                    )
                    llm_answer = resp.choices[0].message.content
                except Exception as exc:
                    llm_answer = f"LLM call failed, returning retrieved context instead. Error: {exc}"

        if not llm_answer:
            llm_answer = "I found these relevant excerpts:\n\n" + "\n\n".join(
                f"[{i+1}] {r['source']} / {r['section']}: {r['text']}"
                for i, r in enumerate(retrieved)
            )
        return {"answer": llm_answer, "mode": "rag", "sources": retrieved}
