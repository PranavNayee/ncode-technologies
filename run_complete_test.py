#!/usr/bin/env python3
"""
Complete System Test Suite
Tests all components of the NCode Technologies approval system
"""

import sys
import time
import requests
import json
import subprocess
from pathlib import Path

GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
RESET = '\033[0m'

def print_test(name):
    print(f"\n{BLUE}🧪 Testing: {name}{RESET}")

def print_pass(msg):
    print(f"  {GREEN}✅ {msg}{RESET}")

def print_fail(msg):
    print(f"  {RED}❌ {msg}{RESET}")

def print_info(msg):
    print(f"  {BLUE}ℹ️  {msg}{RESET}")

class SystemTester:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.api_process = None
        
    def test_files_exist(self):
        """Test that all required files exist"""
        print_test("Required Files Existence")
        
        required_files = [
            'docs/index.html',
            'docs/all-posts.html',
            'docs/admin.html',
            'docs/about.html',
            'docs/calendar_data.json',
            'approval_api.py',
            'post_single.py',
            'regenerate_post.py',
            'data/approval_status.json',
            'data/posted_log.json',
            '.env'
        ]
        
        for filepath in required_files:
            if Path(filepath).exists():
                print_pass(f"{filepath}")
                self.passed += 1
            else:
                print_fail(f"{filepath} MISSING")
                self.failed += 1
    
    def test_json_validity(self):
        """Test that all JSON files are valid"""
        print_test("JSON File Validity")
        
        json_files = [
            'docs/calendar_data.json',
            'data/approval_status.json',
            'data/posted_log.json'
        ]
        
        for filepath in json_files:
            try:
                with open(filepath, 'r') as f:
                    data = json.load(f)
                print_pass(f"{filepath} - Valid JSON")
                self.passed += 1
            except json.JSONDecodeError as e:
                print_fail(f"{filepath} - Invalid JSON: {e}")
                self.failed += 1
            except FileNotFoundError:
                print_fail(f"{filepath} - File not found")
                self.failed += 1
    
    def test_calendar_data(self):
        """Test calendar data structure"""
        print_test("Calendar Data Structure")
        
        try:
            with open('docs/calendar_data.json', 'r') as f:
                data = json.load(f)
            
            if isinstance(data, list):
                print_pass(f"Calendar JSON is valid list ({len(data)} posts)")
                self.passed += 1
                posts = data
            elif isinstance(data, dict) and 'calendar' in data:
                print_pass(f"Has 'calendar' key")
                self.passed += 1
                posts = data['calendar']
            else:
                print_fail("Unexpected calendar JSON format")
                self.failed += 1
                return
            if len(posts) > 0:
                print_pass(f"Has {len(posts)} posts")
                self.passed += 1
            else:
                print_fail("Calendar is empty")
                self.failed += 1
                return
            
            # Check first post structure
            post = posts[0]
            required_fields = ['date', 'topic', 'caption', 'platforms']
            for field in required_fields:
                if field in post:
                    self.passed += 1
                else:
                    print_fail(f"First post missing '{field}'")
                    self.failed += 1
            
            if all(f in post for f in required_fields):
                print_pass("First post has all required fields")
                
        except Exception as e:
            print_fail(f"Error: {e}")
            self.failed += 1
    
    def start_api_server(self):
        """Start API server in background"""
        print_test("Starting API Server")
        
        try:
            self.api_process = subprocess.Popen(
                ['python3', 'approval_api.py'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            # Wait for server to start
            time.sleep(3)
            
            if self.api_process.poll() is None:
                print_pass("API server started (PID: {})".format(self.api_process.pid))
                self.passed += 1
                return True
            else:
                print_fail("API server failed to start")
                self.failed += 1
                return False
                
        except Exception as e:
            print_fail(f"Failed to start API: {e}")
            self.failed += 1
            return False
    
    def test_api_endpoints(self):
        """Test API endpoints"""
        print_test("API Endpoints")
        
        base_url = 'http://localhost:5001'
        
        # Test health endpoint
        try:
            resp = requests.get(f"{base_url}/health", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                if data.get('status') == 'healthy':
                    print_pass("/health endpoint working")
                    self.passed += 1
                else:
                    print_fail("/health returned unexpected data")
                    self.failed += 1
            else:
                print_fail(f"/health returned status {resp.status_code}")
                self.failed += 1
        except Exception as e:
            print_fail(f"/health failed: {e}")
            self.failed += 1
        
        # Test status endpoint
        try:
            resp = requests.get(f"{base_url}/api/status", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                if 'total_posts' in data and 'approval_status' in data:
                    print_pass("/api/status endpoint working")
                    print_info(f"Total posts: {data['total_posts']}")
                    print_info(f"Posted: {data['posted_count']}")
                    self.passed += 1
                else:
                    print_fail("/api/status missing required fields")
                    self.failed += 1
            else:
                print_fail(f"/api/status returned status {resp.status_code}")
                self.failed += 1
        except Exception as e:
            print_fail(f"/api/status failed: {e}")
            self.failed += 1
    
    def test_python_scripts_syntax(self):
        """Test Python scripts for syntax errors"""
        print_test("Python Script Syntax")
        
        scripts = [
            'approval_api.py',
            'post_single.py',
            'regenerate_post.py'
        ]
        
        for script in scripts:
            try:
                with open(script, 'r') as f:
                    compile(f.read(), script, 'exec')
                print_pass(f"{script} - No syntax errors")
                self.passed += 1
            except SyntaxError as e:
                print_fail(f"{script} - Syntax error: {e}")
                self.failed += 1
    
    def cleanup(self):
        """Clean up test resources"""
        if self.api_process:
            print_info("Stopping API server...")
            self.api_process.terminate()
            try:
                self.api_process.wait(timeout=5)
            except:
                self.api_process.kill()
    
    def print_summary(self):
        """Print test summary"""
        print("\n" + "="*70)
        print(f"{BLUE}TEST SUMMARY{RESET}")
        print("="*70)
        
        total = self.passed + self.failed
        print(f"\nTotal Tests: {total}")
        print(f"{GREEN}Passed: {self.passed}{RESET}")
        print(f"{RED}Failed: {self.failed}{RESET}")
        
        if self.failed == 0:
            print(f"\n{GREEN}{'='*70}{RESET}")
            print(f"{GREEN}✅ ALL TESTS PASSED!{RESET}".center(70))
            print(f"{GREEN}{'='*70}{RESET}\n")
            return 0
        else:
            print(f"\n{RED}{'='*70}{RESET}")
            print(f"{RED}❌ {self.failed} TEST(S) FAILED{RESET}".center(70))
            print(f"{RED}{'='*70}{RESET}\n")
            return 1

def main():
    print(f"{BLUE}{'='*70}{RESET}")
    print(f"{BLUE}🚀 NCODE TECHNOLOGIES COMPLETE SYSTEM TEST{RESET}".center(70))
    print(f"{BLUE}{'='*70}{RESET}\n")
    
    tester = SystemTester()
    
    try:
        # Run all tests
        tester.test_files_exist()
        tester.test_json_validity()
        tester.test_calendar_data()
        tester.test_python_scripts_syntax()
        
        # Start API and test endpoints
        if tester.start_api_server():
            tester.test_api_endpoints()
        else:
            print_fail("Skipping API endpoint tests (server failed to start)")
        
        # Print summary
        return tester.print_summary()
        
    except KeyboardInterrupt:
        print(f"\n{YELLOW}Test interrupted by user{RESET}")
        return 2
    finally:
        tester.cleanup()

if __name__ == '__main__':
    sys.exit(main())
