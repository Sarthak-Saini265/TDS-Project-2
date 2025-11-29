"""
Flask API Endpoint for LLM Analysis Quiz
Receives quiz tasks and solves them using AI
"""

import os
import json
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
from dotenv import load_dotenv
from quiz_solver import QuizSolver
import threading
import logging

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Load configuration
EMAIL = os.getenv('EMAIL')
SECRET = os.getenv('SECRET')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
AIPIPE_TOKEN = os.getenv('AIPIPE_TOKEN')
USE_AIPIPE = os.getenv('USE_AIPIPE', 'true').lower() == 'true'

# Initialize quiz solver
if USE_AIPIPE and AIPIPE_TOKEN:
    logger.info("Initializing with AIpipe")
    quiz_solver = QuizSolver(
        api_key=GEMINI_API_KEY,  # Fallback
        use_aipipe=True,
        aipipe_token=AIPIPE_TOKEN
    )
else:
    logger.info("Initializing with Gemini")
    quiz_solver = QuizSolver(api_key=GEMINI_API_KEY)

# Track ongoing quizzes to prevent timeouts
quiz_tasks = {}


def solve_quiz_async(email, secret, url, task_id):
    """
    Solve quiz asynchronously with 3-minute timeout
    """
    try:
        start_time = datetime.now()
        logger.info(f"Starting quiz task {task_id} for URL: {url}")
        
        result = quiz_solver.solve_quiz_chain(
            email=email,
            secret=secret,
            initial_url=url,
            timeout_minutes=3,
            start_time=start_time
        )
        
        quiz_tasks[task_id] = {
            'status': 'completed',
            'result': result,
            'completed_at': datetime.now()
        }
        
        logger.info(f"Quiz task {task_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Quiz task {task_id} failed: {str(e)}")
        quiz_tasks[task_id] = {
            'status': 'failed',
            'error': str(e),
            'completed_at': datetime.now()
        }


@app.route('/', methods=['GET'])
def home():
    """Health check endpoint"""
    return jsonify({
        'status': 'active',
        'service': 'LLM Analysis Quiz Solver',
        'timestamp': datetime.now().isoformat()
    }), 200


@app.route('/quiz', methods=['POST'])
def quiz_endpoint():
    """
    Main quiz endpoint that receives tasks
    
    Expected payload:
    {
        "email": "student@example.com",
        "secret": "student_secret",
        "url": "https://example.com/quiz-123"
    }
    
    Returns:
    - 200: Valid request, quiz solving started
    - 400: Invalid JSON payload
    - 403: Invalid secret
    """
    
    # Validate JSON payload
    try:
        data = request.get_json(force=True)
    except Exception as e:
        logger.warning(f"Invalid JSON received: {str(e)}")
        return jsonify({
            'error': 'Invalid JSON payload',
            'message': str(e)
        }), 400
    
    # Extract required fields
    email = data.get('email')
    secret = data.get('secret')
    url = data.get('url')
    
    # Validate required fields
    if not all([email, secret, url]):
        logger.warning(f"Missing required fields in request")
        return jsonify({
            'error': 'Missing required fields',
            'required': ['email', 'secret', 'url']
        }), 400
    
    # Verify secret
    if secret != SECRET:
        logger.warning(f"Invalid secret provided for email: {email}")
        return jsonify({
            'error': 'Invalid secret',
            'message': 'The provided secret does not match'
        }), 403
    
    # Verify email matches
    if email != EMAIL:
        logger.warning(f"Email mismatch: expected {EMAIL}, got {email}")
        return jsonify({
            'error': 'Invalid email',
            'message': 'The provided email does not match'
        }), 403
    
    # Generate task ID
    task_id = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{url.split('/')[-1]}"
    
    # Start solving quiz in background thread
    quiz_tasks[task_id] = {
        'status': 'processing',
        'started_at': datetime.now(),
        'url': url
    }
    
    thread = threading.Thread(
        target=solve_quiz_async,
        args=(email, secret, url, task_id)
    )
    thread.daemon = True
    thread.start()
    
    logger.info(f"Quiz task {task_id} accepted and processing started")
    
    return jsonify({
        'status': 'accepted',
        'message': 'Quiz solving in progress',
        'task_id': task_id,
        'url': url
    }), 200


@app.route('/status/<task_id>', methods=['GET'])
def get_status(task_id):
    """Check status of a quiz task"""
    if task_id not in quiz_tasks:
        return jsonify({
            'error': 'Task not found'
        }), 404
    
    return jsonify(quiz_tasks[task_id]), 200


@app.route('/test', methods=['POST'])
def test_endpoint():
    """
    Test endpoint for development
    Accepts the demo payload for testing
    """
    try:
        data = request.get_json(force=True)
        email = data.get('email')
        secret = data.get('secret')
        url = data.get('url')
        
        logger.info(f"Test endpoint called with URL: {url}")
        
        return jsonify({
            'status': 'test_mode',
            'received': {
                'email': email,
                'url': url
            },
            'message': 'Test endpoint working correctly'
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 400


if __name__ == '__main__':
    # Verify environment variables are set
    if not all([EMAIL, SECRET]):
        logger.error("Missing required environment variables!")
        logger.error("Please set EMAIL and SECRET in .env file")
        exit(1)
    
    if not (GEMINI_API_KEY or AIPIPE_TOKEN):
        logger.error("Missing LLM API configuration!")
        logger.error("Please set either GEMINI_API_KEY or AIPIPE_TOKEN in .env file")
        exit(1)
    
    logger.info("Starting LLM Analysis Quiz Solver API")
    logger.info(f"Configured for email: {EMAIL}")
    
    # Run Flask app
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
