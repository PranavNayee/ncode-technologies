#!/usr/bin/env bash
# NCode Technologies Social Media Manager — Interactive Quick Command Menu
# Usage: ./quick-commands.sh

set -e

# Pick Python executable
if [ -f "/opt/homebrew/opt/python@3.12/bin/python3.12" ]; then
    PY="/opt/homebrew/opt/python@3.12/bin/python3.12"
else
    PY="python3"
fi

export PYTHONPATH=".venv/lib/python3.12/site-packages:."

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
NC='\033[0m'

clear
echo -e "${CYAN}================================================================${NC}"
echo -e "${CYAN}   🚀 NCODE TECHNOLOGIES SOCIAL MEDIA MANAGER — COMMAND CENTER${NC}"
echo -e "${CYAN}================================================================${NC}\n"

show_menu() {
    echo -e "${BLUE}=== 📅 Content Calendar & Scheduling ===${NC}"
    echo "  1) View Upcoming Content Calendar (Excel / CSV)"
    echo "  2) Dry-Run Today's Scheduled Post (Preview image + caption)"
    echo "  3) Publish Today's Post NOW (Across configured channels)"
    echo "  4) Reset / Generate 14-Day Excel Calendar Template"
    echo ""
    echo -e "${BLUE}=== 🎬 AI Video Reels Studio ===${NC}"
    echo "  5) Generate AI Vertical Reel Preview (9:16 Video)"
    echo "  6) Publish AI Reel NOW to Instagram / FB / YouTube"
    echo ""
    echo -e "${BLUE}=== 🎛️ Management & Health ===${NC}"
    echo "  7) Launch Web Command Center Dashboard (http://localhost:8080)"
    echo "  8) Check Meta Instagram / Facebook Token Health"
    echo "  9) Run Telegram Command Listener (/schedule, /postnow)"
    echo " 10) Run Automated Verification Test Suite"
    echo ""
    echo "  0) Exit"
    echo ""
}

while true; do
    show_menu
    read -p "Select an option [0-10]: " choice
    echo ""

    case $choice in
        1)
            echo -e "${YELLOW}📅 Loading Content Calendar Schedule...${NC}"
            $PY -m src.main --list-calendar
            ;;
        2)
            echo -e "${YELLOW}🧪 Running Dry-Run for Today's Scheduled Post...${NC}"
            $PY -m src.main --dry-run
            ;;
        3)
            read -p "Are you sure you want to PUBLISH live to social media? (y/n): " confirm
            if [[ "$confirm" =~ ^[Yy]$ ]]; then
                echo -e "${GREEN}🚀 Publishing live...${NC}"
                $PY -m src.main
            else
                echo "Canceled."
            fi
            ;;
        4)
            echo -e "${YELLOW}🪄 Generating sample 14-day Content Calendar...${NC}"
            $PY -m src.main --create-sample-calendar
            ;;
        5)
            echo -e "${YELLOW}🎬 Generating AI Reel Preview...${NC}"
            $PY -m src.main --reel --dry-run
            ;;
        6)
            read -p "Publish live Reel to Instagram & YouTube? (y/n): " confirm
            if [[ "$confirm" =~ ^[Yy]$ ]]; then
                echo -e "${GREEN}🎬 Publishing live Reel...${NC}"
                $PY -m src.main --reel
            else
                echo "Canceled."
            fi
            ;;
        7)
            echo -e "${GREEN}🎛️ Launching Web Command Center on http://localhost:8080...${NC}"
            $PY dashboard_server.py
            ;;
        8)
            echo -e "${YELLOW}🛡️ Checking Meta Token Health...${NC}"
            $PY -c "from src.instagram_api import check_token_health; print(check_token_health())"
            ;;
        9)
            echo -e "${CYAN}🤖 Starting Telegram Command Center...${NC}"
            $PY -m src.main --listen-telegram
            ;;
        10)
            echo -e "${YELLOW}🧪 Running Pytest Suite...${NC}"
            $PY -m pytest -q
            ;;
        0)
            echo "Goodbye!"
            exit 0
            ;;
        *)
            echo -e "${RED}Invalid option.${NC}"
            ;;
    esac
    echo ""
    read -p "Press Enter to continue..."
    clear
done
