#!/usr/bin/env python3
"""
Post a single date's content to all platforms
Usage: python3 post_single.py 2026-11-01
"""

import sys
import json
import os
from datetime import datetime
import requests
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Credentials
IG_USER_ID = os.getenv('IG_USER_ID')
IG_ACCESS_TOKEN = os.getenv('IG_ACCESS_TOKEN')
FB_PAGE_ID = os.getenv('FB_PAGE_ID')
FB_PAGE_TOKEN = os.getenv('FB_PAGE_TOKEN')

def load_calendar():
    """Load calendar data"""
    with open('docs/calendar_data.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data if isinstance(data, list) else data.get('calendar', [])

def find_post(date):
    """Find post by date"""
    calendar = load_calendar()
    for post in calendar:
        if post['date'] == date:
            return post
    return None

def post_to_instagram(post):
    """Post to Instagram"""
    try:
        image_url = post.get('image_url')
        caption = post.get('platform_captions', {}).get('instagram', post.get('caption', ''))
        
        if not image_url:
            print("⚠️  No image URL found for Instagram")
            return None
        
        # Create media container
        container_url = f"https://graph.facebook.com/v18.0/{IG_USER_ID}/media"
        container_params = {
            'image_url': image_url,
            'caption': caption,
            'access_token': IG_ACCESS_TOKEN
        }
        
        container_response = requests.post(container_url, data=container_params)
        container_data = container_response.json()
        
        if 'id' not in container_data:
            print(f"❌ Instagram container error: {container_data}")
            return None
        
        container_id = container_data['id']
        
        # Publish media
        publish_url = f"https://graph.facebook.com/v18.0/{IG_USER_ID}/media_publish"
        publish_params = {
            'creation_id': container_id,
            'access_token': IG_ACCESS_TOKEN
        }
        
        publish_response = requests.post(publish_url, data=publish_params)
        publish_data = publish_response.json()
        
        if 'id' in publish_data:
            media_id = publish_data['id']
            
            # Get permalink
            permalink_url = f"https://graph.facebook.com/v18.0/{media_id}?fields=permalink&access_token={IG_ACCESS_TOKEN}"
            permalink_response = requests.get(permalink_url)
            permalink_data = permalink_response.json()
            
            permalink = permalink_data.get('permalink', '')
            
            print(f"✅ Instagram: {permalink}")
            return {
                'status': 'success',
                'media_id': media_id,
                'permalink': permalink
            }
        else:
            print(f"❌ Instagram publish error: {publish_data}")
            return None
            
    except Exception as e:
        print(f"❌ Instagram error: {e}")
        return None

def post_to_facebook(post):
    """Post to Facebook"""
    try:
        image_url = post.get('image_url')
        caption = post.get('platform_captions', {}).get('facebook', post.get('caption', ''))
        
        if not image_url:
            print("⚠️  No image URL found for Facebook")
            return None
        
        # Post photo
        url = f"https://graph.facebook.com/v18.0/{FB_PAGE_ID}/photos"
        params = {
            'url': image_url,
            'caption': caption,
            'access_token': FB_PAGE_TOKEN
        }
        
        response = requests.post(url, data=params)
        data = response.json()
        
        if 'id' in data:
            photo_id = data['id']
            print(f"✅ Facebook: Photo ID {photo_id}")
            return {
                'status': 'success',
                'photo_id': photo_id
            }
        else:
            print(f"❌ Facebook error: {data}")
            return None
            
    except Exception as e:
        print(f"❌ Facebook error: {e}")
        return None

def save_to_posted_log(post, results):
    """Save posting results to posted_log.json"""
    log_file = 'data/posted_log.json'
    
    # Load existing log
    if os.path.exists(log_file):
        with open(log_file, 'r', encoding='utf-8') as f:
            log_data = json.load(f)
    else:
        log_data = []
    
    # Create new entry
    entry = {
        'date': post['date'],
        'posted_at': datetime.now().isoformat(),
        'topic': post['topic'],
        'platforms': results
    }
    
    # Remove old entry for same date if exists
    log_data = [e for e in log_data if e['date'] != post['date']]
    
    # Add new entry
    log_data.append(entry)
    
    # Save
    with open(log_file, 'w', encoding='utf-8') as f:
        json.dump(log_data, f, indent=2, ensure_ascii=False)
    
    print(f"💾 Saved to {log_file}")

def update_calendar_status(date):
    """Mark post as live in calendar"""
    with open('docs/calendar_data.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    posts = data if isinstance(data, list) else data.get('calendar', [])
    for post in posts:
        if post.get('date') == date:
            post['is_live'] = True
            post['status'] = 'POSTED'
            break
    
    with open('docs/calendar_data.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print(f"📅 Updated calendar status")

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 post_single.py YYYY-MM-DD")
        sys.exit(1)
    
    date = sys.argv[1]
    
    print("=" * 60)
    print(f"🚀 POSTING CONTENT FOR {date}")
    print("=" * 60)
    
    # Find post
    post = find_post(date)
    if not post:
        print(f"❌ Post not found for date: {date}")
        sys.exit(1)
    
    print(f"📝 Topic: {post['topic']}")
    print()
    
    # Post to platforms
    results = {}
    
    if 'instagram' in post.get('platforms', []):
        print("📸 Posting to Instagram...")
        ig_result = post_to_instagram(post)
        if ig_result:
            results['instagram'] = ig_result
    
    if 'facebook' in post.get('platforms', []):
        print("👍 Posting to Facebook...")
        fb_result = post_to_facebook(post)
        if fb_result:
            results['facebook'] = fb_result
    
    # Save results
    if results:
        save_to_posted_log(post, results)
        update_calendar_status(date)
        
        print()
        print("=" * 60)
        print("✅ POSTING COMPLETE!")
        print("=" * 60)
        print(f"Posted to {len(results)} platform(s)")
    else:
        print()
        print("=" * 60)
        print("❌ POSTING FAILED - No platforms succeeded")
        print("=" * 60)
        sys.exit(1)

if __name__ == '__main__':
    main()
