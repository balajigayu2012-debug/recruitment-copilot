# AI Requirement Copilot

Requirement -> user stories -> test cases -> reviewer loop (max 1 revision) -> human approval.
CrewAI agents, MCP server (server.py), PostgreSQL, Streamlit.

    pip install -r requirements.txt
    cp .env.example .env      # add your Gemini key
    docker compose up -d      # or use a local PostgreSQL
    streamlit run app.py
    python evaluate.py        # rough coverage score
