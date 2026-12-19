import os
import json
from io import BytesIO
from PIL import Image
from google import genai
from google.genai import types


def analyze_photo_with_gemini(image_bytes: bytes) -> dict:
    """Перевіряю фото через Gemini: визначаю тип об'єкта та придатність до 3D-друку."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {
            "category": "organic",
            "ready_for_3d": True,
            "object_name": "Модель",
            "tip": "GEMINI_API_KEY не задано — використав стандартний режим.",
        }

    client = genai.Client(api_key=api_key)
    img = Image.open(BytesIO(image_bytes)).convert("RGB")

    prompt = (
        "Проаналізуй фото для перетворення в 3D-модель для FDM 3D-друку. "
        "Відповідай СТРОГО валідним JSON без markdown-обгорток з ключами: "
        "object_name (коротка назва українською), "
        "category ('organic' для фігурок/декору або 'cad' для точних технічних деталей/кріплень), "
        "ready_for_3d (true/false), "
        "tip (коротка порада українською, 1 речення)."
    )

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[prompt, img],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        data = json.loads(response.text)
        if isinstance(data, list) and data:
            data = data[0]
        print(f"[gemini] Проаналізував фото: {data.get('object_name')} ({data.get('category')})")
        return data
    except Exception as e:
        print(f"[gemini] Не вдалося проаналізувати фото ({e}), переходжу до генерації.")
        return {
            "category": "organic",
            "ready_for_3d": True,
            "object_name": "Об'єкт з фото",
            "tip": "Автоаналіз тимчасово недоступний, але 3D-генерацію можна запускати.",
        }

