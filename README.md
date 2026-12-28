# MedPulse

MedPulse is a full-stack educational prototype for lab-metric lookup and health fact-checking. A Flutter app talks to two backends: FastAPI (a LangGraph pipeline with a locally fine-tuned Gemma-3 model, PostgreSQL retrieval, and Gemini summaries) and Flask (authentication, drug and pharmacy data, bookmarks). PostgreSQL with pgvector stores the data, and Redis handles caching, rate limits, and token revocation. It is not a medical device and has not been clinically validated.

## Highlights

* **LangGraph State Machine**: Orchestrates a regex-based prompt-injection check, entity extraction with the fine-tuned model, one retry when the output is invalid, retrieval, and Gemini summary generation.
* **Constrained Decoding with Gemma-3**: Gemma-3-4b-it is fine-tuned with LoRA, quantized to GGUF (Q4_K_M), and constrained by a llama.cpp JSON grammar. Output that reaches the token limit can still be incomplete, so it is parsed defensively.
* **Two-Tier Lab Metric Retrieval**: Known aliases (e.g., WBC, K+) are mapped to 20 canonical metrics and matched exactly in SQL. Known tests outside the 20 (e.g., HbA1c) are skipped, and anything left goes to hybrid search: pgvector and PostgreSQL full-text results are ranked with Reciprocal Rank Fusion (RRF) and accepted only at a cosine similarity of at least 0.50.
* **Hybrid Fact-Checking**: Searches 12,278 PUBHEALTH claims with all-MiniLM-L6-v2 embeddings (pgvector, IVFFlat index) and full-text search, fused with RRF and filtered at a cosine similarity of at least 0.45. Gemini then summarizes the matched record.
* **Educational-Use Prompting**: The synthesis prompt asks Gemini to describe values against the reference range in general terms and not to attribute a disease to the patient. This is an instruction to the model, not a guarantee about its output.
* **Redis Caching**: FastAPI caches `/analyze` results for 1 hour and `/factcheck` results for 24 hours, keyed by a SHA-256 hash of the input. Results without an AI summary are never cached. Flask uses a 10-minute cache-aside layer for drugs, pharmacies, and fact-checks. A cache failure falls through to the database. Verification codes still require Redis.
* **Rate Limiting & JWT Revocation**: Per-IP limits backed by Redis cover verification codes (3 req/min), login and registration (5 req/min), and AI analysis (5 req/min). Logout stores the token ID (JTI) in a Redis blacklist.
* **OpenFDA Drug Monographs & User Bookmarks**: Integrates the OpenFDA drug database, modularly rendering clinical monograph cards, and maintains a personal bookmark list via PostgreSQL foreign keys and an `ON CONFLICT` idempotency mechanism.
* **Pharmacy Map**: Shows pharmacies in Google Maps with native marker clustering, a county/city selector, and NHI-contract status on each marker.
* **Docker Compose**: Runs the FastAPI service, the Flask API, and Redis. PostgreSQL runs separately.

## Scope

MedPulse supports 20 lab metrics: the 20 tests that occur most often in the MIMIC-IV Clinical Database Demo among those with a reference range. The scope is deliberately small. Known tests outside the 20, such as HbA1c, are skipped explicitly. A test that is not on that list but has a similar name can still be matched to the wrong metric (see [Two-Tier Lab Metric Retrieval](#two-tier-lab-metric-retrieval)).

## Tech Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Frontend** | Flutter (Dart) · google_maps_flutter | Cross-platform client app, map marker clustering, and Markdown medical content rendering |
| **AI & RAG Engine** | FastAPI (Python) · LangGraph · llama.cpp | State machine orchestration, fine-tuned Gemma inference, and retrieval |
| **LLM & Embeddings** | Gemma 3 · all-MiniLM-L6-v2 · Google Gemini | Lab-metric extraction, embeddings, and summary generation |
| **Core API Gateway** | Flask · Flask-JWT-Extended · Flask-Mail | User authentication (Email OTP / JWT), drug search, and bookmark management |
| **Database & Vector** | PostgreSQL (pgvector, pg_trgm) | Lab metric reference data, PUBHEALTH claims with vectors, and pharmacy coordinates |
| **Cache & Limiter** | Redis | Exact-match response caching, verification code storage, JWT revocation blacklist, and IP rate limiting |
| **Deployment** | Docker · Docker Compose | Multi-container microservice orchestration and environment isolation |

## System Architecture

```
                               +------------------------------------------+
                               |        Flutter Client Application        |
                               |------------------------------------------|
                               | • Lab Metric Explorer (Markdown Render)  |
                               | • Geospatial Pharmacy Map (Clustering)   |
                               | • Fact-Check & Drug Monograph Cards      |
                               +--------------------+---------------------+
                                                    |
                                       RESTful APIs (Dio Client)
                                                    |
                         +--------------------------+--------------------------+
                         |                                                     |
                         v (Port 8000: /api/v1/*)                              v (Port 5001: /api/v1/*)
        +----------------------------------+                  +----------------------------------+
        |   FastAPI AI Service (Dual-RAG)  |                  |    Flask Core API Gateway        |
        |----------------------------------|                  |----------------------------------|
        | • POST /api/v1/analyze           |                  | • /api/v1/auth (OTP, JWT, JTI)   |
        | • POST /api/v1/factcheck         |                  | • /api/v1/drugs (OpenFDA & Mono) |
        | • Middleware (Correlation ID)    |                  | • /api/v1/pharmacies (By City)   |
        | • LangGraph State Machine        |                  | • /api/v1/favorites (Bookmarks)  |
        +--------+----------------+--------+                  +--------+----------------+--------+
                 |                |                                    |                |
                 |                | Redis Cache / Rate Limit           |                |
                 |                v                                    |                |
                 |     +----------------------+                        |                |
                 |     |    Redis 7 Cache     |<-----------------------+                |
                 |     |----------------------|                                         |
                 |     | • medical_rag:v2:*   | • verify:<email> (OTP)                  |
                 |     | • rate_limit:analyze | • blacklist:<jti> (Revoke)              |
                 |     | • factcheck:v1:*     | • cache:pharmacies:*                    |
                 |     | • cache:drugs:*      | • cache:fact_checks:*                   |
                 |     +----------------------+                                         |
                 |                                                                      |
                 v                                                                      v
        +---------------------------------------------------------------------------------------+
        |                  PostgreSQL Database (asyncpg [AI] / psycopg2 Pool [Flask])           |
        |---------------------------------------------------------------------------------------|
        | • medical_metrics (MIMIC-IV Reference Ranges, Units & Definitions)                    |
        | • factcheck_vectors (PUBHEALTH Claims, Embeddings, IVFFlat + Full-Text Index)         |
        | • drugs & user_favorites (OpenFDA Package Inserts, User Bookmarks with FK Cascades)   |
        | • pharmacies & users (Spatial Coordinates, Password Hashes & Verification Status)     |
        +---------------------------------------------------------------------------------------+
```

## Data Flow: Auth & Revocation

```
[Registration Flow]                          [Logout / Revocation Flow]
          │                                                │
          ▼                                                ▼
POST /api/v1/auth/send-code                      POST /api/v1/auth/logout
(Generate 6-digit OTP & Store in Redis)          (Extract JTI from Bearer JWT)
          │                                                │
          ▼                                                ▼
POST /api/v1/auth/register                       Calculate Remaining Token Lifespan
(Verify OTP -> Create User -> Issue JWT)         (TTL = exp - current_timestamp)
          │                                                │
          ▼                                                ▼
      JWT Issued                                  Redis: SETEX blacklist:<jti> <TTL>
                                                           │
                                                           ▼
                                            Protected Requests (@jwt_required):
                                            check_if_token_is_revoked -> Deny (401)
```

## Core Engineering Highlights

### LangGraph State Machine & Constrained Decoding

**Grammar-constrained decoding**: A JSON Schema is compiled once with `llama_cpp.LlamaGrammar`, so Gemma-3 (fine-tuned on 1,200 synthetic samples) can only emit tokens that fit it. Both fields are required, which keeps them in the order used in training: `thought`, then `query`. An output that hits the token limit is still unparseable; in the evaluation below this happened to 3 of 186 outputs with v1 and none with v2.

**Retry loop**: If the output cannot be parsed, a LangGraph conditional edge routes the state back to the extraction node once, raising the temperature from 0.1 to 0.3.

### Two-Tier Lab Metric Retrieval

**Tier 1 (Alias + Exact Match)**: Extracted names are mapped through a case-insensitive alias table (`agent/metric_synonyms.json`), then lowercased and stripped of a trailing "s". A single SQL query with `ANY($1::text[])` fetches all reference ranges, avoiding N+1 queries.

**Known unsupported tests**: Names that Tier 1 did not match are checked against `agent/unsupported_labs.json`, a list of common tests and vital signs outside the 20 metrics, with their aliases. Listed names are skipped, because hybrid search compares wording and would match "HbA1c" to Hemoglobin. Only whole names count, in any case.

**Tier 2 (Hybrid Search Fallback + RRF)**: For the remaining items, the service generates dense vectors with SentenceTransformer and combines them with PostgreSQL full-text search (`ts_rank_cd`) using Reciprocal Rank Fusion:

$$\text{RRF Score} = \frac{1}{60 + \text{Dense Rank}} + \frac{1}{60 + \text{Sparse Rank}}$$

A result missing from one list gets no score from that list. RRF is used only for ranking: the dense top hit always scores at least 1/61, however irrelevant it is, so RRF cannot filter noise. A match is accepted only if its cosine similarity is at least 0.50, chosen to favor precision over recall.

**Limitation**: A test that is neither supported nor listed can still be matched to a similar name. Of 103 common unsupported names, 10 were matched wrongly before the list was added and none after, but the list was written to include them. Of 30 other names kept out of the list, 1 is still wrong (myoglobin → Hemoglobin). The list also cannot help when the model itself returns the wrong metric, such as Creatinine for "CK".

### PUBHEALTH Hybrid Fact-Checking & Dual-Model Fallback

Each PUBHEALTH claim is one row, embedded from the claim text only. A query runs against the IVFFlat index (`<=>` cosine distance, `probes = 10`) and a weighted full-text column covering the claim and explanation. The top 20 of each are fused with RRF, and only claims with a cosine similarity of at least 0.45 are returned.

The match is passed to Gemini, which is asked for about 100–150 words. If no summary can be generated, the original PUBHEALTH explanation is returned with a notice.

### Gemini Models, Timeouts & Free-Tier Limits

The primary model is `gemini-3.5-flash-lite` and the fallback is `gemini-3.6-flash`, set by `GEMINI_MODEL` and `GEMINI_FALLBACK_MODEL`. Each is called at most once per request, with minimal thinking. The primary gets up to 15 seconds and both together up to 40, or less if a 50-second request deadline is closer. This keeps responses under the app's 60-second timeout unless the local Gemma model itself is backed up.

If both fail (timeout, 429, 503), the response still contains the retrieved metrics or fact-check, `summary_available` is `false`, and the text says that the summary is temporarily unavailable.

* **Daily quota**: On the free tier, the API reported a limit of 20 requests per day for `gemini-3.6-flash` (December 2026). Google does not publish the number for `gemini-3.5-flash-lite`; check your project in [AI Studio](https://aistudio.google.com/rate-limit). Quotas are per project and model, and reset at midnight Pacific time.
* **Latency**: Measured in December 2026 with a few requests each, `gemini-3.6-flash` took 15–59 seconds, nearly all of it waiting for the first token, even with thinking off. `gemini-3.5-flash-lite` usually took 1–2 seconds (slowest: 9.8), and one of 10 requests failed with a 503.
* **Privacy**: Google states that free-tier content is used to improve its products. Do not submit real patient data.

### Safety Prompting & Injection Check

The clinical synthesis prompt contains these constraints:

```
2. Describe what such values can mean in general, for example "Values below the reference range can be associated with ...". [...]
3. Never say or imply that this patient has, probably has, or is at risk of a disease or condition. [...]
4. Do not recommend treatment, medication, or further tests.
```

This reduces the risk of diagnostic or prescriptive answers but does not rule them out.

`/analyze` and `/factcheck` also run a regex check for common English prompt-injection phrasings before calling any model. It is a first line of defense: on 20 newly written attacks it caught 14, and paraphrases can get through.

## Repository Structure

```
├── ai-service/                           # FastAPI AI & Dual-RAG microservice
│   ├── agent/                            # LangGraph state machine & retrieval modules
│   │   ├── __init__.py
│   │   ├── database.py                   # Batch exact-match queries & hybrid RRF retrieval
│   │   ├── grammar.py                    # LlamaGrammar JSON constraint compilation
│   │   ├── graph.py                      # LangGraph node definitions & workflow compilation
│   │   ├── guardrail.py                  # Prompt-injection rules
│   │   ├── metric_aliases.py             # Alias → canonical metric lookup
│   │   ├── metric_synonyms.json          # Synonyms shared with generate_dataset.py
│   │   ├── prompts.py                    # Extraction prompt
│   │   └── unsupported_labs.json         # Known tests outside the 20 metrics, skipped by hybrid search
│   ├── api/                              # FastAPI routing & dependency injection
│   │   ├── __init__.py
│   │   ├── deps.py                       # asyncpg pool & Redis dependency injection
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   ├── __init__.py
│   │       │   ├── clinical.py           # Clinical note analysis endpoint (POST /analyze)
│   │       │   └── factcheck.py          # Semantic fact-check endpoint (POST /factcheck)
│   │       ├── __init__.py
│   │       └── router.py                 # v1 router registration entry point
│   ├── core/                             # Core configuration & logging modules
│   │   ├── __init__.py
│   │   ├── config.py                     # Environment variable binding
│   │   ├── errors.py                     # Database error reported as HTTP 503
│   │   └── logging.py                    # Formatted logger
│   ├── data/                             # Lab metric CSVs, evaluation sets & results (TSV / Parquet not in Git)
│   ├── model/                            # GGUF model storage directory (not in Git)
│   │   └── ...
│   ├── schemas/                          # Request & response data structures
│   │   ├── __init__.py
│   │   ├── clinical.py                   # ClinicalTextRequest & AnalysisResponse
│   │   └── factcheck.py                  # FactCheckRequest & FactCheckResponse
│   ├── scripts/                          # Data processing & ETL scripts
│   │   ├── calibrate_retrieval_threshold.py # Lab metric retrieval evaluation
│   │   ├── clean_mimic.py                # MIMIC-IV Demo ETL & top-20 metric extraction
│   │   ├── eval_extraction.py            # Base vs. fine-tuned Gemma evaluation
│   │   ├── eval_factcheck_retrieval.py   # Fact-check retrieval evaluation
│   │   ├── eval_pipeline.py              # 5-case end-to-end smoke test
│   │   ├── check_dataset_v2.py           # v2 dataset label & overlap checks
│   │   ├── generate_dataset.py           # v1 fine-tuning dataset synthesis script
│   │   ├── generate_dataset_v2.py        # v2 fine-tuning & validation dataset synthesis script
│   │   ├── generate_factcheck_parquet.py # PUBHEALTH vector serialization script
│   │   ├── import_factcheck.py           # pgvector fact-check dataset batch import script
│   │   ├── init_db.py                    # PostgreSQL schema, indexes & lab metric loading
│   │   ├── populate_embeddings.py        # Lab metric vector generation & write
│   │   ├── training_patterns_v2.py       # Sentence patterns for the v2 dataset
│   │   └── sql/                          # Full-text column & index for factcheck_vectors
│   ├── services/                         # Domain services
│   │   ├── __init__.py
│   │   ├── cache_service.py              # Redis SHA-256 caching & fixed-window rate limiting
│   │   ├── factcheck_service.py          # Hybrid retrieval & fact-check prompt
│   │   └── gemini_service.py             # Gemini calls: time budget & fallback model
│   ├── test/                             # Service test modules
│   │   ├── test_api.py                   # Manual API walkthrough against a running service
│   │   ├── test_endpoints.py             # API tests with fake Gemini, Redis & PostgreSQL
│   │   ├── test_gemini_service.py        # Timeout, quota & fallback tests (no real API calls)
│   │   ├── test_guardrail.py             # Prompt-injection unit tests
│   │   └── test_metric_aliases.py        # Alias table unit tests
│   ├── .dockerignore
│   ├── .env.example                      # AI service environment template
│   ├── .gitignore
│   ├── Dockerfile                        # AI service Docker build file
│   ├── main.py                           # FastAPI app entry point, lifespan & middleware
│   └── requirements.txt                  # Python dependencies
├── medpulse-flask/                       # Flask core business backend
│   ├── app/
│   │   ├── models/                       # DAO data access objects
│   │   │   ├── drug.py                   # OpenFDA drug data queries
│   │   │   ├── fact_check.py             # PUBHEALTH related data queries
│   │   │   ├── favorite.py               # User drug bookmarks & foreign key relations
│   │   │   ├── pharmacy.py               # Pharmacy data queries
│   │   │   └── user.py                   # User accounts & password hashing
│   │   ├── routes/                       # Flask route blueprints
│   │   │   ├── auth.py                   # Registration, login, OTP & token revocation
│   │   │   ├── drug.py                   # Drug pagination & package insert detail API
│   │   │   ├── fact_check.py             # Fact-check pagination & detail API
│   │   │   ├── favorite.py               # Bookmark list & status check API
│   │   │   └── pharmacy.py               # Pharmacy list & county/city filter API
│   │   ├── tests/                        # Backend test modules
│   │   │   ├── __init__.py
│   │   │   ├── test_auth.py
│   │   │   ├── test_drugs.py
│   │   │   ├── test_fact_check.py
│   │   │   ├── test_favorite.py
│   │   │   └── test_pharmacies.py
│   │   ├── utils/                        # Core utility library
│   │   │   ├── cache.py                  # Redis caching service with safe fallback
│   │   │   ├── db.py                     # psycopg2 connection pool & safe executor
│   │   │   └── limiter.py                # Redis-backed IP rate limiter
│   │   ├── extensions.py                 # Flask-Mail extension instance
│   │   └── __init__.py                   # Application factory function (create_app)
│   ├── scripts/                          # Data initialization scripts
│   │   ├── import_drugs.py               # Drug data parsing & import script
│   │   └── import_pharmacies.py          # Pharmacy geocoding & import script
│   ├── .dockerignore
│   ├── .env.example                      # Flask service environment template
│   ├── .gitignore
│   ├── config.py                         # Flask global environment variable configuration
│   ├── Dockerfile                        # Flask Docker build file
│   ├── requirements.txt                  # Python dependencies
│   └── run.py                            # Flask server entry point (Port: 5001)
├── medpulse_flutter/                     # Flutter cross-platform frontend app
│   ├── lib/
│   │   ├── core/                         # Core networking, auth & shared widget modules
│   │   │   ├── auth/
│   │   │   │   └── auth_service.dart     # Auth state management & token access
│   │   │   ├── network/
│   │   │   │   └── api_client.dart       # Dio dual-endpoint network config (Flask / FastAPI)
│   │   │   └── widgets/
│   │   │       ├── fact_check_rag_dialog.dart # Fact-check detail dialog
│   │   │       └── pagination_bar.dart   # Pagination control widget
│   │   ├── features/                     # Feature modules
│   │   │   ├── drug/                     # Drug search & monograph
│   │   │   │   ├── data/drug_model.dart
│   │   │   │   └── presentation/
│   │   │   │       ├── drug_detail_screen.dart
│   │   │   │       └── drug_search_screen.dart
│   │   │   ├── fact_check/               # Medical fact-checking
│   │   │   │   ├── data/fact_check_model.dart
│   │   │   │   └── presentation/
│   │   │   │       ├── fact_check_detail_screen.dart
│   │   │   │       └── fact_check_screen.dart
│   │   │   ├── favorite/                 # Personal bookmark management
│   │   │   │   ├── data/favorite_service.dart
│   │   │   │   └── presentation/
│   │   │   │       ├── favorite_button.dart
│   │   │   │       └── favorite_screen.dart
│   │   │   ├── lab_metric/               # Clinical lab metrics & AI analysis
│   │   │   │   ├── data/analysis_model.dart
│   │   │   │   └── presentation/lab_metric_screen.dart
│   │   │   ├── map/                      # Pharmacy geolocation & marker clustering
│   │   │   │   ├── data/pharmacy_model.dart
│   │   │   │   └── presentation/pharmacy_map_screen.dart
│   │   │   ├── main_navigation_screen.dart # Bottom navigation shell
│   │   │   └── profile/presentation/     # Profile, auth modal & disclaimers
│   │   │       ├── auth_modal.dart
│   │   │       └── profile_screen.dart
│   │   └── main.dart                     # App entry point
│   ├── .env.example                      # Flutter environment template
│   ├── analysis_options.yaml
│   ├── pubspec.yaml                      # Flutter dependencies
│   └── README.md
├── notebooks/                            # Gemma LoRA fine-tuning & fact-check embedding notebooks
├── .env.example                          # Optional host port overrides
├── docker-compose.yml                    # Container microservice orchestration file
```

## Services & Port Mappings

| Service | Container | Internal/External Port | Description |
|---------|-----------|-------------------------|--------------|
| **ai-service** | medpulse-ai-service | 8000:8000 | FastAPI lab-metric analysis and fact-checking service |
| **flask-api** | medpulse-flask | 5001:5001 | Flask business API gateway, JWT auth & drug/pharmacy data service |
| **redis** | medpulse-redis | 6379 (internal only) | Response cache, OTP storage, JWT blacklist & rate-limit storage |

The database runs as an external service and is not included in the Docker Compose orchestration above.

## Quickstart

You need Docker, Python 3, and a PostgreSQL server with the `pgvector` extension available. These large or licensed files are not in the repository:

* `ai-service/model/<LLM_MODEL_FILE>`: the fine-tuned GGUF model, produced by `notebooks/finetune_gemma3_lora.ipynb` (v1) or `notebooks/finetune_gemma3_lora_v2.ipynb` (v2)
* `ai-service/data/train.tsv`, `dev.tsv`, `test.tsv`: the PUBHEALTH dataset
* `medpulse-flask/scripts/drug-label-0014.json` and `pharmacies.json`: OpenFDA drug labels and the Taiwan pharmacy list

**1. Configure environment variables**

```
cp .env.example .env
cp ai-service/.env.example ai-service/.env
cp medpulse-flask/.env.example medpulse-flask/.env
cp medpulse_flutter/.env.example medpulse_flutter/.env
```

Fill in the database user, `SECRET_KEY`, `JWT_SECRET_KEY`, `MAIL_USERNAME`, `MAIL_PASSWORD`, and `GEMINI_API_KEY`. For the iOS map, copy `medpulse_flutter/ios/Flutter/Secrets.xcconfig.example` to `Secrets.xcconfig` in the same folder and set `GOOGLE_MAPS_API_KEY`. The Android project has no Maps key configured.

**2. Create the database and import data**

Run these on the host. The images do not contain the datasets or the import dependencies.

```
python3 -m venv .venv && source .venv/bin/activate
pip install pandas pyarrow psycopg2-binary asyncpg python-dotenv requests sentence-transformers
createdb med_db
export DB_NAME=med_db DB_USER=your_postgres_user DB_PASSWORD= DB_HOST=localhost DB_PORT=5432

cd ai-service
python scripts/init_db.py                     # refuses to rebuild existing lab metrics without --reset
python scripts/populate_embeddings.py
python scripts/generate_factcheck_parquet.py
python scripts/import_factcheck.py            # refuses a non-empty table without --replace

cd ../medpulse-flask
python scripts/import_drugs.py
python scripts/import_pharmacies.py           # calls the Google Geocoding API; imports a 100-record slice per run
cd ..
```

A database created before full-text search was added needs `ai-service/scripts/sql/factcheck_search_vector.sql` first.

**3. Start the services**

```
docker compose up -d --build
```

**Run the unit tests**

```
cd ai-service && python -m pytest test/test_guardrail.py test/test_metric_aliases.py
```

The API and Gemini tests need the service image. They use fakes, so no database, Redis, or API key is required:

```
docker compose run --rm --no-deps -e GEMINI_API_KEY= -v "$PWD/ai-service:/app" ai-service \
  sh -c "pip install -q pytest && python -m pytest test/test_gemini_service.py test/test_endpoints.py"
```

## Protocols & API Reference

### Clinical RAG & Fact-Checking (FastAPI - Port 8000)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/analyze` | Accepts a clinical note; extracts lab metrics, retrieves MIMIC reference ranges, and generates a Gemini summary. |
| `POST` | `/api/v1/factcheck` | Accepts a health-concern statement; runs hybrid retrieval over PUBHEALTH and generates a fact-check summary. |
| `GET` | `/health` | Confirms the process is running and returns its version. Does not check PostgreSQL or Redis. |

`/analyze` and `/factcheck` return `503` when PostgreSQL cannot be queried, so a failure is not mistaken for "nothing found".

---

### Authentication & Users (Flask Core API - Port 5001)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/auth/send-code` | Sends a 6-digit email verification code (rate-limited to 3/min, stored in Redis for 5 minutes). |
| `POST` | `/api/v1/auth/register` | Verifies the OTP, creates the account password hash, and issues a JWT. |
| `POST` | `/api/v1/auth/login` | Verifies credentials and issues a JWT access token (rate-limited to 5/min). |
| `POST` | `/api/v1/auth/logout` | Extracts the JTI and writes it to the Redis blacklist, enabling real-time token revocation. |
| `GET` | `/api/v1/auth/me` | Returns the authenticated user's ID and status. |

---

### Drugs, Pharmacies & Bookmarks (Flask Core API - Port 5001)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/drugs` | Gets a paginated OpenFDA drug list (supports keyword search and a 10-minute cache). |
| `GET` | `/api/v1/drugs/{id}` | Gets the full package insert and monograph for a specific drug. |
| `GET` | `/api/v1/pharmacies` | Gets pharmacies with their NHI-contract status (supports keyword and county/city filtering). |
| `GET` | `/api/v1/fact-checks` | Gets a paginated list of PUBHEALTH fact-checks. |
| `GET` | `/api/v1/fact-checks/{id}` | Gets the detailed record for a specific fact-check. |
| `POST` | `/api/v1/favorites` | Adds a drug to personal bookmarks (supports `ON CONFLICT` idempotency protection). |
| `DELETE` | `/api/v1/favorites/{drug_id}` | Removes a specific drug from the personal bookmark list. |
| `GET` | `/api/v1/favorites/check/{drug_id}` | Checks whether a specific drug already exists in the bookmark list. |
| `GET` | `/api/v1/favorites` | Gets the currently logged-in user's full bookmarked drug list. |

## Evaluation

These are small offline tests, not clinical validation. **All test items were written with AI assistance and have not been reviewed by medical professionals.**

### Gemma lab-metric extraction

186 short notes, fixed before the v2 training data was written. All runs use the same Q4_K_M quantization, prompt, JSON grammar, and 256-token limit at temperature 0. "Base + names" lists the 20 metric names in the prompt. v1 and v2 are the two fine-tuned models. The service uses v2.

| Scoring | Model | Precision | Recall | F1 | Exact match |
|---|---|---|---|---|---|
| Model only | Base | 0.260 | 0.376 | 0.307 | 0.220 |
| | Base + names | 0.219 | 0.563 | 0.315 | 0.495 |
| | v1 | 0.816 | 0.924 | 0.867 | 0.780 |
| | v2 | 0.905 | 0.970 | 0.936 | 0.892 |
| + alias table | Base | 0.430 | 0.609 | 0.504 | 0.339 |
| | Base + names | 0.243 | 0.619 | 0.349 | 0.532 |
| | v1 | 0.816 | 0.924 | 0.867 | 0.780 |
| | v2 | 0.905 | 0.970 | 0.936 | 0.892 |
| + alias table, names outside the 20 removed | Base | 0.984 | 0.609 | 0.752 | 0.710 |
| | Base + names | 0.254 | 0.619 | 0.360 | 0.591 |
| | v1 | 0.910 | 0.924 | 0.917 | 0.866 |
| | v2 | 0.979 | 0.970 | 0.974 | 0.946 |

**Where the improvement came from** (F1 with the alias table):

| Step | 186 notes | 190 older notes |
|---|---|---|
| v1, original grammar | 0.684 | 0.749 |
| v1, corrected grammar | 0.867 | 0.837 |
| v2, corrected grammar | 0.936 | 0.939 |

* **Grammar fix (0.684 → 0.867)**: The training data writes `thought` before `query`, but the grammar forced the opposite order because only `query` was required. Requiring both fields restores the training order. No retraining was involved.
* **New training data and loss masking (0.867 → 0.936)**: v2 was trained on more varied sentences, with the loss computed only on the response. The two changes were made together, so their separate effects are unknown. The 95% bootstrap interval for the v2 − v1 difference is 0.026 to 0.114.
* **The grammar problem was found while running the tests.** With the original grammar, v2 reached the token limit on 171 of the 186 notes and scored 0.173. The fix and the token limit were then checked only on the 150 validation notes, but the test sets are not fully untouched.
* **The test notes and the training sentences are all synthetic and were written with AI assistance.** They may share habits that real clinical notes do not have, and the interval above does not cover this. Expect lower scores on real notes.
* The corrected grammar lowers "Base + names" (0.460 → 0.349 with the alias table) and leaves the base model about the same (0.537 → 0.504).
* v2 still misses some glucose values, such as "Fingerstick glucose was 58 at bedtime", and sometimes returns tests outside the 20, such as lactate or INR.
* The prompt format is the one used for fine-tuning, not Gemma's chat format, which may put the base model at a disadvantage.

### Fact-check retrieval

120 queries (one question and one keyword query for each of 60 randomly sampled claims) count as correct only if the exact claim is returned first. 30 unrelated queries should return nothing. Gemini summaries were not evaluated.

| Version | Questions (60) | Keywords (60) | Total (120) | Unrelated rejected (30) |
|---|---|---|---|---|
| Vector search, `probes` setting not applied | 33 | 41 | 74 (61.7%) | 30 |
| Vector search, `probes = 10` | 51 | 56 | 107 (89.2%) | 30 |
| Hybrid search with RRF (current) | 50 | 59 | 109 (90.8%) | 30 |

* Most of the gain comes from fixing the index setting. Adding full-text search and RRF contributed only 2 more correct answers: 3 more keyword queries, 1 fewer question.
* Half of the queries were used to choose the full-text variant. On the other half, the results were 35, 55, and 56 out of 60.
* All three versions were measured on the same index. IVFFlat clusters can change when the index is rebuilt, so results shift by a few queries: an earlier build gave 77 and 106 for the first two versions. The script below reproduces only the current version.
* The queries were written from the claims themselves, so real user questions may be harder. The unrelated queries are clearly off-topic; near-miss health questions were not tested.

### Reproduce

Run from `ai-service/`. Extraction needs the GGUF files; raw outputs are in `data/extraction_results*/`. `extraction_results_fixed_grammar/` holds the runs with the corrected grammar (`test_v2` = 186 notes, `test_v1` = 190); the other two hold the runs before the fix.

```
python scripts/eval_extraction.py report data/extraction_results_fixed_grammar/test_v2
python scripts/eval_extraction.py run --model model/<file>.gguf --name <name> --out <dir> --test-set data/extraction_eval_v2.json
```

The retrieval evaluations import the service package, so they run in its container with the source folder mounted (macOS/Linux):

```
docker compose run --rm -v "$PWD:/app" ai-service python scripts/eval_factcheck_retrieval.py
docker compose run --rm -v "$PWD:/app" ai-service python scripts/calibrate_retrieval_threshold.py
```

`scripts/eval_pipeline.py` is a 5-case smoke test against a running service. It sends more than 5 requests, so the per-minute rate limit rejects the last cases and they can pass for the wrong reason.

## Datasets

This system integrates and processes several medical and open datasets for retrieval and geolocation:

### External Datasets (Public Datasets & Source)

**MIMIC-IV Clinical Database Demo**
* Supplies the 20 lab metrics (e.g., Hemoglobin, WBC, Glucose, Potassium), with one reference range and unit each. Ranges are not adjusted for age or sex.
* **Source**: [PhysioNet](https://physionet.org/content/mimic-iv-demo/2.2/), version 2.2. This is the openly available demo with 100 patients, not the full MIMIC-IV.
* **Files**: `labevents.csv`, `d_labitems.csv`, and `d_icd_diagnoses.csv` in `ai-service/data/` are unmodified copies. `cleaned_metrics_base.csv` and `cleaned_diseases_base.csv` are derived from them.
* **License**: [Open Data Commons Open Database License v1.0](https://opendatacommons.org/licenses/odbl/1-0/)
* **Citation**:
  * Johnson, A., Bulgarelli, L., Pollard, T., Horng, S., Celi, L. A., & Mark, R. (2023). MIMIC-IV Clinical Database Demo (version 2.2). PhysioNet. RRID:SCR_007345. https://doi.org/10.13026/dp1f-ex47
  * Pollard, T., Moody, B. E., Lehman, L., Gow, B., Fernandes, C., Xie, C., Johnson, A., Mark, R. G., & Heldt, T. (2026). PhysioNet as a global platform for biomedical research. Nature Health. https://doi.org/10.1038/s44360-026-00096-z

**MedlinePlus Medical Encyclopedia**
* Provides short definitions of the 20 lab metrics, used as context for summary generation.

**PUBHEALTH Dataset**
* 12,278 fact-checked claims from the train, dev, and test splits, after dropping records without a claim or explanation. It includes general news and political claims, not only medical ones.

**OpenFDA Drug Product Labels**
* Provides drug label fields: active ingredients, purpose, indications, warnings, "do not use" notes, and boxed warnings.

**Taiwan NHI Contracted Pharmacies Dataset**
* Contains the name, address, phone number, and NHI contract status of pharmacies. Coordinates are added at import time with the Google Geocoding API.

### Self-Constructed Synthetic Dataset

**MedPulse Clinical NER Instruction Dataset**
* **Scope**: Not a medical diagnosis dataset — it teaches the model to extract lab-test names from clinical notes as JSON.
* **Vocabulary**: The 20 metric names come from the MIMIC-IV Clinical Database Demo; their synonyms are listed in `ai-service/agent/metric_synonyms.json`.
* **v1**: 1,200 samples generated from 11 sentence templates with random synonyms, plus 15% negative samples drawn from 8 sentences without lab tests.
* **v2**: 1,200 samples from 333 sentence patterns, 28% of them negative, plus 150 validation samples from 80 other patterns. The patterns were written with AI assistance, and no real clinical notes were used. An automated check found no overlap with the validation or test notes.
