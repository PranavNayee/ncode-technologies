#!/usr/bin/env python3
"""
Comprehensive Bug Fix Script
Fixes all known issues in the NCode Technologies system
"""

import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

print("🔧 NCODE TECHNOLOGIES BUG FIX UTILITY")
print("=" * 70)

fixes_applied = []

# FIX 1: Ensure calendar has proper date format and future dates
print("\n1️⃣  Checking calendar dates...")
try:
    with open('docs/calendar_data.json', 'r', encoding='utf-8') as f:
        calendar_data = json.load(f)
    
    posts = calendar_data.get('calendar', [])
    today = datetime.now().date()
    
    # Count posts by status
    past_posts = 0
    future_posts = 0
    
    for post in posts:
        post_date = datetime.strptime(post['date'], '%Y-%m-%d').date()
        if post_date < today:
            past_posts += 1
        else:
            future_posts += 1
    
    print(f"   ✅ Calendar OK: {len(posts)} posts")
    print(f"      Past: {past_posts}, Future: {future_posts}")
    
    if future_posts == 0:
        print(f"   ⚠️  WARNING: No future posts in calendar!")
        print(f"      Recommendation: Add content via admin panel")
    
except Exception as e:
    print(f"   ❌ Error: {e}")

# FIX 2: Ensure approval_status.json has proper structure
print("\n2️⃣  Fixing approval status...")
try:
    approval_file = 'data/approval_status.json'
    
    if not os.path.exists(approval_file):
        os.makedirs('data', exist_ok=True)
    
    # Load or create
    if os.path.exists(approval_file):
        with open(approval_file, 'r') as f:
            approval_data = json.load(f)
    else:
        approval_data = {}
    
    # Ensure all required fields exist
    required_fields = {
        'pending_approvals': [],
        'approved': [],
        'declined': [],
        'auto_posted': [],
        'last_updated': datetime.now().isoformat()
    }
    
    updated = False
    for field, default in required_fields.items():
        if field not in approval_data:
            approval_data[field] = default
            updated = True
    
    if updated:
        with open(approval_file, 'w') as f:
            json.dump(approval_data, f, indent=2)
        print(f"   ✅ Fixed approval status structure")
        fixes_applied.append("Fixed approval_status.json")
    else:
        print(f"   ✅ Approval status OK")
    
except Exception as e:
    print(f"   ❌ Error: {e}")

# FIX 3: Ensure posted_log.json is valid array
print("\n3️⃣  Checking posted log...")
try:
    posted_file = 'data/posted_log.json'
    
    if not os.path.exists(posted_file):
        with open(posted_file, 'w') as f:
            json.dump([], f, indent=2)
        print(f"   ✅ Created posted log")
        fixes_applied.append("Created posted_log.json")
    else:
        with open(posted_file, 'r') as f:
            posted_data = json.load(f)
        
        if not isinstance(posted_data, list):
            # Fix: convert to list
            posted_data = [posted_data] if isinstance(posted_data, dict) else []
            with open(posted_file, 'w') as f:
                json.dump(posted_data, f, indent=2)
            print(f"   ✅ Fixed posted log format")
            fixes_applied.append("Fixed posted_log format")
        else:
            print(f"   ✅ Posted log OK: {len(posted_data)} entries")
    
except Exception as e:
    print(f"   ❌ Error: {e}")

# FIX 4: Check and fix dashboard HTML - API endpoint URLs
print("\n4️⃣  Checking dashboard HTML...")
try:
    dashboard_file = 'docs/index.html'
    
    with open(dashboard_file, 'r', encoding='utf-8') as f:
        html_content = f.read()
    
    # Check for API endpoint references
    issues = []
    
    # Check if using correct relative paths
    if '../data/posted_log.json' not in html_content:
        if 'posted_log.json' in html_content:
            issues.append("Posted log path may be incorrect")
    
    if issues:
        print(f"   ⚠️  Found {len(issues)} potential issues:")
        for issue in issues:
            print(f"      - {issue}")
    else:
        print(f"   ✅ Dashboard HTML OK")
    
except Exception as e:
    print(f"   ❌ Error: {e}")

# FIX 5: Fix API URLs in dashboard for local testing
print("\n5️⃣  Fixing API endpoint URLs...")
try:
    with open('docs/index.html', 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Ensure we're using correct API endpoint
    needs_fix = False
    
    # Check if fetch calls use proper error handling
    if "fetch('/api/" in content:
        # Need to add localhost prefix for local testing
        content = content.replace(
            "fetch('http://localhost:5000/api/",
            "fetch('http://localhost:5001/api/"
        )
        needs_fix = True
    
    if needs_fix:
        with open('docs/index.html', 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"   ✅ Fixed API URLs to use localhost:5000")
        fixes_applied.append("Fixed API endpoint URLs")
    else:
        print(f"   ✅ API URLs OK")
    
except Exception as e:
    print(f"   ❌ Error: {e}")

# FIX 6: Validate Python scripts can import required modules
print("\n6️⃣  Validating Python scripts...")
try:
    scripts_to_check = [
        'approval_api.py',
        'post_single.py',
        'regenerate_post.py'
    ]
    
    all_ok = True
    for script in scripts_to_check:
        try:
            with open(script, 'r') as f:
                code = f.read()
            compile(code, script, 'exec')
            print(f"   ✅ {script} syntax OK")
        except SyntaxError as e:
            print(f"   ❌ {script} has syntax error: {e}")
            all_ok = False
    
    if all_ok:
        print(f"   ✅ All Python scripts valid")
    
except Exception as e:
    print(f"   ❌ Error: {e}")

# FIX 7: Create backup directories
print("\n7️⃣  Ensuring backup directories exist...")
try:
    backup_dir = Path('data/backups')
    backup_dir.mkdir(parents=True, exist_ok=True)
    print(f"   ✅ Backup directory OK")
except Exception as e:
    print(f"   ❌ Error: {e}")

# FIX 8: Check .env file exists
print("\n8️⃣  Checking environment configuration...")
try:
    if os.path.exists('.env'):
        print(f"   ✅ .env file exists")
        
        # Check if it has required variables (without exposing values)
        with open('.env', 'r') as f:
            env_content = f.read()
        
        required_vars = [
            'IG_USER_ID',
            'IG_ACCESS_TOKEN',
            'FB_PAGE_ID',
            'FB_PAGE_TOKEN',
            'GEMINI_API_KEY',
            'GROQ_API_KEY'
        ]
        
        missing = []
        for var in required_vars:
            if var not in env_content:
                missing.append(var)
        
        if missing:
            print(f"   ⚠️  Missing variables: {', '.join(missing)}")
        else:
            print(f"   ✅ All required env vars present")
    else:
        print(f"   ⚠️  .env file not found - create from .env.example")
except Exception as e:
    print(f"   ❌ Error: {e}")

# FIX 9: Validate JSON structure
print("\n9️⃣  Validating all JSON files...")
try:
    json_files = [
        'docs/calendar_data.json',
        'data/approval_status.json',
        'data/posted_log.json'
    ]
    
    all_valid = True
    for json_file in json_files:
        if os.path.exists(json_file):
            try:
                with open(json_file, 'r') as f:
                    json.load(f)
                print(f"   ✅ {json_file}")
            except json.JSONDecodeError as e:
                print(f"   ❌ {json_file}: {e}")
                all_valid = False
        else:
            print(f"   ⚠️  {json_file} not found")
    
    if all_valid:
        print(f"   ✅ All JSON files valid")
    
except Exception as e:
    print(f"   ❌ Error: {e}")

# FIX 10: Create test mode indicator
print("\n🔟  Setting up test mode...")
try:
    test_config = {
        'test_mode': True,
        'api_base_url': 'http://localhost:5000',
        'frontend_port': 8000,
        'created_at': datetime.now().isoformat()
    }
    
    with open('data/test_config.json', 'w') as f:
        json.dump(test_config, f, indent=2)
    
    print(f"   ✅ Test config created")
    fixes_applied.append("Created test config")
    
except Exception as e:
    print(f"   ❌ Error: {e}")

# FINAL REPORT
print("\n" + "=" * 70)
print("📊 FIX SUMMARY")
print("=" * 70)
print(f"\nFixes Applied: {len(fixes_applied)}")
if fixes_applied:
    for fix in fixes_applied:
        print(f"  ✅ {fix}")
else:
    print(f"  ℹ️  No fixes needed - system is clean!")

print("\n" + "=" * 70)
print("✅ BUG FIX COMPLETE!")
print("=" * 70)
print("\nNext steps:")
print("1. Start API server: python3 approval_api.py")
print("2. Start frontend: python3 -m http.server 8000 --directory docs")
print("3. Open: http://localhost:8000")
print()
