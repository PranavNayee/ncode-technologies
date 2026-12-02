#!/bin/bash
#
# NCode Technologies System Startup Script
# Starts both API server and frontend in one command
#

set -e

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}╔═══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                                                               ║${NC}"
echo -e "${BLUE}║      🚀 NCODE TECHNOLOGIES APPROVAL SYSTEM STARTUP 🚀         ║${NC}"
echo -e "${BLUE}║                                                               ║${NC}"
echo -e "${BLUE}╚═══════════════════════════════════════════════════════════════╝${NC}"
echo

# Check if we're in the right directory
if [ ! -f "approval_api.py" ]; then
    echo -e "${RED}❌ Error: approval_api.py not found${NC}"
    echo -e "${YELLOW}Please run this script from the project directory${NC}"
    exit 1
fi

# Run health check first
echo -e "${BLUE}🔍 Running system health check...${NC}"
python3 system_health_check.py > /tmp/health_check.log 2>&1
HEALTH_STATUS=$?

if [ $HEALTH_STATUS -eq 0 ]; then
    echo -e "${GREEN}✅ System health check passed${NC}"
else
    echo -e "${YELLOW}⚠️  System health check found issues (see /tmp/health_check.log)${NC}"
    echo -e "${YELLOW}   Continuing anyway...${NC}"
fi

echo

# Kill any existing processes
echo -e "${BLUE}🧹 Cleaning up old processes...${NC}"
pkill -f "approval_api.py" 2>/dev/null && echo -e "${GREEN}  Killed old API server${NC}" || true
pkill -f "http.server.*8000" 2>/dev/null && echo -e "${GREEN}  Killed old frontend server${NC}" || true

echo

# Start API server
echo -e "${BLUE}🚀 Starting API server on port 5001...${NC}"
python3 approval_api.py > logs/api_server.log 2>&1 &
API_PID=$!
echo -e "${GREEN}  API server started (PID: $API_PID)${NC}"
echo -e "${BLUE}  Logs: logs/api_server.log${NC}"

# Wait for API to start
sleep 2

# Check if API is responding
if curl -s http://localhost:5001/health > /dev/null 2>&1; then
    echo -e "${GREEN}  ✅ API server is responding${NC}"
else
    echo -e "${RED}  ❌ API server not responding${NC}"
    echo -e "${YELLOW}  Check logs/api_server.log for errors${NC}"
fi

echo

# Start frontend server
echo -e "${BLUE}🌐 Starting frontend server on port 8000...${NC}"
cd docs
python3 -m http.server 8000 > ../logs/frontend_server.log 2>&1 &
FRONTEND_PID=$!
cd ..
echo -e "${GREEN}  Frontend server started (PID: $FRONTEND_PID)${NC}"
echo -e "${BLUE}  Logs: logs/frontend_server.log${NC}"

# Wait for frontend to start
sleep 1

echo

# Save PIDs
echo $API_PID > logs/api.pid
echo $FRONTEND_PID > logs/frontend.pid

# Display access information
echo -e "${BLUE}╔═══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                                                               ║${NC}"
echo -e "${BLUE}║                   ✅ SYSTEM READY!                            ║${NC}"
echo -e "${BLUE}║                                                               ║${NC}"
echo -e "${BLUE}╚═══════════════════════════════════════════════════════════════╝${NC}"
echo
echo -e "${GREEN}📱 Access URLs:${NC}"
echo -e "${BLUE}   • Dashboard:    ${NC}http://localhost:8000"
echo -e "${BLUE}   • All Posts:    ${NC}http://localhost:8000/all-posts.html"
echo -e "${BLUE}   • Admin Panel:  ${NC}http://localhost:8000/admin.html"
echo -e "${BLUE}   • About:        ${NC}http://localhost:8000/about.html"
echo -e "${BLUE}   • API Server:   ${NC}http://localhost:5001"
echo
echo -e "${GREEN}📊 Process Info:${NC}"
echo -e "${BLUE}   • API PID:      ${NC}$API_PID"
echo -e "${BLUE}   • Frontend PID: ${NC}$FRONTEND_PID"
echo
echo -e "${GREEN}📝 Logs:${NC}"
echo -e "${BLUE}   • API:          ${NC}tail -f logs/api_server.log"
echo -e "${BLUE}   • Frontend:     ${NC}tail -f logs/frontend_server.log"
echo
echo -e "${YELLOW}⚠️  To stop the system:${NC}"
echo -e "${BLUE}   ./stop_system.sh${NC}"
echo
echo -e "${GREEN}🎉 Opening dashboard in browser...${NC}"

# Open in browser (macOS)
sleep 1
open http://localhost:8000 2>/dev/null || echo -e "${YELLOW}   Please open http://localhost:8000 manually${NC}"

echo
echo -e "${BLUE}Press Ctrl+C to view logs (servers will keep running in background)${NC}"
echo

# Show live logs
trap 'echo -e "\n${YELLOW}Servers still running. Use ./stop_system.sh to stop them.${NC}"; exit 0' INT

# Follow logs
tail -f logs/api_server.log
