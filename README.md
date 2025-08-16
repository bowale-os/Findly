# Findly - AI-Powered Document Search & Q&A

Findly is an intelligent document search and Q&A platform that allows users to upload documents, ask questions, and get AI-generated answers with source citations.

## Features

- 📄 **Document Upload**: Support for PDF, TXT, and other text formats
- 🔍 **Semantic Search**: AI-powered document search using embeddings
- 💬 **Q&A Interface**: Chat with your documents and get cited answers
- 🔗 **Source Citations**: Jump to source documents with highlighted snippets
- 👤 **User Authentication**: Secure, private document storage per user
- 📱 **Responsive UI**: Works on desktop and mobile devices

## Tech Stack

- **Backend**: Flask, SQLAlchemy, Qdrant Vector DB
- **Frontend**: React, TypeScript, Tailwind CSS
- **AI**: OpenAI API, SentenceTransformers
- **Database**: SQLite (dev) / PostgreSQL (prod)
- **Authentication**: Flask-Login with OAuth

## Quick Start

### Prerequisites
- Python 3.8+
- Node.js 16+
- Git

### Backend Setup
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### Environment Variables
Create `.env` file in backend directory:
```env
OPENAI_API_KEY=your_openai_api_key
SECRET_KEY=your_secret_key
QDRANT_HOST=localhost
QDRANT_PORT=6333
```

## Project Structure
```
Findly/
├── backend/           # Flask backend
├── frontend/          # React frontend
├── docs/             # Documentation
└── docker/           # Docker configuration
```

## License
MIT License - see LICENSE file for details
