from typing import List, Literal, Optional, Dict, Any
from pydantic import BaseModel

class ChatSettings(BaseModel):
    web_search: bool = True
    image_generation: bool = True
    data_analysis: bool = True
    think: bool = False

class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    settings: ChatSettings
    session_id: Optional[str] = None

class ToolCallLog(BaseModel):
    name: str
    arguments: Dict[str, Any]
    success: bool
    error: Optional[str] = None

class ChatResponse(BaseModel):
    assistant_message: ChatMessage
    tool_calls: List[ToolCallLog] = []
    images: List[str] = []
    meta: Dict[str, Any] = {}