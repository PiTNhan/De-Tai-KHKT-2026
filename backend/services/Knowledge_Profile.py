import json
import sqlite3
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


THU_MUC_GOC = Path(__file__).resolve().parents[1]
THU_MUC_DATA = THU_MUC_GOC / "data"
FILE_CO_SO_DU_LIEU = THU_MUC_DATA / "knowledge_profiles.sqlite3"
SO_CAU_HOI_TOI_THIEU = 3


def _thoi_gian_hien_tai():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh):
    if not isinstance(ma_hoc_sinh, str):
        raise ValueError("Mã học sinh phải là chuỗi.")

    ma_hoc_sinh = ma_hoc_sinh.strip()

    if not ma_hoc_sinh:
        raise ValueError("Mã học sinh không được để trống.")

    if len(ma_hoc_sinh) > 128:
        raise ValueError("Mã học sinh không được dài quá 128 ký tự.")

    return ma_hoc_sinh


def _ket_noi_co_so_du_lieu(duong_dan=None):
    duong_dan = Path(duong_dan) if duong_dan else FILE_CO_SO_DU_LIEU
    duong_dan.parent.mkdir(parents=True, exist_ok=True)

    ket_noi = sqlite3.connect(
        str(duong_dan),
        timeout=30,
        isolation_level=None
    )
    ket_noi.row_factory = sqlite3.Row
    ket_noi.execute("PRAGMA foreign_keys = ON")
    ket_noi.execute("PRAGMA journal_mode = WAL")
    ket_noi.execute("PRAGMA busy_timeout = 30000")

    return ket_noi


def khoi_tao_co_so_du_lieu(duong_dan=None):
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan)

    try:
        ket_noi.executescript(
            """
            CREATE TABLE IF NOT EXISTS hoc_sinh (
                ma_hoc_sinh TEXT PRIMARY KEY,
                ngay_tao TEXT NOT NULL,
                cap_nhat_luc TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS phien_kiem_tra (
                ma_phien TEXT PRIMARY KEY,
                ma_hoc_sinh TEXT NOT NULL,
                ngay_tao TEXT NOT NULL,
                mon TEXT,
                phan_mon TEXT,
                tong_so_cau INTEGER NOT NULL,
                so_cau_dung INTEGER NOT NULL,
                tong_diem REAL NOT NULL,
                diem_dat_duoc REAL NOT NULL,
                ty_le REAL NOT NULL,
                metadata_json TEXT NOT NULL,
                FOREIGN KEY (ma_hoc_sinh)
                    REFERENCES hoc_sinh(ma_hoc_sinh)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS ket_qua_cau_hoi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_phien TEXT NOT NULL,
                ma_hoc_sinh TEXT NOT NULL,
                id_cau_hoi TEXT NOT NULL,
                id_toan_cuc TEXT NOT NULL,
                ten_kien_thuc TEXT NOT NULL,
                mon TEXT,
                phan_mon TEXT,
                ma_chuong TEXT,
                ma_bai TEXT,
                ma_muc TEXT,
                dung INTEGER NOT NULL,
                diem_dat_duoc REAL NOT NULL,
                diem_toi_da REAL NOT NULL,
                ngay_tao TEXT NOT NULL,
                UNIQUE (ma_phien, id_cau_hoi),
                FOREIGN KEY (ma_phien)
                    REFERENCES phien_kiem_tra(ma_phien)
                    ON DELETE CASCADE,
                FOREIGN KEY (ma_hoc_sinh)
                    REFERENCES hoc_sinh(ma_hoc_sinh)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_ket_qua_hoc_sinh
                ON ket_qua_cau_hoi(ma_hoc_sinh);

            CREATE INDEX IF NOT EXISTS idx_ket_qua_kien_thuc
                ON ket_qua_cau_hoi(ma_hoc_sinh, id_toan_cuc);

            CREATE INDEX IF NOT EXISTS idx_phien_hoc_sinh
                ON phien_kiem_tra(ma_hoc_sinh, ngay_tao);
            """
        )
    finally:
        ket_noi.close()


def ghi_nhan_lan_kiem_tra(
    ma_hoc_sinh,
    de_noi_bo,
    ket_qua,
    ma_phien=None,
    metadata=None,
    duong_dan_co_so_du_lieu=None
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)

    if not isinstance(de_noi_bo, list) or not de_noi_bo:
        raise ValueError("Đề kiểm tra nội bộ phải là danh sách câu hỏi không rỗng.")

    if not isinstance(ket_qua, dict):
        raise ValueError("Kết quả kiểm tra phải là dictionary.")

    chi_tiet = ket_qua.get("chi_tiet")

    if not isinstance(chi_tiet, list):
        raise ValueError("Kết quả kiểm tra không có danh sách chi tiết hợp lệ.")

    ma_phien = ma_phien or uuid.uuid4().hex
    ngay_tao = _thoi_gian_hien_tai()
    chi_tiet_theo_cau = {
        item.get("id_cau_hoi"): item
        for item in chi_tiet
        if isinstance(item, dict) and item.get("id_cau_hoi")
    }

    if len(chi_tiet_theo_cau) != len(chi_tiet):
        raise ValueError("Danh sách chi tiết có câu hỏi thiếu ID hoặc bị trùng.")

    cac_cau = []
    cac_mon = set()
    cac_phan_mon = set()

    for cau in de_noi_bo:
        if not isinstance(cau, dict):
            raise ValueError("Thông tin câu hỏi nội bộ không hợp lệ.")

        id_cau_hoi = cau.get("id_cau_hoi")
        id_toan_cuc = cau.get("id_toan_cuc")
        ten_kien_thuc = cau.get("ten_kien_thuc") or ""

        if not id_cau_hoi or not id_toan_cuc:
            raise ValueError("Câu hỏi thiếu ID câu hỏi hoặc ID kiến thức toàn cục.")

        if id_cau_hoi not in chi_tiet_theo_cau:
            raise ValueError(f"Thiếu kết quả chấm cho câu hỏi {id_cau_hoi}.")

        ket_qua_cau = chi_tiet_theo_cau[id_cau_hoi]
        diem_toi_da = float(ket_qua_cau.get("diem_toi_da", cau.get("diem", 1)))
        diem_dat_duoc = float(ket_qua_cau.get("diem_dat_duoc", 0))

        if diem_toi_da < 0 or diem_dat_duoc < 0 or diem_dat_duoc > diem_toi_da:
            raise ValueError(f"Điểm không hợp lệ ở câu hỏi {id_cau_hoi}.")

        mon = cau.get("mon") or ""
        phan_mon = cau.get("phan_mon") or ""

        if mon:
            cac_mon.add(mon)

        if phan_mon:
            cac_phan_mon.add(phan_mon)

        cac_cau.append({
            "id_cau_hoi": id_cau_hoi,
            "id_toan_cuc": id_toan_cuc,
            "ten_kien_thuc": ten_kien_thuc,
            "mon": mon,
            "phan_mon": phan_mon,
            "ma_chuong": cau.get("ma_chuong") or "",
            "ma_bai": cau.get("ma_bai") or "",
            "ma_muc": cau.get("ma_muc") or "",
            "dung": int(bool(ket_qua_cau.get("dung"))),
            "diem_dat_duoc": diem_dat_duoc,
            "diem_toi_da": diem_toi_da
        })

    if len(cac_cau) != len(chi_tiet):
        raise ValueError("Đề kiểm tra và kết quả chi tiết không khớp nhau.")

    metadata_json = json.dumps(
        metadata if isinstance(metadata, dict) else {},
        ensure_ascii=False,
        default=str
    )

    mon_phien = ", ".join(sorted(cac_mon)) if cac_mon else None
    phan_mon_phien = ", ".join(sorted(cac_phan_mon)) if cac_phan_mon else None

    khoi_tao_co_so_du_lieu(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)

    try:
        ket_noi.execute("BEGIN IMMEDIATE")

        ket_noi.execute(
            """
            INSERT INTO hoc_sinh (ma_hoc_sinh, ngay_tao, cap_nhat_luc)
            VALUES (?, ?, ?)
            ON CONFLICT(ma_hoc_sinh) DO UPDATE SET
                cap_nhat_luc = excluded.cap_nhat_luc
            """,
            (ma_hoc_sinh, ngay_tao, ngay_tao)
        )

        ket_noi.execute(
            """
            INSERT INTO phien_kiem_tra (
                ma_phien, ma_hoc_sinh, ngay_tao, mon, phan_mon,
                tong_so_cau, so_cau_dung, tong_diem, diem_dat_duoc,
                ty_le, metadata_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ma_phien,
                ma_hoc_sinh,
                ngay_tao,
                mon_phien,
                phan_mon_phien,
                int(ket_qua.get("tong_so_cau", len(cac_cau))),
                int(ket_qua.get("so_cau_dung", 0)),
                float(ket_qua.get("tong_diem", 0)),
                float(ket_qua.get("diem_dat_duoc", 0)),
                float(ket_qua.get("ty_le", 0)),
                metadata_json
            )
        )

        for cau in cac_cau:
            ket_noi.execute(
                """
                INSERT INTO ket_qua_cau_hoi (
                    ma_phien, ma_hoc_sinh, id_cau_hoi, id_toan_cuc,
                    ten_kien_thuc, mon, phan_mon, ma_chuong, ma_bai,
                    ma_muc, dung, diem_dat_duoc, diem_toi_da, ngay_tao
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ma_phien,
                    ma_hoc_sinh,
                    cau["id_cau_hoi"],
                    cau["id_toan_cuc"],
                    cau["ten_kien_thuc"],
                    cau["mon"],
                    cau["phan_mon"],
                    cau["ma_chuong"],
                    cau["ma_bai"],
                    cau["ma_muc"],
                    cau["dung"],
                    cau["diem_dat_duoc"],
                    cau["diem_toi_da"],
                    ngay_tao
                )
            )

        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()

    return {
        "ma_phien": ma_phien,
        "ma_hoc_sinh": ma_hoc_sinh,
        "ngay_tao": ngay_tao,
        "so_cau_da_luu": len(cac_cau),
        "so_kien_thuc_duoc_cap_nhat": len({cau["id_toan_cuc"] for cau in cac_cau})
    }


def _danh_gia_trang_thai(ty_le, so_cau_hoi_khac_nhau):
    if so_cau_hoi_khac_nhau < SO_CAU_HOI_TOI_THIEU:
        return "chua_du_du_lieu"

    if ty_le >= 80:
        return "da_nam_vung"

    if ty_le >= 50:
        return "dang_cung_co"

    return "chua_nam_vung"


def _tai_danh_sach_kien_thuc(danh_sach_kien_thuc=None):
    if danh_sach_kien_thuc is not None:
        if not isinstance(danh_sach_kien_thuc, list):
            raise ValueError("Danh sách kiến thức phải là một list.")
        return danh_sach_kien_thuc

    try:
        from .Database_reader import lay_danh_sach_kien_thuc
    except ImportError:
        from Database_reader import lay_danh_sach_kien_thuc

    return lay_danh_sach_kien_thuc()


def lay_ho_so_knowledge(
    ma_hoc_sinh,
    danh_sach_kien_thuc=None,
    mon=None,
    phan_mon=None,
    duong_dan_co_so_du_lieu=None
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)
    danh_sach_kien_thuc = _tai_danh_sach_kien_thuc(danh_sach_kien_thuc)

    if mon in ("Vật lí", "Hóa học", "Sinh học"):
        phan_mon = mon
        mon = "KHTN"

    danh_sach_da_loc = []
    id_kien_thuc_da_gap = set()

    for item in danh_sach_kien_thuc:
        if not isinstance(item, dict):
            continue

        if mon is not None and item.get("mon") != mon:
            continue

        if phan_mon is not None and item.get("phan_mon") != phan_mon:
            continue

        id_toan_cuc = item.get("id_toan_cuc")

        if not id_toan_cuc:
            raise ValueError("Có kiến thức trong database thiếu id_toan_cuc.")

        if id_toan_cuc in id_kien_thuc_da_gap:
            raise ValueError(f"ID kiến thức toàn cục bị trùng: {id_toan_cuc}")

        id_kien_thuc_da_gap.add(id_toan_cuc)
        danh_sach_da_loc.append(item)

    khoi_tao_co_so_du_lieu(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)

    try:
        cac_dong = ket_noi.execute(
            """
            SELECT *
            FROM ket_qua_cau_hoi
            WHERE ma_hoc_sinh = ?
            ORDER BY ngay_tao ASC, id ASC
            """,
            (ma_hoc_sinh,)
        ).fetchall()

        so_phien = ket_noi.execute(
            "SELECT COUNT(*) FROM phien_kiem_tra WHERE ma_hoc_sinh = ?",
            (ma_hoc_sinh,)
        ).fetchone()[0]
    finally:
        ket_noi.close()

    ket_qua_theo_kien_thuc = defaultdict(list)

    for dong in cac_dong:
        ket_qua_theo_kien_thuc[dong["id_toan_cuc"]].append(dict(dong))

    danh_sach_ho_so = []
    thong_ke_trang_thai = defaultdict(int)

    for item in danh_sach_da_loc:
        id_toan_cuc = item["id_toan_cuc"]
        cac_lan_tra_loi = ket_qua_theo_kien_thuc.get(id_toan_cuc, [])
        lan_moi_nhat_theo_cau = {}

        for lan in cac_lan_tra_loi:
            lan_moi_nhat_theo_cau[lan["id_cau_hoi"]] = lan

        cac_cau_hoi_moi_nhat = list(lan_moi_nhat_theo_cau.values())
        so_cau_hoi_khac_nhau = len(cac_cau_hoi_moi_nhat)
        so_lan_tra_loi = len(cac_lan_tra_loi)
        tong_diem = sum(lan["diem_toi_da"] for lan in cac_cau_hoi_moi_nhat)
        diem_dat_duoc = sum(lan["diem_dat_duoc"] for lan in cac_cau_hoi_moi_nhat)
        so_cau_dung = sum(lan["dung"] for lan in cac_cau_hoi_moi_nhat)

        ty_le = (
            round(diem_dat_duoc / tong_diem * 100, 2)
            if tong_diem > 0
            else None
        )

        trang_thai = (
            _danh_gia_trang_thai(ty_le, so_cau_hoi_khac_nhau)
            if ty_le is not None
            else "chua_danh_gia"
        )

        do_tin_cay = round(
            min(so_cau_hoi_khac_nhau / SO_CAU_HOI_TOI_THIEU, 1) * 100,
            2
        )

        lan_gan_nhat = (
            cac_lan_tra_loi[-1]["ngay_tao"]
            if cac_lan_tra_loi
            else None
        )

        thong_ke_trang_thai[trang_thai] += 1

        danh_sach_ho_so.append({
            "id_toan_cuc": id_toan_cuc,
            "mon": item.get("mon"),
            "phan_mon": item.get("phan_mon"),
            "ma_chuong": item.get("ma_chuong"),
            "ten_chuong": item.get("ten_chuong"),
            "ma_bai": item.get("ma_bai"),
            "ten_bai": item.get("ten_bai"),
            "ma_muc": item.get("ma_muc"),
            "ten_muc": item.get("ten_muc"),
            "ma_kien_thuc": item.get("ma_kien_thuc"),
            "loai_kien_thuc": item.get("loai_kien_thuc", item.get("loai")),
            "ten_kien_thuc": item.get("ten_kien_thuc"),
            "so_lan_tra_loi": so_lan_tra_loi,
            "so_cau_hoi_khac_nhau": so_cau_hoi_khac_nhau,
            "so_cau_dung": so_cau_dung,
            "ty_le_dung": ty_le,
            "do_tin_cay": do_tin_cay,
            "muc_do": trang_thai,
            "lan_lam_gan_nhat": lan_gan_nhat
        })

    tong_kien_thuc = len(danh_sach_ho_so)
    da_co_du_lieu = sum(
        1 for item in danh_sach_ho_so
        if item["muc_do"] != "chua_danh_gia"
    )

    return {
        "ma_hoc_sinh": ma_hoc_sinh,
        "tong_quan": {
            "tong_kien_thuc": tong_kien_thuc,
            "da_co_du_lieu": da_co_du_lieu,
            "chua_danh_gia": thong_ke_trang_thai["chua_danh_gia"],
            "chua_du_du_lieu": thong_ke_trang_thai["chua_du_du_lieu"],
            "da_nam_vung": thong_ke_trang_thai["da_nam_vung"],
            "dang_cung_co": thong_ke_trang_thai["dang_cung_co"],
            "chua_nam_vung": thong_ke_trang_thai["chua_nam_vung"],
            "ti_le_phu_du_lieu": round(
                da_co_du_lieu / tong_kien_thuc * 100,
                2
            ) if tong_kien_thuc else 0,
            "so_phien_kiem_tra": so_phien,
            "so_cau_hoi_toi_thieu_de_danh_gia": SO_CAU_HOI_TOI_THIEU
        },
        "danh_sach_kien_thuc": danh_sach_ho_so
    }


def lay_lich_su_kiem_tra(
    ma_hoc_sinh,
    gioi_han=20,
    duong_dan_co_so_du_lieu=None
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)

    if type(gioi_han) is not int or gioi_han < 1 or gioi_han > 500:
        raise ValueError("Giới hạn lịch sử phải từ 1 đến 500.")

    khoi_tao_co_so_du_lieu(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)

    try:
        cac_dong = ket_noi.execute(
            """
            SELECT *
            FROM phien_kiem_tra
            WHERE ma_hoc_sinh = ?
            ORDER BY ngay_tao DESC
            LIMIT ?
            """,
            (ma_hoc_sinh, gioi_han)
        ).fetchall()
    finally:
        ket_noi.close()

    lich_su = []

    for dong in cac_dong:
        item = dict(dong)
        try:
            item["metadata"] = json.loads(item.pop("metadata_json"))
        except (TypeError, json.JSONDecodeError):
            item["metadata"] = {}
            item.pop("metadata_json", None)
        lich_su.append(item)

    return lich_su


def lay_kien_thuc_can_on_lai(
    ma_hoc_sinh,
    danh_sach_kien_thuc=None,
    bao_gom_chua_du_du_lieu=False,
    mon=None,
    phan_mon=None,
    duong_dan_co_so_du_lieu=None
):
    ho_so = lay_ho_so_knowledge(
        ma_hoc_sinh=ma_hoc_sinh,
        danh_sach_kien_thuc=danh_sach_kien_thuc,
        mon=mon,
        phan_mon=phan_mon,
        duong_dan_co_so_du_lieu=duong_dan_co_so_du_lieu
    )

    cac_muc_can_on = {
        "chua_nam_vung",
        "dang_cung_co"
    }

    if bao_gom_chua_du_du_lieu:
        cac_muc_can_on.add("chua_du_du_lieu")

    ket_qua = [
        item for item in ho_so["danh_sach_kien_thuc"]
        if item["muc_do"] in cac_muc_can_on
    ]

    ket_qua.sort(
        key=lambda item: (
            item["ty_le_dung"] if item["ty_le_dung"] is not None else 101,
            item["ten_kien_thuc"] or ""
        )
    )

    return ket_qua
