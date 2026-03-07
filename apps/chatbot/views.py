import json
import time
from datetime import date

from django.http import StreamingHttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings

# 2026 Modern SDK Imports
from google import genai
from google.genai import errors

from apps.organizations.permissions import IsOrgAdmin
from apps.audit_logs.models import AuditLog

# Initialize the Gemini Client once at the module level
client = genai.Client(api_key=settings.GEMINI_API_KEY)

# --- Helper Functions ---

def get_todays_logs_context(org_id: int) -> str:
    today = date.today()
    logs = AuditLog.objects.filter(
        organization_id=org_id,
        created_at__date=today,
    ).select_related("actor").order_by("created_at")

    if not logs.exists():
        return "No activity recorded today."

    lines = [f"Activity log for {today}:"]
    for log in logs:
        actor = log.actor.email if log.actor else "unknown"
        lines.append(f"  [{log.created_at.strftime('%H:%M')}] {actor} → {log.action}: {log.details}")

    return "\n".join(lines)


def build_prompt(question: str, logs_context: str) -> str:
    return f"""You are an assistant helping an organization admin understand their system activity.
Today's activity log:
{logs_context}

Admin question: {question}
Answer clearly based on the logs above."""


# --- Gemini Implementation (Modern SDK) ---

def stream_gemini(prompt: str):
    """Generator for SSE-formatted tokens with basic error handling."""
    try:
        # Using Gemini 2.0 Flash - the current balanced standard
        response = client.models.generate_content_stream(
            model='gemini-2.0-flash',
            contents=prompt,
        )
        for chunk in response:
            if chunk.text:
                yield f"data: {json.dumps({'token': chunk.text})}\n\n"
    except errors.ClientError as e:
        # Check for status code 429 using the .code attribute
        error_msg = "Rate limit exceeded." if e.code == 429 else str(e)
        yield f"data: {json.dumps({'error': error_msg})}\n\n"
    
    yield "data: [DONE]\n\n"


def call_gemini(prompt: str, retries=3) -> str:
    """Non-streaming call with retry logic for 429 errors."""
    for attempt in range(retries):
        try:
            response = client.models.generate_content(
                model='gemini-2.0-flash',
                contents=prompt
            )
            return response.text
        except errors.ClientError as e:
            # FIXED: Using .code as per the 2026 SDK specification
            if e.code == 429:
                if attempt < retries - 1:
                    # Exponential backoff: 6s, 12s...
                    time.sleep(6 * (attempt + 1))
                    continue
                else:
                    return "The AI service is currently busy (Quota Exceeded). Please try again in a few minutes."
            raise e
    return "Failed to get a response from the AI."


# --- View ---

class ChatbotView(APIView):
    permission_classes = [IsOrgAdmin]

    def post(self, request, id):
        question = request.data.get("question", "").strip()
        should_stream = request.data.get("stream", False)

        if not question:
            return Response({"detail": "Question is required."}, status=status.HTTP_400_BAD_REQUEST)

        logs_context = get_todays_logs_context(id)
        prompt = build_prompt(question, logs_context)
        
        # Default to Gemini, fallback logic can be added here
        provider = getattr(settings, "AI_PROVIDER", "gemini")

        if should_stream:
            return StreamingHttpResponse(
                stream_gemini(prompt),
                content_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "X-Accel-Buffering": "no",
                },
            )
        else:
            try:
                answer = call_gemini(prompt)
                return Response({"answer": answer})
            except Exception as e:
                return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
