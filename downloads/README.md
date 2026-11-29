# Downloads Folder

Place files downloaded from the Admin Panel here.

## Usage

1. Download JSON or Excel from Admin Panel:
   - https://pranavnayee.github.io/ncode-technologies/admin.html

2. Move file to this folder:
   ```bash
   mv ~/Downloads/zentora_posts_*.json ./downloads/
   ```

3. Run import script:
   ```bash
   python3 import_admin_data.py
   ```

4. Push to GitHub:
   ```bash
   git add .
   git commit -m "Added new content"
   git push origin main
   ```

## Supported Formats
- `zentora_posts_YYYYMMDD.json`
- `zentora_posts_YYYYMMDD.xlsx`

See `ADMIN_PANEL_GUIDE.md` for complete documentation.
