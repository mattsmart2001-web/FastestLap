#!/usr/bin/env python3
"""
FastestLap — simple file server.
No dependencies, no pip install. Just Python.
"""

import http.server
import socketserver
import os
from pathlib import Path

PORT = 3000

os.chdir(Path(__file__).parent)

class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        super().end_headers()
    def log_message(self, fmt, *args):
        pass  # silent

print('=' * 50)
print('  FastestLap  |  Racing IQ Overlay')
print('=' * 50)
print(f'\n  Server:  http://localhost:{PORT}')
print(f'  Overlay: http://localhost:{PORT}/public/overlay.html')
print(f'  Admin:   http://localhost:{PORT}/public/admin.html')
print('\n  Keep this window open while streaming.')
print('  Press Ctrl+C to stop.\n')
print('=' * 50 + '\n')

with socketserver.TCPServer(('', PORT), Handler) as httpd:
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\nServer stopped.')
