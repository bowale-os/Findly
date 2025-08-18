# Findly Backend - Document Processing API

A world-class, scalable document processing API built with Flask, featuring semantic search, RAG (Retrieval Augmented Generation), and clean architecture principles.

## 🏗️ Architecture Overview

### Clean Separation of Concerns
- **Supabase**: Lightweight metadata storage, authentication, and user management
- **AWS S3**: Raw document storage and retrieval
- **Qdrant**: Vector database for embeddings and semantic search
- **Flask API**: RESTful endpoints with background processing

### Data Flow
1. **Upload**: Document → S3 → Supabase metadata → Background processing queue
2. **Processing**: Download → Extract text → Chunk → Generate embeddings → Store in Qdrant
3. **Search**: Query → Embedding → Vector similarity search → Return relevant chunks
4. **Chat**: User message → RAG pipeline → LLM response with citations

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Docker and Docker Compose
- AWS S3 bucket
- Supabase project

### 1. Start Vector Database
```bash
docker-compose up -d qdrant
```

### 2. Install Dependencies
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Environment Setup
```bash
cp env.example .env
# Edit .env with your credentials
```

### 4. Run the API
```bash
python app.py
```

The API will be available at `http://localhost:5000`

## 🔧 Configuration

### Environment Variables
- **Supabase**: Database connection and authentication
- **AWS S3**: File storage credentials
- **Qdrant**: Vector database connection
- **AI Models**: Embedding model configuration

### Supported File Types
- **Text**: TXT, MD
- **Documents**: PDF, DOC, DOCX
- **Images**: PNG, JPG, JPEG, TIFF, BMP (with OCR)

## 📁 Project Structure

```
backend/
├── app.py                 # Main Flask application
├── config.py             # Configuration management
├── s3_service.py         # AWS S3 operations
├── vector_service.py     # Qdrant vector database operations
├── document_processor.py # Document text extraction and chunking
├── background_processor.py # Async document processing
├── requirements.txt      # Python dependencies
├── docker-compose.yml    # Qdrant database
└── supabase_schema.sql  # Database schema
```

## 🔌 API Endpoints

### Authentication
- `POST /api/auth/register` - User registration
- `POST /api/auth/login` - User login

### Documents
- `GET /api/documents` - List user documents
- `POST /api/documents/upload` - Upload document
- `GET /api/documents/{id}/download` - Download document
- `GET /api/documents/{id}/status` - Get processing status
- `DELETE /api/documents/{id}` - Delete document

### Search & Chat
- `POST /api/search` - Semantic document search
- `POST /api/chat` - Chat with documents (RAG)
- `GET /api/chat/sessions` - List chat sessions
- `POST /api/chat/sessions` - Create chat session
- `GET /api/chat/sessions/{id}/messages` - Get chat messages

### System
- `GET /api/health` - Health check with processing status

## 🧠 Document Processing Pipeline

### 1. Upload Phase
```
File Upload → S3 Storage → Supabase Metadata → Processing Queue
```

### 2. Processing Phase
```
Download from S3 → Text Extraction → Chunking → Embedding Generation → Vector Storage
```

### 3. Search Phase
```
Query → Embedding → Vector Similarity → Relevant Chunks → Response
```

## 🔍 Features

### Smart Chunking
- Configurable chunk size and overlap
- Sentence boundary-aware splitting
- Metadata preservation

### Vector Search
- Cosine similarity search
- User isolation
- Configurable result limits

### Background Processing
- Asynchronous document processing
- Queue management
- Error handling and retry logic

### Security
- Row Level Security (RLS) in Supabase
- JWT authentication
- User data isolation

## 🚀 Production Deployment

### Scaling Considerations
- **Vector Database**: Use managed Qdrant Cloud or self-hosted cluster
- **Job Queue**: Replace threading with Redis + Celery for distributed processing
- **Load Balancing**: Use Nginx or AWS ALB
- **Monitoring**: Add Prometheus + Grafana for metrics

### Security Hardening
- Use production-grade secrets management
- Enable HTTPS/TLS
- Implement rate limiting
- Add request validation

## 🧪 Testing

### Run Tests
```bash
pytest tests/
```

### Test Coverage
```bash
pytest --cov=app tests/
```

## 📊 Monitoring & Health

### Health Check
The `/api/health` endpoint provides:
- API status
- Background processing queue status
- Database connectivity
- Vector database status

### Background Processing Status
Monitor document processing with:
- Queue length
- Processing status
- Error tracking

## 🔮 Future Enhancements

### Planned Features
- **Advanced LLM Integration**: OpenAI, Anthropic, or local models
- **Document Versioning**: Track document changes over time
- **Collaborative Features**: Shared documents and team workspaces
- **Advanced Search**: Filters, date ranges, document types
- **Export Options**: PDF reports, CSV exports
- **Webhook Support**: Real-time notifications

### Technical Improvements
- **Redis Job Queue**: Replace threading with distributed processing
- **Caching Layer**: Redis for frequently accessed data
- **CDN Integration**: Fast document delivery
- **Multi-region**: Geographic distribution for global users

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Follow the coding standards (Black + Flake8)
4. Add tests for new functionality
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For issues and questions:
1. Check the documentation
2. Search existing issues
3. Create a new issue with detailed information

---

**Built with ❤️ using modern Python practices and clean architecture principles.**
