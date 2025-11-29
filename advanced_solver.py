"""
Advanced quiz solver with enhanced capabilities
Handles complex data analysis, visualization, and multi-step reasoning
"""

import json
import re
from typing import Any, Dict, List
import pandas as pd
import numpy as np
from quiz_solver import QuizSolver
import logging

logger = logging.getLogger(__name__)


class AdvancedQuizSolver(QuizSolver):
    """
    Extended quiz solver with advanced analysis capabilities
    """
    
    def extract_table_from_text(self, text: str) -> pd.DataFrame:
        """Extract tabular data from text"""
        try:
            # Try to find table-like structures
            lines = text.split('\n')
            table_lines = []
            
            for line in lines:
                # Look for lines with multiple columns (separated by tabs, spaces, or |)
                if '\t' in line or '|' in line or len(line.split()) > 2:
                    table_lines.append(line)
            
            if not table_lines:
                return None
            
            # Parse table
            if '|' in table_lines[0]:
                # Markdown-style table
                data = []
                for line in table_lines:
                    if '---' not in line:
                        cols = [col.strip() for col in line.split('|') if col.strip()]
                        data.append(cols)
                
                if len(data) > 1:
                    df = pd.DataFrame(data[1:], columns=data[0])
                    return df
            
            # Try reading as CSV-like
            from io import StringIO
            df = pd.read_csv(StringIO('\n'.join(table_lines)), sep=r'\s+')
            return df
            
        except Exception as e:
            logger.warning(f"Could not extract table: {str(e)}")
            return None
    
    def analyze_data_with_llm(self, question: str, data: pd.DataFrame) -> Any:
        """
        Use LLM to analyze DataFrame and answer question
        """
        try:
            # Convert DataFrame to string representation
            data_str = data.to_string()
            data_summary = f"""
Data shape: {data.shape}
Columns: {list(data.columns)}
First few rows:
{data.head().to_string()}

Data types:
{data.dtypes.to_string()}

Basic statistics:
{data.describe().to_string()}
"""
            
            prompt = f"""You are a data analyst. Answer this question about the data provided.

Question: {question}

Data Summary:
{data_summary}

Full Data:
{data_str}

Provide ONLY the final answer in the format requested by the question. No explanation.

Answer:"""
            
            response = self.model.generate_content(prompt)
            answer = self._parse_answer(response.text.strip(), question)
            
            return answer
            
        except Exception as e:
            logger.error(f"Error in data analysis: {str(e)}")
            raise
    
    def handle_calculation_question(self, question: str, data_text: str) -> Any:
        """
        Handle questions requiring calculations
        """
        try:
            # Extract numbers from data
            numbers = re.findall(r'-?\d+\.?\d*', data_text)
            numbers = [float(n) for n in numbers]
            
            question_lower = question.lower()
            
            # Determine operation
            if 'sum' in question_lower or 'total' in question_lower:
                return sum(numbers)
            elif 'average' in question_lower or 'mean' in question_lower:
                return np.mean(numbers)
            elif 'maximum' in question_lower or 'max' in question_lower:
                return max(numbers)
            elif 'minimum' in question_lower or 'min' in question_lower:
                return min(numbers)
            elif 'count' in question_lower:
                return len(numbers)
            elif 'median' in question_lower:
                return np.median(numbers)
            else:
                # Use LLM for complex calculations
                return self.solve_with_llm(question, "", data_text)
                
        except Exception as e:
            logger.error(f"Error in calculation: {str(e)}")
            raise
    
    def handle_visualization_question(self, question: str, data: pd.DataFrame) -> str:
        """
        Create visualization based on question
        """
        try:
            question_lower = question.lower()
            
            # Determine chart type from question
            if 'bar chart' in question_lower or 'bar graph' in question_lower:
                viz_type = 'bar'
            elif 'line chart' in question_lower or 'line graph' in question_lower:
                viz_type = 'line'
            elif 'scatter' in question_lower:
                viz_type = 'scatter'
            elif 'pie' in question_lower:
                viz_type = 'pie'
            else:
                viz_type = 'bar'  # Default
            
            # Create visualization
            return self.create_visualization(data, viz_type)
            
        except Exception as e:
            logger.error(f"Error creating visualization: {str(e)}")
            raise
    
    def solve_complex_quiz(self, email: str, secret: str, url: str) -> Dict[str, Any]:
        """
        Solve a single complex quiz with enhanced reasoning
        """
        try:
            # Get quiz content
            quiz_content = self.get_quiz_content(url)
            
            # Extract submit URL
            submit_url_match = re.search(r'(https?://[^\s<>"]+/submit[^\s<>"]*)', quiz_content)
            if not submit_url_match:
                raise ValueError("Could not find submit URL")
            
            submit_url = submit_url_match.group(1)
            
            # Check for file downloads
            additional_data = ""
            data_df = None
            
            file_match = re.search(r'href="([^"]+\.(pdf|csv|json|xlsx))"', quiz_content)
            if file_match:
                file_url = file_match.group(1)
                if not file_url.startswith('http'):
                    base_url = '/'.join(url.split('/')[:3])
                    file_url = base_url + file_url if file_url.startswith('/') else base_url + '/' + file_url
                
                file_content = self.download_file(file_url)
                
                if file_url.endswith('.pdf'):
                    additional_data = self.parse_pdf(file_content)
                    # Try to extract table from PDF text
                    data_df = self.extract_table_from_text(additional_data)
                
                elif file_url.endswith('.csv'):
                    from io import StringIO
                    additional_data = file_content.decode('utf-8')
                    data_df = pd.read_csv(StringIO(additional_data))
                
                elif file_url.endswith('.json'):
                    additional_data = file_content.decode('utf-8')
                    data = json.loads(additional_data)
                    if isinstance(data, list):
                        data_df = pd.DataFrame(data)
                
                elif file_url.endswith('.xlsx'):
                    from io import BytesIO
                    data_df = pd.read_excel(BytesIO(file_content))
                    additional_data = data_df.to_string()
            
            # Determine question type and solve accordingly
            question_lower = quiz_content.lower()
            
            if data_df is not None and ('sum' in question_lower or 'average' in question_lower or 'count' in question_lower):
                # Data analysis question
                answer = self.analyze_data_with_llm(quiz_content, data_df)
            
            elif 'chart' in question_lower or 'graph' in question_lower or 'visuali' in question_lower:
                # Visualization question
                if data_df is not None:
                    answer = self.handle_visualization_question(quiz_content, data_df)
                else:
                    answer = self.solve_with_llm(quiz_content, "", additional_data)
            
            elif any(word in question_lower for word in ['calculate', 'compute', 'sum', 'total']):
                # Calculation question
                answer = self.handle_calculation_question(quiz_content, additional_data)
            
            else:
                # General question - use LLM
                answer = self.solve_with_llm(quiz_content, "", additional_data)
            
            # Submit answer
            payload = {
                'email': email,
                'secret': secret,
                'url': url,
                'answer': answer
            }
            
            result = self.submit_answer(submit_url, payload)
            
            return {
                'success': True,
                'answer': answer,
                'result': result
            }
            
        except Exception as e:
            logger.error(f"Error solving quiz: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
