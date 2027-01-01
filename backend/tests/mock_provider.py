"""OpenAI-compatible fixture for isolated end-to-end tests only."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, value):
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/v1/models" and self.headers.get("Authorization") == "Bearer temporary-provider-key":
            self.reply(200, {"data": [{"id": "test-embedding"}]})
        else:
            self.reply(401, {"error": "unauthorized"})

    def do_POST(self):
        if self.path != "/v1/embeddings" or self.headers.get("Authorization") != "Bearer temporary-provider-key":
            self.reply(401, {"error": "unauthorized"})
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if body.get("model") != "test-embedding" or not isinstance(body.get("input"), list):
            self.reply(400, {"error": "bad request"})
            return
        self.reply(200, {"data": [{"index": i, "embedding": [0.1, 0.2, 0.3]} for i, _ in enumerate(body["input"])]})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8081), Handler).serve_forever()
