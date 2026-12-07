from config import HOST, PORT, HTTPS, DEBUG

from src.flask_backend_sample import app


app.run(
    host = HOST or None,
    port = PORT or 5000,
    ssl_context = 'adhoc' if HTTPS else None,
    debug = DEBUG
)