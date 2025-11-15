#!/bin/bash
# Quick demo runner: loads .env, starts backend, and runs a test

set -e

# Check if .env exists
if [ ! -f .env ]; then
    echo "❌ .env file not found."
    echo "   Please copy .env.example to .env and fill in your OPENAI_API_KEY"
    echo "   Example:"
    echo "     cp .env.example .env"
    echo "     # Edit .env and add your OpenAI key"
    exit 1
fi

# Load environment variables from .env
export $(grep -v '^#' .env | xargs)

if [ -z "$OPENAI_API_KEY" ]; then
    echo "❌ OPENAI_API_KEY is not set in .env"
    exit 1
fi

echo "✓ Environment loaded from .env"
echo "  OPENAI_API_KEY: ${OPENAI_API_KEY:0:20}..."
echo "  OPENAI_MODEL: ${OPENAI_MODEL:-gpt-3.5-turbo}"
echo ""

# Start backend in background
echo "Starting backend on port 8000..."
uvicorn app.backend:app --reload --port 8000 &
BACKEND_PID=$!
sleep 2

echo "✓ Backend started (PID: $BACKEND_PID)"
echo ""

# Test the AI endpoint
echo "Testing /generate_sow_ai endpoint..."
curl -sS -X POST http://127.0.0.1:8000/generate_sow_ai \
  -H 'Content-Type: application/json' \
  -d '{
    "utility_type":"Electric",
    "deployment_model":"Cloud",
    "modules":["CIS","ERP"],
    "timeline":"12 months implementation + 3 months post-go-live support",
    "scope":"Integrate with legacy billing system"
  }' | python3 -m json.tool

echo ""
echo "✓ Demo completed"
echo ""
echo "To use the Streamlit UI, open another terminal and run:"
echo "  source .venv/bin/activate"
echo "  streamlit run app/streamlitapp.py --server.port 8501"
echo ""
echo "Backend is still running (PID: $BACKEND_PID). Press Ctrl+C to stop."

# Keep the script running so the backend stays alive
wait $BACKEND_PID
