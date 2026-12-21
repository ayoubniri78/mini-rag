# mini-RAG

A minimal **Retrieval-Augmented Generation (RAG)** API built with FastAPI. Upload PDF or TXT documents, split them into chunks, index their embeddings in a vector database, and ask questions answered by an LLM grounded in your own documents.

The project ships with a complete **Docker Compose** setup so `docker compose up` starts the API and its database.

## Features

- **Document ingestion** – upload TXT and PDF files (10 MB limit by default)
- **Text extraction & chunking** – PyMuPDF for PDFs, recursive character splitting with configurable chunk size and overlap
- **Metadata storage** – MongoDB stores projects, assets and chunks
- **Vector search** – embeddings indexed in a local Qdrant vector store
- **Pluggable LLM providers** – Cohere and OpenAI for generation and embeddings
- **Grounded answers** – RAG answers built from the most relevant chunks
- **Multilingual prompts** – English, French and Arabic templates (`en`, `fr`, `ar`)
- **Interactive docs** – Swagger UI at `/docs` and ReDoc at `/redoc`
- **Docker Compose** – API + MongoDB launched with a single command
- **Postman collection** – ready-to-use requests in `src/assets/mini-rag-app.postman_collection.json`

## Architecture

```mermaid
flowchart LR
    U[Client] --> API[FastAPI /api/v1]
    API --> M[(MongoDB<br/>projects, assets, chunks)]
    API --> E[Embedding provider<br/>Cohere / OpenAI]
    E --> Q[(Qdrant<br/>vector index)]
    API --> G[Generation provider<br/>Cohere / OpenAI]
    Q --> G
```

RAG pipeline:

1. **Upload** a document to a project (`POST /api/v1/data/upload/{project_id}`) → file stored under `assets/files/{project_id}` and tracked in MongoDB.
2. **Process** it (`POST /api/v1/data/process/{project_id}`) → text extracted and split into overlapping chunks stored in MongoDB.
3. **Index** the chunks (`POST /api/v1/nlp/index/push/{project_id}`) → each chunk is embedded and upserted into Qdrant.
4. **Search** (`POST /api/v1/nlp/index/search/{project_id}`) or **Answer** (`POST /api/v1/nlp/index/answer/{project_id}`) → semantic retrieval of chunks, optionally followed by an LLM answer using a prompt template.

## Project structure

```text
mini-rag/
├── Dockerfile
├── docker-compose.yml
├── .env.example                 # environment variables for Docker Compose
├── README.md
├── LICENSE
└── src/
    ├── main.py                  # FastAPI app, startup/shutdown wiring
    ├── requirements.txt
    ├── .env.example             # environment variables for local development
    ├── routes/                  # HTTP routers: base, data, nlp
    ├── controllers/             # upload, processing, project and NLP logic
    ├── models/                  # MongoDB models and schemas
    ├── helpers/                 # settings
    ├── stores/
    │   ├── llms/                # Cohere / OpenAI providers + prompt templates
    │   └── vectordb/            # Qdrant provider
    └── assets/
        ├── mini-rag-app.postman_collection.json
        └── files/               # runtime uploads and local Qdrant data (git-ignored)
```

## Quick start with Docker Compose

Requirements: Docker with the Compose plugin.

```bash
# 1. (Recommended) create the Compose environment file and add your API key
cp .env.example .env
# edit .env -> set COHERE_API_KEY (or switch to OPENAI and set OPENAI_API_KEY)

# 2. Build and start the stack
docker compose up --build
```

Services started:

| Service   | Container         | Host access             | Description                                  |
|-----------|-------------------|-------------------------|----------------------------------------------|
| `app`     | `mini-rag-app`    | http://localhost:5000   | FastAPI application                          |
| `mongodb` | `mini-rag-mongodb` | `localhost:27007`       | MongoDB 7 (metadata storage)                 |

- Swagger UI: <http://localhost:5000/docs>
- Health check: <http://localhost:5000/api/v1/health>
- Data persistence: two named volumes, `mongodb_data` (MongoDB) and `mini_rag_data` (uploads + embedded Qdrant index).
- Without a `.env` file the API still starts with default settings; you only need API keys to use the RAG endpoints.

Useful commands:

```bash
docker compose up -d --build     # start in the background
docker compose logs -f app       # follow API logs
docker compose down              # stop the stack (keeps data volumes)
docker compose down -v           # stop and delete all stored data
```

## Local development (without Docker)

Requirements: Python 3.10+ (3.11 recommended) and a running MongoDB instance.

```bash
# Start only MongoDB from the Compose file (available on localhost:27007)
docker compose up -d mongodb

cd src
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env             # set your API keys
uvicorn main:app --reload --host 0.0.0.0 --port 5000
```

`MONGODB_URL` in `src/.env.example` already points to `mongodb://localhost:27007`.

## Configuration

All settings can be provided through environment variables (or a `.env` file). The names `INPUT_DAFAULT_MAX_CHARACTERS`, `GENERATION_DAFAULT_MAX_TOKENS` and `GENERATION_DAFAULT_TEMPERATURE` are kept as-is for compatibility with existing deployments.

| Variable | Default | Description |
|---|---|---|
| `APP_NAME` | `mini-RAG` | Application name |
| `APP_VERSION` | `0.1` | Application version |
| `FILE_ALLOWED_TYPES` | `["text/plain", "application/pdf"]` | Accepted MIME types |
| `FILE_MAX_SIZE` | `10` | Max upload size in MB |
| `FILE_DEFAULT_CHUNK_SIZE` | `512000` | Upload read buffer size in bytes |
| `MONGODB_URL` | `mongodb://localhost:27017` (`mongodb://mongodb:27017` in Compose) | MongoDB connection string |
| `MONGODB_DATABASE` | `mini_rag` | MongoDB database name |
| `GENERATION_BACKEND` | `COHERE` | Generation provider: `COHERE` or `OPENAI` |
| `EMBEDDING_BACKEND` | `COHERE` | Embedding provider: `COHERE` or `OPENAI` |
| `COHERE_API_KEY` | – | Cohere API key |
| `OPENAI_API_KEY` | – | OpenAI API key |
| `OPENAI_API_URL` | – | Optional OpenAI-compatible base URL |
| `GENERATION_MODEL_ID` | `command-a-03-2025` | Generation model id |
| `EMBEDDING_MODEL_ID` | `embed-v4.0` | Embedding model id |
| `EMBEDDING_MODEL_SIZE` | `1536` | Embedding vector dimension (must match the model/index) |
| `INPUT_DAFAULT_MAX_CHARACTERS` | `1536` | Max characters sent to the provider for one text |
| `GENERATION_DAFAULT_MAX_TOKENS` | `1000` | Max generated tokens |
| `GENERATION_DAFAULT_TEMPERATURE` | `0.1` | Sampling temperature |
| `VECTOR_DB_BACKEND` | `QDRANT` | Vector database backend |
| `VECTOR_DB_PATH` | `qdrant_db` | Folder (under `assets/files`) for the embedded Qdrant store |
| `VECTOR_DB_DISTANCE_METHODE` | `cosine` | Distance metric: `cosine` or `dot` |
| `PRIMARY_LANG` | `fr` | Template language: `en`, `fr`, `ar` |
| `DEFAULT_LANG` | `fr` | Fallback template language |

## API

Base URL: `http://localhost:5000/api/v1`

`project_id` must be alphanumeric (for example `demo`, `finance2025`) and is used to isolate documents and vector collections.

| Method | Endpoint | Body | Description |
|---|---|---|---|
| `GET` | `/` | – | App name and version |
| `GET` | `/health` | – | Health check |
| `POST` | `/data/upload/{project_id}` | `multipart/form-data` (`file`) | Upload a TXT or PDF file |
| `POST` | `/data/process/{project_id}` | `{"file_id"?: str, "chunk_size"?: int, "overlap_size"?: int, "do_reset"?: 0\|1}` | Split documents into chunks |
| `POST` | `/nlp/index/push/{project_id}` | `{"do_reset"?: 0\|1}` | Embed chunks and index them in Qdrant |
| `GET` | `/nlp/index/info/{project_id}` | – | Information about the project vector collection |
| `POST` | `/nlp/index/search/{project_id}` | `{"text": str, "limit"?: int}` | Semantic search over indexed chunks |
| `POST` | `/nlp/index/answer/{project_id}` | `{"text": str, "limit"?: int}` | RAG answer grounded in indexed chunks |

### Example workflow

```bash
BASE=http://localhost:5000/api/v1
PROJECT=demo

# 1. Upload a document
curl -X POST "$BASE/data/upload/$PROJECT" -F "file=@./document.pdf"
# -> {"signal":"file_upload_success","file_id":"..."}

# 2. Process all files of the project (or pass "file_id" to process only one)
curl -X POST "$BASE/data/process/$PROJECT" \
  -H "Content-Type: application/json" \
  -d '{"chunk_size": 500, "overlap_size": 50, "do_reset": 1}'

# 3. Embed chunks and index them into the vector database
curl -X POST "$BASE/nlp/index/push/$PROJECT" \
  -H "Content-Type: application/json" \
  -d '{"do_reset": 1}'

# 4. Semantic search
curl -X POST "$BASE/nlp/index/search/$PROJECT" \
  -H "Content-Type: application/json" \
  -d '{"text": "What is the internal policy?", "limit": 5}'

# 5. Ask a question and get an LLM answer
curl -X POST "$BASE/nlp/index/answer/$PROJECT" \
  -H "Content-Type: application/json" \
  -d '{"text": "What is the internal policy?", "limit": 5}'
```

## Tech stack

- **API**: FastAPI, Uvicorn, Pydantic Settings
- **Storage**: MongoDB (Motor / PyMongo)
- **Vector search**: Qdrant (embedded local store)
- **LLMs / embeddings**: Cohere, OpenAI
- **Document processing**: PyMuPDF, LangChain text splitters
- **Containerization**: Docker, Docker Compose

## Postman collection

Import [`src/assets/mini-rag-app.postman_collection.json`](src/assets/mini-rag-app.postman_collection.json) into Postman. It contains requests for every endpoint and uses the variables `base_url` (`http://localhost:5000`) and `project_id` (`demo`).

## Notes and limitations

- The Qdrant store runs in embedded/local mode for simplicity (single API process). For production, run Qdrant as a server and add authentication, TLS, rate limiting and background ingestion jobs.
- Keep `.env` files out of version control; only `.env.example` files are committed.
- Changing `EMBEDDING_MODEL_SIZE` or the embedding model requires re-indexing (`do_reset: 1` on index push).

## License

Licensed under the Apache License 2.0 – see [LICENSE](LICENSE). This project is based on the open-source [mini-rag](https://github.com/bakrianoo/mini-rag) educational project by Abu Bakr, extended with a complete RAG pipeline.
