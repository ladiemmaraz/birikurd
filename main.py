import os
import requests
import json
import re
from flask import Flask, request, jsonify, render_template_string, session, redirect, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "a-very-secret-key-byrikurd")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "password123")


def is_admin():
    return session.get('is_admin', False)


# ==================== ڕێکخستنی ئەلفوبێ ====================
def normalize_kurdish(text):
    if not text:
        return ""
    text = str(text).replace("ي", "ی").replace("ك", "ک").replace("ة", "ە")
    text = re.sub(r"\s+", " ", text).strip()
    return text


# ==================== سیستەمی زانیاری (Knowledge Base) ====================
KB_FILE = "knowledge_base.json"


def load_kb():
    try:
        if os.path.exists(KB_FILE):
            with open(KB_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"Error loading KB: {e}")
    return {}


def save_kb(kb):
    try:
        with open(KB_FILE, "w", encoding="utf-8") as f:
            json.dump(kb, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Error saving KB: {e}")


# ==================== سیستەمی فەرهەنگ ====================
DICT_FILE = "dictionary.json"


def load_dictionary():
    try:
        if os.path.exists(DICT_FILE):
            with open(DICT_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"Error loading Dict: {e}")
    return {}


def save_dictionary(dictionary):
    try:
        with open(DICT_FILE, "w", encoding="utf-8") as f:
            json.dump(dictionary, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Error saving Dict: {e}")


def sort_dictionary(dictionary):
    """ڕێکخستنی فەرهەنگ بەپێی ئەلفوبێی کوردی"""
    kurdish_alphabet = "ئابپتجچحخدرڕزژسشعغفقڤکگلڵمنوهەی"
    sorted_dict = {}
    for char in kurdish_alphabet:
        for key in sorted(dictionary.keys()):
            if key.startswith(char) and key not in sorted_dict:
                sorted_dict[key] = dictionary[key]
    for key in sorted(dictionary.keys()):
        if key not in sorted_dict:
            sorted_dict[key] = dictionary[key]
    return sorted_dict


# ==================== پرۆمپتی فەرهەنگ ====================
DICT_PROMPT = """تۆ شارەزایەکی باڵای فەرهەنگسازی (Lexicography) و زمانەوانی کوردیت. ئەرکی تۆ ئەوەیە کە وشەیەک کە بەکارهێنەر پێت دەدات، بەپێی ستانداردەکانی نێودەوڵەتی (وەک ISO، IPA، و LMF) شیکاری بکەیت و زانیارییەکانی بەم شێوازەی خوارەوە بۆم دابنێیت.

تکایە زانیارییەکان بە فۆرماتی JSON و بەم پێکهاتەیە بۆم بنێرە (تەنها کۆدی JSON بنێرە، هیچ دەقێکی تر لەگەڵی مەکە):

{
  "sorani": "وشە بە کوردی سۆرانی (ڕێنووسی ستاندارد)",
  "kurmanji": "وشە بە کوردی کرمانجی (بە ئەلفوبێی لاتینی)",
  "english": "وشە بە ئینگلیزی",
  "ipa": "/هێمای فۆنێتیکی نێودەوڵەتی (IPA)/",
  "pos": "پۆلی ڕێزمانی (وەک: Noun، Verb، Adjective)",
  "definition_sorani": "پێناسەیەکی ڕوون و بێ بازنەیی بە کوردی سۆرانی",
  "example_sorani": "ڕستەیەکی نموونە کە وشەکە تێیدا بەکارهاتووە",
  "synonyms": ["هاوواتا ١", "هاوواتا ٢"],
  "register": "شێوازی بەکارهێنان (وەک: فەرمی، زارەکی، زانستی)"
}

یاساکان:
١. پێناسە دەبێت ڕوون و بێ بازنەیی بێت (وشەکە بە وشەکە نەسەلمێنرێت).
٢. هێمای فۆنێتیکی (IPA) دەبێت تەنها بۆ گۆکردنی وشەکە بێت.
٣. ئەگەر وشەکە چەند مانایەکی هەبوو، تەنها مانای سەرەکی و باوترین مانای بنووسە.
٤. دەرئەنجامەکە دەبێت بە تەواوی لەگەڵ ستانداردەکانی فەرهەنگسازی بگونجێت."""

# ==================== ڕووکار ====================
HTML_PAGE = """
<!DOCTYPE html>
<html lang="ckb" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>byrikurd | یاریدەدەری کوردی</title>
    <style>
        :root { --primary: #059669; --bg: #f9fafb; --text: #1f2937; --card-bg: #ffffff; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: var(--bg); color: var(--text); margin: 0; display: flex; justify-content: center; height: 100vh; }
        .chat-container { width: 100%; max-width: 600px; background: var(--card-bg); display: flex; flex-direction: column; box-shadow: 0 4px 12px rgba(0,0,0,0.15); border-radius: 12px; overflow: hidden; margin: 20px; }
        .header { background: var(--primary); color: white; padding: 20px; text-align: center; font-size: 22px; font-weight: bold; display: flex; justify-content: space-between; align-items: center; }
        .header button, .header a { background: rgba(255,255,255,0.2); border: none; color: white; padding: 8px 15px; border-radius: 8px; cursor: pointer; font-family: inherit; font-size: 14px; text-decoration: none; margin-left: 5px; }
        .chat-box { flex: 1; padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; }
        .message { padding: 15px 20px; border-radius: 18px; max-width: 80%; line-height: 1.6; white-space: pre-wrap; font-size: 15px; }
        .user { background: #dbeafe; align-self: flex-end; border-bottom-right-radius: 4px; }
        .bot { background: #f3f4f6; align-self: flex-start; border-bottom-left-radius: 4px; }
        .input-area { display: flex; padding: 20px; border-top: 1px solid #e5e7eb; gap: 10px; background: var(--card-bg); }
        input { flex: 1; padding: 14px; border: 1px solid #d1d5db; border-radius: 10px; outline: none; font-family: inherit; font-size: 15px; }
        button { background: var(--primary); color: white; border: none; padding: 14px 24px; border-radius: 10px; cursor: pointer; font-family: inherit; font-weight: bold; font-size: 15px; }
        button:hover { background: #047857; }
        .modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); justify-content: center; align-items: center; z-index: 1000; }
        .modal-content { background: white; padding: 20px; border-radius: 12px; width: 90%; max-width: 500px; max-height: 80vh; overflow-y: auto; }
        .modal-content h2 { margin-top: 0; color: var(--primary); }
        .dict-list { display: flex; flex-direction: column; gap: 10px; margin-bottom: 20px; }
        .dict-item { display: flex; flex-direction: column; padding: 10px; border-bottom: 1px solid #e5e7eb; font-size: 14px; }
        .dict-item strong { color: var(--primary); font-size: 16px; margin-bottom: 5px; }
        .dict-item .detail { font-size: 13px; color: #4b5563; margin: 2px 0; }
        .search-box { margin-bottom: 15px; }
    </style>
</head>
<body>
    <div class="chat-container">
        <div class="header">
            <span>🌿 byrikurd</span>
            <div>
                {% if is_admin %}
                    <button onclick="showModal('teachModal')">فێرکردن</button>
                    <button onclick="showModal('dictModal')">فەرهەنگ</button>
                    <a href="/logout">دەرچوون</a>
                {% else %}
                    <a href="/login">چوونەژوورەوە</a>
                {% endif %}
            </div>
        </div>
        <div class="chat-box" id="chat-box">
            <div class="message bot">سڵاو! من byrikurd م. دەتوانم لە زانیارییەکانت فێر بم. پرسیارەکەت لێ بکە.</div>
        </div>
        <div class="input-area">
            <input type="text" id="user-input" placeholder="پەیامەکەت بنووسە..." onkeypress="handleKeyPress(event)">
            <button onclick="sendMessage()">ناردن</button>
        </div>
    </div>

    <!-- مۆداڵی فێرکردن -->
    <div id="teachModal" class="modal">
        <div class="modal-content">
            <h2>🧠 فێرکردنی ناوخۆیی</h2>
            <div id="kbList" class="dict-list"></div>
            <div style="display: flex; flex-direction: column; gap: 10px;">
                <input type="text" id="newQuestion" placeholder="پرسیار (بۆ نموونە: مێژووی قەڵای دمدم)">
                <textarea id="newAnswer" placeholder="وەڵام (زانیارییەکان لێرە بنووسە)..." rows="4" style="padding:10px; border-radius:10px; border:1px solid #ccc; font-family:inherit;"></textarea>
                <button onclick="addKB()">پاشەکەوتکردن</button>
            </div>
            <button onclick="closeModal('teachModal')" style="margin-top: 15px; background: #6b7280; width: 100%;">داخستن</button>
        </div>
    </div>

    <!-- مۆداڵی فەرهەنگ -->
    <div id="dictModal" class="modal">
        <div class="modal-content">
            <h2>📖 فەرهەنگی سێ زمانە</h2>
            <div class="search-box">
                <input type="text" id="searchInput" placeholder="گەڕان بۆ وشە..." oninput="searchWord()">
            </div>
            <div id="dictList" class="dict-list"></div>
            <div style="display: flex; flex-direction: column; gap: 10px; margin-top: 20px; border-top: 2px solid #ccc; padding-top: 15px;">
                <input type="text" id="newWordSorani" placeholder="کوردی سۆرانی...">
                <input type="text" id="newWordKurmanji" placeholder="کرمانجی...">
                <input type="text" id="newWordEnglish" placeholder="ئینگلیزی...">
                <button onclick="addWord()">زیادکردنی وشە</button>
            </div>
            <button onclick="copyPrompt()" style="background: #2563eb; margin-top: 10px; width: 100%;">📋 کۆپیکردنی پرۆمپت (بۆ Gemini)</button>
            <button onclick="importFromJson()" style="background: #2563eb; margin-top: 10px; width: 100%;">📥 هاوردەکردن لە JSON</button>
            <button onclick="closeModal('dictModal')" style="margin-top: 15px; background: #6b7280; width: 100%;">داخستن</button>
        </div>
    </div>

    <script>
        const chatBox = document.getElementById('chat-box');
        const userInput = document.getElementById('user-input');
        const dictPrompt = `تۆ شارەزایەکی باڵای فەرهەنگسازی (Lexicography) و زمانەوانی کوردیت. ئەرکی تۆ ئەوەیە کە وشەیەک کە بەکارهێنەر پێت دەدات، بەپێی ستانداردەکانی نێودەوڵەتی (وەک ISO، IPA، و LMF) شیکاری بکەیت و زانیارییەکانی بەم شێوازەی خوارەوە بۆم دابنێیت.

تکایە زانیارییەکان بە فۆرماتی JSON و بەم پێکهاتەیە بۆم بنێرە (تەنها کۆدی JSON بنێرە، هیچ دەقێکی تر لەگەڵی مەکە):

{
  "sorani": "وشە بە کوردی سۆرانی (ڕێنووسی ستاندارد)",
  "kurmanji": "وشە بە کوردی کرمانجی (بە ئەلفوبێی لاتینی)",
  "english": "وشە بە ئینگلیزی",
  "ipa": "/هێمای فۆنێتیکی نێودەوڵەتی (IPA)/",
  "pos": "پۆلی ڕێزمانی (وەک: Noun، Verb، Adjective)",
  "definition_sorani": "پێناسەیەکی ڕوون و بێ بازنەیی بە کوردی سۆرانی",
  "example_sorani": "ڕستەیەکی نموونە کە وشەکە تێیدا بەکارهاتووە",
  "synonyms": ["هاوواتا ١", "هاوواتا ٢"],
  "register": "شێوازی بەکارهێنان (وەک: فەرمی، زارەکی، زانستی)"
}

یاساکان:
١. پێناسە دەبێت ڕوون و بێ بازنەیی بێت (وشەکە بە وشەکە نەسەلمێنرێت).
٢. هێمای فۆنێتیکی (IPA) دەبێت تەنها بۆ گۆکردنی وشەکە بێت.
٣. ئەگەر وشەکە چەند مانایەکی هەبوو، تەنها مانای سەرەکی و باوترین مانای بنووسە.
٤. دەرئەنجامەکە دەبێت بە تەواوی لەگەڵ ستانداردەکانی فەرهەنگسازی بگونجێت.`;

        function addMessage(text, sender) {
            const div = document.createElement('div');
            div.className = `message ${sender}`;
            div.innerText = text;
            chatBox.appendChild(div);
            chatBox.scrollTop = chatBox.scrollHeight;
        }

        async function sendMessage() {
            const text = userInput.value.trim();
            if (!text) return;
            addMessage(text, 'user');
            userInput.value = '';
            const loadingDiv = document.createElement('div');
            loadingDiv.className = 'message bot loading';
            loadingDiv.innerText = 'دەنووسێت...';
            chatBox.appendChild(loadingDiv);
            chatBox.scrollTop = chatBox.scrollHeight;

            try {
                const response = await fetch('/chat', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ message: text })
                });
                const data = await response.json();
                chatBox.removeChild(loadingDiv);
                addMessage(data.reply, 'bot');
            } catch (error) {
                chatBox.removeChild(loadingDiv);
                addMessage('هەڵەیەک ڕوویدا لە پەیوەندیدا.', 'bot');
            }
        }

        function handleKeyPress(e) {
            if (e.key === 'Enter') sendMessage();
        }

        function showModal(id) {
            document.getElementById(id).style.display = 'flex';
            if (id === 'dictModal') loadDictionary();
            if (id === 'teachModal') loadKB();
        }

        function closeModal(id) {
            document.getElementById(id).style.display = 'none';
        }

        function copyPrompt() {
            navigator.clipboard.writeText(dictPrompt).then(() => {
                alert('پرۆمپتەکە کۆپی کرا! ئێستا بچۆ بۆ Gemini و وشەکە بنێرە.');
            }).catch(err => {
                alert('هەڵە لە کۆپیکردن: ' + err);
            });
        }

        // ==================== فەرهەنگ ====================
        let allWords = {};

        async function loadDictionary() {
            const response = await fetch('/dictionary');
            allWords = await response.json();
            renderDictionary(allWords);
        }

        function renderDictionary(data) {
            const list = document.getElementById('dictList');
            list.innerHTML = '';
            if (Object.keys(data).length === 0) {
                list.innerHTML = '<p style="text-align: center;">فەرهەنگ بەتاڵە. وشەی نوێ زیاد بکە.</p>';
                return;
            }
            for (const [word, meanings] of Object.entries(data)) {
                let html = `<div class="dict-item">
                    <strong>${word}</strong>
                    <div class="detail">کرمانجی: ${meanings.kurmanji || '-'}</div>
                    <div class="detail">ئینگلیزی: ${meanings.english || '-'}</div>`;

                if (meanings.ipa) html += `<div class="detail">IPA: ${meanings.ipa}</div>`;
                if (meanings.pos) html += `<div class="detail">پۆل: ${meanings.pos}</div>`;
                if (meanings.definition_sorani) html += `<div class="detail">پێناسە: ${meanings.definition_sorani}</div>`;
                if (meanings.example_sorani) html += `<div class="detail">نموونە: ${meanings.example_sorani}</div>`;
                if (meanings.synonyms && meanings.synonyms.length > 0) html += `<div class="detail">هاوواتا: ${meanings.synonyms.join('، ')}</div>`;
                if (meanings.register) html += `<div class="detail">شێواز: ${meanings.register}</div>`;

                html += `</div>`;
                list.innerHTML += html;
            }
        }

        function searchWord() {
            const query = document.getElementById('searchInput').value.trim();
            if (!query) {
                renderDictionary(allWords);
                return;
            }
            const filtered = {};
            for (const [word, meanings] of Object.entries(allWords)) {
                if (word.includes(query) || (meanings.kurmanji && meanings.kurmanji.includes(query)) || (meanings.english && meanings.english.toLowerCase().includes(query.toLowerCase()))) {
                    filtered[word] = meanings;
                }
            }
            renderDictionary(filtered);
        }

        async function addWord() {
            const sorani = document.getElementById('newWordSorani').value.trim();
            const kurmanji = document.getElementById('newWordKurmanji').value.trim();
            const english = document.getElementById('newWordEnglish').value.trim();
            if (!sorani) return alert('پێویستە وشەی سۆرانی بنووسیت');
            await fetch('/add_word', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ sorani, kurmanji, english })
            });
            document.getElementById('newWordSorani').value = '';
            document.getElementById('newWordKurmanji').value = '';
            document.getElementById('newWordEnglish').value = '';
            loadDictionary();
        }

        async function importFromJson() {
            const jsonText = prompt("تکایە کۆدی JSON کە لە Gemini وەرتگرتووە لێرە دابنێ:");
            if (!jsonText) return;
            try {
                const data = JSON.parse(jsonText);
                if (!data.sorani) {
                    alert("هەڵە: پێکهاتەی JSON دروست نییە. دەبێت کلیلێک بە ناوی 'sorani' هەبێت.");
                    return;
                }
                const response = await fetch('/add_word', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        sorani: data.sorani,
                        kurmanji: data.kurmanji || "",
                        english: data.english || "",
                        ipa: data.ipa || "",
                        pos: data.pos || "",
                        definition_sorani: data.definition_sorani || "",
                        example_sorani: data.example_sorani || "",
                        synonyms: data.synonyms || [],
                        register: data.register || ""
                    })
                });
                if (response.ok) {
                    alert("وشەکە بە سەرکەوتوویی زیادکرا!");
                    loadDictionary();
                } else {
                    alert("هەڵەیەک ڕوویدا لە پاشەکەوتکردن.");
                }
            } catch (e) {
                alert("هەڵە لە خوێندنەوەی JSON: " + e.message);
            }
        }

        // ==================== فێرکردن ====================
        async function loadKB() {
            const response = await fetch('/knowledge');
            const data = await response.json();
            const list = document.getElementById('kbList');
            list.innerHTML = '';
            for (const [q, a] of Object.entries(data)) {
                list.innerHTML += `<div class="dict-item" style="flex-direction:column; align-items:flex-start;"><strong>${q}</strong><br><span style="color:#059669">${a}</span></div>`;
            }
        }

        async function addKB() {
            const question = document.getElementById('newQuestion').value.trim();
            const answer = document.getElementById('newAnswer').value.trim();
            if (!question || !answer) return alert('پێویستە پرسیار و وەڵام بنووسیت');
            await fetch('/add_knowledge', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ question, answer })
            });
            document.getElementById('newQuestion').value = '';
            document.getElementById('newAnswer').value = '';
            loadKB();
        }

        window.onclick = function(event) {
            if (event.target.classList.contains('modal')) {
                event.target.style.display = 'none';
            }
        }
    </script>
</body>
</html>
"""

LOGIN_PAGE = """
<!DOCTYPE html>
<html lang="ckb" dir="rtl">
<head><meta charset="UTF-8"><title>چوونەژوورەوە</title></head>
<body style="display:flex; justify-content:center; align-items:center; height:100vh; font-family:sans-serif;">
    <form method="POST" action="/login" style="display:flex; flex-direction:column; gap:10px; padding:20px; border:1px solid #ccc; border-radius:10px;">
        <h2>چوونەژوورەوە بۆ بەڕێوەبەر</h2>
        <input type="text" name="username" placeholder="ناوی بەکارهێنەر" required>
        <input type="password" name="password" placeholder="پاسوۆرد" required>
        <button type="submit">چوونەژوورەوە</button>
        {% if error %}<p style="color:red">{{ error }}</p>{% endif %}
    </form>
</body>
</html>
"""


@app.route('/')
def home():
    return render_template_string(HTML_PAGE, is_admin=is_admin())


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if request.form['username'] == ADMIN_USERNAME and request.form['password'] == ADMIN_PASSWORD:
            session['is_admin'] = True
            return redirect(url_for('home'))
        return render_template_string(LOGIN_PAGE, error="ناوی بەکارهێنەر یان پاسوۆرد هەڵەیە.")
    return render_template_string(LOGIN_PAGE)


@app.route('/logout')
def logout():
    session.pop('is_admin', None)
    return redirect(url_for('home'))


@app.route('/dictionary', methods=['GET'])
def get_dictionary():
    if not is_admin(): return jsonify({"error": "دەستپێگەیشتن ڕەتکرایەوە"}), 403
    return jsonify(load_dictionary())


@app.route('/add_word', methods=['POST'])
def add_word():
    if not is_admin(): return jsonify({"status": "error"}), 403
    data = request.json
    sorani = normalize_kurdish(data.get('sorani', ''))
    if sorani:
        dictionary = load_dictionary()
        dictionary[sorani] = {
            "sorani": sorani,
            "kurmanji": data.get('kurmanji', ''),
            "english": data.get('english', ''),
            "ipa": data.get('ipa', ''),
            "pos": data.get('pos', ''),
            "definition_sorani": data.get('definition_sorani', ''),
            "example_sorani": data.get('example_sorani', ''),
            "synonyms": data.get('synonyms', []),
            "register": data.get('register', '')
        }
        dictionary = sort_dictionary(dictionary)
        save_dictionary(dictionary)
        return jsonify({"status": "success"})
    return jsonify({"status": "error"}), 400


@app.route('/knowledge', methods=['GET'])
def get_knowledge():
    if not is_admin(): return jsonify({"error": "دەستپێگەیشتن ڕەتکرایەوە"}), 403
    return jsonify(load_kb())


@app.route('/add_knowledge', methods=['POST'])
def add_knowledge():
    if not is_admin(): return jsonify({"status": "error"}), 403
    data = request.json
    question = normalize_kurdish(data.get('question', ''))
    answer = data.get('answer', '')
    if question and answer:
        kb = load_kb()
        kb[question] = answer
        save_kb(kb)
        return jsonify({"status": "success"})
    return jsonify({"status": "error"}), 400


@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message', '')
    if not message: return jsonify({"reply": "تکایە نامەیەک بنووسە."})
    if not GEMINI_API_KEY: return jsonify({"reply": "ببورە، GEMINI_API_KEY لە Render دانەنراوە."})

    message = normalize_kurdish(message)

    # گەڕان لە فەرهەنگ
    dictionary = load_dictionary()
    dict_reply = None
    for word, meanings in dictionary.items():
        if word in message:
            # پیشاندانی هەموو زانیارییەکانی فەرهەنگ
            dict_reply = f"فەرهەنگ: {word}\nکرمانجی: {meanings.get('kurmanji', '-')}\nئینگلیزی: {meanings.get('english', '-')}"
            if meanings.get('ipa'): dict_reply += f"\nIPA: {meanings['ipa']}"
            if meanings.get('pos'): dict_reply += f"\nپۆل: {meanings['pos']}"
            if meanings.get('definition_sorani'): dict_reply += f"\nپێناسە: {meanings['definition_sorani']}"
            if meanings.get('example_sorani'): dict_reply += f"\nنموونە: {meanings['example_sorani']}"
            if meanings.get('synonyms'): dict_reply += f"\nهاوواتا: {', '.join(meanings['synonyms'])}"
            if meanings.get('register'): dict_reply += f"\nشێواز: {meanings['register']}"
            break

    # گەڕان لە زانیارییەکان
    kb = load_kb()
    kb_reply = None
    for q, a in kb.items():
        if q in message or message in q:
            kb_reply = a
            break

    chat_history = session.get('chat_history', [])
    chat_history.append({"role": "user", "parts": [{"text": message}]})

    system_prompt = (
        "تۆ byrikurd یت، یاریدەدەرێکی زیرەک و شارەزای کورد. "
        "بە زمانی کوردیی سۆرانی وەڵام بدەرەوە. "
        "وەڵامەکانت دەبێت درێژ، تەواو و وردەکاری تێدا بێت. "
        "هەرگیز وەڵامەکەت لە نیوەڕێدا مەبڕە. "
        "هیچ هێمایەکی وەک ستێرە (*) یان هێمای کۆدی (`) بەکارمەهێنە و تەنها دەقی ڕووت بنووسە. "
        "لە وەڵامەکانتدا ڕێز لە مێژووی گفتوگۆ بگرە."
    )

    if kb_reply:
        system_prompt += f"\n\nزانیاری پێشوو لەسەر ئەم بابەتە: {kb_reply}"

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": chat_history,
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 8192}
    }

    try:
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        result = response.json()
        candidates = result.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            reply = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            if reply:
                reply = reply.replace("**", "").replace("*", "").replace("`", "")
                if dict_reply:
                    reply = dict_reply + "\n\n" + reply
                chat_history.append({"role": "model", "parts": [{"text": reply}]})
                session['chat_history'] = chat_history
                return jsonify({"reply": reply})
        return jsonify({"reply": "ببورە، وەڵامێکی دروست لە Gemini وەرنەگیرا."})
    except Exception as e:
        return jsonify({"reply": f"ببورە، هەڵەیەک ڕوویدا: {str(e)}"})


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)