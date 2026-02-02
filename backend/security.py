from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

def setup_security(app):
    limiter = Limiter(
        get_remote_address,
        app=app,
        default_limits=["1000 per hour"]
    )

    @app.after_request
    def add_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    return limiter
