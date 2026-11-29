#!/usr/bin/env python3
"""
Complete System Rebuild - Sync everything with real data
"""
import json
import os
from datetime import date, datetime
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.calendar_manager import load_calendar
from src.utils import load_brand

def main():
    print("🔧 COMPLETE SYSTEM REBUILD")
    print("=" * 70)
    
    # 1. Load real calendar from Excel
    print("\n1️⃣  Loading calendar from Excel...")
    try:
        calendar = load_calendar()
        print(f"   ✅ Loaded {len(calendar)} posts from calendar")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return
    
    # 2. Check for posted entries
    posted = [e for e in calendar if e.status and ('Posted' in str(e.status) or '✅' in str(e.status))]
    scheduled = [e for e in calendar if e not in posted and e.date >= date.today()]
    past = [e for e in calendar if e.date < date.today() and e not in posted]
    
    print(f"\n   📊 Status Breakdown:")
    print(f"      • Posted: {len(posted)}")
    print(f"      • Scheduled (Upcoming): {len(scheduled)}")
    print(f"      • Past (Not Posted): {len(past)}")
    
    # 3. Find real Instagram/Facebook posts
    print(f"\n2️⃣  Checking for real social media posts...")
    real_posts = []
    for entry in posted:
        if hasattr(entry, 'instagram_url') and entry.instagram_url:
            real_posts.append({
                'date': str(entry.date),
                'platform': 'Instagram',
                'url': entry.instagram_url,
                'topic': entry.topic
            })
            print(f"      ✅ Found Instagram post: {entry.topic[:50]}...")
        
        if hasattr(entry, 'facebook_photo_id') and entry.facebook_photo_id:
            real_posts.append({
                'date': str(entry.date),
                'platform': 'Facebook',
                'id': entry.facebook_photo_id,
                'topic': entry.topic
            })
            print(f"      ✅ Found Facebook post: {entry.topic[:50]}...")
    
    print(f"\n   📱 Found {len(real_posts)} real social media posts")
    
    # 4. Build complete calendar data
    print(f"\n3️⃣  Building calendar data with ALL details...")
    calendar_data = []
    
    for entry in calendar:
        # Get platforms
        platforms = entry.platforms if hasattr(entry, 'platforms') and entry.platforms else ["instagram", "facebook", "linkedin", "twitter"]
        if isinstance(platforms, str):
            platforms = [p.strip() for p in platforms.lower().replace('all', 'instagram,facebook,linkedin,twitter').split(',')]
        
        # Find image
        image_url = ""
        date_str = entry.date.strftime("%Y-%m-%d")
        possible_paths = [
            f"outputs/{date_str}/instagram/instagram_portrait_1080x1350.jpg",
            f"outputs/{date_str}/portrait_1080x1350.jpg",
            f"assets/generated/{date_str}_post.jpg",
        ]
        for path in possible_paths:
            if Path(path).exists():
                image_url = f"assets/{path}"
                break
        
        # Check if actually posted
        is_posted = entry.status and ('Posted' in str(entry.status) or '✅' in str(entry.status))
        
        # Build platform captions
        platform_captions = {}
        if hasattr(entry, 'caption') and entry.caption:
            # Use same caption for all by default
            full_caption = entry.caption
            platform_captions = {
                "instagram": full_caption,
                "linkedin": full_caption,
                "facebook": full_caption,
                "twitter": full_caption[:280],
                "x": full_caption[:280]
            }
        
        # Build entry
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
            "status": str(entry.status) if entry.status else "📅 Scheduled",
            "is_live": is_posted,
            "instagram_url": getattr(entry, 'instagram_url', ''),
            "facebook_photo_id": getattr(entry, 'facebook_photo_id', ''),
            "image_url": image_url,
            "author": getattr(entry, 'author', 'Ashish Shah'),
            "author_role": getattr(entry, 'author_role', 'Managing Director · NCode Technologies'),
            "platform_captions": platform_captions,
            "platform_hashtags": getattr(entry, 'platform_hashtags', {})
        }
        
        calendar_data.append(entry_data)
    
    # Sort by date
    calendar_data.sort(key=lambda x: x['date'])
    
    print(f"   ✅ Built {len(calendar_data)} complete entries")
    
    # 5. Save to docs
    print(f"\n4️⃣  Saving to docs/calendar_data.json...")
    output_data = {
        "calendar": calendar_data,
        "last_updated": datetime.now().isoformat(),
        "total_entries": len(calendar_data),
        "posted_count": len([e for e in calendar_data if e['is_live']]),
        "upcoming_count": len([e for e in calendar_data if not e['is_live'] and e['date'] >= str(date.today())]),
        "real_posts": real_posts,
        "sync_source": "Excel Calendar (data/content_calendar.xlsx)"
    }
    
    output_file = Path("docs/calendar_data.json")
    with open(output_file, 'w') as f:
        json.dump(output_data, f, indent=2)
    
    print(f"   ✅ Saved to {output_file}")
    
    # 6. Copy images to docs
    print(f"\n5️⃣  Copying generated images to docs/assets/...")
    copied = 0
    for entry in calendar_data:
        if entry['image_url'] and entry['image_url'].startswith('assets/outputs/'):
            src_path = Path(entry['image_url'].replace('assets/', ''))
            dst_path = Path('docs') / entry['image_url']
            
            if src_path.exists() and not dst_path.exists():
                dst_path.parent.mkdir(parents=True, exist_ok=True)
                import shutil
                shutil.copy2(src_path, dst_path)
                copied += 1
    
    print(f"   ✅ Copied {copied} new images")
    
    # 7. Summary
    print(f"\n" + "=" * 70)
    print(f"✅ SYSTEM REBUILD COMPLETE!")
    print(f"\n📊 Summary:")
    print(f"   • Total Posts: {len(calendar_data)}")
    print(f"   • Posted: {output_data['posted_count']}")
    print(f"   • Upcoming: {output_data['upcoming_count']}")
    print(f"   • Real Social Posts: {len(real_posts)}")
    print(f"   • Images Copied: {copied}")
    
    if posted:
        print(f"\n📱 Recently Posted:")
        for p in posted[:3]:
            print(f"   • {p.date} - {p.topic[:60]}...")
    
    if scheduled:
        print(f"\n📅 Next Upcoming:")
        for s in scheduled[:3]:
            print(f"   • {s.date} - {s.topic[:60]}...")
    
    print(f"\n💾 Data saved to: docs/calendar_data.json")
    print(f"🌐 Dashboard: https://pranavnayee.github.io/ncode-technologies/")
    
    return output_data

if __name__ == "__main__":
    main()
