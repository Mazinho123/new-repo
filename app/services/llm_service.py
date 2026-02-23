"""
LLM service for generating answers from retrieved context.
Handles different LLM backends (OpenAI, local, etc).
"""

import logging
import os
from typing import List, Optional

logger = logging.getLogger(__name__)


class LLMService:
    """
    Interface for LLM-based answer generation.
    Abstracts away different LLM backends.
    """
    
    def __init__(self):
        """Initialize LLM service with configured backend."""
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.model = os.getenv("LLM_MODEL", "mixtral-8x7b-32768")
        self.temperature = float(os.getenv("LLM_TEMPERATURE", "0.3"))
        self.max_tokens = int(os.getenv("LLM_MAX_TOKENS", "500"))
        
        # Backend type: "openai", "gemini", "groq", "ollama", "mock"
        self.backend = os.getenv("LLM_BACKEND", "groq")
        
        # Initialize appropriate client
        if self.backend == "openai":
            self._init_openai()
        elif self.backend == "gemini":
            self._init_gemini()
        elif self.backend == "groq":
            self._init_groq()
        elif self.backend == "ollama":
            self._init_ollama()
        elif self.backend == "mock":
            self._init_mock()
        else:
            logger.warning(f"Unknown LLM backend: {self.backend}. Using Groq.")
            self._init_groq()
    
    def _init_openai(self):
        """Initialize OpenAI client."""
        try:
            from openai import OpenAI
            if not self.api_key:
                raise ValueError("OPENAI_API_KEY environment variable not set")
            self.client = OpenAI(api_key=self.api_key)
            logger.info("OpenAI client initialized")
        except ImportError:
            logger.error("openai package not installed. Install via: pip install openai")
            self.client = None
        except Exception as e:
            logger.error(f"OpenAI initialization failed: {e}")
            self.client = None
    
    def _init_gemini(self):
        """Initialize Google Gemini client."""
        try:
            import google.generativeai as genai
            if not self.gemini_api_key:
                raise ValueError("GEMINI_API_KEY environment variable not set")
            genai.configure(api_key=self.gemini_api_key)
            model_name = self.model or "gemini-pro"
            self.client = genai.GenerativeModel(model_name)
            logger.info(f"Google Gemini client initialized with model: {model_name}")
        except ImportError:
            logger.error("google-generativeai package not installed. Install via: pip install google-generativeai")
            self.client = None
        except Exception as e:
            logger.error(f"Gemini initialization failed: {e}")
            self.client = None
    
    def _init_mock(self):
        """Initialize mock LLM (no external dependencies)."""
        self.client = True  # Just mark as available
        logger.info("Mock LLM initialized - will format context without external API")
    
    def _init_groq(self):
        """Initialize Groq API client."""
        try:
            from groq import Groq
            if not self.groq_api_key:
                raise ValueError("GROQ_API_KEY environment variable not set")
            self.client = Groq(api_key=self.groq_api_key)
            logger.info(f"Groq client initialized with model: {self.model}")
        except ImportError:
            logger.error("groq package not installed. Install via: pip install groq")
            self.client = None
        except Exception as e:
            logger.error(f"Groq initialization failed: {e}")
            self.client = None
    
    def _init_ollama(self):
        """Initialize Ollama client for local LLM."""
        try:
            import requests
            # Test connection to Ollama server
            endpoint = os.getenv("OLLAMA_ENDPOINT", "http://localhost:11434")
            response = requests.get(f"{endpoint}/api/tags", timeout=2)
            if response.status_code == 200:
                self.endpoint = endpoint
                logger.info(f"Ollama client initialized at {endpoint}")
            else:
                logger.error("Ollama server not responding")
                self.endpoint = None
        except Exception as e:
            logger.error(f"Ollama initialization failed: {e}")
            self.endpoint = None
    
    def generate_answer(self, question: str, context_chunks: List[str]) -> str:
        """
        Generate an answer based on question and retrieved context.
        
        Args:
            question: User's question
            context_chunks: List of relevant document chunks
            
        Returns:
            Generated answer string
        """
        # Prepare context
        context = "\n\n".join([f"Context {i+1}:\n{chunk}" for i, chunk in enumerate(context_chunks)])
        
        # Craft system prompt for factual QA
        system_prompt = """You are a helpful assistant that answers questions based on provided context.
Rules:
1. Only use information from the provided context
2. If the answer is not in context, say "I don't have this information in the provided documents"
3. Be concise but complete
4. Cite which context section you're using"""
        
        # Craft user prompt
        user_prompt = f"""Context:
{context}

Question: {question}

Answer:"""
        
        try:
            if self.backend == "openai" and self.client:
                return self._generate_openai(system_prompt, user_prompt)
            elif self.backend == "gemini" and self.client:
                return self._generate_gemini(system_prompt, user_prompt)
            elif self.backend == "groq" and self.client:
                return self._generate_groq(system_prompt, user_prompt)
            elif self.backend == "ollama" and self.endpoint:
                return self._generate_ollama(system_prompt, user_prompt)
            elif self.backend == "mock" and self.client:
                return self._generate_mock(question, context_chunks)
            else:
                raise RuntimeError("No LLM backend configured")
        except Exception as e:
            logger.error(f"Answer generation failed: {e}")
            raise
    
    def _generate_openai(self, system_prompt: str, user_prompt: str) -> str:
        """Generate answer using OpenAI API."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            answer = response.choices[0].message.content
            return answer
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise
    
    def _generate_gemini(self, system_prompt: str, user_prompt: str) -> str:
        """Generate answer using Google Gemini API."""
        try:
            prompt = f"{system_prompt}\n\n{user_prompt}"
            
            response = self.client.generate_content(
                prompt,
                generation_config={
                    "temperature": self.temperature,
                    "max_output_tokens": self.max_tokens
                }
            )
            
            answer = response.text
            return answer
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise
    
    def _generate_groq(self, system_prompt: str, user_prompt: str) -> str:
        """Generate answer using Groq API."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            answer = response.choices[0].message.content
            return answer
        except Exception as e:
            logger.error(f"Groq API error: {e}")
            raise
    
    def _generate_mock(self, question: str, context_chunks: List[str]) -> str:
        """Generate answer using mock LLM - simply return the most relevant context."""
        if not context_chunks:
            return "I don't have any relevant information to answer this question."
        
        # Filter out empty chunks
        valid_chunks = [c for c in context_chunks if c and len(c.strip()) > 0]
        
        if not valid_chunks:
            return "Retrieved chunks were empty. Please re-upload your document."
        
        # Just return the first valid chunk as the answer
        # A real LLM would synthesize this better
        first_chunk = valid_chunks[0].strip()
        
        # Truncate if too long
        if len(first_chunk) > 500:
            first_chunk = first_chunk[:500] + "..."
        
        return f"Based on the document:\n\n{first_chunk}"
    
    def _generate_ollama(self, system_prompt: str, user_prompt: str) -> str:
        """Generate answer using Ollama local LLM."""
        try:
            import requests
            
            prompt = f"{system_prompt}\n\n{user_prompt}"
            
            response = requests.post(
                f"{self.endpoint}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "temperature": self.temperature
                },
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get("response", "").strip()
            else:
                raise RuntimeError(f"Ollama error: {response.status_code}")
        except Exception as e:
            logger.error(f"Ollama API error: {e}")
            raise
    
    def get_model_info(self) -> dict:
        """Get information about the current LLM configuration."""
        return {
            "backend": self.backend,
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }


# Global LLM service instance
_llm_service: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """Get or create singleton LLM service."""
    global _llm_service
    
    if _llm_service is None:
        _llm_service = LLMService()
    
    return _llm_service
