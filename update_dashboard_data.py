#!/usr/bin/env python3
"""
Update dashboard HTML to use dynamic JSON data
"""
import json
import re
from pathlib import Path

# Read the JSON data
with open("docs/calendar_data.json", "r") as f:
    data = json.load(f)

calendar = data["calendar"]

# Get latest posted and next upcoming
posted = [e for e in calendar if e["is_live"] or e["status"] == "POSTED"]
upcoming = [e for e in calendar if not e["is_live"] and e["status"] not in ["POSTED"]]

latest_posted = posted[0] if posted else calendar[0]
next_upcoming = upcoming[0] if upcoming else calendar[1] if len(calendar) > 1 else calendar[0]

# Update image paths in calendar data to use correct paths
for entry in calendar:
    if entry["image_url"] and entry["image_url"].startswith("outputs/"):
        # Convert outputs/ path to assets/outputs/ for web
        entry["image_url"] = entry["image_url"].replace("outputs/", "assets/outputs/")

# Read current HTML
html_path = Path("docs/index.html")
html = html_path.read_text()

# Update the recent posted image src
if latest_posted["image_url"]:
    img_src = latest_posted["image_url"]
else:
    img_src = "assets/logo.png"

html = re.sub(
    r'<img id="latestPostImg" src="[^"]*"',
    f'<img id="latestPostImg" src="{img_src}"',
    html
)

# Update download link
html = re.sub(
    r'<a id="latestDownloadBtn" href="[^"]*" download="[^"]*"',
    f'<a id="latestDownloadBtn" href="{img_src}" download="{Path(img_src).name}"',
    html
)

# Update onclick handlers for the date
html = re.sub(
    r"onclick=\"openMediaModalByDate\('[\d-]+'\)\"",
    f"onclick=\"openMediaModalByDate('{latest_posted['date']}')\"",
    html,
    count=2  # First two occurrences
)

# Save calendar data as a JavaScript variable
# Find the script section and inject the calendar data
calendar_js = f"\n    // Live calendar data loaded from JSON\n    const liveCalendarData = {json.dumps(calendar, indent=2)};\n"

# Try to inject before the closing </script> tag
if "</script>" in html:
    # Find the last script tag
    last_script_pos = html.rfind("</script>")
    if last_script_pos > 0:
        html = html[:last_script_pos] + calendar_js + html[last_script_pos:]

# Write updated HTML
html_path.write_text(html)

print(f"✅ Dashboard HTML updated")
print(f"📸 Latest image: {img_src}")
print(f"📅 Latest posted: {latest_posted['topic']}")
print(f"📅 Next upcoming: {next_upcoming['topic']}")
print(f"📊 Total entries: {len(calendar)}")

# Save the calendar data JSON too
with open("docs/calendar_data.json", "w") as f:
    json.dump(data, f, indent=2)
    
print("💾 Calendar data saved")
