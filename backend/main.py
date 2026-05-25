from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List
import database
import schemas
from providers import get_provider
from pii import redact_text

app = FastAPI(title="LLM Inference Logging & Ingestion API")

def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.on_event("startup")
def on_startup():
    database.init_db()

@app.post("/chat")
async def chat(request: schemas.ChatRequest, db: Session = Depends(get_db)):
    # Redact PII from incoming message
    clean_message = redact_text(request.message)
    
    session = db.query(database.ChatSession).filter(database.ChatSession.id == request.session_id).first()
    if not session:
        session = database.ChatSession(id=request.session_id)
        db.add(session)
        db.commit()
    
    user_msg = database.Message(session_id=request.session_id, role="user", content=clean_message)
    db.add(user_msg)
    db.commit()
    
    history = db.query(database.Message).filter(database.Message.session_id == request.session_id).order_by(database.Message.timestamp).all()
    past_history = history[:-1] 
    
    provider = get_provider(request.provider, request.model)

    async def stream_generator():
        full_response = ""
        async for chunk in provider.generate_stream(request.session_id, clean_message, past_history):
            full_response += chunk
            yield chunk
            
        # Once completely finished streaming, save to database securely.
        db_session = database.SessionLocal()
        try:
            model_msg = database.Message(session_id=request.session_id, role="model", content=full_response)
            db_session.add(model_msg)
            db_session.commit()
        finally:
            db_session.close()

    return StreamingResponse(stream_generator(), media_type="text/plain")

@app.post("/ingest")
async def ingest_log(payload: schemas.IngestionPayload, db: Session = Depends(get_db)):
    log_entry = database.InferenceLog(**payload.model_dump())
    db.add(log_entry)
    db.commit()
    return {"status": "success"}

@app.get("/conversations", response_model=List[schemas.ChatSessionRead])
def get_conversations(db: Session = Depends(get_db)):
    return db.query(database.ChatSession).order_by(database.ChatSession.created_at.desc()).all()

@app.get("/conversations/{session_id}", response_model=schemas.ChatSessionRead)
def get_session(session_id: str, db: Session = Depends(get_db)):
    session = db.query(database.ChatSession).filter(database.ChatSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session
    
@app.delete("/conversations/{session_id}")
def delete_session(session_id: str, db: Session = Depends(get_db)):
    session = db.query(database.ChatSession).filter(database.ChatSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    db.delete(session)
    db.commit()
    return {"status": "deleted"}
