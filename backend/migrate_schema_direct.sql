-- Findly Schema Migration Script
-- Run this directly in your Supabase SQL Editor

-- Step 1: Add new columns to documents table
ALTER TABLE documents ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'uploaded';
ALTER TABLE documents ADD COLUMN IF NOT EXISTS processing_error TEXT;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS chunk_count INTEGER DEFAULT 0;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS processed_at TIMESTAMP WITH TIME ZONE;

-- Step 2: Add new columns to document_chunks table
ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chunk_text TEXT; -- Add the missing chunk_text field
ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chunk_length INTEGER;
ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chunk_hash VARCHAR(64);
ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS vector_id VARCHAR(255);
ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS metadata JSONB DEFAULT '{}'::jsonb;

-- Step 3: Update existing chunks with calculated values
UPDATE document_chunks 
SET 
    chunk_length = LENGTH(chunk_text),
    chunk_hash = ENCODE(DIGEST(chunk_text, 'sha256'), 'hex')
WHERE chunk_length IS NULL;

-- Step 4: Add unique constraint to document_chunks (with error handling)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint 
        WHERE conname = 'unique_doc_chunk'
    ) THEN
        ALTER TABLE document_chunks 
        ADD CONSTRAINT unique_doc_chunk 
        UNIQUE (document_id, chunk_index);
    END IF;
END $$;

-- Step 5: Create indexes for better performance (with error handling)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_indexes 
        WHERE indexname = 'idx_documents_status'
    ) THEN
        CREATE INDEX idx_documents_status ON documents(status);
    END IF;
    
    IF NOT EXISTS (
        SELECT 1 FROM pg_indexes 
        WHERE indexname = 'idx_document_chunks_vector_id'
    ) THEN
        CREATE INDEX idx_document_chunks_vector_id ON document_chunks(vector_id);
    END IF;
    
    -- Add index for chunk_text search
    IF NOT EXISTS (
        SELECT 1 FROM pg_indexes 
        WHERE indexname = 'idx_document_chunks_text'
    ) THEN
        CREATE INDEX idx_document_chunks_text ON document_chunks USING gin(to_tsvector('english', chunk_text));
    END IF;
END $$;

-- Step 6: Verify the changes
SELECT 
    'documents' as table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns 
WHERE table_name = 'documents' 
AND column_name IN ('status', 'processing_error', 'chunk_count', 'processed_at')
ORDER BY column_name;

SELECT 
    'document_chunks' as table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns 
WHERE table_name = 'document_chunks' 
AND column_name IN ('chunk_text', 'chunk_length', 'chunk_hash', 'vector_id', 'metadata')
ORDER BY column_name;

-- Migration completed successfully!
-- You can now run the updated application
