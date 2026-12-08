"""Local static prototype server with byte-range support for MP4 chapter seeking."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'docs'


class Handler(SimpleHTTPRequestHandler):
    def send_head(self):
        self._remaining = None
        path = Path(self.translate_path(self.path))
        value = self.headers.get('Range')
        if value and path.is_file():
            match = re.fullmatch(r'bytes=(\d+)-(\d*)', value)
            size = path.stat().st_size
            if match:
                start = int(match[1]); end = min(int(match[2]) if match[2] else size - 1, size - 1)
                if start >= size or end < start:
                    self.send_response(416); self.send_header('Content-Range', f'bytes */{size}'); self.end_headers(); return None
                source = path.open('rb'); source.seek(start); self._remaining = end - start + 1
                self.send_response(206); self.send_header('Content-Type', self.guess_type(str(path)))
                self.send_header('Content-Length', str(self._remaining)); self.send_header('Accept-Ranges', 'bytes')
                self.send_header('Content-Range', f'bytes {start}-{end}/{size}'); self.end_headers(); return source
        return super().send_head()

    def copyfile(self, source, outputfile):
        if self._remaining is None:
            return super().copyfile(source, outputfile)
        remaining = self._remaining
        while remaining:
            chunk = source.read(min(65536, remaining))
            if not chunk:
                break
            outputfile.write(chunk); remaining -= len(chunk)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8770)
    args = parser.parse_args()
    ThreadingHTTPServer(('127.0.0.1', args.port), partial(Handler, directory=str(ROOT))).serve_forever()
