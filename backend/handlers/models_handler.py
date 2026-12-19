import os
import uuid
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse

from backend.services.gemini_service import analyze_photo_with_gemini
from backend.services.hf_3d_service import generate_3d_from_image
from backend.utils.mesh_processor import process_and_export_mesh, OUTPUT_DIR

router = APIRouter(prefix="/api", tags=["3D Studio"])


@router.get("/health")
def health_check():
    """Перевіряю, що сервер живий і бачить ключі у .env."""
    return {
        "status": "ok",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
        "hf_configured": bool(os.getenv("HF_TOKEN")),
        "drive_folder": os.getenv("GOOGLE_DRIVE_FOLDER_NAME", "3D_Print_Studio_Ready"),
    }


@router.post("/analyze-photo")
async def analyze_photo(file: UploadFile = File(...)):
    """Приймаю фото та повертаю оцінку від Gemini."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Отримав порожній файл.")
    return analyze_photo_with_gemini(content)


@router.post("/generate-3d")
async def generate_3d(
    file: UploadFile = File(...),
    target_height_mm: float = Form(100.0),
):
    """Головний 1-клік маршрут: Фото -> ZeroGPU -> Ремонт сітки -> STL + GLB."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Отримав порожній файл.")

    job_id = uuid.uuid4().hex[:10]
    ext = os.path.splitext(file.filename or "photo.jpg")[1] or ".jpg"
    input_path = os.path.join(OUTPUT_DIR, f"{job_id}_input{ext}")

    with open(input_path, "wb") as f:
        f.write(content)

    try:
        analysis = analyze_photo_with_gemini(content)
        raw_mesh_path = generate_3d_from_image(input_path, job_id)
        mesh_info = process_and_export_mesh(raw_mesh_path, target_height_mm, job_id)
        return {
            "job_id": job_id,
            "analysis": analysis,
            "mesh": mesh_info,
            "download_stl_url": f"/api/download/{mesh_info['stl_filename']}",
            "download_3mf_url": f"/api/download/{mesh_info['mf3_filename']}" if mesh_info.get("mf3_filename") else None,
            "preview_glb_url": f"/api/download/{mesh_info['glb_filename']}",
        }
    except Exception as e:
        print(f"[api] Помилка генерації 3D: {e}")
        raise HTTPException(status_code=500, detail=f"Помилка генерації 3D: {str(e)}")


@router.get("/download/{filename}")
def download_model(filename: str):
    """Віддаю готовий STL або GLB файл."""
    safe_name = os.path.basename(filename)
    file_path = os.path.join(OUTPUT_DIR, safe_name)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Файл не знайдено.")
    return FileResponse(file_path, filename=safe_name)

