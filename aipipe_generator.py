"""
AIpipe Integration for Quiz Solver
Uses AIpipe API for reliable LLM responses with automatic fallback
"""
import requests
import logging

logger = logging.getLogger(__name__)


class AIpipeGenerator:
    """
    Generates responses using AIpipe API (via OpenRouter)
    More reliable than direct Gemini API for time-critical applications
    """
    
    def __init__(self, token: str):
        """Initialize AIpipe generator with token"""
        self.api_url = "https://aipipe.org/openrouter/v1"
        self.token = token
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
        logger.info("✓ Connected to AIpipe API via OpenRouter")
    
    def generate_content(self, prompt: str, timeout: int = 120):
        """
        Generate content using AIpipe's OpenRouter proxy
        
        Args:
            prompt: The prompt to send to AIpipe
            timeout: Request timeout in seconds (default: 120)
        
        Returns:
            Response object with Gemini-compatible structure
        """
        # Use OpenRouter's chat completions format with Gemini model
        payload = {
            "model": "google/gemini-2.0-flash-lite-001",  # Free Gemini model via OpenRouter
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.7,
            "max_tokens": 8192
        }
        
        try:
            logger.info("Sending request to AIpipe...")
            response = requests.post(
                f"{self.api_url}/chat/completions",
                json=payload,
                headers=self.headers,
                timeout=timeout
            )
            response.raise_for_status()
            
            result = response.json()
            logger.info("✓ Received response from AIpipe")
            
            # Convert OpenRouter response to Gemini-compatible format
            return self._convert_response(result)
                
        except requests.exceptions.Timeout:
            logger.error("✗ AIpipe request timeout")
            raise TimeoutError("AIpipe request timed out")
        except requests.exceptions.RequestException as e:
            logger.error(f"✗ AIpipe API error: {e}")
            raise
        except Exception as e:
            logger.error(f"✗ Error processing AIpipe response: {e}")
            raise
    
    def _convert_response(self, openrouter_response):
        """
        Convert OpenRouter response format to Gemini-compatible format
        
        Args:
            openrouter_response: Response from OpenRouter API
            
        Returns:
            Response object with Gemini-compatible structure
        """
        class AIpipeResponse:
            def __init__(self, or_response):
                # Extract text from OpenRouter response format
                self.text = ""
                if 'choices' in or_response and len(or_response['choices']) > 0:
                    choice = or_response['choices'][0]
                    if 'message' in choice and 'content' in choice['message']:
                        self.text = choice['message']['content']
                
                # Store the full response structure
                self._raw_response = or_response
                
                # Create Gemini-compatible structure
                class Part:
                    def __init__(self, text):
                        self.text = text
                
                class Content:
                    def __init__(self, text):
                        self.parts = [Part(text)]
                
                class Candidate:
                    def __init__(self, text):
                        self.content = Content(text)
                
                self.candidates = [Candidate(self.text)]
                self.parts = [Part(self.text)]
        
        return AIpipeResponse(openrouter_response)
