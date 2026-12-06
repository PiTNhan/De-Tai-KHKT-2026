import hashlib
import hmac
import json
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

try:
    from .Knowledge_Profile import (
        _chuan_hoa_ma_hoc_sinh,
        _ket_noi_co_so_du_lieu,
        khoi_tao_co_so_du_lieu,
    )
except ImportError:
    from services.Knowledge_Profile import (
        _chuan_hoa_ma_hoc_sinh,
        _ket_noi_co_so_du_lieu,
        khoi_tao_co_so_du_lieu,
    )


THOI_HAN_PHIEN_GIO = 24 * 7  # 7 ngày


def _thoi_gian_hien_tai():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _bam_mat_khau(mat_khau, salt_hex=None):
    if not isinstance(mat_khau, str) or len(mat_khau) < 4:
        raise ValueError("Mật khẩu phải có ít nhất 4 ký tự.")
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", mat_khau.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256${salt.hex()}${dk.hex()}"


def _kiem_tra_mat_khau(mat_khau, mat_khau_hash):
    try:
        algo, salt_hex, hash_hex = mat_khau_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        tinh_lai = _bam_mat_khau(mat_khau, salt_hex=salt_hex)
        return hmac.compare_digest(tinh_lai, mat_khau_hash)
    except Exception:
        return False


def khoi_tao_bang_tai_khoan(duong_dan=None):
    khoi_tao_co_so_du_lieu(duong_dan)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan)
    try:
        ket_noi.executescript(
            """
            CREATE TABLE IF NOT EXISTS tai_khoan_hoc_sinh (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ten_dang_nhap TEXT UNIQUE NOT NULL,
                ho_ten TEXT NOT NULL,
                lop TEXT NOT NULL DEFAULT '9',
                ma_hoc_sinh TEXT UNIQUE NOT NULL,
                mat_khau_hash TEXT NOT NULL,
                ngay_tao TEXT NOT NULL,
                FOREIGN KEY (ma_hoc_sinh)
                    REFERENCES hoc_sinh(ma_hoc_sinh)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS phien_dang_nhap (
                token TEXT PRIMARY KEY,
                ma_hoc_sinh TEXT NOT NULL,
                ngay_tao TEXT NOT NULL,
                het_han_luc TEXT NOT NULL,
                FOREIGN KEY (ma_hoc_sinh)
                    REFERENCES hoc_sinh(ma_hoc_sinh)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS lich_su_phan_tich_de_cuong (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_hoc_sinh TEXT NOT NULL,
                ten_file TEXT NOT NULL,
                dinh_dang TEXT NOT NULL,
                mon TEXT,
                phan_mon TEXT,
                ket_qua_json TEXT NOT NULL,
                ngay_tao TEXT NOT NULL,
                FOREIGN KEY (ma_hoc_sinh)
                    REFERENCES hoc_sinh(ma_hoc_sinh)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS tien_do_nhiem_vu (
                ma_hoc_sinh TEXT NOT NULL,
                ma_lo_trinh TEXT NOT NULL,
                ngay TEXT NOT NULL,
                nhiem_vu_index INTEGER NOT NULL,
                id_toan_cuc TEXT NOT NULL,
                hoan_thanh INTEGER NOT NULL DEFAULT 0,
                cap_nhat_luc TEXT NOT NULL,
                PRIMARY KEY (ma_hoc_sinh, ma_lo_trinh, ngay, nhiem_vu_index),
                FOREIGN KEY (ma_hoc_sinh)
                    REFERENCES hoc_sinh(ma_hoc_sinh)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_lich_su_phan_tich_hs
                ON lich_su_phan_tich_de_cuong(ma_hoc_sinh, ngay_tao DESC);
            """
        )
    finally:
        ket_noi.close()


def _tao_phien_cho_hoc_sinh(ket_noi, ma_hoc_sinh):
    token = secrets.token_urlsafe(32)
    hien_tai = datetime.now(timezone.utc)
    het_han = hien_tai + timedelta(hours=THOI_HAN_PHIEN_GIO)
    ket_noi.execute(
        """
        INSERT INTO phien_dang_nhap (token, ma_hoc_sinh, ngay_tao, het_han_luc)
        VALUES (?, ?, ?, ?)
        """,
        (
            token,
            ma_hoc_sinh,
            hien_tai.isoformat(timespec="seconds"),
            het_han.isoformat(timespec="seconds"),
        ),
    )
    return token


def dang_ky_tai_khoan(
    ten_dang_nhap,
    mat_khau,
    ho_ten,
    lop="9",
    duong_dan_co_so_du_lieu=None,
):
    if not isinstance(ten_dang_nhap, str) or not ten_dang_nhap.strip():
        raise ValueError("Tên đăng nhập không được để trống.")
    ten_dang_nhap = ten_dang_nhap.strip().lower()
    if len(ten_dang_nhap) < 3 or len(ten_dang_nhap) > 64:
        raise ValueError("Tên đăng nhập phải từ 3 đến 64 ký tự.")
    if not all(c.isalnum() or c in "._-" for c in ten_dang_nhap):
        raise ValueError("Tên đăng nhập chỉ được chứa chữ cái, số, '.', '_' hoặc '-'.")

    if not isinstance(ho_ten, str) or not ho_ten.strip():
        raise ValueError("Họ tên học sinh không được để trống.")
    ho_ten = ho_ten.strip()

    mat_khau_hash = _bam_mat_khau(mat_khau)
    lop_str = str(lop or "9").strip() or "9"

    khoi_tao_bang_tai_khoan(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)
    thoi_diem = _thoi_gian_hien_tai()

    try:
        ket_noi.execute("BEGIN IMMEDIATE")

        da_ton_tai = ket_noi.execute(
            "SELECT 1 FROM tai_khoan_hoc_sinh WHERE ten_dang_nhap = ?",
            (ten_dang_nhap,),
        ).fetchone()
        if da_ton_tai:
            raise ValueError("Tên đăng nhập đã tồn tại.")

        # Tạo mã học sinh duy nhất tự động
        ma_hoc_sinh = None
        for _ in range(10):
            ung_vien = f"HS_{secrets.token_hex(4).upper()}"
            trung = ket_noi.execute(
                "SELECT 1 FROM hoc_sinh WHERE ma_hoc_sinh = ?",
                (ung_vien,),
            ).fetchone()
            if not trung:
                ma_hoc_sinh = ung_vien
                break
        if not ma_hoc_sinh:
            raise RuntimeError("Không thể sinh mã học sinh duy nhất.")

        ket_noi.execute(
            """
            INSERT INTO hoc_sinh (ma_hoc_sinh, ngay_tao, cap_nhat_luc)
            VALUES (?, ?, ?)
            """,
            (ma_hoc_sinh, thoi_diem, thoi_diem),
        )
        ket_noi.execute(
            """
            INSERT INTO tai_khoan_hoc_sinh (
                ten_dang_nhap, ho_ten, lop, ma_hoc_sinh, mat_khau_hash, ngay_tao
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ten_dang_nhap, ho_ten, lop_str, ma_hoc_sinh, mat_khau_hash, thoi_diem),
        )
        token = _tao_phien_cho_hoc_sinh(ket_noi, ma_hoc_sinh)
        ket_noi.commit()

        return {
            "token": token,
            "tai_khoan": {
                "ten_dang_nhap": ten_dang_nhap,
                "ho_ten": ho_ten,
                "lop": lop_str,
                "ma_hoc_sinh": ma_hoc_sinh,
                "ngay_tao": thoi_diem,
            },
        }
    except Exception:
        if ket_noi.in_transaction:
            ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def dang_nhap_tai_khoan(
    ten_dang_nhap,
    mat_khau,
    duong_dan_co_so_du_lieu=None,
):
    if not isinstance(ten_dang_nhap, str) or not ten_dang_nhap.strip():
        raise ValueError("Tên đăng nhập không được để trống.")
    if not isinstance(mat_khau, str) or not mat_khau:
        raise ValueError("Mật khẩu không được để trống.")

    ten_dang_nhap = ten_dang_nhap.strip().lower()
    khoi_tao_bang_tai_khoan(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)

    try:
        dong = ket_noi.execute(
            """
            SELECT ten_dang_nhap, ho_ten, lop, ma_hoc_sinh, mat_khau_hash, ngay_tao
            FROM tai_khoan_hoc_sinh
            WHERE ten_dang_nhap = ?
            """,
            (ten_dang_nhap,),
        ).fetchone()

        if dong is None or not _kiem_tra_mat_khau(mat_khau, dong["mat_khau_hash"]):
            raise PermissionError("Tên đăng nhập hoặc mật khẩu không đúng.")

        ket_noi.execute("BEGIN IMMEDIATE")
        token = _tao_phien_cho_hoc_sinh(ket_noi, dong["ma_hoc_sinh"])
        ket_noi.commit()

        return {
            "token": token,
            "tai_khoan": {
                "ten_dang_nhap": dong["ten_dang_nhap"],
                "ho_ten": dong["ho_ten"],
                "lop": dong["lop"],
                "ma_hoc_sinh": dong["ma_hoc_sinh"],
                "ngay_tao": dong["ngay_tao"],
            },
        }
    except Exception:
        if ket_noi.in_transaction:
            ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def lay_tai_khoan_tu_token(token, duong_dan_co_so_du_lieu=None):
    if not isinstance(token, str) or not token.strip():
        return None
    token = token.strip()
    khoi_tao_bang_tai_khoan(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)

    try:
        dong = ket_noi.execute(
            """
            SELECT p.token, p.het_han_luc, t.ten_dang_nhap, t.ho_ten, t.lop, t.ma_hoc_sinh, t.ngay_tao
            FROM phien_dang_nhap p
            JOIN tai_khoan_hoc_sinh t ON p.ma_hoc_sinh = t.ma_hoc_sinh
            WHERE p.token = ?
            """,
            (token,),
        ).fetchone()
        if dong is None:
            return None

        het_han = datetime.fromisoformat(dong["het_han_luc"])
        if het_han <= datetime.now(timezone.utc):
            ket_noi.execute("DELETE FROM phien_dang_nhap WHERE token = ?", (token,))
            return None

        return {
            "ten_dang_nhap": dong["ten_dang_nhap"],
            "ho_ten": dong["ho_ten"],
            "lop": dong["lop"],
            "ma_hoc_sinh": dong["ma_hoc_sinh"],
            "ngay_tao": dong["ngay_tao"],
        }
    finally:
        ket_noi.close()


def dang_xuat_tai_khoan(token, duong_dan_co_so_du_lieu=None):
    if not isinstance(token, str) or not token.strip():
        return False
    khoi_tao_bang_tai_khoan(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)
    try:
        cur = ket_noi.execute(
            "DELETE FROM phien_dang_nhap WHERE token = ?",
            (token.strip(),),
        )
        return cur.rowcount > 0
    finally:
        ket_noi.close()


def luu_lich_su_phan_tich(
    ma_hoc_sinh,
    ten_file,
    dinh_dang,
    ket_qua,
    duong_dan_co_so_du_lieu=None,
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)
    khoi_tao_bang_tai_khoan(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)
    thoi_diem = _thoi_gian_hien_tai()
    phan_tich = ket_qua.get("phan_tich") if isinstance(ket_qua, dict) else {}
    mon = phan_tich.get("mon") if isinstance(phan_tich, dict) else None
    phan_mon = phan_tich.get("phan_mon") if isinstance(phan_tich, dict) else None

    try:
        ket_noi.execute("BEGIN IMMEDIATE")
        ket_noi.execute(
            """
            INSERT INTO hoc_sinh (ma_hoc_sinh, ngay_tao, cap_nhat_luc)
            VALUES (?, ?, ?)
            ON CONFLICT(ma_hoc_sinh) DO UPDATE SET cap_nhat_luc = excluded.cap_nhat_luc
            """,
            (ma_hoc_sinh, thoi_diem, thoi_diem),
        )
        cur = ket_noi.execute(
            """
            INSERT INTO lich_su_phan_tich_de_cuong (
                ma_hoc_sinh, ten_file, dinh_dang, mon, phan_mon, ket_qua_json, ngay_tao
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ma_hoc_sinh,
                ten_file,
                dinh_dang,
                mon,
                phan_mon,
                json.dumps(ket_qua, ensure_ascii=False, default=str),
                thoi_diem,
            ),
        )
        ket_noi.commit()
        return cur.lastrowid
    except Exception:
        if ket_noi.in_transaction:
            ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def lay_lich_su_phan_tich(ma_hoc_sinh, gioi_han=10, duong_dan_co_so_du_lieu=None):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)
    khoi_tao_bang_tai_khoan(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)
    try:
        cac_dong = ket_noi.execute(
            """
            SELECT id, ten_file, dinh_dang, mon, phan_mon, ket_qua_json, ngay_tao
            FROM lich_su_phan_tich_de_cuong
            WHERE ma_hoc_sinh = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (ma_hoc_sinh, max(1, min(50, int(gioi_han)))),
        ).fetchall()
        ket_qua = []
        for d in cac_dong:
            ket_qua.append(
                {
                    "id": d["id"],
                    "ten_file": d["ten_file"],
                    "dinh_dang": d["dinh_dang"],
                    "mon": d["mon"],
                    "phan_mon": d["phan_mon"],
                    "ngay_tao": d["ngay_tao"],
                    "du_lieu": json.loads(d["ket_qua_json"]),
                }
            )
        return ket_qua
    finally:
        ket_noi.close()


def cap_nhat_tien_do_nhiem_vu(
    ma_hoc_sinh,
    ma_lo_trinh,
    ngay,
    nhiem_vu_index,
    id_toan_cuc,
    hoan_thanh,
    duong_dan_co_so_du_lieu=None,
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)
    khoi_tao_bang_tai_khoan(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)
    thoi_diem = _thoi_gian_hien_tai()
    try:
        ket_noi.execute("BEGIN IMMEDIATE")
        ket_noi.execute(
            """
            INSERT INTO tien_do_nhiem_vu (
                ma_hoc_sinh, ma_lo_trinh, ngay, nhiem_vu_index, id_toan_cuc, hoan_thanh, cap_nhat_luc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(ma_hoc_sinh, ma_lo_trinh, ngay, nhiem_vu_index) DO UPDATE SET
                hoan_thanh = excluded.hoan_thanh,
                cap_nhat_luc = excluded.cap_nhat_luc
            """,
            (
                ma_hoc_sinh,
                ma_lo_trinh,
                ngay,
                int(nhiem_vu_index),
                id_toan_cuc,
                int(bool(hoan_thanh)),
                thoi_diem,
            ),
        )
        ket_noi.commit()
        return {
            "ma_hoc_sinh": ma_hoc_sinh,
            "ma_lo_trinh": ma_lo_trinh,
            "ngay": ngay,
            "nhiem_vu_index": int(nhiem_vu_index),
            "hoan_thanh": bool(hoan_thanh),
            "cap_nhat_luc": thoi_diem,
        }
    except Exception:
        if ket_noi.in_transaction:
            ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def lay_tien_do_nhiem_vu(ma_hoc_sinh, ma_lo_trinh, duong_dan_co_so_du_lieu=None):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)
    khoi_tao_bang_tai_khoan(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)
    try:
        cac_dong = ket_noi.execute(
            """
            SELECT ngay, nhiem_vu_index, id_toan_cuc, hoan_thanh, cap_nhat_luc
            FROM tien_do_nhiem_vu
            WHERE ma_hoc_sinh = ? AND ma_lo_trinh = ?
            """,
            (ma_hoc_sinh, ma_lo_trinh),
        ).fetchall()
        return {
            f"{d['ngay']}__{d['nhiem_vu_index']}": {
                "ngay": d["ngay"],
                "nhiem_vu_index": d["nhiem_vu_index"],
                "id_toan_cuc": d["id_toan_cuc"],
                "hoan_thanh": bool(d["hoan_thanh"]),
                "cap_nhat_luc": d["cap_nhat_luc"],
            }
            for d in cac_dong
        }
    finally:
        ket_noi.close()
