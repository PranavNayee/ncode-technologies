#!/usr/bin/env python3
"""
Rebuild dashboard with live calendar data
"""
import json
from datetime import date
from pathlib import Path
from src.calendar_manager import load_calendar

def main():
    # Load calendar
    calendar = load_calendar()
    
    # Get today and upcoming entries
    today = date.today()
    
    # Find recent posted
    posted = [e for e in calendar if e.status == "POSTED" and e.date <= today]
    posted.sort(key=lambda x: x.date, reverse=True)
    recent_posted = posted[0] if posted else None
    
    # Find upcoming scheduled
    upcoming = [e for e in calendar if e.date > today and e.status in ["SCHEDULED", "PENDING", "Draft"]]
    upcoming.sort(key=lambda x: x.date)
    next_upcoming = upcoming[0] if upcoming else None
    
    # Get all upcoming for calendar view
    all_upcoming = [e for e in calendar if e.date >= today]
    all_upcoming.sort(key=lambda x: x.date)
    
    # Build JSON data
    calendar_data = []
    
    for entry in all_upcoming[:30]:  # Next 30 entries
        # Determine platforms
        platforms = entry.platforms if hasattr(entry, 'platforms') and entry.platforms else ["instagram", "facebook", "linkedin", "twitter"]
        if isinstance(platforms, str):
            platforms = [p.strip() for p in platforms.lower().replace('all', 'instagram,facebook,linkedin,twitter').split(',')]
        
        # Get image URL if available
        image_url = ""
        if hasattr(entry, 'image_path') and entry.image_path:
            image_url = str(entry.image_path)
        else:
            # Try to find generated image
            date_str = entry.date.strftime("%Y-%m-%d")
            possible_paths = [
                f"outputs/{date_str}/instagram/instagram_portrait_1080x1350.jpg",
                f"outputs/{date_str}/portrait_1080x1350.jpg",
                f"assets/generated/{date_str}_post.jpg",
            ]
            for path in possible_paths:
                if Path(path).exists():
                    image_url = path
                    break
        
        # Build platform captions
        platform_captions = {}
        if hasattr(entry, 'caption') and entry.caption:
            # Use same caption for all platforms if no platform-specific captions
            platform_captions = {
                "instagram": entry.caption,
                "linkedin": entry.caption,
                "facebook": entry.caption,
                "twitter": entry.caption[:280],  # Twitter limit
                "x": entry.caption[:280]
            }
        
        entry_data = {
            "date": entry.date.strftime("%Y-%m-%d"),
            "day": entry.date.strftime("%A"),
            "time": getattr(entry, 'time', '9:00 AM'),
            "topic": entry.topic,
            "hook": getattr(entry, 'hook', entry.topic),
            "graphic_idea": getattr(entry, 'graphic_idea', ''),
            "tagline": getattr(entry, 'tagline', ''),
            "caption": entry.caption if hasattr(entry, 'caption') and entry.caption else '',
            "kicker": getattr(entry, 'kicker', ''),
            "highlight": getattr(entry, 'highlight', ''),
            "points": getattr(entry, 'points', ''),
            "layout": getattr(entry, 'layout', 'executive_quote'),
            "platforms": platforms,
            "status": entry.status,
            "is_live": entry.status == "POSTED",
            "instagram_url": getattr(entry, 'instagram_url', ''),
            "facebook_photo_id": getattr(entry, 'facebook_photo_id', ''),
            "image_url": image_url,
            "author": getattr(entry, 'author', 'Ashish Shah'),
            "author_role": getattr(entry, 'author_role', 'Managing Director · NCode Technologies'),
            "platform_captions": platform_captions,
            "platform_hashtags": getattr(entry, 'platform_hashtags', {})
        }
        
        calendar_data.append(entry_data)
    
    # Save to JSON file
    output_file = Path("docs/calendar_data.json")
    with open(output_file, 'w') as f:
        json.dump({
            "calendar": calendar_data,
            "last_updated": date.today().isoformat(),
            "total_entries": len(calendar_data)
        }, f, indent=2)
    
    print(f"✅ Dashboard data updated: {len(calendar_data)} entries")
    print(f"📅 Recent posted: {recent_posted.topic if recent_posted else 'None'}")
    print(f"📅 Next upcoming: {next_upcoming.topic if next_upcoming else 'None'}")
    print(f"💾 Saved to: {output_file}")

if __name__ == "__main__":
    main()
