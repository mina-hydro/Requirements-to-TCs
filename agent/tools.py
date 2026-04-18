import os
import re
import requests
import urllib3
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
from pathlib import Path

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
load_dotenv(Path(__file__).parent.parent / ".env")

JIRA_BASE_URL = os.getenv("JIRA_BASE_URL", "").rstrip("/")
JIRA_EMAIL = os.getenv("JIRA_EMAIL", "")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "")

auth = HTTPBasicAuth(JIRA_EMAIL, JIRA_API_TOKEN)
headers = {"Accept": "application/json", "Content-Type": "application/json"}


def extract_ticket_key(url: str) -> str:
    match = re.search(r"([A-Z]+-\d+)", url)
    if not match:
        raise ValueError(f"Could not extract ticket key from: {url}")
    return match.group(1)


def fetch_ticket(ticket_key: str) -> dict:
    url = f"{JIRA_BASE_URL}/rest/api/3/issue/{ticket_key}"
    response = requests.get(url, auth=auth, headers=headers, verify=False)
    if not response.ok:
        raise ValueError(f"Jira error {response.status_code}: {response.text}")
    data = response.json()
    fields = data.get("fields", {})
    description = _extract_adf_text(fields.get("description") or {})
    acceptance_criteria = _extract_acceptance_criteria(description)
    return {
        "summary": fields.get("summary", ""),
        "description": description,
        "acceptance_criteria": acceptance_criteria,
    }


def post_comment(ticket_key: str, comment_text: str) -> bool:
    """Post a plain-text comment to a Jira ticket."""
    url = f"{JIRA_BASE_URL}/rest/api/3/issue/{ticket_key}/comment"
    payload = {
        "body": {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": comment_text}]
                }
            ]
        }
    }
    response = requests.post(url, auth=auth, headers=headers, json=payload, verify=False)
    if not response.ok:
        raise ValueError(f"Jira comment error {response.status_code}: {response.text}")
    return True


def create_subtask(parent_key: str, title: str, description: str) -> str:
    parent_url = f"{JIRA_BASE_URL}/rest/api/3/issue/{parent_key}"
    parent_data = requests.get(parent_url, auth=auth, headers=headers, verify=False).json()
    project_key = parent_data["fields"]["project"]["key"]

    meta_url = f"{JIRA_BASE_URL}/rest/api/3/issue/createmeta?projectKeys={project_key}&expand=projects.issuetypes"
    meta = requests.get(meta_url, auth=auth, headers=headers, verify=False).json()

    issue_types = meta["projects"][0]["issuetypes"]
    subtask_type = next((t for t in issue_types if t.get("subtask") is True), None)

    if not subtask_type:
        subtask_type = next(
            (t for t in issue_types if t["name"] == "Task"),
            issue_types[0]
        )

    payload = {
        "fields": {
            "project": {"key": project_key},
            "summary": title,
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {"type": "paragraph", "content": [{"type": "text", "text": description}]}
                ],
            },
            "issuetype": {"id": subtask_type["id"]},
        }
    }

    if subtask_type.get("subtask"):
        payload["fields"]["parent"] = {"key": parent_key}

    url = f"{JIRA_BASE_URL}/rest/api/3/issue"
    response = requests.post(url, auth=auth, headers=headers, json=payload, verify=False)
    if not response.ok:
        raise ValueError(f"Jira error {response.status_code}: {response.text}")
    return response.json()["key"]


def _extract_adf_text(adf: dict) -> str:
    if not adf:
        return ""
    texts = []
    if adf.get("type") == "text":
        texts.append(adf.get("text", ""))
    for child in adf.get("content", []):
        texts.append(_extract_adf_text(child))
    return " ".join(t for t in texts if t).strip()


def _extract_acceptance_criteria(description: str) -> str:
    lower = description.lower()
    for marker in ["acceptance criteria", "ac:", "acceptance:"]:
        idx = lower.find(marker)
        if idx != -1:
            return description[idx:].strip()
    return ""
