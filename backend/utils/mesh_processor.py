import os
import trimesh
import numpy as np

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "temp_models")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def process_and_export_mesh(
    input_path: str,
    target_height_mm: float = 100.0,
    job_id: str = "model",
    rotate_y_up_to_z_up: bool = True,
) -> dict:
    """Ремонтую сітку, переводжу Y-up у Z-up, ставлю на Z=0 та експортую у STL/3MF/GLB."""
    print(f"[mesh] Завантажив сиру 3D-модель: {input_path}")
    loaded = trimesh.load(input_path, force="mesh")

    if isinstance(loaded, trimesh.Scene):
        meshes = [m for m in loaded.geometry.values() if isinstance(m, trimesh.Trimesh)]
        if not meshes:
            raise ValueError("Не знайшов геометрії у згенерованому файлі.")
        mesh = trimesh.util.concatenate(meshes)
    else:
        mesh = loaded

    # Ремонт сітки (trimesh 5 API)
    mesh.update_faces(mesh.unique_faces())
    mesh.update_faces(mesh.nondegenerate_faces())
    mesh.remove_unreferenced_vertices()
    trimesh.repair.fill_holes(mesh)
    trimesh.repair.fix_normals(mesh)

    # Переводжу з Y-up (Hunyuan3D / GLB) у Z-up (Bambu Studio / STL)
    if rotate_y_up_to_z_up:
        rot = trimesh.transformations.rotation_matrix(np.pi / 2.0, [1, 0, 0])
        mesh.apply_transform(rot)

    # Масштабую так, щоб висота по осі Z відповідала target_height_mm
    size = mesh.bounds[1] - mesh.bounds[0]
    current_height = float(size[2]) if size[2] > 0 else float(max(size))
    if current_height > 0:
        mesh.apply_scale(float(target_height_mm) / current_height)

    # Центрую по X/Y та ставлю дно рівно на стіл (Z = 0)
    b = mesh.bounds
    center_x = (b[0][0] + b[1][0]) / 2.0
    center_y = (b[0][1] + b[1][1]) / 2.0
    mesh.apply_translation([-center_x, -center_y, -b[0][2]])

    is_watertight = bool(mesh.is_watertight)
    volume_cm3 = round(abs(float(mesh.volume)) / 1000.0, 2) if is_watertight else 0.0
    est_weight_g = round(volume_cm3 * 1.24 * 0.35, 1) if volume_cm3 > 0 else 0.0
    final_size = np.round(mesh.bounds[1] - mesh.bounds[0], 1).tolist()

    stl_name = f"{job_id}.stl"
    mf3_name = f"{job_id}.3mf"
    glb_name = f"{job_id}.glb"

    mesh.export(os.path.join(OUTPUT_DIR, stl_name), file_type="stl")
    # 3MF для Bambu Studio (якщо формат доступний у середовищі)
    try:
        mesh.export(os.path.join(OUTPUT_DIR, mf3_name), file_type="3mf")
        has_3mf = True
    except Exception as e:
        print(f"[mesh] Не вдалося зберегти 3MF ({e}), залишаю STL/GLB.")
        has_3mf = False

    # Для Three.js (Y-up) зберігаю копію, повернуту назад на -90° по X
    preview_mesh = mesh.copy()
    rot_back = trimesh.transformations.rotation_matrix(-np.pi / 2.0, [1, 0, 0])
    preview_mesh.apply_transform(rot_back)
    preview_mesh.export(os.path.join(OUTPUT_DIR, glb_name), file_type="glb")

    print(f"[mesh] Зберіг: {stl_name}, 3mf={has_3mf}, {glb_name} (watertight={is_watertight})")
    return {
        "stl_filename": stl_name,
        "mf3_filename": mf3_name if has_3mf else None,
        "glb_filename": glb_name,
        "is_watertight": is_watertight,
        "dimensions_mm": {"x": final_size[0], "y": final_size[1], "z": final_size[2]},
        "volume_cm3": volume_cm3,
        "est_weight_pla_g": est_weight_g,
        "faces": int(len(mesh.faces)),
    }
