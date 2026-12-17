# ThinkRetrieveRAG

ThinkRetrieveRAG is a retrieval-augmented generation (RAG) prototype for asking questions about Turkish legal documents. It combines keyword and semantic search to find the relevant provision, then gives the language model the surrounding section as context.

**Why hybrid search?** Two regulations can use nearly identical wording and even share the same article number without governing the same issue. Semantic search helps match paraphrases; keyword search helps retain exact terms and identifiers. Using both reduces the risk of retrieving the wrong provision.

## How it works

1. **Ingest and index.** Import PDFs, Word documents, Markdown or plain text. Structure-aware chunking retains section headings and, where available, table structure. OpenSearch indexes smaller passages alongside links to their parent sections.
2. **Retrieve and rank.** Search with BM25 and Mursit embeddings. Combine the two result lists with reciprocal rank fusion (RRF). A compatible reranking service can refine the results before the associated parent sections are selected.
3. **Generate an answer.** Send the selected passages to a compatible generation endpoint. The project is configured for Trendyol-LLM-8B-T1 by default. The FastAPI application serves a browser interface and supports streaming responses.
4. **Check the evidence.** An optional LLM-based verifier evaluates whether an answer is supported by the retrieved context. This check does not establish legal correctness, and its score is not a calibrated probability.

```text
Documents → Structure-aware indexing → OpenSearch (BM25 + vector search)
          → Rank fusion → Optional reranking → Parent sections
          → Answer generation → Optional evidence check
```

## Run locally

You need Python, Docker with Compose, access to the configured Hugging Face embedding model, and a compatible answer-generation endpoint. The app runs the embedding model locally; use a CUDA-capable environment for the default GPU configuration, or set `MURSIT_DEVICE=cpu`. Docker Compose starts OpenSearch, not the generation, reranking or verification servers.

From the project directory:

```bash
python -m venv .venv
source .venv/bin/activate   # PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env       # PowerShell: Copy-Item .env.example .env
```

Edit your local `.env` before starting the app. Replace any old endpoint or credential values with your own:

| Setting | What to provide |
| --- | --- |
| `HF_TOKEN` | A Hugging Face token with access to `newmindai/Mursit-Large-TR-Retrieval`. |
| `T1_API_URL`, `T1_API_KEY` | Your compatible generation endpoint and its key, if required. |
| `RERANKER_URL`, `RERANKER_API_KEY` | Optional reranking endpoint and its key, if required. |
| `GLM_API_URL`, `GLM_API_KEY`, `GLM_MODEL` | Optional verification endpoint, key and model. Set `GLM_ENABLED=false` and `VERIFIER_ENABLED=false` when running without it. |

```bash
docker compose up -d
python -m app.create_index
python -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

Open **http://127.0.0.1:8080**, upload a document and ask a question. If you have the clean portfolio snapshot, start with the fictional test document at `examples/synthetic_regulations.txt` and its sample questions at `examples/expected_answers.json`. The two fictional rules both contain an Article 7, but give different answers depending on which document heading you ask about.

**Local development only.** Keep `.env` out of version control, use your own service URLs and credentials, and do not expose the included OpenSearch configuration to the internet. Use synthetic or approved documents when sending context to external services.

## Evaluation and tests

The project includes tooling to benchmark retrieval and answer quality. To inspect retrieval failures, use a reference question set with expected source passages. Measure whether the relevant passage was retrieved separately from whether the final answer was supported by it.

With the project dependencies installed, run:

```bash
python -m tests.test_chunking
python -m tests.test_hybrid
python -m tests.test_bench_metrics
```

| Directory | What’s inside |
| --- | --- |
| `app/chunking/` and `app/documents/` | Document parsing, ingestion and section-aware chunking. |
| `app/retrieval.py` | Hybrid retrieval, rank fusion and parent-context selection. |
| `app/main.py` and `frontend/` | FastAPI endpoints and browser interface. |
| `app/verifier.py` | Optional evidence verification. |
| `tools/` and `tests/` | Benchmark utilities and regression checks. |

ThinkRetrieveRAG is a research and portfolio prototype, not a source of legal advice.
