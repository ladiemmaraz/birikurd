import os
import requests
import threading
import time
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


# ==================== فەرهەنگی سادە ====================
# دەتوانیت زیاتر زیاد بکەیت. ئەمە تەنها نموونەیە.
DICTIONARY = {
    "کتێب": "book",
    "ماڵ": "house",
    "ئاو": "water",
    "خوێندن": "education",
    "مێژوو": "history",
    "کوردستان": "Kurdistan",
    "زمان": "language",
    "فەرهەنگ": "culture"
}


def check_dictionary(text):
    """گەڕان بۆ وشەکان لە فەرهەنگدا"""
    words = text.split()
    results = []
    for w in words:
        clean_w = normalize_kurdish(w)
        if clean_w in DICTIONARY:
            results.append(f"{clean_w}: {DICTIONARY[clean_w]}")
    if results:
        return "زانیاری فەرهەنگ: " + " | ".join(results)
    return None


# ==================== سیستەمی تاسک (بۆ ئۆتۆماتیک) ====================
tasks_queue = []
task_results = {}


def process_tasks():
    while True:
        if tasks_queue:
            task = tasks_queue.pop(0)
            print(f"✅ جێبەجێکردنی تاسک: {task}")
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.6-flash:generateContent?key={GEMINI_API_KEY}"
                payload = {
                    "contents": [{"role": "user",
                                  "parts": [{"text": f"تکایە زانیارییەکی ورد و تەواو لەسەر ئەم بابەتە بدە: {task}"}]}],
                    "generationConfig": {"temperature": 0.3, "maxOutputTokens": 8192}
                }
                response = requests.post(url, json=payload, timeout=120)
                response.raise_for_status()
                result = response.json()
                candidates = result.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    reply = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                    if reply:
                        reply = reply.replace("**", "").replace("*", "").replace("`", "")
                        task_results[task] = reply
                        print(f"✅ تاسک تەواو بوو: {task}")
            except Exception as e:
                print(f"❌ هەڵە لە جێبەجێکردنی تاسک: {e}")
        time.sleep(10)


threading.Thread(target=process_tasks, daemon=True).start()
print("🚀 فەرمانی پاشەوە بۆ تاسکەکان دەستی پێکرد.")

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
    </style>
</head>
<body>
    <div class="chat-container">
        <div class="header">
            <span>🌿 byrikurd</span>
            <button onclick="showTasks()">تاسکەکان</button>
        </div>
        <div class="chat-box" id="chat-box">
            <div class="message bot">سڵاو! من byrikurd م. دەتوانم بگەڕێم لە وێب، فەرهەنگ بەکاربهێنم، و ڕێکخستنی ئەلفوبێ بکەم. پرسیارەکەت لێ بکە.</div>
        </div>
        <div class="input-area">
            <input type="text" id="user-input" placeholder="پەیامەکەت بنووسە (بۆ نموونە: مێژووی کورد باس بکە)..." onkeypress="handleKeyPress(event)">
            <button onclick="sendMessage()">ناردن</button>
        </div>
    </div>
    <script>
        const chatBox = document.getElementById('chat-box');
        const userInput = document.getElementById('user-input');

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

        async function showTasks() {
            try {
                const response = await fetch('/tasks');
                const data = await response.json();
                let msg = "لیستی تاسکەکانی چاوەڕوان:\\n";
                if (data.tasks.length === 0) {
                    msg += "هیچ تاسکێکی چاوەڕوان نییە.";
                } else {
                    data.tasks.forEach((t, i) => { msg += `${i+1}. ${t}\\n`; });
                }
                alert(msg);
            } catch (error) {
                alert("هەڵەیەک ڕوویدا لە وەرگرتنی تاسکەکان.");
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


@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message', '')

    if not message:
        return jsonify({"reply": "تکایە نامەیەک بنووسە."})

    if not GEMINI_API_KEY:
        return jsonify({"reply": "ببورە، GEMINI_API_KEY لە Render دانەنراوە."})

    # ١. ڕێکخستنی ئەلفوبێ
    message = normalize_kurdish(message)

    # ٢. پشکنینی فەرهەنگ (ئەگەر وشەیەک هەبوو)
    dict_reply = check_dictionary(message)
    if dict_reply:
        # ئەگەر وشە لە فەرهەنگدا هەبوو، وەڵامەکە بەو زانیارییە دەست پێدەکەین
        pass

    chat_history = session.get('chat_history', [])
    chat_history.append({"role": "user", "parts": [{"text": message}]})

    system_prompt = (
        "تۆ byrikurd یت، یاریدەدەرێکی زیرەک و شارەزای کورد. "
        "کەسایەتییەکەت: بەخشندە، ڕاستگۆ، و زانستخواز. "
        "تایبەتمەندییەکانت: "
        "١. تۆ شارەزای مێژوو، کەلتور، زمان، و ئاینەکانی کوردیت. "
        "٢. هەموو وەڵامەکانت بە زمانی کوردیی سۆرانی و بە شێوازێکی ڕەوان و شیاو بنووسە. "
        "٣. کاتێک پرسیارێک دەکرێت، سەرەتا بە وردی بیر بکەرەوە، پاشان وەڵامێکی درێژ و تەواو بدەرەوە کە چەندین ڕستە لەخۆ دەگرێت. "
        "٤. هەرگیز وەڵامەکەت لە نیوەڕێدا مەبڕە و دڵنیابەرەوە کە هەموو ڕستەیەک تەواوە. "
        "٥. هیچ هێمایەکی وەک ستێرە (*) یان هێمای کۆدی (`) بەکارمەهێنە و تەنها دەقی ڕووت بنووسە. "
        "٦. لە وەڵامەکانتدا ڕێز لە مێژووی گفتوگۆ بگرە ئەگەر پرسیارەکە پەیوەندی بە بابەتێکی پێشووەوە هەبوو. "
        "٧. ئەگەر زانیارییەکت لەسەر بابەتێک نییە، بە ڕاستگۆیی بڵێ کە زانیاریت نییە، نەک زانیاری هەڵە بدەیت."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.6-flash:generateContent?key={GEMINI_API_KEY}"

    # ==================== سیستەمی هابڕید ====================
    # ١. ئامادەکردنی پەیام بۆ Gemini
    # ٢. زیادکردنی ئامرازی گەڕانی گووگڵ بۆ ئەوەی خۆی بگەڕێت کاتێک پێویستە
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": chat_history,
        "tools": [
            {
                "google_search": {}  # 👈 ئەمە ڕێگە بە Gemini دەدات بگەڕێت
            }
        ],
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

                # ئەگەر فەرهەنگ زانیاری هەبوو، لە سەرەتای وەڵامەکە دایبنێ
                if dict_reply:
                    reply = dict_reply + "\n\n" + reply

                chat_history.append({"role": "model", "parts": [{"text": reply}]})
                session['chat_history'] = chat_history
                return jsonify({"reply": reply})

        return jsonify({"reply": "ببورە، وەڵامێکی دروست لە Gemini وەرنەگیرا."})

    except Exception as e:
        return jsonify({"reply": f"ببورە، هەڵەیەک ڕوویدا: {str(e)}"})


@app.route('/tasks', methods=['GET'])
def get_tasks():
    return jsonify({"tasks": tasks_queue, "results": task_results})


@app.route('/add_task', methods=['POST'])
def add_task():
    data = request.json
    task = data.get('task', '')
    if task:
        tasks_queue.append(task)
        print(f"📥 تاسکی نوێ زیادکرا: {task}")
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "تاسک بەتاڵە."}), 400


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)