import os
import logging
from typing import List, Dict, Any, Optional
import openai
from openai import AzureOpenAI

from models import ChatMessage, ChatResponse, ChatSettings, ToolCallLog

logger = logging.getLogger(__name__)

class ChatAgent:
    def __init__(self, rag_service):
        self.openai_client, self.chat_model = self._init_client()
        self.rag_service = rag_service

    def _init_client(self):
        """Initialize OpenAI client."""
        azure_endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT")
        azure_key = os.environ.get("AZURE_OPENAI_API_KEY")
        azure_api_version = os.environ.get("AZURE_OPENAI_API_VERSION")

        if azure_endpoint and azure_key and azure_api_version:
            client = AzureOpenAI(
                azure_endpoint=azure_endpoint,
                api_key=azure_key,
                api_version=azure_api_version,
            )
            chat_model = os.environ.get("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o")
            return client, chat_model

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY or Azure OpenAI settings must be configured")
        return openai.OpenAI(api_key=api_key), "gpt-4o"
    
    async def process_chat(
        self,
        messages: List[ChatMessage],
        settings: ChatSettings,
        session_id: Optional[str] = None
    ) -> ChatResponse:
        """Process chat message and generate response."""
        try:
            user_question = ""
            for msg in reversed(messages):
                if msg.role == "user":
                    user_question = msg.content
                    break
            
            if not user_question:
                return ChatResponse(
                    assistant_message=ChatMessage(
                        role="assistant",
                        content="I didn't receive a question. Please ask me something about your uploaded documents."
                    ),
                    tool_calls=[]
                )
            
            retrieved_chunks = await self.rag_service.retrieve(user_question, session_id)
            logger.info(f"Retrieved {len(retrieved_chunks)} chunks for question: {user_question[:100]}...")
            
            structured_result = None
            has_structured = any(
                chunk["document_type"] == "structured" 
                for chunk in retrieved_chunks
            )
            
            if has_structured:
                structured_result = await self.rag_service.query_structured_data(user_question, session_id)
            
            response_content = await self._generate_response(
                user_question, retrieved_chunks, structured_result
            )
            
            if retrieved_chunks:
                sources_section = "\n\n## Sources\n"
                unique_sources = {}
                
                for chunk in retrieved_chunks:
                    filename = chunk.get("filename", "Unknown")
                    score = chunk.get("score", 0)
                    chunk_index = chunk.get("metadata", {}).get("chunk_index", 0)
                    
                    if filename not in unique_sources or score > unique_sources[filename]["score"]:
                        unique_sources[filename] = {"score": score, "chunk_index": chunk_index}
                
                for filename, info in unique_sources.items():
                    confidence_percent = int(info["score"] * 100)
                    sources_section += f"- **{filename}** (Confidence: {confidence_percent}%)\n"
                
                response_content += sources_section
            
            tool_calls = []
            if retrieved_chunks:
                tool_calls.append(ToolCallLog(
                    name="document_retrieval",
                    arguments={"query": user_question},
                    success=True,
                    error=None
                ))
            
            if structured_result:
                tool_calls.append(ToolCallLog(
                    name="structured_query",
                    arguments={"question": user_question},
                    success=True,
                    error=None
                ))
            
            return ChatResponse(
                assistant_message=ChatMessage(
                    role="assistant",
                    content=response_content
                ),
                tool_calls=tool_calls
            )
            
        except Exception as e:
            logger.error(f"Chat processing error: {str(e)}")
            return ChatResponse(
                assistant_message=ChatMessage(
                    role="assistant",
                    content=f"I encountered an error while processing your request: {str(e)}"
                ),
                tool_calls=[ToolCallLog(
                    name="error",
                    arguments={},
                    success=False,
                    error=str(e)
                )]
            )
    
    async def _generate_response(
        self, 
        question: str, 
        retrieved_chunks: List[Dict[str, Any]], 
        structured_result: Optional[Dict[str, Any]]
    ) -> str:
        """Generate response using retrieved content."""
        
        if not retrieved_chunks and not structured_result:
            return "I couldn't find any relevant information in your uploaded documents. Please make sure you've uploaded the documents you're asking about."
        
        context_parts = []
        has_structured_data = False
        
        for i, chunk in enumerate(retrieved_chunks):
            filename = chunk.get("filename", "Unknown")
            doc_type = chunk.get("document_type", "document")
            content = chunk.get("content", "")
            score = chunk.get("score", 0)
            
            if doc_type == "structured":
                has_structured_data = True
            
            logger.info(f"Chunk {i+1}: {filename} (score: {score:.3f}) - {content[:200]}...")
            
            if "reflection" in content.lower() and "choice" in content.lower():
                logger.info(f"FOUND REFLECTION AND CHOICE in chunk {i+1}!")
            
            context_parts.append(f"[Source: {filename} ({doc_type})]\n{content}")
        
        if structured_result and "results" in structured_result:
            has_structured_data = True
            for result in structured_result["results"]:
                if "result" in result:
                    filename = result["filename"]
                    data = result["result"]
                    summary = result.get("result_summary", {})
                    
                    formatted_data = f"[Structured Data Analysis from {filename}]\n"
                    formatted_data += f"Query Results: {summary.get('total_rows', 0)} rows found\n"
                    formatted_data += f"Columns: {', '.join(summary.get('columns', []))}\n\n"
                    
                    if isinstance(data, list) and data:
                        formatted_data += "Results:\n"
                        for i, row in enumerate(data[:20]): 
                            formatted_data += f"{i+1}. {str(row)}\n"
                        if len(data) > 20:
                            formatted_data += f"... and {len(data) - 20} more rows\n"
                    else:
                        formatted_data += f"Data: {str(data)}\n"
                    
                    context_parts.append(formatted_data)
        
        context = "\n\n---\n\n".join(context_parts)
        
        if has_structured_data:
            prompt = self._create_structured_data_prompt(question, context)
        else:
            prompt = self._create_general_prompt(question, context)

        try:
            response = self.openai_client.chat.completions.create(
                model=self.chat_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=1500
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Response generation error: {str(e)}")
            return f"I had trouble generating a response. Error: {str(e)}"

    def _create_structured_data_prompt(self, question: str, context: str) -> str:
        """Create a specialized prompt for structured data queries."""
        return f"""You are a data analyst AI. Answer the user using ONLY the data found in the provided context. Do not invent values.

    CONTEXT FROM UPLOADED DOCUMENTS:
    {context}

    USER QUESTION: {question}

    GOAL:
    Produce a clean, readable answer as bullet points (NO tables), avoiding duplicated items.

    CRITICAL RULES:
    - NEVER output raw rows/dicts directly (e.g., "{{'col': 'val'}}"). Always convert results into human-readable bullets.
    - If the data contains multiple rows for the same product, you MUST aggregate and deduplicate:
    - For "highest sales" / "top-selling" queries: group by product (and category if relevant), SUM the sales/units within the requested time window (e.g., April 2025), then rank by total.
    - For "highest rating" queries: group by product, compute average rating (and show count of ratings/rows if available), then rank by rating (apply filters like price < $500).
    - Output one bullet per product (no repeated product bullets for different dates).
    - If the question includes a time filter (e.g., April 2025), respect it strictly.
    - If a required field is missing in the context (e.g., stock, rating count), omit it gracefully (do not guess).
    - Use the same language as the user's question (English question -> English answer, Turkish question -> Turkish answer).

    OUTPUT FORMAT (STRICT):
    1) Start with 1 short sentence summarizing what you did (filters + grouping).
    2) Then a "Results:" section with bullets. Each bullet must look like this:
    - Product Name — Total sales: X (period), Price: $MIN–$MAX, Stock: Z
    Include only the metrics that exist in the context and are relevant to the question.
    3) Then a "Source:" line listing the filename(s) you used (e.g., sales_data.xlsx).
    4) Do NOT repeat the same metric in multiple places. No extra fluff.

    ANSWER:"""


    def _create_general_prompt(self, question: str, context: str) -> str:
        """Create a general prompt for document-based queries."""
        return f"""You are a helpful AI assistant analyzing documents. Answer the user's question based ONLY on the provided context.

CONTEXT FROM UPLOADED DOCUMENTS:
{context}

USER QUESTION: {question}

INSTRUCTIONS:
- Search through the provided context carefully for relevant information
- Quote specific passages that answer the question
- If you find relevant information, provide a detailed answer
- If the specific information is not in the context, say "I cannot find this specific information in the provided document excerpts"
- Always cite the source document in your answer
- Use proper formatting with headers and bullet points where appropriate

ANSWER:"""