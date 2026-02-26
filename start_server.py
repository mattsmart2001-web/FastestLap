#!/usr/bin/env python3
"""
Simple HTTP server for FastestLap
Run this to serve the overlay in OBS without CORS issues
"""

import http.server
import socketserver
import os
import webbrowser
from pathlib import Path

# Configuration
PORT = 3000
HOST = 'localhost'

# Change to script directory
os.chdir(Path(__file__).parent)

class CustomHandler(http.server.SimpleHTTPRequestHandler):
    """Custom handler with better CORS support"""

    def end_headers(self):
        # Add CORS headers
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        super().end_headers()

    def log_message(self, format, *args):
        # Cleaner logging
        print(f"[{self.log_date_time_string()}] {format % args}")

def main():
    print("=" * 60)
    print("🏎  FastestLap Server")
    print("=" * 60)
    print(f"\n✅ Server starting on http://{HOST}:{PORT}")
    print(f"📁 Serving files from: {os.getcwd()}")
    print("\n📖 Instructions:")
    print(f"   1. OBS Browser Source: http://{HOST}:{PORT}/public/overlay.html")
    print(f"   2. StreamerBot actions read/write the data/ folder")
    print(f"\n⏹️  Press Ctrl+C to stop the server\n")
    print("=" * 60 + "\n")

    # Create server
    with socketserver.TCPServer((HOST, PORT), CustomHandler) as httpd:
        # Open browser automatically
        try:
            webbrowser.open(f'http://{HOST}:{PORT}/public/overlay.html')
            print(f"🌐 Browser opened automatically\n")
        except:
            print(f"⚠️  Could not open browser automatically")
            print(f"   Please open: http://{HOST}:{PORT}/public/overlay.html\n")

        # Serve forever
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n\n🛑 Server stopped")
            print("=" * 60)

if __name__ == "__main__":
    main()
