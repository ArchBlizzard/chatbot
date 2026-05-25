from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class IngestionPayload(BaseModel):
    session_id: str
    model: str
    provider: str
    latency: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    status: str
    error_msg: Optional[str] = None
    timestamp: datetime

class ChatRequest(BaseModel):
    session_id: str
    message: str
    provider: str = "Google"
    model: str = "gemini-3.1-flash-lite"

class MessageRead(BaseModel):
    id: int
    session_id: str
    role: str
    content: str
    timestamp: datetime

    class Config:
        from_attributes = True

class ChatSessionRead(BaseModel):
    id: str
    created_at: datetime
    messages: List[MessageRead] = []

    class Config:
        from_attributes = True
