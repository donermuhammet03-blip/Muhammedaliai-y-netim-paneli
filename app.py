from datetime import datetime
import json
import os
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

TELEMETRY_SECRET = os.environ.get("TELEMETRY_SECRET", "1234")
DATA_FILE = os.path.join(
    os.environ.get("STORAGE_DIR", os.getcwd()), "admin_telemetry_store.json"
)

# Kodu yenilediginde eski kullanicilarin kaybolmamasi icin buraya ekleyebilirsin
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
            }
        ],
    }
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


def is_authorized():
  if not TELEMETRY_SECRET:
    return True
  secret = (
      request.headers.get("X-Telemetry-Secret")
      or request.args.get("secret")
      or ""
  ).strip()
  return secret == TELEMETRY_SECRET


ADMIN_HTML = r"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Muhammedaliaii Yönetim Paneli</title>
    <style>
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
        .panel-wrapper {
            position: relative;
            z-index: 1;
            max-width: 1200px;
            margin: 0 auto;
        }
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
            border-radius: 10px;
            padding: 8px 13px;
            font-weight: 700;
            cursor: pointer;
            font-size: 12px;
        }
        .btn-refresh { background: #00ff66; color: #041309; }
        .btn-chat { background: #10b981; color: #041309; }
        .btn-ban { background: #ef4444; color: #fff; }
        .btn-unban { background: #f59e0b; color: #111; }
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
            background: rgba(0, 0, 0, 0.82);
            z-index: 999;
            justify-content: center;
            align-items: center;
            padding: 14px;
        }
        .modal-card {
            width: 100%;
            max-width: 680px;
            max-height: 86vh;
            overflow-y: auto;
            background: rgba(7, 20, 11, 0.96);
            border: 1.5px solid #00ff66;
            border-radius: 16px;
            padding: 16px;
            box-shadow: 0 0 24px rgba(0, 255, 102, 0.25);
        }
        .msg-row {
            background: rgba(11, 31, 17, 0.95);
            border-left: 3px solid #00ff66;
            padding: 10px;
            border-radius: 10px;
            margin-bottom: 8px;
            font-size: 13px;
        }
        .msg-row.bot { border-left-color: #ffcc00; }
    </style>
</head>
<body>
    <canvas id="matrixCanvas"></canvas>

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
        <div class="modal-card">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                <h3 id="modalUserTitle" style="margin:0; color:#00ff66;">Kullanıcı Sohbeti</h3>
                <button class="btn btn-ban" onclick="closeChatModal()">Kapat</button>
            </div>
            <div id="modalMessagesBox"></div>
        </div>
    </div>

    <script>
        (function initMatrixRain() {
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
        })();

        function esc(s) {
            return String(s || "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
        }

        function loadUsers() {
            fetch("/api/admin/users")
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
                            ? `<button class="btn btn-unban" onclick="toggleBan('${esc(u.id)}', false)">Banı Aç</button>`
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
                                        <button class="btn btn-chat" onclick="openUserChat('${esc(u.id)}', '${esc(fullName)}')">Chatine Gir</button>
                                        ${banBtn}
                                    </div>
                                </td>
                            </tr>`;
                    }).join("");
                });
        }

        function toggleBan(userId, banned) {
            fetch(`/api/admin/user/${encodeURIComponent(userId)}/ban`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ banned })
            })
            .then(r => r.json())
            .then(() => loadUsers());
        }

        function openUserChat(userId, fullName) {
            document.getElementById("modalUserTitle").innerText = `${fullName} — Sohbet Geçmişi`;
            const box = document.getElementById("modalMessagesBox");
            box.innerHTML = "Yükleniyor...";
            document.getElementById("chatModal").style.display = "flex";

            fetch(`/api/admin/user/${encodeURIComponent(userId)}/chats`)
                .then(r => r.json())
                .then(data => {
                    const msgs = Array.isArray(data.messages) ? data.messages : [];
                    if (!msgs.length) {
                        box.innerHTML = "<p style='color:#86efac;'>Bu kullanıcıya ait kayıtlı mesaj bulunamadı.</p>";
                        return;
                    }
                    box.innerHTML = msgs.map(m => {
                        const isBot = m.sender === "bot" || m.role === "assistant";
                        return `
                            <div class="msg-row ${isBot ? "bot" : ""}">
                                <strong>${isBot ? "AI" : esc(fullName)}:</strong> ${esc(m.text || m.content || "")}
                                <div style="font-size:11px; color:#6ee7b7; opacity:0.7; margin-top:4px;">${esc(m.timestamp || "")}</div>
                            </div>`;
                    }).join("");
                });
        }

        function closeChatModal() {
            document.getElementById("chatModal").style.display = "none";
        }

        loadUsers();
    </script>
</body>
</html>
"""


@app.route("/")
def index():
  return render_template_string(ADMIN_HTML)


@app.route("/api/ingest", methods=["POST"])
def api_ingest():
  if not is_authorized():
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

  existing["banned"] = uid in banned_set
  users[uid] = existing
  save_store(store)
  return jsonify({"ok": True, "banned": uid in banned_set}), 200


@app.route("/api/admin/users")
def api_admin_users():
  store = load_store()
  banned_set = set(store.get("banned_ids", []))
  out = []
  for uid, u in store.get("users", {}).items():
    row = dict(u)
    row["id"] = uid
    row["banned"] = uid in banned_set
    out.append(row)
  out.sort(key=lambda x: str(x.get("last_seen", "")), reverse=True)
  return jsonify(out), 200


@app.route("/api/admin/user/<user_id>/chats")
def api_admin_user_chats(user_id):
  store = load_store()
  u = store.get("users", {}).get(user_id)
  if not u:
    return jsonify({"messages": []}), 200
  return jsonify({"user_id": user_id, "messages": u.get("messages", [])}), 200


@app.route("/api/admin/user/<user_id>/ban", methods=["POST"])
def api_admin_ban_user(user_id):
  req = request.json or {}
  banned = bool(req.get("banned", True))
  store = load_store()
  banned_set = set(store.get("banned_ids", []))
  if banned:
    banned_set.add(user_id)
  else:
    banned_set.discard(user_id)
  store["banned_ids"] = sorted(banned_set)
  if user_id in store.get("users", {}):
    store["users"][user_id]["banned"] = banned
  save_store(store)
  return jsonify({"ok": True, "user_id": user_id, "banned": banned}), 200


@app.route("/api/check-ban/<user_id>")
def api_check_ban(user_id):
  store = load_store()
  banned = user_id in set(store.get("banned_ids", []))
  return jsonify({"user_id": user_id, "banned": banned}), 200


if __name__ == "__main__":
  port = int(os.environ.get("PORT", 5001))
  app.run(host="0.0.0.0", port=port)
