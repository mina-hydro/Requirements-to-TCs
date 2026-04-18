from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from agent.graph import graph
from agent.state import AgentState
from agent.tools import post_comment
from agent.nodes import refine_tcs_node

app = FastAPI(title="Jira TC Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request models ─────────────────────────────────────────────────────────────

class StartRequest(BaseModel):
    jira_ticket_url: str

class ApproveReviewRequest(BaseModel):
    thread_id: str
    approved: bool

class PostFindingsRequest(BaseModel):
    thread_id: str

class RefineTCsRequest(BaseModel):
    thread_id: str
    feedback: str

class ApproveTCsRequest(BaseModel):
    thread_id: str
    approved: bool


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.post("/run/start")
def start_run(req: StartRequest):
    """Step 1: Fetch ticket and run AI review. Returns findings."""
    thread_id = req.jira_ticket_url
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = AgentState(jira_ticket_url=req.jira_ticket_url)

    result = graph.invoke(initial_state, config=config)

    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])

    return {
        "thread_id": thread_id,
        "ticket_key": result["ticket_key"],
        "ticket_summary": result["ticket_summary"],
        "review_findings": result["review_findings"],
    }


@app.post("/run/post-findings-comment")
def post_findings_comment(req: PostFindingsRequest):
    """Post the AI review findings as a Jira comment on the ticket."""
    config = {"configurable": {"thread_id": req.thread_id}}
    current = graph.get_state(config)
    state = current.values

    ticket_key = state.get("ticket_key", "")
    findings = state.get("review_findings", "")

    if not ticket_key or not findings:
        raise HTTPException(status_code=400, detail="No findings available to post.")

    comment_text = f"QA Review Findings (AI-generated)\n\n{findings}"
    post_comment(ticket_key, comment_text)

    return {"message": f"Findings posted as comment on {ticket_key}."}


@app.post("/run/approve-review")
def approve_review(req: ApproveReviewRequest):
    """Step 2: Approve the review — triggers TC generation."""
    config = {"configurable": {"thread_id": req.thread_id}}

    if not req.approved:
        return {"message": "Cancelled."}

    graph.update_state(config, {"review_approved": True})
    result = graph.invoke(None, config=config)

    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])

    return {
        "thread_id": req.thread_id,
        "test_cases": result["test_cases"],
    }


@app.post("/run/refine-tcs")
def refine_tcs(req: RefineTCsRequest):
    """Refine the generated TCs based on user feedback without restarting the flow."""
    config = {"configurable": {"thread_id": req.thread_id}}
    current = graph.get_state(config)
    state_values = current.values

    # Build a temporary state and run the refine node directly
    current_state = AgentState(**state_values)
    current_state = current_state.model_copy(update={"refine_feedback": req.feedback})
    refined_state = refine_tcs_node(current_state)

    # Persist the refined TCs back into the graph checkpoint
    graph.update_state(config, {"test_cases": refined_state.test_cases})

    return {
        "thread_id": req.thread_id,
        "test_cases": refined_state.test_cases,
    }


@app.post("/run/approve-tcs")
def approve_tcs(req: ApproveTCsRequest):
    """Step 3: Approve TCs — posts them to Jira as subtasks."""
    config = {"configurable": {"thread_id": req.thread_id}}

    if not req.approved:
        return {"message": "Rejected."}

    graph.update_state(config, {"tcs_approved": True})
    result = graph.invoke(None, config=config)

    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])

    return {
        "thread_id": req.thread_id,
        "created_subtasks": result["created_subtask_keys"],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
