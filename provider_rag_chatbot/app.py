import sys
from pathlib import Path

import streamlit as st

sys.path.append(str(Path(__file__).parent / "src"))
from src.rag_engine import ProviderRAG

st.set_page_config(page_title="Provider Practice RAG Chatbot", layout="wide")
st.title("Provider Practice RAG Chatbot")
st.caption("Answers questions from the attached Word, Excel, and PowerPoint files.")

rag = ProviderRAG(data_dir=Path("data"), storage_dir=Path("storage"))
rag.load()

with st.sidebar:
    st.header("Settings")
    k = st.slider("Retrieved chunks", min_value=3, max_value=12, value=6)
    use_llm = st.checkbox("Use OpenAI if API key is configured", value=True)
    st.markdown("Sample questions:")
    st.code("What is the Office Name for Provider ID P-203?")
    st.code("Which Providers work at the office managed by Zorblax_Prime?")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

question = st.chat_input("Ask a question about providers, offices, schedules, departments, or documentation")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    result = rag.answer(question, k=k, use_llm=use_llm)
    answer = result["answer"]
    with st.chat_message("assistant"):
        st.markdown(answer)
        with st.expander("Sources used"):
            for i, src in enumerate(result["sources"], start=1):
                st.markdown(f"**{i}. {src['source']} / {src['section']}** — score `{src['score']:.3f}`")
                st.write(src["text"][:1200])
    st.session_state.messages.append({"role": "assistant", "content": answer})
