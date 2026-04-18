# Jira TC Agent

AI-powered test case generator using LangGraph + Groq + Jira Cloud.

## Setup

```bash
# 1. Clone and enter the project
cd jira-tc-agent

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your Groq API key and Jira credentials
```

## Get your credentials

- **Groq API key**: https://console.groq.com/keys (free, no credit card)
- **Jira API token**: https://id.atlassian.com/manage-profile/security/api-tokens

## Run

```bash
python main.py
```

API will be at http://localhost:8000
Interactive docs at http://localhost:8000/docs

## Usage flow

### Step 1 — Start
```bash
POST /run/start
{ "jira_ticket_url": "https://nadora.atlassian.net/browse/PROJ-42" }
```
Returns: `thread_id` + AI review findings

### Step 2 — Approve review
```bash
POST /run/approve-review
{ "thread_id": "...", "approved": true }
```
Returns: generated test cases

### Step 3 — Approve test cases
```bash
POST /run/approve-tcs
{ "thread_id": "...", "approved": true }
```
Returns: created Jira subtask keys

## Swap the LLM later

In `agent/nodes.py`, change:
```python
llm = ChatGroq(model="llama-3.3-70b-versatile", ...)
```
To Claude:
```python
from langchain_anthropic import ChatAnthropic
llm = ChatAnthropic(model="claude-sonnet-4-20250514", ...)
```
Or GPT-4:
```python
from langchain_openai import ChatOpenAI
llm = ChatOpenAI(model="gpt-4o", ...)
```
# Requirements-to-TCs
# Requirements-to-TCs
