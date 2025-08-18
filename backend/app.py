from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from supabase import create_client, Client
from config import config
from s3_service import S3Service
from vector_service import VectorService
from document_processor import DocumentProcessor
from background_processor import BackgroundProcessor
import logging
import time
from mistral_service import MistralService
from qdrant_client import models

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

app = Flask(__name__)
app.config.from_object(config['development'])

# Initialize Supabase with service role key for backend operations
supabase: Client = create_client(
    app.config['SUPABASE_URL'],
    app.config['SUPABASE_SERVICE_ROLE_KEY']  # Use service role key to bypass RLS
)

# Initialize Supabase with anon key for user authentication
supabase_auth: Client = create_client(
    app.config['SUPABASE_URL'],
    app.config['SUPABASE_ANON_KEY']  # Use anon key for JWT validation
)

# Initialize services
s3_service = S3Service()
document_processor = DocumentProcessor()

# Temporarily use local Qdrant for development
vector_service = VectorService(
    host="localhost",
    port=6333,
    vector_size=document_processor.get_embedding_dimension()
)

background_processor = BackgroundProcessor(
    supabase_client=supabase,
    s3_service=s3_service,
    vector_service=vector_service,
    document_processor=document_processor
)
mistral_service = MistralService()

# Start background processing
background_processor.start_processing()

# Periodic health check for background processor
def periodic_health_check():
    """Check background processor health every 30 seconds"""
    import threading
    import time
    
    def check_loop():
        while True:
            try:
                time.sleep(30)  # Check every 30 seconds
                if not background_processor.is_healthy():
                    logging.warning("Background processor unhealthy, restarting...")
                    background_processor.restart_processing()
            except Exception as e:
                logging.error(f"Error in health check loop: {e}")
    
    health_check_thread = threading.Thread(target=check_loop, daemon=True)
    health_check_thread.start()
    logging.info("Background processor health monitoring started")

# Start health monitoring
periodic_health_check()

# Initialize CORS
CORS(app)

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Helper function to get current user from Supabase JWT
def get_current_user():
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return None
    
    token = auth_header.split(' ')[1]
    try:
        user = supabase_auth.auth.get_user(token)
        return user.user
    except Exception:
        return None

# Basic Routes
@app.route('/')
def index():
    return jsonify({"message": "Findly API is running!"})

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint with processing status"""
    try:
        # Check background processor health
        processor_healthy = background_processor.is_healthy()
        if not processor_healthy:
            logging.warning("Background processor unhealthy, restarting...")
            background_processor.restart_processing()
        
        # Check Mistral service availability
        mistral_available = mistral_service.is_available()
        
        return jsonify({
            "status": "healthy" if processor_healthy else "degraded",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "background_processor_healthy": processor_healthy,
            "mistral_service_available": mistral_available,
            "qdrant_connected": True,  # Basic check
            "services": {
                "background_processor": "running" if processor_healthy else "restarting",
                "mistral_llm": "available" if mistral_available else "not_configured",
                "vector_database": "connected",
                "s3_storage": "configured"
            }
        })
    except Exception as e:
        logging.error(f"Health check error: {e}")
        return jsonify({
            "status": "error",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }), 500

@app.route('/api/debug/background-processor')
def debug_background_processor():
    """Debug endpoint to check background processor status"""
    try:
        queue_status = background_processor.get_queue_status()
        return jsonify({
            "background_processor_status": queue_status,
            "is_running": background_processor.is_running,
            "queue_length": len(background_processor.processing_queue)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/debug/qdrant')
def debug_qdrant():
    """Debug endpoint to check Qdrant connectivity and collection status"""
    try:
        # Test Qdrant connection
        collections = vector_service.client.get_collections()
        collection_names = [col.name for col in collections.collections]
        
        # Check if our collection exists
        target_collection = "document_chunks"
        collection_exists = target_collection in collection_names
        
        collection_info = None
        if collection_exists:
            try:
                collection_info_raw = vector_service.client.get_collection(target_collection)
                # Convert to serializable format - handle missing attributes gracefully
                collection_info = {}
                
                # Try to get basic info, handle missing attributes
                try:
                    collection_info["name"] = getattr(collection_info_raw, 'name', 'unknown')
                except:
                    collection_info["name"] = 'unknown'
                
                try:
                    collection_info["vectors_count"] = getattr(collection_info_raw, 'vectors_count', 0)
                except:
                    collection_info["vectors_count"] = 0
                
                try:
                    collection_info["points_count"] = getattr(collection_info_raw, 'points_count', 0)
                except:
                    collection_info["points_count"] = 0
                
                # Try to get config info safely
                try:
                    if hasattr(collection_info_raw, 'config') and collection_info_raw.config:
                        if hasattr(collection_info_raw.config, 'params') and collection_info_raw.config.params:
                            if hasattr(collection_info_raw.config.params, 'vectors') and collection_info_raw.config.params.vectors:
                                collection_info["config"] = {
                                    "params": {
                                        "vectors": {
                                            "size": getattr(collection_info_raw.config.params.vectors, 'size', 'unknown'),
                                            "distance": str(getattr(collection_info_raw.config.params.vectors, 'distance', 'unknown'))
                                        }
                                    }
                                }
                            else:
                                collection_info["config"] = {"params": {"vectors": "not_available"}}
                        else:
                            collection_info["config"] = {"params": "not_available"}
                    else:
                        collection_info["config"] = "not_available"
                except Exception as config_error:
                    collection_info["config"] = f"error_reading_config: {str(config_error)}"
                    
            except Exception as e:
                collection_info = {"error": str(e)}
        
        return jsonify({
            "qdrant_connected": True,
            "collections": collection_names,
            "target_collection": target_collection,
            "collection_exists": collection_exists,
            "collection_info": collection_info
        })
    except Exception as e:
        return jsonify({
            "qdrant_connected": False,
            "error": str(e)
        }), 500

@app.route('/api/debug/qdrant/reset', methods=['POST'])
def reset_qdrant_collection():
    """Reset the Qdrant collection (for testing)"""
    try:
        # Clear existing data first
        vector_service.clear_collection()
        
        # Force recreation of the collection
        vector_service._recreate_collection()
        
        return jsonify({
            "message": "Qdrant collection reset and cleared successfully",
            "collection": "document_chunks"
        })
    except Exception as e:
        return jsonify({
            "error": f"Failed to reset collection: {str(e)}"
        }), 500

@app.route('/api/debug/document/<document_id>/chunks', methods=['GET'])
def debug_document_chunks(document_id):
    """Debug endpoint to check chunks in both Qdrant and Supabase for a specific document"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        # Verify document exists and belongs to user
        doc_response = supabase.table('documents').select('*').eq('id', document_id).eq('user_id', user.id).execute()
        
        if not doc_response.data:
            return jsonify({"error": "Document not found"}), 404
        
        document = doc_response.data[0]
        
        # Check chunks in Supabase
        supabase_chunks_response = supabase.table('document_chunks').select(
            'chunk_index', 'chunk_text', 'chunk_length', 'chunk_hash', 'vector_id', 'metadata'
        ).eq('document_id', document_id).execute()
        
        supabase_chunks = supabase_chunks_response.data if supabase_chunks_response.data else []
        
        # Check chunks in Qdrant
        qdrant_chunks = []
        try:
            # Try to get chunks from Qdrant for this document
            qdrant_response = vector_service.client.scroll(
                collection_name=vector_service.collection_name,
                scroll_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=document_id)
                        )
                    ]
                ),
                limit=100,  # Get up to 100 chunks
                with_payload=True
            )
            
            for point in qdrant_response[0]:
                qdrant_chunks.append({
                    "vector_id": point.id,
                    "document_id": point.payload.get("document_id"),
                    "chunk_index": point.payload.get("chunk_index"),
                    "chunk_text": point.payload.get("chunk_text", "")[:100] + "..." if point.payload.get("chunk_text") else "No text",
                    "chunk_hash": point.payload.get("chunk_hash"),
                    "metadata": point.payload.get("metadata", {})
                })
        except Exception as e:
            logging.error(f"Error querying Qdrant: {e}")
            qdrant_chunks = []
        
        return jsonify({
            "document": {
                "id": document['id'],
                "filename": document['original_filename'],
                "status": document.get('status'),
                "chunk_count": document.get('chunk_count'),
                "processed_at": document.get('processed_at')
            },
            "supabase_chunks": {
                "count": len(supabase_chunks),
                "chunks": supabase_chunks[:5] if supabase_chunks else [],  # Show first 5
                "sample_chunk_text": supabase_chunks[0].get('chunk_text', 'No chunks')[:200] if supabase_chunks else "No chunks"
            },
            "qdrant_chunks": {
                "count": len(qdrant_chunks),
                "chunks": qdrant_chunks[:5] if qdrant_chunks else [],  # Show first 5
                "sample_chunk_text": qdrant_chunks[0].get('chunk_text', 'No chunks')[:200] if qdrant_chunks else "No chunks"
            },
            "analysis": {
                "chunks_in_supabase_only": len([c for c in supabase_chunks if not any(qc.get('chunk_index') == c.get('chunk_index') for qc in qdrant_chunks)]),
                "chunks_in_qdrant_only": len([c for c in qdrant_chunks if not any(sc.get('chunk_index') == c.get('chunk_index') for sc in supabase_chunks)]),
                "chunks_in_both": len([c for c in supabase_chunks if any(qc.get('chunk_index') == c.get('chunk_index') for qc in qdrant_chunks)])
            }
        })
        
    except Exception as e:
        logging.error(f"Error in debug endpoint: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/debug/test-fallback-search/<document_id>', methods=['POST'])
def test_fallback_search(document_id):
    """Test endpoint to directly test the fallback search functionality"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    message = data.get('message', 'test')
    
    try:
        # Verify document exists and belongs to user
        doc_response = supabase.table('documents').select('*').eq('id', document_id).eq('user_id', user.id).execute()
        
        if not doc_response.data:
            return jsonify({"error": "Document not found"}), 404
        
        document = doc_response.data[0]
        
        # Test fallback search
        results = fallback_search_supabase(document_id, user.id, message, limit=5)
        
        return jsonify({
            "document": {
                "id": document['id'],
                "filename": document['original_filename'],
                "status": document.get('status')
            },
            "search_query": message,
            "fallback_search_results": {
                "count": len(results),
                "results": results
            }
        })
        
    except Exception as e:
        logging.error(f"Error in test fallback search: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/documents', methods=['GET'])
def get_documents():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        # Query documents from Supabase with RLS
        response = supabase.table('documents').select('*').eq('user_id', user.id).execute()
        documents = response.data
        
        return jsonify([{
            'id': doc['id'],
            'filename': doc['filename'],
            'original_filename': doc['original_filename'],
            'file_type': doc['file_type'],
            'file_size': doc['file_size'],
            'created_at': doc['created_at'],
            'status': doc.get('status', 'uploaded'),
            'processing_error': doc.get('processing_error'),
            'chunk_count': doc.get('chunk_count'),
            'processed_at': doc.get('processed_at')
        } for doc in documents])
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/documents/upload', methods=['POST'])
def upload_document():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    if file:
        filename = secure_filename(file.filename)
        file_type = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else 'unknown'
        
        # Upload to S3
        s3_result = s3_service.upload_file(file, user.id, file.filename)
        
        if not s3_result['success']:
            return jsonify({"error": s3_result['error']}), 500
        
        # Save document metadata to Supabase
        try:
            doc_data = {
                'user_id': user.id,
                'filename': filename,
                'original_filename': file.filename,
                'file_path': s3_result['s3_object_key'],  # Store S3 path in file_path
                's3_object_key': s3_result['s3_object_key'],  # Also store in s3_object_key (required)
                'file_size': request.content_length or 0,
                'file_type': file_type,
                'status': 'uploaded',  # Set status since it has a default
                'created_at': datetime.now(timezone.utc).isoformat()
            }
            
            print("Debug - Document data:", doc_data)
            print("Debug - User ID:", user.id)
            print("Debug - User object:", user)

            try:
                response = supabase.table('documents').insert(doc_data).execute()
                print("Debug - Insert successful:", response.data)
            except Exception as e:
                print("Debug - Insert failed with error:", str(e))
                print("Debug - Error type:", type(e))
                raise
            document_id = response.data[0]['id']
            
            return jsonify({
                "message": "Document uploaded successfully",
                "document_id": document_id,
                "status": "uploaded"
            }), 201
            
        except Exception as e:
            # Clean up S3 file if database insert fails
            s3_service.delete_file(s3_result['s3_object_key'])
            return jsonify({"error": f"Failed to save document: {str(e)}"}), 500

@app.route('/api/documents/<document_id>/download', methods=['GET'])
def download_document(document_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        # Get document from Supabase
        response = supabase.table('documents').select('*').eq('id', document_id).eq('user_id', user.id).execute()
        
        if not response.data:
            return jsonify({"error": "Document not found"}), 404
        
        document = response.data[0]
        
        # Generate presigned URL for S3 download
        presigned_url_result = s3_service.get_file_url(document['file_path'])
        
        if not presigned_url_result['success']:
            return jsonify({"error": presigned_url_result['error']}), 500
        
        return jsonify({
            "download_url": presigned_url_result['url'],
            "filename": document['original_filename'],
            "expires_in": 3600  # 1 hour
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/documents/<document_id>', methods=['DELETE'])
def delete_document(document_id):
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        # Get document from Supabase
        response = supabase.table('documents').select('*').eq('id', document_id).eq('user_id', user.id).execute()
        
        if not response.data:
            return jsonify({"error": "Document not found"}), 404
        
        document = response.data[0]
        
        # Delete from vector database first
        try:
            vector_service.delete_document_chunks(document_id)
        except Exception as e:
            logging.warning(f"Failed to delete from vector DB: {e}")
        
        # Delete from S3
        if document.get('file_path'):
            s3_delete_result = s3_service.delete_file(document['file_path'])
            if not s3_delete_result['success']:
                return jsonify({"error": f"Failed to delete from S3: {s3_delete_result['error']}"}), 500
        
        # Delete from Supabase (this will cascade delete chunks)
        supabase.table('documents').delete().eq('id', document_id).execute()
        
        return jsonify({"message": "Document deleted successfully"})
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/documents/<document_id>/status', methods=['GET'])
def get_document_status(document_id):
    """Get processing status of a document"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        response = supabase.table('documents').select('*').eq('id', document_id).eq('user_id', user.id).execute()
        
        if not response.data:
            return jsonify({"error": "Document not found"}), 404
        
        document = response.data[0]
        
        return jsonify({
            "id": document['id'],
            "status": document['status'],
            "chunk_count": document['chunk_count'],
            "processing_error": document.get('processing_error'),
            "created_at": document['created_at'],
            "processed_at": document['processed_at']
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/documents/<document_id>/process', methods=['POST'])
def process_document(document_id):
    """Start processing a document on-demand"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        logging.info(f"Processing request for document {document_id} by user {user.id}")
        
        # Ensure background processor is running
        if not background_processor.is_healthy():
            logging.warning("Background processor not healthy, restarting...")
            try:
                background_processor.restart_processing()
                time.sleep(1)  # Brief pause for restart
            except Exception as e:
                logging.error(f"Failed to restart background processor: {e}")
                return jsonify({"error": "Background processing service unavailable"}), 503
        
        # Get document from Supabase
        response = supabase.table('documents').select('*').eq('id', document_id).eq('user_id', user.id).execute()
        
        if not response.data:
            logging.error(f"Document {document_id} not found for user {user.id}")
            return jsonify({"error": "Document not found"}), 404
        
        document = response.data[0]
        logging.info(f"Found document: {document['original_filename']} with status: {document.get('status')}")
        
        # Check if document is already processed
        if document.get('status') == 'processed':
            logging.info(f"Document {document_id} is already processed")
            return jsonify({
                "message": "Document already processed",
                "status": "processed"
            }), 200
        
        # Check if document is currently processing
        if document.get('status') == 'processing':
            logging.info(f"Document {document_id} is already being processed")
            return jsonify({
                "message": "Document is already being processed",
                "status": "processing"
            }), 200
        
        # Update status to processing
        logging.info(f"Updating document {document_id} status to processing")
        supabase.table('documents').update({
            'status': 'processing',
            'processing_error': None
        }).eq('id', document_id).execute()
        
        # Add to background processing queue
        logging.info(f"Adding document {document_id} to background processing queue")
        background_processor.add_to_queue(
            document_id=document_id,
            user_id=user.id,
            s3_object_key=document['s3_object_key'],
            file_type=document['file_type']
        )
        
        logging.info(f"Successfully queued document {document_id} for processing")
        return jsonify({
            "message": "Document processing started",
            "status": "processing"
        }), 200
        
    except Exception as e:
        logging.error(f"Error processing document {document_id}: {e}")
        # Update status to failed
        try:
            supabase.table('documents').update({
                'status': 'failed',
                'processing_error': str(e)
            }).eq('id', document_id).execute()
        except:
            pass
        
        return jsonify({"error": f"Failed to start processing: {str(e)}"}), 500

@app.route('/api/search', methods=['POST'])
def search_documents():
    """Search documents using semantic similarity"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    query = data.get('query')
    
    if not query:
        return jsonify({"error": "Query is required"}), 400
    
    try:
        # Generate embedding for query
        query_embedding = document_processor.generate_embeddings([{"text": query}])[0]
        
        # Search in vector database
        search_results = vector_service.search_similar(
            query_embedding=query_embedding,
            limit=5,
            user_id=user.id
        )
        
        # Format results
        formatted_results = []
        for result in search_results:
            formatted_results.append({
                "score": result["score"],
                "chunk_text": result["chunk_text"],
                "document_id": result["document_id"],
                "chunk_index": result["chunk_index"],
                "metadata": result["metadata"]
            })
        
        return jsonify({
            "query": query,
            "results": formatted_results,
            "total_results": len(formatted_results)
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/chat', methods=['POST'])
def chat_with_documents():
    """Chat with documents using RAG (Retrieval Augmented Generation)"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    message = data.get('message')
    session_id = data.get('session_id')
    
    if not message:
        return jsonify({"error": "Message is required"}), 400
    
    try:
        # Generate embedding for user message
        query_embedding = document_processor.generate_embeddings([{"text": message}])[0]
        
        # Search for relevant chunks
        search_results = vector_service.search_similar(
            query_embedding=query_embedding,
            limit=3,
            user_id=user.id
        )
        
        # For now, return the search results as a simple response
        # In production, you'd integrate with an LLM service here
        if search_results:
            # Create a simple response based on search results
            response_text = f"Based on your documents, I found {len(search_results)} relevant sections:\n\n"
            
            citations = []
            for i, result in enumerate(search_results):
                response_text += f"{i+1}. {result['chunk_text'][:200]}...\n"
                citations.append({
                    "doc_id": result["document_id"],
                    "chunk_index": result["chunk_index"],
                    "chunk_hash": result["chunk_hash"]
                })
            
            # Store chat message if session provided
            if session_id:
                try:
                    # Store user message
                    supabase.table('chat_messages').insert({
                        'session_id': session_id,
                        'message_type': 'user',
                        'content': message
                    }).execute()
                    
                    # Store assistant response
                    supabase.table('chat_messages').insert({
                        'session_id': session_id,
                        'message_type': 'assistant',
                        'content': response_text,
                        'citations': citations
                    }).execute()
                except Exception as e:
                    logging.warning(f"Failed to store chat messages: {e}")
            
            return jsonify({
                "response": response_text,
                "citations": citations,
                "search_results": len(search_results)
            })
        else:
            return jsonify({
                "response": "I couldn't find any relevant information in your documents for that question.",
                "citations": [],
                "search_results": 0
            })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/chat/sessions', methods=['GET'])
def get_chat_sessions():
    """Get user's chat sessions"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        response = supabase.table('chat_sessions').select('*').eq('user_id', user.id).execute()
        sessions = response.data
        
        return jsonify([{
            'id': session['id'],
            'title': session['title'],
            'created_at': session['created_at']
        } for session in sessions])
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/chat/sessions', methods=['POST'])
def create_chat_session():
    """Create a new chat session"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    title = data.get('title', 'New Chat')
    
    try:
        response = supabase.table('chat_sessions').insert({
            'user_id': user.id,
            'title': title
        }).execute()
        
        return jsonify({
            "message": "Chat session created",
            "session_id": response.data[0]['id']
        }), 201
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/chat/sessions/<session_id>/messages', methods=['GET'])
def get_chat_messages(session_id):
    """Get messages from a chat session"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        # Verify user owns this session
        session_response = supabase.table('chat_sessions').select('user_id').eq('id', session_id).execute()
        
        if not session_response.data or session_response.data[0]['user_id'] != user.id:
            return jsonify({"error": "Session not found"}), 404
        
        # Get messages
        response = supabase.table('chat_messages').select('*').eq('session_id', session_id).execute()
        messages = response.data
        
        return jsonify([{
            'id': msg['id'],
            'message_type': msg['message_type'],
            'content': msg['content'],
            'citations': msg.get('citations'),
            'timestamp': msg['timestamp']
        } for msg in messages])
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def fallback_search_supabase(document_id: str, user_id: str, message: str, limit: int = 3):
    """
    Fallback search function that queries Supabase directly when Qdrant fails.
    This performs a simple text-based search on chunk_text.
    """
    try:
        logging.info(f"Attempting fallback search in Supabase for document {document_id}")
        logging.info(f"Search query: '{message}'")
        logging.info(f"User ID: {user_id}")
        
        # Simple text search in chunk_text using ILIKE (case-insensitive)
        # This is a basic fallback - could be enhanced with more sophisticated text search
        search_query = f"%{message}%"
        
        logging.info(f"Executing Supabase query with search pattern: {search_query}")
        
        # First, test if we can access the table at all
        try:
            test_response = supabase.table('document_chunks').select('count').eq('document_id', document_id).execute()
            logging.info(f"Test query successful, found {len(test_response.data) if test_response.data else 0} total chunks for document")
        except Exception as test_error:
            logging.error(f"Test query failed: {test_error}")
            raise
        
        chunks_response = supabase.table('document_chunks').select(
            'chunk_index', 'chunk_text', 'chunk_length', 'chunk_hash', 'metadata'
        ).eq('document_id', document_id).ilike('chunk_text', search_query).limit(limit).execute()
        
        logging.info(f"Supabase response received: {chunks_response}")
        logging.info(f"Response data: {chunks_response.data if chunks_response.data else 'None'}")
        
        if chunks_response.data:
            logging.info(f"Fallback search found {len(chunks_response.data)} chunks in Supabase")
            
            # Format results to match vector search output
            results = []
            for chunk in chunks_response.data:
                logging.info(f"Processing chunk: {chunk}")
                results.append({
                    "vector_id": chunk.get("vector_id", "supabase_fallback"),
                    "score": 0.5,  # Default score for fallback results
                    "document_id": document_id,
                    "chunk_index": chunk["chunk_index"],
                    "chunk_text": chunk["chunk_text"],
                    "chunk_hash": chunk["chunk_hash"],
                    "metadata": chunk.get("metadata", {}),
                    "source": "supabase_fallback"
                })
            
            logging.info(f"Returning {len(results)} formatted results")
            return results
        else:
            logging.info("Fallback search in Supabase also returned no results")
            return []
            
    except Exception as e:
        logging.error(f"Error in fallback search: {e}")
        logging.error(f"Error type: {type(e)}")
        logging.error(f"Error details: {str(e)}")
        import traceback
        logging.error(f"Full traceback: {traceback.format_exc()}")
        return []

@app.route('/api/chat/document/<document_id>', methods=['POST'])
def chat_with_document(document_id):
    """Chat with a specific document using RAG"""
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    message = data.get('message')
    
    if not message:
        return jsonify({"error": "Message is required"}), 400
    
    try:
        # Verify document exists and belongs to user
        doc_response = supabase.table('documents').select('*').eq('id', document_id).eq('user_id', user.id).execute()
        
        if not doc_response.data:
            return jsonify({"error": "Document not found"}), 404
        
        document = doc_response.data[0]
        
        # Check if document is processed
        if document.get('status') != 'processed':
            return jsonify({"error": "Document is not yet processed. Please wait for processing to complete."}), 400
        
        # Generate embedding for user message
        query_embedding = document_processor.generate_embeddings([{"text": message}])[0]
        
        # Search for relevant chunks in this specific document
        search_results = vector_service.search_similar(
            query_embedding=query_embedding,
            limit=3,
            user_id=user.id,
            document_ids=[document_id]  # Fix: use document_ids parameter
        )
        
        logging.info(f"Search results for document {document_id}: {len(search_results) if search_results else 0} chunks found")
        if search_results:
            logging.info(f"First chunk preview: {search_results[0].get('chunk_text', '')[:100] if search_results[0].get('chunk_text') else 'No text'}")
        
        # If Qdrant search failed, try fallback search in Supabase
        if not search_results:
            logging.info(f"Qdrant search returned no results, attempting fallback search in Supabase")
            try:
                fallback_results = fallback_search_supabase(document_id, user.id, message, limit=3)
                logging.info(f"Fallback search completed, got {len(fallback_results) if fallback_results else 0} results")
                if fallback_results:
                    logging.info(f"Fallback search successful: found {len(fallback_results)} chunks in Supabase")
                    search_results = fallback_results
                else:
                    logging.info("Fallback search returned no results")
            except Exception as fallback_error:
                logging.error(f"Error in fallback search: {fallback_error}")
                logging.error(f"Fallback error type: {type(fallback_error)}")
                import traceback
                logging.error(f"Fallback error traceback: {traceback.format_exc()}")
                search_results = []
        
        if search_results:
            try:
                # Use Mistral LLM for intelligent response
                if mistral_service.is_available():
                    logging.info(f"Using Mistral LLM for chat response with {len(search_results)} chunks")
                    
                    # Debug: Log what we're sending to the LLM
                    for i, chunk in enumerate(search_results):
                        logging.info(f"Chunk {i}: index={chunk.get('chunk_index')}, text_length={len(chunk.get('chunk_text', '')) if chunk.get('chunk_text') else 0}")
                        logging.info(f"Chunk {i} preview: {chunk.get('chunk_text', '')[:100] if chunk.get('chunk_text') else 'No text'}")
                    
                    # Test Mistral service configuration
                    try:
                        logging.info(f"Mistral service config: API key exists={bool(mistral_service.api_key)}, API URL={mistral_service.api_url}, Model={mistral_service.model}")
                    except Exception as config_error:
                        logging.error(f"Error checking Mistral config: {config_error}")
                    
                    llm_response = mistral_service.generate_response(
                        question=message,
                        context_chunks=search_results
                    )
                    
                    logging.info(f"LLM response received: {llm_response}")
                    
                    return jsonify({
                        "response": llm_response["response"],
                        "citations": llm_response["citations"],
                        "document_id": document_id,
                        "document_name": document.get("original_filename", "unknown"),
                        "model_used": llm_response.get("model_used", "unknown")
                    })
                else:
                    # Fallback to raw chunks if Mistral not available
                    logging.warning("Mistral service not available, falling back to raw chunks")
                    raise Exception("Mistral service not configured")
                    
            except Exception as e:
                logging.error(f"LLM error: {e}")
                logging.error(f"LLM error type: {type(e)}")
                logging.error(f"LLM error details: {str(e)}")
                import traceback
                logging.error(f"LLM error traceback: {traceback.format_exc()}")
                
                # Debug: Log what we actually have in search_results
                logging.info(f"Search results structure: {search_results}")
                for i, result in enumerate(search_results):
                    logging.info(f"Result {i}: {result}")
                    logging.info(f"Chunk text type: {type(result.get('chunk_text'))}")
                    logging.info(f"Chunk text value: {repr(result.get('chunk_text'))}")
                    logging.info(f"Chunk text length: {len(result.get('chunk_text', '')) if result.get('chunk_text') else 'None'}")
                
                # Fallback to raw chunks if LLM fails
                response_text = f"I found {len(search_results)} relevant sections in your document:\n\n"
                
                citations = []
                for i, result in enumerate(search_results):
                    chunk_text = result.get('chunk_text', '')
                    if chunk_text and chunk_text is not None:  # Check for None explicitly
                        display_text = chunk_text[:300] + "..." if len(chunk_text) > 300 else chunk_text
                        response_text += f"{i+1}. {display_text}\n\n"
                    else:
                        response_text += f"{i+1}. [Content not available - chunk_text is {chunk_text}]\n\n"
                    
                    citations.append({
                        "document_id": document_id,
                        "chunk_index": result["chunk_index"],
                        "score": result["score"]
                    })
                
                response_text += "You can ask me to elaborate on any of these sections or ask other questions about your document."
                
                return jsonify({
                    "response": response_text,
                    "citations": citations,
                    "document_id": document_id,
                    "document_name": document['original_filename'],
                    "model_used": "fallback_raw_chunks"
                })
        else:
            # No search results found
            response_text = "I couldn't find any relevant information in this document for your question. Try rephrasing your question or asking about a different topic that might be covered in the document."
            citations = []
            
            return jsonify({
                "response": response_text,
                "citations": citations,
                "document_id": document_id,
                "document_name": document['original_filename']
            })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Graceful shutdown
@app.teardown_appcontext
def shutdown_services(exception=None):
    """Cleanup services on shutdown"""
    background_processor.stop_processing()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
