"""
Production RAG Service for AI Employee Knowledge Base
Handles document processing, embeddings, vector search, and LLM responses
"""
import os
import pickle
from pathlib import Path
from typing import List, Dict, Any, Optional

import faiss
import numpy as np
from openai import OpenAI
from PyPDF2 import PdfReader
from docx import Document

# Load API key from environment if config not available
try:
    from backend.config import settings
    OPENAI_API_KEY = settings.openai_api_key
except:
    from dotenv import load_dotenv
    import os
    from pathlib import Path
    # Load from backend/.env
    env_path = Path(__file__).parent.parent / ".env"
    load_dotenv(dotenv_path=env_path)
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


class RAGService:
    """
    RAG (Retrieval Augmented Generation) Service
    Per-employee knowledge base with vector search
    """
    
    def __init__(self):
        self.client = OpenAI(api_key=OPENAI_API_KEY)
        self.embedding_model = "text-embedding-3-small"
        self.llm_model = "gpt-4o-mini"
        self.chunk_size = 500
        self.chunk_overlap = 50
        self.top_k = 3
        
        # Storage directory for employee knowledge bases
        self.storage_dir = Path("storage/knowledge_bases")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
    
    def extract_text(self, file_path: str) -> str:
        """
        Extract text from document (PDF, DOCX, TXT, MD)
        """
        file_path = Path(file_path)
        extension = file_path.suffix.lower()
        
        try:
            if extension == ".pdf":
                return self._extract_pdf(file_path)
            elif extension in [".docx", ".doc"]:
                return self._extract_docx(file_path)
            elif extension in [".txt", ".md"]:
                return self._extract_text_file(file_path)
            else:
                raise ValueError(f"Unsupported file type: {extension}")
        except Exception as e:
            raise Exception(f"Failed to extract text from {file_path.name}: {str(e)}")
    
    def _extract_pdf(self, file_path: Path) -> str:
        """Extract text from PDF"""
        reader = PdfReader(str(file_path))
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text.strip()
    
    def _extract_docx(self, file_path: Path) -> str:
        """Extract text from DOCX"""
        doc = Document(str(file_path))
        text = "\n".join([para.text for para in doc.paragraphs])
        return text.strip()
    
    def _extract_text_file(self, file_path: Path) -> str:
        """Extract text from TXT/MD"""
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read().strip()
    
    def chunk_text(self, text: str) -> List[str]:
        """
        Split text into overlapping chunks
        Overlap ensures context continuity
        """
        if not text or len(text.strip()) == 0:
            return []
        
        chunks = []
        start = 0
        text_length = len(text)
        
        while start < text_length:
            end = start + self.chunk_size
            chunk = text[start:end]
            
            # Only add non-empty chunks
            if chunk.strip():
                chunks.append(chunk.strip())
            
            start += (self.chunk_size - self.chunk_overlap)
        
        return chunks
    
    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for text chunks using OpenAI
        """
        if not texts:
            return []
        
        embeddings = []
        
        # Process in batches to avoid rate limits
        batch_size = 100
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            
            response = self.client.embeddings.create(
                model=self.embedding_model,
                input=batch
            )
            
            batch_embeddings = [item.embedding for item in response.data]
            embeddings.extend(batch_embeddings)
        
        return embeddings
    
    def create_vector_index(self, embeddings: List[List[float]]) -> faiss.IndexFlatL2:
        """
        Create FAISS vector index for similarity search
        """
        if not embeddings:
            raise ValueError("Cannot create index with empty embeddings")
        
        dimension = len(embeddings[0])
        index = faiss.IndexFlatL2(dimension)
        
        # Convert to numpy array and add to index
        embeddings_array = np.array(embeddings).astype("float32")
        index.add(embeddings_array)
        
        return index
    
    def process_documents(
        self, 
        file_paths: List[str], 
        employee_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Complete pipeline: Extract → Chunk → Embed → Index → Save
        """
        all_chunks = []
        all_metadata = []
        
        # Process each document
        for file_path in file_paths:
            try:
                # Extract text
                text = self.extract_text(file_path)
                
                # Chunk text
                chunks = self.chunk_text(text)
                
                # Store chunks with source info
                file_name = Path(file_path).name
                for chunk in chunks:
                    all_chunks.append(chunk)
                    all_metadata.append({
                        "source": file_name,
                        "file_path": file_path
                    })
                
            except Exception as e:
                print(f"Error processing {file_path}: {e}")
                continue
        
        if not all_chunks:
            raise ValueError("No valid text extracted from documents")
        
        # Generate embeddings
        embeddings = self.get_embeddings(all_chunks)
        
        # Create vector index
        index = self.create_vector_index(embeddings)
        
        # Create knowledge base
        knowledge_base = {
            "chunks": all_chunks,
            "metadata": all_metadata,
            "index": index,
            "employee_id": employee_id,
            "document_count": len(file_paths),
            "chunk_count": len(all_chunks),
            "custom_metadata": metadata or {}
        }
        
        # Save to disk
        self.save_knowledge_base(employee_id, knowledge_base)
        
        return {
            "success": True,
            "employee_id": employee_id,
            "documents_processed": len(file_paths),
            "chunks_created": len(all_chunks),
            "embedding_dimension": len(embeddings[0]) if embeddings else 0
        }
    
    def save_knowledge_base(self, employee_id: str, knowledge_base: Dict[str, Any]):
        """
        Save knowledge base to disk (per employee)
        """
        kb_path = self.storage_dir / f"{employee_id}.pkl"
        
        with open(kb_path, "wb") as f:
            pickle.dump(knowledge_base, f)
    
    def load_knowledge_base(self, employee_id: str) -> Optional[Dict[str, Any]]:
        """
        Load knowledge base from disk
        """
        kb_path = self.storage_dir / f"{employee_id}.pkl"
        
        if not kb_path.exists():
            return None
        
        try:
            with open(kb_path, "rb") as f:
                return pickle.load(f)
        except Exception as e:
            print(f"Error loading knowledge base for {employee_id}: {e}")
            return None
    
    def search(self, query: str, employee_id: str, top_k: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Semantic search in employee's knowledge base
        Returns top-k most relevant chunks
        """
        # Load knowledge base
        kb = self.load_knowledge_base(employee_id)
        if not kb:
            raise ValueError(f"No knowledge base found for employee {employee_id}")
        
        # Generate query embedding
        query_embedding = self.client.embeddings.create(
            model=self.embedding_model,
            input=query
        ).data[0].embedding
        
        # Search in FAISS index
        k = top_k or self.top_k
        query_vector = np.array([query_embedding]).astype("float32")
        
        distances, indices = kb["index"].search(query_vector, k)
        
        # Prepare results with metadata
        results = []
        for i, idx in enumerate(indices[0]):
            if idx < len(kb["chunks"]):  # Ensure valid index
                results.append({
                    "chunk": kb["chunks"][idx],
                    "metadata": kb["metadata"][idx],
                    "distance": float(distances[0][i]),
                    "rank": i + 1
                })
        
        return results
    
    def generate_answer(
        self, 
        query: str, 
        context_chunks: List[Dict[str, Any]], 
        system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate LLM response using retrieved context
        """
        # Build context from chunks
        context = "\n\n".join([
            f"[Source: {chunk['metadata']['source']}]\n{chunk['chunk']}"
            for chunk in context_chunks
        ])
        
        # Build prompt
        default_system = """You are an AI assistant with access to company knowledge. 
Answer questions accurately using the provided context. 
If the context doesn't contain relevant information, say so clearly."""
        
        user_prompt = f"""Answer the question using the company knowledge below.

Context:
{context}

Question:
{query}

Provide a clear, accurate answer based on the context provided."""
        
        # Call LLM
        messages = [
            {"role": "system", "content": system_prompt or default_system},
            {"role": "user", "content": user_prompt}
        ]
        
        response = self.client.chat.completions.create(
            model=self.llm_model,
            messages=messages,
            temperature=0.3,
            max_tokens=1000
        )
        
        answer = response.choices[0].message.content
        
        return {
            "answer": answer,
            "sources": [chunk["metadata"]["source"] for chunk in context_chunks],
            "context_used": len(context_chunks),
            "model": self.llm_model
        }
    
    def rag_query(
        self, 
        query: str, 
        employee_id: str, 
        top_k: Optional[int] = None,
        system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Complete RAG pipeline: Query → Search → Generate
        """
        # Search for relevant chunks
        search_results = self.search(query, employee_id, top_k)
        
        if not search_results:
            return {
                "answer": "I couldn't find relevant information in the knowledge base to answer this question.",
                "sources": [],
                "context_used": 0,
                "search_results": []
            }
        
        # Generate answer using context
        result = self.generate_answer(query, search_results, system_prompt)
        result["search_results"] = search_results
        
        return result
    
    def delete_knowledge_base(self, employee_id: str) -> bool:
        """
        Delete employee knowledge base
        """
        kb_path = self.storage_dir / f"{employee_id}.pkl"
        
        if kb_path.exists():
            kb_path.unlink()
            return True
        
        return False
    
    def get_stats(self, employee_id: str) -> Optional[Dict[str, Any]]:
        """
        Get knowledge base statistics
        """
        kb = self.load_knowledge_base(employee_id)
        
        if not kb:
            return None
        
        return {
            "employee_id": employee_id,
            "document_count": kb.get("document_count", 0),
            "chunk_count": kb.get("chunk_count", 0),
            "has_index": kb.get("index") is not None,
            "custom_metadata": kb.get("custom_metadata", {})
        }


# Global RAG service instance
rag_service = RAGService()
