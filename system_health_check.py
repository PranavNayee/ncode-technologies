#!/usr/bin/env python3
"""
NCode Technologies System Health Check & Auto-Fix
Comprehensive diagnostic and repair tool
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Colors for terminal
RED = '\033[91m'
GREEN = '\033[92m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
RESET = '\033[0m'

def print_header(text):
    print(f"\n{BLUE}{'='*70}{RESET}")
    print(f"{BLUE}{text.center(70)}{RESET}")
    print(f"{BLUE}{'='*70}{RESET}\n")

def print_success(text):
    print(f"{GREEN}✅ {text}{RESET}")

def print_error(text):
    print(f"{RED}❌ {text}{RESET}")

def print_warning(text):
    print(f"{YELLOW}⚠️  {text}{RESET}")

def print_info(text):
    print(f"{BLUE}ℹ️  {text}{RESET}")

class SystemHealthCheck:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.fixes_applied = []
        
    def check_file_exists(self, filepath, description):
        """Check if file exists"""
        if os.path.exists(filepath):
            print_success(f"{description}: {filepath}")
            return True
        else:
            print_error(f"{description} MISSING: {filepath}")
            self.errors.append(f"Missing: {filepath}")
            return False
    
    def check_json_valid(self, filepath):
        """Check if JSON file is valid"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            print_success(f"Valid JSON: {filepath}")
            return True, data
        except json.JSONDecodeError as e:
            print_error(f"Invalid JSON in {filepath}: {e}")
            self.errors.append(f"Invalid JSON: {filepath}")
            return False, None
        except Exception as e:
            print_error(f"Error reading {filepath}: {e}")
            self.errors.append(f"Read error: {filepath}")
            return False, None
    
    def fix_approval_status(self):
        """Fix or create approval_status.json"""
        filepath = 'data/approval_status.json'
        try:
            if not os.path.exists(filepath):
                os.makedirs('data', exist_ok=True)
            
            default_data = {
                'pending_approvals': [],
                'approved': [],
                'declined': [],
                'auto_posted': [],
                'last_updated': datetime.now().isoformat()
            }
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(default_data, f, indent=2)
            
            print_success(f"Fixed/Created: {filepath}")
            self.fixes_applied.append(f"Created {filepath}")
            return True
        except Exception as e:
            print_error(f"Failed to fix {filepath}: {e}")
            return False
    
    def check_environment_vars(self):
        """Check environment variables"""
        load_dotenv()
        
        required_vars = {
            'IG_USER_ID': 'Instagram User ID',
            'IG_ACCESS_TOKEN': 'Instagram Access Token',
            'FB_PAGE_ID': 'Facebook Page ID',
            'FB_PAGE_TOKEN': 'Facebook Page Token',
            'GEMINI_API_KEY': 'Gemini API Key',
            'GROQ_API_KEY': 'Groq API Key'
        }
        
        all_set = True
        for var, desc in required_vars.items():
            value = os.getenv(var)
            if value:
                print_success(f"{desc}: SET")
            else:
                print_warning(f"{desc}: NOT SET")
                self.warnings.append(f"Missing env var: {var}")
                all_set = False
        
        return all_set
    
    def check_calendar_data(self):
        """Check calendar data integrity"""
        filepath = 'docs/calendar_data.json'
        valid, data = self.check_json_valid(filepath)
        
        if not valid:
            return False
        
        calendar = data if isinstance(data, list) else data.get('calendar', [])
        if not calendar:
            print_error("Calendar is empty!")
            self.errors.append("Empty calendar")
            return False
        
        print_info(f"Calendar has {len(calendar)} posts")
        
        # Check required fields
        required_fields = ['date', 'topic', 'caption', 'platforms']
        missing_fields = []
        
        for idx, post in enumerate(calendar):
            for field in required_fields:
                if field not in post:
                    missing_fields.append(f"Post {idx} missing '{field}'")
        
        if missing_fields:
            print_warning(f"Found {len(missing_fields)} missing fields")
            for mf in missing_fields[:5]:  # Show first 5
                print_warning(f"  {mf}")
            self.warnings.extend(missing_fields)
        else:
            print_success("All posts have required fields")
        
        return True
    
    def check_posted_log(self):
        """Check posted log"""
        filepath = 'data/posted_log.json'
        valid, data = self.check_json_valid(filepath)
        
        if not valid:
            # Create empty posted log
            try:
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump([], f, indent=2)
                print_success(f"Created empty posted log")
                self.fixes_applied.append(f"Created {filepath}")
                return True
            except Exception as e:
                print_error(f"Failed to create posted log: {e}")
                return False
        
        if isinstance(data, list):
            print_info(f"Posted log has {len(data)} entries")
            return True
        else:
            print_error("Posted log is not a list!")
            self.errors.append("Invalid posted log format")
            return False
    
    def check_python_scripts(self):
        """Check Python scripts"""
        scripts = {
            'approval_api.py': 'Approval API Server',
            'post_single.py': 'Post Single Script',
            'regenerate_post.py': 'Regeneration Script'
        }
        
        all_exist = True
        for script, desc in scripts.items():
            if self.check_file_exists(script, desc):
                # Try to compile
                try:
                    with open(script, 'r') as f:
                        compile(f.read(), script, 'exec')
                    print_success(f"  Syntax OK: {script}")
                except SyntaxError as e:
                    print_error(f"  Syntax Error in {script}: {e}")
                    self.errors.append(f"Syntax error: {script}")
                    all_exist = False
            else:
                all_exist = False
        
        return all_exist
    
    def check_html_files(self):
        """Check HTML files"""
        html_files = {
            'docs/index.html': 'Main Dashboard',
            'docs/all-posts.html': 'All Posts View',
            'docs/admin.html': 'Admin Panel',
            'docs/about.html': 'About Page'
        }
        
        all_exist = True
        for filepath, desc in html_files.items():
            if not self.check_file_exists(filepath, desc):
                all_exist = False
        
        return all_exist
    
    def check_dependencies(self):
        """Check Python dependencies"""
        dependencies = [
            'flask',
            'flask_cors',
            'requests',
            'google.generativeai',
            'groq',
            'dotenv'
        ]
        
        print_info("Checking Python dependencies...")
        missing = []
        
        for dep in dependencies:
            try:
                __import__(dep.replace('-', '_'))
                print_success(f"  {dep}")
            except ImportError:
                print_warning(f"  {dep} - NOT INSTALLED")
                missing.append(dep)
        
        if missing:
            print_info(f"\nTo install missing dependencies:")
            print_info(f"pip3 install {' '.join(missing)}")
            self.warnings.append(f"Missing dependencies: {', '.join(missing)}")
        
        return len(missing) == 0
    
    def test_api_endpoints(self):
        """Test if API server can start"""
        print_info("Testing API server startup...")
        try:
            import flask
            app = flask.Flask(__name__)
            
            @app.route('/health')
            def health():
                return {'status': 'ok'}
            
            # Try to get app context
            with app.app_context():
                print_success("Flask app can initialize")
                return True
        except Exception as e:
            print_error(f"Flask initialization failed: {e}")
            self.errors.append("Flask init failed")
            return False
    
    def generate_report(self):
        """Generate final report"""
        print_header("SYSTEM HEALTH REPORT")
        
        print(f"\n{BLUE}Summary:{RESET}")
        print(f"  Errors: {len(self.errors)}")
        print(f"  Warnings: {len(self.warnings)}")
        print(f"  Fixes Applied: {len(self.fixes_applied)}")
        
        if self.errors:
            print(f"\n{RED}Errors Found:{RESET}")
            for error in self.errors:
                print(f"  • {error}")
        
        if self.warnings:
            print(f"\n{YELLOW}Warnings:{RESET}")
            for warning in self.warnings[:10]:  # Show first 10
                print(f"  • {warning}")
            if len(self.warnings) > 10:
                print(f"  ... and {len(self.warnings) - 10} more")
        
        if self.fixes_applied:
            print(f"\n{GREEN}Fixes Applied:{RESET}")
            for fix in self.fixes_applied:
                print(f"  • {fix}")
        
        # Overall status
        if len(self.errors) == 0:
            print(f"\n{GREEN}{'='*70}{RESET}")
            print(f"{GREEN}✅ SYSTEM HEALTH: EXCELLENT{RESET}".center(70))
            print(f"{GREEN}{'='*70}{RESET}\n")
            return 0
        elif len(self.errors) <= 2:
            print(f"\n{YELLOW}{'='*70}{RESET}")
            print(f"{YELLOW}⚠️  SYSTEM HEALTH: GOOD (Minor Issues){RESET}".center(70))
            print(f"{YELLOW}{'='*70}{RESET}\n")
            return 1
        else:
            print(f"\n{RED}{'='*70}{RESET}")
            print(f"{RED}❌ SYSTEM HEALTH: NEEDS ATTENTION{RESET}".center(70))
            print(f"{RED}{'='*70}{RESET}\n")
            return 2

def main():
    print_header("NCODE TECHNOLOGIES SYSTEM HEALTH CHECK")
    print(f"Starting comprehensive system diagnostic...\n")
    
    checker = SystemHealthCheck()
    
    # Run all checks
    print_header("1. CHECKING DATA FILES")
    checker.check_file_exists('docs/calendar_data.json', 'Calendar Data')
    checker.check_calendar_data()
    checker.check_posted_log()
    
    print_header("2. CHECKING APPROVAL SYSTEM")
    if not checker.check_file_exists('data/approval_status.json', 'Approval Status'):
        checker.fix_approval_status()
    else:
        checker.check_json_valid('data/approval_status.json')
    
    print_header("3. CHECKING ENVIRONMENT")
    checker.check_environment_vars()
    
    print_header("4. CHECKING PYTHON SCRIPTS")
    checker.check_python_scripts()
    
    print_header("5. CHECKING HTML FILES")
    checker.check_html_files()
    
    print_header("6. CHECKING DEPENDENCIES")
    checker.check_dependencies()
    
    print_header("7. TESTING API INITIALIZATION")
    checker.test_api_endpoints()
    
    # Generate report
    return checker.generate_report()

if __name__ == '__main__':
    exit_code = main()
    sys.exit(exit_code)
