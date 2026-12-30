import os
from crewai import Agent, Task, Crew, Process, LLM
from dotenv import load_dotenv

load_dotenv()

llm = LLM(
    model="groq/qwen/qwen3.8-27b",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.2,
    max_tokens=500,
)

def run_crew(resume, title, description, skills):
    extractor = Agent(
        role="Resume Extractor",
        goal="Extract skills, experience and education from the resume",
        backstory="You are an expert resume parser.",
        llm=llm, verbose=False,
    )
    matcher = Agent(
        role="Job Matcher",
        goal="Compare candidate profile with the job and explain match and gaps",
        backstory="You are a senior recruiter.",
        llm=llm, verbose=False,
    )
    interviewer = Agent(
        role="Interviewer",
        goal="Create 5 interview questions based on match and gaps",
        backstory="You are a technical interviewer.",
        llm=llm, verbose=False,
    )
    decision = Agent(
        role="Decision Maker",
        goal="Give Shortlist, Hold or Reject with short reason",
        backstory="You are a hiring manager.",
        llm=llm, verbose=False,
    )

    t1 = Task(
        description=f"Extract skills, experience, education as bullets from this resume:\n{resume[:4000]}",
        expected_output="Bullet list of skills, experience, education",
        agent=extractor,
    )
    t2 = Task(
        description=f"""Compare the extracted profile with this job.
Job: {title}
{description}
Skill score: {skills['skill_score_percent']}%
Matched: {skills['matched_skills']}
Missing: {skills['missing_skills']}
Explain match and gaps in short.""",
        expected_output="Short match explanation with gaps",
        agent=matcher,
        context=[t1],
    )
    t3 = Task(
        description="Create 5 short interview questions from the match analysis, focus on missing skills.",
        expected_output="5 numbered interview questions",
        agent=interviewer,
        context=[t2],
    )
    t4 = Task(
        description=f"""Skill score: {skills['skill_score_percent']}%
Based on the match analysis, give Shortlist / Hold / Reject with 2 line reason.""",
        expected_output="Decision with 2 line reason",
        agent=decision,
        context=[t2],
    )

    crew = Crew(
        agents=[extractor, matcher, interviewer, decision],
        tasks=[t1, t2, t3, t4],
        process=Process.sequential,
        verbose=False,
    )
    crew.kickoff()

    return {
        "agent_1_extractor": t1.output.raw,
        "agent_2_matcher": t2.output.raw,
        "agent_3_interviewer": t3.output.raw,
        "agent_4_decision": t4.output.raw,
    }