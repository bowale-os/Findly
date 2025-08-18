#!/usr/bin/env python3
"""
Migration script to move existing local files to S3
Run this script after setting up S3 credentials and bucket
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client, Client
from s3_service import S3Service
from config import config

# Load environment variables
load_dotenv()

def migrate_files_to_s3():
    """Migrate existing local files to S3"""
    
    # Initialize services
    supabase: Client = create_client(
        config['development'].SUPABASE_URL,
        config['development'].SUPABASE_SERVICE_ROLE_KEY  # Use service role for migration
    )
    
    s3_service = S3Service()
    
    print("Starting migration to S3...")
    
    try:
        # Get all documents from database
        response = supabase.table('documents').select('*').execute()
        documents = response.data
        
        if not documents:
            print("No documents found in database")
            return
        
        print(f"Found {len(documents)} documents to migrate")
        
        migrated_count = 0
        failed_count = 0
        
        for doc in documents:
            try:
                # Check if file already has S3 info
                if doc.get('s3_object_key') and doc.get('s3_url'):
                    print(f"Document {doc['id']} already migrated to S3, skipping...")
                    continue
                
                # Check if local file exists
                local_file_path = doc.get('file_path')
                if not local_file_path or not os.path.exists(local_file_path):
                    print(f"Local file not found for document {doc['id']}: {local_file_path}")
                    failed_count += 1
                    continue
                
                print(f"Migrating document {doc['id']}: {doc['original_filename']}")
                
                # Read local file and upload to S3
                with open(local_file_path, 'rb') as file:
                    s3_result = s3_service.upload_file(file, doc['user_id'], doc['original_filename'])
                
                if not s3_result['success']:
                    print(f"Failed to upload {doc['original_filename']} to S3: {s3_result['error']}")
                    failed_count += 1
                    continue
                
                # Update database record
                update_data = {
                    's3_object_key': s3_result['s3_object_key'],
                    's3_url': s3_result['s3_url'],
                    'file_path': s3_result['s3_url']  # Update file_path to S3 URL for backward compatibility
                }
                
                supabase.table('documents').update(update_data).eq('id', doc['id']).execute()
                
                print(f"Successfully migrated {doc['original_filename']}")
                migrated_count += 1
                
                # Optionally remove local file after successful migration
                # Uncomment the next line if you want to delete local files
                # os.remove(local_file_path)
                
            except Exception as e:
                print(f"Error migrating document {doc['id']}: {str(e)}")
                failed_count += 1
        
        print(f"\nMigration completed!")
        print(f"Successfully migrated: {migrated_count}")
        print(f"Failed: {failed_count}")
        
        if failed_count > 0:
            print("\nSome documents failed to migrate. Check the logs above for details.")
        
    except Exception as e:
        print(f"Migration failed: {str(e)}")
        sys.exit(1)

def cleanup_local_files():
    """Remove local files after successful migration (optional)"""
    
    if not input("\nDo you want to remove local files? (y/N): ").lower().startswith('y'):
        print("Skipping local file cleanup")
        return
    
    try:
        # Initialize Supabase
        supabase: Client = create_client(
            config['development'].SUPABASE_URL,
            config['development'].SUPABASE_SERVICE_ROLE_KEY
        )
        
        # Get all documents
        response = supabase.table('documents').select('*').execute()
        documents = response.data
        
        removed_count = 0
        
        for doc in documents:
            local_file_path = doc.get('file_path')
            
            # Only remove if it's a local path (not S3 URL)
            if local_file_path and os.path.exists(local_file_path) and not local_file_path.startswith('http'):
                try:
                    os.remove(local_file_path)
                    removed_count += 1
                    print(f"Removed local file: {local_file_path}")
                except Exception as e:
                    print(f"Failed to remove {local_file_path}: {str(e)}")
        
        print(f"\nRemoved {removed_count} local files")
        
    except Exception as e:
        print(f"Cleanup failed: {str(e)}")

if __name__ == '__main__':
    print("S3 Migration Tool for Findly")
    print("=" * 40)
    
    # Check if S3 is configured
    if not config['development'].S3_BUCKET_NAME:
        print("Error: S3_BUCKET_NAME not configured in environment variables")
        sys.exit(1)
    
    if not config['development'].AWS_ACCESS_KEY_ID:
        print("Error: AWS_ACCESS_KEY_ID not configured in environment variables")
        sys.exit(1)
    
    # Run migration
    migrate_files_to_s3()
    
    # Optional cleanup
    cleanup_local_files()
    
    print("\nMigration tool completed!")

