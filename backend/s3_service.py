import boto3
import os
from botocore.exceptions import ClientError, NoCredentialsError
from werkzeug.utils import secure_filename
import uuid
from datetime import datetime
from config import config

class S3Service:
    def __init__(self):
        self.s3_client = boto3.client(
            's3',
            aws_access_key_id=config['development'].AWS_ACCESS_KEY_ID,
            aws_secret_access_key=config['development'].AWS_SECRET_ACCESS_KEY,
            region_name=config['development'].AWS_REGION,
            endpoint_url=config['development'].S3_ENDPOINT_URL if hasattr(config['development'], 'S3_ENDPOINT_URL') and config['development'].S3_ENDPOINT_URL else None
        )
        self.bucket_name = config['development'].S3_BUCKET_NAME
    
    def upload_file(self, file, user_id, original_filename):
        """
        Upload a file to S3 and return the S3 object key and URL
        """
        try:
            # Generate unique filename
            file_extension = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
            unique_filename = f"{user_id}/{uuid.uuid4()}.{file_extension}"
            
            # Upload to S3
            self.s3_client.upload_fileobj(
                file,
                self.bucket_name,
                unique_filename,
                ExtraArgs={
                    'ContentType': self._get_content_type(file_extension),
                    'Metadata': {
                        'original_filename': original_filename,
                        'user_id': str(user_id),
                        'uploaded_at': datetime.utcnow().isoformat()
                    }
                }
            )
            
            # Generate S3 URL
            s3_url = f"https://{self.bucket_name}.s3.{config['development'].AWS_REGION}.amazonaws.com/{unique_filename}"
            
            return {
                's3_object_key': unique_filename,
                's3_url': s3_url,
                'success': True
            }
            
        except NoCredentialsError:
            return {'success': False, 'error': 'AWS credentials not found'}
        except ClientError as e:
            return {'success': False, 'error': f'S3 upload failed: {str(e)}'}
        except Exception as e:
            return {'success': False, 'error': f'Upload failed: {str(e)}'}
    
    def delete_file(self, s3_object_key):
        """
        Delete a file from S3
        """
        try:
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=s3_object_key
            )
            return {'success': True}
        except ClientError as e:
            return {'success': False, 'error': f'S3 deletion failed: {str(e)}'}
    
    def get_file_url(self, s3_object_key, expires_in=3600):
        """
        Generate a presigned URL for temporary access to a file
        """
        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': s3_object_key},
                ExpiresIn=expires_in
            )
            return {'success': True, 'url': url}
        except ClientError as e:
            return {'success': False, 'error': f'Failed to generate presigned URL: {str(e)}'}
    
    def _get_content_type(self, file_extension):
        """
        Get the appropriate content type for a file extension
        """
        content_types = {
            'pdf': 'application/pdf',
            'txt': 'text/plain',
            'doc': 'application/msword',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'md': 'text/markdown'
        }
        return content_types.get(file_extension, 'application/octet-stream')
    
    def file_exists(self, s3_object_key):
        """
        Check if a file exists in S3
        """
        try:
            self.s3_client.head_object(Bucket=self.bucket_name, Key=s3_object_key)
            return True
        except ClientError:
            return False
    
    def download_file(self, s3_object_key, local_path):
        """
        Download a file from S3 to local path
        
        Args:
            s3_object_key: S3 object key
            local_path: Local file path to save to
            
        Returns:
            Dict with success status and error message if applicable
        """
        try:
            self.s3_client.download_file(
                self.bucket_name,
                s3_object_key,
                local_path
            )
            return {'success': True}
        except ClientError as e:
            return {'success': False, 'error': f'S3 download failed: {str(e)}'}
        except Exception as e:
            return {'success': False, 'error': f'Download failed: {str(e)}'}
