# Utility SOW Generator

A full-stack application that generates Statement of Work (SOW) drafts for utility clients using:
- **Backend:** FastAPI with optional Langflow proxy and OpenAI/LangChain fallback
- **Frontend:** Streamlit UI for interactive SOW generation
- **AI:** LangChain + OpenAI (or Langflow)

## Features

- Accept inputs: utility type, deployment model, modules, timeline, scope
- Generate structured SOW with 12 key sections and detailed content
- Fallback chain: Langflow → OpenAI → Local templates
- REST API endpoints for programmatic access

## Quick Start

### 1. Setup (first time only)

```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy .env template and configure
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### 2. Run the demo

```bash
# From the project root
chmod +x run_demo.sh
./run_demo.sh
```

This will:
1. Load environment variables from `.env`
2. Start the FastAPI backend on port 8000
3. Test the `/generate_sow_ai` endpoint
4. Show the generated SOW structure

### 3. Use the Streamlit UI (optional)

Open a new terminal and run:

```bash
source .venv/bin/activate
streamlit run app/streamlitapp.py --server.port 8501
```

Visit http://localhost:8501 to:
- Select utility type (Electric, Water, Multi-Service)
- Choose deployment model (Cloud, OnPrem)
- Pick modules (CIS, ERP, WMS, HCM)
- Enter timeline and scope
- Click "Generate SOW" to see the result

## Environment Variables

Create a `.env` file (copy from `.env.example`):

```bash
# Required for OpenAI fallback
OPENAI_API_KEY=sk-your-key-here

# Optional: OpenAI model (defaults to gpt-3.5-turbo)
OPENAI_MODEL=gpt-3.5-turbo

# Optional: Langflow integration
LANGFLOW_RUN_URL=http://localhost:8000/flows/<flow_id>/run
LANGFLOW_API_KEY=your-langflow-key

# Optional: Backend URL for Streamlit
BACKEND_URL=http://127.0.0.1:8000
```

## API Endpoints

### Health Check
```bash
GET /health
```
Returns: `{"status": "ok"}`

### Generate SOW (Local/Langflow)
```bash
POST /generate_sow
Content-Type: application/json

{
  "utility_type": "Electric",
  "deployment_model": "Cloud",
  "modules": ["CIS", "ERP"],
  "timeline": "12 months",
  "scope": "Integration with billing"
}
```

### Generate SOW (AI-Powered)
```bash
POST /generate_sow_ai
Content-Type: application/json

{
  "utility_type": "Electric",
  "deployment_model": "Cloud",
  "modules": ["CIS", "ERP"],
  "timeline": "12 months",
  "scope": "Integration with billing"
}
```

Returns a structured `SOWResponse`:
```json
{
  "utility_type": "Electric",
  "deployment_model": "Cloud",
  "modules": ["CIS", "ERP"],
  "timeline": "12 months",
  "scope": "...",
  "sections": ["Project Overview", "Scope of Services", ...],
  "section_contents": {
    "Project Overview": "This project implements CIS, ERP for a Electric utility...",
    "Scope of Services": "...",
    ...
  }
}
```

## Fallback Chain

The `/generate_sow_ai` endpoint tries in order:

1. **Langflow** — If `LANGFLOW_RUN_URL` is set, forwards the request to your Langflow flow.
2. **OpenAI/LangChain** — If `OPENAI_API_KEY` is set and Langflow is not configured, generates SOW using LangChain + OpenAI.
3. **Local Templates** — If neither is configured, returns a templated SOW (useful for local testing).

## Files

- `app/backend.py` — FastAPI backend with endpoints and AI logic
- `app/streamlitapp.py` — Streamlit UI
- `requirements.txt` — Python dependencies
- `.env.example` — Template for environment variables
- `run_demo.sh` — Quick demo runner script

## Development

### Run backend only
```bash
source .venv/bin/activate
uvicorn app.backend:app --reload --port 8000
```

### Run Streamlit only (requires backend running)
```bash
source .venv/bin/activate
streamlit run app/streamlitapp.py --server.port 8501
```

### Test backend directly
```bash
curl -X POST http://127.0.0.1:8000/generate_sow_ai \
  -H 'Content-Type: application/json' \
  -d '{"utility_type":"Water","deployment_model":"OnPrem","modules":["CIS"],"timeline":"6 months","scope":"Legacy integration"}'
```

## Notes

- Keep `.env` and your API keys out of version control (add to `.gitignore`)
- The OpenAI fallback incurs API charges; monitor usage
- For Langflow integration, ensure your flow accepts the `SOWRequest` shape and returns `SOWResponse` JSON

## License

MIT
