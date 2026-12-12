import os
from flask import Flask, request, jsonify, render_template_string
from openai import OpenAI

app = Flask(__name__)

HF_TOKEN = os.environ.get("HF_TOKEN", "")

hf_client = OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=HF_TOKEN,
)

# لیستی مۆدێلەکان بۆ تاقیکردنەوە (زنجیرەی یەدەگ)
# ئەم مۆدێلانە لەسەر بنەمای ئەو لیستەیە هەڵبژێردراون کە لە پرۆژەکانی تردا تاقیکراونەتەوە
MODEL_CHAIN = [
    "meta-llama/Llama-3.3-70B-Instruct:sambanova",
    "meta-llama/Llama-3.3-70B-Instruct:together",
    "meta-llama/Llama-3.3-70B-Instruct",       # ڕووتەری خۆکار
    "Qwen/Qwen2.5-72B-Instruct",
    "Qwen/Qwen3-235B-A22B",
    "google/gemma-3-27b-it",
    "meta-llama/Llama-3.1-70B-Instruct",
    "Qwen/Qwen3-32B",
    "deepseek-ai/DeepSeek-V3-0324",
    "meta-llama/Llama-3.1-8B-Instruct:cerebras",
    "Qwen/Qwen3-8B",
    "Qwen/Qwen2.5-7B-Instruct",
]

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
        .header { background: var(--primary); color: white; padding: 15px; text-align: center; font-size: 20px; font-weight: bold; }
        .chat-box { flex: 1; padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
        .message { padding: 12px 16px; border-radius: 12px; max-width: 80%; line-height: 1.5; }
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
        <div class="header">🌿 byrikurd</div>
        <div class="chat-box" id="chat-box">
            <div class="message bot">سڵاو! من byrikurd م. پرسیارەکەت لێ بکە.</div>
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
                addMessage('ببورە، کێشەیەک لە پەیوەندیدا ڕوویدا.', 'bot');
            }
        }

        function handleKeyPress(e) {
            if (e.key === 'Enter') sendMessage();
        }
    </script>
</body>
</html>
"""

@app.route('/')
def home():
    return render_template_string(HTML_PAGE)

@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message', '')

    if not message:
        return jsonify({"reply": "تکایە نامەیەک بنووسە."})

    system_prompt = "تۆ یاریدەدەرێکی زیرەکی کوردیت بە ناوی byrikurd. بە زمانی کوردیی سۆرانی و بە ڕەوانبێژی وەڵام بدەرەوە."

    last_error = "هیچ مۆدێلێک کار نەکرد."

    # بەسەر هەموو مۆدێلەکاندا دەگەڕێین تا یەکێک کار دەکات
    for model_name in MODEL_CHAIN:
        try:
            response = hf_client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": message}
                ],
                max_tokens=800,
                temperature=0.7,
                timeout=30.0  # سنووری کاتی بۆ هەر مۆدێلێک
            )
            reply = response.choices[0].message.content
            if reply:  # ئەگەر وەڵامێکی بەتاڵ نەبوو
                # زانیاری بۆ دیبەگکردن (دەتوانرێت لاببرێت)
                print(f"✅ سەرکەوتوو بوو لەگەڵ: {model_name}")
                return jsonify({"reply": reply})
        except Exception as e:
            # ئەم مۆدێلە کار نەکرد، دەچینە سەر مۆدێلی دواتر
            print(f"❌ {model_name} شکستی هێنا: {str(e)[:100]}")
            last_error = str(e)
            continue

    # ئەگەر هەموو مۆدێلەکان شکستیان هێنا
    return jsonify({"reply": f"ببورە، هیچ مۆدێلێک کار نەکرد. دوایین هەڵە: {last_error}"})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)