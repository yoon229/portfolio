"""Local server for YOON ARCHIVE with automatic asset scanning & HTTP Range video streaming."""

from __future__ import annotations

import functools
import http.server
import mimetypes
import os
import re
import socketserver
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_assets  # noqa: E402

mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("video/mp4", ".mp4")
mimetypes.add_type("application/javascript", ".js")


class RangeHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP handler supporting byte-range requests so video seeking/streaming works smoothly."""

    def send_head(self):
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            return super().send_head()

        range_header = self.headers.get("Range")
        if not range_header:
            return super().send_head()

        try:
            f = open(path, "rb")
        except OSError:
            self.send_error(404, "File not found")
            return None

        try:
            fs = os.fstat(f.fileno())
            size = fs.st_size
            match = re.match(r"bytes=(\d*)-(\d*)", range_header)
            if not match:
                f.close()
                return super().send_head()

            start_str, end_str = match.groups()
            start = int(start_str) if start_str else 0
            end = int(end_str) if end_str else size - 1
            if start >= size or end < start:
                f.close()
                self.send_error(416, "Requested Range Not Satisfiable")
                return None
            end = min(end, size - 1)
            length = end - start + 1

            ctype = self.guess_type(path)
            self.send_response(206)
            self.send_header("Content-type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Last-Modified", self.date_time_string(fs.st_mtime))
            self.end_headers()
            f.seek(start)
            self._range_remaining = length
            return f
        except Exception:
            f.close()
            raise

    def copyfile(self, source, outputfile):
        remaining = getattr(self, "_range_remaining", None)
        if remaining is None:
            return super().copyfile(source, outputfile)

        buf_size = 64 * 1024
        while remaining > 0:
            chunk = source.read(min(buf_size, remaining))
            if not chunk:
                break
            outputfile.write(chunk)
            remaining -= len(chunk)
        self._range_remaining = None

    def log_message(self, format, *args):
        # Keep console output clean
        pass


class ThreadingTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4173
    print("[YOON ARCHIVE] Scanning assets/ folder...")
    sync_assets.sync()

    handler = functools.partial(RangeHTTPRequestHandler, directory=str(ROOT))
    with ThreadingTCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"[YOON ARCHIVE] Serving at http://127.0.0.1:{port}/")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
