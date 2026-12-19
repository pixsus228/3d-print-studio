import os, shutil, time
import httpx
from gradio_client import Client, handle_file

TEMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "temp_models")
os.makedirs(TEMP_DIR, exist_ok=True)

def generate_3d_from_image(image_path: str, job_id: str) -> str:
    colab_url = os.getenv("COLAB_3D_URL", "").strip().rstrip("/")
    if colab_url:
        print(f"[colab3d] Відправляю фото в чергу Colab L4: {colab_url}")
        local_raw = os.path.join(TEMP_DIR, f"{job_id}_raw.glb")
        with httpx.Client(timeout=60.0) as client:
            with open(image_path, "rb") as f:
                r = client.post(f"{colab_url}/start", files={"file": (os.path.basename(image_path), f, "image/png")})
                r.raise_for_status()
            remote_id = r.json()["job_id"]
            print(f"[colab3d] Задача {remote_id} запущена на GPU...")

            for attempt in range(150):  # до 10 хв очікування
                time.sleep(4)
                st = client.get(f"{colab_url}/status/{remote_id}")
                st.raise_for_status()
                data = st.json()
                if data["status"] == "done":
                    print(f"[colab3d] Готово за ~{(attempt + 1) * 4} с! Завантажую GLB...")
                    res = client.get(f"{colab_url}/result/{remote_id}", timeout=120.0)
                    res.raise_for_status()
                    with open(local_raw, "wb") as out:
                        out.write(res.content)
                    return local_raw
                if data["status"] == "error":
                    raise RuntimeError(f"Colab GPU помилка: {data.get('error')}")
                if (attempt + 1) % 3 == 0:
                    print(f"[colab3d] Генерація триває... {(attempt + 1) * 4} с")
        raise RuntimeError("Colab L4 не завершив генерацію за 10 хвилин.")

    hf_token = os.getenv("HF_TOKEN")
    print("[hf3d] Підключаюсь до ZeroGPU простору: tencent/Hunyuan3D-2")
    client = Client("tencent/Hunyuan3D-2", token=hf_token)
    result = client.predict(
        caption=None, image=handle_file(image_path), steps=50,
        guidance_scale=6.5, seed=42, octree_resolution=384,
        check_box_rembg=True, api_name="/shape_generation",
    )
    first = result[0] if isinstance(result, (list, tuple)) else result
    raw_model_path = first.get("value") if isinstance(first, dict) else first
    if not isinstance(raw_model_path, str):
        raise RuntimeError(f"Hunyuan3D-2 не повернув файл моделі (отримав: {type(first).__name__}).")
    ext = os.path.splitext(raw_model_path)[1] or ".glb"
    local_raw = os.path.join(TEMP_DIR, f"{job_id}_raw{ext}")
    shutil.copy2(raw_model_path, local_raw)
    return local_raw