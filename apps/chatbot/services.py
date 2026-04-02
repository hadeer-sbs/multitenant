import os
import logging
from dotenv import load_dotenv

logger = logging.getLogger(__name__)
load_dotenv()

class OpenAIService:
    def __init__(self):
        self._client = None
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.model = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
        
    @property
    def client(self):
        """Lazy initialization of OpenAI client"""
        if self._client is None:
            if not self.api_key:
                logger.warning("OPENAI_API_KEY environment variable is not set. AI features will not work.")
                return None
            try:
                # Fix: Import OpenAI client only when needed and use correct initialization
                from openai import AsyncOpenAI
                self._client = AsyncOpenAI(
                    api_key=self.api_key,
                    timeout=60.0,
                    max_retries=3
                )
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI client: {e}")
                return None
        return self._client
    
    def is_available(self):
        """Check if OpenAI service is available"""
        return self.api_key is not None and len(self.api_key) > 0 and self.client is not None
    
    async def get_chat_response(self, prompt: str, stream: bool = False):
        """Async method using AsyncOpenAI client"""
        if not self.is_available():
            error_msg = "OpenAI API key is not configured or client initialization failed."
            logger.error(error_msg)
            if stream:
                async def error_generator():
                    yield error_msg
                return error_generator()
            return error_msg
            
        try:
            messages = [{"role": "user", "content": prompt}]
            
            if stream:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    stream=True,
                    temperature=0.1
                )
                return self._stream_response(response)
            else:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    stream=False,
                    temperature=0.1
                )
                return response.choices[0].message.content
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            error_msg = f"Failed to get response from AI: {str(e)}"
            if stream:
                async def error_generator():
                    yield error_msg
                return error_generator()
            return error_msg

    async def _stream_response(self, response_stream):
        """Async generator for streaming responses"""
        async for chunk in response_stream:
            if chunk.choices[0].delta.content is not None:
                yield chunk.choices[0].delta.content

# Don't create instance at module level - use function to get instance
_openai_service_instance = None

def get_openai_service():
    """Get singleton instance of OpenAIService (lazy loading)"""
    global _openai_service_instance
    if _openai_service_instance is None:
        _openai_service_instance = OpenAIService()
    return _openai_service_instance