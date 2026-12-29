from app.schemas.analysis import AnalysisRequest


def build_prompt(request: AnalysisRequest) -> str:
    return f"""
You are an expert software engineer.

Analyze the following debugging information.

Language:
{request.language}

Framework:
{request.framework}

Stack Trace:
{request.stack_trace}

Logs:
{request.logs}

Code:
{request.code}

Return ONLY valid JSON.

Use exactly this schema:

{{
  "summary": "...",
  "root_cause": "...",
  "suggested_fix": "..."
}}

Do not include markdown.
Do not include code fences.
Do not include explanations outside the JSON.
"""