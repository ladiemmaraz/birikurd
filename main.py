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
MISSING_FILE = "missing_words.json"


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


def load_missing():
    try:
        if os.path.exists(MISSING_FILE):
            with open(MISSING_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"Error loading missing: {e}")
    return []


def save_missing(missing_list):
    try:
        with open(MISSING_FILE, "w", encoding="utf-8") as f:
            json.dump(missing_list, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Error saving missing: {e}")


def sort_dictionary(dictionary):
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


# ==================== ڕووکار ====================
HTML_PAGE = """
<!DOCTYPE html>
<html lang="ckb" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>byrikurd | یاریدەدەری کوردی</title>
    <style>
        :root { --primary: #059669; --bg: #f3f4f6; --text: #1f2937; --card-bg: #ffffff; }
        * { box-sizing: border-box; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: var(--bg); color: var(--text); margin: 0; display: flex; justify-content: center; height: 100vh; height: 100dvh; }
        .chat-container { width: 100%; max-width: 600px; background: var(--card-bg); display: flex; flex-direction: column; box-shadow: 0 4px 12px rgba(0,0,0,0.15); border-radius: 12px; overflow: hidden; margin: 20px; }
        .header { background: var(--primary); color: white; padding: 15px 20px; text-align: center; font-size: 20px; font-weight: bold; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;}
        .header-buttons { display: flex; gap: 5px; flex-wrap: wrap; justify-content: center;}
        .header button, .header a { background: rgba(255,255,255,0.2); border: none; color: white; padding: 6px 10px; border-radius: 8px; cursor: pointer; font-family: inherit; font-size: 13px; text-decoration: none; }
        .header button:hover, .header a:hover { background: rgba(255,255,255,0.3); }
        .chat-box { flex: 1; padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; }
        .message { padding: 15px 20px; border-radius: 18px; max-width: 85%; line-height: 1.6; white-space: pre-wrap; font-size: 15px; }
        .user { background: #dbeafe; align-self: flex-end; border-bottom-right-radius: 4px; }
        .bot { background: #f3f4f6; align-self: flex-start; border-bottom-left-radius: 4px; }
        .input-area { display: flex; padding: 20px; border-top: 1px solid #e5e7eb; gap: 10px; background: var(--card-bg); }
        input, textarea { flex: 1; padding: 14px; border: 1px solid #d1d5db; border-radius: 10px; outline: none; font-family: inherit; font-size: 15px; }
        button { background: var(--primary); color: white; border: none; padding: 14px 24px; border-radius: 10px; cursor: pointer; font-family: inherit; font-weight: bold; font-size: 15px; transition: 0.2s; }
        button:hover { background: #047857; }

        /* مۆداڵ */
        .modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); justify-content: center; align-items: center; z-index: 1000; }
        .modal-content { background: white; padding: 20px; border-radius: 12px; width: 90%; max-width: 600px; max-height: 85vh; overflow-y: auto; box-shadow: 0 10px 25px rgba(0,0,0,0.2); }
        .modal-content h2 { margin-top: 0; color: var(--primary); display: flex; justify-content: space-between; align-items: center;}
        .search-box { margin-bottom: 15px; }

        /* کارتەکان */
        .dict-grid { display: grid; grid-template-columns: 1fr; gap: 15px; margin-bottom: 15px; }
        .dict-card { background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 15px; box-shadow: 0 2px 5px rgba(0,0,0,0.05); position: relative; }
        .dict-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; border-bottom: 1px solid #f3f4f6; padding-bottom: 8px;}
        .dict-word { font-size: 20px; font-weight: bold; color: var(--primary); }
        .dict-ipa { font-size: 14px; color: #6b7280; font-family: monospace; }
        .dict-translations { font-size: 14px; color: #374151; margin-bottom: 12px; background: #f9fafb; padding: 10px; border-radius: 8px; display: flex; gap: 15px; flex-wrap: wrap;}
        .dict-translations span strong { color: #059669; }
        .dict-def { font-size: 15px; line-height: 1.6; margin-bottom: 10px; color: #1f2937; }
        .dict-example { font-size: 14px; color: #4b5563; font-style: italic; margin-bottom: 12px; background: #fdf2f8; padding: 8px; border-radius: 6px; border-right: 3px solid #ec4899;}
        .dict-tags { display: flex; flex-wrap: wrap; gap: 6px; }
        .tag { background: #e0e7ff; color: #3730a3; padding: 3px 10px; border-radius: 12px; font-size: 12px; font-weight: bold; }
        .tag.pos { background: #fce7f3; color: #9d174d; }
        .tag.register { background: #d1fae5; color: #047857; }

        /* دوگمەکانی سەر کارتەکان */
        .card-actions { position: absolute; top: 10px; left: 10px; display: none; gap: 5px; }
        .dict-card:hover .card-actions { display: flex; }
        .card-actions button { padding: 4px 8px; font-size: 12px; border-radius: 5px; }
        .edit-btn { background: #f59e0b; }
        .delete-btn { background: #ef4444; }

        /* پاگینەیشن */
        .pagination { display: flex; justify-content: center; gap: 10px; margin-bottom: 20px; }
        .pagination button { padding: 8px 15px; font-size: 14px; background: #6b7280; }
        .pagination button:disabled { background: #d1d5db; cursor: not-allowed; }
        .pagination span { display: flex; align-items: center; font-weight: bold; }

        .action-btns { display: flex; gap: 10px; margin-bottom: 15px; }
        .action-btns button { flex: 1; padding: 10px; font-size: 14px; }

        /* بەشی وشە نەدۆزراوەکان */
        .missing-section { background: #fffbeb; border: 1px solid #fcd34d; padding: 15px; border-radius: 8px; margin-bottom: 15px; display: none; }
        .missing-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
        .missing-header h3 { margin: 0; font-size: 15px; color: #b45309; }
        .copy-all-btn { background: #f59e0b; padding: 5px 10px; font-size: 12px; }
        .missing-list { display: flex; flex-direction: column; gap: 5px; max-height: 150px; overflow-y: auto; }
        .missing-item { background: #fef3c7; padding: 8px 10px; border-radius: 6px; font-size: 14px; display: flex; justify-content: space-between; align-items: center; border: 1px solid #fde68a; }
        .missing-item span { cursor: pointer; flex: 1; }
        .missing-item .del-btn { color: #dc2626; font-weight: bold; cursor: pointer; padding: 0 5px; }

        .form-group { display: flex; flex-direction: column; gap: 10px; margin-top: 15px; border-top: 2px dashed #ccc; padding-top: 15px; }

        /* کارتی زانیاری */
        .kb-card { background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 15px; box-shadow: 0 2px 5px rgba(0,0,0,0.05); position: relative; margin-bottom: 15px;}
        .kb-question { font-size: 18px; font-weight: bold; color: var(--primary); margin-bottom: 10px; display: block; }
        .kb-answer { font-size: 15px; line-height: 1.7; color: #374151; white-space: pre-wrap;}
        .kb-card .card-actions { display: none; }
        .kb-card:hover .card-actions { display: flex; }

        /* دیزاینی مۆبایل */
        @media (max-width: 600px) {
            body { padding: 0; }
            .chat-container { margin: 0; border-radius: 0; height: 100dvh; max-height: 100dvh; }
            .modal-content { width: 100%; height: 100%; max-width: 100%; max-height: 100vh; border-radius: 0; padding: 15px; }
            .header { flex-direction: column; gap: 10px; padding: 15px; font-size: 18px; }
            .input-area { padding: 10px; }
            input, textarea, button { padding: 10px; }
        }
    </style>
</head>
<body>
    <div class="chat-container">
        <div class="header">
            <span>🌿 byrikurd</span>
            <div class="header-buttons">
                <button onclick="showModal('dictModal')">فەرهەنگ</button>
                <button onclick="showModal('searchKbModal')">📚 گەڕان لە زانیاری</button>
                {% if is_admin %}
                    <button onclick="showModal('teachModal')">فێرکردن</button>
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

    <!-- مۆداڵی فێرکردن (تەنها بۆ ئەدمین) -->
    {% if is_admin %}
    <div id="teachModal" class="modal">
        <div class="modal-content">
            <h2>🧠 فێرکردنی ناوخۆیی <button onclick="closeModal('teachModal')" style="padding:5px 10px; font-size:12px; background:#6b7280;">داخستن</button></h2>
            <div id="kbListAdmin" style="display:flex; flex-direction:column; gap:10px; margin-bottom:20px; max-height:250px; overflow-y:auto;"></div>
            <div class="form-group">
                <input type="text" id="newQuestion" placeholder="پرسیار (بۆ نموونە: مێژووی قەڵای دمدم)">
                <textarea id="newAnswer" placeholder="وەڵام..." rows="4" style="padding:10px; border-radius:10px; border:1px solid #ccc; font-family:inherit;"></textarea>
                <div style="display:flex; gap:10px;">
                    <button id="saveKBBtn" onclick="submitKB()" style="flex:2;">پاشەکەوتکردن</button>
                    <button id="cancelKBBtn" onclick="cancelEditKB()" style="flex:1; background:#ef4444; display:none;">پەشیمانبوونەوە</button>
                </div>
            </div>
        </div>
    </div>
    {% endif %}

    <!-- مۆداڵی گەڕان لە زانیاری (بۆ هەمووان) -->
    <div id="searchKbModal" class="modal">
        <div class="modal-content">
            <h2>📚 گەڕان لە زانیارییەکان <button onclick="closeModal('searchKbModal')" style="padding:5px 10px; font-size:12px; background:#6b7280;">داخستن</button></h2>
            <div class="search-box">
                <input type="text" id="kbSearchInput" placeholder="گەڕان بۆ پرسیار یان وشەیەک لە وەڵام..." oninput="filterPublicKB()" style="width:100%; box-sizing:border-box;">
            </div>
            <div id="kbPublicResults" style="display:flex; flex-direction:column; gap:10px; max-height:60vh; overflow-y:auto;"></div>
        </div>
    </div>

    <!-- مۆداڵی فەرهەنگ (بۆ هەمووان) -->
    <div id="dictModal" class="modal">
        <div class="modal-content">
            <h2>📖 فەرهەنگی سێ زمانە <button onclick="closeModal('dictModal')" style="padding:5px 10px; font-size:12px; background:#6b7280;">داخستن</button></h2>

            <div class="search-box">
                <input type="text" id="searchInput" placeholder="گەڕان بۆ وشە..." oninput="debounceSearch()" style="width:100%; box-sizing:border-box;">
            </div>

            {% if is_admin %}
            <div id="missingSection" class="missing-section">
                <div class="missing-header">
                    <h3>⚠️ ئەم وشانە داواکراون:</h3>
                    <button class="copy-all-btn" onclick="copyAllMissingWords()">📋 کۆپیکردنی هەموو</button>
                </div>
                <div id="missingList" class="missing-list"></div>
            </div>

            <div class="action-btns">
                <button onclick="copyBulkPrompt()" style="background: #2563eb;">📋 پرۆمپت + وشەکان</button>
                <button onclick="importBulkJson()" style="background: #ea580c;">📥 هاوردەکردنی JSON</button>
            </div>
            {% endif %}

            <div id="dictList" class="dict-grid"></div>

            <div class="pagination" id="pagination">
                <button onclick="changePage(-1)" id="prevBtn">پێشوو</button>
                <span id="pageInfo">1 / 1</span>
                <button onclick="changePage(1)" id="nextBtn">دواتر</button>
            </div>

            {% if is_admin %}
            <div class="form-group">
                <h3 style="margin:0; color:#059669;">زیادکردن / دەستکاریکردن</h3>
                <input type="text" id="newWordSorani" placeholder="کوردی سۆرانی...">
                <input type="text" id="newWordKurmanji" placeholder="کرمانجی...">
                <input type="text" id="newWordEnglish" placeholder="ئینگلیزی...">
                <div style="display:flex; gap:10px;">
                    <button id="saveWordBtn" onclick="submitWord()" style="flex:2;">زیادکردنی تاکە وشە</button>
                    <button id="cancelEditBtn" onclick="cancelEditWord()" style="flex:1; background:#ef4444; display:none;">پەشیمانبوونەوە</button>
                </div>
            </div>
            {% endif %}
        </div>
    </div>

    <script>
        const chatBox = document.getElementById('chat-box');
        const userInput = document.getElementById('user-input');
        const isAdmin = {{ 'true' if is_admin else 'false' }};

        // پاگینەیشن و گەڕان
        let currentPage = 1;
        const itemsPerPage = 4;
        let fullData = {};
        let filteredData = {};
        let searchTimeout = null;
        let currentMissingWords = []; 
        let fullKB = {};

        // دەستکاریکردن
        let editingWordKey = null;
        let editingKBKey = null;

        const bulkPrompt = `تۆ شارەزایەکی باڵای فەرهەنگسازی (Lexicography) و زمانەوانی کوردیت. من لیستەیەک وشەت بۆ دەنێرم. تکایە بۆ هەر وشەیەک زانیارییەکان بە فۆرماتی JSON (لەناو لیستێکدا) بۆم بنێرە. هیچ دەقێکی تر لەگەڵی مەکە، تەنها کۆدی JSON.

فۆرماتەکە دەبێت بەم شێوەیە بێت (Array of Objects):
[
  {
    "sorani": "وشە بە سۆرانی",
    "kurmanji": "وشە بە کرمانجی",
    "english": "وشە بە ئینگلیزی",
    "ipa": "/هێمای فۆنێتیکی/",
    "pos": "Noun/Verb/Adjective...",
    "definition_sorani": "پێناسەی ڕوون",
    "example_sorani": "ڕستەی نموونە",
    "synonyms": ["هاوواتا"],
    "register": "فەرمی/زارەکی"
  }
]

یاساکان:
١. پێناسە دەبێت ڕوون و بێ بازنەیی بێت.
٢. دڵنیابەرەوە کە هاوواتاکان بە تەواوی گونجاون لەگەڵ واتاکە و هیچ هەڵەیەکی ڕێنووسی تێدا نییە.
٣. ئەگەر وشەکە چەند مانایەکی هەبوو، تەنها مانای سەرەکی و باوترین مانای بنووسە.

لیستی وشەکان کە دەمەوێت: `;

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
            if (id === 'dictModal') {
                loadDictionary();
                if(isAdmin) loadMissingWords();
            }
            if (id === 'teachModal' && isAdmin) loadKBAdmin();
            if (id === 'searchKbModal') loadKBPublic();
        }

        function closeModal(id) {
            document.getElementById(id).style.display = 'none';
            if (id === 'dictModal') cancelEditWord();
            if (id === 'teachModal') cancelEditKB();
        }

        // ==================== کۆپیکردن ====================
        function copyBulkPrompt() {
            let finalPrompt = bulkPrompt;
            if (currentMissingWords.length > 0) {
                finalPrompt += currentMissingWords.join("، ");
            } else {
                finalPrompt += "(هیچ وشەیەکی نەدۆزراوە نییە)";
            }

            navigator.clipboard.writeText(finalPrompt).then(() => {
                alert('پرۆمپتەکە لەگەڵ لیستی وشەکان کۆپی کرا! ئێستا بچۆ بۆ Gemini.');
            });
        }

        function copyAllMissingWords() {
            if (currentMissingWords.length === 0) return alert('هیچ وشەیەکی نەدۆزراوە نییە.');
            const text = currentMissingWords.join("، ");
            navigator.clipboard.writeText(text).then(() => {
                alert('هەموو وشەکان کۆپی کران!');
            });
        }

        // ==================== گەڕانی زانیاری (بۆ هەمووان) ====================
        async function loadKBPublic() {
            const response = await fetch('/public_knowledge');
            fullKB = await response.json();
            renderKBResults(fullKB);
        }

        function filterPublicKB() {
            const query = document.getElementById('kbSearchInput').value.trim().toLowerCase();
            if (!query) {
                renderKBResults(fullKB);
                return;
            }

            const filtered = {};
            for (const [q, a] of Object.entries(fullKB)) {
                if (q.toLowerCase().includes(query) || a.toLowerCase().includes(query)) {
                    filtered[q] = a;
                }
            }
            renderKBResults(filtered);
        }

        function renderKBResults(data) {
            const container = document.getElementById('kbPublicResults');
            container.innerHTML = '';

            if (Object.keys(data).length === 0) {
                container.innerHTML = '<p style="text-align:center; color:#6b7280; padding:20px;">هیچ زانیارییەک نەدۆزرایەوە.</p>';
                return;
            }

            for (const [q, a] of Object.entries(data)) {
                container.innerHTML += `
                <div class="kb-card">
                    <span class="kb-question">${q}</span>
                    <div class="kb-answer">${a}</div>
                </div>`;
            }
        }

        // ==================== لۆژیکی فەرهەنگ ====================
        async function loadDictionary() {
            const response = await fetch('/dictionary');
            fullData = await response.json();
            filteredData = { ...fullData };
            currentPage = 1;
            renderDictionary();
        }

        function renderDictionary() {
            const list = document.getElementById('dictList');
            list.innerHTML = '';

            const keys = Object.keys(filteredData);
            const totalPages = Math.ceil(keys.length / itemsPerPage) || 1;

            if (currentPage > totalPages) currentPage = totalPages;
            if (currentPage < 1) currentPage = 1;

            const start = (currentPage - 1) * itemsPerPage;
            const end = start + itemsPerPage;
            const pageKeys = keys.slice(start, end);

            if (keys.length === 0) {
                list.innerHTML = '<p style="text-align: center; color:#6b7280;">هیچ وشەیەک نەدۆزرایەوە.</p>';
                document.getElementById('pagination').style.display = 'none';
            } else {
                document.getElementById('pagination').style.display = 'flex';
                for (const word of pageKeys) {
                    const meanings = filteredData[word];
                    let adminActions = isAdmin ? `
                        <div class="card-actions">
                            <button class="edit-btn" onclick="startEditWord('${word}')">✏️ دەستکاری</button>
                            <button class="delete-btn" onclick="deleteWord('${word}')">✖ سڕینەوە</button>
                        </div>` : '';

                    let html = `<div class="dict-card">
                        ${adminActions}
                        <div class="dict-header">
                            <span class="dict-word">${word}</span>
                            <span class="dict-ipa">${meanings.ipa || ''}</span>
                        </div>
                        <div class="dict-translations">
                            <span><strong>کرمانجی:</strong> ${meanings.kurmanji || '-'}</span>
                            <span><strong>ئینگلیزی:</strong> ${meanings.english || '-'}</span>
                        </div>`;

                    if (meanings.definition_sorani) html += `<div class="dict-def">${meanings.definition_sorani}</div>`;
                    if (meanings.example_sorani) html += `<div class="dict-example">"${meanings.example_sorani}"</div>`;

                    html += `<div class="dict-tags">`;
                    if (meanings.pos) html += `<span class="tag pos">${meanings.pos}</span>`;
                    if (meanings.register) html += `<span class="tag register">${meanings.register}</span>`;
                    if (meanings.synonyms && meanings.synonyms.length > 0) {
                        meanings.synonyms.forEach(syn => {
                            html += `<span class="tag">هاوواتا: ${syn}</span>`;
                        });
                    }
                    html += `</div></div>`;
                    list.innerHTML += html;
                }
            }

            document.getElementById('pageInfo').innerText = `${currentPage} / ${totalPages}`;
            document.getElementById('prevBtn').disabled = currentPage === 1;
            document.getElementById('nextBtn').disabled = currentPage === totalPages;
        }

        async function deleteWord(word) {
            if (!confirm(`دڵنیایت لە سڕینەوەی وشەی "${word}"؟`)) return;
            await fetch('/delete_word', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ word: word })
            });
            loadDictionary();
        }

        function startEditWord(word) {
            const data = fullData[word];
            editingWordKey = word;

            document.getElementById('newWordSorani').value = word;
            document.getElementById('newWordKurmanji').value = data.kurmanji || '';
            document.getElementById('newWordEnglish').value = data.english || '';

            document.getElementById('saveWordBtn').innerText = 'نوێکردنەوەی وشە';
            document.getElementById('cancelEditBtn').style.display = 'block';
            document.getElementById('newWordSorani').focus();
        }

        function cancelEditWord() {
            editingWordKey = null;
            document.getElementById('newWordSorani').value = '';
            document.getElementById('newWordKurmanji').value = '';
            document.getElementById('newWordEnglish').value = '';
            document.getElementById('saveWordBtn').innerText = 'زیادکردنی تاکە وشە';
            document.getElementById('cancelEditBtn').style.display = 'none';
        }

        async function submitWord() {
            if (!isAdmin) return;
            const sorani = document.getElementById('newWordSorani').value.trim();
            const kurmanji = document.getElementById('newWordKurmanji').value.trim();
            const english = document.getElementById('newWordEnglish').value.trim();
            if (!sorani) return alert('پێویستە وشەی سۆرانی بنووسیت');

            let url = '/add_word';
            let payload = { sorani, kurmanji, english };

            if (editingWordKey) {
                url = '/edit_word';
                payload.original = editingWordKey;
            }

            await fetch(url, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            cancelEditWord();
            loadDictionary();
            if (isAdmin) loadMissingWords();
        }

        function changePage(direction) {
            currentPage += direction;
            renderDictionary();
            window.scrollTo(0, 0);
        }

        function debounceSearch() {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                performSearch();
            }, 500);
        }

        function performSearch() {
            const query = document.getElementById('searchInput').value.trim().toLowerCase();
            if (!query) {
                filteredData = { ...fullData };
                currentPage = 1;
                renderDictionary();
                return;
            }

            const filtered = {};
            for (const [word, meanings] of Object.entries(fullData)) {
                const kurmanji = (meanings.kurmanji || "").toLowerCase();
                const english = (meanings.english || "").toLowerCase();
                if (word.includes(query) || kurmanji.includes(query) || english.includes(query)) {
                    filtered[word] = meanings;
                }
            }

            filteredData = filtered;
            currentPage = 1;

            if (Object.keys(filteredData).length === 0) {
                document.getElementById('dictList').innerHTML = `
                    <div style="text-align: center; padding: 30px 10px;">
                        <p style="color: red; font-weight: bold; margin-bottom: 15px; font-size:16px;">ئەم وشەیە جارێ زیاد نەکراوە: ${query}</p>
                        <button onclick="requestMissingWord('${query}')" style="background: #f59e0b; padding: 10px 20px; font-size: 14px;">داوای زیادکردنی بکە</button>
                    </div>
                `;
                document.getElementById('pagination').style.display = 'none';
            } else {
                document.getElementById('pagination').style.display = 'flex';
                renderDictionary();
            }
        }

        async function requestMissingWord(word) {
            try {
                await fetch('/log_missing', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ word: word })
                });
                alert('داواکارییەکەت تۆمارکرا. سوپاس!');
            } catch (e) {
                alert('هەڵەیەک ڕوویدا لە تۆمارکردن.');
            }
        }

        // ==================== لیستی وشە نەدۆزراوەکان ====================
        async function loadMissingWords() {
            const response = await fetch('/missing_words');
            const data = await response.json();
            currentMissingWords = data; 

            const section = document.getElementById('missingSection');
            const list = document.getElementById('missingList');

            if (data.length > 0) {
                section.style.display = 'block';
                list.innerHTML = '';
                data.forEach(word => {
                    list.innerHTML += `
                    <div class="missing-item">
                        <span onclick="copyToInput('${word}')">${word}</span>
                        <span class="del-btn" onclick="deleteMissingWord('${word}')">✖</span>
                    </div>`;
                });
            } else {
                section.style.display = 'none';
            }
        }

        async function deleteMissingWord(word) {
            if (!confirm(`دڵنیایت لە سڕینەوەی "${word}" لە لیستەکە؟`)) return;
            await fetch('/delete_missing', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ word: word })
            });
            loadMissingWords();
        }

        function copyToInput(word) {
            document.getElementById('newWordSorani').value = word;
            document.getElementById('newWordSorani').focus();
            alert('وشەکە کۆپی کرا بۆ خانەی زیادکردن.');
        }

        // ==================== هاوردەکردن ====================
        async function importBulkJson() {
            if (!isAdmin) return;
            let jsonText = prompt("تکایە کۆدی JSON کە لە Gemini وەرتگرتووە لێرە دابنێ:");
            if (!jsonText) return;

            jsonText = jsonText.replace(/```json/g, "").replace(/```/g, "").trim();
            if (jsonText.indexOf('[') > 0) jsonText = jsonText.substring(jsonText.indexOf('['));
            if (jsonText.lastIndexOf(']') > 0 && jsonText.lastIndexOf(']') < jsonText.length - 1) {
                jsonText = jsonText.substring(0, jsonText.lastIndexOf(']') + 1);
            }

            try {
                let data = JSON.parse(jsonText);
                if (!Array.isArray(data)) {
                    if (data.sorani) data = [data]; 
                    else throw new Error("JSON دەبێت لیستێک (Array) بێت.");
                }

                const response = await fetch('/add_words_bulk', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ words: data })
                });

                const result = await response.json();
                if (result.status === 'success') {
                    alert(`${result.count} وشە زیادکران!`);
                    loadDictionary();
                    loadMissingWords(); 
                }
            } catch (e) {
                alert("هەڵە لە JSON: " + e.message);
            }
        }

        // ==================== فێرکردن (Knowledge Base) ====================
        async function loadKBAdmin() {
            if (!isAdmin) return;
            const response = await fetch('/knowledge');
            fullKB = await response.json();
            renderKBAdmin();
        }

        function renderKBAdmin() {
            const list = document.getElementById('kbListAdmin');
            list.innerHTML = '';
            for (const [q, a] of Object.entries(fullKB)) {
                list.innerHTML += `
                <div class="kb-card" style="padding:10px; margin-bottom:5px;">
                    <div class="card-actions">
                        <button class="edit-btn" onclick="startEditKB('${q.replace(/'/g, "\\'")}')">✏️ دەستکاری</button>
                    </div>
                    <strong class="kb-question" style="font-size:15px;">${q}</strong>
                    <span style="color:#059669; font-size:13px; line-height:1.4;">${a}</span>
                </div>`;
            }
        }

        function startEditKB(q) {
            editingKBKey = q;
            document.getElementById('newQuestion').value = q;
            document.getElementById('newAnswer').value = fullKB[q];

            document.getElementById('saveKBBtn').innerText = 'نوێکردنەوەی زانیاری';
            document.getElementById('cancelKBBtn').style.display = 'block';
            document.getElementById('newQuestion').focus();
        }

        function cancelEditKB() {
            editingKBKey = null;
            document.getElementById('newQuestion').value = '';
            document.getElementById('newAnswer').value = '';
            document.getElementById('saveKBBtn').innerText = 'پاشەکەوتکردن';
            document.getElementById('cancelKBBtn').style.display = 'none';
        }

        async function submitKB() {
            if (!isAdmin) return;
            const question = document.getElementById('newQuestion').value.trim();
            const answer = document.getElementById('newAnswer').value.trim();
            if (!question || !answer) return alert('پێویستە پرسیار و وەڵام بنووسیت');

            let url = '/add_knowledge';
            let payload = { question, answer };

            if (editingKBKey) {
                url = '/edit_knowledge';
                payload.original = editingKBKey;
            }

            await fetch(url, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            cancelEditKB();
            loadKBAdmin();
        }

        window.onclick = function(event) {
            if (event.target.classList.contains('modal')) {
                closeModal(event.target.id);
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
    <form method="POST" action="/login" style="display:flex; flex-direction:column; gap:10px; padding:20px; border:1px solid #ccc; border-radius:10px; width:90%; max-width:350px;">
        <h2 style="text-align:center;">چوونەژوورەوە بۆ بەڕێوەبەر</h2>
        <input type="text" name="username" placeholder="ناوی بەکارهێنەر" required style="padding:10px;">
        <input type="password" name="password" placeholder="پاسوۆرد" required style="padding:10px;">
        <button type="submit" style="padding:10px; background:#059669; color:white; border:none; border-radius:5px; cursor:pointer;">چوونەژوورەوە</button>
        {% if error %}<p style="color:red; text-align:center;">{{ error }}</p>{% endif %}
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
    return jsonify(load_dictionary())


# ==================== API ی گەڕانی زانیاری بۆ هەمووان ====================
@app.route('/public_knowledge', methods=['GET'])
def get_public_knowledge():
    return jsonify(load_kb())


# ==================== API ی وشە نەدۆزراوەکان ====================
@app.route('/log_missing', methods=['POST'])
def log_missing():
    data = request.json
    word = normalize_kurdish(data.get('word', ''))
    if word:
        missing = load_missing()
        if word not in missing:
            missing.append(word)
            save_missing(missing)
    return jsonify({"status": "ok"})


@app.route('/delete_missing', methods=['POST'])
def delete_missing():
    if not is_admin(): return jsonify({"status": "error"}), 403
    data = request.json
    word = normalize_kurdish(data.get('word', ''))
    if word:
        missing = load_missing()
        if word in missing:
            missing.remove(word)
            save_missing(missing)
        return jsonify({"status": "success"})
    return jsonify({"status": "error"}), 400


@app.route('/missing_words', methods=['GET'])
def get_missing_words():
    if not is_admin(): return jsonify({"error": "دەستپێگەیشتن ڕەتکرایەوە"}), 403
    return jsonify(load_missing())


# ==================== API ی فەرهەنگ (تەنها ئەدمین) ====================
@app.route('/add_word', methods=['POST'])
def add_word():
    if not is_admin(): return jsonify({"status": "error", "message": "دەستپێگەیشتن ڕەتکرایەوە"}), 403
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

        missing = load_missing()
        if sorani in missing:
            missing.remove(sorani)
            save_missing(missing)

        return jsonify({"status": "success"})
    return jsonify({"status": "error"}), 400


@app.route('/edit_word', methods=['POST'])
def edit_word():
    if not is_admin(): return jsonify({"status": "error"}), 403
    data = request.json
    original = normalize_kurdish(data.get('original', ''))
    sorani = normalize_kurdish(data.get('sorani', ''))
    kurmanji = data.get('kurmanji', '')
    english = data.get('english', '')

    dictionary = load_dictionary()
    if original in dictionary:
        old_data = dictionary[original]
        new_data = {
            "sorani": sorani,
            "kurmanji": kurmanji,
            "english": english,
            "ipa": old_data.get('ipa', ''),
            "pos": old_data.get('pos', ''),
            "definition_sorani": old_data.get('definition_sorani', ''),
            "example_sorani": old_data.get('example_sorani', ''),
            "synonyms": old_data.get('synonyms', []),
            "register": old_data.get('register', '')
        }

        if original != sorani:
            del dictionary[original]

        dictionary[sorani] = new_data
        dictionary = sort_dictionary(dictionary)
        save_dictionary(dictionary)
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "وشەکە نەدۆزرایەوە"}), 404


@app.route('/add_words_bulk', methods=['POST'])
def add_words_bulk():
    if not is_admin(): return jsonify({"status": "error"}), 403
    data = request.json
    words_list = data.get('words', [])
    if not words_list:
        return jsonify({"status": "error"}), 400

    dictionary = load_dictionary()
    missing = load_missing()
    added_count = 0
    for item in words_list:
        sorani = normalize_kurdish(item.get('sorani', ''))
        if sorani:
            dictionary[sorani] = {
                "sorani": sorani,
                "kurmanji": item.get('kurmanji', ''),
                "english": item.get('english', ''),
                "ipa": item.get('ipa', ''),
                "pos": item.get('pos', ''),
                "definition_sorani": item.get('definition_sorani', ''),
                "example_sorani": item.get('example_sorani', ''),
                "synonyms": item.get('synonyms', []),
                "register": item.get('register', '')
            }
            added_count += 1
            if sorani in missing:
                missing.remove(sorani)

    dictionary = sort_dictionary(dictionary)
    save_dictionary(dictionary)
    save_missing(missing)
    return jsonify({"status": "success", "count": added_count})


@app.route('/delete_word', methods=['POST'])
def delete_word():
    if not is_admin(): return jsonify({"status": "error"}), 403
    data = request.json
    word = normalize_kurdish(data.get('word', ''))
    if word:
        dictionary = load_dictionary()
        if word in dictionary:
            del dictionary[word]
            save_dictionary(dictionary)
        return jsonify({"status": "success"})
    return jsonify({"status": "error"}), 400


# ==================== API ی زانیاری (تەنها ئەدمین) ====================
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


@app.route('/edit_knowledge', methods=['POST'])
def edit_knowledge():
    if not is_admin(): return jsonify({"status": "error"}), 403
    data = request.json
    original_q = normalize_kurdish(data.get('original', ''))
    new_q = normalize_kurdish(data.get('question', ''))
    new_a = data.get('answer', '')

    kb = load_kb()
    if original_q in kb:
        if original_q != new_q:
            del kb[original_q]
        kb[new_q] = new_a
        save_kb(kb)
        return jsonify({"status": "success"})
    return jsonify({"status": "error"}), 404


@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message', '')
    if not message: return jsonify({"reply": "تکایە نامەیەک بنووسە."})
    if not GEMINI_API_KEY: return jsonify({"reply": "ببورە، GEMINI_API_KEY لە Render دانەنراوە."})

    message = normalize_kurdish(message)

    dictionary = load_dictionary()
    dict_reply = None
    for word, meanings in dictionary.items():
        if word in message:
            dict_reply = f"فەرهەنگ: {word}\nکرمانجی: {meanings.get('kurmanji', '-')}\nئینگلیزی: {meanings.get('english', '-')}"
            if meanings.get('ipa'): dict_reply += f"\nIPA: {meanings['ipa']}"
            if meanings.get('pos'): dict_reply += f"\nپۆل: {meanings['pos']}"
            if meanings.get('definition_sorani'): dict_reply += f"\nپێناسە: {meanings['definition_sorani']}"
            if meanings.get('example_sorani'): dict_reply += f"\nنموونە: {meanings['example_sorani']}"
            if meanings.get('synonyms'): dict_reply += f"\nهاوواتا: {', '.join(meanings['synonyms'])}"
            if meanings.get('register'): dict_reply += f"\nشێواز: {meanings['register']}"
            break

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