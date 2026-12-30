import streamlit as st
import requests

API = "https://recruitment-copilot-pzvz.onrender.com"
st.title("Recruitment Copilot")

for key in ["doc_id", "job_id"]:
    if key not in st.session_state:
        st.session_state[key] = None

def safe_json(r):
    try:
        return r.json()
    except Exception:
        st.error(f"Status {r.status_code}: {r.text}")
        return None

def show_score(data):
    col1, col2 = st.columns(2)
    col1.metric("Skill Score", f"{data.get('skill_score_percent')}%")
    col2.metric("Similarity Score", f"{data.get('score_percent')}%")
    st.write("**Matched skills:**", ", ".join(data.get("matched_skills", [])) or "None")
    st.write("**Missing skills:**", ", ".join(data.get("missing_skills", [])) or "None")

st.subheader("1. Upload Resume")
uploaded = st.file_uploader("Upload Resume", type=["pdf"])
if uploaded and st.button("Upload"):
    files = {"file": (uploaded.name, uploaded.getvalue(), "application/pdf")}
    data = safe_json(requests.post(f"{API}/upload", files=files))
    if data and "document_id" in data:
        st.session_state.doc_id = data["document_id"]
        st.success(f"Uploaded. Doc ID: {data['document_id']}")
    elif data:
        st.error(data)

if st.session_state.doc_id:
    st.info(f"Current Doc ID: {st.session_state.doc_id}")

st.divider()
st.subheader("2. Ask Resume")
question = st.text_input("Question", placeholder="How many years experience?")
if st.button("Ask"):
    with st.spinner("Thinking..."):
        data = safe_json(requests.post(f"{API}/chat", timeout=120,
                         json={"question": question, "doc_id": st.session_state.doc_id}))
    if data:
        st.markdown(data.get("answer", str(data)))

st.divider()
st.subheader("3. Create Job")
job_title = st.text_input("Job Title", placeholder="AI Engineer")
job_desc = st.text_area("Job Description",
    placeholder="Python, FastAPI, PostgreSQL, pgvector, RAG, LangGraph, Docker")
if st.button("Create Job"):
    data = safe_json(requests.post(f"{API}/jobs",
                     json={"title": job_title, "description": job_desc}))
    if data and "job_id" in data:
        st.session_state.job_id = data["job_id"]
        st.success(f"Job created. Job ID: {data['job_id']}")
    elif data:
        st.error(data)

if st.session_state.job_id:
    st.info(f"Current Job ID: {st.session_state.job_id}")

st.divider()
st.subheader("4. Matching")
if st.session_state.doc_id and st.session_state.job_id:
    payload = {"doc_id": st.session_state.doc_id, "job_id": st.session_state.job_id}

    if st.button("Match Resume to Job"):
        with st.spinner("Matching..."):
            data = safe_json(requests.post(f"{API}/match", json=payload, timeout=300))
        if data and "skill_score_percent" in data:
            show_score(data)
            st.markdown(data.get("analysis", ""))
        elif data:
            st.error(data)

    if st.button("Run Multi-Agent"):
        with st.spinner("Agents are working..."):
            data = safe_json(requests.post(f"{API}/multi-agent", json=payload, timeout=300))
        if data and "skill_score_percent" in data:
            show_score(data)
            for title, key in [("Agent 1: Extractor", "agent_1_extractor"),
                               ("Agent 2: Matcher", "agent_2_matcher"),
                               ("Agent 3: Interviewer", "agent_3_interviewer"),
                               ("Agent 4: Decision", "agent_4_decision")]:
                st.subheader(title)
                st.markdown(data.get(key, ""))
        elif data:
            st.error(data)
else:
    st.info("Match panna Resume upload + Job create rendu-me venum")

if st.session_state.job_id and st.button("Candidate Ranking"):
    with st.spinner("Ranking..."):
        data = safe_json(requests.get(f"{API}/ranking/{st.session_state.job_id}", timeout=300))
    if isinstance(data, list) and data:
        st.table([{ "Rank": r["rank"], "Resume": r["filename"],
                    "Skill Score %": r["skill_score_percent"],
                    "Matched": ", ".join(r["matched_skills"]),
                    "Missing": ", ".join(r["missing_skills"])} for r in data])
    elif data == []:
        st.warning("Ranking empty. First ovvoru resume-vayum Match pannunga pa")
    elif data:
        st.error(data)
