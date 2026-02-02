from waitress import serve
from app import app
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('waitress')
logger.setLevel(logging.INFO)

if __name__ == "__main__":
    print("Starting production server with Waitress...")
    print("Serving on http://0.0.0.0:8080")
    serve(app, host='0.0.0.0', port=8080)
