"use client";
import { useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const SAMPLE = "Users sign in with email and password. The account locks for 15 minutes after 5 failed attempts.";
const wide = { width: "100%", padding: 8, marginBottom: 8, boxSizing: "border-box" };

export default function Home() {
  const [password, setPassword] = useState("");
  const [text, setText] = useState(SAMPLE);
  const [comment, setComment] = useState("");
  const [job, setJob] = useState(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function call(path, body) {
    const res = await fetch(API + path, {
      method: body ? "POST" : "GET",
      headers: { "Content-Type": "application/json", "X-Password": password },
      body: body && JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check your input");
    return data;
  }

  async function analyse() {
    setBusy(true); setJob(null); setMessage("Agents are working. This can take a few minutes.");
    try {
      const { job_id } = await call("/analyse", { text });
      let data;
      do {
        await new Promise((r) => setTimeout(r, 3000));
        data = await call(`/jobs/${job_id}`);
      } while (data.state === "running");
      if (data.state === "failed") throw new Error(data.error);
      setJob({ ...data, id: job_id }); setMessage("");
    } catch (e) { setMessage(e.message); }
    setBusy(false);
  }

  async function decide(status) {
    try {
      await call(`/jobs/${job.id}/decision`, { status, comment });
      setJob(null); setComment(""); setMessage(`Saved: ${status}`);
    } catch (e) { setMessage(e.message); }
  }

  return (
    <main>
      <h1>AI Requirement Copilot</h1>
      <input style={wide} type="password" placeholder="Demo password" value={password} onChange={(e) => setPassword(e.target.value)} />
      <textarea style={wide} rows={6} value={text} onChange={(e) => setText(e.target.value)} />
      <button onClick={analyse} disabled={busy}>Analyse</button>
      <p role="status">{message}</p>
      {job && (
        <section>
          <pre style={{ whiteSpace: "pre-wrap", overflowX: "auto" }}>{job.report}</pre>
          <input style={wide} placeholder="Comment for the agents" value={comment} onChange={(e) => setComment(e.target.value)} />
          <button onClick={() => decide("Approved")}>Approve</button>{" "}
          <button onClick={() => decide("Rejected")}>Reject</button>
        </section>
      )}
    </main>
  );
}
