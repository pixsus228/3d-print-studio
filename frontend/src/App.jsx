import { useEffect, useState } from "react";
import { Box, Camera, Cloud, Download, History, Loader2, LogIn, LogOut, Sparkles } from "lucide-react";
import { onAuthStateChanged } from "firebase/auth";
import { addDoc, collection, getDocs, orderBy, query, serverTimestamp } from "firebase/firestore";
import { auth, db, loginWithGoogle, logoutGoogle } from "./firebase";
import { uploadFileToDrive } from "./drive";
import ModelViewer from "./ModelViewer";

const API_BASE = "http://127.0.0.1:8000";

export default function App() {
  const [user, setUser] = useState(null);
  const [driveToken, setDriveToken] = useState("");
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [heightMm, setHeightMm] = useState(100);
  const [loading, setLoading] = useState(false);
  const [savingDrive, setSavingDrive] = useState(false);
  const [driveLink, setDriveLink] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);

  useEffect(() => {
    return onAuthStateChanged(auth, (u) => {
      setUser(u);
      if (u) loadHistory(u.uid);
      else setHistory([]);
    });
  }, []);

  const loadHistory = async (uid) => {
    try {
      const q = query(collection(db, "users", uid, "models"), orderBy("createdAt", "desc"));
      const snap = await getDocs(q);
      setHistory(snap.docs.map((d) => ({ id: d.id, ...d.data() })));
    } catch (e) {
      console.warn("Не вдалося завантажити історію:", e);
    }
  };

  const handleLogin = async () => {
    setError("");
    try {
      const { user: u, accessToken } = await loginWithGoogle();
      setUser(u);
      setDriveToken(accessToken);
    } catch (e) {
      setError(`Помилка входу: ${e.message}`);
    }
  };

  const handleFileChange = (e) => {
    const selected = e.target.files?.[0];
    if (!selected) return;
    setFile(selected);
    setPreviewUrl(URL.createObjectURL(selected));
    setError("");
    setDriveLink("");
  };

  const handleSaveToDrive = async (targetResult = result) => {
    if (!targetResult) return;
    let token = driveToken;
    if (!token) {
      const res = await loginWithGoogle();
      token = res.accessToken;
      setDriveToken(token);
      setUser(res.user);
    }
    setSavingDrive(true);
    setError("");
    try {
      const name = targetResult.mesh.stl_filename;
      const uploaded = await uploadFileToDrive(token, `${API_BASE}${targetResult.download_stl_url}`, name);
      setDriveLink(uploaded.webViewLink || "https://drive.google.com");
      if (auth.currentUser) {
        await addDoc(collection(db, "users", auth.currentUser.uid, "models"), {
          name: targetResult.analysis?.object_name || name,
          filename: name,
          dimensions_mm: targetResult.mesh.dimensions_mm,
          weight_g: targetResult.mesh.est_weight_pla_g,
          watertight: targetResult.mesh.is_watertight,
          driveUrl: uploaded.webViewLink || "",
          createdAt: serverTimestamp(),
        });
        loadHistory(auth.currentUser.uid);
      }
    } catch (e) {
      setError(`Google Drive: ${e.message}`);
    } finally {
      setSavingDrive(false);
    }
  };

  const handleGenerate = async () => {
    if (!file) return;
    setLoading(true); setError(""); setResult(null); setDriveLink("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("target_height_mm", String(heightMm));
      const res = await fetch(`${API_BASE}/api/generate-3d`, { method: "POST", body: formData });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Помилка генерації");
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app">
      <header className="header">
        <div className="brand"><Box size={24} color="#3b82f6" /><span>3D Print Studio</span></div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span className="badge">P2S · $0 MVP</span>
          {user ? (
            <button className="btn-ghost" onClick={logoutGoogle}>
              <LogOut size={14} /> {user.displayName?.split(" ")[0] || "Вихід"}
            </button>
          ) : (
            <button className="btn-ghost" onClick={handleLogin}>
              <LogIn size={14} /> Увійти Google
            </button>
          )}
        </div>
      </header>

      <div className="grid">
        <div className="card">
          <label className="upload-box">
            <input type="file" accept="image/*" hidden onChange={handleFileChange} />
            {previewUrl ? <img src={previewUrl} alt="Фото" className="preview-img" /> : (
              <><Camera size={32} color="#60a5fa" /><div>Натисніть, щоб завантажити фото</div><small style={{ color: "#6b7280" }}>JPG, PNG або WebP</small></>
            )}
          </label>
          <div className="control">
            <label><span>Висота моделі</span><strong>{heightMm} мм</strong></label>
            <input type="range" min="30" max="240" step="5" value={heightMm} onChange={(e) => setHeightMm(Number(e.target.value))} />
          </div>
          <button className="btn btn-primary" disabled={!file || loading} onClick={handleGenerate}>
            {loading ? <><Loader2 size={18} />Генерую 3D (до 1–2 хв)...</> : <><Sparkles size={18} />Створити 3D</>}
          </button>
          {error && <div className="error-box">{error}</div>}
          {result?.analysis && (
            <div className="tip-box">
              <strong>{result.analysis.object_name}</strong> ({result.analysis.category})
              <div style={{ color: "#cbd5e1", marginTop: 4 }}>{result.analysis.tip}</div>
            </div>
          )}
          {result && (
            <>
              <a href={`${API_BASE}${result.download_stl_url}`} download className="btn btn-success">
                <Download size={18} /> Завантажити STL
              </a>
              {result.download_3mf_url && (
                <a href={`${API_BASE}${result.download_3mf_url}`} download className="btn btn-ghost-full">
                  <Download size={18} /> Завантажити 3MF (Bambu Studio)
                </a>
              )}
              <button className="btn btn-drive" disabled={savingDrive} onClick={() => handleSaveToDrive(result)}>
                {savingDrive ? <><Loader2 size={16} /> Зберігаю на Диск...</> : <><Cloud size={18} /> Зберегти в Google Drive</>}
              </button>
              {driveLink && (
                <a href={driveLink} target="_blank" rel="noreferrer" className="drive-ok">
                  Збережено на Google Диску — відкрити ↗
                </a>
              )}
            </>
          )}
        </div>

        <div className="card">
          <ModelViewer glbUrl={result ? `${API_BASE}${result.preview_glb_url}` : ""} />
          {result?.mesh && (
            <div className="stats">
              <div className="stat"><div className="stat-label">Герметичність</div><div className={`stat-val ${result.mesh.is_watertight ? "ok" : "warn"}`}>{result.mesh.is_watertight ? "Watertight ✓" : "Перевірити"}</div></div>
              <div className="stat"><div className="stat-label">Розміри (мм)</div><div className="stat-val">{result.mesh.dimensions_mm.x}×{result.mesh.dimensions_mm.y}×{result.mesh.dimensions_mm.z}</div></div>
              <div className="stat"><div className="stat-label">Орієнт. PLA</div><div className="stat-val">~{result.mesh.est_weight_pla_g} г</div></div>
            </div>
          )}
        </div>
      </div>

      {user && history.length > 0 && (
        <div className="card" style={{ marginTop: 20 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12, fontWeight: 600 }}>
            <History size={18} color="#60a5fa" /> Мої моделі на Google Диску
          </div>
          <div className="history-grid">
            {history.map((h) => (
              <div key={h.id} className="stat" style={{ textAlign: "left" }}>
                <div style={{ fontWeight: 600, fontSize: 13 }}>{h.name}</div>
                <div className="stat-label">{h.dimensions_mm?.x}×{h.dimensions_mm?.y}×{h.dimensions_mm?.z} мм · ~{h.weight_g} г</div>
                {h.driveUrl && <a href={h.driveUrl} target="_blank" rel="noreferrer" style={{ color: "#60a5fa", fontSize: 12 }}>Відкрити на Диску ↗</a>}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}