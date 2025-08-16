# Findly MVP Setup Guide

## Prerequisites

- Python 3.8+
- Node.js 16+
- Git
- Supabase account (free tier available)

## 1. Supabase Setup

### Create a new Supabase project:
1. Go to [supabase.com](https://supabase.com) and sign up/login
2. Click "New Project"
3. Choose your organization and enter project details
4. Wait for the project to be created (usually 2-3 minutes)

### Get your credentials:
1. Go to Project Settings → API
2. Copy your Project URL and anon public key
3. Go to Project Settings → Database
4. Copy your database password (you'll need this for the schema)

### Set up the database:
1. Go to SQL Editor in your Supabase dashboard
2. Copy the contents of `backend/supabase_schema.sql`
3. Paste and run the SQL to create all tables and policies

## 2. Backend Setup

### Install Python dependencies:
```bash
cd backend
python -m venv venv

# On Windows (Git Bash):
source venv/Scripts/activate

# On Windows (Command Prompt):
venv\Scripts\activate

# On macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### Configure environment variables:
1. Copy `backend/env.example` to `backend/.env`
2. Fill in your Supabase credentials:
```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key-here
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here
SECRET_KEY=your-secret-key-here
```

### Start the backend:
```bash
python app.py
```

The backend will run on `http://localhost:5000`

## 3. Frontend Setup

### Install Node.js dependencies:
```bash
cd frontend
npm install
```

### Configure environment variables:
1. Copy `frontend/env.example` to `frontend/.env`
2. Fill in your Supabase credentials:
```env
REACT_APP_SUPABASE_URL=https://your-project.supabase.co
REACT_APP_SUPABASE_ANON_KEY=your-anon-key-here
```

### Start the frontend:
```bash
npm start
```

The frontend will run on `http://localhost:3000`

## 4. Qdrant Vector Database (Optional for MVP)

### Install Qdrant:
```bash
# Using Docker (recommended)
docker run -p 6333:6333 qdrant/qdrant

# Or download from https://qdrant.tech/documentation/quick_start/
```

### Configure Qdrant in your `.env`:
```env
QDRANT_HOST=localhost
QDRANT_PORT=6333
```

## 5. Mistral AI Setup

1. Go to [mistral.ai](https://mistral.ai) and create an account
2. Get your API key from the dashboard
3. Add to your `.env`:
```env
MISTRAL_API_KEY=your-mistral-api-key-here
```

## 6. Test the Setup

1. Open `http://localhost:3000` in your browser
2. Create a new account
3. Try uploading a document
4. Test the search functionality

## Project Structure

```
Findly/
├── backend/                 # Flask backend
│   ├── app.py              # Main Flask application
│   ├── config.py           # Configuration settings
│   ├── requirements.txt    # Python dependencies
│   ├── supabase_schema.sql # Database schema
│   └── uploads/            # Document storage
├── frontend/               # React frontend
│   ├── src/
│   │   ├── components/     # Reusable components
│   │   ├── contexts/       # React contexts
│   │   ├── pages/          # Page components
│   │   └── App.tsx         # Main app component
│   ├── package.json        # Node.js dependencies
│   └── tailwind.config.js  # Tailwind CSS config
└── README.md               # Project overview
```

## Next Steps

1. **Document Processing**: Implement PDF parsing and text chunking
2. **Embeddings**: Add sentence transformers for document embeddings
3. **Vector Search**: Connect Qdrant for semantic search
4. **Chat Interface**: Build the Q&A chat system
5. **Document Viewer**: Add document preview with citations

## Troubleshooting

### Common Issues:

1. **Supabase connection errors**: Check your URL and API keys
2. **CORS errors**: Ensure backend is running and CORS is configured
3. **Database errors**: Verify the schema was created correctly
4. **Port conflicts**: Change ports in app.py or package.json if needed

### Getting Help:

- Check Supabase logs in the dashboard
- Review browser console for frontend errors
- Check Flask logs for backend errors
- Ensure all environment variables are set correctly

## Deployment

### Backend (Render/Heroku):
1. Push to GitHub
2. Connect to Render/Heroku
3. Set environment variables
4. Deploy

### Frontend (Vercel/Netlify):
1. Push to GitHub
2. Connect to Vercel/Netlify
3. Set environment variables
4. Deploy

### Database:
- Supabase handles PostgreSQL hosting
- Qdrant can be hosted on cloud platforms
- Consider managed services for production
