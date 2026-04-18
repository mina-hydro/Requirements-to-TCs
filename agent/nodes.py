import os
import json
from dotenv import load_dotenv
from pathlib import Path
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from agent.state import AgentState
from agent.tools import extract_ticket_key, fetch_ticket, create_subtask

load_dotenv(Path(__file__).parent.parent / ".env")

llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.3,
)


def fetch_requirement_node(state: AgentState) -> AgentState:
    try:
        ticket_key = extract_ticket_key(state.jira_ticket_url)
        ticket_data = fetch_ticket(ticket_key)
        return state.model_copy(update={
            "ticket_key": ticket_key,
            "ticket_summary": ticket_data["summary"],
            "ticket_description": ticket_data["description"],
            "acceptance_criteria": ticket_data["acceptance_criteria"],
        })
    except Exception as e:
        return state.model_copy(update={"error": str(e)})


def review_requirement_node(state: AgentState) -> AgentState:
    prompt = f"""You are a senior QA analyst reviewing a Jira ticket before test case creation.

Ticket: {state.ticket_key}
Summary: {state.ticket_summary}
Description: {state.ticket_description}
Acceptance Criteria: {state.acceptance_criteria or "Not provided"}

Review this requirement and identify:
1. Ambiguities (unclear or vague statements)
2. Missing information (things a tester would need to know)
3. Untestable acceptance criteria
4. Edge cases not covered in the ACs

Be specific and reference the actual text. If the requirement is clear and complete, say so.
Format your response as a numbered list of findings, or "No findings - requirement is clear and complete."
"""
    response = llm.invoke([
        SystemMessage(content="You are a senior QA analyst. Be concise and specific."),
        HumanMessage(content=prompt),
    ])
    return state.model_copy(update={"review_findings": response.content})


def generate_tcs_node(state: AgentState) -> AgentState:
    prompt = f"""You are a QA engineer. Generate comprehensive test cases for this Jira ticket.

Ticket: {state.ticket_key}
Summary: {state.ticket_summary}
Description: {state.ticket_description}
Acceptance Criteria: {state.acceptance_criteria or "Not provided"}

Generate test cases covering:
- Happy path (positive scenarios)
- Negative scenarios (invalid inputs, error states)
- Edge cases (boundary values, empty states)

Return ONLY a valid JSON array with no extra text. Each item must have:
{{
  "title": "short test case title",
  "type": "positive|negative|edge",
  "steps": ["step 1", "step 2", "..."],
  "expected_result": "what should happen"
}}
"""
    response = llm.invoke([
        SystemMessage(content="You are a QA engineer. Return only valid JSON, no markdown."),
        HumanMessage(content=prompt),
    ])
    try:
        raw = response.content.strip().strip("```json").strip("```").strip()
        test_cases = json.loads(raw)
    except json.JSONDecodeError:
        test_cases = [{
            "title": "Parse error - raw output",
            "type": "error",
            "steps": [],
            "expected_result": response.content,
        }]
    return state.model_copy(update={"test_cases": test_cases})


def refine_tcs_node(state: AgentState) -> AgentState:
    """Refine existing test cases based on user feedback."""
    prompt = f"""You are a QA engineer. You previously generated test cases and the user wants changes.

Ticket: {state.ticket_key}
Summary: {state.ticket_summary}
Description: {state.ticket_description}
Acceptance Criteria: {state.acceptance_criteria or "Not provided"}

Current test cases:
{json.dumps(state.test_cases, indent=2)}

User feedback / requested changes:
{state.refine_feedback}

Apply the requested changes and return the full updated list of test cases.
Return ONLY a valid JSON array with no extra text. Each item must have:
{{
  "title": "short test case title",
  "type": "positive|negative|edge",
  "steps": ["step 1", "step 2", "..."],
  "expected_result": "what should happen"
}}
"""
    response = llm.invoke([
        SystemMessage(content="You are a QA engineer. Return only valid JSON, no markdown."),
        HumanMessage(content=prompt),
    ])
    try:
        raw = response.content.strip().strip("```json").strip("```").strip()
        test_cases = json.loads(raw)
    except json.JSONDecodeError:
        test_cases = state.test_cases  # keep existing on parse error
    return state.model_copy(update={"test_cases": test_cases, "refine_feedback": ""})


def post_to_jira_node(state: AgentState) -> AgentState:
    created_keys = []
    for tc in state.test_cases:
        steps_text = "\n".join(
            f"{i+1}. {step}" for i, step in enumerate(tc.get("steps", []))
        )
        description = (
            f"Type: {tc.get('type', '').upper()}\n\n"
            f"Steps:\n{steps_text}\n\n"
            f"Expected Result:\n{tc.get('expected_result', '')}"
        )
        key = create_subtask(
            parent_key=state.ticket_key,
            title=f"[TC] {tc.get('title', 'Test Case')}",
            description=description,
        )
        created_keys.append(key)
    return state.model_copy(update={"created_subtask_keys": created_keys})
