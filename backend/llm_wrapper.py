import os
import time
import asyncio
import logging
from datetime import datetime
import httpx
import google.generativeai as genai

logger = logging.getLogger(__name__)

# The wrapper assumes GEMINI_API_KEY is set in the environment
genai.configure(api_key=os.environ.get("GEMINI_API_KEY"))

INGESTION_URL = os.environ.get("INGESTION_URL", "http://localhost:8000/ingest")

async def send_telemetry(payload: dict):
    """Asynchronously send telemetry to the ingestion endpoint."""
    async with httpx.AsyncClient() as client:
        try:
            await client.post(INGESTION_URL, json=payload)
        except Exception as e:
            logger.error(f"Failed to ingest telemetry: {e}")

class GeminiWrapper:
    def __init__(self, model_name="gemini-3.1-flash-lite", provider="Google"):
        self.model_name = model_name
        self.provider = provider
        self.model = genai.GenerativeModel(self.model_name)

    async def generate_content(self, session_id: str, prompt: str, history: list = None):
        start_time = time.time()
        status = "success"
        error_msg = None
        output_text = ""
        prompt_tokens = 0
        completion_tokens = 0
        total_tokens = 0
        
        try:
            formatted_history = []
            if history:
                for msg in history:
                    formatted_history.append({
                        "role": "user" if msg.role == "user" else "model",
                        "parts": [msg.content]
                    })
            
            chat = self.model.start_chat(history=formatted_history)
            response = await chat.send_message_async(prompt)
            output_text = response.text
            
            # Extract usage metadata
            usage = response.usage_metadata
            if usage:
                prompt_tokens = usage.prompt_token_count
                completion_tokens = usage.candidates_token_count
                total_tokens = usage.total_token_count
                
        except Exception as e:
            status = "error"
            error_msg = str(e)
            logger.error(f"LLM generation failed: {error_msg}")
        
        latency = time.time() - start_time
        
        # Prepare telemetry payload
        telemetry = {
            "session_id": session_id,
            "model": self.model_name,
            "provider": self.provider,
            "latency": latency,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "status": status,
            "error_msg": error_msg,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Fire and forget telemetry event via background task
        asyncio.create_task(send_telemetry(telemetry))
        
        if status == "error":
            raise Exception(f"Failed to generate content: {error_msg}")
            
        return output_text
