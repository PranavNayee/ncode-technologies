#!/bin/bash
#
# NCode Technologies System Shutdown Script
#

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}╔═══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                                                               ║${NC}"
echo -e "${BLUE}║       🛑 STOPPING NCODE TECHNOLOGIES SYSTEM 🛑                ║${NC}"
echo -e "${BLUE}║                                                               ║${NC}"
echo -e "${BLUE}╚═══════════════════════════════════════════════════════════════╝${NC}"
echo

# Stop API server
if [ -f logs/api.pid ]; then
    API_PID=$(cat logs/api.pid)
    if kill -0 $API_PID 2>/dev/null; then
        echo -e "${BLUE}Stopping API server (PID: $API_PID)...${NC}"
        kill $API_PID
        echo -e "${GREEN}✅ API server stopped${NC}"
    else
        echo -e "${YELLOW}⚠️  API server not running${NC}"
    fi
    rm logs/api.pid
else
    echo -e "${YELLOW}⚠️  API PID file not found${NC}"
    pkill -f "approval_api.py" 2>/dev/null && echo -e "${GREEN}✅ Killed orphaned API process${NC}" || true
fi

# Stop frontend server
if [ -f logs/frontend.pid ]; then
    FRONTEND_PID=$(cat logs/frontend.pid)
    if kill -0 $FRONTEND_PID 2>/dev/null; then
        echo -e "${BLUE}Stopping frontend server (PID: $FRONTEND_PID)...${NC}"
        kill $FRONTEND_PID
        echo -e "${GREEN}✅ Frontend server stopped${NC}"
    else
        echo -e "${YELLOW}⚠️  Frontend server not running${NC}"
    fi
    rm logs/frontend.pid
else
    echo -e "${YELLOW}⚠️  Frontend PID file not found${NC}"
    pkill -f "http.server.*8000" 2>/dev/null && echo -e "${GREEN}✅ Killed orphaned frontend process${NC}" || true
fi

echo
echo -e "${GREEN}✅ System shutdown complete${NC}"
echo
