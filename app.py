from datetime import datetime
import json
import os
import secrets

from flask import Flask, jsonify, render_template_string, request
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(24).hex()

BASE_DIR = os.environ.get("STORAGE_DIR", os.getcwd())
PANEL_DATA_DIR = os.path.join(BASE_DIR, "panel_data")
USERS_FILE = os.path.join(PANEL_DATA_DIR, "users.json")
CHATS_DIR = os.path.join(PANEL_DATA_DIR, "chats")

os.makedirs(PANEL_DATA_DIR, exist_ok=True)
os.makedirs(CHATS_DIR, exist_ok=True)

ADMIN_PASS = os.environ.get("ADMIN_PASS", "1234").strip()
TELEMETRY_SECRET = os.environ.get("TELEMETRY_SECRET", "").strip()


def _clean_uid(raw):
  if not raw:
    return None
  cleaned = secure_filename(str(raw).strip())
  return cleaned if 4 <= len(cleaned) <= 64 else None


def load_users():
  if not os.path.exists(USERS_FILE):
    return []
  try:
    with open(USERS_FILE, "r", encoding="utf-8") as f:
      data = json.load(f)
    return data if isinstance(data, list) else []
  except Exception:
    return []


def save_users(users):
  with open(USERS_FILE, "w", encoding="utf-8") as f:
    json.dump(users, f, ensure_ascii=False, indent=2)


def get_user_chat_path(uid):
  return os.path.join(CHATS_DIR, f"{secure_filename(uid)}.json")


def load_user_messages(uid):
  path = get_user_chat_path(uid)
  if not os.path.exists(path):
    return []
  try:
    with open(path, "r", encoding="utf-8") as f:
      data = json.load(f)
    return data if isinstance(data, list) else []
  except Exception:
    return []


def save_user_messages(uid, messages):
  path = get_user_chat_path(uid)
  with open(path, "w", encoding="utf-8") as f:
    json.dump(messages[-400:], f, ensure_ascii=False, indent=2)


def _is_admin():
  provided = request.headers.get("X-Admin-Pass", "")
  return bool(ADMIN_PASS) and secrets.compare_digest(provided, ADMIN_PASS)


def _is_valid_telemetry_secret():
  if not TELEMETRY_SECRET:
    return True
  provided = request.headers.get("X-Telemetry-Secret", "")
  return secrets.compare_digest(provided, TELEMETRY_SECRET)


PANEL_HTML = r"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Muhammed Ali Ağa Yönetim Paneli</title>
    <style>
        * { box-sizing: border-box; }
        body {
            margin: 0;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #0d1014;
            color: #f3f4f6;
            min-height: 100dvh;
            padding: 16px;
        }
        .wrap { max-width: 860px; margin: 0 auto; }
        .topbar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            background: #161b22;
            border: 1px solid #2b3340;
            border-radius: 16px;
            padding: 14px 18px;
            margin-bottom: 14px;
        }
        .brand { color: #ffcc00; font-weight: 800; font-size: 17px; }
        .card {
            background: #161b22;
            border: 1px solid #2b3340;
            border-radius: 18px;
            padding: 18px;
            margin-bottom: 14px;
        }
        input[type="password"] {
            flex: 1;
            padding: 11px 13px;
            border-radius: 12px;
            border: 1px solid #394354;
            background: #0e1217;
            color: #fff;
            font-size: 14px;
            outline: none;
        }
        input[type="password"]:focus { border-color: #ffcc00; }
        .btn {
            border: none;
            border-radius: 11px;
            padding: 9px 14px;
            font-weight: 700;
            cursor: pointer;
            font-size: 13px;
        }
        .btn-gold { background: #ffcc00; color: #111; }
        .btn-green { background: #22c55e; color: #07140b; }
        .btn-red { background: #ef4444; color: #fff; }
        .btn-dark { background: #232a34; color: #e5e7eb; border: 1px solid #394354; }
        .user-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            background: #10141a;
            border: 1px solid #262e3a;
            border-radius: 13px;
            padding: 12px 14px;
            margin-bottom: 8px;
            flex-wrap: wrap;
        }
        .small { font-size: 12px; color: #9ca3af; }
        .chat-box {
            max-height: 360px;
            overflow-y: auto;
            background: #0e1217;
            border: 1px solid #262e3a;
            border-radius: 13px;
            padding: 12px;
        }
        .msg-item { margin-bottom: 10px; line-height: 1.45; }
        .msg-user { color: #ffcc00; font-weight: 700; }
        .msg-bot { color: #e5e7eb; background: #1a2029; padding: 8px 11px; border-radius: 10px; margin-top: 4px; }
    </style>
</head>
<body>
<div class="wrap">
    <div class="topbar">
        <div class="brand">MUHAMMED ALİ AĞA YÖNETİM PANELİ</div>
        <button class="btn btn-dark" onclick="refreshUsers()">Yenile</button>
    </div>

    <div class="card" id="loginCard">
        <h3 style="margin-top:0; color:#ffcc00;">Panel Girişi</h3>
        <div style="display:flex; gap:8px;">
            <input type="password" id="passInput" placeholder="Admin şifresini gir..." onkeydown="if(event.key==='Enter') unlockPanel()">
            <button class="btn btn-green" onclick="unlockPanel()">Giriş</button>
        </div>
        <div id="loginErr" class="small" style="color:#f87171; margin-top:8px;"></div>
    </div>

    <div id="panelContent" style="display:none;">
        <div class="card">
            <h3 style="margin-top:0; color:#ffcc00;">Giriş Yapan Kişiler</h3>
            <div id="usersList"></div>
        </div>

        <div class="card" id="chatDetailCard" style="display:none;">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:10px;">
                <h3 id="selectedUserTitle" style="margin:0; color:#ffcc00;"></h3>
                <button class="btn btn-dark" onclick="document.getElementById('chatDetailCard').style.display='none'">Kapat</button>
            </div>
            <div id="selectedUserChat" class="chat-box"></div>
        </div>
    </div>
</div>

<script>
let adminPass = "";

function escapeHtml(s) {
    return String(s || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
}

function unlockPanel() {
    const inp = document.getElementById("passInput");
    const err = document.getElementById("loginErr");
    adminPass = (inp?.value || "").trim();
    if (!adminPass) {
        err.innerText = "Şifre boş olamaz.";
        return;
    }
    fetch("/api/admin/users", {
        headers: { "X-Admin-Pass": adminPass }
    })
    .then(r => r.json())
    .then(data => {
        if (!data.success) {
            err.innerText = "Şifre hatalı.";
            return;
        }
        err.innerText = "";
        document.getElementById("loginCard").style.display = "none";
        document.getElementById("panelContent").style.display = "block";
        renderUsers(data.users || []);
    })
    .catch(() => {
        err.innerText = "Bağlantı hatası.";
    });
}

function refreshUsers() {
    if (!adminPass) return;
    fetch("/api/admin/users", {
        headers: { "X-Admin-Pass": adminPass }
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) renderUsers(data.users || []);
    })
    .catch(() => {});
}

function renderUsers(users) {
    const box = document.getElementById("usersList");
    box.innerHTML = "";
    if (!users.length) {
        box.innerHTML = "<div class='small'>Henüz giriş yapan kişi yok.</div>";
        return;
    }
    users.forEach(u => {
        const fullName = ((u.first_name || "") + " " + (u.last_name || "")).trim() || "İsimsiz";
        const row = document.createElement("div");
        row.className = "user-row";
        row.innerHTML = `
            <div>
                <b>${escapeHtml(fullName)}</b>
                <div class="small">Giriş: ${escapeHtml(u.joined_at || "-")} • Son Görülme: ${escapeHtml(u.last_seen || "-")} • ${u.message_count || 0} mesaj</div>
            </div>
            <div style="display:flex; gap:6px;">
                <button class="btn btn-gold" onclick="openUserChat('${escapeHtml(u.id)}', '${escapeHtml(fullName)}')">Sohbet</button>
                <button class="btn btn-red" onclick="removeUser('${escapeHtml(u.id)}')">Çıkart</button>
            </div>
        `;
        box.appendChild(row);
    });
}

function openUserChat(uid, fullName) {
    fetch("/api/admin/user/" + encodeURIComponent(uid) + "/chat", {
        headers: { "X-Admin-Pass": adminPass }
    })
    .then(r => r.json())
    .then(data => {
        if (!data.success) return;
        const card = document.getElementById("chatDetailCard");
        const titleEl = document.getElementById("selectedUserTitle");
        const chatEl = document.getElementById("selectedUserChat");
        card.style.display = "block";
        titleEl.innerText = fullName + " — Sohbetleri";
        chatEl.innerHTML = "";

        const msgs = data.messages || [];
        if (!msgs.length) {
            chatEl.innerHTML = "<div class='small'>Bu kişinin henüz sohbet mesajı yok.</div>";
            return;
        }
        msgs.forEach(m => {
            const div = document.createElement("div");
            div.className = "msg-item";
            if (m.sender === "user") {
                div.innerHTML = `<div class="msg-user">${escapeHtml(fullName)} (${escapeHtml(m.time || "")}): ${escapeHtml(m.text)}</div>`;
            } else {
                div.innerHTML = `<div class="msg-bot"><b>AI (${escapeHtml(m.time || "")}):</b> ${escapeHtml(m.text).replace(/\n/g, "<br>")}</div>`;
            }
            chatEl.appendChild(div);
        });
        chatEl.scrollTop = chatEl.scrollHeight;
    })
    .catch(() => {});
}

function removeUser(uid) {
    if (!confirm("Bu kişiyi panel listesinden çıkartmak istiyor musun?")) return;
    fetch("/api/admin/remove_user", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-Admin-Pass": adminPass
        },
        body: JSON.stringify({ id: uid })
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) {
            document.getElementById("chatDetailCard").style.display = "none";
            refreshUsers();
        }
    })
    .catch(() => {});
}
</script>
</body>
</html>
"""


@app.route("/")
def index():
  return render_template_string(PANEL_HTML)


@app.route("/api/ingest", methods=["POST"])
def ingest():
  if not _is_valid_telemetry_secret():
    return jsonify({"success": False, "error": "Unauthorized"}), 401

  req = request.json or {}
  event = (req.get("event") or "").strip()
  ts = (req.get("timestamp") or datetime.now().strftime("%d.%m.%Y %H:%M:%S")).strip()
  raw_user = req.get("user") if isinstance(req.get("user"), dict) else {}

  uid = _clean_uid(raw_user.get("id"))
  first_name = " ".join((raw_user.get("first_name") or "").split())[:40]
  last_name = " ".join((raw_user.get("last_name") or "").split())[:40]

  if not uid or not first_name or not last_name:
    return jsonify({"success": False, "error": "Invalid user payload"}), 400

  users = load_users()
  existing = next((u for u in users if u.get("id") == uid), None)
  if not existing:
    existing = {
        "id": uid,
        "first_name": first_name,
        "last_name": last_name,
        "joined_at": raw_user.get("joined_at") or ts,
        "last_seen": ts,
    }
    users.insert(0, existing)
  else:
    existing["first_name"] = first_name
    existing["last_name"] = last_name
    existing["last_seen"] = ts
    if raw_user.get("joined_at") and not existing.get("joined_at"):
      existing["joined_at"] = raw_user.get("joined_at")

  save_users(users)

  if event == "chat":
    user_msg = (req.get("user_message") or "").strip()
    bot_reply = (req.get("bot_reply") or "").strip()
    msgs = load_user_messages(uid)
    if user_msg:
      msgs.append({"sender": "user", "text": user_msg, "time": ts})
    if bot_reply:
      msgs.append({"sender": "bot", "text": bot_reply, "time": ts})
    save_user_messages(uid, msgs)

  return jsonify({"success": True})


@app.route("/api/admin/users")
def admin_users():
  if not _is_admin():
    return jsonify({"success": False}), 401
  users = load_users()
  out = []
  for u in users:
    uid = u.get("id")
    msgs = load_user_messages(uid) if uid else []
    out.append({
        "id": uid,
        "first_name": u.get("first_name", ""),
        "last_name": u.get("last_name", ""),
        "joined_at": u.get("joined_at", ""),
        "last_seen": u.get("last_seen", ""),
        "message_count": len(msgs),
    })
  return jsonify({"success": True, "users": out})


@app.route("/api/admin/user/<uid>/chat")
def admin_user_chat(uid):
  if not _is_admin():
    return jsonify({"success": False}), 401
  clean_id = _clean_uid(uid)
  if not clean_id:
    return jsonify({"success": False}), 400
  return jsonify({"success": True, "messages": load_user_messages(clean_id)})


@app.route("/api/admin/remove_user", methods=["POST"])
def admin_remove_user():
  if not _is_admin():
    return jsonify({"success": False}), 401
  req = request.json or {}
  clean_id = _clean_uid(req.get("id"))
  if not clean_id:
    return jsonify({"success": False})
  users = [u for u in load_users() if u.get("id") != clean_id]
  save_users(users)
  return jsonify({"success": True})


if __name__ == "__main__":
  port = int(os.environ.get("PORT", 5000))
  app.run(host="0.0.0.0", port=port)
