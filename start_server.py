#!/usr/bin/env python3
"""
Helper script to start the server on an available port
"""
import socket
import subprocess
import sys

def find_free_port(start_port=5001, max_attempts=10):
    """Find a free port starting from start_port"""
    for i in range(max_attempts):
        port = start_port + i
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(('127.0.0.1', port))
            sock.close()
            return port
        except OSError:
            continue
    return None

def main():
    # Try to find a free port
    port = find_free_port(5001)
    
    if port is None:
        print("ERROR: Could not find a free port. Please close some applications.")
        sys.exit(1)
    
    print(f"Starting server on port {port}...")
    print(f"API Documentation: http://localhost:{port}/docs")
    print(f"\nTo use a specific port, run: python app.py <port_number>")
    print("Press Ctrl+C to stop the server\n")
    
    # Import and run the app
    import uvicorn
    from app import app
    
    uvicorn.run(app, host='127.0.0.1', port=port)

if __name__ == '__main__':
    main()



