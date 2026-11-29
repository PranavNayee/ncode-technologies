#!/usr/bin/env python3
"""
Sync Real-Time Data from posted_log.json to Excel and Dashboard
"""
import json
from datetime import datetime, date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

from src.calendar_manager import load_calendar, update_calendar_status

def main():
    print("🔄 SYNCING REAL-TIME DATA")
    print("=" * 70)
    
    # Load posted log
    posted_log_path = Path("data/posted_log.json")
    if not posted_log_path.exists():
        print("❌ No posted_log.json found")
        return
    
    with open(posted_log_path, 'r') as f:
        posted_log = json.load(f)
    
    print(f"\n✅ Found {len(posted_log)} published posts in log")
    
    # Update Excel for each posted item
    for entry in posted_log:
        post_date = datetime.strptime(entry['date'], '%Y-%m-%d').date()
        platforms = entry.get('platforms', {})
        
        # Build status message
        status_parts = ["✅ Posted"]
        post_ids = []
        
        if 'instagram' in platforms and platforms['instagram'].get('status') == 'success':
            ig_url = platforms['instagram'].get('permalink', '')
            post_ids.append(f"IG: {ig_url}")
            print(f"\n   📱 Instagram: {ig_url}")
        
        if 'facebook' in platforms and platforms['facebook'].get('status') == 'success':
            fb_id = platforms['facebook'].get('photo_id', '')
            post_ids.append(f"FB: {fb_id}")
            print(f"   📘 Facebook: {fb_id}")
        
        status_text = f"✅ Posted ({entry.get('posted_at', 'N/A')})"
        
        # Update Excel
        try:
            update_calendar_status(
                target_date=post_date,
                status=status_text,
                post_id=", ".join(post_ids) if post_ids else "",
                custom_path=None
            )
            print(f"   ✅ Updated Excel for {post_date}")
        except Exception as e:
            print(f"   ⚠️  Could not update Excel: {e}")
    
    # Now rebuild dashboard with synced data
    print(f"\n🔄 Rebuilding dashboard with synced data...")
    
    # Load fresh calendar after updates
    calendar = load_calendar()
    
    # Build complete data with real post info
    calendar_data = []
    
    for entry in calendar:
        date_str = entry.date.strftime("%Y-%m-%d")
        
        # Check if in posted log
        post_info = next((p for p in posted_log if p['date'] == date_str), None)
        
        # Get platforms
        platforms = entry.platforms if hasattr(entry, 'platforms') and entry.platforms else ["instagram", "facebook", "linkedin", "twitter"]
        if isinstance(platforms, str):
            platforms = [p.strip() for p in platforms.lower().replace('all', 'instagram,facebook,linkedin,twitter').split(',')]
        
        # Find image
        image_url = ""
        possible_paths = [
            f"outputs/{date_str}/instagram/instagram_portrait_1080x1350.jpg",
            f"outputs/{date_str}/portrait_1080x1350.jpg",
        ]
        for path in possible_paths:
            if Path(path).exists():
                image_url = f"assets/{path}"
                break
        
        # Check if actually posted
        is_posted = post_info is not None
        instagram_url = ""
        facebook_photo_id = ""
        
        if post_info:
            if 'instagram' in post_info.get('platforms', {}):
                instagram_url = post_info['platforms']['instagram'].get('permalink', '')
            if 'facebook' in post_info.get('platforms', {}):
                facebook_photo_id = post_info['platforms']['facebook'].get('photo_id', '')
        
        # Platform captions
        platform_captions = {}
        if hasattr(entry, 'caption') and entry.caption:
            platform_captions = {
                "instagram": entry.caption,
                "linkedin": entry.caption,
                "facebook": entry.caption,
                "twitter": entry.caption[:280],
                "x": entry.caption[:280]
            }
        
        entry_data = {
            "date": date_str,
            "day": entry.date.strftime("%A"),
            "time": getattr(entry, 'time', '9:00 AM'),
            "topic": entry.topic,
            "hook": getattr(entry, 'hook', entry.topic),
            "graphic_idea": getattr(entry, 'graphic_idea', ''),
            "tagline": getattr(entry, 'tagline', ''),
            "caption": entry.caption if hasattr(entry, 'caption') and entry.caption else '',
            "kicker": getattr(entry, 'kicker', ''),
            "highlight": getattr(entry, 'highlight', ''),
            "points": getattr(entry, 'points', []),
            "layout": getattr(entry, 'layout', 'executive_quote'),
            "platforms": platforms,
            "status": "✅ Posted" if is_posted else "📅 Scheduled",
            "is_live": is_posted,
            "instagram_url": instagram_url,
            "facebook_photo_id": facebook_photo_id,
            "image_url": image_url,
            "author": getattr(entry, 'author', 'Ashish Shah'),
            "author_role": getattr(entry, 'author_role', 'Managing Director · NCode Technologies'),
            "platform_captions": platform_captions,
            "platform_hashtags": getattr(entry, 'platform_hashtags', {})
        }
        
        calendar_data.append(entry_data)
    
    # Sort by date
    calendar_data.sort(key=lambda x: x['date'])
    
    # Save
    output_data = {
        "calendar": calendar_data,
        "last_updated": datetime.now().isoformat(),
        "total_entries": len(calendar_data),
        "posted_count": len([e for e in calendar_data if e['is_live']]),
        "upcoming_count": len([e for e in calendar_data if not e['is_live'] and e['date'] >= str(date.today())]),
        "sync_source": "Real-time sync from posted_log.json + Excel",
        "last_post": posted_log[-1] if posted_log else None
    }
    
    output_file = Path("docs/calendar_data.json")
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    print(f"   ✅ Dashboard data updated")
    
    print(f"\n" + "=" * 70)
    print(f"✅ SYNC COMPLETE!")
    print(f"\n📊 Summary:")
    print(f"   • Total Posts: {len(calendar_data)}")
    print(f"   • Actually Posted: {output_data['posted_count']}")
    print(f"   • Upcoming: {output_data['upcoming_count']}")
    print(f"   • Last Post: {output_data['last_post']['date'] if output_data['last_post'] else 'None'}")
    
    if output_data['last_post']:
        print(f"\n📱 Last Published Post:")
        print(f"   • Date: {output_data['last_post']['date']}")
        print(f"   • Topic: {output_data['last_post']['topic']}")
        print(f"   • Instagram: {output_data['last_post']['platforms'].get('instagram', {}).get('permalink', 'N/A')}")
        print(f"   • Facebook: {output_data['last_post']['platforms'].get('facebook', {}).get('photo_id', 'N/A')}")

if __name__ == "__main__":
    main()
