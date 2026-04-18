from typing import Optional
from pydantic import BaseModel


class AgentState(BaseModel):
    # Input
    jira_ticket_url: str = ""
    ticket_key: str = ""

    # Fetched from Jira
    ticket_summary: str = ""
    ticket_description: str = ""
    acceptance_criteria: str = ""

    # AI review output
    review_findings: str = ""
    review_approved: bool = False

    # Generated test cases
    test_cases: list[dict] = []
    tcs_approved: bool = False

    # TC refinement feedback from user
    refine_feedback: str = ""

    # Final output
    created_subtask_keys: list[str] = []
    error: Optional[str] = None
