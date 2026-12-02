#!/usr/bin/env python3
"""
Regenerate post content with different creativity level
Usage: python3 regenerate_post.py 2026-11-01
"""

import sys
import json
import os
from datetime import datetime
import google.generativeai as genai
from groq import Groq
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Keys
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
GROQ_API_KEY = os.getenv('GROQ_API_KEY')

# Initialize AI
genai.configure(api_key=GEMINI_API_KEY)
groq_client = Groq(api_key=GROQ_API_KEY)

def load_calendar():
    """Load calendar data"""
    with open('docs/calendar_data.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data

def find_post(date, calendar_data):
    """Find post by date"""
    posts = calendar_data if isinstance(calendar_data, list) else calendar_data.get('calendar', [])
    for post in posts:
        if post.get('date') == date:
            return post
    return None

def regenerate_caption_gemini(topic, kicker, hook, creativity='high'):
    """Regenerate caption using Gemini with different creativity"""
    
    temperature = {
        'low': 0.4,
        'medium': 0.7,
        'high': 1.0,
        'very_high': 1.2
    }.get(creativity, 0.9)
    
    prompt = f"""Create a fresh, engaging Instagram caption for this topic:

Topic: {topic}
Kicker: {kicker}
Hook: {hook}

Requirements:
- Professional tone for B2B tech audience
- Include relevant emojis (but don't overuse)
- End with contact info: 📞 +91-9825752757 | 🌐 www.ncodetechnologies.com
- Include 6-8 relevant hashtags
- Make it unique and different from previous versions
- Length: 300-500 characters

Write ONLY the caption, nothing else."""

    model = genai.GenerativeModel('gemini-2.5-flash')
    response = model.generate_content(
        prompt,
        generation_config={
            'temperature': temperature,
            'top_p': 0.95,
            'top_k': 40,
        },
        request_options={'timeout': 20},
    )
    
    return response.text.strip()

def regenerate_caption_groq(topic, kicker, hook):
    """Regenerate caption using Groq (Llama) for variety"""
    
    prompt = f"""Create a compelling social media caption for:

Topic: {topic}
Kicker: {kicker}
Hook: {hook}

Style: Professional, engaging, B2B tech
Length: 300-500 characters
Include: Emojis, hashtags, contact info (📞 +91-9825752757 | 🌐 www.ncodetechnologies.com)

Write only the caption:"""

    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=1.0,
        max_tokens=600
    )
    
    return response.choices[0].message.content.strip()

def update_post_captions(date, new_caption):
    """Update post with new caption in all platforms"""
    
    with open('docs/calendar_data.json', 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    posts = data if isinstance(data, list) else data.get('calendar', [])
    # Find and update post
    for post in posts:
        if post.get('date') == date:
            post['caption'] = new_caption
            
            # Update platform-specific captions
            for platform in ['instagram', 'facebook', 'linkedin', 'twitter', 'x']:
                if platform in post.get('platform_captions', {}):
                    # Adjust caption for platform limits
                    if platform in ['twitter', 'x']:
                        post['platform_captions'][platform] = new_caption[:280]
                    else:
                        post['platform_captions'][platform] = new_caption
            
            break
    
    # Save updated calendar
    with open('docs/calendar_data.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print(f"💾 Updated calendar with new caption")

def backup_original(post):
    """Backup original caption"""
    backup_file = f"data/backups/caption_backup_{post['date']}.json"
    os.makedirs('data/backups', exist_ok=True)
    
    with open(backup_file, 'w', encoding='utf-8') as f:
        json.dump({
            'date': post['date'],
            'original_caption': post['caption'],
            'backup_time': datetime.now().isoformat()
        }, f, indent=2, ensure_ascii=False)
    
    print(f"📦 Backed up original to {backup_file}")

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 regenerate_post.py YYYY-MM-DD [creativity]")
        print("Creativity: low, medium, high, very_high (default: high)")
        sys.exit(1)
    
    date = sys.argv[1]
    creativity = sys.argv[2] if len(sys.argv) > 2 else 'high'
    
    print("=" * 60)
    print(f"🔄 REGENERATING CONTENT FOR {date}")
    print(f"🎨 Creativity Level: {creativity}")
    print("=" * 60)
    
    # Load calendar
    calendar_data = load_calendar()
    post = find_post(date, calendar_data)
    
    if not post:
        print(f"❌ Post not found for date: {date}")
        sys.exit(1)
    
    print(f"📝 Topic: {post['topic']}")
    print(f"🎯 Original Hook: {post.get('hook', 'N/A')}")
    print()
    
    # Backup original
    backup_original(post)
    
    # Regenerate caption
    print("🤖 Generating new caption with AI...")
    
    try:
        # Try Gemini first
        new_caption = regenerate_caption_gemini(
            post['topic'],
            post.get('kicker', ''),
            post.get('hook', ''),
            creativity
        )
        print("✅ Generated with Gemini")
        
    except Exception as e:
        print(f"⚠️  Gemini failed: {e}")
        print("🔄 Trying Groq instead...")
        
        try:
            new_caption = regenerate_caption_groq(
                post['topic'],
                post.get('kicker', ''),
                post.get('hook', '')
            )
            print("✅ Generated with Groq (Llama)")
        except Exception as e2:
            print(f"❌ Groq also failed: {e2}")
            sys.exit(1)
    
    print()
    print("📄 NEW CAPTION:")
    print("-" * 60)
    print(new_caption)
    print("-" * 60)
    print()
    
    # Update calendar
    update_post_captions(date, new_caption)
    
    print("=" * 60)
    print("✅ REGENERATION COMPLETE!")
    print("=" * 60)
    print(f"The post for {date} has been updated with new content.")
    print("Review the new caption in the dashboard and approve when ready.")

if __name__ == '__main__':
    main()
