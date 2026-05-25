import os
import time
import asyncio
import logging
from datetime import datetime
import httpx
import google.generativeai as genai
import openai
import anthropic
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

INGESTION_URL = os.environ.get("INGESTION_URL", "http://localhost:8000/ingest")

async def send_telemetry(payload: dict):
    async with httpx.AsyncClient() as client:
        try:
            await client.post(INGESTION_URL, json=payload)
        except Exception as e:
            logger.error(f"Failed to ingest telemetry: {e}")

class BaseProvider(ABC):
    @abstractmethod
    async def generate_stream(self, session_id: str, prompt: str, history: list):
        pass

class GeminiProvider(BaseProvider):
    def __init__(self, model_name="gemini-3.1-flash-lite"):
        self.model_name = model_name
        genai.configure(api_key=os.environ.get("GEMINI_API_KEY", ""))
        self.model = genai.GenerativeModel(self.model_name)

    async def generate_stream(self, session_id: str, prompt: str, history: list):
        start_time = time.time()
        formatted_history = []
        for msg in history:
            formatted_history.append({"role": "user" if msg.role == "user" else "model", "parts": [msg.content]})
        
        try:
            chat = self.model.start_chat(history=formatted_history)
            response = await chat.send_message_async(prompt, stream=True)
            
            async for chunk in response:
                yield chunk.text
            
            latency = time.time() - start_time
            usage = getattr(response, "usage_metadata", None)
            asyncio.create_task(send_telemetry({
                "session_id": session_id,
                "model": self.model_name,
                "provider": "Gemini",
                "latency": latency,
                "prompt_tokens": getattr(usage, "prompt_token_count", 0) if usage else 0,
                "completion_tokens": getattr(usage, "candidates_token_count", 0) if usage else 0,
                "total_tokens": getattr(usage, "total_token_count", 0) if usage else 0,
                "status": "success",
                "timestamp": datetime.utcnow().isoformat()
            }))
        except Exception as e:
            logger.error(f"Gemini error: {e}")
            yield f"Error: {e}\n"

class OpenAIProvider(BaseProvider):
    def __init__(self, model_name="gpt-4o"):
        self.model_name = model_name
        self.client = openai.AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", "dummy_key"))
        
    async def generate_stream(self, session_id: str, prompt: str, history: list):
        start_time = time.time()
        messages = [{"role": m.role, "content": m.content} for m in history]
        messages.append({"role": "user", "content": prompt})
        
        try:
            stream = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                stream=True
            )
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
            latency = time.time() - start_time
            asyncio.create_task(send_telemetry({
                "session_id": session_id,
                "model": self.model_name,
                "provider": "OpenAI",
                "latency": latency,
                "prompt_tokens": 0, # OpenAI stream doesn't easily expose tokens
                "completion_tokens": 0,
                "total_tokens": 0,
                "status": "success",
                "timestamp": datetime.utcnow().isoformat()
            }))
        except Exception as e:
            logger.error(f"OpenAI error: {e}")
            yield f"Error: {e}\n"

class AnthropicProvider(BaseProvider):
    def __init__(self, model_name="claude-3-haiku-20240307"):
        self.model_name = model_name
        self.client = anthropic.AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", "dummy_key"))
        
    async def generate_stream(self, session_id: str, prompt: str, history: list):
        start_time = time.time()
        messages = [{"role": msg.role, "content": msg.content} for msg in history]
        messages.append({"role": "user", "content": prompt})
        for m in messages:
            if m["role"] == "model":
                m["role"] = "assistant"
                
        try:
            stream = await self.client.messages.create(
                model=self.model_name,
                max_tokens=1024,
                messages=messages,
                stream=True
            )
            async for event in stream:
                if event.type == "content_block_delta" and event.delta.text:
                    yield event.delta.text
                    
            latency = time.time() - start_time
            asyncio.create_task(send_telemetry({
                "session_id": session_id,
                "model": self.model_name,
                "provider": "Anthropic",
                "latency": latency,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "status": "success",
                "timestamp": datetime.utcnow().isoformat()
            }))
        except Exception as e:
            logger.error(f"Anthropic error: {e}")
            yield f"Error: {e}\n"

def get_provider(provider_name: str, model_name: str) -> BaseProvider:
    pn = provider_name.lower()
    if pn == "openai":
        return OpenAIProvider(model_name)
    elif pn == "anthropic":
        return AnthropicProvider(model_name)
    else:
        return GeminiProvider(model_name)