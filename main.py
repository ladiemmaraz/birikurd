import os
import requests
import threading
import time
from flask import Flask, request, jsonify, render_template_string, session

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "a-very-secret-key-byrikurd")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

# ==================== سیستەمی تاسک ====================
tasks_queue = []
task_results = {}


def process_tasks():
    """فەرمانێکی پاشەوە کە تاسکەکان جێبەجێ دەکات"""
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
                    else:
                        print(f"❌ وەڵامی بەتاڵ بۆ تاسک: {task}")
                else:
                    print(f"❌ هیچ وەڵامێک نەدۆزرایەوە بۆ تاسک: {task}")
            except Exception as e:
                print(f"❌ هەڵە لە جێبەجێکردنی تاسک: {e}")

        time.sleep(10)


# دەستپێکردنی فەرمانی پاشەوە
threading.Thread(target=process_tasks, daemon=True).start()
print("🚀 فەرمانی پاشەوە بۆ تاسکەکان دەستی پێکرد.")

# ==================== ڕووکار ====================
# ... (هەمان HTML_PAGE کە پێشتر هەبوو)
HTML_PAGE = """
<!DOCTYPE html>
<html lang="ckb" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>byrikurd | یاریدەدەری کوردی</title>
    <style>
        :root { --primary: #10b981; --bg: #f3f4f6; --text: #1f2937; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: var(--bg); color: var(--text); margin: 0; display: flex; justify-content: center; height: 100vh; }
        .chat-container { width: 100%; max-width: 600px; background: white; display: flex; flex-direction: column; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
        .header { background: var(--primary); color: white; padding: 15px; text-align: center; font-size: 20px; font-weight: bold; display: flex; justify-content: space-between; align-items: center; }
        .header button { background: rgba(255,255,255,0.2); border: none; color: white; padding: 5px 10px; border-radius: 5px; cursor: pointer; font-family: inherit; }
        .chat-box { flex: 1; padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
        .message { padding: 12px 16px; border-radius: 12px; max-width: 80%; line-height: 1.6; white-space: pre-wrap; }
        .user { background: #e5e7eb; align-self: flex-end; border-bottom-right-radius: 4px; }
        .bot { background: #d1fae5; align-self: flex-start; border-bottom-left-radius: 4px; }
        .input-area { display: flex; padding: 15px; border-top: 1px solid #e5e7eb; gap: 10px; }
        input { flex: 1; padding: 12px; border: 1px solid #d1d5db; border-radius: 8px; outline: none; font-family: inherit; }
        button { background: var(--primary); color: white; border: none; padding: 12px 20px; border-radius: 8px; cursor: pointer; font-family: inherit; font-weight: bold; }
        button:hover { background: #059669; }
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
            <div class="message bot">سڵاو! من byrikurd م. پرسیارەکەت لێ بکە، یان تاسکێک زیاد بکە بۆ ئەوەی لە پاشەوە جێبەجێی بکەم.</div>
        </div>
        <div class="input-area">
            <input type="text" id="user-input" placeholder="پەیامەکەت بنووسە..." onkeypress="handleKeyPress(event)">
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

                let resultsMsg = "\\n\\nئەنجامە تەواوەکان:\\n";
                if (Object.keys(data.results).length === 0) {
                    resultsMsg += "هیچ ئەنجامێک نییە.";
                } else {
                    for (const [task, result] of Object.entries(data.results)) {
                        resultsMsg += `\\n--- ${task} ---\\n${result}\\n`;
                    }
                }

                alert(msg + resultsMsg);

                const newTask = prompt("تاسکێکی نوێ بنووسە (یان پەش بکە بۆ داخستن):");
                if (newTask && newTask.trim()) {
                    await fetch('/add_task', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({task: newTask})
                    });
                    alert("تاسکەکە زیادکرا!");
                }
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

    chat_history = session.get('chat_history', [])
    chat_history.append({"role": "user", "parts": [{"text": message}]})

    system_prompt = (
        "تۆ یاریدەدەرێکی زیرەکی کوردیت بە ناوی byrikurd. "
        "بە زمانی کوردیی سۆرانی وەڵام بدەرەوە. "
        "وەڵامەکانت دەبێت درێژ، تەواو و وردەکاری تێدا بێت. "
        "هەرگیز وەڵامەکەت لە نیوەڕێدا مەبڕە. "
        "هیچ هێمایەکی وەک ستێرە (*) یان هێمای کۆدی (`) بەکارمەهێنە و تەنها دەقی ڕووت بنووسە. "
        "لە وەڵامەکانتدا ڕێز لە مێژووی گفتوگۆ بگرە."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.6-flash:generateContent?key={GEMINI_API_KEY}"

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
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "تاسک بەتاڵە."}), 400


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)