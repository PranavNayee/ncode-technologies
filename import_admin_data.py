#!/usr/bin/env python3
"""
Admin Panel Data Import Script
Imports downloaded JSON/Excel from admin panel into master calendar system
"""

import json
import pandas as pd
import os
from datetime import datetime
import shutil

def backup_existing_data():
    """Create backup of existing data before import"""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_dir = f'data/backups/{timestamp}'
    os.makedirs(backup_dir, exist_ok=True)
    
    # Backup Excel and JSON
    if os.path.exists('data/content_calendar.xlsx'):
        shutil.copy2('data/content_calendar.xlsx', f'{backup_dir}/content_calendar.xlsx')
        print(f"✓ Backed up Excel to {backup_dir}/")
    
    if os.path.exists('docs/calendar_data.json'):
        shutil.copy2('docs/calendar_data.json', f'{backup_dir}/calendar_data.json')
        print(f"✓ Backed up JSON to {backup_dir}/")
    
    return backup_dir

def import_from_json(json_file):
    """Import data from downloaded JSON file"""
    print(f"\n📥 Importing from JSON: {json_file}")
    
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    posts = data.get('calendar', [])
    print(f"Found {len(posts)} posts in JSON file")
    
    return posts

def import_from_excel(excel_file):
    """Import data from downloaded Excel file"""
    print(f"\n📥 Importing from Excel: {excel_file}")
    
    df = pd.read_excel(excel_file)
    print(f"Found {len(df)} rows in Excel file")
    
    posts = []
    for idx, row in df.iterrows():
        post = {
            'date': str(row.get('Date', '')),
            'day': row.get('Day', ''),
            'time': row.get('Time', '10:00 AM'),
            'topic': row.get('Topic', ''),
            'kicker': row.get('Kicker', ''),
            'hook': row.get('Hook', ''),
            'highlight': row.get('Highlight', ''),
            'tagline': row.get('Tagline', ''),
            'author': row.get('Author', 'Ashish Shah'),
            'author_role': row.get('Author Role', 'Managing Director'),
            'platforms': str(row.get('Platforms', 'instagram,facebook,linkedin,twitter')).split(','),
            'layout': row.get('Layout', 'standard'),
            'status': row.get('Status', 'Draft'),
            'caption': row.get('Caption', ''),
            'platform_captions': {},
            'platform_hashtags': {},
            'is_live': False
        }
        
        # Parse platform-specific captions if available
        for platform in ['instagram', 'facebook', 'linkedin', 'twitter']:
            caption_col = f'{platform.capitalize()}_Caption'
            hashtags_col = f'{platform.capitalize()}_Hashtags'
            
            if caption_col in df.columns and pd.notna(row.get(caption_col)):
                post['platform_captions'][platform] = row.get(caption_col, '')
            
            if hashtags_col in df.columns and pd.notna(row.get(hashtags_col)):
                post['platform_hashtags'][platform] = row.get(hashtags_col, '')
        
        posts.append(post)
    
    return posts

def merge_with_existing(new_posts):
    """Merge new posts with existing calendar data"""
    print("\n🔄 Merging with existing calendar...")
    
    # Load existing data
    existing_posts = []
    if os.path.exists('docs/calendar_data.json'):
        with open('docs/calendar_data.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
            existing_posts = data.get('calendar', [])
    
    # Create a dictionary of existing posts by date
    existing_dict = {post['date']: post for post in existing_posts}
    
    # Merge new posts
    merged_count = 0
    added_count = 0
    
    for new_post in new_posts:
        date = new_post['date']
        if date in existing_dict:
            # Update existing post (preserve is_live and posted data)
            old_post = existing_dict[date]
            new_post['is_live'] = old_post.get('is_live', False)
            new_post['instagram_url'] = old_post.get('instagram_url', '')
            new_post['facebook_post_id'] = old_post.get('facebook_post_id', '')
            
            # Update status if already posted
            if old_post.get('is_live'):
                new_post['status'] = old_post['status']
            
            existing_dict[date] = new_post
            merged_count += 1
        else:
            existing_dict[date] = new_post
            added_count += 1
    
    # Convert back to list and sort by date
    merged_posts = list(existing_dict.values())
    merged_posts.sort(key=lambda x: x['date'])
    
    print(f"✓ Merged {merged_count} existing posts")
    print(f"✓ Added {added_count} new posts")
    print(f"✓ Total posts: {len(merged_posts)}")
    
    return merged_posts

def update_excel(posts):
    """Update master Excel calendar"""
    print("\n📊 Updating Excel calendar...")
    
    # Prepare data for Excel
    excel_data = []
    for post in posts:
        platforms_str = ','.join(post.get('platforms', []))
        
        row = {
            'Date': post.get('date', ''),
            'Day': post.get('day', ''),
            'Time': post.get('time', '10:00 AM'),
            'Topic': post.get('topic', ''),
            'Kicker': post.get('kicker', ''),
            'Hook': post.get('hook', ''),
            'Highlight': post.get('highlight', ''),
            'Tagline': post.get('tagline', ''),
            'Author': post.get('author', 'Ashish Shah'),
            'Author Role': post.get('author_role', 'Managing Director'),
            'Platforms': platforms_str,
            'Layout': post.get('layout', 'standard'),
            'Status': post.get('status', 'Draft'),
            'Caption': post.get('caption', ''),
        }
        
        # Add platform-specific captions
        platform_captions = post.get('platform_captions', {})
        platform_hashtags = post.get('platform_hashtags', {})
        
        for platform in ['instagram', 'facebook', 'linkedin', 'twitter']:
            row[f'{platform.capitalize()}_Caption'] = platform_captions.get(platform, '')
            row[f'{platform.capitalize()}_Hashtags'] = platform_hashtags.get(platform, '')
        
        excel_data.append(row)
    
    # Create DataFrame and save
    df = pd.DataFrame(excel_data)
    df.to_excel('data/content_calendar.xlsx', index=False)
    print(f"✓ Updated data/content_calendar.xlsx ({len(df)} posts)")

def update_json(posts):
    """Update JSON data for dashboard"""
    print("\n📄 Updating JSON for dashboard...")
    
    output = {
        'last_updated': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'total_posts': len(posts),
        'calendar': posts
    }
    
    with open('docs/calendar_data.json', 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Updated docs/calendar_data.json ({len(posts)} posts)")

def main():
    print("=" * 60)
    print("🚀 NCODE TECHNOLOGIES ADMIN PANEL DATA IMPORT")
    print("=" * 60)
    
    # Check for download files
    downloads_dir = 'downloads'
    if not os.path.exists(downloads_dir):
        print(f"\n❌ Error: {downloads_dir}/ directory not found")
        print("Please place your downloaded files from admin panel in downloads/ folder")
        return
    
    # Look for JSON or Excel files
    json_files = [f for f in os.listdir(downloads_dir) if f.endswith('.json')]
    excel_files = [f for f in os.listdir(downloads_dir) if f.endswith('.xlsx')]
    
    if not json_files and not excel_files:
        print(f"\n❌ Error: No JSON or Excel files found in {downloads_dir}/")
        print("Expected files: ncode_posts_YYYYMMDD.json or ncode_posts_YYYYMMDD.xlsx")
        return
    
    # Backup existing data
    backup_dir = backup_existing_data()
    
    # Import new data
    new_posts = []
    
    if json_files:
        # Prefer JSON (most recent file)
        json_file = sorted(json_files)[-1]
        new_posts = import_from_json(os.path.join(downloads_dir, json_file))
    elif excel_files:
        # Use Excel if no JSON
        excel_file = sorted(excel_files)[-1]
        new_posts = import_from_excel(os.path.join(downloads_dir, excel_file))
    
    if not new_posts:
        print("\n❌ Error: No posts found in import file")
        return
    
    # Merge with existing data
    merged_posts = merge_with_existing(new_posts)
    
    # Update both Excel and JSON
    update_excel(merged_posts)
    update_json(merged_posts)
    
    print("\n" + "=" * 60)
    print("✅ IMPORT COMPLETE!")
    print("=" * 60)
    print(f"\n📋 Summary:")
    print(f"   • Total posts in calendar: {len(merged_posts)}")
    print(f"   • Backup created: {backup_dir}/")
    print(f"   • Excel updated: data/content_calendar.xlsx")
    print(f"   • JSON updated: docs/calendar_data.json")
    print(f"\n🚀 Next steps:")
    print(f"   1. Review the changes in your calendar")
    print(f"   2. Run: python complete_system_rebuild.py (if needed)")
    print(f"   3. Commit and push to GitHub:")
    print(f"      git add .")
    print(f"      git commit -m 'Added new content from admin panel'")
    print(f"      git push origin main")
    print()

if __name__ == '__main__':
    main()
