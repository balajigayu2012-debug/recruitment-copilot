# Recruitment Copilot

AI-powered resume screening with RAG and CrewAI multi-agents.

## Features
- Upload resume (PDF) and parse text
- Ask questions about the resume (RAG with pgvector embeddings)
- Create job descriptions
- Skill matching with matched / missing skills and similarity score
- CrewAI multi-agent analysis: Extractor, Matcher, Interviewer, Decision

## Tech Stack
- FastAPI backend
- Streamlit frontend
- PostgreSQL + pgvector (Neon)
- Gemini API for embeddings and chat
- Groq (Qwen) + CrewAI for multi-agents

## Run Locally
    pip install -r requirements.txt
    cp .env.example .env
    python -m uvicorn main:app --reload --port 8000
    streamlit run app.py