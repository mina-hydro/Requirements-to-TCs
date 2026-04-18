import requests
import urllib3
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
import os

urllib3.disable_warnings()
load_dotenv(r"C:\Langchain\.env")  # explicit path

auth = HTTPBasicAuth(os.getenv("JIRA_EMAIL"), os.getenv("JIRA_API_TOKEN"))
headers = {"Accept": "application/json"}

r = requests.get("https://nadora.atlassian.net/rest/api/3/myself", auth=auth, verify=False)
print("Status:", r.status_code)
print("Email from env:", os.getenv("JIRA_EMAIL"))
print("Token from env:", os.getenv("JIRA_API_TOKEN")[:10] if os.getenv("JIRA_API_TOKEN") else "NOT LOADED")
print("Raw:", r.text[:300])