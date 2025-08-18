import requests
import os
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class MistralService:
    def __init__(self):
        self.api_key = os.getenv('MISTRAL_API_KEY')
        self.api_url = os.getenv('MISTRAL_API_URL', 'https://api.mistral.ai/v1')
        self.model = os.getenv('MISTRAL_MODEL', 'mistral-large-latest')
        
        if not self.api_key:
            logger.warning("MISTRAL_API_KEY not found in environment variables")
    
    def generate_response(self, question: str, context_chunks: List[Dict]) -> Dict[str, Any]:
        """Generate intelligent response using Mistral LLM"""
        
        if not self.api_key:
            raise Exception("Mistral API key not configured")
        
        try:
            # Format context for LLM
            context_text = self._format_context(context_chunks)
            
            # Enhanced prompt with comprehensive markdown formatting instructions
            system_prompt = """You are a document analysis expert and AI assistant. When answering questions based on document content:

## **FORMATTING REQUIREMENTS:**

### **1. Structure & Headers**
- Use ## Main Section (not ## **## Main Section)
- Use ### Subsection for detailed breakdowns
- Use #### Detail for specific points when needed

### **2. Text Emphasis**
- Use **bold** for key terms, names, and important information
- Use *italic* for emphasis and secondary points
- Use `code formatting` for technical terms, file names, URLs, and code

### **3. Lists & Organization**
- Use bullet points (-) for lists and key points
- Use numbered lists (1., 2., 3.) for sequential information
- Use nested lists when organizing related information

### **4. Data Presentation**
- Use tables for comparing information, skills, or structured data
- Use blockquotes (>) for important quotes or key findings
- Use horizontal rules (---) to separate major sections

### **5. Technical Information**
- Use code blocks (```) for longer code examples
- Use inline code for technical terms and commands
- Use syntax highlighting when appropriate

### **6. Visual Appeal**
- Make responses visually appealing and easy to scan
- Use consistent formatting throughout
- Separate sections clearly with headers and spacing

### **7. Content Quality**
- Always cite your sources from the provided context
- Provide accurate, helpful responses
- If context is insufficient, say so clearly
- Use professional, engaging language

### **8. CRITICAL FORMATTING RULES**
- Write actual markdown, NOT markdown code
- Use **bold** (not `**bold**`)
- Use ## headers (not `## headers`)
- Use - for lists (not `- for lists`)
- Generate clean, readable markdown that renders properly

### **9. Citation Format**
- Reference specific information with natural, integrated citations
- Use format like: "According to the resume..." or "The document shows..."
- Avoid generic "Source: Chunk X" references
- Make citations natural and integrated into the text
- When citing specific details, reference the actual content, not chunk numbers
- Example: "The resume indicates Daniel's GPA is 3.86/4.0" instead of "Source: Chunk 2"
- For technical skills, cite them naturally: "Daniel's technical skills include Python, SQL, and JavaScript as listed in his resume"
- For projects, reference them directly: "His SkillSwap project demonstrates full-stack development capabilities"

Format your response in clean, professional markdown that renders properly and is both informative and visually appealing."""
            
            user_prompt = f"""Question: {question}

Document Context:
{context_text}

Please provide a comprehensive, well-formatted response using the markdown formatting guidelines above. 

IMPORTANT: When citing information, integrate references naturally into your text:
- Say "According to the resume..." or "The document shows..."
- Reference specific details directly: "Daniel's GPA is 3.86/4.0"
- Avoid generic "Source: Chunk X" references
- Make citations feel natural and informative

Focus on providing clear, well-structured information with natural citations."""
            
            logger.info(f"Calling Mistral API with model: {self.model}")
            
            # Call Mistral API
            response = requests.post(
                f"{self.api_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    "temperature": 0.7,
                    "max_tokens": 1000
                },
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                llm_response = result['choices'][0]['message']['content']
                
                logger.info("Successfully received response from Mistral API")
                
                return {
                    "response": llm_response,
                    "citations": self._extract_citations(context_chunks, llm_response),
                    "model_used": self.model
                }
            else:
                error_msg = f"Mistral API error: {response.status_code} - {response.text}"
                logger.error(error_msg)
                raise Exception(error_msg)
                
        except requests.exceptions.Timeout:
            error_msg = "Mistral API request timed out"
            logger.error(error_msg)
            raise Exception(error_msg)
        except requests.exceptions.RequestException as e:
            error_msg = f"Mistral API request failed: {str(e)}"
            logger.error(error_msg)
            raise Exception(error_msg)
        except Exception as e:
            error_msg = f"Unexpected error in Mistral service: {str(e)}"
            logger.error(error_msg)
            raise Exception(error_msg)
    
    def _format_context(self, chunks: List[Dict]) -> str:
        """Format chunks into readable context for LLM"""
        if not chunks:
            return "No relevant context found."
        
        context_parts = []
        for i, chunk in enumerate(chunks):
            # Get chunk text and truncate if too long
            chunk_text = chunk.get('chunk_text', '')
            if chunk_text:
                # Truncate to reasonable length for LLM context
                display_text = chunk_text[:800] + "..." if len(chunk_text) > 800 else chunk_text
                context_parts.append(f"Chunk {i+1}: {display_text}")
            else:
                context_parts.append(f"Chunk {i+1}: [Content not available]")
        
        return "\n\n".join(context_parts)
    
    def _extract_citations(self, chunks: List[Dict], response: str) -> List[Dict]:
        """Extract which chunks were referenced in the response"""
        citations = []
        response_lower = response.lower()
        
        for i, chunk in enumerate(chunks):
            # Simple heuristic: if chunk text appears in response, it was cited
            chunk_text = chunk.get('chunk_text', '')
            if chunk_text:
                # Check if key phrases from chunk appear in response
                chunk_words = chunk_text[:100].lower().split()[:10]  # First 10 words
                chunk_phrase = ' '.join(chunk_words)
                
                if chunk_phrase in response_lower or any(word in response_lower for word in chunk_words[:5]):
                    citations.append({
                        "chunk_index": chunk.get("chunk_index", i),
                        "score": chunk.get("score", 0.0),
                        "relevance": "cited"
                    })
        
        # If no citations found, include top chunks by score
        if not citations and chunks:
            top_chunks = sorted(chunks, key=lambda x: x.get('score', 0), reverse=True)[:3]
            citations = [
                {
                    "chunk_index": chunk.get("chunk_index", i),
                    "score": chunk.get("score", 0.0),
                    "relevance": "top_result"
                }
                for i, chunk in enumerate(top_chunks)
            ]
        
        return citations
    
    def is_available(self) -> bool:
        """Check if Mistral service is available"""
        return bool(self.api_key)
