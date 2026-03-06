# """
# Chatbot View

# POST /organizations/{id}/audit-logs/ask

# This is the most complex endpoint. It:
# 1. Retrieves TODAY's audit logs for the organization
# 2. Formats them as context for the LLM
# 3. Sends the admin's question + context to the LLM
# 4. Optionally STREAMS the response token-by-token

# Streaming explanation:
#   - Normal API response: wait → wait → wait → get full response
#   - Streaming: get tokens as they are generated, display progressively
#   - Django uses StreamingHttpResponse for this
#   - The client receives Server-Sent Events (SSE) format

# Why streaming?
#   - LLM responses can take 5-30 seconds for long answers
#   - Streaming gives the user instant feedback (feels faster)
#   - Required by the task when "stream": true
# """
# import json
# from datetime import date

# from django.http import StreamingHttpResponse
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from django.conf import settings

# from apps.organizations.permissions import IsOrgAdmin
# from apps.audit_logs.models import AuditLog


# def get_todays_logs_context(org_id: int) -> str:
#     """
#     Retrieve today's audit logs and format them as readable text for the LLM.
#     We only send TODAY's logs to keep the context short and relevant.
#     """
#     today = date.today()
#     logs = AuditLog.objects.filter(
#         organization_id=org_id,
#         created_at__date=today,
#     ).select_related("actor").order_by("created_at")

#     if not logs.exists():
#         return "No activity recorded today."

#     lines = [f"Activity log for {today}:"]
#     for log in logs:
#         actor = log.actor.email if log.actor else "unknown"
#         lines.append(f"  [{log.created_at.strftime('%H:%M')}] {actor} → {log.action}: {log.details}")

#     return "\n".join(lines)


# def build_prompt(question: str, logs_context: str) -> str:
#     return f"""You are an assistant helping an organization admin understand their system activity.

# Here is today's activity log:
# {logs_context}

# Admin question: {question}

# Please provide a clear, concise answer based on the activity log above."""


# # ── OpenAI Implementation ─────────────────────────────────────────────────────

# def stream_openai(prompt: str):
#     """Generator that yields SSE-formatted tokens from OpenAI streaming API."""
#     import openai
#     client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)

#     with client.chat.completions.create(
#         model="gpt-4o-mini",
#         messages=[{"role": "user", "content": prompt}],
#         stream=True,
#     ) as stream:
#         for chunk in stream:
#             delta = chunk.choices[0].delta
#             if delta.content:
#                 # SSE format: "data: {json}\n\n"
#                 yield f"data: {json.dumps({'token': delta.content})}\n\n"
#     yield "data: [DONE]\n\n"


# def call_openai(prompt: str) -> str:
#     """Non-streaming OpenAI call."""
#     import openai
#     client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
#     response = client.chat.completions.create(
#         model="gpt-4o-mini",
#         messages=[{"role": "user", "content": prompt}],
#     )
#     return response.choices[0].message.content


# # ── Gemini Implementation ─────────────────────────────────────────────────────

# def stream_gemini(prompt: str):
#     """Generator that yields SSE-formatted tokens from Gemini streaming API."""
#     import google.generativeai as genai
#     genai.configure(api_key=settings.GEMINI_API_KEY)
#     model = genai.GenerativeModel("gemini-1.5-flash")

#     response = model.generate_content(prompt, stream=True)
#     for chunk in response:
#         if chunk.text:
#             yield f"data: {json.dumps({'token': chunk.text})}\n\n"
#     yield "data: [DONE]\n\n"


# def call_gemini(prompt: str) -> str:
#     import google.generativeai as genai
#     genai.configure(api_key=settings.GEMINI_API_KEY)
#     model = genai.GenerativeModel("gemini-1.5-flash")
#     response = model.generate_content(prompt)
#     return response.text


# # ── View ──────────────────────────────────────────────────────────────────────

# class ChatbotView(APIView):
#     """
#     POST /organizations/{id}/audit-logs/ask

#     Request body:
#       { "question": "how many users created today?", "stream": true }
#     """
#     permission_classes = [IsOrgAdmin]

#     def post(self, request, id):
#         question = request.data.get("question", "").strip()
#         should_stream = request.data.get("stream", False)

#         if not question:
#             return Response(
#                 {"detail": "Question is required."},
#                 status=status.HTTP_400_BAD_REQUEST,
#             )

#         # Build context from today's audit logs
#         logs_context = get_todays_logs_context(id)
#         prompt = build_prompt(question, logs_context)

#         provider = settings.AI_PROVIDER

#         if should_stream:
#             # Return a streaming HTTP response
#             if provider == "gemini":
#                 generator = stream_gemini(prompt)
#             else:
#                 generator = stream_openai(prompt)

#             return StreamingHttpResponse(
#                 generator,
#                 content_type="text/event-stream",
#                 headers={
#                     "Cache-Control": "no-cache",
#                     "X-Accel-Buffering": "no",   # disable nginx buffering
#                 },
#             )
#         else:
#             # Return full response at once
#             if provider == "gemini":
#                 answer = call_gemini(prompt)
#             else:
#                 answer = call_openai(prompt)

#             return Response({"answer": answer})
import json
import logging
from datetime import date

from django.http import StreamingHttpResponse
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from apps.organizations.permissions import IsOrgAdmin
from apps.audit_logs.models import AuditLog

logger = logging.getLogger(__name__)


def get_todays_logs_context(org_id: int) -> str:
    """
    Retrieve today's audit logs and format them as readable text for the LLM.
    We only send TODAY's logs to keep the context short and relevant.
    """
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

Here is today's activity log:
{logs_context}

Admin question: {question}

Please provide a clear, concise answer based on the activity log above."""


class ChatbotView(APIView):
    """
    POST /organizations/{id}/audit-logs/ask

    Request body:
      { "question": "how many users created today?", "stream": true }
    """
    permission_classes = [IsOrgAdmin]

    def post(self, request, id):
        try:
            question = request.data.get("question", "").strip()
            should_stream = request.data.get("stream", False)

            if not question:
                return Response(
                    {"detail": "Question is required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Build context from today's audit logs
            try:
                logs_context = get_todays_logs_context(id)
                prompt = build_prompt(question, logs_context)
            except Exception as e:
                logger.error(f"Error building context for org {id}: {str(e)}")
                return Response(
                    {"detail": "Failed to retrieve audit logs"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            provider = getattr(settings, 'AI_PROVIDER', 'openai')
            
            if should_stream:
                return self._handle_streaming_response(provider, prompt)
            else:
                return self._handle_sync_response(provider, prompt)
                
        except Exception as e:
            logger.error(f"Unexpected error in ChatbotView: {str(e)}", exc_info=True)
            return Response(
                {"detail": "An unexpected error occurred"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    
    def _handle_streaming_response(self, provider, prompt):
        """Handle streaming response with error handling"""
        try:
            if provider == "gemini":
                generator = self._safe_stream_gemini(prompt)
            else:  # default to openai
                generator = self._safe_stream_openai(prompt)
            
            return StreamingHttpResponse(
                generator,
                content_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "X-Accel-Buffering": "no",
                },
            )
        except Exception as e:
            logger.error(f"Streaming error: {str(e)}")
            return Response(
                {"detail": f"Failed to initialize streaming: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    
    def _safe_stream_openai(self, prompt):
        """Safe wrapper for OpenAI streaming"""
        try:
            import openai
            from openai import OpenAIError
            
            api_key = getattr(settings, 'OPENAI_API_KEY', None)
            if not api_key:
                yield f"data: {json.dumps({'error': 'OpenAI API key not configured'})}\n\n"
                yield "data: [DONE]\n\n"
                return
            
            client = openai.OpenAI(api_key=api_key)
            
            with client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                stream=True,
            ) as stream:
                for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                        yield f"data: {json.dumps({'token': chunk.choices[0].delta.content})}\n\n"
            yield "data: [DONE]\n\n"
            
        except ImportError:
            yield f"data: {json.dumps({'error': 'OpenAI package not installed'})}\n\n"
            yield "data: [DONE]\n\n"
        except OpenAIError as e:
            yield f"data: {json.dumps({'error': f'OpenAI API error: {str(e)}'})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': f'Unexpected error: {str(e)}'})}\n\n"
            yield "data: [DONE]\n\n"
    
    def _safe_stream_gemini(self, prompt):
        """Safe wrapper for Gemini streaming"""
        try:
            import google.generativeai as genai
            from google.api_core import exceptions
            
            api_key = getattr(settings, 'GEMINI_API_KEY', None)
            if not api_key:
                yield f"data: {json.dumps({'error': 'Gemini API key not configured'})}\n\n"
                yield "data: [DONE]\n\n"
                return
            
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            
            response = model.generate_content(prompt, stream=True)
            for chunk in response:
                if chunk.text:
                    yield f"data: {json.dumps({'token': chunk.text})}\n\n"
            yield "data: [DONE]\n\n"
            
        except ImportError:
            yield f"data: {json.dumps({'error': 'Google Generative AI package not installed'})}\n\n"
            yield "data: [DONE]\n\n"
        except exceptions.GoogleAPIError as e:
            yield f"data: {json.dumps({'error': f'Gemini API error: {str(e)}'})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': f'Unexpected error: {str(e)}'})}\n\n"
            yield "data: [DONE]\n\n"
    
    def _handle_sync_response(self, provider, prompt):
        """Handle synchronous response with error handling"""
        try:
            if provider == "gemini":
                answer = self._safe_call_gemini(prompt)
            else:  # default to openai
                answer = self._safe_call_openai(prompt)
            
            if answer is None:
                return Response(
                    {"detail": "Failed to get response from AI provider"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )
            
            return Response({"answer": answer})
            
        except Exception as e:
            logger.error(f"Sync response error: {str(e)}")
            return Response(
                {"detail": f"Error generating response: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    
    def _safe_call_openai(self, prompt):
        """Safe wrapper for OpenAI sync call"""
        try:
            import openai
            from openai import OpenAIError
            
            api_key = getattr(settings, 'OPENAI_API_KEY', None)
            if not api_key:
                logger.error("OpenAI API key not configured")
                return None
            
            client = openai.OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
            )
            return response.choices[0].message.content
            
        except ImportError:
            logger.error("OpenAI package not installed")
            return None
        except OpenAIError as e:
            logger.error(f"OpenAI API error: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error in OpenAI call: {str(e)}")
            return None
    
    def _safe_call_gemini(self, prompt):
        """Safe wrapper for Gemini sync call"""
        try:
            import google.generativeai as genai
            from google.api_core import exceptions
            
            api_key = getattr(settings, 'GEMINI_API_KEY', None)
            if not api_key:
                logger.error("Gemini API key not configured")
                return None
            
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)
            return response.text
            
        except ImportError:
            logger.error("Google Generative AI package not installed")
            return None
        except exceptions.GoogleAPIError as e:
            logger.error(f"Gemini API error: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error in Gemini call: {str(e)}")
            return None