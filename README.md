# AI Document Chat Application

A full-stack application that enables intelligent chat interactions with uploaded documents using RAG (Retrieval-Augmented Generation) technology.

## Architecture

```
Frontend (React + Vite)
    |
    | HTTP/REST API
    |
Backend (FastAPI)
    |
    |-- Azure OpenAI GPT Integration
    |-- Document Processing (PDF, Excel)
    |-- ChromaDB Vector Store
    |-- RAG Service
```

**Components:**
- **Frontend**: React application with chat interface and file upload
- **Backend**: FastAPI server with document processing and AI agent
- **Vector Database**: ChromaDB for document embeddings and similarity search
- **AI Integration**: Azure OpenAI GPT models for chat responses
- **Document Processing**: Support for PDF and Excel file formats

## Setup & Run Instructions

### Prerequisites
- Python 3.8+
- Node.js 16+
- Azure OpenAI API access

### env Setup
An example `.env` configuration is shown below:

AZURE_OPENAI_ENDPOINT=https://<your-resource-name>.cognitiveservices.azure.com/  
AZURE_OPENAI_API_KEY=your_api_key_here  
AZURE_OPENAI_API_VERSION=2025-01-01-preview  
AZURE_OPENAI_CHAT_DEPLOYMENT=gpt-4o  
AZURE_OPENAI_EMBED_DEPLOYMENT=text-embedding-ada-002  

### Backend Setup
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt



# Start the backend server
python main.py
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### Access the Application
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Documentation: http://localhost:8000/docs

## Features
- Upload and process documents (PDF, Excel)
- Chat with AI about document content
- Real-time conversation interface
- Document-aware responses using RAG