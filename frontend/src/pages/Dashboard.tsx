import React, { useState, useEffect } from 'react';
import { supabase } from '../lib/supabase';

interface Chat {
  id: string;
  title: string;
  lastMessage: string;
  timestamp: string;
  documentCount: number;
}

interface ChatMessage {
  id: string;
  message_type: 'user' | 'assistant';
  content: string;
  citations?: Array<{
    document_id?: string;
    doc_id?: string;
    chunk_index: number;
    score?: number;
    chunk_hash?: string;
  }>;
  timestamp: string;
}

interface Document {
  id: string;
  filename: string;
  original_filename: string;
  file_type: string;
  file_size: number;
  created_at: string;
  s3_url?: string;
  status?: 'uploaded' | 'processing' | 'processed' | 'failed';
  processing_error?: string;
  chunk_count?: number;
  processed_at?: string;
}

const Dashboard: React.FC = () => {
  const [activeChat, setActiveChat] = useState<string | null>(null);
  const [message, setMessage] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [authError, setAuthError] = useState<string | null>(null);
  const [editingDocId, setEditingDocId] = useState<string | null>(null);
  const [editingFilename, setEditingFilename] = useState('');
  const [optionsOpenDocId, setOptionsOpenDocId] = useState<string | null>(null);
  
  // Chat state
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [isSendingMessage, setIsSendingMessage] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);

  // Mock data for chats - replace with real data later
  const chats: Chat[] = [
    {
      id: '1',
      title: 'Research Q&A',
      lastMessage: 'What are the main findings in the research paper?',
      timestamp: '2 hours ago',
      documentCount: 3
    },
    {
      id: '2',
      title: 'Legal Documents',
      lastMessage: 'Summarize the key points from the contract',
      timestamp: '1 day ago',
      documentCount: 2
    },
    {
      id: '3',
      title: 'Project Notes',
      lastMessage: 'What are the next steps mentioned in the notes?',
      timestamp: '3 days ago',
      documentCount: 5
    }
  ];

  // Check authentication and fetch documents
  useEffect(() => {
    checkAuthAndFetchDocuments();
  }, []);

  // Close options menu when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Element;
      if (optionsOpenDocId && !target.closest('.options-menu')) {
        setOptionsOpenDocId(null);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [optionsOpenDocId]);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (chatMessages.length > 0) {
      const chatContainer = document.querySelector('.overflow-y-auto');
      if (chatContainer) {
        chatContainer.scrollTop = chatContainer.scrollHeight;
      }
    }
  }, [chatMessages]);

  const checkAuthAndFetchDocuments = async () => {
    try {
      // Check if user is authenticated
      const { data: { user }, error } = await supabase.auth.getUser();
      
      if (error || !user) {
        console.error('User not authenticated:', error);
        setAuthError('Please sign in to access the dashboard');
        setIsLoading(false);
        return;
      }

      console.log('User authenticated:', user.email);
      await fetchDocuments();
    } catch (error) {
      console.error('Error checking authentication:', error);
      setIsLoading(false);
    }
  };

  const fetchDocuments = async () => {
    try {
      // Get the current session token from Supabase
      const { data: { session }, error } = await supabase.auth.getSession();
      
      if (error || !session) {
        console.error('No active session found');
        return;
      }

      const token = session.access_token;
      console.log('Using token:', token ? 'Found' : 'Not found');

      const response = await fetch('http://localhost:5000/api/documents', {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        const data = await response.json();
        setDocuments(data);
      } else {
        console.error('Failed to fetch documents');
      }
    } catch (error) {
      console.error('Error fetching documents:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleNewChat = () => {
    setActiveChat('general');
    setChatMessages([]);
    setChatError(null);
    
    // Add welcome message for general chat
    const welcomeMessage: ChatMessage = {
      id: 'general-welcome',
      message_type: 'assistant',
      content: `Hello! I'm here to help you with your documents. You can:\n\n• Ask questions about specific documents\n• Get summaries and insights\n• Search across all your uploaded content\n\nWhat would you like to know?`,
      timestamp: new Date().toISOString()
    };
    setChatMessages([welcomeMessage]);
  };

  const handleStartChatWithDocument = async (documentId: string) => {
    const document = documents.find(doc => doc.id === documentId);
    if (!document) return;
    
    if (document.status === 'uploaded') {
      // Start processing the document
      try {
        const { data: { session }, error } = await supabase.auth.getSession();
        if (error || !session) return;
        
        const token = session.access_token;
        if (!token) return;
        
        const response = await fetch(`http://localhost:5000/api/documents/${documentId}/process`, {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          }
        });
        
        if (response.ok) {
          console.log('Processing started for document:', documentId);
          // Start polling for status updates
          pollDocumentStatus(documentId);
        } else {
          console.error('Failed to start processing');
        }
      } catch (error) {
        console.error('Error starting processing:', error);
      }
    } else if (document.status === 'processed') {
      // Document is ready, open chat
      setActiveChat(`doc-${documentId}`);
      setChatMessages([]); // Clear previous chat messages
      setChatError(null);
      
      // Add welcome message
      const welcomeMessage: ChatMessage = {
        id: 'welcome',
        message_type: 'assistant',
        content: `Hello! I'm ready to help you with "${document.original_filename}". You can ask me questions like:\n\n• What are the main points in this document?\n• Can you summarize the key findings?\n• What does it say about [specific topic]?\n• Find information about [subject]\n\nWhat would you like to know?`,
        timestamp: new Date().toISOString()
      };
      setChatMessages([welcomeMessage]);
    } else if (document.status === 'failed') {
      // Document failed, show error
      alert(`Document processing failed: ${document.processing_error || 'Unknown error'}`);
    }
  };

  const clearChat = () => {
    setChatMessages([]);
    setChatError(null);
    setActiveChat(null);
  };

  const handleChatKeyPress = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (message.trim() && activeChat && !isSendingMessage) {
        handleSendMessage(e as any);
      }
    }
  };

  const pollDocumentStatus = async (documentId: string) => {
    const interval = setInterval(async () => {
      try {
        const { data: { session } } = await supabase.auth.getSession();
        if (!session) return;

        const response = await fetch(`http://localhost:5000/api/documents/${documentId}/status`, {
          headers: {
            'Authorization': `Bearer ${session.access_token}`,
            'Content-Type': 'application/json'
          }
        });

        if (response.ok) {
          const statusData = await response.json();
          
          // Update local state
          setDocuments(prev => prev.map(d => 
            d.id === documentId ? { ...d, ...statusData } : d
          ));

          // If processing is complete, stop polling
          if (statusData.status === 'processed' || statusData.status === 'failed') {
            clearInterval(interval);
            
            // If successful, automatically open chat
            if (statusData.status === 'processed') {
              setActiveChat(`doc-${documentId}`);
              setMessage('');
            }
          }
        }
      } catch (error) {
        console.error('Error polling document status:', error);
      }
    }, 2000); // Poll every 2 seconds

    // Cleanup after 5 minutes (300 seconds)
    setTimeout(() => clearInterval(interval), 300000);
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!message.trim()) return;
    
    if (!activeChat) {
      return;
    }
    
    // Add user message to chat immediately
    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      message_type: 'user',
      content: message.trim(),
      timestamp: new Date().toISOString()
    };
    
    setChatMessages(prev => [...prev, userMessage]);
    setMessage('');
    setIsSendingMessage(true);
    setChatError(null);
    
    if (!activeChat.startsWith('doc-')) {
      // General chat - for now, provide a helpful response
      setTimeout(() => {
        const assistantMessage: ChatMessage = {
          id: `assistant-${Date.now()}`,
          message_type: 'assistant',
          content: `I understand you're asking about "${userMessage.content}". To get the most accurate answers, please:\n\n1. Upload a document first\n2. Wait for it to process\n3. Click "💬 Chat" on the document\n4. Ask your question there\n\nThis will allow me to search through your actual document content and provide specific, relevant answers.`,
          timestamp: new Date().toISOString()
        };
        setChatMessages(prev => [...prev, assistantMessage]);
        setIsSendingMessage(false);
      }, 1000);
      return;
    }
    
    // Document-specific chat
    const documentId = activeChat.replace('doc-', '');
    
    try {
      const { data: { session }, error } = await supabase.auth.getSession();
      if (error || !session) {
        throw new Error('Authentication failed');
      }
      
      const token = session.access_token;
      if (!token) {
        throw new Error('No access token found');
      }
      
      // Send message to document chat endpoint
      const response = await fetch(`http://localhost:5000/api/chat/document/${documentId}`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ message: userMessage.content })
      });
      
      if (response.ok) {
        const data = await response.json();
        console.log('Chat response:', data);
        
        // Add assistant response to chat
        const assistantMessage: ChatMessage = {
          id: `assistant-${Date.now()}`,
          message_type: 'assistant',
          content: data.response,
          citations: data.citations,
          timestamp: new Date().toISOString()
        };
        
        setChatMessages(prev => [...prev, assistantMessage]);
      } else {
        const errorData = await response.json();
        console.error('Chat failed:', errorData);
        setChatError(errorData.error || 'Failed to get response');
        
        // Add error message to chat
        const errorMessage: ChatMessage = {
          id: `error-${Date.now()}`,
          message_type: 'assistant',
          content: `❌ Error: ${errorData.error || 'Failed to get response'}`,
          timestamp: new Date().toISOString()
        };
        
        setChatMessages(prev => [...prev, errorMessage]);
      }
    } catch (error) {
      console.error('Error sending message:', error);
      setChatError('Network error. Please try again.');
      
      // Add error message to chat
      const errorMessage: ChatMessage = {
        id: `error-${Date.now()}`,
        message_type: 'assistant',
        content: '❌ Network error. Please try again.',
        timestamp: new Date().toISOString()
      };
      
      setChatMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsSendingMessage(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files) return;
    
    setIsUploading(true);
    
    try {
      // Get the current session token from Supabase
      const { data: { session }, error } = await supabase.auth.getSession();
      
      if (error || !session) {
        console.error('No active session found');
        setIsUploading(false);
        return;
      }

      const token = session.access_token;
      if (!token) {
        console.error('No access token found in session');
        setIsUploading(false);
        return;
      }

      for (const file of files) {
        const formData = new FormData();
        formData.append('file', file);

        const response = await fetch('http://localhost:5000/api/documents/upload', {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`
          },
          body: formData
        });

        if (response.ok) {
          const result = await response.json();
          console.log('File uploaded successfully:', result);
          // Refresh documents list
          fetchDocuments();
        } else {
          const error = await response.json();
          console.error('Upload failed:', error);
        }
      }
    } catch (error) {
      console.error('Error uploading files:', error);
    } finally {
      setIsUploading(false);
      // Reset input
      e.target.value = '';
    }
  };

  const handleDownloadDocument = async (documentId: string) => {
    // Find the document to get its filename
    const document = documents.find(doc => doc.id === documentId);
    if (!document) {
      return;
    }

    // Show download confirmation
    const isConfirmed = window.confirm(
      `📥 Download Document\n\nDownload "${document.original_filename}"?\n\nThis will open the file in a new tab.`
    );
    
    if (!isConfirmed) {
      return;
    }

    try {
      // Get the current session token from Supabase
      const { data: { session }, error } = await supabase.auth.getSession();
      
      if (error || !session) {
        console.error('No active session found');
        return;
      }

      const token = session.access_token;
      if (!token) {
        console.error('No access token found in session');
        return;
      }

      const response = await fetch(`http://localhost:5000/api/documents/${documentId}/download`, {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        const data = await response.json();
        // Open download URL in new tab
        window.open(data.download_url, '_blank');
      } else {
        console.error('Failed to get download URL');
      }
    } catch (error) {
      console.error('Error downloading document:', error);
    }
  };

  const handleLogout = async () => {
    try {
      const { error } = await supabase.auth.signOut();
      if (error) {
        console.error('Error signing out:', error);
      } else {
        console.log('Signed out successfully');
        window.location.href = '/';
      }
    } catch (error) {
      console.error('Error during logout:', error);
    }
  };

  const handleDeleteDocument = async (documentId: string) => {
    // Show custom confirmation dialog
    const isConfirmed = window.confirm(
      '🗑️ Delete Document\n\nAre you sure you want to delete this document? This action cannot be undone.'
    );
    
    if (!isConfirmed) {
      return;
    }

    try {
      // Get the current session token from Supabase
      const { data: { session }, error } = await supabase.auth.getSession();
      
      if (error || !session) {
        console.error('No active session found');
        return;
      }

      const token = session.access_token;
      if (!token) {
        console.error('No access token found in session');
        return;
      }

      const response = await fetch(`http://localhost:5000/api/documents/${documentId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        console.log('Document deleted successfully');
        // Refresh documents list
        fetchDocuments();
      } else {
        console.error('Failed to delete document');
      }
    } catch (error) {
      console.error('Error deleting document:', error);
    }
  };

  const handleEditFilename = (doc: Document) => {
    setEditingDocId(doc.id);
    setEditingFilename(doc.original_filename);
  };

  const handleSaveFilename = async (documentId: string) => {
    if (!editingFilename.trim()) return;

    try {
      const { data: { session }, error } = await supabase.auth.getSession();
      
      if (error || !session) {
        console.error('No active session found');
        return;
      }

      const token = session.access_token;
      if (!token) {
        console.error('No access token found in session');
        return;
      }

      // Find the current document to check if name actually changed
      const currentDoc = documents.find(doc => doc.id === documentId);
      if (!currentDoc) return;

      // Check if the name actually changed
      const nameChanged = currentDoc.original_filename !== editingFilename.trim();

      if (nameChanged) {
        // TODO: Add API endpoint for updating filename
        // For now, just update local state
        setDocuments(prev => prev.map(doc => 
          doc.id === documentId 
            ? { ...doc, original_filename: editingFilename.trim() }
            : doc
        ));
        
        // Show success notification only when name changed
        const toast = document.createElement('div');
        toast.className = 'fixed top-4 right-4 bg-green-600 text-white px-4 py-2 rounded-lg shadow-lg z-50 transform transition-all duration-300 translate-x-full';
        toast.innerHTML = `
          <div class="flex items-center space-x-2">
            <span>✅</span>
            <span>Filename updated successfully!</span>
          </div>
        `;
        document.body.appendChild(toast);
        
        // Animate in
        setTimeout(() => {
          toast.classList.remove('translate-x-full');
        }, 100);
        
        // Remove after 3 seconds
        setTimeout(() => {
          toast.classList.add('translate-x-full');
          setTimeout(() => {
            document.body.removeChild(toast);
          }, 300);
        }, 3000);
      }
      
      // Always close edit mode, regardless of whether name changed
      setEditingDocId(null);
      setEditingFilename('');
      
    } catch (error) {
      console.error('Error updating filename:', error);
    }
  };

  const handleCancelEdit = () => {
    setEditingDocId(null);
    setEditingFilename('');
  };

  const handleKeyPress = (e: React.KeyboardEvent, documentId: string) => {
    if (e.key === 'Enter') {
      handleSaveFilename(documentId);
    } else if (e.key === 'Escape') {
      handleCancelEdit();
    }
  };

  const toggleOptions = (docId: string) => {
    setOptionsOpenDocId(optionsOpenDocId === docId ? null : docId);
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const formatDate = (dateString: string): string => {
    const date = new Date(dateString);
    const now = new Date();
    const diffInHours = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60));
    
    if (diffInHours < 1) return 'Just now';
    if (diffInHours < 24) return `${diffInHours} hours ago`;
    if (diffInHours < 48) return '1 day ago';
    return `${Math.floor(diffInHours / 24)} days ago`;
  };

  // Show loading state
  if (isLoading) {
    return (
      <div className="h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
          <p className="text-gray-600">Loading dashboard...</p>
        </div>
      </div>
    );
  }

  // Show auth error
  if (authError) {
    return (
      <div className="h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="text-red-600 text-xl mb-4">🔒 Authentication Required</div>
          <p className="text-gray-600 mb-6">{authError}</p>
          <button
            onClick={() => window.location.href = '/'}
            className="bg-blue-600 text-white px-6 py-2 rounded-lg hover:bg-blue-700 transition-colors"
          >
            Go to Sign In
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen bg-gray-50 flex">
      {/* Left Sidebar */}
      <div className="w-80 bg-white border-r border-gray-200 flex flex-col">
        {/* Header */}
        <div className="p-4 border-b border-gray-200">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center space-x-3">
              <div className="w-8 h-8 bg-gradient-to-br from-blue-600 to-blue-700 rounded-lg flex items-center justify-center">
                <span className="text-white text-sm font-bold">🔍</span>
              </div>
              <span className="text-xl font-bold text-gray-900">Findly</span>
            </div>
            <button
              onClick={handleLogout}
              className="text-gray-500 hover:text-gray-700 text-sm font-medium"
            >
              Logout
            </button>
          </div>
          
          {/* Action Buttons */}
          <div className="space-y-2">
            <button
              onClick={handleNewChat}
              className="w-full bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition-colors font-medium"
            >
              + New Chat
            </button>
            
            {/* Temporary debug button */}
            <button
              onClick={async () => {
                try {
                  const { data: { session }, error } = await supabase.auth.getSession();
                  if (error || !session) {
                    alert('No session found');
                    return;
                  }
                  if (session.access_token) {
                    console.log('Access Token:', session.access_token);
                    alert('Token logged to console! Check console for token.');
                  } else {
                    alert('No access token found');
                  }
                } catch (err) {
                  alert('Error getting session: ' + err);
                }
              }}
              className="w-full bg-gray-500 text-white px-4 py-2 rounded-lg hover:bg-gray-600 transition-colors font-medium text-sm"
            >
              Debug Token
            </button>
            <label className="block w-full bg-gray-100 text-gray-700 px-4 py-2 rounded-lg hover:bg-gray-200 transition-colors font-medium text-center cursor-pointer">
              {isUploading ? 'Uploading...' : '+ Upload Document'}
              <input
                type="file"
                multiple
                accept=".pdf,.doc,.docx,.txt"
                onChange={handleFileUpload}
                className="hidden"
                disabled={isUploading}
              />
            </label>
          </div>
        </div>

        {/* Chat History */}
        <div className="flex-1 overflow-y-auto p-4">
          <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-3">
            Recent Chats
          </h3>
          <div className="space-y-2">
            {chats.map((chat) => (
              <button
                key={chat.id}
                onClick={() => setActiveChat(chat.id)}
                className={`w-full text-left p-3 rounded-lg transition-colors ${
                  activeChat === chat.id
                    ? 'bg-blue-50 border border-blue-200'
                    : 'hover:bg-gray-50'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <h4 className="font-medium text-gray-900 truncate">{chat.title}</h4>
                  <span className="text-xs text-gray-500">{chat.timestamp}</span>
                </div>
                <p className="text-sm text-gray-600 truncate mb-1">{chat.lastMessage}</p>
                <div className="flex items-center text-xs text-gray-500">
                  <span>📄 {chat.documentCount} documents</span>
                </div>
              </button>
            ))}
          </div>

          {/* Documents Section */}
          <div className="mt-6">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-gray-500 uppercase tracking-wider">
                Documents
              </h3>
              <span className="text-xs text-gray-400 bg-gray-100 px-2 py-1 rounded-full">
                {documents.length}
              </span>
            </div>
            <div className="space-y-2">
              {isLoading ? (
                <div className="text-center py-8">
                  <div className="animate-spin rounded-full h-6 w-6 border-b-2 border-blue-600 mx-auto mb-2"></div>
                  <p className="text-sm text-gray-500">Loading documents...</p>
                </div>
              ) : documents.length === 0 ? (
                <div className="text-center py-8">
                  <div className="w-12 h-12 bg-gray-100 rounded-full flex items-center justify-center mx-auto mb-3">
                    <span className="text-2xl">📄</span>
                  </div>
                  <p className="text-sm text-gray-500 mb-2">No documents yet</p>
                  <p className="text-xs text-gray-400">Upload your first document to get started</p>
                </div>
              ) : (
                documents.map((doc) => (
                  <div 
                    key={doc.id} 
                    className="group bg-white border border-gray-200 rounded-lg p-3 hover:border-blue-300 hover:shadow-sm transition-all duration-200 cursor-pointer"
                  >
                    <div className="flex items-start space-x-3">
                      {/* File Type Icon */}
                      <div className="w-10 h-10 bg-gradient-to-br from-blue-50 to-blue-100 rounded-lg flex items-center justify-center flex-shrink-0">
                        <span className="text-lg">
                          {doc.file_type === 'pdf' ? '📄' : 
                           doc.file_type === 'doc' || doc.file_type === 'docx' ? '📝' :
                           doc.file_type === 'txt' ? '📄' :
                           doc.file_type === 'md' ? '📝' : '📎'}
                        </span>
                      </div>
                      
                                             {/* Document Info */}
                       <div className="flex-1 min-w-0">
                                                   {/* Editable Filename */}
                          {editingDocId === doc.id ? (
                            <div className="mb-1">
                              <div className="flex items-center space-x-2 mb-2">
                                <span className="text-xs text-blue-600 font-medium animate-pulse">✏️ Editing...</span>
                              </div>
                              <input
                                type="text"
                                value={editingFilename}
                                onChange={(e) => setEditingFilename(e.target.value)}
                                onKeyDown={(e) => handleKeyPress(e, doc.id)}
                                onBlur={() => handleSaveFilename(doc.id)}
                                className="w-full px-3 py-2 text-sm font-semibold text-gray-900 border-2 border-blue-400 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 bg-blue-50 transition-all duration-200"
                                autoFocus
                                placeholder="Enter new filename..."
                              />
                              <div className="flex items-center space-x-2 mt-2">
                                <button
                                  onClick={() => handleSaveFilename(doc.id)}
                                  className="px-3 py-1 text-xs bg-blue-600 text-white rounded-md hover:bg-blue-700 font-medium transition-colors"
                                >
                                  💾 Save
                                </button>
                                <button
                                  onClick={handleCancelEdit}
                                  className="px-3 py-1 text-xs bg-gray-200 text-gray-700 rounded-md hover:bg-gray-300 font-medium transition-colors"
                                >
                                  ❌ Cancel
                                </button>
                              </div>
                            </div>
                                                    ) : (
                            <h4 
                              className="text-sm font-semibold text-gray-900 truncate mb-1 group-hover:text-blue-600 transition-colors"
                            >
                              {doc.original_filename}
                            </h4>
                          )}
                         
                         <div className="flex items-center space-x-2 text-xs text-gray-500 mb-2">
                           <span className="flex items-center">
                             <svg className="w-3 h-3 mr-1" fill="currentColor" viewBox="0 0 20 20">
                               <path fillRule="evenodd" d="M4 4a2 2 0 00-2 2v8a2 2 0 002 2h12a2 2 0 002-2V8a2 2 0 00-2-2h-5L9 4H4zm7 5a1 1 0 10-2 0v1H8a1 1 0 100 2h1v1a1 1 0 102 0v-1h1a1 1 0 100-2h-1V9z" clipRule="evenodd" />
                             </svg>
                             {doc.file_type.toUpperCase()}
                           </span>
                           <span>•</span>
                           <span>{formatFileSize(doc.file_size)}</span>
                           <span>•</span>
                           <span>{formatDate(doc.created_at)}</span>
                         </div>
                         
                                                   {/* Status Badge & Actions */}
                          <div className="flex items-center justify-between">
                            {/* Status Badge */}
                            <div className="flex items-center space-x-2">
                              {doc.status === 'processed' ? (
                                <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-green-100 text-green-800">
                                  <span className="w-2 h-2 bg-green-400 rounded-full mr-1"></span>
                                  Ready
                                </span>
                              ) : doc.status === 'processing' ? (
                                <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
                                  <span className="w-2 h-2 bg-blue-400 rounded-full mr-1 animate-pulse"></span>
                                  Processing...
                                </span>
                              ) : doc.status === 'failed' ? (
                                <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-red-100 text-red-800">
                                  <span className="w-2 h-2 bg-red-400 rounded-full mr-1"></span>
                                  Failed
                                </span>
                              ) : (
                                <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-gray-100 text-gray-800">
                                  <span className="w-2 h-2 bg-gray-400 rounded-full mr-1"></span>
                                  Uploaded
                                </span>
                              )}
                            </div>

                            {/* Action Buttons */}
                            {doc.status === 'processed' ? (
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleStartChatWithDocument(doc.id);
                                }}
                                className="px-3 py-1 text-xs bg-blue-600 text-white rounded-md hover:bg-blue-700 font-medium transition-colors"
                              >
                                💬 Chat
                              </button>
                            ) : doc.status === 'uploaded' ? (
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleStartChatWithDocument(doc.id);
                                }}
                                className="px-3 py-1 text-xs bg-green-600 text-white rounded-md hover:bg-green-700 font-medium transition-colors"
                              >
                                🔄 Process
                              </button>
                            ) : doc.status === 'failed' ? (
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleStartChatWithDocument(doc.id);
                                }}
                                className="px-3 py-1 text-xs bg-orange-600 text-white rounded-md hover:bg-orange-700 font-medium transition-colors"
                              >
                                🔄 Retry
                              </button>
                            ) : null}
                          </div>
                       </div>
                       
                                               {/* Options Menu */}
                        <div className="relative">
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              toggleOptions(doc.id);
                            }}
                            className={`p-2 rounded-lg transition-colors cursor-pointer ${
                              optionsOpenDocId === doc.id 
                                ? 'text-blue-600 bg-blue-100' 
                                : 'text-gray-400 hover:text-gray-600 hover:bg-gray-100'
                            }`}
                            title="More options"
                          >
                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 5v.01M12 12v.01M12 19v.01M12 6a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2z" />
                            </svg>
                          </button>
                         
                                                   {/* Dropdown Menu */}
                          {optionsOpenDocId === doc.id && (
                            <div className="options-menu absolute right-0 top-full mt-2 w-44 bg-white border border-gray-200 rounded-lg shadow-lg z-50">
                              <div className="py-1">
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleEditFilename(doc);
                                    setOptionsOpenDocId(null);
                                  }}
                                  className="w-full px-3 py-2 text-left text-sm text-gray-700 hover:bg-gray-50 flex items-center space-x-2 transition-colors"
                                >
                                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                  </svg>
                                  <span>Rename</span>
                                </button>
                                
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleDownloadDocument(doc.id);
                                    setOptionsOpenDocId(null);
                                  }}
                                  className="w-full px-3 py-2 text-left text-sm text-gray-700 hover:bg-gray-50 flex items-center space-x-2 transition-colors"
                                >
                                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                                  </svg>
                                  <span>Download</span>
                                </button>
                                
                                <div className="border-t border-gray-100 my-1"></div>
                                
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleDeleteDocument(doc.id);
                                    setOptionsOpenDocId(null);
                                  }}
                                  className="w-full px-3 py-2 text-left text-sm text-red-600 hover:bg-red-50 flex items-center space-x-2 transition-colors"
                                >
                                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                  </svg>
                                  <span>Delete</span>
                                </button>
                              </div>
                            </div>
                          )}
                       </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col">
                 {/* Chat Header */}
         <div className="bg-white border-b border-gray-200 p-4">
           <div className="flex items-center justify-between">
             <div>
               <h1 className="text-xl font-semibold text-gray-900">
                 {activeChat?.startsWith('doc-') 
                   ? `Chat with ${documents.find(d => d.id === activeChat.replace('doc-', ''))?.original_filename || 'Document'}`
                   : activeChat === 'general'
                     ? 'General Chat'
                     : activeChat 
                       ? chats.find(c => c.id === activeChat)?.title 
                       : 'New Chat'
                 }
               </h1>
               <p className="text-sm text-gray-500">
                 {activeChat?.startsWith('doc-') 
                   ? 'Ask questions about this specific document'
                   : activeChat === 'general'
                     ? 'Ask general questions about your documents'
                     : activeChat 
                       ? 'Ask questions about your documents' 
                       : 'Start a new conversation'
                 }
               </p>
             </div>
            <div className="flex items-center space-x-2">
              {activeChat && (
                <button
                  onClick={clearChat}
                  className="p-2 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100 transition-colors"
                  title="Clear chat"
                >
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                </button>
              )}
              <button className="p-2 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100 transition-colors">
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 5v.01M12 12v.01M12 19v.01M12 6a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2z" />
                </svg>
              </button>
            </div>
          </div>
        </div>

        {/* Chat Messages */}
        <div className="flex-1 overflow-y-auto p-4">
          {!activeChat ? (
            // Welcome state
            <div className="max-w-2xl mx-auto text-center mt-20">
              <div className="w-20 h-20 bg-blue-100 rounded-full flex items-center justify-center mx-auto mb-6">
                <span className="text-3xl">🔍</span>
              </div>
              <h2 className="text-2xl font-bold text-gray-900 mb-4">
                Welcome to Findly!
              </h2>
              <p className="text-gray-600 mb-8 max-w-md mx-auto">
                Upload your documents and start asking questions. I'll help you find information quickly and accurately.
              </p>
              
              {/* Quick Actions */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 max-w-lg mx-auto">
                <button className="p-4 border-2 border-gray-200 rounded-lg hover:border-blue-300 hover:bg-blue-50 transition-colors">
                  <div className="text-2xl mb-2">📤</div>
                  <div className="font-medium text-gray-900">Upload Documents</div>
                  <div className="text-sm text-gray-500">PDF, Word, or text files</div>
                </button>
                <button className="p-4 border-2 border-gray-200 rounded-lg hover:border-blue-300 hover:bg-blue-50 transition-colors">
                  <div className="text-2xl mb-2">💬</div>
                  <div className="font-medium text-gray-900">Start Chatting</div>
                  <div className="text-sm text-gray-500">Ask questions about your docs</div>
                </button>
              </div>
            </div>
          ) : (
            // Chat messages display
            <div className="max-w-4xl mx-auto space-y-4">
              {chatMessages.length === 0 && (
                <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mb-4">
                  <p className="text-blue-800">
                    💡 <strong>Tip:</strong> You can ask me anything about your uploaded documents. 
                    Try asking questions like "What are the main points?" or "Summarize this document."
                  </p>
                </div>
              )}
              
              {chatMessages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${msg.message_type === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-3xl px-4 py-3 rounded-lg ${
                      msg.message_type === 'user'
                        ? 'bg-blue-600 text-white'
                        : msg.content.startsWith('❌')
                        ? 'bg-red-100 text-red-800 border border-red-200'
                        : 'bg-gray-100 text-gray-800'
                    }`}
                  >
                    <div className="whitespace-pre-wrap">{msg.content}</div>
                    
                    {/* Show citations if available */}
                    {msg.citations && msg.citations.length > 0 && (
                      <div className="mt-3 pt-3 border-t border-gray-200">
                        <div className="text-xs text-gray-500 mb-2">
                          📚 Sources from document:
                        </div>
                        <div className="space-y-1">
                          {msg.citations.map((citation, index) => (
                            <div key={index} className="text-xs bg-white bg-opacity-20 px-2 py-1 rounded">
                              Chunk {citation.chunk_index + 1}
                              {citation.score && ` (Relevance: ${(citation.score * 100).toFixed(1)}%)`}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                    
                    <div className="text-xs opacity-70 mt-2">
                      {new Date(msg.timestamp).toLocaleTimeString()}
                    </div>
                  </div>
                </div>
              ))}
              
              {/* Loading indicator */}
              {isSendingMessage && (
                <div className="flex justify-start">
                  <div className="bg-gray-100 text-gray-800 px-4 py-3 rounded-lg">
                    <div className="flex items-center space-x-2">
                      <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-600"></div>
                      <span>Thinking...</span>
                    </div>
                  </div>
                </div>
              )}
              
              {/* Error display */}
              {chatError && (
                <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                  <p className="text-red-800">
                    ❌ <strong>Error:</strong> {chatError}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Message Input */}
        <div className="bg-white border-t border-gray-200 p-4">
          <form onSubmit={handleSendMessage} className="max-w-3xl mx-auto">
            <div className="flex space-x-3">
              <input
                type="text"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                onKeyDown={handleChatKeyPress}
                placeholder={activeChat?.startsWith('doc-') 
                  ? "Ask anything about this document..." 
                  : activeChat === 'general'
                    ? "Ask general questions about your documents..."
                    : "Ask anything about your documents..."
                }
                className="flex-1 px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:bg-gray-100 disabled:cursor-not-allowed"
                disabled={!activeChat || isSendingMessage}
              />
              <button
                type="submit"
                disabled={!message.trim() || !activeChat || isSendingMessage}
                className="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors font-medium flex items-center space-x-2"
              >
                {isSendingMessage ? (
                  <>
                    <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white"></div>
                    <span>Sending...</span>
                  </>
                ) : (
                  <span>Send</span>
                )}
              </button>
            </div>
            
            {/* Character count and tips */}
            {activeChat && (
              <div className="mt-2 text-xs text-gray-500 text-center">
                {message.length > 0 && (
                  <span className="mr-4">
                    {message.length} characters
                  </span>
                )}
                <span>
                  💡 Try asking specific questions for better results
                </span>
              </div>
            )}
          </form>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
