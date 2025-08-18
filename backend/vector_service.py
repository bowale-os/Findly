"""
Vector Database Service using Qdrant
Handles storage and retrieval of document embeddings and chunk text
"""

import hashlib
import json
import logging
from typing import Dict, List, Optional, Tuple, Any
from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.http.models import Distance, VectorParams
import numpy as np

logger = logging.getLogger(__name__)


class VectorService:
    """Service for managing document embeddings in Qdrant vector database"""
    
    def __init__(self, host: str = "localhost", port: int = 6333, vector_size: int = None, url: str = None):
        """Initialize Qdrant client"""
        if url:
            # Use URL for cloud instances
            self.client = QdrantClient(url=url)
        else:
            # Use host/port for local instances
            self.client = QdrantClient(host=host, port=port)
        
        self.collection_name = "document_chunks"
        
        # Use provided vector_size or default to 768 for all-mpnet-base-v2
        if vector_size is not None:
            self.vector_size = vector_size
        else:
            self.vector_size = 768  # Default for all-mpnet-base-v2
        
        self._ensure_collection_exists()
    
    def _ensure_collection_exists(self):
        """Ensure the collection exists with proper configuration"""
        try:
            logger.info(f"Checking if collection '{self.collection_name}' exists...")
            collections = self.client.get_collections()
            collection_names = [col.name for col in collections.collections]
            logger.info(f"Available collections: {collection_names}")
            
            if self.collection_name not in collection_names:
                logger.info(f"Creating collection '{self.collection_name}' with vector size {self.vector_size}")
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_size,
                        distance=Distance.COSINE
                    )
                )
                logger.info(f"Successfully created collection: {self.collection_name}")
            else:
                logger.info(f"Collection '{self.collection_name}' already exists")
                
                # Verify collection configuration and recreate if needed
                try:
                    collection_info = self.client.get_collection(self.collection_name)
                    logger.info(f"Collection config: {collection_info.config}")
                    
                    # Check if vector size matches
                    current_size = collection_info.config.params.vectors.size
                    if current_size != self.vector_size:
                        logger.warning(f"Collection vector size mismatch: expected {self.vector_size}, got {current_size}")
                        logger.info("Recreating collection with correct configuration...")
                        self._recreate_collection()
                    else:
                        logger.info("Collection configuration is correct")
                        
                except Exception as e:
                    logger.error(f"Error checking collection config: {e}")
                    logger.info("Recreating collection due to configuration error...")
                    self._recreate_collection()
                
        except Exception as e:
            logger.error(f"Error ensuring collection exists: {e}")
            logger.error(f"Qdrant client status: {self.client}")
            raise
    
    def _recreate_collection(self):
        """Recreate the collection with correct configuration"""
        try:
            logger.info(f"Deleting existing collection '{self.collection_name}'...")
            self.client.delete_collection(self.collection_name)
            logger.info(f"Collection '{self.collection_name}' deleted")
            
            # Wait a moment for deletion to complete
            import time
            time.sleep(1)
            
            logger.info(f"Creating new collection '{self.collection_name}' with vector size {self.vector_size}")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE
                )
            )
            logger.info(f"Successfully recreated collection: {self.collection_name}")
            
        except Exception as e:
            logger.error(f"Error recreating collection: {e}")
            raise
    
    def clear_collection(self):
        """Clear all data from the collection"""
        try:
            logger.info(f"Clearing all data from collection '{self.collection_name}'...")
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=models.FilterSelector(
                    filter=models.Filter()
                )
            )
            logger.info(f"Collection '{self.collection_name}' cleared")
        except Exception as e:
            logger.error(f"Error clearing collection: {e}")
            raise
    
    def store_chunks(
        self, 
        document_id: str, 
        chunks: List[Dict[str, Any]], 
        embeddings: List[List[float]]
    ) -> List[str]:
        """
        Store document chunks with embeddings
        
        Args:
            document_id: UUID of the document
            chunks: List of chunk dictionaries with text and metadata
            embeddings: List of embedding vectors
            
        Returns:
            List of vector IDs for the stored chunks
        """
        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks must match number of embeddings")
        
        vector_ids = []
        
        try:
            logger.info(f"Starting to store {len(chunks)} chunks for document {document_id}")
            
            # Verify collection exists before storing
            self._ensure_collection_exists()
            
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                # Generate unique integer vector ID using hash of document_id + chunk_index
                # This ensures uniqueness across documents while keeping integer format
                unique_string = f"{document_id}_{i}"
                vector_id = hash(unique_string) % (2**63)  # Convert to positive 64-bit integer
                vector_ids.append(str(vector_id))  # Store as string for return
                
                # Create payload with metadata
                payload = {
                    "document_id": document_id,
                    "chunk_index": i,
                    "chunk_text": chunk["text"],
                    "chunk_hash": chunk["hash"],
                    "metadata": chunk.get("metadata", {}),
                    "file_type": chunk.get("file_type"),
                    "user_id": chunk.get("user_id")
                }
                
                logger.info(f"Storing chunk {i} with vector_id: {vector_id}")
                
                # Store in Qdrant with integer ID
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=[
                        models.PointStruct(
                            id=vector_id,  # Use unique integer ID
                            vector=embedding,
                            payload=payload
                        )
                    ]
                )
                
                logger.info(f"Successfully stored chunk {i}")
                
            logger.info(f"Successfully stored {len(chunks)} chunks for document {document_id}")
            return vector_ids
            
        except Exception as e:
            logger.error(f"Error storing chunks: {e}")
            logger.error(f"Chunks data: {chunks[:2] if chunks else 'No chunks'}")  # Log first 2 chunks
            logger.error(f"Embeddings shape: {len(embeddings) if embeddings else 'No embeddings'}")
            
            # Clean up any stored chunks on failure
            for vector_id in vector_ids:
                try:
                    # Convert back to integer for deletion
                    int_id = int(vector_id)
                    self.client.delete(
                        collection_name=self.collection_name,
                        points_selector=models.PointIdsList(
                            points=[int_id]
                        )
                    )
                except:
                    pass
            raise
    
    def search_similar(
        self, 
        query_embedding: List[float], 
        limit: int = 5,
        user_id: Optional[str] = None,
        document_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar chunks using vector similarity
        
        Args:
            query_embedding: Query embedding vector
            limit: Maximum number of results
            user_id: Filter by user ID
            document_ids: Filter by specific document IDs
            
        Returns:
            List of similar chunks with scores
        """
        try:
            # Build filter conditions
            filter_conditions = []
            
            if user_id:
                filter_conditions.append(
                    models.FieldCondition(
                        key="user_id",
                        match=models.MatchValue(value=user_id)
                    )
                )
            
            if document_ids:
                filter_conditions.append(
                    models.FieldCondition(
                        key="document_id",
                        match=models.MatchAny(any=document_ids)
                    )
                )
            
            # Perform search
            search_result = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=limit,
                query_filter=models.Filter(
                    must=filter_conditions
                ) if filter_conditions else None,
                with_payload=True,
                with_vectors=False
            )
            
            # Format results
            results = []
            for point in search_result:
                results.append({
                    "vector_id": point.id,
                    "score": point.score,
                    "document_id": point.payload["document_id"],
                    "chunk_index": point.payload["chunk_index"],
                    "chunk_text": point.payload["chunk_text"],
                    "chunk_hash": point.payload["chunk_hash"],
                    "metadata": point.payload.get("metadata", {})
                })
            
            return results
            
        except Exception as e:
            logger.error(f"Error searching similar chunks: {e}")
            raise
    
    def delete_document_chunks(self, document_id: str) -> bool:
        """
        Delete all chunks for a specific document
        
        Args:
            document_id: UUID of the document
            
        Returns:
            True if successful
        """
        try:
            # Find all chunks for this document
            search_result = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=document_id)
                        )
                    ]
                ),
                limit=1000,  # Adjust based on expected chunk count
                with_payload=False
            )
            
            if search_result[0]:  # Points exist
                point_ids = [point.id for point in search_result[0]]
                
                # Delete all points
                self.client.delete(
                    collection_name=self.collection_name,
                    points_selector=models.PointIdsList(points=point_ids)
                )
                
                logger.info(f"Deleted {len(point_ids)} chunks for document {document_id}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error deleting document chunks: {e}")
            raise
    
    def get_chunk_by_id(self, vector_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a specific chunk by vector ID
        
        Args:
            vector_id: Unique identifier for the chunk
            
        Returns:
            Chunk data or None if not found
        """
        try:
            result = self.client.retrieve(
                collection_name=self.collection_name,
                ids=[vector_id],
                with_payload=True,
                with_vectors=False
            )
            
            if result and len(result) > 0:
                point = result[0]
                return {
                    "vector_id": point.id,
                    "document_id": point.payload["document_id"],
                    "chunk_index": point.payload["chunk_index"],
                    "chunk_text": point.payload["chunk_text"],
                    "chunk_hash": point.payload["chunk_hash"],
                    "metadata": point.payload.get("metadata", {})
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error retrieving chunk {vector_id}: {e}")
            raise
    
    def update_vector_size(self, new_size: int):
        """Update vector size and recreate collection if needed"""
        if new_size != self.vector_size:
            logger.info(f"Vector size changed from {self.vector_size} to {new_size}")
            self.vector_size = new_size
            # Recreate collection with new dimensions
            self._recreate_collection()
