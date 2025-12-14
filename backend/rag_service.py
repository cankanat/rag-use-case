import os
import hashlib
import logging
import pandas as pd
import io
import re
from typing import List, Dict, Any, Optional, Tuple
import chromadb
from chromadb.config import Settings
import openai
from openai import AzureOpenAI
import asyncio
import PyPDF2

logger = logging.getLogger(__name__)

class RAGService:
    def __init__(self):
        persist_dir = os.path.abspath("./chroma_db")
        os.makedirs(persist_dir, exist_ok=True)
        
        self.client = chromadb.Client(Settings(
            anonymized_telemetry=False,
            persist_directory=persist_dir,
            allow_reset=True
        ))
        
        self.collection = self.client.get_or_create_collection(
            name="documents",
            metadata={"hnsw:space": "cosine"}
        )
        
        self.openai_client, self.embedding_model = self._init_client()
        self.session_data: Dict[str, Dict] = {}
        
    def _init_client(self):
        """Initialize embedding client."""
        azure_endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT")
        azure_key = os.environ.get("AZURE_OPENAI_API_KEY")
        azure_api_version = os.environ.get("AZURE_OPENAI_API_VERSION")

        if azure_endpoint and azure_key and azure_api_version:
            client = AzureOpenAI(
                azure_endpoint=azure_endpoint,
                api_key=azure_key,
                api_version=azure_api_version,
            )
            embedding_model = os.environ.get("AZURE_OPENAI_EMBED_DEPLOYMENT", "text-embedding-ada-002")
            return client, embedding_model

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY or Azure OpenAI settings must be configured")
        return openai.OpenAI(api_key=api_key), "text-embedding-ada-002"
    
    async def process_document(self, filename: str, content: bytes, session_id: str) -> Dict[str, Any]:
        """Process document and store for retrieval."""
        try:
            if filename.lower().endswith('.pdf'):
                return await self._process_pdf(filename, content, session_id)
            elif filename.lower().endswith(('.csv', '.xlsx', '.xls')):
                return await self._process_structured(filename, content, session_id)
            else:
                text_content = content.decode('utf-8', errors='ignore')
                return await self._process_text(filename, text_content, session_id)
            
        except Exception as e:
            logger.error(f"Error processing document {filename}: {str(e)}")
            raise

    async def _process_pdf(self, filename: str, content: bytes, session_id: str) -> Dict[str, Any]:
        """Process PDF document."""
        try:
            pdf_file = io.BytesIO(content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            full_text = ""
            for page_num, page in enumerate(pdf_reader.pages):
                page_text = page.extract_text()
                full_text += f"\n[Page {page_num + 1}]\n{page_text}"
            
            chunks = self._smart_chunk_text(full_text)
            
            embeddings = await self._get_embeddings_batch(chunks)
            
            documents = []
            metadatas = []
            ids = []
            
            for i, chunk in enumerate(chunks):
                doc_id = f"{session_id}_{filename}_{i}"
                documents.append(chunk)
                page_info = self._extract_page_info(chunk)
                metadatas.append({
                    "session_id": session_id,
                    "filename": filename,
                    "chunk_index": i,
                    "document_type": "pdf",
                    "page_info": page_info if page_info is not None else "unknown"
                })
                ids.append(doc_id)
            
            self.collection.add(
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas,
                ids=ids
            )
            
            logger.info(f"Processed PDF {filename}: {len(chunks)} chunks")
            return {
                "document_type": "pdf",
                "chunks_created": len(chunks),
                "pages": len(pdf_reader.pages)
            }
            
        except Exception as e:
            logger.error(f"PDF processing error: {str(e)}")
            raise

    async def _process_structured(self, filename: str, content: bytes, session_id: str) -> Dict[str, Any]:
        """Process structured data (CSV/Excel)."""
        try:
            if filename.lower().endswith('.csv'):
                df = pd.read_csv(io.BytesIO(content))
            else:
                df = pd.read_excel(io.BytesIO(content))
            
            if session_id not in self.session_data:
                self.session_data[session_id] = {}
            
            self.session_data[session_id][filename] = {
                "dataframe": df,
                "columns": df.columns.tolist(),
                "row_count": len(df),
                "sample_data": df.head(10).to_dict('records')
            }
            
            text_content = self._dataframe_to_text(df, filename)
            chunks = [text_content]
            
            embeddings = await self._get_embeddings_batch(chunks)
            
            doc_id = f"{session_id}_{filename}_0"
            self.collection.add(
                documents=chunks,
                embeddings=embeddings,
                metadatas=[{
                    "session_id": session_id,
                    "filename": filename,
                    "document_type": "structured",
                    "columns": ",".join(df.columns.tolist()),
                    "row_count": len(df)
                }],
                ids=[doc_id]
            )
            
            logger.info(f"Processed structured data {filename}: {len(df)} rows, {len(df.columns)} columns")
            return {
                "document_type": "structured",
                "row_count": len(df),
                "columns": df.columns.tolist(),
                "sample_data": df.head(5).to_dict('records')
            }
            
        except Exception as e:
            logger.error(f"Structured data processing error: {str(e)}")
            raise

    async def _process_text(self, filename: str, content: str, session_id: str) -> Dict[str, Any]:
        """Process plain text document."""
        chunks = self._smart_chunk_text(content)
        embeddings = await self._get_embeddings_batch(chunks)
        
        documents = []
        metadatas = []
        ids = []
        
        for i, chunk in enumerate(chunks):
            doc_id = f"{session_id}_{filename}_{i}"
            documents.append(chunk)
            metadatas.append({
                "session_id": session_id,
                "filename": filename,
                "chunk_index": i,
                "document_type": "text"
            })
            ids.append(doc_id)
        
        self.collection.add(
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids
        )
        
        return {
            "document_type": "text",
            "chunks_created": len(chunks)
        }

    def _smart_chunk_text(self, text: str, chunk_size: int = 1200, overlap: int = 150) -> List[str]:
        """Smart text chunking that preserves context."""
        if len(text) <= chunk_size:
            return [text.strip()]
        
        chunks = []
        paragraphs = re.split(r'\n\s*\n', text)
        current_chunk = ""
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
                
            if len(current_chunk) + len(para) > chunk_size:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                    
                if len(para) > chunk_size:
                    sentences = re.split(r'(?<=[.!?])\s+', para)
                    temp_chunk = ""
                    for sent in sentences:
                        if len(temp_chunk) + len(sent) > chunk_size:
                            if temp_chunk:
                                chunks.append(temp_chunk.strip())
                                temp_chunk = sent
                            else:
                                chunks.append(sent[:chunk_size].strip())
                        else:
                            temp_chunk += " " + sent if temp_chunk else sent
                    
                    if temp_chunk:
                        current_chunk = temp_chunk
                    else:
                        current_chunk = ""
                else:
                    current_chunk = para
            else:
                current_chunk = current_chunk + "\n\n" + para if current_chunk else para
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return [chunk for chunk in chunks if chunk.strip()]

    def _extract_page_info(self, chunk: str) -> Optional[str]:
        """Extract page information from chunk."""
        match = re.search(r'\[Page (\d+)\]', chunk)
        return match.group(1) if match else None

    def _dataframe_to_text(self, df: pd.DataFrame, filename: str) -> str:
        """Convert dataframe to searchable text."""
        text = f"Dataset: {filename}\n"
        text += f"Columns: {', '.join(df.columns)}\n"
        text += f"Rows: {len(df)}\n\n"
        
        for col in df.columns:
            dtype = str(df[col].dtype)
            text += f"Column '{col}' ({dtype}):\n"
            
            if df[col].dtype in ['int64', 'float64']:
                text += f"  Min: {df[col].min()}, Max: {df[col].max()}\n"
                text += f"  Mean: {df[col].mean():.2f}\n"
            else:
                unique_vals = df[col].unique()
                if len(unique_vals) <= 20:
                    text += f"  Values: {', '.join(map(str, unique_vals))}\n"
                else:
                    text += f"  Unique count: {len(unique_vals)}\n"
        
        text += "\nSample data:\n"
        text += df.head(10).to_string(index=False)
        
        return text

    async def retrieve(self, query: str, session_id: str, top_k: int = 10) -> List[Dict[str, Any]]:
        """Retrieve relevant documents using semantic search."""
        try:
            query_embedding = await self._get_embedding(query)
            
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where={"session_id": session_id}
            )
            
            chunks = []
            if results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    metadata = results['metadatas'][0][i] if results['metadatas'] else {}
                    distance = results['distances'][0][i] if results['distances'] else 0
                    
                    chunks.append({
                        "content": doc,
                        "metadata": metadata,
                        "score": 1 - distance,
                        "filename": metadata.get("filename", ""),
                        "document_type": metadata.get("document_type", "")
                    })
            
            logger.info(f"Retrieved {len(chunks)} chunks for query: {query[:100]}...")
            return chunks
            
        except Exception as e:
            logger.error(f"Retrieval error: {str(e)}")
            return []

    async def query_structured_data(self, question: str, session_id: str) -> Dict[str, Any]:
        """Query structured data using LLM + pandas."""
        try:
            if session_id not in self.session_data:
                return {"error": "No structured data found for this session"}
            
            results = []
            for filename, data in self.session_data[session_id].items():
                df = data["dataframe"]
                
                code = await self._generate_pandas_code(question, df, filename)
                
                if code:
                    try:
                        result_df = self._execute_pandas_code(code, df)
                        
                        results.append({
                            "filename": filename,
                            "result": result_df.to_dict('records'),
                            "result_summary": {
                                "total_rows": len(result_df),
                                "columns": result_df.columns.tolist(),
                                "data_types": dict(result_df.dtypes.astype(str))
                            },
                            "code_used": code,
                            "shape": result_df.shape
                        })
                    except Exception as e:
                        results.append({
                            "filename": filename,
                            "error": str(e),
                            "code_attempted": code
                        })
            
            return {"results": results}
            
        except Exception as e:
            logger.error(f"Structured query error: {str(e)}")
            return {"error": str(e)}

    async def _generate_pandas_code(self, question: str, df: pd.DataFrame, filename: str) -> str:
        """Generate pandas code to answer the question."""
        try:
            schema = f"DataFrame columns: {list(df.columns)}\n"
            schema += f"Data types: {dict(df.dtypes)}\n"
            schema += f"Sample data:\n{df.head(3).to_string()}\n"
            
            prompt = f"""Given this DataFrame schema and question, generate ONLY the pandas code to answer it.
Return only executable pandas code, no explanations.

DataFrame info:
{schema}

Question: {question}

Rules:
- Use 'df' as the DataFrame variable
- Return only the final result assignment like: result = df[...] 
- For filtering, use proper pandas syntax (e.g., df[df['column'] == value])
- For aggregations, use groupby when needed (e.g., df.groupby('column').sum())
- For top/highest queries, use sort_values() and head() (e.g., df.sort_values('column', ascending=False).head(5))
- For date filtering, use pd.to_datetime if needed
- For ranking/top queries, include multiple relevant columns in the result
- Always limit large results with head() to show top 10-20 items
- Keep code simple and executable

Code:"""

            response = self.openai_client.chat.completions.create(
                model=os.environ.get("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o"),
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=500
            )
            
            code = response.choices[0].message.content.strip()
            code = re.sub(r'^```python\s*\n?', '', code)
            code = re.sub(r'\n?```$', '', code)
            code = code.strip()
            
            return code
            
        except Exception as e:
            logger.error(f"Code generation error: {str(e)}")
            return ""

    def _execute_pandas_code(self, code: str, df: pd.DataFrame) -> pd.DataFrame:
        """Safely execute pandas code."""
        safe_globals = {
            'df': df,
            'pd': pd,
            '__builtins__': {}
        }
        
        try:
            exec(code, safe_globals)
            result = safe_globals.get('result', df)
            
            if not isinstance(result, pd.DataFrame):
                if hasattr(result, 'to_frame'):
                    result = result.to_frame()
                else:
                    result = pd.DataFrame([result] if not hasattr(result, '__iter__') else result)
            
            return result.head(50)
            
        except Exception as e:
            logger.error(f"Code execution error: {str(e)}")
            raise

    async def _get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Get embeddings for multiple texts with parallel processing."""
        try:
            if not texts:
                return []
            
            batch_size = 20
            max_concurrent = 5 
            all_embeddings = []
            
            batches = [texts[i:i + batch_size] for i in range(0, len(texts), batch_size)]
            
            for i in range(0, len(batches), max_concurrent):
                concurrent_batches = batches[i:i + max_concurrent]
                
                tasks = []
                for batch in concurrent_batches:
                    tasks.append(self._get_batch_embeddings(batch))
                
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for result in batch_results:
                    if isinstance(result, Exception):
                        logger.error(f"Batch embedding error: {result}")
                        raise result
                    all_embeddings.extend(result)
                
                if i + max_concurrent < len(batches):
                    await asyncio.sleep(0.1)
            
            return all_embeddings
            
        except Exception as e:
            logger.error(f"Batch embedding error: {str(e)}")
            raise
    
    async def _get_batch_embeddings(self, batch: List[str]) -> List[List[float]]:
        """Get embeddings for a single batch."""
        try:
            response = self.openai_client.embeddings.create(
                model=self.embedding_model,
                input=batch
            )
            return [data.embedding for data in response.data]
        except Exception as e:
            logger.error(f"Single batch embedding error: {str(e)}")
            raise

    async def _get_embedding(self, text: str) -> List[float]:
        """Get embedding for single text."""
        try:
            response = self.openai_client.embeddings.create(
                model=self.embedding_model,
                input=text
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Single embedding error: {str(e)}")
            raise