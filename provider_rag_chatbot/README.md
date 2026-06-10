# Provider Practice RAG Chatbot

This project builds a chatbot over the attached practice/provider content:

- `doc_pract.docx`
- `excel_pract.xlsx`
- `ppt_pract.pptx`

It uses a **hybrid RAG design**:

1. **Structured lookup layer** for high-precision provider/office/manager questions.
2. **RAG retrieval layer** over all Word, Excel, and PowerPoint text.
3. **Optional OpenAI answer generation** if `OPENAI_API_KEY` is configured.
4. If no API key is present, the app still works and returns grounded retrieved excerpts.

## Why hybrid RAG?

The sample questions are not just semantic questions; they require joins across provider and office tables:

- Provider ID -> Primary Node/Department -> Office Name
- Clinic Manager -> Office/Department -> Providers

A plain vector search chatbot may retrieve the right rows but still answer inconsistently. The structured layer makes those exact questions reliable, while the RAG layer handles general documentation questions.

## Setup

```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Optional LLM setup:

```bash
cp .env.example .env
# edit .env and add OPENAI_API_KEY
```

## Build the index

```bash
python ingest.py
```

## Run Streamlit chatbot

```bash
streamlit run app.py
```

## Run CLI chatbot

```bash
python cli.py
```

## Expected sample answers

### Question 1

```text
What is the Office Name for Provider ID P-203?
```

Expected answer:

```text
Provider ID P-203 (KRESS, KAELEN) is associated with office: Apex Pediatric Pulse.
```

### Question 2

```text
Which Providers work at the office managed by Zorblax_Prime?
```

Expected answer may include providers associated with the matching office/department. Depending on whether the answer comes from the compact Word directory or the larger Excel workbook, it can include:

```text
ZALOR, THADDEUS; KRESS, KAELEN; BROOKE, ORION; VEX, DARION; SOL, JAXON; VOX, EVANGELINE
```

The source office is:

```text
Aether Primary Care, managed by Zorblax Prime
```

## Project layout

```text
provider_rag_chatbot/
  app.py                  # Streamlit chatbot
  cli.py                  # command-line chatbot
  ingest.py               # builds retrieval index
  requirements.txt
  .env.example
  data/                   # source files
  storage/                # generated index
  src/
    parsers.py            # DOCX/XLSX/PPTX parsing
    rag_engine.py         # retrieval + optional OpenAI generation
    structured_qa.py      # deterministic table-aware lookup
```

## Notes for production improvement

For a real enterprise deployment, replace the local TF-IDF retriever with one of these:

- Snowflake Cortex Search
- OpenAI embeddings + FAISS
- Azure AI Search
- Chroma / Qdrant / Pinecone

Also add:

- role-based access control
- source document citations with row/sheet/table IDs
- scheduled re-indexing
- evaluation test set
- audit logging
