import json
import time
from datetime import date
from django.http import StreamingHttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
from asgiref.sync import async_to_sync

from google import genai
from google.genai import errors

from apps.organizations.permissions import IsOrgAdmin
from apps.audit_logs.models import AuditLog
from apps.chatbot.services import get_openai_service

# --- Gemini client (module-level, lazy via settings) ---
def _get_gemini_client():
    return genai.Client(api_key=settings.GEMINI_API_KEY)

gemini_client = None  # keep for test patching compatibility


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
        # Use action field directly (no get_action_display needed)
        lines.append(f"  [{log.created_at.strftime('%H:%M')}] {actor} → {log.action}: {log.details}")

    return "\n".join(lines)


def build_prompt(question: str, logs_context: str) -> str:
    return f"""You are an assistant helping an organization admin understand their system activity.
Today's activity log:
{logs_context}

Admin question: {question}
Answer clearly based on the logs above."""


# --- Gemini ---

def get_gemini_model_name():
    """Get the correct Gemini model name with fallback options"""
    model_name = getattr(settings, 'GEMINI_MODEL', 'gemini-2.0-flash')
    
    # Map of supported model names for the new SDK
    supported_models = {
        'gemini-2.0-flash': 'gemini-2.0-flash',
        'gemini-2.0-flash-001': 'gemini-2.0-flash-001',
        'gemini-2.5-flash': 'gemini-2.5-flash',
        'gemini-2.5-pro': 'gemini-2.5-pro',
        'gemini-pro': 'gemini-2.0-flash',  # Redirect to working model
        'gemini-1.5-flash': 'gemini-2.0-flash',  # Redirect to working model
        'gemini-1.5-pro': 'gemini-2.0-flash',  # Redirect to working model
        'gemini-1.0-pro': 'gemini-2.0-flash',  # Redirect to working model
    }
    
    return supported_models.get(model_name, 'gemini-2.0-flash')


def stream_gemini(prompt: str):
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        model_name = get_gemini_model_name()
        
        response = client.models.generate_content_stream(
            model=model_name,
            contents=prompt,
        )
        for chunk in response:
            if chunk.text:
                yield f"data: {json.dumps({'token': chunk.text})}\n\n"
    except errors.ClientError as e:
        error_msg = "Rate limit exceeded." if e.code == 429 else str(e)
        yield f"data: {json.dumps({'error': error_msg})}\n\n"
    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n"
    yield "data: [DONE]\n\n"


def call_gemini(prompt: str, retries=3) -> str:
    # Try multiple model names if one fails
    model_names_to_try = [
        get_gemini_model_name(),
        'gemini-2.0-flash',
        'gemini-2.0-flash-001',
        'gemini-2.5-flash',
        'gemini-2.5-pro',
    ]
    
    last_error = None
    
    for model_name in model_names_to_try:
        for attempt in range(retries):
            try:
                client = genai.Client(api_key=settings.GEMINI_API_KEY)
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                return response.text
            except errors.ClientError as e:
                last_error = e
                if hasattr(e, 'code') and e.code == 429:
                    if attempt < retries - 1:
                        time.sleep(6 * (attempt + 1))
                        continue
                elif 'not found' in str(e).lower():
                    # Try next model name
                    break
                else:
                    return f"Error calling Gemini API: {str(e)}"
            except Exception as e:
                last_error = e
                return f"Error calling Gemini API: {str(e)}"
    
    # If we get here, all models failed
    return f"Error calling Gemini API: All models failed. Last error: {str(last_error)}"


# --- OpenAI (async internally, called via async_to_sync) ---

async def _stream_openai_async(prompt: str):
    try:
        openai_service = get_openai_service()
        if not openai_service.is_available():
            yield f"data: {json.dumps({'error': 'OpenAI API key is not configured'})}\n\n"
            yield "data: [DONE]\n\n"
            return
        response = await openai_service.get_chat_response(prompt, stream=True)
        if hasattr(response, '__aiter__'):
            async for token in response:
                yield f"data: {json.dumps({'token': token})}\n\n"
        else:
            yield f"data: {json.dumps({'error': response})}\n\n"
    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n"
    yield "data: [DONE]\n\n"


def stream_openai(prompt: str):
    """Sync generator that drives the async OpenAI stream."""
    import asyncio
    loop = asyncio.new_event_loop()
    try:
        ait = _stream_openai_async(prompt)
        while True:
            try:
                chunk = loop.run_until_complete(ait.__anext__())
                yield chunk
            except StopAsyncIteration:
                break
    finally:
        loop.close()


def call_openai(prompt: str) -> str:
    async def _call():
        try:
            openai_service = get_openai_service()
            if not openai_service.is_available():
                return "OpenAI API key is not configured."
            return await openai_service.get_chat_response(prompt, stream=False)
        except Exception as e:
            return f"Error calling OpenAI API: {str(e)}"
    return async_to_sync(_call)()


# --- View (synchronous — DRF APIView does not support async def in Django 4.2) ---

class ChatbotView(APIView):
    permission_classes = [IsOrgAdmin]

    def post(self, request, id):
        question = request.data.get("question", "").strip()
        should_stream = request.data.get("stream", False)

        if not question:
            return Response(
                {"detail": "Question is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        logs_context = get_todays_logs_context(id)
        prompt = build_prompt(question, logs_context)
        provider = getattr(settings, "AI_PROVIDER", "gemini")

        if should_stream:
            generator = stream_openai(prompt) if provider == "openai" else stream_gemini(prompt)
            return StreamingHttpResponse(
                generator,
                content_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )
        else:
            answer = call_openai(prompt) if provider == "openai" else call_gemini(prompt)
            return Response({"answer": answer})