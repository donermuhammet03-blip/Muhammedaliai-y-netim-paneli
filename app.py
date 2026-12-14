import json
import os
import threading
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

TELEMETRY_SECRET = os.environ.get("TELEMETRY_SECRET", "1234")
DATA_FILE = os.environ.get("TELEMETRY_DATA_FILE", "telemetry_data.json")
FILE_LOCK = threading.Lock()


def load_data() -> dict:
    if not os.path.exists(DATA_FILE):
        return {"users": {}, "events": []}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                data.setdefault("users", {})
                data.setdefault("events", [])
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"users": {}, "events": []}


def save_data(data: dict) -> None:
    tmp_file = f"{DATA_FILE}.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, DATA_FILE)


def is_authorized(req) -> bool:
    auth_header = req.headers.get("Authorization", "")
    bearer_token = ""
    if auth_header.lower().startswith("bearer "):
        bearer_token = auth_header.split(" ", 1)[1].strip()

    secret_from_header = (
        req.headers.get("X-Telemetry-Secret")
        or req.headers.get("x-telemetry-secret")
        or req.headers.get("X-Secret")
        or bearer_token
        or ""
    ).strip()

    body = req.get_json(silent=True) or {}
    secret_from_body = str(
        body.get("secret") or body.get("telemetry_secret") or ""
    ).strip()

    return (
        secret_from_header == TELEMETRY_SECRET
        or secret_from_body == TELEMETRY_SECRET
    )


def extract_full_name(payload: dict, user_info: dict, fallback_id: str) -> str:
    first_last = f"{user_info.get('first_name', '')} {user_info.get('last_name', '')}".strip()
    top_first_last = f"{payload.get('first_name', '')} {payload.get('last_name', '')}".strip()
    return str(
        payload.get("name")
        or payload.get("user_name")
        or user_info.get("name")
        or first_last
        or top_first_last
        or fallback_id
    ).strip()


@app.route("/health")
def health():
    return jsonify({"ok": True}), 200


@app.route("/")
def index():
    html = """
    <!doctype html>
    <html lang="tr">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>Muhammedaliaii Yönetim Paneli</title>
      <style>
        body { font-family: Arial, sans-serif; background: #111318; color: #f3f4f6; margin: 24px; }
        .top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
        button { background: #2563eb; color: #fff; border: none; padding: 10px 16px; border-radius: 8px; cursor: pointer; }
        table { width: 100%; border-collapse: collapse; background: #1a1d24; border-radius: 8px; overflow: hidden; }
        th, td { padding: 12px; border-bottom: 1px solid #2b303c; text-align: left; }
        th { background: #222733; }
      </style>
    </head>
    <body>
      <div class="top">
        <h2>Canlı Kullanıcı & Telemetri Paneli</h2>
        <button onclick="loadUsers()">Yenile</button>
      </div>
      <table>
        <thead>
          <tr>
            <th>Kullanıcı</th>
            <th>Son İşlem</th>
            <th>Son Mesaj</th>
            <th>Mesaj Sayısı</th>
            <th>Son Görülme</th>
          </tr>
        </thead>
        <tbody id="rows">
          <tr><td colspan="5">Yükleniyor...</td></tr>
        </tbody>
      </table>
      <script>
        async function loadUsers() {
          const tbody = document.getElementById('rows');
          try {
            const res = await fetch('/api/admin/users');
            const data = await res.json();
            const users = data.users || [];
            tbody.innerHTML = '';

            if (!users.length) {
              const tr = document.createElement('tr');
              const td = document.createElement('td');
              td.colSpan = 5;
              td.textContent = 'Henüz giriş yapan kişi yok.';
              tr.appendChild(td);
              tbody.appendChild(tr);
              return;
            }

            for (const u of users) {
              const tr = document.createElement('tr');
              const cells = [
                u.name || u.user_id || 'Bilinmeyen',
                u.event || 'login',
                u.last_message || '-',
                String(u.message_count ?? 0),
                u.last_seen || '-'
              ];
              for (const val of cells) {
                const td = document.createElement('td');
                td.textContent = val;
                tr.appendChild(td);
              }
              tbody.appendChild(tr);
            }
          } catch (err) {
            tbody.innerHTML = '';
            const tr = document.createElement('tr');
            const td = document.createElement('td');
            td.colSpan = 5;
            td.textContent = 'Veriler alınırken hata oluştu.';
            tr.appendChild(td);
            tbody.appendChild(tr);
          }
        }
        loadUsers();
      </script>
    </body>
    </html>
    """
    return render_template_string(html)


@app.route("/api/ingest", methods=["POST"])
def ingest():
    if not is_authorized(request):
        return jsonify({"ok": False, "error": "Unauthorized"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"ok": False, "error": "Invalid JSON payload"}), 400

    now = datetime.now(timezone.utc).isoformat()
    user_info = payload.get("user") if isinstance(payload.get("user"), dict) else {}

    user_id = str(
        payload.get("user_id")
        or user_info.get("id")
        or user_info.get("first_name")
        or payload.get("name")
        or "anonymous"
    ).strip()

    name = extract_full_name(payload, user_info, user_id)

    event_type = str(
        payload.get("event") or payload.get("type") or "activity"
    ).strip()

    raw_message = (
        payload.get("user_message")
        if payload.get("user_message") is not None
        else (
            payload.get("message")
            if payload.get("message") is not None
            else (
                payload.get("text")
                if payload.get("text") is not None
                else payload.get("prompt")
            )
        )
    )
    message = str(raw_message).strip() if raw_message is not None else ""

    with FILE_LOCK:
        data = load_data()
        users = data["users"]

        existing = users.get(user_id, {
            "user_id": user_id,
            "name": name,
            "event": event_type,
            "last_message": "",
            "message_count": 0,
            "first_seen": now,
            "last_seen": now,
        })

        if name and name != user_id:
            existing["name"] = name
        elif not existing.get("name"):
            existing["name"] = name

        existing["event"] = event_type
        existing["last_seen"] = str(payload.get("timestamp") or now)

        if message != "":
            existing["last_message"] = message
            existing["message_count"] = int(existing.get("message_count", 0)) + 1

        users[user_id] = existing

        data["events"].append({
            "timestamp": existing["last_seen"],
            "user_id": user_id,
            "name": existing["name"],
            "event": event_type,
            "message": message if message != "" else None,
        })
        data["events"] = data["events"][-200:]

        save_data(data)

    return jsonify({"ok": True, "status": "ingested", "user": existing}), 200


@app.route("/api/admin/users", methods=["GET"])
def admin_users():
    with FILE_LOCK:
        data = load_data()
        users_list = list(data["users"].values())
        recent_events = data["events"][-50:]

    users_list.sort(key=lambda x: str(x.get("last_seen", "")), reverse=True)
    return jsonify({
        "ok": True,
        "count": len(users_list),
        "users": users_list,
        "recent_events": recent_events,
    }), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
