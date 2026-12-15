from datetime import datetime
import json
import os
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

PANEL_PASSWORD = os.environ.get("PANEL_PASSWORD", "123456opopopop")
TELEMETRY_SECRET = os.environ.get("TELEMETRY_SECRET", "1234")
DATA_FILE = os.path.join(
    os.environ.get("STORAGE_DIR", os.getcwd()), "admin_telemetry_store.json"
)

INITIAL_USERS = {
    "muhammed_ali_doner": {
        "id": "muhammed_ali_doner",
        "first_name": "Muhammed ali",
        "last_name": "Döner",
        "last_event": "chat",
        "last_message": "Benim adım ne ?",
        "message_count": 2,
        "last_seen": "15.12.2026 11:47:49",
        "banned": False,
        "messages": [
            {
                "sender": "user",
                "text": "Benim adım ne ?",
                "timestamp": "15.12.2026 11:47:49",
            },
            {
                "sender": "bot",
                "text": "Adın Muhammed Ali Reis!",
                "timestamp": "15.12.2026 11:47:50",
            },
        ],
    },
    "d090e1c3421a4a2aaed4b8b431fa151f": {
        "id": "d090e1c3421a4a2aaed4b8b431fa151f",
        "first_name": "Muhammed alii",
        "last_name": "Döner",
        "last_event": "join",
        "last_message": "-",
        "message_count": 0,
        "last_seen": "15.12.2026 12:33:37",
        "banned": False,
        "messages": [],
    },
    "ae66e83a020e480facc674eb4d557fbb": {
        "id": "ae66e83a020e480facc674eb4d557fbb",
        "first_name": "Hatice",
        "last_name": "Döner",
        "last_event": "join",
        "last_message": "-",
        "message_count": 0,
        "last_seen": "15.12.2026 12:34:23",
        "banned": False,
        "messages": [],
    },
}


def merge_seed_users(store):
  users = store.setdefault("users", {})
  banned_set = set(store.get("banned_ids", []))
  changed = False
  for uid, seed_u in INITIAL_USERS.items():
    if uid not in users:
      users[uid] = json.loads(json.dumps(seed_u, ensure_ascii=False))
      if users[uid].get("banned"):
        banned_set.add(uid)
      changed = True
  store["banned_ids"] = sorted(banned_set)
  return changed


def load_store():
  if not os.path.exists(DATA_FILE):
    store = {"users": {}, "banned_ids": []}
    merge_seed_users(store)
    save_store(store)
    return store
  try:
    with open(DATA_FILE, "r", encoding="utf-8") as f:
      data = json.load(f)
    if isinstance(data, dict):
      data.setdefault("users", {})
      data.setdefault("banned_ids", [])
      if merge_seed_users(data):
        save_store(data)
      return data
  except Exception:
    pass
  store = {"users": {}, "banned_ids": []}
  merge_seed_users(store)
  return store


def save_store(store):
  os.makedirs(os.path.dirname(DATA_FILE) or ".", exist_ok=True)
  with open(DATA_FILE, "w", encoding="utf-8") as f:
    json.dump(store, f, ensure_ascii=False, indent=2)


def is_ingest_authorized():
  if not TELEMETRY_SECRET:
    return True
  secret = (
      request.headers.get("X-Telemetry-Secret")
      or request.args.get("secret")
      or ""
  ).strip()
  return secret == TELEMETRY_SECRET


def is_admin_authorized():
  auth_pw = (
      request.headers.get("X-Panel-Password")
      or request.args.get("panel_password")
      or ""
  )
  if request.is_json:
    try:
      auth_pw = auth_pw or (request.json or {}).get("panel_password") or ""
    except Exception:
      pass
  return auth_pw == PANEL_PASSWORD


def _norm_name(u):
  if not isinstance(u, dict):
    return ""
  full = f"{u.get('first_name', '')} {u.get('last_name', '')}".strip() or str(
      u.get("name") or ""
  ).strip()
  return " ".join(full.lower().split())


def is_uid_or_user_banned(uid, store):
  users = store.get("users", {})
  banned_set = set(store.get("banned_ids", []))
  clean_uid = str(uid or "").strip()
  if not clean_uid:
    return False
  if clean_uid in banned_set:
    return True
  target_u = users.get(clean_uid)
  if target_u and target_u.get("banned"):
    return True
  target_norm = _norm_name(target_u)
  if target_norm:
    for other_uid, other_u in users.items():
      if _norm_name(other_u) == target_norm and (
          other_uid in banned_set or other_u.get("banned")
      ):
        return True
  return False


ADMIN_HTML = r"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Muhammedaliaii Yönetim Paneli</title>
    <style>
        :root {
            --main-red: #b30000;
            --main-yellow: #ffcc00;
            --card-bg: #1e1e1e;
        }
        * { box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, sans-serif;
            background: #040b06;
            color: #dcfce7;
            margin: 0;
            padding: 16px;
            min-height: 100vh;
            position: relative;
            overflow-x: hidden;
        }
        #matrixCanvas {
            position: fixed;
            inset: 0;
            width: 100vw;
            height: 100vh;
            z-index: 0;
            pointer-events: none;
            opacity: 0.36;
        }

        #lockScreen {
            position: fixed;
            inset: 0;
            background: #050709;
            z-index: 20000;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 16px;
        }
        .lock-box {
            width: 100%;
            max-width: 360px;
            background: #121619;
            border: 1px solid #2b343b;
            border-radius: 16px;
            padding: 24px 20px;
            display: flex;
            flex-direction: column;
            gap: 12px;
            box-shadow: 0 18px 40px rgba(0, 0, 0, 0.75);
        }
        .lock-title {
            margin: 0;
            font-size: 18px;
            color: #f1f5f9;
            text-align: center;
            font-weight: 700;
        }
        .lock-input {
            width: 100%;
            padding: 11px 13px;
            border-radius: 10px;
            border: 1px solid #3b4650;
            background: #090c0e;
            color: #fff;
            font-size: 14px;
            outline: none;
        }
        .lock-input:focus { border-color: #00ff66; }
        .lock-btn {
            width: 100%;
            padding: 11px 14px;
            border: none;
            border-radius: 10px;
            background: #00ff66;
            color: #041309;
            font-weight: 800;
            font-size: 13px;
            cursor: pointer;
        }
        .lock-err {
            min-height: 16px;
            font-size: 12px;
            color: #f87171;
            text-align: center;
        }

        .panel-wrapper {
            display: none;
            position: relative;
            z-index: 1;
            max-width: 1200px;
            margin: 0 auto;
        }
        body.unlocked .panel-wrapper { display: block; }

        .top-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            margin-bottom: 16px;
            flex-wrap: wrap;
            background: rgba(7, 20, 11, 0.84);
            border: 1px solid rgba(0, 255, 102, 0.35);
            border-radius: 14px;
            padding: 12px 16px;
            backdrop-filter: blur(4px);
        }
        h1 {
            margin: 0;
            font-size: 20px;
            color: #00ff66;
            text-shadow: 0 0 10px rgba(0, 255, 102, 0.45);
        }
        .btn {
            border: none;
            border-radius: 12px;
            padding: 8px 13px;
            font-weight: 700;
            cursor: pointer;
            font-size: 12px;
        }
        .btn-refresh { background: #00ff66; color: #041309; }
        .btn-chat { background: #10b981; color: #041309; }
        .btn-ban { background: #ef4444; color: #fff; }
        .btn-unban { background: #f59e0b; color: #111; }
        .btn-yellow { background: var(--main-yellow); color: #000; }
        .table-card {
            background: rgba(7, 20, 11, 0.84);
            border: 1px solid rgba(0, 255, 102, 0.32);
            border-radius: 14px;
            overflow-x: auto;
            backdrop-filter: blur(4px);
        }
        table {
            width: 100%;
            border-collapse: collapse;
        }
        th, td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid rgba(0, 255, 102, 0.14);
            font-size: 13px;
        }
        th {
            background: rgba(12, 36, 19, 0.9);
            color: #4ade80;
        }
        .badge-ban {
            background: rgba(239, 68, 68, 0.22);
            color: #fca5a5;
            border: 1px solid #ef4444;
            padding: 3px 8px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 700;
        }
        .badge-ok {
            background: rgba(0, 255, 102, 0.16);
            color: #4ade80;
            border: 1px solid #00ff66;
            padding: 3px 8px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 700;
        }
        .actions { display: flex; gap: 6px; flex-wrap: wrap; }

        #chatModal {
            display: none;
            position: fixed;
            inset: 0;
            background: rgba(0, 0, 0, 0.78);
            z-index: 9999;
            justify-content: center;
            align-items: center;
            padding: 12px;
        }
        .ai-chat-shell {
            width: 100%;
            max-width: 780px;
            background: var(--main-red);
            border: 2px solid var(--main-yellow);
            border-radius: 20px;
            padding: 12px;
            box-shadow: 0 14px 36px rgba(0, 0, 0, 0.75);
            color: #fff;
        }
        .ai-chat-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            margin-bottom: 8px;
            flex-wrap: wrap;
        }
        .ai-chat-header-title {
            color: var(--main-yellow);
            font-weight: 800;
            font-size: 15px;
        }
        .controls {
            display: flex;
            gap: 6px;
            margin-bottom: 8px;
            align-items: center;
            flex-wrap: wrap;
        }
        select {
            background: var(--card-bg);
            color: #fff;
            border: 1.5px solid var(--main-yellow);
            padding: 7px 10px;
            border-radius: 12px;
            flex: 1;
            font-size: 12px;
            outline: none;
        }
        .chat-title-bar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            background: #141414;
            border: 1px solid #444;
            border-radius: 12px;
            padding: 6px 12px;
            margin-bottom: 8px;
            font-size: 12px;
            color: var(--main-yellow);
            font-weight: 700;
        }
        #chatbox {
            padding: 12px;
            background: rgba(30, 30, 30, 0.96);
            border-radius: 18px;
            height: 52vh;
            min-height: 220px;
            overflow-y: auto;
            margin-bottom: 8px;
            border: 1px solid #333;
            box-shadow: inset 0 2px 8px rgba(0,0,0,0.5);
        }
        .msg-user {
            color: var(--main-yellow);
            font-weight: bold;
            text-align: left;
            margin-bottom: 10px;
            line-height: 1.4;
            font-size: 13px;
        }
        .msg-bot {
            color: #f1f1f1;
            text-align: left;
            margin-bottom: 10px;
            background: #2a2a2a;
            padding: 10px 12px;
            border-radius: 16px;
            border-left: 4px solid var(--main-yellow);
            line-height: 1.4;
            font-size: 13px;
        }
        .input-area {
            display: flex;
            gap: 6px;
            background: rgba(30, 30, 30, 0.96);
            padding: 8px;
            border-radius: 16px;
            border: 1px solid #333;
            align-items: center;
        }
        .input-area input[type="text"] {
            flex: 1;
            padding: 9px 12px;
            border-radius: 12px;
            border: none;
            background: #2a2a2a;
            color: #fff;
            outline: none;
            font-size: 13px;
        }
    </style>
</head>
<body>
    <canvas id="matrixCanvas"></canvas>

    <div id="lockScreen">
        <div class="lock-box">
            <h2 class="lock-title">Şifreye girin</h2>
            <input type="password" id="panelPasswordInput" class="lock-input" placeholder="Şifre" onkeydown="if(event.key==='Enter') unlockPanel()">
            <button type="button" class="lock-btn" onclick="unlockPanel()">Giriş</button>
            <div id="lockErrorMsg" class="lock-err"></div>
        </div>
    </div>

    <div class="panel-wrapper">
        <div class="top-bar">
            <h1>Canlı Kullanıcı & Telemetri Paneli</h1>
            <button class="btn btn-refresh" onclick="loadUsers()">Yenile</button>
        </div>

        <div class="table-card">
            <table>
                <thead>
                    <tr>
                        <th>Kullanıcı</th>
                        <th>Durum</th>
                        <th>Son İşlem</th>
                        <th>Son Mesaj</th>
                        <th>Mesaj Sayısı</th>
                        <th>Son Görülme</th>
                        <th>İşlemler</th>
                    </tr>
                </thead>
                <tbody id="usersTbody">
                    <tr><td colspan="7">Yükleniyor...</td></tr>
                </tbody>
            </table>
        </div>
    </div>

    <div id="chatModal" onclick="if(event.target===this) closeChatModal()">
        <div class="ai-chat-shell">
            <div class="ai-chat-top">
                <div id="modalUserTitle" class="ai-chat-header-title">🦁 MUHAMMED ALİ AI — Sohbet</div>
                <div style="display:flex; gap:6px; align-items:center;">
                    <button id="modalBanToggleBtn" class="btn btn-ban" onclick="toggleBanFromModal()">Banla</button>
                    <button class="btn btn-refresh" onclick="closeChatModal()">Kapat</button>
                </div>
            </div>

            <div class="controls">
                <select id="userSessionSelect" onchange="renderActiveUserChat()">
                    <option value="all">Tüm Sohbet Geçmişi</option>
                </select>
            </div>

            <div class="chat-title-bar">
                <span id="currentChatTitleLabel">Sohbet: Aktif Kullanıcı</span>
                <span id="currentChatStatusBadge">AKTİF</span>
            </div>

            <div id="chatbox"></div>

            <div class="input-area">
                <input type="text" id="adminReplyInput" placeholder="Bu kullanıcının sohbetine mesaj/not yaz..." onkeydown="if(event.key==='Enter') { event.preventDefault(); sendAdminChatNote(); }">
                <button class="btn btn-yellow" onclick="sendAdminChatNote()">Gönder</button>
            </div>
        </div>
    </div>

    <script>
        let panelPasswordValue = "";
        let activeModalUserId = null;
        let activeModalUserName = "";
        let activeModalUserBanned = false;
        let activeModalMessages = [];

        function adminFetch(url, options = {}) {
            const headers = Object.assign({}, options.headers || {}, {
                "X-Panel-Password": panelPasswordValue
            });
            return fetch(url, Object.assign({}, options, { headers }));
        }

        function unlockPanel() {
            const inp = document.getElementById("panelPasswordInput");
            const errEl = document.getElementById("lockErrorMsg");
            const pw = (inp && inp.value) || "";
            if (!pw) {
                if (errEl) errEl.innerText = "Şifreye girin.";
                return;
            }
            if (errEl) errEl.innerText = "";
            panelPasswordValue = pw;

            fetch("/api/admin/auth", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ panel_password: pw })
            })
            .then(r => {
                if (!r.ok) throw new Error("unauthorized");
                return r.json();
            })
            .then(() => {
                document.body.classList.add("unlocked");
                const lockEl = document.getElementById("lockScreen");
                if (lockEl) lockEl.style.display = "none";
                initMatrixRain();
                loadUsers();
            })
            .catch(() => {
                panelPasswordValue = "";
                if (errEl) errEl.innerText = "Şifre hatalı.";
            });
        }

        let matrixStarted = false;
        function initMatrixRain() {
            if (matrixStarted) return;
            matrixStarted = true;
            const canvas = document.getElementById("matrixCanvas");
            if (!canvas) return;
            const ctx = canvas.getContext("2d");
            const fontSize = 16;
            let columns = 0;
            let drops = [];

            function resizeCanvas() {
                canvas.width = window.innerWidth;
                canvas.height = window.innerHeight;
                columns = Math.max(1, Math.floor(canvas.width / fontSize));
                drops = Array(columns).fill(1);
            }

            resizeCanvas();
            window.addEventListener("resize", resizeCanvas);

            setInterval(() => {
                ctx.fillStyle = "rgba(4, 11, 6, 0.14)";
                ctx.fillRect(0, 0, canvas.width, canvas.height);
                ctx.fillStyle = "#00ff66";
                ctx.font = fontSize + "px Consolas, monospace";

                for (let i = 0; i < drops.length; i++) {
                    const bit = Math.random() > 0.5 ? "1" : "0";
                    ctx.fillText(bit, i * fontSize, drops[i] * fontSize);
                    if (drops[i] * fontSize > canvas.height && Math.random() > 0.975) {
                        drops[i] = 0;
                    }
                    drops[i]++;
                }
            }, 45);
        }

        function esc(s) {
            return String(s || "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
        }

        function syncModalBanButton() {
            const btn = document.getElementById("modalBanToggleBtn");
            const badge = document.getElementById("currentChatStatusBadge");
            if (btn) {
                if (activeModalUserBanned) {
                    btn.className = "btn btn-unban";
                    btn.innerText = "Banı Kaldır";
                } else {
                    btn.className = "btn btn-ban";
                    btn.innerText = "Banla";
                }
            }
            if (badge) {
                badge.innerText = activeModalUserBanned ? "BANLI" : "AKTİF";
            }
        }

        function loadUsers() {
            adminFetch("/api/admin/users")
                .then(r => r.json())
                .then(data => {
                    const list = Array.isArray(data) ? data : (data.users || []);
                    const tbody = document.getElementById("usersTbody");
                    if (!list.length) {
                        tbody.innerHTML = '<tr><td colspan="7">Henüz kullanıcı kaydı yok.</td></tr>';
                        return;
                    }
                    tbody.innerHTML = list.map(u => {
                        const fullName = ((u.first_name || "") + " " + (u.last_name || "")).trim() || u.name || u.id;
                        const isBanned = !!u.banned;
                        const statusBadge = isBanned
                            ? '<span class="badge-ban">BANLI</span>'
                            : '<span class="badge-ok">AKTİF</span>';
                        const banBtn = isBanned
                            ? `<button class="btn btn-unban" onclick="toggleBan('${esc(u.id)}', false)">Banı Kaldır</button>`
                            : `<button class="btn btn-ban" onclick="toggleBan('${esc(u.id)}', true)">Banla</button>`;
                        return `
                            <tr>
                                <td><strong>${esc(fullName)}</strong><br><small style="color:#86efac;">${esc(u.id)}</small></td>
                                <td>${statusBadge}</td>
                                <td>${esc(u.last_event || "-")}</td>
                                <td>${esc(u.last_message || "-")}</td>
                                <td>${Number(u.message_count || 0)}</td>
                                <td>${esc(u.last_seen || "-")}</td>
                                <td>
                                    <div class="actions">
                                        <button class="btn btn-chat" onclick="openUserChat('${esc(u.id)}', '${esc(fullName)}', ${isBanned})">Chatine Gir</button>
                                        ${banBtn}
                                    </div>
                                </td>
                            </tr>`;
                    }).join("");
                });
        }

        function toggleBan(userId, banned) {
            adminFetch(`/api/admin/user/${encodeURIComponent(userId)}/ban`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ banned: !!banned })
            })
            .then(r => r.json())
            .then(res => {
                const nextState = typeof res.banned === "boolean" ? res.banned : !!banned;
                if (activeModalUserId === userId) {
                    activeModalUserBanned = nextState;
                    syncModalBanButton();
                }
                loadUsers();
            });
        }

        function toggleBanFromModal() {
            if (!activeModalUserId) return;
            toggleBan(activeModalUserId, !activeModalUserBanned);
        }

        function renderActiveUserChat() {
            const box = document.getElementById("chatbox");
            const filterVal = document.getElementById("userSessionSelect")?.value || "all";
            if (!box) return;

            let list = activeModalMessages.slice();
            if (filterVal === "user_only") {
                list = list.filter(m => !(m.sender === "bot" || m.role === "assistant"));
            } else if (filterVal === "bot_only") {
                list = list.filter(m => (m.sender === "bot" || m.role === "assistant"));
            }

            if (!list.length) {
                box.innerHTML = "<div class='msg-bot'><b>MUHAMMED ALİ AI:</b> Bu kullanıcıya ait henüz mesaj yok Reis.</div>";
                return;
            }

            box.innerHTML = list.map(m => {
                const isBot = m.sender === "bot" || m.role === "assistant";
                const textVal = esc(m.text || m.content || "");
                const ts = m.timestamp ? `<div style="font-size:11px; opacity:0.65; margin-top:4px;">${esc(m.timestamp)}</div>` : "";
                if (isBot) {
                    return `<div class="msg-bot"><b>MUHAMMED ALİ AI:</b> ${textVal}${ts}</div>`;
                }
                return `<div class="msg-user"><b>${esc(activeModalUserName)}:</b> ${textVal}${ts}</div>`;
            }).join("");
            box.scrollTop = box.scrollHeight;
        }

        function openUserChat(userId, fullName, isBanned = false) {
            activeModalUserId = userId;
            activeModalUserName = fullName;
            activeModalUserBanned = !!isBanned;
            activeModalMessages = [];
            syncModalBanButton();

            document.getElementById("modalUserTitle").innerText = `🦁 MUHAMMED ALİ AI — ${fullName}`;
            document.getElementById("currentChatTitleLabel").innerText = `Sohbet: ${fullName}`;
            const sel = document.getElementById("userSessionSelect");
            if (sel) {
                sel.innerHTML = `
                    <option value="all">Tüm Sohbet Geçmişi</option>
                    <option value="user_only">Sadece ${esc(fullName)} Mesajları</option>
                    <option value="bot_only">Sadece Yapay Zeka Yanıtları</option>
                `;
            }

            document.getElementById("chatbox").innerHTML = "<div class='msg-bot'>Sohbet yükleniyor Reis...</div>";
            document.getElementById("chatModal").style.display = "flex";

            adminFetch(`/api/admin/user/${encodeURIComponent(userId)}/chats`)
                .then(r => r.json())
                .then(data => {
                    activeModalMessages = Array.isArray(data.messages) ? data.messages : [];
                    renderActiveUserChat();
                    const inp = document.getElementById("adminReplyInput");
                    if (inp) setTimeout(() => inp.focus(), 60);
                });
        }

        function sendAdminChatNote() {
            const inp = document.getElementById("adminReplyInput");
            if (!inp || !activeModalUserId) return;
            const txt = inp.value.trim();
            if (!txt) return;
            inp.value = "";

            adminFetch(`/api/admin/user/${encodeURIComponent(activeModalUserId)}/message`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text: txt, sender: "bot" })
            })
            .then(r => r.json())
            .then(data => {
                if (Array.isArray(data.messages)) {
                    activeModalMessages = data.messages;
                    renderActiveUserChat();
                }
                loadUsers();
            });
        }

        function closeChatModal() {
            activeModalUserId = null;
            document.getElementById("chatModal").style.display = "none";
        }

        setTimeout(() => {
            const pwInp = document.getElementById("panelPasswordInput");
            if (pwInp) pwInp.focus();
        }, 60);
    </script>
</body>
</html>
"""


@app.route("/")
def index():
  return render_template_string(ADMIN_HTML)


@app.route("/api/admin/auth", methods=["POST"])
def api_admin_auth():
  if not is_admin_authorized():
    return jsonify({"ok": False, "error": "Unauthorized"}), 401
  return jsonify({"ok": True}), 200


@app.route("/api/ingest", methods=["POST"])
def api_ingest():
  if not is_ingest_authorized():
    return jsonify({"error": "Unauthorized"}), 401
  payload = request.json or {}
  user_obj = payload.get("user") if isinstance(payload.get("user"), dict) else {}
  uid = str(user_obj.get("id") or payload.get("user_id") or "").strip()
  if not uid:
    return jsonify({"error": "Missing user id"}), 400

  store = load_store()
  users = store["users"]
  banned_set = set(store.get("banned_ids", []))

  now_str = payload.get("timestamp") or datetime.now().strftime(
      "%d.%m.%Y %H:%M:%S"
  )
  existing = users.get(
      uid,
      {
          "id": uid,
          "first_name": "",
          "last_name": "",
          "last_event": "join",
          "last_message": "",
          "message_count": 0,
          "last_seen": now_str,
          "messages": [],
      },
  )

  if user_obj.get("first_name"):
    existing["first_name"] = str(user_obj["first_name"]).strip()
  if user_obj.get("last_name"):
    existing["last_name"] = str(user_obj["last_name"]).strip()

  event_name = payload.get("event") or "event"
  existing["last_event"] = event_name
  existing["last_seen"] = now_str

  if event_name == "chat":
    user_msg = str(payload.get("user_message") or "").strip()
    bot_reply = str(payload.get("bot_reply") or "").strip()
    if user_msg:
      existing["last_message"] = user_msg
      existing["message_count"] = int(existing.get("message_count", 0)) + 1
      existing["messages"].append(
          {"sender": "user", "text": user_msg, "timestamp": now_str}
      )
    if bot_reply:
      existing["messages"].append(
          {"sender": "bot", "text": bot_reply, "timestamp": now_str}
      )

  is_banned_now = is_uid_or_user_banned(uid, store)
  if is_banned_now:
    banned_set.add(uid)
    store["banned_ids"] = sorted(banned_set)
  existing["banned"] = is_banned_now
  users[uid] = existing
  save_store(store)
  return jsonify({"ok": True, "banned": is_banned_now}), 200


@app.route("/api/admin/users")
def api_admin_users():
  if not is_admin_authorized():
    return jsonify({"error": "Unauthorized"}), 401
  store = load_store()
  out = []
  for uid, u in store.get("users", {}).items():
    row = dict(u)
    row["id"] = uid
    row["banned"] = is_uid_or_user_banned(uid, store)
    out.append(row)
  out.sort(key=lambda x: str(x.get("last_seen", "")), reverse=True)
  return jsonify(out), 200


@app.route("/api/admin/user/<user_id>/chats")
def api_admin_user_chats(user_id):
  if not is_admin_authorized():
    return jsonify({"error": "Unauthorized"}), 401
  store = load_store()
  u = store.get("users", {}).get(user_id)
  if not u:
    return jsonify({"messages": []}), 200
  return jsonify({"user_id": user_id, "messages": u.get("messages", [])}), 200


@app.route("/api/admin/user/<user_id>/message", methods=["POST"])
def api_admin_user_message(user_id):
  if not is_admin_authorized():
    return jsonify({"error": "Unauthorized"}), 401
  req = request.json or {}
  text_val = str(req.get("text") or "").strip()
  if not text_val:
    return jsonify({"ok": False, "error": "Empty message"}), 400
  store = load_store()
  users = store.setdefault("users", {})
  if user_id not in users:
    return jsonify({"ok": False, "error": "User not found"}), 404
  now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
  msgs = users[user_id].setdefault("messages", [])
  msgs.append({"sender": "bot", "text": text_val, "timestamp": now_str})
  users[user_id]["last_seen"] = now_str
  save_store(store)
  return jsonify({"ok": True, "messages": msgs}), 200


@app.route("/api/admin/user/<user_id>/ban", methods=["POST"])
def api_admin_ban_user(user_id):
  if not is_admin_authorized():
    return jsonify({"error": "Unauthorized"}), 401
  req = request.json or {}
  banned = bool(req.get("banned", True))
  store = load_store()
  users = store.setdefault("users", {})
  banned_set = set(store.get("banned_ids", []))

  target_norm = _norm_name(users.get(user_id))
  matching_ids = {user_id}
  if target_norm:
    for uid_item, u_item in users.items():
      if _norm_name(u_item) == target_norm:
        matching_ids.add(uid_item)

  if banned:
    banned_set.update(matching_ids)
  else:
    banned_set.difference_update(matching_ids)

  store["banned_ids"] = sorted(banned_set)
  for uid_item in matching_ids:
    if uid_item in users:
      users[uid_item]["banned"] = banned
  save_store(store)
  return jsonify({"ok": True, "user_id": user_id, "banned": banned}), 200


@app.route("/api/check-ban/<user_id>")
def api_check_ban(user_id):
  store = load_store()
  banned = is_uid_or_user_banned(user_id, store)
  return jsonify({"user_id": user_id, "banned": banned}), 200


if __name__ == "__main__":
  port = int(os.environ.get("PORT", 5001))
  app.run(host="0.0.0.0", port=port)
