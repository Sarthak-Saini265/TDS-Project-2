"""
Quiz Solver - Uses LLM and automation to solve quiz tasks
Handles browser automation, data processing, and answer submission
"""

import os
import re
import time
import base64
import requests
import logging
from datetime import datetime, timedelta
from io import BytesIO
from typing import Dict, Any, Optional, Tuple

# Browser automation
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Data processing
import pandas as pd
import numpy as np
from PIL import Image
import PyPDF2
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns

# LLM
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

from aipipe_generator import AIpipeGenerator

logger = logging.getLogger(__name__)


class QuizSolver:
    """
    Solves quiz tasks using LLM and automation
    """
    
    def __init__(self, api_key: str, use_aipipe: bool = False, aipipe_token: str = None):
        """
        Initialize quiz solver with LLM API
        
        Args:
            api_key: Gemini API key (fallback)
            use_aipipe: Whether to use AIpipe instead of Gemini
            aipipe_token: AIpipe token (required if use_aipipe=True)
        """
        self.api_key = api_key
        self.use_aipipe = use_aipipe
        self.driver = None
        
        # Initialize LLM
        if use_aipipe and aipipe_token:
            logger.info("Using AIpipe for LLM requests")
            self.model = AIpipeGenerator(aipipe_token)
            self.llm_type = "aipipe"
        elif GEMINI_AVAILABLE and api_key:
            logger.info("Using Gemini for LLM requests")
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
            self.llm_type = "gemini"
        else:
            raise ValueError("No valid LLM configuration provided")
        
    def _init_browser(self):
        """Initialize headless Chrome browser"""
        if self.driver is None:
            chrome_options = Options()
            chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--window-size=1920,1080')
            
            try:
                # Use pre-installed chromedriver from Docker
                chromedriver_path = os.getenv('CHROMEDRIVER_PATH', '/usr/local/bin/chromedriver')
                if os.path.exists(chromedriver_path):
                    service = Service(chromedriver_path)
                    logger.info(f"Using chromedriver from: {chromedriver_path}")
                else:
                    # Fallback to system PATH
                    service = Service()
                    logger.info("Using chromedriver from PATH")
                
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
                logger.info("Browser initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize browser: {str(e)}")
                raise
    
    def _close_browser(self):
        """Close browser if open"""
        if self.driver:
            try:
                self.driver.quit()
                self.driver = None
                logger.info("Browser closed")
            except Exception as e:
                logger.warning(f"Error closing browser: {str(e)}")
    
    def get_quiz_content(self, url: str) -> str:
        """
        Fetch quiz page and extract content using headless browser
        Handles JavaScript-rendered content
        """
        try:
            self._init_browser()
            
            logger.info(f"Fetching quiz from: {url}")
            self.driver.get(url)
            
            # Wait for JavaScript to execute and content to load
            time.sleep(3)
            
            # Try to wait for specific elements
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
            except:
                pass
            
            # Get page content
            page_content = self.driver.find_element(By.TAG_NAME, "body").text
            
            # Also get HTML for better parsing
            html_content = self.driver.page_source
            
            logger.info(f"Retrieved page content ({len(page_content)} chars)")
            
            return page_content
            
        except Exception as e:
            logger.error(f"Error fetching quiz content: {str(e)}")
            raise
    
    def download_file(self, url: str) -> bytes:
        """Download file from URL"""
        try:
            logger.info(f"Downloading file from: {url}")
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            logger.info(f"File downloaded successfully ({len(response.content)} bytes)")
            return response.content
        except Exception as e:
            logger.error(f"Error downloading file: {str(e)}")
            raise
    
    def parse_pdf(self, pdf_content: bytes) -> str:
        """Extract text from PDF"""
        try:
            pdf_file = BytesIO(pdf_content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            text = ""
            for page_num, page in enumerate(pdf_reader.pages):
                text += f"\n--- Page {page_num + 1} ---\n"
                text += page.extract_text()
            
            logger.info(f"Extracted text from PDF ({len(text)} chars)")
            return text
            
        except Exception as e:
            logger.error(f"Error parsing PDF: {str(e)}")
            raise
    
    def analyze_with_llm(self, question: str, context: str = "") -> Dict[str, Any]:
        """
        Use LLM to analyze question and determine solution approach
        """
        try:
            prompt = f"""You are an expert data analyst helping solve a quiz question.

Question:
{question}

Additional Context:
{context}

Analyze this question and provide:
1. What type of task is this? (scraping, data analysis, calculation, visualization, etc.)
2. What steps are needed to solve it?
3. What is the expected answer format? (number, string, boolean, JSON, base64 image, etc.)
4. If calculation/analysis is needed, perform it step by step

Provide your analysis in a clear, structured format."""

            logger.info("Sending question to LLM for analysis")
            response = self.model.generate_content(prompt)
            
            return {
                'analysis': response.text,
                'success': True
            }
            
        except Exception as e:
            logger.error(f"LLM analysis error: {str(e)}")
            return {
                'analysis': '',
                'success': False,
                'error': str(e)
            }
    
    def solve_with_llm(self, question: str, context: str = "", data: str = "") -> Any:
        """
        Use LLM to solve the question and generate answer
        """
        try:
            prompt = f"""You are solving a data analysis quiz question. Provide ONLY the final answer in the exact format requested.

Question:
{question}

Context:
{context}

Data:
{data}

Rules:
- If asked for a number, provide ONLY the number (no units, no explanation)
- If asked for a string, provide ONLY the string
- If asked for a boolean, provide ONLY true or false
- If asked for JSON, provide ONLY valid JSON
- Do NOT include explanations, just the answer

Answer:"""

            logger.info("Generating answer with LLM")
            response = self.model.generate_content(prompt)
            answer_text = response.text.strip()
            
            # Try to parse as appropriate type
            answer = self._parse_answer(answer_text, question)
            
            logger.info(f"Generated answer: {answer}")
            return answer
            
        except Exception as e:
            logger.error(f"Error solving with LLM: {str(e)}")
            raise
    
    def _parse_answer(self, answer_text: str, question: str) -> Any:
        """Parse answer text into appropriate type"""
        
        # Clean the answer
        answer_text = answer_text.strip()
        
        # Remove markdown code blocks if present
        if answer_text.startswith('```'):
            lines = answer_text.split('\n')
            answer_text = '\n'.join(lines[1:-1] if len(lines) > 2 else lines[1:])
            answer_text = answer_text.strip()
        
        # Try to determine type from question
        question_lower = question.lower()
        
        # Boolean
        if 'true or false' in question_lower or 'yes or no' in question_lower:
            if 'true' in answer_text.lower() or 'yes' in answer_text.lower():
                return True
            return False
        
        # Number
        if any(word in question_lower for word in ['sum', 'count', 'total', 'average', 'mean', 'how many']):
            # Extract number from text
            numbers = re.findall(r'-?\d+\.?\d*', answer_text)
            if numbers:
                num = numbers[0]
                return int(num) if '.' not in num else float(num)
        
        # Try JSON
        if answer_text.startswith('{') or answer_text.startswith('['):
            try:
                import json
                return json.loads(answer_text)
            except:
                pass
        
        # Default to string
        return answer_text
    
    def create_visualization(self, data: pd.DataFrame, viz_type: str = 'bar') -> str:
        """
        Create visualization and return as base64 encoded image
        """
        try:
            plt.figure(figsize=(10, 6))
            
            if viz_type == 'bar':
                data.plot(kind='bar')
            elif viz_type == 'line':
                data.plot(kind='line')
            elif viz_type == 'scatter':
                plt.scatter(data.iloc[:, 0], data.iloc[:, 1])
            else:
                data.plot()
            
            plt.tight_layout()
            
            # Save to buffer
            buffer = BytesIO()
            plt.savefig(buffer, format='png', dpi=150)
            buffer.seek(0)
            plt.close()
            
            # Encode as base64
            img_base64 = base64.b64encode(buffer.read()).decode('utf-8')
            img_uri = f"data:image/png;base64,{img_base64}"
            
            logger.info("Visualization created successfully")
            return img_uri
            
        except Exception as e:
            logger.error(f"Error creating visualization: {str(e)}")
            raise
    
    def submit_answer(self, submit_url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Submit answer to the specified endpoint
        """
        try:
            logger.info(f"Submitting answer to: {submit_url}")
            logger.info(f"Payload: {payload}")
            
            response = requests.post(
                submit_url,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=30
            )
            
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Submission response: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Error submitting answer: {str(e)}")
            raise
    
    def solve_quiz_chain(self, email: str, secret: str, initial_url: str, 
                        timeout_minutes: int = 3, start_time: datetime = None) -> Dict[str, Any]:
        """
        Solve a chain of quiz questions with timeout
        """
        if start_time is None:
            start_time = datetime.now()
        
        deadline = start_time + timedelta(minutes=timeout_minutes)
        
        results = []
        current_url = initial_url
        attempt = 0
        
        try:
            while current_url and datetime.now() < deadline:
                attempt += 1
                logger.info(f"\n--- Attempt {attempt}: Solving {current_url} ---")
                
                # Get quiz content
                quiz_content = self.get_quiz_content(current_url)
                
                # Analyze with LLM
                analysis = self.analyze_with_llm(quiz_content)
                
                # Extract submit URL from content
                submit_url_match = re.search(r'(https?://[^\s<>"]+/submit[^\s<>"]*)', quiz_content)
                if not submit_url_match:
                    logger.error("Could not find submit URL in quiz content")
                    break
                
                submit_url = submit_url_match.group(1)
                
                # Check if file download is needed
                file_match = re.search(r'href="([^"]+\.(pdf|csv|json|xlsx))"', quiz_content)
                additional_data = ""
                
                if file_match:
                    file_url = file_match.group(1)
                    if not file_url.startswith('http'):
                        # Make absolute URL
                        base_url = '/'.join(current_url.split('/')[:3])
                        file_url = base_url + file_url if file_url.startswith('/') else base_url + '/' + file_url
                    
                    file_content = self.download_file(file_url)
                    
                    if file_url.endswith('.pdf'):
                        additional_data = self.parse_pdf(file_content)
                    else:
                        additional_data = file_content.decode('utf-8', errors='ignore')
                
                # Solve with LLM
                answer = self.solve_with_llm(quiz_content, analysis.get('analysis', ''), additional_data)
                
                # Submit answer
                payload = {
                    'email': email,
                    'secret': secret,
                    'url': current_url,
                    'answer': answer
                }
                
                submission_result = self.submit_answer(submit_url, payload)
                
                results.append({
                    'url': current_url,
                    'answer': answer,
                    'correct': submission_result.get('correct', False),
                    'reason': submission_result.get('reason'),
                    'attempt': attempt
                })
                
                # Check if correct and get next URL
                if submission_result.get('correct'):
                    logger.info("✓ Answer correct!")
                    current_url = submission_result.get('url')
                else:
                    logger.warning(f"✗ Answer incorrect: {submission_result.get('reason')}")
                    # Check if we have time for retry
                    if datetime.now() < deadline - timedelta(seconds=30):
                        logger.info("Attempting retry with refined approach")
                        continue
                    else:
                        # Move to next URL if provided
                        current_url = submission_result.get('url')
                
                # Small delay between requests
                time.sleep(1)
            
            return {
                'success': True,
                'attempts': attempt,
                'results': results
            }
            
        except Exception as e:
            logger.error(f"Error in quiz chain: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'attempts': attempt,
                'results': results
            }
        
        finally:
            self._close_browser()
