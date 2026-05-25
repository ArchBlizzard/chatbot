# Lightweight LLM Inference & Logging System

This project is a full-stack, lightweight inference logging and ingestion system built for LLM applications. It features a FastAPI backend for handling chat and asynchronous telemetry ingestion, a multi-page Streamlit frontend for interacting with various LLMs and viewing analytics, and an SQLite database to persist conversations and telemetry.

## Features Built (Including Bonuses!)

* **Multi-Turn Chatbot App:** Interactive Streamlit UI with persistent session memory.
* **Lightweight LLM Wrapper:** Captures latency, tokens, model used, and errors as telemetry.
* **Async Ingestion Pipeline:** Fast API `/ingest` route parsing payloads via Pydantic.
* **Relational Database:** Stored locally in SQLite (via SQLAlchemy) for portability.
* **Bonus: Multi-Provider Support:** Architected to dynamically switch between Gemini, OpenAI, and Anthropic directly from the UI sidebar.
* **Bonus: Streaming Responses (SSE):** Backend streams token chunks continuously for blazing fast TTFT (Time to First Token).
* **Bonus: Analytics Dashboard:** A Streamlit sub-page visualizing total queries, error rates, latencies, and token consumption data.
* **Bonus: PII Redaction:** Microsoft Presidio and spaCy NLP dynamically detect and mask identities, emails, and phone numbers *before* sending out inference prompts.
* **Bonus: Docker Compose:** 1-command startup with live volume hot-reloading.
* **Bonus: Kubernetes Manifests:** Deployment-ready configs located in `/k8s`.

## System Architecture & Flow

1. **Frontend:** Streamlit handles the chat UI. Uses `st.write_stream` to consume server-sent events (SSE) for a real-time typed-out effect. A dedicated sub-page reads DB telemetry for dashboards.
2. **Middlewares (PII):** Incoming messages are scanned and redacted by `presidio_analyzer` + `spacy` to protect user data.
3. **LLM Provider Factory:** `providers.py` spins up the correct wrapper instance. It proxies the request, tracks chunk latencies, and schedules a fire-and-forget `send_telemetry` background task to the ingestion point.
4. **Database:** SQLAlchemy persists `ChatSession` -> `Message` -> `InferenceLog` entries.

## Setup Instructions

### 1. Requirements
* Docker and Docker Compose installed.

### 2. Environment Variables
Copy the `.env.example` to `.env`:
```bash
cp .env.example .env
```
Open `.env` and insert your API keys:
```ini
GEMINI_API_KEY=your_gemini_api_key
OPENAI_API_KEY=your_openai_api_key
ANTHROPIC_API_KEY=your_anthropic_api_key
```

### 3. Run the Stack
Start the entire infrastructure using Docker Compose:
```bash
docker-compose up --build
```
Once the containers spin up successfully:
* **Frontend Chat & Analytics Dashboard:** [http://localhost:8501](http://localhost:8501)
* **Backend API Docs (Swagger):** [http://localhost:8000/docs](http://localhost:8000/docs)

### Kubernetes Deployment
To deploy on k8s:
1. Update your actual keys inside `k8s/secrets.yaml`. (Never commit this to Git).
2. Apply the configuration: `kubectl apply -f k8s/`
3. Expose services via NodePort or LoadBalancer based on your cluster setup.

## Design Decisions & Tradeoffs

* **Async Telemetry:** Firing telemetry via `asyncio.create_task` keeps the primary API extremely lightweight without needing a heavy message broker setup immediately. **Tradeoff:** Minimal risk of dropped logs if the ASGI webserver forcefully terminates hanging tasks during a shut down.
* **Presidio / SpaCy PII Masking:** Extremely robust Named Entity Recognition (NER). **Tradeoff:** Greatly increases the backend Docker image size and initial boot time to load the `en_core_web_sm` model compared to simple regex.
* **SQLite DB:** Perfect for zero-config relational testing. Using SQLAlchemy guarantees an immediate and painless upgrade path to PostgreSQL when horizontal scaling is required.

## Future Improvements
* **Message Broker:** Introduce RabbitMQ or Redis for deterministic queuing of telemetry payloads if ingest throughput saturates.
* **Database Migration:** Swap SQLite for a dedicated PostgreSQL replica cluster to support massive concurrent queries on the dashboard.
* **Event-based Architecture:** Breakout the `/ingest` service into an entirely standalone microservice.
