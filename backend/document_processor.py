"""
Document Processing Service
Handles text extraction, chunking, and embedding generation
"""

import hashlib
import logging
import re
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import PyPDF2
from PIL import Image
import pytesseract
from sentence_transformers import SentenceTransformer
import io

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Service for processing documents into chunks and embeddings"""
    
    def __init__(self, model_name: str = "all-mpnet-base-v2"):
        """Initialize with embedding model"""
        self.model = SentenceTransformer(model_name)
        self.chunk_size = 1000  # Characters per chunk
        self.chunk_overlap = 200  # Overlap between chunks
        
    def extract_text(self, file_path: str, file_type: str) -> str:
        """
        Extract text from various file types
        
        Args:
            file_path: Path to the file
            file_type: Type of file (pdf, txt, docx, etc.)
            
        Returns:
            Extracted text content
        """
        try:
            if file_type.lower() == 'pdf':
                return self._extract_pdf_text(file_path)
            elif file_type.lower() == 'txt':
                return self._extract_txt_text(file_path)
            elif file_type.lower() in ['png', 'jpg', 'jpeg', 'tiff', 'bmp']:
                return self._extract_image_text(file_path)
            else:
                logger.warning(f"Unsupported file type: {file_type}")
                return ""
                
        except Exception as e:
            logger.error(f"Error extracting text from {file_path}: {e}")
            raise
    
    def _extract_pdf_text(self, file_path: str) -> str:
        """Extract text from PDF file"""
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                text = ""
                
                for page_num, page in enumerate(pdf_reader.pages):
                    page_text = page.extract_text()
                    if page_text:
                        text += f"\n--- Page {page_num + 1} ---\n{page_text}\n"
                
                return text.strip()
                
        except Exception as e:
            logger.error(f"Error extracting PDF text: {e}")
            raise
    
    def _extract_txt_text(self, file_path: str) -> str:
        """Extract text from plain text file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read()
        except Exception as e:
            logger.error(f"Error extracting text file: {e}")
            raise
    
    def _extract_image_text(self, file_path: str) -> str:
        """Extract text from image using OCR"""
        try:
            image = Image.open(file_path)
            text = pytesseract.image_to_string(image)
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting image text: {e}")
            raise
    
    def chunk_text(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Split text into overlapping chunks
        
        Args:
            text: Text content to chunk
            metadata: Additional metadata for chunks
            
        Returns:
            List of chunk dictionaries
        """
        if not text.strip():
            return []
        
        # Clean and normalize text
        text = self._clean_text(text)
        
        chunks = []
        start = 0
        
        while start < len(text):
            # Determine chunk end
            end = start + self.chunk_size
            
            # If this isn't the last chunk, try to break at a sentence boundary
            if end < len(text):
                # Look for sentence endings within the overlap area
                overlap_start = max(start, end - self.chunk_overlap)
                sentence_end = self._find_sentence_boundary(text, overlap_start, end)
                if sentence_end > overlap_start:
                    end = sentence_end
            
            # Extract chunk
            chunk_text = text[start:end].strip()
            
            if chunk_text:
                # Generate hash for deduplication
                chunk_hash = hashlib.sha256(chunk_text.encode()).hexdigest()
                
                chunk_data = {
                    "text": chunk_text,
                    "hash": chunk_hash,
                    "start_char": start,
                    "end_char": end,
                    "length": len(chunk_text),
                    "metadata": metadata or {}
                }
                
                chunks.append(chunk_data)
            
            # Move to next chunk with overlap
            start = max(start + 1, end - self.chunk_overlap)
        
        logger.info(f"Created {len(chunks)} chunks from text of length {len(text)}")
        return chunks
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove special characters but keep basic punctuation
        text = re.sub(r'[^\w\s\.\,\!\?\;\:\-\(\)\[\]\{\}]', ' ', text)
        
        # Normalize line breaks
        text = text.replace('\n', ' ').replace('\r', ' ')
        
        return text.strip()
    
    def _find_sentence_boundary(self, text: str, start: int, end: int) -> int:
        """Find the best sentence boundary within a range"""
        # Look for sentence endings in reverse order
        for i in range(end - 1, start, -1):
            if text[i] in '.!?':
                # Check if it's not an abbreviation
                if i > 0 and text[i-1].isupper() and i < len(text) - 1 and text[i+1].isupper():
                    continue
                return i + 1
        
        return end
    
    def generate_embeddings(self, chunks: List[Dict[str, Any]]) -> List[List[float]]:
        """
        Generate embeddings for text chunks
        
        Args:
            chunks: List of chunk dictionaries
            
        Returns:
            List of embedding vectors
        """
        try:
            texts = [chunk["text"] for chunk in chunks]
            embeddings = self.model.encode(texts, convert_to_tensor=False)
            
            # Convert to list format
            embedding_list = embeddings.tolist() if hasattr(embeddings, 'tolist') else embeddings
            
            logger.info(f"Generated embeddings for {len(chunks)} chunks")
            return embedding_list
            
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise
    
    def process_document(
        self, 
        file_path: str, 
        file_type: str, 
        user_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Tuple[List[Dict[str, Any]], List[List[float]]]:
        """
        Complete document processing pipeline
        
        Args:
            file_path: Path to the document
            file_type: Type of document
            user_id: ID of the user
            metadata: Additional metadata
            
        Returns:
            Tuple of (chunks, embeddings)
        """
        try:
            # Extract text
            text = self.extract_text(file_path, file_type)
            
            # Prepare chunk metadata
            chunk_metadata = {
                "file_type": file_type,
                "user_id": user_id,
                "source_file": Path(file_path).name
            }
            
            if metadata:
                chunk_metadata.update(metadata)
            
            # Create chunks
            chunks = self.chunk_text(text, chunk_metadata)
            
            if not chunks:
                logger.warning(f"No chunks created for {file_path}")
                return [], []
            
            # Generate embeddings
            embeddings = self.generate_embeddings(chunks)
            
            logger.info(f"Successfully processed document {file_path}: {len(chunks)} chunks")
            return chunks, embeddings
            
        except Exception as e:
            logger.error(f"Error processing document {file_path}: {e}")
            raise
    
    def get_embedding_dimension(self) -> int:
        """Get the dimension of the embedding vectors"""
        return self.model.get_sentence_embedding_dimension()
    
    def update_model(self, model_name: str):
        """Update the embedding model"""
        try:
            self.model = SentenceTransformer(model_name)
            logger.info(f"Updated embedding model to {model_name}")
        except Exception as e:
            logger.error(f"Error updating model: {e}")
            raise
