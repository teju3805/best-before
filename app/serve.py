"""Run the app on this computer: python app/serve.py [port]"""
import functools, http.server, pathlib, sys, threading, webbrowser

class Handler(http.server.SimpleHTTPRequestHandler):
    # Set here because some Windows machines map .js to the wrong type
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".csv": "text/csv", ".json": "application/json"}
    def log_message(self, *a): pass

port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
site = pathlib.Path(__file__).resolve().parent / "site"
try:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=str(site)))
except OSError:
    sys.exit(f"Port {port} is already in use. Try: python app/serve.py {port + 1}")
url = f"http://127.0.0.1:{port}"
print(f"Best Before is running at {url}\nPress Ctrl+C to stop.", flush=True)
threading.Timer(0.5, webbrowser.open, [url]).start()
try: server.serve_forever()
except KeyboardInterrupt: print("\nStopped.")
