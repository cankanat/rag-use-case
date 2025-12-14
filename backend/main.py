import os
import uuid
import logging
from typing import Optional
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from models import ChatRequest, ChatResponse, ChatMessage, ToolCallLog
from agent import ChatAgent
from rag_service import RAGService

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="AI Document Chat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

rag_service = RAGService()
chat_agent = ChatAgent(rag_service)

@app.post("/chat")
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("AZURE_OPENAI_API_KEY")):
            raise HTTPException(status_code=500, detail="OpenAI credentials not configured")
        
        logger.info(f"[chat] session_id={request.session_id} messages={len(request.messages)}")
        
        response = await chat_agent.process_chat(
            messages=request.messages,
            settings=request.settings,
            session_id=request.session_id
        )
        
        return response
    
    except Exception as e:
        logger.error(f"Chat error: {str(e)}", exc_info=True)
        return ChatResponse(
            assistant_message=ChatMessage(
                role="assistant",
                content=f"I encountered an error: {str(e)}"
            ),
            tool_calls=[ToolCallLog(
                name="error",
                arguments={},
                success=False,
                error=str(e)
            )]
        )

@app.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    session_id: Optional[str] = None
):
    try:
        if not session_id:
            session_id = str(uuid.uuid4())
        
        logger.info(f"[upload] session_id={session_id} filename={file.filename}")
        
        content = await file.read()
        
        result = await rag_service.process_document(
            filename=file.filename,
            content=content,
            session_id=session_id
        )
        
        return {
            "success": True,
            "session_id": session_id,
            "filename": file.filename,
            **result
        }
    
    except Exception as e:
        logger.error(f"Upload error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)