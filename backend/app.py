from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
from datetime import datetime
from dotenv import load_dotenv
from supabase import create_client, Client
from config import config

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.config.from_object(config['development'])

# Initialize Supabase
supabase: Client = create_client(
    app.config['SUPABASE_URL'],
    app.config['SUPABASE_ANON_KEY']
)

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
        user = supabase.auth.get_user(token)
        return user.user
    except Exception:
        return None

# Basic Routes
@app.route('/')
def index():
    return jsonify({"message": "Findly API is running!"})

@app.route('/api/health')
def health_check():
    return jsonify({"status": "healthy", "timestamp": datetime.utcnow().isoformat()})

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.get_json()
    
    try:
        response = supabase.auth.sign_up({
            "email": data['email'],
            "password": data['password'],
            "options": {
                "data": {
                    "username": data['username']
                }
            }
        })
        
        if response.user:
            return jsonify({"message": "User created successfully"}), 201
        else:
            return jsonify({"error": "Registration failed"}), 400
            
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json()
    
    try:
        response = supabase.auth.sign_in_with_password({
            "email": data['email'],
            "password": data['password']
        })
        
        if response.user:
            return jsonify({
                "message": "Login successful",
                "access_token": response.session.access_token,
                "user": {
                    "id": response.user.id,
                    "email": response.user.email,
                    "username": response.user.user_metadata.get('username')
                }
            })
        else:
            return jsonify({"error": "Login failed"}), 401
            
    except Exception as e:
        return jsonify({"error": str(e)}), 401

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
            'filename': doc['original_filename'],
            'file_type': doc['file_type'],
            'file_size': doc['file_size'],
            'uploaded_at': doc['uploaded_at']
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
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{user.id}_{filename}")
        file.save(file_path)
        
        # Save document metadata to Supabase
        try:
            doc_data = {
                'user_id': user.id,
                'filename': filename,
                'original_filename': file.filename,
                'file_path': file_path,
                'file_size': os.path.getsize(file_path),
                'file_type': file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else 'unknown',
                'uploaded_at': datetime.utcnow().isoformat()
            }
            
            response = supabase.table('documents').insert(doc_data).execute()
            
            return jsonify({
                "message": "Document uploaded successfully",
                "document_id": response.data[0]['id']
            }), 201
            
        except Exception as e:
            # Clean up file if database insert fails
            os.remove(file_path)
            return jsonify({"error": f"Failed to save document: {str(e)}"}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
