import os
import requests
import json
import re
from flask import Flask, request, jsonify, render_template_string, session

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "a-very-secret-key-byrikurd")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")


# ==================== ڕێکخستنی ئەلفوبێ ====================
def normalize_kurdish(text):
    """ڕێکخستنی پیتە عەرەبییەکان بۆ کوردیی سۆرانی"""
    if not text:
        return text
    text = text.replace("ي", "ی").replace("ك", "ک").replace("ة", "ە")
    text = re.sub(r"\s+", " ", text).strip()
    return text


# ==================== سیستەمی فەرهەنگ ====================
DICT_FILE = "dictionary.json"


def load_dictionary():
    """خوێندنەوەی فەرهەنگ لە فایلی JSON"""
    if os.path.exists(DICT_FILE):
        with open(DICT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_dictionary(dictionary):
    """پاشەکەوتکردنی فەرهەنگ لە فایلی JSON"""
    with open(DICT_FILE, "w", encoding="utf-8") as f:
        json.dump(dictionary, f, ensure_ascii=False, indent=4)


def sort_dictionary(dictionary):
    """ڕێکخستنی فەرهەنگ بەپێی ئەلفوبێی کوردی"""
    # ئەلفوبێی کوردیی سۆرانی بە ڕیزبەندی
    kurdish_alphabet = "ئابپتجچحخدرڕزژسشعغفقڤکگلڵمنوهەی"

    # دروستکردنی فەرهەنگێکی نوێ بەپێی ڕیزبەندی ئەلفوبێ
    sorted_dict = {}
    for char in kurdish_alphabet:
        for key in sorted(dictionary.keys()):
            if key.startswith(char) and key not in sorted_dict:
                sorted_dict[key] = dictionary[key]

    # زیادکردنی ئەو وشانەی کە بە پیتی تر دەست پێدەکەن (وەک ژمارە)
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
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>byrikurd | یاریدەدەری کوردی</title>
    <style>
        :root { --primary: #059669; --bg: #f9fafb; --text: #1f2937; --card-bg: #ffffff; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: var(--bg); color: var(--text); margin: 0; display: flex; justify-content: center; height: 100vh; }
        .chat-container { width: 100%; max-width: 600px; background: var(--card-bg); display: flex; flex-direction: column; box-shadow: 0 4px 12px rgba(0,0,0,0.15); border-radius: 12px; overflow: hidden; margin: 20px; }
        .header { background: var(--primary); color: white; padding: 20px; text-align: center; font-size: 22px; font-weight: bold; display: flex; justify-content: space-between; align-items: center; }
        .header button { background: rgba(255,255,255,0.2); border: none; color: white; padding: 8px 15px; border-radius: 8px; cursor: pointer; font-family: inherit; font-size: 14px; }
        .chat-box { flex: 1; padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; }
        .message { padding: 15px 20px; border-radius: 18px; max-width: 80%; line-height: 1.6; white-space: pre-wrap; font-size: 15px; }
        .user { background: #dbeafe; align-self: flex-end; border-bottom-right-radius: 4px; }
        .bot { background: #f3f4f6; align-self: flex-start; border-bottom-left-radius: 4px; }
        .input-area { display: flex; padding: 20px; border-top: 1px solid #e5e7eb; gap: 10px; background: var(--card-bg); }
        input { flex: 1; padding: 14px; border: 1px solid #d1d5db; border-radius: 10px; outline: none; font-family: inherit; font-size: 15px; }
        button { background: var(--primary); color: white; border: none; padding: 14px 24px; border-radius: 10px; cursor: pointer; font-family: inherit; font-weight: bold; font-size: 15px; }
        button:hover { background: #047857; }
        .loading { font-style: italic; color: #6b7280; font-size: 14px; }

        /* ڕووکاری فەرهەنگ */
        .modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); justify-content: center; align-items: center; z-index: 1000; }
        .modal-content { background: white; padding: 20px; border-radius: 12px; width: 90%; max-width: 500px; max-height: 80vh; overflow-y: auto; }
        .modal-content h2 { margin-top: 0; color: var(--primary); }
        .dict-list { display: flex; flex-direction: column; gap: 10px; }
        .dict-item { display: flex; justify-content: space-between; padding: 10px; border-bottom: 1px solid #e5e7eb; }
        .dict-item span { font-weight: bold; }
        .dict-input-area { display: flex; gap: 10px; margin-top: 20px; padding-top: 20px; border-top: 2px solid #e5e7eb; }
        .dict-input-area input { flex: 1; }
    </style>
</head>
<body>
    <div class="chat-container">
        <div class="header">
            <span>🌿 byrikurd</span>
            <div>
                <button onclick="showDictionary()">فەرهەنگ</button>
            </div>
        </div>
        <div class="chat-box" id="chat-box">
            <div class="message bot">سڵاو! من byrikurd م. دەتوانم بگەڕێم لە وێب، فەرهەنگ بەکاربهێنم، و ڕێکخستنی ئەلفوبێ بکەم. پرسیارەکەت لێ بکە.</div>
        </div>
        <div class="input-area">
            <input type="text" id="user-input" placeholder="پەیامەکەت بنووسە..." onkeypress="handleKeyPress(event)">
            <button onclick="sendMessage()">ناردن</button>
        </div>
    </div>

    <!-- پەنجەرەی فەرهەنگ -->
    <div id="dictModal" class="modal">
        <div class="modal-content">
            <h2>📖 فەرهەنگی کوردی</h2>
            <div id="dictList" class="dict-list">
                <!-- لیستەکە لێرە دەردەکەوێت -->
            </div>
            <div class="dict-input-area">
                <input type="text" id="newWord" placeholder="وشەی کوردی..." style="flex: 1;">
                <input type="text" id="newMeaning" placeholder="مانا..." style="flex: 1;">
                <button onclick="addWord()">زیادکردن</button>
            </div>
            <button onclick="closeModal()" style="margin-top: 15px; background: #6b7280; width: 100%;">داخستن</button>
        </div>
    </div>

    <script>
        const chatBox = document.getElementById('chat-box');
        const userInput = document.getElementById('user-input');
        const dictModal = document.getElementById('dictModal');
        const dictList = document.getElementById('dictList');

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
                addMessage('سێرڤەرەکە هێشتا هەڵدەستێتەوە. تکایە ٣٠ چرکە چاوەڕوان بە و دووبارە هەوڵ بدەرەوە.', 'bot');
            }
        }

        function handleKeyPress(e) {
            if (e.key === 'Enter') sendMessage();
        }

        // ==================== فەرهەنگ ====================
        async function showDictionary() {
            dictModal.style.display = 'flex';
            await loadDictionary();
        }

        async function loadDictionary() {
            try {
                const response = await fetch('/dictionary');
                const data = await response.json();
                dictList.innerHTML = '';

                if (Object.keys(data).length === 0) {
                    dictList.innerHTML = '<p style="text-align: center; color: #6b7280;">فەرهەنگ بەتاڵە. وشەی نوێ زیاد بکە.</p>';
                } else {
                    for (const [word, meaning] of Object.entries(data)) {
                        const div = document.createElement('div');
                        div.className = 'dict-item';
                        div.innerHTML = `<span>${word}</span> <span style="color: #059669;">${meaning}</span>`;
                        dictList.appendChild(div);
                    }
                }
            } catch (error) {
                dictList.innerHTML = '<p style="color: red;">هەڵەیەک ڕوویدا لە بارکردنی فەرهەنگ.</p>';
            }
        }

        async function addWord() {
            const word = document.getElementById('newWord').value.trim();
            const meaning = document.getElementById('newMeaning').value.trim();

            if (!word || !meaning) {
                alert('تکایە وشە و ماناکەی بنووسە.');
                return;
            }

            try {
                const response = await fetch('/add_word', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ word: word, meaning: meaning })
                });
                const data = await response.json();

                if (data.status === 'success') {
                    alert('وشەکە زیادکرا!');
                    document.getElementById('newWord').value = '';
                    document.getElementById('newMeaning').value = '';
                    await loadDictionary(); // دووبارە بارکردنەوەی لیستەکە
                } else {
                    alert('هەڵەیەک ڕوویدا: ' + data.message);
                }
            } catch (error) {
                alert('هەڵەیەک ڕوویدا لە پەیوەندیدا.');
            }
        }

        function closeModal() {
            dictModal.style.display = 'none';
        }

        // داخستنی پەنجەرە کاتێک کلیک لە دەرەوە دەکرێت
        window.onclick = function(event) {
            if (event.target == dictModal) {
                closeModal();
            }
        }
    </script>
</body>
</html>
"""


@app.route('/')
def home():
    session.pop('chat_history', None)
    return render_template_string(HTML_PAGE)


@app.route('/dictionary', methods=['GET'])
def get_dictionary():
    dictionary = load_dictionary()
    return jsonify(dictionary)


@app.route('/add_word', methods=['POST'])
def add_word():
    data = request.json
    word = normalize_kurdish(data.get('word', ''))
    meaning = data.get('meaning', '')

    if not word or not meaning:
        return jsonify({"status": "error", "message": "وشە و مانا پێویستن."}), 400

    dictionary = load_dictionary()
    dictionary[word] = meaning
    dictionary = sort_dictionary(dictionary)  # ڕێکخستنەوە
    save_dictionary(dictionary)

    return jsonify({"status": "success"})


@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message', '')

    if not message:
        return jsonify({"reply": "تکایە نامەیەک بنووسە."})

    if not GEMINI_API_KEY:
        return jsonify({"reply": "ببورە، GEMINI_API_KEY لە Render دانەنراوە."})

    # ڕێکخستنی ئەلفوبێ
    message = normalize_kurdish(message)

    # پشکنینی فەرهەنگ
    dictionary = load_dictionary()
    dict_reply = None
    for word, meaning in dictionary.items():
        if word in message:
            if dict_reply is None:
                dict_reply = f"زانیاری فەرهەنگ: {word} = {meaning}"
            else:
                dict_reply += f" | {word} = {meaning}"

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