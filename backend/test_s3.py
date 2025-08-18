#!/usr/bin/env python3
"""
AWS S3 Connection Test Script for Findly
Tests S3 connectivity, permissions, and basic operations
"""

import boto3
import os
import sys
from botocore.exceptions import ClientError, NoCredentialsError
from dotenv import load_dotenv
import time

# Load environment variables
load_dotenv()

def test_s3_connection():
    """Test basic S3 connection and permissions"""
    
    print("🔍 Testing AWS S3 Connection for Findly...")
    print("=" * 50)
    
    # Get credentials from environment
    access_key = os.getenv('AWS_ACCESS_KEY_ID')
    secret_key = os.getenv('AWS_SECRET_ACCESS_KEY')
    region = os.getenv('AWS_REGION', 'us-east-1')
    bucket_name = os.getenv('S3_BUCKET_NAME')
    
    # Check if credentials are set
    if not access_key or not secret_key:
        print("❌ AWS credentials not found in .env file")
        print("Please set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY")
        return False
    
    if not bucket_name:
        print("❌ S3_BUCKET_NAME not found in .env file")
        print("Please set S3_BUCKET_NAME")
        return False
    
    print(f"📍 Region: {region}")
    print(f"🪣 Bucket: {bucket_name}")
    print(f"🔑 Access Key: {access_key[:10]}...")
    print()
    
    try:
        # Create S3 client
        print("🔌 Creating S3 client...")
        s3_client = boto3.client(
            's3',
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region
        )
        print("✅ S3 client created successfully")
        
        # Test 1: List buckets (basic connectivity)
        print("\n📋 Test 1: Listing buckets...")
        response = s3_client.list_buckets()
        buckets = [bucket['Name'] for bucket in response['Buckets']]
        print(f"✅ Found {len(buckets)} buckets: {', '.join(buckets)}")
        
        # Test 2: Check if target bucket exists
        print(f"\n🔍 Test 2: Checking if bucket '{bucket_name}' exists...")
        try:
            s3_client.head_bucket(Bucket=bucket_name)
            print(f"✅ Bucket '{bucket_name}' exists and is accessible")
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == '404':
                print(f"❌ Bucket '{bucket_name}' does not exist")
                print("Please create the bucket first in AWS Console")
                return False
            elif error_code == '403':
                print(f"❌ Access denied to bucket '{bucket_name}'")
                print("Check your IAM permissions")
                return False
            else:
                print(f"❌ Error accessing bucket: {error_code}")
                return False
        
        # Test 3: List objects in bucket
        print(f"\n📁 Test 3: Listing objects in bucket...")
        try:
            response = s3_client.list_objects_v2(Bucket=bucket_name, MaxKeys=5)
            if 'Contents' in response:
                objects = [obj['Key'] for obj in response['Contents']]
                print(f"✅ Found {len(objects)} objects: {', '.join(objects)}")
            else:
                print("✅ Bucket is empty (no objects found)")
        except ClientError as e:
            print(f"❌ Error listing objects: {e}")
            return False
        
        # Test 4: Upload test file
        print(f"\n📤 Test 4: Uploading test file...")
        test_key = f"test/findly-test-{int(time.time())}.txt"
        test_content = f"Findly S3 Test - {time.strftime('%Y-%m-%d %H:%M:%S')}\nThis is a test file to verify S3 connectivity."
        
        try:
            s3_client.put_object(
                Bucket=bucket_name,
                Key=test_key,
                Body=test_content.encode('utf-8'),
                ContentType='text/plain',
                Metadata={
                    'test': 'true',
                    'app': 'findly',
                    'timestamp': str(int(time.time()))
                }
            )
            print(f"✅ Test file uploaded successfully: {test_key}")
        except ClientError as e:
            print(f"❌ Error uploading test file: {e}")
            return False
        
        # Test 5: Download and verify test file
        print(f"\n📥 Test 5: Downloading and verifying test file...")
        try:
            response = s3_client.get_object(Bucket=bucket_name, Key=test_key)
            downloaded_content = response['Body'].read().decode('utf-8')
            
            if downloaded_content == test_content:
                print("✅ Test file downloaded and content matches")
            else:
                print("❌ Downloaded content doesn't match uploaded content")
                return False
                
        except ClientError as e:
            print(f"❌ Error downloading test file: {e}")
            return False
        
        # Test 6: Generate presigned URL
        print(f"\n🔗 Test 6: Generating presigned URL...")
        try:
            presigned_url = s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': bucket_name, 'Key': test_key},
                ExpiresIn=3600
            )
            print(f"✅ Presigned URL generated: {presigned_url[:50]}...")
        except ClientError as e:
            print(f"❌ Error generating presigned URL: {e}")
            return False
        
        # Test 7: Clean up test file
        print(f"\n🧹 Test 7: Cleaning up test file...")
        try:
            s3_client.delete_object(Bucket=bucket_name, Key=test_key)
            print("✅ Test file deleted successfully")
        except ClientError as e:
            print(f"❌ Error deleting test file: {e}")
            return False
        
        # Test 8: Test folder structure (for Findly)
        print(f"\n📂 Test 8: Testing folder structure for Findly...")
        test_user_id = "test-user-123"
        test_folder_key = f"{test_user_id}/test-folder/"
        
        try:
            # Create a folder marker (S3 doesn't have real folders)
            s3_client.put_object(
                Bucket=bucket_name,
                Key=test_folder_key,
                Body="",
                ContentType="application/x-directory"
            )
            print(f"✅ Test folder created: {test_folder_key}")
            
            # Clean up folder
            s3_client.delete_object(Bucket=bucket_name, Key=test_folder_key)
            print("✅ Test folder cleaned up")
            
        except ClientError as e:
            print(f"❌ Error testing folder structure: {e}")
            return False
        
        print("\n" + "=" * 50)
        print("🎉 ALL TESTS PASSED! Your S3 setup is working correctly.")
        print("=" * 50)
        print("\n✅ S3 connection successful")
        print("✅ Bucket access verified")
        print("✅ Upload/Download working")
        print("✅ Presigned URLs working")
        print("✅ Folder structure supported")
        print("✅ Permissions correctly configured")
        
        return True
        
    except NoCredentialsError:
        print("❌ AWS credentials not found")
        print("Please check your .env file and AWS credentials")
        return False
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_message = e.response['Error']['Message']
        print(f"❌ AWS Client Error: {error_code}")
        print(f"Message: {error_message}")
        
        if error_code == 'InvalidAccessKeyId':
            print("💡 Check your AWS_ACCESS_KEY_ID")
        elif error_code == 'SignatureDoesNotMatch':
            print("💡 Check your AWS_SECRET_ACCESS_KEY")
        elif error_code == 'NoSuchBucket':
            print("💡 Check your S3_BUCKET_NAME")
        elif error_code == 'AccessDenied':
            print("💡 Check your IAM user permissions")
        
        return False
        
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def show_environment_info():
    """Show current environment configuration"""
    print("🔧 Environment Configuration:")
    print("=" * 30)
    
    env_vars = [
        'AWS_ACCESS_KEY_ID',
        'AWS_SECRET_ACCESS_KEY', 
        'AWS_REGION',
        'S3_BUCKET_NAME'
    ]
    
    for var in env_vars:
        value = os.getenv(var)
        if value:
            if 'SECRET' in var or 'KEY' in var:
                display_value = f"{value[:10]}..." if len(value) > 10 else "***"
            else:
                display_value = value
            print(f"✅ {var}: {display_value}")
        else:
            print(f"❌ {var}: Not set")
    
    print()

def show_troubleshooting_tips():
    """Show common troubleshooting tips"""
    print("🔧 Troubleshooting Tips:")
    print("=" * 30)
    print("1. Check your .env file exists and has correct values")
    print("2. Verify AWS credentials are correct")
    print("3. Ensure S3 bucket exists in the specified region")
    print("4. Check IAM user has S3 permissions")
    print("5. Verify bucket name spelling")
    print("6. Check if bucket is in a different region")
    print("7. Ensure AWS account is active and not suspended")
    print()

if __name__ == "__main__":
    print("🚀 Findly S3 Connection Test")
    print("=" * 40)
    
    # Show environment info
    show_environment_info()
    
    # Run tests
    success = test_s3_connection()
    
    if not success:
        print("\n❌ Tests failed. Here are some troubleshooting tips:")
        show_troubleshooting_tips()
        sys.exit(1)
    else:
        print("\n🎯 Next steps:")
        print("1. Start Qdrant: docker-compose up -d qdrant")
        print("2. Run your app: python app.py")
        print("3. Test file upload via API")
        print("\n🚀 Your Findly backend is ready to go!")
