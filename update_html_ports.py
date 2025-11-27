#!/usr/bin/env python3
"""
Script to update port numbers in HTML files
Usage: python update_html_ports.py <port_number>
"""
import sys
import re

def update_port_in_file(filepath, old_port, new_port):
    """Update port number in a file"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Replace all occurrences of localhost:old_port with localhost:new_port
        pattern = f'localhost:{old_port}'
        replacement = f'localhost:{new_port}'
        new_content = content.replace(pattern, replacement)
        
        if new_content != content:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(new_content)
            print(f"✓ Updated {filepath}")
            return True
        else:
            print(f"  No changes needed in {filepath}")
            return False
    except Exception as e:
        print(f"✗ Error updating {filepath}: {e}")
        return False

def main():
    if len(sys.argv) < 2:
        print("Usage: python update_html_ports.py <port_number>")
        print("Example: python update_html_ports.py 5001")
        sys.exit(1)
    
    new_port = sys.argv[1]
    
    # List of HTML files to update
    html_files = ['registration.html', 'login.html']
    
    print(f"Updating HTML files to use port {new_port}...\n")
    
    updated = False
    for file in html_files:
        # Try to find current port (common ports)
        for old_port in ['5000', '5001', '8000', '3000', '8080']:
            if update_port_in_file(file, old_port, new_port):
                updated = True
                break
    
    if updated:
        print(f"\n✓ All HTML files updated to use port {new_port}")
    else:
        print(f"\n⚠ No port numbers found to update. Files may already use port {new_port}")

if __name__ == '__main__':
    main()



