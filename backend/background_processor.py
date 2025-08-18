"""
Background Document Processing Service
Handles async processing of uploaded documents
"""

import logging
import threading
import time
import tempfile
import os
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from supabase import Client
from s3_service import S3Service
from document_processor import DocumentProcessor
from vector_service import VectorService

logger = logging.getLogger(__name__)


class BackgroundProcessor:
    """Service for background processing of uploaded documents"""
    
    def __init__(
        self, 
        supabase_client: Client,
        s3_service: S3Service,
        vector_service: VectorService,
        document_processor: DocumentProcessor
    ):
        """Initialize background processor"""
        self.supabase = supabase_client
        self.s3_service = s3_service
        self.vector_service = vector_service
        self.document_processor = document_processor
        self.processing_queue = []
        self.is_running = False
        self.processing_thread = None
        
    def start_processing(self):
        """Start the background processing thread"""
        if not self.is_running:
            try:
                self.is_running = True
                self.processing_thread = threading.Thread(target=self._processing_loop, daemon=True)
                self.processing_thread.start()
                logger.info("Background processing started successfully")
            except Exception as e:
                logger.error(f"Failed to start background processing: {e}")
                self.is_running = False
                raise
    
    def stop_processing(self):
        """Stop the background processing thread"""
        self.is_running = False
        if self.processing_thread:
            self.processing_thread.join()
            logger.info("Background processing stopped")
    
    def restart_processing(self):
        """Restart the background processing if it died"""
        if not self.is_running or (self.processing_thread and not self.processing_thread.is_alive()):
            logger.info("Restarting background processing")
            self.stop_processing()
            time.sleep(1)  # Brief pause
            self.start_processing()
        else:
            logger.info("Background processing is already running")
    
    def is_healthy(self) -> bool:
        """Check if background processing is healthy"""
        return self.is_running and self.processing_thread and self.processing_thread.is_alive()
    
    def add_to_queue(self, document_id: str, user_id: str, s3_object_key: str, file_type: str):
        """Add a document to the processing queue"""
        queue_item = {
            "document_id": document_id,
            "user_id": user_id,
            "s3_object_key": s3_object_key,
            "file_type": file_type,
            "added_at": datetime.now(timezone.utc)
        }
        
        self.processing_queue.append(queue_item)
        logger.info(f"Added document {document_id} to processing queue")
        logger.info(f"Current queue length: {len(self.processing_queue)}")
        logger.info(f"Queue contents: {[item['document_id'] for item in self.processing_queue]}")
        
        # Check if background processor is running
        if not self.is_running:
            logger.warning("Background processor not running, starting it...")
            self.start_processing()
    
    def _processing_loop(self):
        """Main processing loop"""
        logger.info("Background processing loop started")
        loop_count = 0
        
        while self.is_running:
            try:
                loop_count += 1
                logger.info(f"Processing loop iteration {loop_count}")
                
                if self.processing_queue:
                    # Get next document from queue
                    doc_info = self.processing_queue.pop(0)
                    logger.info(f"Processing document from queue: {doc_info['document_id']}")
                    logger.info(f"Queue length after pop: {len(self.processing_queue)}")
                    
                    try:
                        self._process_document(doc_info)
                        logger.info(f"Successfully completed processing document {doc_info['document_id']}")
                    except Exception as e:
                        logger.error(f"Error processing document {doc_info['document_id']}: {e}")
                        self._mark_document_failed(doc_info['document_id'], str(e))
                else:
                    # No documents to process, wait a bit
                    logger.info(f"No documents in queue, waiting... (loop {loop_count})")
                    time.sleep(1)
                    
            except Exception as e:
                logger.error(f"Error in processing loop iteration {loop_count}: {e}")
                # Don't exit the loop, just wait and continue
                time.sleep(5)  # Wait longer on error
                continue
        
        logger.info(f"Background processing loop ended after {loop_count} iterations")
    
    def _process_document(self, doc_info: Dict[str, Any]):
        """Process a single document"""
        document_id = doc_info["document_id"]
        user_id = doc_info["user_id"]
        s3_object_key = doc_info["s3_object_key"]
        file_type = doc_info["file_type"]
        
        logger.info(f"Processing document {document_id}")
        
        try:
            # Update document status to processing
            self._update_document_status(document_id, "processing")
            logger.info(f"Updated status to processing for {document_id}")
            
            # Download file from S3 to temporary location
            logger.info(f"Downloading {s3_object_key} from S3...")
            temp_file = self._download_from_s3(s3_object_key, file_type)
            
            if not temp_file:
                raise Exception("Failed to download file from S3")
            
            logger.info(f"Downloaded to {temp_file}")
            
            try:
                # Process the document
                logger.info(f"Starting document processing for {document_id}...")
                chunks, embeddings = self.document_processor.process_document(
                    temp_file, file_type, user_id
                )
                
                logger.info(f"Generated {len(chunks)} chunks and {len(embeddings)} embeddings")
                
                if not chunks or not embeddings:
                    raise Exception("No chunks or embeddings generated")
                
                # Add user_id to chunk metadata for vector service
                for chunk in chunks:
                    chunk["user_id"] = user_id
                    chunk["file_type"] = file_type
                
                # Store in vector database
                logger.info(f"Storing chunks in vector database...")
                vector_ids = self.vector_service.store_chunks(document_id, chunks, embeddings)
                logger.info(f"Stored {len(vector_ids)} chunks in vector database")
                
                # Store chunk metadata in Supabase
                logger.info(f"Storing chunk metadata in Supabase...")
                self._store_chunk_metadata(document_id, chunks, vector_ids)
                logger.info(f"Stored chunk metadata in Supabase")
                
                # Update document status to processed
                logger.info(f"Updating final status to processed...")
                self._update_document_status(
                    document_id, 
                    "processed", 
                    chunk_count=len(chunks)
                )
                
                logger.info(f"Successfully processed document {document_id}: {len(chunks)} chunks")
                
            finally:
                # Clean up temporary file
                if temp_file and os.path.exists(temp_file):
                    os.unlink(temp_file)
                    logger.info(f"Cleaned up temporary file {temp_file}")
                    
        except Exception as e:
            logger.error(f"Error processing document {document_id}: {e}")
            self._mark_document_failed(document_id, str(e))
            raise
    
    def _download_from_s3(self, s3_object_key: str, file_type: str) -> Optional[str]:
        """Download file from S3 to temporary location"""
        try:
            logger.info(f"Creating temporary file for {s3_object_key}")
            # Create temporary file
            temp_file = tempfile.mktemp(suffix=f".{file_type}")
            logger.info(f"Temporary file created: {temp_file}")
            
            # Download from S3
            logger.info(f"Starting S3 download of {s3_object_key} to {temp_file}")
            download_result = self.s3_service.download_file(s3_object_key, temp_file)
            
            if download_result['success']:
                logger.info(f"S3 download successful: {temp_file}")
                # Verify file exists and has content
                if os.path.exists(temp_file) and os.path.getsize(temp_file) > 0:
                    logger.info(f"File verified: {temp_file} ({os.path.getsize(temp_file)} bytes)")
                    return temp_file
                else:
                    logger.error(f"Downloaded file is empty or missing: {temp_file}")
                    return None
            else:
                logger.error(f"Failed to download from S3: {download_result['error']}")
                return None
                
        except Exception as e:
            logger.error(f"Error downloading from S3: {e}")
            return None
    
    def _store_chunk_metadata(self, document_id: str, chunks: list, vector_ids: list):
        """Store chunk metadata in Supabase"""
        try:
            chunk_records = []
            
            for i, (chunk, vector_id) in enumerate(zip(chunks, vector_ids)):
                chunk_record = {
                    "document_id": document_id,
                    "chunk_index": i,
                    "chunk_text": chunk["text"],  # Add the missing chunk_text field
                    "chunk_length": chunk["length"],
                    "chunk_hash": chunk["hash"],
                    "vector_id": vector_id,
                    "metadata": chunk.get("metadata", {})
                }
                chunk_records.append(chunk_record)
            
            logger.info(f"Preparing to store {len(chunks)} chunk records in Supabase")
            logger.info(f"Sample chunk record: {chunk_records[0] if chunk_records else 'No chunks'}")
            
            # Insert chunk metadata
            self.supabase.table('document_chunks').insert(chunk_records).execute()
            
            logger.info(f"Successfully stored metadata for {len(chunks)} chunks")
            
        except Exception as e:
            logger.error(f"Error storing chunk metadata: {e}")
            logger.error(f"Chunk records that failed: {chunk_records[:2] if chunk_records else 'No chunks'}")
            raise
    
    def _update_document_status(self, document_id: str, status: str, **kwargs):
        """Update document status in Supabase"""
        try:
            update_data = {
                "status": status,
                "processed_at": datetime.now(timezone.utc).isoformat() if status == "processed" else None
            }
            
            # Add additional fields
            update_data.update(kwargs)
            
            # Remove None values
            update_data = {k: v for k, v in update_data.items() if v is not None}
            
            logger.info(f"Updating document {document_id} status to {status}")
            self.supabase.table('documents').update(update_data).eq('id', document_id).execute()
            logger.info(f"Successfully updated document {document_id} status to {status}")
            
        except Exception as e:
            logger.error(f"Error updating document status: {e}")
            raise
    
    def _mark_document_failed(self, document_id: str, error_message: str):
        """Mark document as failed with error message"""
        try:
            self._update_document_status(
                document_id, 
                "failed", 
                processing_error=error_message
            )
        except Exception as e:
            logger.error(f"Error marking document as failed: {e}")
    
    def get_queue_status(self) -> Dict[str, Any]:
        """Get current processing queue status"""
        return {
            "queue_length": len(self.processing_queue),
            "is_running": self.is_running,
            "next_documents": [
                {
                    "document_id": doc["document_id"],
                    "added_at": doc["added_at"].isoformat()
                }
                for doc in self.processing_queue[:5]  # Show next 5
            ]
        }
    
    def process_document_sync(self, document_id: str, user_id: str, s3_object_key: str, file_type: str):
        """Process a document synchronously (for testing or immediate processing)"""
        doc_info = {
            "document_id": document_id,
            "user_id": user_id,
            "s3_object_key": s3_object_key,
            "file_type": file_type,
            "added_at": datetime.now(timezone.utc)
        }
        
        return self._process_document(doc_info)
