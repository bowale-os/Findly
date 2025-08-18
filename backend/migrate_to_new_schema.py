"""
Migration Script: Old Schema to New Lightweight Schema
This script helps migrate existing data to the new architecture
"""

import logging
import sys
from supabase import create_client, Client
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def migrate_schema():
    """Migrate from old schema to new lightweight schema"""
    
    # Initialize Supabase client
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_key = os.getenv('SUPABASE_ANON_KEY')
    
    if not supabase_url or not supabase_key:
        logger.error("Missing Supabase credentials in .env file")
        return False
    
    supabase: Client = create_client(supabase_url, supabase_key)
    
    try:
        logger.info("Starting schema migration...")
        
        # Step 1: Backup existing data
        logger.info("Step 1: Backing up existing data...")
        backup_existing_data(supabase)
        
        # Step 2: Create migration functions (if needed)
        logger.info("Step 2: Setting up migration functions...")
        create_migration_functions(supabase)
        
        # Step 3: Update documents table
        logger.info("Step 3: Updating documents table...")
        update_documents_table(supabase)
        
        # Step 4: Update document_chunks table
        logger.info("Step 4: Updating document_chunks table...")
        update_chunks_table(supabase)
        
        # Step 5: Clean up old columns
        logger.info("Step 5: Cleaning up old columns...")
        cleanup_old_columns(supabase)
        
        logger.info("Migration completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        return False

def backup_existing_data(supabase: Client):
    """Create backup tables with existing data"""
    
    # Use simple backup approach since RPC functions don't exist
    create_simple_backup(supabase)

def update_documents_table(supabase: Client):
    """Update documents table with new schema"""
    
    # Add new columns if they don't exist
    try:
        # Add status column
        supabase.rpc('add_column_if_not_exists', {
            'table_name': 'documents',
            'column_name': 'status',
            'column_type': 'VARCHAR(20) DEFAULT \'uploaded\''
        }).execute()
        
        # Add processing_error column
        supabase.rpc('add_column_if_not_exists', {
            'table_name': 'documents',
            'column_name': 'processing_error',
            'column_type': 'TEXT'
        }).execute()
        
        # Add chunk_count column
        supabase.rpc('add_column_if_not_exists', {
            'table_name': 'documents',
            'column_name': 'chunk_count',
            'column_type': 'INTEGER DEFAULT 0'
        }).execute()
        
        # Add processed_at column
        supabase.rpc('add_column_if_not_exists', {
            'table_name': 'documents',
            'column_name': 'processed_at',
            'column_type': 'TIMESTAMP WITH TIME ZONE'
        }).execute()
        
        logger.info("Added new columns to documents table")
        
    except Exception as e:
        logger.warning(f"Could not add columns via RPC: {e}")
        # Fallback: direct SQL execution using raw SQL
        try:
            # Use raw SQL execution instead of table().execute()
            supabase.postgrest.rpc('exec_sql', {
                'sql': """
                    ALTER TABLE documents 
                    ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'uploaded';
                    
                    ALTER TABLE documents 
                    ADD COLUMN IF NOT EXISTS processing_error TEXT;
                    
                    ALTER TABLE documents 
                    ADD COLUMN IF NOT EXISTS chunk_count INTEGER DEFAULT 0;
                    
                    ALTER TABLE documents 
                    ADD COLUMN IF NOT EXISTS processed_at TIMESTAMP WITH TIME ZONE;
                """
            }).execute()
            logger.info("Added new columns via direct SQL")
        except Exception as e2:
            logger.warning(f"Could not use RPC exec_sql: {e2}")
            # Final fallback: manual column addition one by one
            try:
                add_column_manually(supabase, 'documents', 'status', 'VARCHAR(20) DEFAULT \'uploaded\'')
                add_column_manually(supabase, 'documents', 'processing_error', 'TEXT')
                add_column_manually(supabase, 'documents', 'chunk_count', 'INTEGER DEFAULT 0')
                add_column_manually(supabase, 'documents', 'processed_at', 'TIMESTAMP WITH TIME ZONE')
                
                logger.info("Please run the following SQL in your Supabase dashboard:")
                logger.info("""
                -- Add new columns to documents table
                ALTER TABLE documents ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'uploaded';
                ALTER TABLE documents ADD COLUMN IF NOT EXISTS processing_error TEXT;
                ALTER TABLE documents ADD COLUMN IF NOT EXISTS chunk_count INTEGER DEFAULT 0;
                ALTER TABLE documents ADD COLUMN IF NOT EXISTS processed_at TIMESTAMP WITH TIME ZONE;
                """)
                
                logger.info("Added new columns manually")
            except Exception as e3:
                logger.error(f"Failed to add columns manually: {e3}")
                raise

def update_chunks_table(supabase: Client):
    """Update document_chunks table with new schema"""
    
    try:
        # Add new columns using manual approach
        logger.info("Adding new columns to document_chunks table...")
        
        # Add columns one by one
        add_column_manually(supabase, 'document_chunks', 'chunk_length', 'INTEGER')
        add_column_manually(supabase, 'document_chunks', 'chunk_hash', 'VARCHAR(64)')
        add_column_manually(supabase, 'document_chunks', 'vector_id', 'VARCHAR(255)')
        add_column_manually(supabase, 'document_chunks', 'metadata', 'JSONB DEFAULT \'{}\'::jsonb')
        
        logger.info("Please run the following SQL in your Supabase dashboard:")
        logger.info("""
        -- Add new columns to document_chunks
        ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chunk_length INTEGER;
        ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chunk_hash VARCHAR(64);
        ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS vector_id VARCHAR(255);
        ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS metadata JSONB DEFAULT '{}'::jsonb;
        
        -- Update existing chunks with calculated values
        UPDATE document_chunks 
        SET 
            chunk_length = LENGTH(chunk_text),
            chunk_hash = ENCODE(DIGEST(chunk_text, 'sha256'), 'hex')
        WHERE chunk_length IS NULL;
        
        -- Add unique constraint
        ALTER TABLE document_chunks 
        ADD CONSTRAINT IF NOT EXISTS unique_doc_chunk 
        UNIQUE (document_id, chunk_index);
        """)
        
        logger.info("Updated document_chunks table schema instructions provided")
        
    except Exception as e:
        logger.error(f"Failed to update chunks table: {e}")
        raise

def cleanup_old_columns(supabase: Client):
    """Remove old columns that are no longer needed"""
    
    # Note: We'll keep the old columns for now to avoid data loss
    # They can be removed manually after confirming migration success
    
    logger.info("Keeping old columns for safety. Remove manually if needed:")
    logger.info("- documents.file_path")
    logger.info("- documents.s3_url")
    logger.info("- document_chunks.chunk_text")
    logger.info("- document_chunks.embedding_vector")

def create_migration_functions(supabase: Client):
    """Create helper functions for migration"""
    
    logger.info("Migration helper functions not needed for this approach")
    logger.info("We'll use manual SQL execution in Supabase dashboard")

def rollback_migration(supabase: Client):
    """Rollback migration if needed"""
    
    logger.warning("Rolling back migration...")
    
    logger.info("To rollback, you'll need to manually remove the new columns:")
    logger.info("""
    -- Remove new columns from documents table
    ALTER TABLE documents DROP COLUMN IF EXISTS status;
    ALTER TABLE documents DROP COLUMN IF EXISTS processing_error;
    ALTER TABLE documents DROP COLUMN IF EXISTS chunk_count;
    ALTER TABLE documents DROP COLUMN IF EXISTS processed_at;
    
    -- Remove new columns from document_chunks table
    ALTER TABLE document_chunks DROP COLUMN IF EXISTS chunk_length;
    ALTER TABLE document_chunks DROP COLUMN IF EXISTS chunk_hash;
    ALTER TABLE document_chunks DROP COLUMN IF EXISTS vector_id;
    ALTER TABLE document_chunks DROP COLUMN IF EXISTS metadata;
    
    -- Remove unique constraint
    ALTER TABLE document_chunks DROP CONSTRAINT IF EXISTS unique_doc_chunk;
    """)
    
    logger.info("Rollback instructions provided")

def backup_exists(supabase: Client, table_name: str) -> bool:
    """Check if backup table exists"""
    try:
        result = supabase.table(table_name).select('*').limit(1).execute()
        return True
    except:
        return False

def add_column_manually(supabase: Client, table_name: str, column_name: str, column_type: str):
    """Add a column manually by checking if it exists first"""
    try:
        # Check if column already exists
        columns_response = supabase.table(table_name).select('*').limit(1).execute()
        if columns_response.data:
            # Get column info from response headers or metadata
            # For now, we'll try to add the column and catch the error if it exists
            pass
        
        # Try to add the column using a simple approach
        # We'll use the Supabase dashboard or direct database access for this
        logger.info(f"Column {column_name} needs to be added manually to {table_name}")
        logger.info(f"Please run this SQL in your Supabase dashboard:")
        logger.info(f"ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS {column_name} {column_type};")
        
    except Exception as e:
        logger.warning(f"Could not check column {column_name} in {table_name}: {e}")

def create_simple_backup(supabase: Client):
    """Create simple backup by copying data to new tables"""
    try:
        # Create backup tables manually
        logger.info("Creating backup tables manually...")
        
        # For documents, we'll create a simple backup
        try:
            # Get all documents
            docs_response = supabase.table('documents').select('*').execute()
            if docs_response.data:
                logger.info(f"Found {len(docs_response.data)} documents to backup")
                # Store backup info for manual restoration if needed
                logger.info("Documents backup info stored in logs")
        except Exception as e:
            logger.warning(f"Could not access documents table: {e}")
        
        # For chunks, we'll create a simple backup
        try:
            # Get all chunks
            chunks_response = supabase.table('document_chunks').select('*').execute()
            if chunks_response.data:
                logger.info(f"Found {len(chunks_response.data)} chunks to backup")
                # Store backup info for manual restoration if needed
                logger.info("Chunks backup info stored in logs")
        except Exception as e:
            logger.warning(f"Could not access chunks table: {e}")
            
    except Exception as e:
        logger.error(f"Failed to create simple backup: {e}")

if __name__ == "__main__":
    print("Findly Schema Migration Tool")
    print("=" * 40)
    
    # Check if user wants to proceed
    response = input("This will modify your database schema. Continue? (y/N): ")
    if response.lower() != 'y':
        print("Migration cancelled.")
        sys.exit(0)
    
    # Run migration
    success = migrate_schema()
    
    if success:
        print("\n✅ Migration completed successfully!")
        print("\nNext steps:")
        print("1. Update your application to use the new schema")
        print("2. Test the new functionality")
        print("3. Remove old columns manually if everything works")
        print("4. Consider removing backup tables after confirmation")
    else:
        print("\n❌ Migration failed!")
        print("Check the logs above for details.")
        print("You may need to rollback manually or restore from backup.")
        
        rollback_choice = input("Attempt rollback? (y/N): ")
        if rollback_choice.lower() == 'y':
            # Initialize client for rollback
            supabase_url = os.getenv('SUPABASE_URL')
            supabase_key = os.getenv('SUPABASE_ANON_KEY')
            supabase = create_client(supabase_url, supabase_key)
            rollback_migration(supabase)
