import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path


THU_MUC_GOC = Path(__file__).resolve().parents[1]
FILE_CO_SO_DU_LIEU = THU_MUC_GOC / "data" / "knowledge_exam_sessions.sqlite3"


def _thoi_gian_hien_tai():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ket_noi(duong_dan=None):
    duong_dan = Path(duong_dan) if duong_dan else FILE_CO_SO_DU_LIEU
    duong_dan.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(duong_dan), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def khoi_tao_bang_de(duong_dan=None):
    conn = _ket_noi(duong_dan)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS de_kiem_tra (
                ma_phien TEXT PRIMARY KEY,
                ma_hoc_sinh TEXT NOT NULL,
                de_noi_bo_json TEXT NOT NULL,
                ket_qua_json TEXT,
                trang_thai TEXT NOT NULL,
                ngay_tao TEXT NOT NULL,
                ngay_cham TEXT
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_de_hoc_sinh ON de_kiem_tra(ma_hoc_sinh, ngay_tao)"
        )
        conn.commit()
    finally:
        conn.close()


def tao_phien_kiem_tra(ma_hoc_sinh, de_noi_bo, duong_dan=None):
    if not isinstance(ma_hoc_sinh, str) or not ma_hoc_sinh.strip():
        raise ValueError("Mã học sinh không hợp lệ.")
    if not isinstance(de_noi_bo, list) or not de_noi_bo:
        raise ValueError("Đề kiểm tra nội bộ không hợp lệ.")

    ma_hoc_sinh = ma_hoc_sinh.strip()
    ma_phien = uuid.uuid4().hex
    ngay_tao = _thoi_gian_hien_tai()
    de_json = json.dumps(de_noi_bo, ensure_ascii=False)

    khoi_tao_bang_de(duong_dan)
    conn = _ket_noi(duong_dan)
    try:
        conn.execute(
            """
            INSERT INTO de_kiem_tra (
                ma_phien, ma_hoc_sinh, de_noi_bo_json,
                ket_qua_json, trang_thai, ngay_tao, ngay_cham
            ) VALUES (?, ?, ?, NULL, 'dang_lam', ?, NULL)
            """,
            (ma_phien, ma_hoc_sinh, de_json, ngay_tao)
        )
        conn.commit()
    finally:
        conn.close()

    return ma_phien


def lay_phien_kiem_tra(ma_phien, ma_hoc_sinh, duong_dan=None):
    khoi_tao_bang_de(duong_dan)
    conn = _ket_noi(duong_dan)
    try:
        row = conn.execute(
            "SELECT * FROM de_kiem_tra WHERE ma_phien = ? AND ma_hoc_sinh = ?",
            (ma_phien, ma_hoc_sinh.strip())
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    phien = dict(row)
    phien["de_noi_bo"] = json.loads(phien.pop("de_noi_bo_json"))
    if phien.get("ket_qua_json"):
        phien["ket_qua"] = json.loads(phien.pop("ket_qua_json"))
    else:
        phien.pop("ket_qua_json", None)
        phien["ket_qua"] = None
    return phien


def luu_ket_qua_phien(ma_phien, ma_hoc_sinh, ket_qua, duong_dan=None):
    if not isinstance(ket_qua, dict):
        raise ValueError("Kết quả kiểm tra không hợp lệ.")

    khoi_tao_bang_de(duong_dan)
    conn = _ket_noi(duong_dan)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """
            SELECT trang_thai, ket_qua_json
            FROM de_kiem_tra
            WHERE ma_phien = ? AND ma_hoc_sinh = ?
            """,
            (ma_phien, ma_hoc_sinh.strip())
        ).fetchone()

        if row is None:
            conn.rollback()
            raise KeyError("Không tìm thấy phiên kiểm tra.")

        if row["trang_thai"] == "da_cham" and row["ket_qua_json"]:
            ket_qua_cu = json.loads(row["ket_qua_json"])
            conn.commit()
            return ket_qua_cu

        ket_qua_json = json.dumps(ket_qua, ensure_ascii=False, default=str)
        conn.execute(
            """
            UPDATE de_kiem_tra
            SET ket_qua_json = ?, trang_thai = 'da_cham', ngay_cham = ?
            WHERE ma_phien = ? AND ma_hoc_sinh = ?
            """,
            (ket_qua_json, _thoi_gian_hien_tai(), ma_phien, ma_hoc_sinh.strip())
        )
        conn.commit()
        return ket_qua
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()
