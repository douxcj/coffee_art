import os
import base64
import anthropic
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10MB limit

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def score_latte_art(image_bytes: bytes, media_type: str) -> dict:
    image_data = base64.standard_b64encode(image_bytes).decode("utf-8")

    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=1024,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_data,
                        },
                    },
                    {
                        "type": "text",
                        "text": (
                            "You are an expert barista and latte art judge. "
                            "Analyze this coffee latte art (拉花) photo and provide:\n\n"
                            "1. A score from 0 to 100\n"
                            "2. A short title for the art pattern (e.g. 'Rosettta', 'Heart', 'Tulip')\n"
                            "3. Feedback on: symmetry, contrast, complexity, and execution\n"
                            "4. One encouraging tip to improve\n\n"
                            "Respond in this exact JSON format (no markdown, raw JSON only):\n"
                            '{"score": <number>, "pattern": "<name>", '
                            '"feedback": {"symmetry": "<text>", "contrast": "<text>", '
                            '"complexity": "<text>", "execution": "<text>"}, '
                            '"tip": "<text>", "summary": "<1-2 sentence overall impression>"}'
                        ),
                    },
                ],
            }
        ],
    )

    import json
    result = json.loads(message.content[0].text)
    return result


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/score", methods=["POST"])
def score():
    if "photo" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["photo"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": "File type not allowed. Use PNG, JPG, JPEG, WEBP, or GIF"}), 400

    ext = file.filename.rsplit(".", 1)[1].lower()
    media_type_map = {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp",
        "gif": "image/gif",
    }
    media_type = media_type_map[ext]

    image_bytes = file.read()

    try:
        result = score_latte_art(image_bytes, media_type)
        # Echo the image back as base64 for display
        result["image"] = f"data:{media_type};base64,{base64.standard_b64encode(image_bytes).decode()}"
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": f"Scoring failed: {str(e)}"}), 500


if __name__ == "__main__":
    app.run(debug=True)
