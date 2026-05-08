"""
Knowledge Management API with RAG (Retrieval Augmented Generation)
Handles document upload, processing, and intelligent querying
"""
import os
import uuid
from typing import List, Optional, Dict, Any
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Body
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.dependencies import get_db
from backend.services.rag_service import rag_service

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])

# For backward compatibility during wizard
upload_router = APIRouter(prefix="/api/upload", tags=["upload"])

UPLOAD_DIR = Path("uploads/knowledge")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".doc"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


@upload_router.post("/knowledge")
async def upload_files_wizard(
    files: List[UploadFile] = File(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Simple file upload for wizard (before employee creation).
    Files are saved but NOT processed with RAG yet.
    RAG processing happens after employee is created.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")
    
    uploaded_files = []
    
    for file in files:
        # Validate extension
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"File type {file_ext} not allowed. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
            )
        
        # Read and validate size
        content = await file.read()
        file_size = len(content)
        
        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"File {file.filename} exceeds 10MB limit"
            )
        
        # Generate unique filename
        unique_id = str(uuid.uuid4())[:8]
        safe_filename = f"{unique_id}_{file.filename}"
        file_path = UPLOAD_DIR / safe_filename
        
        # Save file
        with open(file_path, "wb") as f:
            f.write(content)
        
        uploaded_files.append({
            "name": file.filename,
            "path": str(file_path),
            "size": file_size,
            "type": file_ext
        })
    
    return {
        "success": True,
        "files": uploaded_files,
        "count": len(uploaded_files)
    }


@router.post("/upload")
async def upload_knowledge_documents(
    employee_id: str = Body(...),
    files: List[UploadFile] = File(...),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Upload and process documents for AI employee knowledge base.
    
    Pipeline: Upload → Extract → Chunk → Embed → Index → Save
    
    Supports: PDF, DOCX, TXT, MD files
    Max size: 10MB per file
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")
    
    if not employee_id or not employee_id.strip():
        raise HTTPException(status_code=400, detail="employee_id is required")
    
    uploaded_files = []
    file_paths = []
    
    # Step 1: Upload and validate files
    for file in files:
        # Validate file extension
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"File type {file_ext} not allowed. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
            )
        
        # Read and validate size
        content = await file.read()
        file_size = len(content)
        
        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"File {file.filename} exceeds 10MB limit"
            )
        
        # Generate unique filename
        unique_id = str(uuid.uuid4())[:8]
        safe_filename = f"{unique_id}_{file.filename}"
        file_path = UPLOAD_DIR / safe_filename
        
        # Save file
        with open(file_path, "wb") as f:
            f.write(content)
        
        uploaded_files.append({
            "name": file.filename,
            "path": str(file_path),
            "size": file_size,
            "type": file_ext
        })
        
        file_paths.append(str(file_path))
    
    # Step 2: Process documents with RAG
    try:
        rag_result = rag_service.process_documents(
            file_paths=file_paths,
            employee_id=employee_id,
            metadata={
                "uploaded_by": current_user.get("user_id"),
                "file_names": [f["name"] for f in uploaded_files]
            }
        )
        
        return {
            "success": True,
            "files": uploaded_files,
            "count": len(uploaded_files),
            "processing": {
                "chunks_created": rag_result["chunks_created"],
                "embedding_dimension": rag_result["embedding_dimension"],
                "employee_id": employee_id
            }
        }
        
    except Exception as e:
        # Cleanup uploaded files on RAG failure
        for fp in file_paths:
            try:
                os.remove(fp)
            except:
                pass
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process documents: {str(e)}"
        )


@router.post("/query")
async def query_knowledge(
    employee_id: str = Body(...),
    query: str = Body(...),
    conversation_history: Optional[List[Dict[str, str]]] = Body(default=None),
    top_k: Optional[int] = Body(default=3),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Query employee knowledge base using RAG with intelligent conversation.
    
    Pipeline: Query → Search (Vector) → Retrieve Context → Generate Answer
    
    AI can:
    - Answer questions based on company knowledge
    - Ask clarifying questions when needed
    - Reference conversation history
    
    Returns:
    - AI-generated answer based on company knowledge
    - Source documents used
    - Relevant context chunks
    """
    if not employee_id or not employee_id.strip():
        raise HTTPException(status_code=400, detail="employee_id is required")
    
    if not query or not query.strip():
        raise HTTPException(status_code=400, detail="query is required")
    
    try:
        # Check if knowledge base exists
        kb = rag_service.load_knowledge_base(employee_id)
        if not kb:
            return {
                "success": True,
                "employee_id": employee_id,
                "query": query,
                "answer": "I don't have any knowledge base trained yet. Please upload documents to train me first, or ask me general questions and I'll do my best to help!",
                "sources": [],
                "context_used": 0,
                "model": "gpt-4o-mini",
                "search_results": []
            }
        
        # Search for relevant chunks
        search_results = rag_service.search(query.strip(), employee_id, top_k)
        
        # Build intelligent system prompt
        system_prompt = """You are an intelligent AI assistant with access to company knowledge.

Your responsibilities:
1. Answer questions accurately using the provided context from company documents
2. If the question is ambiguous or lacks details, ASK clarifying questions
3. If the context doesn't contain relevant information, say so clearly and ask for more details
4. Be conversational and helpful
5. Reference specific sources when answering

When to ask clarifying questions:
- Question is too vague (e.g., "tell me about refunds" → ask "Are you asking about our refund policy, refund timelines, or how to request a refund?")
- Multiple interpretations possible
- Missing critical information needed to answer properly

Response style:
- Professional but friendly
- Concise and clear
- Use bullet points for lists
- Cite sources at the end"""

        # Generate response with context
        if search_results and len(search_results) > 0:
            result = rag_service.generate_answer(
                query=query.strip(),
                context_chunks=search_results,
                system_prompt=system_prompt
            )
        else:
            # No relevant context found - AI should ask for clarification
            from openai import OpenAI
            client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"I couldn't find relevant information in the knowledge base for this question: '{query}'. Generate a helpful response asking for clarification or offering to help in a different way."}
                ],
                temperature=0.7,
                max_tokens=500
            )
            
            result = {
                "answer": response.choices[0].message.content,
                "sources": [],
                "context_used": 0,
                "model": "gpt-4o-mini"
            }
        
        return {
            "success": True,
            "employee_id": employee_id,
            "query": query,
            "answer": result["answer"],
            "sources": result.get("sources", []),
            "context_used": result.get("context_used", 0),
            "model": result.get("model", "gpt-4o-mini"),
            "search_results": [
                {
                    "chunk": r["chunk"][:200] + "..." if len(r["chunk"]) > 200 else r["chunk"],
                    "source": r["metadata"]["source"],
                    "rank": r["rank"]
                }
                for r in search_results
            ] if search_results else []
        }
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@router.get("/stats/{employee_id}")
async def get_knowledge_stats(
    employee_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Get knowledge base statistics for an employee.
    """
    stats = rag_service.get_stats(employee_id)
    
    if not stats:
        raise HTTPException(
            status_code=404,
            detail=f"No knowledge base found for employee {employee_id}"
        )
    
    return {
        "success": True,
        "stats": stats
    }


@router.delete("/{employee_id}")
async def delete_knowledge_base(
    employee_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete employee knowledge base and all associated documents.
    """
    success = rag_service.delete_knowledge_base(employee_id)
    
    if not success:
        raise HTTPException(
            status_code=404,
            detail=f"No knowledge base found for employee {employee_id}"
        )
    
    # Also delete uploaded files
    try:
        for file_path in UPLOAD_DIR.iterdir():
            if file_path.is_file():
                os.remove(file_path)
    except Exception as e:
        print(f"Warning: Failed to clean up some files: {e}")
    
    return {
        "success": True,
        "message": f"Knowledge base deleted for employee {employee_id}"
    }


@router.get("/health")
async def health_check():
    """
    Check if RAG service is configured correctly.
    """
    try:
        from backend.config import settings
        
        has_api_key = bool(settings.openai_api_key)
        
        return {
            "status": "healthy",
            "rag_enabled": True,
            "openai_configured": has_api_key,
            "storage_dir": str(rag_service.storage_dir),
            "upload_dir": str(UPLOAD_DIR)
        }
    except Exception as e:
        return {
            "status": "degraded",
            "error": str(e)
        }
