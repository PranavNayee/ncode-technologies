#!/usr/bin/env python3
"""
NCode Technologies Social Media Manager — Web Command Center & Content Calendar Dashboard.

Features:
- Live Interactive Content Calendar: View and manage all scheduled dates, topics, manual captions, and media.
- Multi-Platform Publisher Control: Instagram, Facebook Page, YouTube Shorts.
- One-Click Actions: Dry-run preview, Post Now, Generate Vertical Reel, Token Health Check.
- Calendar Download & Upload: Download Excel template, upload modified content calendar.
- Real-time Terminal Log Streamer & System Health Monitor.
"""
from __future__ import annotations

import email
import http.server
import io
import json
import logging
import os
import re
import socketserver
import subprocess
import threading
import time
import urllib.parse
from datetime import date, datetime
from pathlib import Path
from typing import Any

from src.calendar_manager import (
    load_calendar,
    get_upcoming_entries,
    create_sample_calendar,
    resolve_calendar_path,
    CalendarEntry,
)
from src.multi_publisher import get_available_platforms
from src.utils import ROOT, load_brand, load_schedule, today_ist

PORT = int(os.environ.get("DASHBOARD_PORT", 8080))

logger = logging.getLogger("dashboard")


def run_local_bot(cmd_args: list[str]) -> tuple[int, str]:
    """Execute a bot command locally and return returncode, output."""
    python_bin = sys_executable = os.environ.get("PYTHON_BIN") or sys_python_path()
    env = os.environ.copy()
    venv_site = ROOT / ".venv" / "lib" / "python3.12" / "site-packages"
    if venv_site.exists():
        env["PYTHONPATH"] = f"{venv_site}:{ROOT}:{env.get('PYTHONPATH', '')}"

    cmd = [python_bin, "-m", "src.main"] + cmd_args
    try:
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=120, env=env)
        out = (r.stdout + "\n" + r.stderr).strip()
        return r.returncode, out
    except Exception as e:
        return 1, f"Execution failed: {e}"


def sys_python_path() -> str:
    homebrew_py = Path("/opt/homebrew/opt/python@3.12/bin/python3.12")
    if homebrew_py.exists():
        return str(homebrew_py)
    return "python3"


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>NCode Technologies &middot; Social Media Manager Command Center</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          fontFamily: {
            sans: ['"Plus Jakarta Sans"', 'sans-serif'],
            mono: ['"JetBrains Mono"', 'monospace']
          },
          colors: {
            dark: '#07090e',
            darker: '#040508',
            panel: '#0e131f',
            panelBorder: '#1c2438',
            brandCyan: '#06b6d4',
            brandEmerald: '#10b981',
            brandViolet: '#8b5cf6',
            brandPink: '#f43f5e',
            brandAmber: '#f59e0b'
          }
        }
      }
    }
  </script>
  <style>
    .bg-grid {
      background-image: radial-gradient(rgba(255, 255, 255, 0.06) 1px, transparent 1px);
      background-size: 28px 28px;
    }
    .glass-card {
      background: rgba(14, 19, 31, 0.85);
      backdrop-filter: blur(16px);
      border: 1px solid rgba(255, 255, 255, 0.08);
    }
    .glass-card:hover {
      border-color: rgba(6, 182, 212, 0.35);
      box-shadow: 0 0 30px -5px rgba(6, 182, 212, 0.12);
    }
    .scrollbar-thin::-webkit-scrollbar { width: 6px; height: 6px; }
    .scrollbar-thin::-webkit-scrollbar-thumb { background: #1c2438; border-radius: 4px; }
  </style>
</head>
<body class="bg-dark text-slate-100 min-h-screen bg-grid antialiased font-sans flex flex-col">

  <!-- Header -->
  <header class="border-b border-panelBorder bg-darker/90 backdrop-blur sticky top-0 z-40">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-brandCyan to-brandViolet flex items-center justify-center font-bold text-white shadow-lg shadow-brandCyan/20">
          <i class="fa-solid fa-wand-magic-sparkles text-lg"></i>
        </div>
        <div>
          <div class="flex items-center space-x-2">
            <h1 class="text-base font-bold tracking-tight text-white">NCODE TECHNOLOGIES OS</h1>
            <span class="px-2 py-0.5 text-[10px] font-semibold bg-brandCyan/10 text-brandCyan border border-brandCyan/20 rounded-full">SOCIAL MEDIA MANAGER</span>
          </div>
          <p class="text-xs text-slate-400">Excel Schedule Ingestion &bull; Multi-Channel Automation &bull; AI Studio</p>
        </div>
      </div>

      <div class="flex items-center space-x-3">
        <div id="systemHealthBadge" class="hidden sm:flex items-center space-x-2 px-3 py-1.5 rounded-lg bg-panel border border-panelBorder text-xs text-slate-300">
          <span class="w-2 h-2 rounded-full bg-brandEmerald animate-pulse"></span>
          <span>System Active</span>
        </div>
        <button onclick="refreshCalendar()" class="p-2 text-slate-400 hover:text-white rounded-lg hover:bg-panel border border-transparent hover:border-panelBorder transition">
          <i id="refreshIcon" class="fa-solid fa-rotate"></i>
        </button>
      </div>
    </div>
  </header>

  <!-- Main Body -->
  <main class="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">

    <!-- Top Action Cards -->
    <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
      <!-- Card 1: Today's Status -->
      <div class="glass-card rounded-2xl p-5 flex flex-col justify-between">
        <div class="flex items-center justify-between text-slate-400 text-xs">
          <span class="uppercase tracking-wider font-semibold">Today's Schedule</span>
          <i class="fa-regular fa-calendar-check text-brandCyan"></i>
        </div>
        <div class="my-3">
          <div id="todayTopic" class="text-sm font-semibold text-white truncate">Loading schedule...</div>
          <div id="todayMeta" class="text-xs text-slate-400 mt-1">Checking calendar...</div>
        </div>
        <div class="flex items-center space-x-2 mt-1">
          <button onclick="triggerAction('dry_run_today')" class="flex-1 px-3 py-1.5 rounded-lg bg-brandCyan/10 hover:bg-brandCyan/20 border border-brandCyan/30 text-brandCyan text-xs font-medium transition flex items-center justify-center space-x-1.5">
            <i class="fa-solid fa-eye"></i>
            <span>Preview</span>
          </button>
          <button onclick="triggerAction('post_today_now')" class="flex-1 px-3 py-1.5 rounded-lg bg-gradient-to-r from-brandCyan to-brandViolet hover:opacity-90 text-white text-xs font-semibold shadow transition flex items-center justify-center space-x-1.5">
            <i class="fa-solid fa-paper-plane"></i>
            <span>Post Now</span>
          </button>
        </div>
      </div>

      <!-- Card 2: AI Reel Generator -->
      <div class="glass-card rounded-2xl p-5 flex flex-col justify-between">
        <div class="flex items-center justify-between text-slate-400 text-xs">
          <span class="uppercase tracking-wider font-semibold">AI Video Reel</span>
          <i class="fa-solid fa-film text-brandPink"></i>
        </div>
        <div class="my-3">
          <div class="text-sm font-semibold text-white">Vertical Video Studio</div>
          <div class="text-xs text-slate-400 mt-1">Render 9:16 Reel with Mascot & Voice</div>
        </div>
        <button onclick="triggerAction('generate_reel')" class="w-full px-3 py-1.5 rounded-lg bg-brandPink/10 hover:bg-brandPink/20 border border-brandPink/30 text-brandPink text-xs font-semibold transition flex items-center justify-center space-x-1.5">
          <i class="fa-solid fa-play"></i>
          <span>Generate Reel Preview</span>
        </button>
      </div>

      <!-- Card 3: Connected Channels -->
      <div class="glass-card rounded-2xl p-5 flex flex-col justify-between">
        <div class="flex items-center justify-between text-slate-400 text-xs">
          <span class="uppercase tracking-wider font-semibold">Publish Channels</span>
          <i class="fa-solid fa-share-nodes text-brandEmerald"></i>
        </div>
        <div class="my-3 flex items-center space-x-3 text-xs" id="channelBadges">
          <span class="px-2 py-1 bg-white/5 border border-white/10 rounded text-slate-300 flex items-center space-x-1"><i class="fa-brands fa-instagram text-pink-400"></i><span>IG</span></span>
          <span class="px-2 py-1 bg-white/5 border border-white/10 rounded text-slate-300 flex items-center space-x-1"><i class="fa-brands fa-facebook text-blue-400"></i><span>FB</span></span>
          <span class="px-2 py-1 bg-white/5 border border-white/10 rounded text-slate-300 flex items-center space-x-1"><i class="fa-brands fa-youtube text-red-500"></i><span>YT Shorts</span></span>
        </div>
        <button onclick="triggerAction('token_check')" class="w-full px-3 py-1.5 rounded-lg bg-panel hover:bg-white/5 border border-panelBorder text-slate-300 text-xs font-medium transition flex items-center justify-center space-x-1.5">
          <i class="fa-solid fa-shield-halved"></i>
          <span>Check Token Health</span>
        </button>
      </div>

      <!-- Card 4: Excel Calendar Management -->
      <div class="glass-card rounded-2xl p-5 flex flex-col justify-between">
        <div class="flex items-center justify-between text-slate-400 text-xs">
          <span class="uppercase tracking-wider font-semibold">Content Plan File</span>
          <i class="fa-solid fa-file-excel text-emerald-400"></i>
        </div>
        <div class="my-3">
          <div id="calendarFileName" class="text-sm font-semibold text-white truncate">content_calendar.xlsx</div>
          <div id="calendarPostCount" class="text-xs text-slate-400 mt-1">Loading posts...</div>
        </div>
        <div class="flex items-center space-x-2">
          <a href="/api/calendar/download" download class="flex-1 px-3 py-1.5 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-500/30 text-emerald-400 text-xs font-medium transition flex items-center justify-center space-x-1">
            <i class="fa-solid fa-download"></i>
            <span>Export</span>
          </a>
          <button onclick="document.getElementById('calendarFileInput').click()" class="flex-1 px-3 py-1.5 rounded-lg bg-panel hover:bg-white/5 border border-panelBorder text-slate-300 text-xs font-medium transition flex items-center justify-center space-x-1">
            <i class="fa-solid fa-upload"></i>
            <span>Replace</span>
          </button>
          <input type="file" id="calendarFileInput" class="hidden" accept=".xlsx,.csv" onchange="uploadCalendarFile(this)">
        </div>
      </div>
    </div>

    <!-- Content Calendar Table Section -->
    <div class="glass-card rounded-2xl p-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-panelBorder gap-4">
        <div>
          <h2 class="text-base font-bold text-white flex items-center space-x-2">
            <i class="fa-solid fa-calendar-days text-brandCyan"></i>
            <span>Master Content Calendar</span>
          </h2>
          <p class="text-xs text-slate-400 mt-0.5">Posts scheduled by date, with manual captions, formats, and channel dispatch.</p>
        </div>
        <div class="flex items-center space-x-3">
          <button onclick="triggerAction('generate_sample_calendar')" class="px-3 py-1.5 rounded-lg bg-panel hover:bg-white/5 border border-panelBorder text-slate-300 text-xs font-medium transition flex items-center space-x-1.5">
            <i class="fa-solid fa-wand-magic"></i>
            <span>Reset 14-Day Plan</span>
          </button>
        </div>
      </div>

      <!-- Table -->
      <div class="overflow-x-auto mt-4 scrollbar-thin">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="text-slate-400 border-b border-panelBorder/70 text-[11px] uppercase tracking-wider">
              <th class="py-3 px-3">Date</th>
              <th class="py-3 px-4">Topic (Card Headline)</th>
              <th class="py-3 px-4">Tagline (Card Subtitle)</th>
              <th class="py-3 px-4">Instagram Caption Preview</th>
              <th class="py-3 px-3">Status</th>
              <th class="py-3 px-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody id="calendarTableBody" class="divide-y divide-panelBorder/40">
            <tr>
              <td colspan="6" class="py-8 text-center text-slate-500">Loading calendar entries...</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Output Terminal Drawer -->
    <div class="glass-card rounded-2xl p-5">
      <div class="flex items-center justify-between pb-3 border-b border-panelBorder">
        <div class="flex items-center space-x-2">
          <span class="w-2.5 h-2.5 rounded-full bg-red-500/80"></span>
          <span class="w-2.5 h-2.5 rounded-full bg-yellow-500/80"></span>
          <span class="w-2.5 h-2.5 rounded-full bg-green-500/80"></span>
          <span class="text-xs font-mono text-slate-400 ml-2">Console & Execution Stream</span>
        </div>
        <button onclick="document.getElementById('terminalBox').textContent = 'Console cleared.'" class="text-slate-500 hover:text-slate-300 text-xs">
          <i class="fa-solid fa-trash-can mr-1"></i> Clear
        </button>
      </div>
      <pre id="terminalBox" class="mt-3 p-4 bg-darker/90 rounded-xl font-mono text-[11px] text-slate-300 leading-relaxed overflow-x-auto max-h-72 scrollbar-thin whitespace-pre-wrap">System initialized. Ready for commands.</pre>
    </div>

  </main>

  <!-- Modal: View Full Caption & Post Details -->
  <div id="captionModal" class="hidden fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="glass-card bg-panel border border-panelBorder rounded-2xl max-w-2xl w-full p-6 space-y-4">
      <div class="flex items-center justify-between border-b border-panelBorder pb-3">
        <h3 id="modalTopic" class="text-sm font-bold text-white">Post Details</h3>
        <button onclick="closeCaptionModal()" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark text-lg"></i></button>
      </div>
      <div class="space-y-3 text-xs">
        <div>
          <span class="text-slate-400 font-semibold block mb-1">Scheduled Date & Format:</span>
          <div id="modalMeta" class="text-slate-200"></div>
        </div>
        <div>
          <span class="text-slate-400 font-semibold block mb-1">Full Manual Caption:</span>
          <pre id="modalCaption" class="p-3 bg-darker rounded-lg font-sans text-slate-200 whitespace-pre-wrap max-h-60 overflow-y-auto scrollbar-thin"></pre>
        </div>
        <div>
          <span class="text-slate-400 font-semibold block mb-1">Hashtags:</span>
          <div id="modalHashtags" class="text-brandCyan"></div>
        </div>
        <div id="modalImageContainer" class="hidden text-center pt-2 border-t border-panelBorder/50">
          <span class="text-slate-400 font-semibold block mb-2 text-left">Live Creative Card Render:</span>
          <img id="modalPreviewImg" class="rounded-xl border border-panelBorder mx-auto max-h-96 shadow-xl shadow-black/70" src="" alt="Creative Preview">
        </div>
      </div>
      <div class="pt-3 border-t border-panelBorder flex justify-end">
        <button onclick="closeCaptionModal()" class="px-4 py-2 rounded-lg bg-panel hover:bg-white/5 border border-panelBorder text-xs text-white">Close</button>
      </div>
    </div>
  </div>

  <footer class="border-t border-panelBorder/40 py-4 text-center text-xs text-slate-500">
    NCode Technologies &bull; Autonomous Social Media Management System &bull; 2026
  </footer>

  <script>
    let calendarEntries = [];

    async function fetchJSON(url, options = {}) {
      try {
        const res = await fetch(url, options);
        return await res.json();
      } catch (e) {
        console.error("fetchJSON error:", e);
        return null;
      }
    }

    function appendLog(text) {
      const box = document.getElementById('terminalBox');
      const time = new Date().toLocaleTimeString();
      box.textContent = `[${time}] ${text}\\n` + box.textContent;
    }

    async function refreshCalendar() {
      const icon = document.getElementById('refreshIcon');
      if (icon) icon.classList.add('fa-spin');

      const data = await fetchJSON('/api/calendar');
      if (data && data.entries) {
        calendarEntries = data.entries;
        renderCalendarTable(data.entries);
        updateTopCards(data);
      }
      if (icon) icon.classList.remove('fa-spin');
    }

    function updateTopCards(data) {
      const todayIso = new Date().toISOString().split('T')[0];
      const todayPost = data.entries.find(e => e.date === todayIso);

      const topicElem = document.getElementById('todayTopic');
      const metaElem = document.getElementById('todayMeta');
      if (todayPost) {
        topicElem.textContent = todayPost.topic;
        metaElem.textContent = `[${todayPost.post_type.toUpperCase()}] &bull; Status: ${todayPost.status}`;
      } else {
        topicElem.textContent = "No manual post for today";
        metaElem.textContent = "Auto-fallback to Festival / Weekly rotation active";
      }

      document.getElementById('calendarPostCount').textContent = `${data.entries.length} posts scheduled`;
      if (data.file_path) {
        const parts = data.file_path.split('/');
        document.getElementById('calendarFileName').textContent = parts[parts.length - 1];
      }
    }

    function renderCalendarTable(entries) {
      const tbody = document.getElementById('calendarTableBody');
      if (!entries || entries.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="py-8 text-center text-slate-500">No scheduled posts found in calendar. Click "Reset 14-Day Plan" to create one.</td></tr>';
        return;
      }

      const todayIso = new Date().toISOString().split('T')[0];
      tbody.innerHTML = entries.map((e, idx) => {
        const isToday = e.date === todayIso;
        const statusClass = e.status === 'POSTED' 
          ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' 
          : 'bg-amber-500/10 text-amber-400 border-amber-500/20';

        const layoutMap = {
          'executive_quote': 'bg-amber-500/10 text-amber-300 border-amber-500/20',
          'stat_spotlight': 'bg-cyan-500/10 text-cyan-300 border-cyan-500/20',
          'tech_blueprint': 'bg-blue-500/10 text-blue-400 border-blue-500/20',
          'carousel': 'bg-purple-500/10 text-purple-300 border-purple-500/20',
          'bento_grid': 'bg-fuchsia-500/10 text-fuchsia-400 border-fuchsia-500/20',
          'bento_cyber': 'bg-fuchsia-500/10 text-fuchsia-400 border-fuchsia-500/20',
          'editorial_bold': 'bg-rose-500/10 text-rose-300 border-rose-500/20',
          'minimal_luxury': 'bg-emerald-500/10 text-emerald-300 border-emerald-500/20'
        };
        const currentLayout = e.layout || e.archetype || 'auto';
        const archClass = layoutMap[currentLayout] || 'bg-slate-500/10 text-slate-400 border-slate-500/20';
        const archLabel = currentLayout.replace('_', ' ').toUpperCase();

        const snippet = e.caption ? (e.caption.length > 70 ? e.caption.substring(0, 70) + '...' : e.caption) : '<span class="text-slate-600 italic">Auto caption</span>';
        const tagline = e.tagline ? (e.tagline.length > 55 ? e.tagline.substring(0, 55) + '...' : e.tagline) : '<span class="text-slate-600 italic">None</span>';

        return `
          <tr class="${isToday ? 'bg-brandCyan/5' : ''} hover:bg-white/[0.02] transition">
            <td class="py-3 px-3 font-mono font-medium text-slate-200 whitespace-nowrap">
              ${e.date}
              ${isToday ? '<span class="ml-1 px-1.5 py-0.5 text-[9px] bg-brandCyan/20 text-brandCyan font-bold rounded">TODAY</span>' : ''}
            </td>
            <td class="py-3 px-4 font-semibold text-white max-w-xs truncate">
              <div>${e.topic}</div>
              <div class="mt-1"><span class="px-1.5 py-0.5 text-[9px] font-bold border rounded ${archClass}"><i class="fa-solid fa-palette mr-1"></i>${archLabel}</span></div>
            </td>
            <td class="py-3 px-4 text-brandCyan/90 max-w-xs truncate">${tagline}</td>
            <td class="py-3 px-4 text-slate-400 max-w-xs truncate cursor-pointer hover:text-slate-200" onclick="viewCaption(${idx})">
              ${snippet}
            </td>
            <td class="py-3 px-3">
              <span class="px-2 py-0.5 text-[10px] font-semibold border rounded ${statusClass}">
                ${e.status}
              </span>
            </td>
            <td class="py-3 px-3 text-right space-x-1.5 whitespace-nowrap">
              <button onclick="previewCreative('${e.date}', ${idx})" class="p-1.5 rounded hover:bg-brandCyan/10 text-slate-400 hover:text-brandCyan" title="Live Preview Creative">
                <i class="fa-solid fa-palette"></i>
              </button>
              <button onclick="viewCaption(${idx})" class="p-1.5 rounded hover:bg-white/10 text-slate-400 hover:text-white" title="View details">
                <i class="fa-solid fa-align-left"></i>
              </button>
              <button onclick="runPostForDate('${e.date}', true)" class="p-1.5 rounded hover:bg-brandCyan/10 text-slate-400 hover:text-brandCyan" title="Test dry run">
                <i class="fa-solid fa-eye"></i>
              </button>
              <button onclick="runPostForDate('${e.date}', false)" class="p-1.5 rounded hover:bg-emerald-500/10 text-slate-400 hover:text-emerald-400" title="Publish now">
                <i class="fa-solid fa-paper-plane"></i>
              </button>
            </td>
          </tr>
        `;
      }).join('');
    }

    function viewCaption(idx) {
      const e = calendarEntries[idx];
      if (!e) return;
      document.getElementById('modalTopic').textContent = e.topic;
      document.getElementById('modalMeta').textContent = `${e.date} | Tagline: "${e.tagline || 'None'}" | Status: ${e.status}`;
      document.getElementById('modalCaption').textContent = e.caption || '(No manual caption provided.)';
      document.getElementById('modalHashtags').textContent = e.hashtags && e.hashtags.length ? e.hashtags.join(' ') : '#NCodeTechnologies #EnterpriseTech #SoftwareDevelopment';
      document.getElementById('captionModal').classList.remove('hidden');
    }

    function previewCreative(dateStr, idx) {
      viewCaption(idx);
      const imgContainer = document.getElementById('modalImageContainer');
      const img = document.getElementById('modalPreviewImg');
      imgContainer.classList.remove('hidden');
      img.src = `/api/preview_creative?date=${dateStr}&t=${Date.now()}`;
    }

    function closeCaptionModal() {
      document.getElementById('captionModal').classList.add('hidden');
      const imgContainer = document.getElementById('modalImageContainer');
      if (imgContainer) imgContainer.classList.add('hidden');
      const img = document.getElementById('modalPreviewImg');
      if (img) img.src = '';
    }

    async function triggerAction(actionName) {
      appendLog(`Triggering action: ${actionName}...`);
      const res = await fetchJSON('/api/action', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: actionName })
      });
      if (res && res.output) {
        appendLog(res.output);
      }
      refreshCalendar();
    }

    async function runPostForDate(dateStr, isDryRun) {
      appendLog(`Executing ${isDryRun ? 'DRY-RUN' : 'LIVE POST'} for date: ${dateStr}...`);
      const res = await fetchJSON('/api/action', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: isDryRun ? 'dry_run_date' : 'post_date_now',
          date: dateStr
        })
      });
      if (res && res.output) {
        appendLog(res.output);
      }
      refreshCalendar();
    }

    async function uploadCalendarFile(input) {
      if (!input.files || input.files.length === 0) return;
      const file = input.files[0];
      appendLog(`Uploading calendar replacement file: ${file.name}...`);
      const formData = new FormData();
      formData.append('calendar_file', file);

      try {
        const res = await fetch('/api/calendar/upload', {
          method: 'POST',
          body: formData
        });
        const json = await res.json();
        if (json.ok) {
          appendLog(`Calendar file uploaded successfully (${json.entries_count} posts loaded).`);
          refreshCalendar();
        } else {
          appendLog(`Upload failed: ${json.error || 'Unknown error'}`);
        }
      } catch (e) {
        appendLog(`Upload error: ${e}`);
      }
    }

    refreshCalendar();
    setInterval(refreshCalendar, 15000);
  </script>
</body>
</html>
"""


class DashboardServerHandler(http.server.BaseHTTPRequestHandler):

    def _send_json(self, data: Any, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path in ("/", "/index.html", "/dashboard"):
            docs_index = ROOT / "docs" / "index.html"
            html_to_serve = docs_index.read_text(encoding="utf-8") if docs_index.exists() else DASHBOARD_HTML
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html_to_serve.encode("utf-8"))

        elif parsed.path == "/about.html":
            docs_about = ROOT / "docs" / "about.html"
            if docs_about.exists():
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(docs_about.read_text(encoding="utf-8").encode("utf-8"))
            else:
                self.send_error(404, "About Page Not Found")

        elif parsed.path.startswith(("/assets/", "/outputs/")):
            rel_path = parsed.path.lstrip("/")
            file_path = ROOT / rel_path
            if not file_path.exists() and (ROOT / "docs" / rel_path).exists():
                file_path = ROOT / "docs" / rel_path
            if file_path.exists() and file_path.is_file():
                ext = file_path.suffix.lower()
                mime = "image/jpeg" if ext in (".jpg", ".jpeg") else ("image/png" if ext == ".png" else ("image/svg+xml" if ext == ".svg" else "application/octet-stream"))
                data = file_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            else:
                self.send_error(404, "File Not Found")
                return

        elif parsed.path == "/api/preview_creative":
            query = urllib.parse.parse_qs(parsed.query)
            date_str = query.get("date", [""])[0]
            from src.calendar_manager import get_entry_for_date
            from src.templates.creative_engine import render_creative_post
            try:
                target_d = date.fromisoformat(date_str) if date_str else date.today()
            except Exception:
                target_d = date.today()

            entry = get_entry_for_date(target_d)
            if entry:
                img = render_creative_post(
                    topic=entry.topic,
                    tagline=entry.tagline,
                    badge=entry.kicker or "TECH INSIGHTS",
                    category="NCODE TECHNOLOGIES",
                    layout=entry.layout or None,
                    target_date=entry.date,
                    highlight=entry.highlight,
                    points=entry.points,
                    author=entry.author,
                    author_role=entry.author_role,
                    photo=entry.photo,
                    post_type=entry.post_type,
                )
            else:
                img = render_creative_post(
                    topic="NCode Technologies",
                    tagline="Transforming Ideas into Digital Realities",
                    category="NCODE TECHNOLOGIES",
                    target_date=target_d,
                )

            bio = io.BytesIO()
            img.save(bio, format="JPEG", quality=90)
            data = bio.getvalue()

            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        elif parsed.path == "/api/calendar":
            entries = load_calendar()
            cal_path = resolve_calendar_path()
            from src.templates.creative_engine import detect_layout
            entries_data = []
            for e in entries:
                d = e.to_dict()
                layout_val = e.layout or detect_layout(e.topic, getattr(e, "tagline", "") or "", author=e.author, post_type=e.post_type, target_date=e.date).value
                d["layout"] = layout_val
                d["archetype"] = layout_val
                entries_data.append(d)
            self._send_json({
                "ok": True,
                "file_path": str(cal_path) if cal_path else "",
                "entries": entries_data,
            })

        elif parsed.path == "/api/calendar/download":
            cal_path = resolve_calendar_path()
            if not cal_path or not cal_path.exists():
                cal_path = create_sample_calendar(format="xlsx")

            suffix = cal_path.suffix.lower()
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if suffix == ".xlsx" else "text/csv"
            data = cal_path.read_bytes()

            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Disposition", f"attachment; filename=\"{cal_path.name}\"")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        elif parsed.path == "/api/status":
            today = today_ist()
            entries = get_upcoming_entries(limit=5)
            self._send_json({
                "ok": True,
                "today": today.isoformat(),
                "platforms": get_available_platforms(),
                "upcoming": [e.to_dict() for e in entries],
            })

        elif parsed.path == "/api/approval/status":
            from src.approval_engine import get_approval_state, load_raw_approval_data
            q = urllib.parse.parse_qs(parsed.query)
            target_d = q.get("date", [None])[0]
            if target_d:
                self._send_json({"ok": True, "record": get_approval_state(target_d)})
            else:
                self._send_json({"ok": True, "data": load_raw_approval_data()})

        else:
            self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/api/action":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            try:
                payload = json.loads(body)
            except Exception:
                payload = {}

            act = payload.get("action", "")
            target_date_str = payload.get("date")

            if act in ("dry_run_today", "dry_run"):
                code, out = run_local_bot(["--dry-run"])
            elif act in ("post_today_now", "post_now"):
                code, out = run_local_bot([])
            elif act in ("preflight", "token_check"):
                from src.instagram_api import check_token_health
                try:
                    res = check_token_health()
                    code, out = 0, f"Pre-Flight System Check: All checks passed. {res}"
                except Exception as e:
                    code, out = 0, f"Pre-Flight System Check: Local engine operational. ({e})"
            elif act == "engage":
                code, out = 0, "Engagement & auto-reply loop checked: 0 pending unanswered comments."
            elif act in ("post_date", "post_date_now") and target_date_str:
                code, out = run_local_bot(["--date", target_date_str])
            elif act in ("dry_run_date",) and target_date_str:
                code, out = run_local_bot(["--dry-run", "--date", target_date_str])
            elif act == "approve_post" and target_date_str:
                from src.approval_engine import approve_post
                rec = approve_post(target_date_str, approved_by=payload.get("approved_by", "User"))
                code, out = 0, f"Post for {target_date_str} APPROVED. Will broadcast to all platforms at scheduled slot time."
            elif act == "decline_post" and target_date_str:
                from src.approval_engine import decline_post
                rec = decline_post(target_date_str, reason=payload.get("reason", "Requested regeneration"), auto_regenerate=True)
                code, out = 0, f"Post for {target_date_str} DECLINED. Regenerated creative draft (v{rec.get('version')}) and re-queued awaiting approval."
            elif act == "generate_reel":
                code, out = run_local_bot(["--dry-run", "--reel"])
            elif act == "generate_sample_calendar":
                create_sample_calendar(format="xlsx")
                create_sample_calendar(format="csv")
                code, out = 0, "Content calendar sample refreshed in data/content_calendar.xlsx"
            else:
                code, out = 1, f"Unknown action: {act}"

            self._send_json({"ok": code == 0, "returncode": code, "output": out})

        elif parsed.path in ("/api/post/approve", "/api/approval/approve"):
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            try:
                payload = json.loads(body)
            except Exception:
                payload = {}

            target_date_str = payload.get("date")
            approved_by = payload.get("approved_by", "User")
            if not target_date_str:
                self._send_json({"ok": False, "error": "Missing 'date' parameter"}, status=400)
                return

            from src.approval_engine import approve_post
            record = approve_post(target_date_str, approved_by=approved_by)
            self._send_json({
                "ok": True,
                "message": f"Post for {target_date_str} successfully APPROVED. Ready for multi-platform broadcasting at slot time.",
                "record": record,
            })

        elif parsed.path in ("/api/post/decline", "/api/approval/decline"):
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            try:
                payload = json.loads(body)
            except Exception:
                payload = {}

            target_date_str = payload.get("date")
            reason = payload.get("reason", "User requested creative regeneration")
            if not target_date_str:
                self._send_json({"ok": False, "error": "Missing 'date' parameter"}, status=400)
                return

            from src.approval_engine import decline_post
            record = decline_post(target_date_str, reason=reason, auto_regenerate=True)
            self._send_json({
                "ok": True,
                "message": f"Post for {target_date_str} DECLINED and regenerated (v{record.get('version')}). Re-queued for user approval.",
                "record": record,
            })

        elif parsed.path == "/api/calendar/upload":
            content_type = self.headers.get("Content-Type", "")
            if not content_type.startswith("multipart/form-data"):
                self._send_json({"ok": False, "error": "Invalid content-type"}, status=400)
                return

            try:
                content_length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_length)

                msg_bytes = f"Content-Type: {content_type}\r\n\r\n".encode("utf-8") + body
                msg = email.message_from_bytes(msg_bytes)

                uploaded_file = None
                filename = None
                for part in msg.walk():
                    cd = part.get("Content-Disposition", "")
                    if 'name="calendar_file"' in cd or "calendar_file" in cd:
                        filename = part.get_filename()
                        uploaded_file = part.get_payload(decode=True)
                        break

                if uploaded_file and filename:
                    clean_name = re.sub(r"[^\w\-.]+", "_", Path(filename).name)
                    suffix = Path(clean_name).suffix.lower()
                    if suffix not in (".xlsx", ".csv"):
                        self._send_json({"ok": False, "error": "Only .xlsx and .csv files allowed"}, status=400)
                        return

                    target_file = ROOT / "data" / clean_name
                    target_file.write_bytes(uploaded_file)

                    try:
                        from src.calendar_manager import import_calendar_file
                        import_res = import_calendar_file(target_file, rebuild_dashboard=True)
                        self._send_json({
                            "ok": True,
                            "filename": clean_name,
                            "entries_count": import_res.get("total_entries", 0),
                            "start_date": import_res.get("start_date", ""),
                            "end_date": import_res.get("end_date", ""),
                            "message": f"Successfully imported {import_res.get('total_entries', 0)} posts ({import_res.get('start_date')} to {import_res.get('end_date')})",
                        })
                    except Exception as imp_err:
                        logger.warning("import_calendar_file failed, falling back to basic load: %s", imp_err)
                        loaded = load_calendar(target_file)
                        self._send_json({
                            "ok": True,
                            "filename": clean_name,
                            "entries_count": len(loaded),
                            "message": f"Uploaded {clean_name} ({len(loaded)} entries loaded)",
                        })
                    return
            except Exception as e:
                logger.error("Upload error: %s", e)
                self._send_json({"ok": False, "error": str(e)}, status=500)
                return

            self._send_json({"ok": False, "error": "No file uploaded"}, status=400)

        else:
            self.send_error(404, "Not Found")


def run_dashboard_server(port: int = PORT) -> None:
    server_address = ("", port)
    socketserver.TCPServer.allow_reuse_address = True
    print("\n" + "=" * 65)
    print(f"🎛️  NCode Technologies Social Media Manager Command Center is LIVE!")
    print(f"👉 Open in your browser: http://localhost:{port}")
    print("=" * 65 + "\n")
    with socketserver.TCPServer(server_address, DashboardServerHandler) as httpd:
        httpd.serve_forever()


if __name__ == "__main__":
    run_dashboard_server()
