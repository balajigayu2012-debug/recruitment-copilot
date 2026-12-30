# Deploy: Vercel (screen) + Render (API) + Neon (PostgreSQL)

1. Push this folder to GitHub. Never push .env.
2. Neon: create a database and copy the connection string.
3. Render: New Web Service from the repo (Docker). Set environment variables:
   DATABASE_URL, GROQ_API_KEY, GROQ_MODEL=qwen/qwen3.8-27b, APP_PASSWORD, DAILY_LIMIT, ALLOWED_ORIGIN
4. Vercel: Add New Project from the same repo. Set Root Directory to `web`.
   Set NEXT_PUBLIC_API_URL to the Render URL (no trailing slash), then Deploy.
5. Set ALLOWED_ORIGIN on Render to the Vercel URL and redeploy the API.
