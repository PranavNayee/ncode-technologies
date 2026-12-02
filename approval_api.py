#!/usr/bin/env python3
"""
NCode Technologies Approval API
Handles post approvals, declines, regeneration, and auto-posting
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import json
import os
from datetime import datetime
import subprocess

app = Flask(__name__)
CORS(app)  # Enable CORS for GitHub Pages

# File paths
APPROVAL_FILE = 'data/approval_status.json'
CALENDAR_FILE = 'docs/calendar_data.json'
POSTED_LOG_FILE = 'data/posted_log.json'

def load_json(filepath):
    """Load JSON file"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def save_json(filepath, data):
    """Save JSON file"""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def _extract_posts(calendar_data):
    if isinstance(calendar_data, list):
        return calendar_data
    if isinstance(calendar_data, dict):
        return calendar_data.get('calendar', [])
    return []

@app.route('/api/status', methods=['GET'])
def get_status():
    """Get current approval status"""
    approval_data = load_json(APPROVAL_FILE)
    calendar_data = load_json(CALENDAR_FILE)
    posted_data = load_json(POSTED_LOG_FILE)
    
    return jsonify({
        'approval_status': approval_data,
        'total_posts': len(_extract_posts(calendar_data)),
        'posted_count': len(posted_data) if isinstance(posted_data, list) else 0,
        'status': 'ok'
    })

@app.route('/api/post', methods=['POST'])
def post_content():
    """
    Post content to social media
    Body: { "date": "2026-11-01", "source": "approved" or "auto" }
    """
    data = request.json
    date = data.get('date')
    source = data.get('source', 'manual')
    
    if not date:
        return jsonify({'error': 'Date is required'}), 400
    
    # Find the post
    calendar_data = load_json(CALENDAR_FILE)
    post = None
    for p in _extract_posts(calendar_data):
        if p.get('date') == date:
            post = p
            break
    
    if not post:
        return jsonify({'error': 'Post not found'}), 404
    
    try:
        # Call the posting script
        # Assuming you have a script that posts a single date
        result = subprocess.run(
            ['python3', 'post_single.py', date],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0:
            # Update approval status
            approval_data = load_json(APPROVAL_FILE)
            if source == 'approved':
                if date not in approval_data.get('approved', []):
                    approval_data.setdefault('approved', []).append(date)
            elif source == 'auto':
                if date not in approval_data.get('auto_posted', []):
                    approval_data.setdefault('auto_posted', []).append(date)
            
            # Remove from pending if exists
            if date in approval_data.get('pending_approvals', []):
                approval_data['pending_approvals'].remove(date)
            
            approval_data['last_updated'] = datetime.now().isoformat()
            save_json(APPROVAL_FILE, approval_data)
            
            return jsonify({
                'success': True,
                'message': f'Post published successfully ({source})',
                'date': date,
                'output': result.stdout
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Posting failed',
                'output': result.stderr
            }), 500
            
    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Posting timeout'}), 504
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/regenerate', methods=['POST'])
def regenerate_content():
    """
    Regenerate content with different creativity
    Body: { "date": "2026-11-01" }
    """
    data = request.json
    date = data.get('date')
    
    if not date:
        return jsonify({'error': 'Date is required'}), 400
    
    try:
        # Call the regeneration script
        result = subprocess.run(
            ['python3', 'regenerate_post.py', date],
            capture_output=True,
            text=True,
            timeout=120
        )
        
        if result.returncode == 0:
            # Update approval status
            approval_data = load_json(APPROVAL_FILE)
            if date not in approval_data.get('declined', []):
                approval_data.setdefault('declined', []).append(date)
            
            # Remove from pending
            if date in approval_data.get('pending_approvals', []):
                approval_data['pending_approvals'].remove(date)
            
            approval_data['last_updated'] = datetime.now().isoformat()
            save_json(APPROVAL_FILE, approval_data)
            
            return jsonify({
                'success': True,
                'message': 'Content regenerated successfully',
                'date': date,
                'output': result.stdout
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Regeneration failed',
                'output': result.stderr
            }), 500
            
    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Regeneration timeout'}), 504
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/approve', methods=['POST'])
def approve_post():
    """Mark post as approved (without posting)"""
    data = request.json
    date = data.get('date')
    
    if not date:
        return jsonify({'error': 'Date is required'}), 400
    
    approval_data = load_json(APPROVAL_FILE)
    if date not in approval_data.get('approved', []):
        approval_data.setdefault('approved', []).append(date)
    
    if date in approval_data.get('pending_approvals', []):
        approval_data['pending_approvals'].remove(date)
    
    approval_data['last_updated'] = datetime.now().isoformat()
    save_json(APPROVAL_FILE, approval_data)
    
    return jsonify({'success': True, 'message': 'Post approved'})

@app.route('/api/decline', methods=['POST'])
def decline_post():
    """Mark post as declined"""
    data = request.json
    date = data.get('date')
    
    if not date:
        return jsonify({'error': 'Date is required'}), 400
    
    approval_data = load_json(APPROVAL_FILE)
    if date not in approval_data.get('declined', []):
        approval_data.setdefault('declined', []).append(date)
    
    if date in approval_data.get('pending_approvals', []):
        approval_data['pending_approvals'].remove(date)
    
    approval_data['last_updated'] = datetime.now().isoformat()
    save_json(APPROVAL_FILE, approval_data)
    
    return jsonify({'success': True, 'message': 'Post declined'})

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()})

if __name__ == '__main__':
    # Create approval file if doesn't exist
    if not os.path.exists(APPROVAL_FILE):
        os.makedirs(os.path.dirname(APPROVAL_FILE), exist_ok=True)
        save_json(APPROVAL_FILE, {
            'pending_approvals': [],
            'approved': [],
            'declined': [],
            'auto_posted': [],
            'last_updated': datetime.now().isoformat()
        })
    
    # Use port 5001 to avoid conflict with macOS AirPlay on port 5000
    port = int(os.getenv('API_PORT', 5001))
    
    print("🚀 NCode Technologies Approval API Server")
    print("=" * 60)
    print(f"📡 Starting server on http://localhost:{port}")
    print(f"📂 Approval file: {APPROVAL_FILE}")
    print(f"📅 Calendar file: {CALENDAR_FILE}")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=port, debug=True)
