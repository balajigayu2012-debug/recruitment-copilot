import os, time, hashlib, re, json, fitz, requests, psycopg2
from typing import Optional
from fastapi import FastAPI, UploadFile, HTTPException
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from pgvector.psycopg2 import register_vector
from crew import run_crew

load_dotenv()
app = FastAPI(title="Recruitment Copilot")
KEY = os.getenv("GEMINI_API_KEY")

def db():
    conn = psycopg2.connect(os.getenv("DATABASE_URL"), connect_timeout=10)
    register_vector(conn)
    return conn

@app.on_event("startup")
def create_tables():
    conn = db(); cur = conn.cursor()
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
    cur.execute("""CREATE TABLE IF NOT EXISTS documents(
        id SERIAL PRIMARY KEY, filename TEXT, full_text TEXT,
        created_at TIMESTAMP DEFAULT NOW())""")
    cur.execute("""CREATE TABLE IF NOT EXISTS chunks(
        id SERIAL PRIMARY KEY, document_id INT REFERENCES documents(id),
        content TEXT, embedding vector(768))""")
    cur.execute("""CREATE TABLE IF NOT EXISTS jobs(
        id SERIAL PRIMARY KEY, title TEXT, description TEXT,
        embedding vector(768), created_at TIMESTAMP DEFAULT NOW())""")
    cur.execute("""CREATE TABLE IF NOT EXISTS applications(
        id SERIAL PRIMARY KEY, document_id INT REFERENCES documents(id),
        job_id INT REFERENCES jobs(id), UNIQUE(document_id, job_id))""")
    conn.commit(); conn.close()

def embed(text):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent?key={KEY}"
    r = requests.post(url, json={"content": {"parts": [{"text": text}]},
                      "outputDimensionality": 768}, timeout=30)
    if r.status_code != 200:
        raise HTTPException(502, f"EMBED ERROR {r.status_code}: {r.text[:500]}")
    return r.json()["embedding"]["values"]

def ask_gemini(prompt):
    for attempt in range(3):
        for model in ["gemini-3.5-flash-lite", "gemini-3.5-flash"]:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={KEY}"
            try:
                r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=60)
            except requests.RequestException:
                continue
            if r.status_code == 200:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            print(model, r.status_code, r.text[:300])
        time.sleep(3)
    raise HTTPException(502, "Gemini failed, try again")

@app.post("/upload")
async def upload(file: UploadFile):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are allowed")
    data = await file.read()
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "Invalid PDF file")
    try:
        doc = fitz.open(stream=data, filetype="pdf")
        text = "\n".join(page.get_text() for page in doc)
    except Exception:
        raise HTTPException(400, "Could not read this PDF")
    if len(text.strip()) < 50:
        raise HTTPException(400, "No readable text found")
    chunks = [text[i:i+1000] for i in range(0, len(text), 1000)]
    conn = db(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO documents(filename, full_text) VALUES(%s,%s) RETURNING id",
                    (file.filename, text))
        doc_id = cur.fetchone()[0]
        for c in chunks:
            cur.execute("INSERT INTO chunks(document_id, content, embedding) VALUES(%s,%s,%s)",
                        (doc_id, c, embed(c)))
        conn.commit()
    except Exception:
        conn.rollback(); raise
    finally:
        conn.close()
    return {"document_id": doc_id, "chunks": len(chunks)}

class Question(BaseModel):
    question: str = Field(min_length=2)
    doc_id: Optional[int] = None

@app.post("/chat")
def chat(q: Question):
    if not q.doc_id:
        raise HTTPException(400, "Upload a resume first")
    qvec = embed(q.question)
    conn = db(); cur = conn.cursor()
    cur.execute("SELECT content FROM chunks WHERE document_id=%s ORDER BY embedding <=> %s::vector LIMIT 8",
                (q.doc_id, str(qvec)))
    rows = cur.fetchall(); conn.close()
    if not rows:
        raise HTTPException(404, "Resume not found")
    context = "\n".join(r[0] for r in rows)
    prompt = f"Answer only from this resume. Calculate experience from dates if needed:\n{context}\n\nQuestion: {q.question}"
    return {"answer": ask_gemini(prompt)}

def get_doc_text(cur, doc_id):
    cur.execute("SELECT full_text FROM documents WHERE id=%s", (doc_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(404, "Resume not found")
    return row[0]

def get_job(cur, job_id):
    cur.execute("SELECT title, description, embedding FROM jobs WHERE id=%s", (job_id,))
    job = cur.fetchone()
    if not job:
        raise HTTPException(404, "Job not found")
    return job

def apply_candidate(cur, doc_id, job_id):
    cur.execute("""INSERT INTO applications(document_id, job_id) VALUES(%s,%s)
                   ON CONFLICT(document_id, job_id) DO NOTHING""", (doc_id, job_id))

class Job(BaseModel):
    title: str = Field(min_length=2)
    description: str = Field(min_length=20)

class MatchRequest(BaseModel):
    doc_id: int
    job_id: int

@app.post("/jobs")
def create_job(job: Job):
    vec = embed(job.title + "\n" + job.description)
    conn = db(); cur = conn.cursor()
    cur.execute("INSERT INTO jobs(title, description, embedding) VALUES(%s,%s,%s) RETURNING id",
                (job.title.strip(), job.description.strip(), vec))
    job_id = cur.fetchone()[0]
    conn.commit(); conn.close()
    return {"job_id": job_id}

def match_score(resume_text, job_embedding):
    vec = embed(resume_text[:8000])
    job_vec = job_embedding.to_list() if hasattr(job_embedding, "to_list") else list(job_embedding)
    conn = db(); cur = conn.cursor()
    cur.execute("SELECT 1 - (%s::vector <=> %s::vector)", (str(vec), str(job_vec)))
    score = cur.fetchone()[0]; conn.close()
    return round(float(score) * 100, 2)

def extract_skills(text, label):
    prompt = f"""Extract only technical skills from this {label}.
Return ONLY a JSON list. Example: ["Python", "FastAPI"]

{text[:8000]}"""
    result = ask_gemini(prompt).replace("```json", "").replace("```", "").strip()
    try:
        return [str(s).strip() for s in json.loads(result) if str(s).strip()]
    except Exception:
        return []

def skill_match(resume, job_text):
    job_skills = extract_skills(job_text, "job description")
    resume_skills = extract_skills(resume, "resume")
    matched = [s for s in job_skills if s.lower() in resume.lower()]
    missing = [s for s in job_skills if s not in matched]
    score = round(len(matched) / len(job_skills) * 100, 2) if job_skills else 0
    return {"skill_score_percent": score, "job_skills": job_skills,
            "resume_skills": resume_skills, "matched_skills": matched,
            "missing_skills": missing}

def load_match(req):
    conn = db(); cur = conn.cursor()
    try:
        resume = get_doc_text(cur, req.doc_id)
        title, description, job_vec = get_job(cur, req.job_id)
        apply_candidate(cur, req.doc_id, req.job_id)
        conn.commit()
        return resume, title, description, job_vec
    finally:
        conn.close()

@app.post("/match")
def match(req: MatchRequest):
    resume, title, description, job_vec = load_match(req)
    score = match_score(resume, job_vec)
    skills = skill_match(resume, title + "\n" + description)
    analysis = ask_gemini(f"""Resume:\n{resume[:8000]}

Job: {title}\n{description}
Similarity score: {score}%
Skill score: {skills['skill_score_percent']}%
Matched: {skills['matched_skills']}
Missing: {skills['missing_skills']}
Give short final verdict based on skills.""")
    return {"doc_id": req.doc_id, "job_id": req.job_id,
            "score_percent": score, **skills, "analysis": analysis}

@app.post("/multi-agent")
def multi_agent(req: MatchRequest):
    resume, title, description, job_vec = load_match(req)
    score = match_score(resume, job_vec)
    skills = skill_match(resume, title + "\n" + description)
    agents = run_crew(resume, title, description, skills)
    return {"score_percent": score, **skills, **agents}

@app.get("/ranking/{job_id}")
def ranking(job_id: int):
    conn = db(); cur = conn.cursor()
    try:
        title, description, job_vec = get_job(cur, job_id)
        cur.execute("""SELECT d.id, d.filename, d.full_text FROM applications a
                       JOIN documents d ON d.id = a.document_id WHERE a.job_id=%s""", (job_id,))
        docs = cur.fetchall()
    finally:
        conn.close()
    results, seen = [], set()
    for doc_id, filename, resume in docs:
        h = hashlib.md5(re.sub(r"\s+", " ", resume).strip().lower().encode()).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        skills = skill_match(resume, title + "\n" + description)
        results.append({"doc_id": doc_id, "filename": filename,
                        "score_percent": match_score(resume, job_vec), **skills})
    results.sort(key=lambda x: x["skill_score_percent"], reverse=True)
    for i, r in enumerate(results, 1):
        r["rank"] = i
    return results