from datetime import datetime
import json
import os
import uuid

from flask import (
    Flask,
    jsonify,
    make_response,
    redirect,
    render_template_string,
    request,
    session,
    url_for,
)
import requests
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(24).hex()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

BASE_DIR = os.environ.get("STORAGE_DIR", os.getcwd())
DATA_DIR = os.path.join(BASE_DIR, "site_data")
CHATS_ROOT = os.path.join(DATA_DIR, "chats")
MEMBERS_FILE = os.path.join(DATA_DIR, "members.json")

os.makedirs(CHATS_ROOT, exist_ok=True)

ADMIN_PASS = os.environ.get("ADMIN_PASS", "1234")
GROQ_API_KEYS = [
    k.strip() for k in os.environ.get("GROQ_API_KEYS", "").split(",") if k.strip()
]

MEMBER_COOKIE = "ma_site_member_id"


def _clean_id(raw):
  if not raw:
    return None
  cleaned = secure_filename(str(raw).strip())
  return cleaned if 4 <= len(cleaned) <= 64 else None


def load_members():
  if not os.path.exists(MEMBERS_FILE):
    return []
  try:
    with open(MEMBERS_FILE, "r", encoding="utf-8") as f:
      data = json.load(f)
    return data if isinstance(data, list) else []
  except Exception:
    return []


def save_members(members):
  with open(MEMBERS_FILE, "w", encoding="utf-8") as f:
    json.dump(members, f, ensure_ascii=False, indent=2)


def find_member(member_id):
  cid = _clean_id(member_id)
  if not cid:
    return None
  for m in load_members():
    if m.get("id") == cid:
      return m
  return None


def get_current_member():
  mid = (
      _clean_id(session.get("member_id"))
      or _clean_id(request.cookies.get(MEMBER_COOKIE))
      or _clean_id(request.headers.get("X-Member-Id"))
  )
  if not mid and request.is_json:
    try:
      mid = _clean_id((request.json or {}).get("member_id"))
    except Exception:
      mid = None
  member = find_member(mid)
  if member:
    session["member_id"] = member["id"]
  return member


def get_member_chat_path(member_id):
  m_dir = os.path.join(CHATS_ROOT, secure_filename(member_id))
  os.makedirs(m_dir, exist_ok=True)
  return os.path.join(m_dir, "history.json")


def load_member_messages(member_id):
  path = get_member_chat_path(member_id)
  if not os.path.exists(path):
    return []
  try:
    with open(path, "r", encoding="utf-8") as f:
      data = json.load(f)
    return data if isinstance(data, list) else []
  except Exception:
    return []


def save_member_messages(member_id, messages):
  path = get_member_chat_path(member_id)
  with open(path, "w", encoding="utf-8") as f:
    json.dump(messages[-200:], f, ensure_ascii=False, indent=2)


def generate_ai_reply(member, prompt_text, history):
  full_name = f"{member.get('first_name', '')} {member.get('last_name', '')}".strip()
  system_msg = (
      f"Sen Muhammed Ali'nin yapay zeka asistanısın. Şu an seninle konuşan"
      f" kayıtlı kişi: {full_name}. Türkçe, samimi, net ve yardımcı cevap ver."
      " Her cümlenin sonunda 'Reis' kelimesini kullan."
  )

  if not GROQ_API_KEYS:
    return (
        f"Selam {full_name}, API anahtarı henüz eklenmemiş ama mesajını aldım:"
        f" '{prompt_text}'. Render ayarlarına GROQ_API_KEYS eklersen tam motor"
        " devreye girer Reis!"
    )

  msgs = [{"role": "system", "content": system_msg}]
  for h in history[-10:]:
    role = "user" if h.get("sender") == "user" else "assistant"
    txt = str(h.get("text", "")).strip()
    if txt:
      msgs.append({"role": role, "content": txt[:1000]})
  msgs.append({"role": "user", "content": prompt_text})

  for key in GROQ_API_KEYS:
    try:
      resp = requests.post(
          "https://api.groq.com/openai/v1/chat/completions",
          headers={
              "Authorization": f"Bearer {key}",
              "Content-Type": "application/json",
          },
          json={
              "model": "openai/gpt-oss-20b",
              "messages": msgs,
              "temperature": 0.6,
              "max_tokens": 1024,
          },
          timeout=25,
      )
      if resp.status_code == 200:
        reply = resp.json()["choices"][0]["message"]["content"].strip()
        if "reis" not in reply.lower():
          reply += " Reis"
        return reply
    except Exception as e:
      print("Groq hatası:", e)

  return (
      f"Kusura bakma {full_name}, bağlantı tarafında ufak bir aksaklık oldu"
      " ama buradayım Reis!"
  )


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🦁 Muhammed Ali AI - Üyeli Sohbet</title>
    <style>
        * { box-sizing: border-box; }
        body {
            margin: 0;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #101214;
            color: #f3f4f6;
            min-height: 100dvh;
            padding: 14px;
        }
        .wrap { max-width: 780px; margin: 0 auto; }
        .topbar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            background: #181c20;
            border: 1px solid #2b3138;
            border-radius: 16px;
            padding: 12px 16px;
            margin-bottom: 14px;
        }
        .brand { font-weight: 800; font-size: 16px; color: #ffcc00; }
        .btn {
            border: none;
            border-radius: 11px;
            padding: 9px 14px;
            font-weight: 700;
            cursor: pointer;
            font-size: 13px;
            text-decoration: none;
            display: inline-block;
        }
        .btn-gold { background: #ffcc00; color: #111; }
        .btn-green { background: #22c55e; color: #08150c; }
        .btn-red { background: #ef4444; color: #fff; }
        .btn-dark { background: #262c33; color: #e5e7eb; border: 1px solid #3a424c; }

        .card {
            background: #181c20;
            border: 1px solid #2b3138;
            border-radius: 18px;
            padding: 18px;
            margin-bottom: 14px;
        }
        .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
        @media (max-width: 600px) { .grid-2 { grid-template-columns: 1fr; } }

        input[type="text"], input[type="password"] {
            width: 100%;
            padding: 11px 13px;
            border-radius: 12px;
            border: 1px solid #363e47;
            background: #101316;
            color: #fff;
            font-size: 14px;
            outline: none;
        }
        input:focus { border-color: #ffcc00; }

        #chatBox {
            height: 52dvh;
            min-height: 240px;
            overflow-y: auto;
            background: #111417;
            border: 1px solid #282e35;
            border-radius: 14px;
            padding: 12px;
            margin-bottom: 10px;
        }
        .msg-u { color: #ffcc00; font-weight: 700; margin-bottom: 10px; }
        .msg-b {
            background: #1e242b;
            border-left: 4px solid #ffcc00;
            border-radius: 12px;
            padding: 10px 12px;
            margin-bottom: 10px;
            line-height: 1.45;
        }
        .send-row { display: flex; gap: 8px; }
        .member-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            background: #121519;
            border: 1px solid #2a3038;
            border-radius: 13px;
            padding: 11px 14px;
            margin-bottom: 8px;
        }
        .small { font-size: 12px; color: #9ca3af; }
    </style>
</head>
<body>
<div class="wrap">
    <div class="topbar">
        <div class="brand">🦁 MUHAMMED ALİ AI</div>
        <div style="display:flex; gap:8px; align-items:center;">
            <span id="activeMemberBadge" class="small"></span>
            <button class="btn btn-dark" onclick="showAdminView()">👑 Admin</button>
            <button class="btn btn-red" id="logoutBtn" style="display:none;" onclick="logoutMember()">Çıkış</button>
        </div>
    </div>

    <div class="card" id="registerCard">
        <h2 style="margin-top:0; color:#ffcc00;">Kayıt &amp; Giriş</h2>
        <p class="small">Adını ve soyadını yazıp tuşa bastığın anda sisteme kaydedilirsin.</p>
        <div class="grid-2" style="margin-bottom:10px;">
            <input type="text" id="firstNameInput" placeholder="Adın">
            <input type="text" id="lastNameInput" placeholder="Soyadın">
        </div>
        <button class="btn btn-gold" style="width:100%;" onclick="registerMember()">✅ Ad Soyad Kaydet ve Giriş Yap</button>
        <div id="authMsg" class="small" style="margin-top:8px; color:#f87171;"></div>
    </div>

    <div class="card" id="chatCard" style="display:none;">
        <div id="chatBox"></div>
        <div class="send-row">
            <input type="text" id="msgInput" placeholder="Mesajını yaz Reis..." onkeydown="if(event.key==='Enter') sendMessage()">
            <button class="btn btn-gold" onclick="sendMessage()">Gönder</button>
        </div>
    </div>

    <div class="card" id="adminCard" style="display:none;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
            <h2 style="margin:0; color:#ffcc00;">👑 Kayıtlı Kişiler &amp; Sohbetler</h2>
            <button class="btn btn-dark" onclick="closeAdminView()">← Geri</button>
        </div>
        <div id="adminLoginBox" style="display:flex; gap:8px; margin-bottom:12px;">
            <input type="password" id="adminPassInput" placeholder="Admin şifresi">
            <button class="btn btn-green" onclick="loadAdminMembers()">Aç</button>
        </div>
        <div id="adminMembersList"></div>
        <div id="adminSelectedChat" style="display:none; margin-top:14px;">
            <h3 id="adminChatTitle" style="color:#ffcc00; margin-bottom:8px;"></h3>
            <div id="adminChatMessages" style="max-height:280px; overflow-y:auto; background:#111417; padding:12px; border-radius:12px; border:1px solid #282e35;"></div>
        </div>
    </div>
</div>

<script>
let currentMember = null;
let adminPassword = "";

function setMemberUI(member) {
    currentMember = member;
    const regCard = document.getElementById("registerCard");
    const chatCard = document.getElementById("chatCard");
    const badge = document.getElementById("activeMemberBadge");
    const logoutBtn = document.getElementById("logoutBtn");

    if (member) {
        regCard.style.display = "none";
        chatCard.style.display = "block";
        logoutBtn.style.display = "inline-block";
        badge.innerText = member.first_name + " " + member.last_name;
        renderMessages(member.messages || []);
    } else {
        regCard.style.display = "block";
        chatCard.style.display = "none";
        logoutBtn.style.display = "none";
        badge.innerText = "";
    }
}

function escapeHtml(s) {
    return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function renderMessages(list) {
    const box = document.getElementById("chatBox");
    box.innerHTML = "";
    (list || []).forEach(m => {
        const div = document.createElement("div");
        if (m.sender === "user") {
            div.className = "msg-u";
            div.innerHTML = "Sen: " + escapeHtml(m.text);
        } else {
            div.className = "msg-b";
            div.innerHTML = "<b>MUHAMMED ALİ AI:</b> " + escapeHtml(m.text).replace(/\n/g, "<br>");
        }
        box.appendChild(div);
    });
    box.scrollTop = box.scrollHeight;
}

function registerMember() {
    const first_name = document.getElementById("firstNameInput").value.trim();
    const last_name = document.getElementById("lastNameInput").value.trim();
    const msgEl = document.getElementById("authMsg");
    if (!first_name || !last_name) {
        msgEl.innerText = "Lütfen ad ve soyad yaz Reis.";
        return;
    }
    fetch("/api/register_member", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ first_name, last_name })
    })
    .then(r => r.json())
    .then(data => {
        if (!data.success) {
            msgEl.innerText = data.error || "Kayıt başarısız.";
            return;
        }
        msgEl.innerText = "";
        setMemberUI(data.member);
    });
}

function logoutMember() {
    fetch("/api/logout_member", { method: "POST" }).then(() => setMemberUI(null));
}

function sendMessage() {
    const inp = document.getElementById("msgInput");
    const text = inp.value.trim();
    if (!text || !currentMember) return;
    inp.value = "";

    currentMember.messages = currentMember.messages || [];
    currentMember.messages.push({ sender: "user", text });
    renderMessages(currentMember.messages);

    fetch("/api/chat", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ message: text, member_id: currentMember.id })
    })
    .then(r => r.json())
    .then(data => {
        if (data.removed) {
            alert("Kaydın sistemden çıkarılmış Reis.");
            setMemberUI(null);
            return;
        }
        currentMember.messages.push({ sender: "bot", text: data.response });
        renderMessages(currentMember.messages);
    });
}

function showAdminView() {
    document.getElementById("registerCard").style.display = "none";
    document.getElementById("chatCard").style.display = "none";
    document.getElementById("adminCard").style.display = "block";
    if (adminPassword) loadAdminMembers();
}

function closeAdminView() {
    document.getElementById("adminCard").style.display = "none";
    setMemberUI(currentMember);
}

function loadAdminMembers() {
    const passInput = document.getElementById("adminPassInput");
    if (passInput && passInput.value.trim()) {
        adminPassword = passInput.value.trim();
    }
    fetch("/api/admin/members", {
        headers: { "X-Admin-Pass": adminPassword }
    })
    .then(r => r.json())
    .then(data => {
        if (!data.success) {
            alert("Admin şifresi hatalı Reis.");
            return;
        }
        const listEl = document.getElementById("adminMembersList");
        listEl.innerHTML = "";
        if (!data.members.length) {
            listEl.innerHTML = "<div class='small'>Henüz kayıtlı kişi yok.</div>";
            return;
        }
        data.members.forEach(m => {
            const row = document.createElement("div");
            row.className = "member-row";
            row.innerHTML = `
                <div>
                    <b>${escapeHtml(m.first_name)} ${escapeHtml(m.last_name)}</b>
                    <div class="small">Kayıt: ${escapeHtml(m.joined_at)} • ${m.message_count} mesaj</div>
                </div>
                <div style="display:flex; gap:6px;">
                    <button class="btn btn-gold" onclick="inspectMemberChat('${m.id}', '${escapeHtml(m.first_name + " " + m.last_name)}')">Sohbet</button>
                    <button class="btn btn-red" onclick="removeMember('${m.id}')">Çıkart</button>
                </div>
            `;
            listEl.appendChild(row);
        });
    });
}

function inspectMemberChat(memberId, fullName) {
    fetch("/api/admin/member/" + encodeURIComponent(memberId) + "/chat", {
        headers: { "X-Admin-Pass": adminPassword }
    })
    .then(r => r.json())
    .then(data => {
        if (!data.success) return;
        document.getElementById("adminSelectedChat").style.display = "block";
        document.getElementById("adminChatTitle").innerText = fullName + " — Sohbet Geçmişi";
        const box = document.getElementById("adminChatMessages");
        box.innerHTML = "";
        (data.messages || []).forEach(m => {
            const d = document.createElement("div");
            d.style.marginBottom = "8px";
            d.innerHTML = `<b>${m.sender === "user" ? escapeHtml(fullName) : "AI"}:</b> ${escapeHtml(m.text)}`;
            box.appendChild(d);
        });
        if (!(data.messages || []).length) {
            box.innerHTML = "<div class='small'>Bu kişinin henüz mesajı yok.</div>";
        }
    });
}

function removeMember(memberId) {
    if (!confirm("Bu kişiyi kayıtlı listeden çıkartmak istiyor musun?")) return;
    fetch("/api/admin/remove_member", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-Admin-Pass": adminPassword
        },
        body: JSON.stringify({ member_id: memberId })
    })
    .then(r => r.json())
    .then(data => {
        if (data.success) {
            document.getElementById("adminSelectedChat").style.display = "none";
            loadAdminMembers();
            if (currentMember && currentMember.id === memberId) {
                setMemberUI(null);
            }
        }
    });
}

fetch("/api/session")
    .then(r => r.json())
    .then(data => {
        if (data.member) setMemberUI(data.member);
    });
</script>
</body>
</html>
"""


@app.route("/")
def index():
  return render_template_string(HTML_PAGE)


@app.route("/api/session")
def api_session():
  member = get_current_member()
  if not member:
    return jsonify({"member": None})
  return jsonify({
      "member": {
          "id": member["id"],
          "first_name": member["first_name"],
          "last_name": member["last_name"],
          "joined_at": member.get("joined_at", ""),
          "messages": load_member_messages(member["id"]),
      }
  })


@app.route("/api/register_member", methods=["POST"])
def register_member():
  req = request.json or {}
  first_name = " ".join((req.get("first_name") or "").split())[:40]
  last_name = " ".join((req.get("last_name") or "").split())[:40]
  if not first_name or not last_name:
    return jsonify({"success": False, "error": "Ad ve soyad zorunlu."})

  members = load_members()
  existing = next(
      (
          m
          for m in members
          if m.get("first_name", "").lower() == first_name.lower()
          and m.get("last_name", "").lower() == last_name.lower()
      ),
      None,
  )

  if existing:
    member = existing
  else:
    member = {
        "id": uuid.uuid4().hex[:12],
        "first_name": first_name,
        "last_name": last_name,
        "joined_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
    }
    members.insert(0, member)
    save_members(members)

  session["member_id"] = member["id"]
  resp = make_response(
      jsonify({
          "success": True,
          "member": {
              "id": member["id"],
              "first_name": member["first_name"],
              "last_name": member["last_name"],
              "joined_at": member["joined_at"],
              "messages": load_member_messages(member["id"]),
          },
      })
  )
  resp.set_cookie(
      MEMBER_COOKIE, member["id"], max_age=31536000, path="/", samesite="Lax"
  )
  return resp


@app.route("/api/logout_member", methods=["POST"])
def logout_member():
  session.pop("member_id", None)
  resp = make_response(jsonify({"success": True}))
  resp.delete_cookie(MEMBER_COOKIE, path="/")
  return resp


@app.route("/api/chat", methods=["POST"])
def api_chat():
  req = request.json or {}
  text = (req.get("message") or "").strip()
  member = find_member(req.get("member_id")) or get_current_member()

  if not member:
    return jsonify({"removed": True, "response": "Önce ad soyad ile giriş yap Reis."})
  if not text:
    return jsonify({"response": "Boş mesaj göndermeyelim Reis."})

  history = load_member_messages(member["id"])
  reply = generate_ai_reply(member, text, history)

  now_str = datetime.now().strftime("%H:%M")
  history.append({"sender": "user", "text": text, "time": now_str})
  history.append({"sender": "bot", "text": reply, "time": now_str})
  save_member_messages(member["id"], history)

  return jsonify({"success": True, "response": reply})


def _is_admin():
  provided = request.headers.get("X-Admin-Pass", "")
  return bool(ADMIN_PASS) and provided == ADMIN_PASS


@app.route("/api/admin/members")
def admin_members():
  if not _is_admin():
    return jsonify({"success": False}), 401
  members = load_members()
  out = []
  for m in members:
    msgs = load_member_messages(m["id"])
    out.append({
        "id": m["id"],
        "first_name": m["first_name"],
        "last_name": m["last_name"],
        "joined_at": m.get("joined_at", ""),
        "message_count": len(msgs),
    })
  return jsonify({"success": True, "members": out})


@app.route("/api/admin/member/<member_id>/chat")
def admin_member_chat(member_id):
  if not _is_admin():
    return jsonify({"success": False}), 401
  member = find_member(member_id)
  if not member:
    return jsonify({"success": False}), 404
  return jsonify({"success": True, "messages": load_member_messages(member["id"])})


@app.route("/api/admin/remove_member", methods=["POST"])
def admin_remove_member():
  if not _is_admin():
    return jsonify({"success": False}), 401
  req = request.json or {}
  target_id = _clean_id(req.get("member_id"))
  if not target_id:
    return jsonify({"success": False})
  members = [m for m in load_members() if m.get("id") != target_id]
  save_members(members)
  return jsonify({"success": True})


if __name__ == "__main__":
  port = int(os.environ.get("PORT", 5000))
  app.run(host="0.0.0.0", port=port)
