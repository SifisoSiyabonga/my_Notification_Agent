"""Step 2: Ask Claude which emails matter and summarize them.

What this teaches:
- Calling an LLM API with your API key (read from the ANTHROPIC_API_KEY env var).
- Structured output: instead of free text, Claude fills in a Python class
  (EmailVerdict), so the code can rely on fields like `important`.
"""

from typing import List

import anthropic
from pydantic import BaseModel

MODEL = "claude-opus-5-5"


class EmailVerdict(BaseModel):
    id: str
    important: bool
    reason: str      # why it is (or isn't) important, one short sentence
    summary: str     # one or two sentences


class Triage(BaseModel):
    emails: List[EmailVerdict]


SYSTEM_PROMPT = """You triage someone's inbox. For each email, decide if it is important:
something a person would want to see today, such as a direct message from a real person,
a deadline, a bill or payment problem, a security alert, a meeting change, or anything
needing a reply. Newsletters, promotions, social media notifications and automated
marketing are not important unless they contain something urgent.
Write a short, plain summary for every email. Return one entry per email, using its id."""


def triage_emails(emails):
    """Send the emails to Claude and get back a verdict for each one."""
    if not emails:
        return []

    client = anthropic.Anthropic()  # uses ANTHROPIC_API_KEY from your environment

    email_text = "\n\n".join(
        f"<email id=\"{e['id']}\">\nFrom: {e['from']}\nSubject: {e['subject']}\n"
        f"Date: {e['date']}\n\n{e['body']}\n</email>"
        for e in emails
    )

    response = client.messages.parse(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": email_text}],
        output_format=Triage,
    )

    if response.stop_reason == "refusal":
        print("Claude declined to process this batch of emails.")
        return []

    return response.parsed_output.emails
