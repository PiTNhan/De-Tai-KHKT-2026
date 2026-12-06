import json
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from .Database_reader import lay_danh_sach_kien_thuc
    from .Knowledge_Profile import (
        FILE_CO_SO_DU_LIEU,
        _chuan_hoa_ma_hoc_sinh,
        _ket_noi_co_so_du_lieu,
        khoi_tao_co_so_du_lieu,
        lay_ho_so_knowledge,
    )
    from .AI_Service import hoi_ollama, kiem_tra_ollama
except ImportError:
    from services.Database_reader import lay_danh_sach_kien_thuc
    from services.Knowledge_Profile import (
        FILE_CO_SO_DU_LIEU,
        _chuan_hoa_ma_hoc_sinh,
        _ket_noi_co_so_du_lieu,
        khoi_tao_co_so_du_lieu,
        lay_ho_so_knowledge,
    )
    from services.AI_Service import hoi_ollama, kiem_tra_ollama


CAU_HINH_TRONG_SO_MAC_DINH = {
    "muc_do_yeu": 0.50,
    "thieu_du_lieu": 0.15,
    "lien_quan_de_cuong": 0.20,
    "cap_bach_thoi_gian": 0.15,
}

THOI_LUONG_CO_BAN_PHUT = {
    "chua_nam_vung": 45,
    "dang_cung_co": 30,
    "chua_danh_gia": 20,
    "chua_du_du_lieu": 20,
    "da_nam_vung": 15,
}

THOI_LUONG_TOI_THIEU_PHUT = 10

TEN_THU_CHUAN = {
    0: "thu_2",
    1: "thu_3",
    2: "thu_4",
    3: "thu_5",
    4: "thu_6",
    5: "thu_7",
    6: "chu_nhat",
}

TEN_THU_HIEN_THI = {
    "thu_2": "Thứ 2",
    "thu_3": "Thứ 3",
    "thu_4": "Thứ 4",
    "thu_5": "Thứ 5",
    "thu_6": "Thứ 6",
    "thu_7": "Thứ 7",
    "chu_nhat": "Chủ nhật",
}

ANH_XA_THU = {
    "thu_2": 0,
    "thu2": 0,
    "t2": 0,
    "2": 0,
    "mon": 0,
    "monday": 0,
    "thu_3": 1,
    "thu3": 1,
    "t3": 1,
    "3": 1,
    "tue": 1,
    "tuesday": 1,
    "thu_4": 2,
    "thu4": 2,
    "t4": 2,
    "4": 2,
    "wed": 2,
    "wednesday": 2,
    "thu_5": 3,
    "thu5": 3,
    "t5": 3,
    "5": 3,
    "thu": 3,
    "thursday": 3,
    "thu_6": 4,
    "thu6": 4,
    "t6": 4,
    "6": 4,
    "fri": 4,
    "friday": 4,
    "thu_7": 5,
    "thu7": 5,
    "t7": 5,
    "7": 5,
    "sat": 5,
    "saturday": 5,
    "chu_nhat": 6,
    "chunhat": 6,
    "cn": 6,
    "8": 6,
    "sun": 6,
    "sunday": 6,
}

NHOM_TRANG_THAI_KHOANG_TRONG = {
    "chua_nam_vung": {
        "phan_loai": "can_hoc_lai",
        "hanh_dong": "Ưu tiên học lại kiến thức này và làm bài tập có hướng dẫn.",
    },
    "dang_cung_co": {
        "phan_loai": "can_cung_co",
        "hanh_dong": "Tiếp tục luyện tập để củng cố kiến thức này.",
    },
    "chua_du_du_lieu": {
        "phan_loai": "can_kiem_tra_bo_sung",
        "hanh_dong": "Cần làm thêm câu hỏi khác nhau để đánh giá đáng tin cậy hơn.",
    },
    "chua_danh_gia": {
        "phan_loai": "chua_danh_gia",
        "hanh_dong": "Cần kiểm tra đánh giá ban đầu trước khi kết luận mức độ nắm vững.",
    },
    "da_nam_vung": {
        "phan_loai": "da_nam_vung",
        "hanh_dong": "Duy trì ôn tập định kỳ nhẹ nhàng để giữ vững kiến thức.",
    },
}


def _thoi_gian_hien_tai():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _bo_dau_don_gian(chuoi):
    import unicodedata

    van_ban = unicodedata.normalize("NFD", chuoi)
    van_ban = "".join(c for c in van_ban if unicodedata.category(c) != "Mn")
    return van_ban.replace("đ", "d").replace("Đ", "D")


def _chuan_hoa_ten_mon(mon):
    if mon is None:
        return None
    if not isinstance(mon, str):
        raise ValueError("Môn học phải là chuỗi.")
    sach = " ".join(_bo_dau_don_gian(mon).lower().split())
    if not sach:
        return None
    if sach in ("toan", "toan 9", "mon toan", "toan hoc"):
        return "Toán"
    if sach in ("khtn", "khtn 9", "khoa hoc tu nhien", "mon khoa hoc tu nhien"):
        return "KHTN"
    if sach in ("vat li", "vat ly", "phan mon vat li", "phan mon vat ly"):
        return "Vật lí"
    if sach in ("hoa hoc", "phan mon hoa hoc"):
        return "Hóa học"
    if sach in ("sinh hoc", "phan mon sinh hoc"):
        return "Sinh học"
    raise ValueError(f"Môn học không hợp lệ: {mon}")


def _chuan_hoa_ten_phan_mon(phan_mon):
    if phan_mon is None:
        return None
    if not isinstance(phan_mon, str):
        raise ValueError("Phân môn phải là chuỗi.")
    sach = " ".join(_bo_dau_don_gian(phan_mon).lower().split())
    if not sach:
        return None
    if sach in ("vat li", "vat ly", "phan mon vat li", "phan mon vat ly"):
        return "Vật lí"
    if sach in ("hoa hoc", "phan mon hoa hoc"):
        return "Hóa học"
    if sach in ("sinh hoc", "phan mon sinh hoc"):
        return "Sinh học"
    raise ValueError(f"Phân môn KHTN không hợp lệ: {phan_mon}")


def _chuan_hoa_bo_loc(mon=None, phan_mon=None):
    cac_phan_mon = ("Vật lí", "Hóa học", "Sinh học")
    mon_chuan = _chuan_hoa_ten_mon(mon)
    phan_mon_chuan = _chuan_hoa_ten_phan_mon(phan_mon)

    if mon_chuan in cac_phan_mon:
        if phan_mon_chuan is not None and phan_mon_chuan != mon_chuan:
            raise ValueError("Môn và phân môn không nhất quán.")
        return "KHTN", mon_chuan

    if phan_mon_chuan is not None:
        if mon_chuan not in (None, "KHTN"):
            raise ValueError("Chỉ KHTN mới có phân môn Vật lí, Hóa học hoặc Sinh học.")
        return "KHTN", phan_mon_chuan

    if mon_chuan not in (None, "Toán", "KHTN"):
        raise ValueError("Môn học không hợp lệ.")

    return mon_chuan, None


def chuan_hoa_cac_thu_hoc(cac_thu_hoc):
    if not isinstance(cac_thu_hoc, list) or not cac_thu_hoc:
        raise ValueError("Danh sách thứ có thể học phải là danh sách không rỗng.")

    ket_qua_so = []
    da_co = set()

    for item in cac_thu_hoc:
        if isinstance(item, bool):
            raise ValueError(f"Giá trị thứ học không hợp lệ: {item}")

        if isinstance(item, int):
            if 2 <= item <= 8:
                so_thu = 6 if item == 8 else item - 2
            else:
                raise ValueError(
                    f"Số thứ học không hợp lệ ({item}). Chỉ chấp nhận 2..7 (Thứ 2..7) hoặc 8 (Chủ nhật)."
                )
        elif isinstance(item, str):
            khoa = _bo_dau_don_gian(item.strip().lower()).replace(" ", "_")
            khoa = "_".join(phan for phan in khoa.split("_") if phan)
            if khoa not in ANH_XA_THU:
                raise ValueError(f"Thứ học không hợp lệ: {item}")
            so_thu = ANH_XA_THU[khoa]
        else:
            raise ValueError(f"Kiểu dữ liệu thứ học không hợp lệ: {item}")

        if so_thu not in da_co:
            da_co.add(so_thu)
            ket_qua_so.append(so_thu)

    ket_qua_so.sort()
    return ket_qua_so, [TEN_THU_CHUAN[s] for s in ket_qua_so]


def kiem_tra_ngay_iso(chuoi_ngay, ten_truong="ngay_thi"):
    if not isinstance(chuoi_ngay, str) or not chuoi_ngay.strip():
        raise ValueError(f"{ten_truong} phải là chuỗi ngày định dạng YYYY-MM-DD.")
    try:
        return date.fromisoformat(chuoi_ngay.strip())
    except ValueError as e:
        raise ValueError(f"{ten_truong} không đúng định dạng YYYY-MM-DD: {chuoi_ngay}") from e


def tao_danh_sach_ngay_hoc(ngay_bat_dau, ngay_thi, cac_thu_so):
    if ngay_thi <= ngay_bat_dau:
        raise ValueError("Ngày thi phải sau ngày bắt đầu lập kế hoạch ít nhất 1 ngày.")

    ngay_hoc = []
    ngay_hien_tai = ngay_bat_dau
    while ngay_hien_tai < ngay_thi:
        if ngay_hien_tai.weekday() in cac_thu_so:
            ngay_hoc.append(ngay_hien_tai)
        ngay_hien_tai += timedelta(days=1)

    if not ngay_hoc:
        raise ValueError(
            "Không có ngày học nào phù hợp với các thứ đã chọn trước ngày thi."
        )

    return ngay_hoc


def khoi_tao_bang_lo_trinh(duong_dan=None):
    khoi_tao_co_so_du_lieu(duong_dan)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan)
    try:
        ket_noi.executescript(
            """
            CREATE TABLE IF NOT EXISTS lo_trinh_on_tap (
                ma_lo_trinh TEXT PRIMARY KEY,
                ma_hoc_sinh TEXT NOT NULL,
                phien_ban INTEGER NOT NULL,
                trang_thai TEXT NOT NULL CHECK (trang_thai IN ('hien_tai', 'da_thay_the')),
                ngay_tao TEXT NOT NULL,
                ngay_cap_nhat TEXT NOT NULL,
                ngay_thi TEXT NOT NULL,
                mon TEXT,
                phan_mon TEXT,
                so_phut_moi_ngay INTEGER NOT NULL,
                cac_thu_hoc_json TEXT NOT NULL,
                thoi_luong_phien_phut INTEGER NOT NULL,
                nguon_de_cuong TEXT NOT NULL,
                danh_sach_id_toan_cuc_json TEXT NOT NULL,
                tom_tat_ho_so_json TEXT NOT NULL,
                ke_hoach_json TEXT NOT NULL,
                ly_do_tao TEXT,
                ma_lo_trinh_truoc TEXT,
                FOREIGN KEY (ma_hoc_sinh)
                    REFERENCES hoc_sinh(ma_hoc_sinh)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_lo_trinh_hoc_sinh
                ON lo_trinh_on_tap(ma_hoc_sinh, trang_thai, phien_ban);

            CREATE UNIQUE INDEX IF NOT EXISTS idx_lo_trinh_duy_nhat_hien_tai
                ON lo_trinh_on_tap(ma_hoc_sinh)
                WHERE trang_thai = 'hien_tai';
            """
        )
    finally:
        ket_noi.close()


def chuan_hoa_trong_so(trong_so=None):
    if trong_so is None:
        return dict(CAU_HINH_TRONG_SO_MAC_DINH)

    if not isinstance(trong_so, dict):
        raise ValueError("Cấu hình trọng số phải là dictionary.")

    ket_qua = dict(CAU_HINH_TRONG_SO_MAC_DINH)
    for k, v in trong_so.items():
        if k not in ket_qua:
            raise ValueError(f"Trọng số không hợp lệ: {k}")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            raise ValueError(f"Giá trị trọng số {k} phải là số không âm.")
        ket_qua[k] = float(v)

    tong = sum(ket_qua.values())
    if tong <= 0:
        raise ValueError("Tổng các trọng số phải lớn hơn 0.")

    return {k: round(v / tong, 6) for k, v in ket_qua.items()}


def _chuan_bi_danh_sach_kien_thuc_dau_vao(
    van_ban_de_cuong=None,
    danh_sach_id_toan_cuc=None,
    ket_qua_doi_sanh=None,
    mon=None,
    phan_mon=None,
    top_k_moi_doan=3,
    danh_sach_kien_thuc_db=None,
    ham_phan_tich_de_cuong=None,
):
    mon_loc, phan_mon_loc = _chuan_hoa_bo_loc(mon, phan_mon)

    if danh_sach_kien_thuc_db is None:
        danh_sach_kien_thuc_db = lay_danh_sach_kien_thuc()

    bang_db = {
        item["id_toan_cuc"]: item
        for item in danh_sach_kien_thuc_db
        if isinstance(item, dict) and item.get("id_toan_cuc")
    }

    co_van_ban = isinstance(van_ban_de_cuong, str) and bool(van_ban_de_cuong.strip())
    if van_ban_de_cuong is not None and not isinstance(van_ban_de_cuong, str):
        raise ValueError("van_ban_de_cuong phải là chuỗi.")
    if van_ban_de_cuong is not None and not co_van_ban:
        raise ValueError("van_ban_de_cuong không được để trống.")

    co_danh_sach_id = danh_sach_id_toan_cuc is not None
    if co_danh_sach_id:
        if not isinstance(danh_sach_id_toan_cuc, list) or not danh_sach_id_toan_cuc:
            raise ValueError("danh_sach_id_toan_cuc phải là danh sách không rỗng.")

    if not co_van_ban and not co_danh_sach_id:
        raise ValueError(
            "Phải cung cấp văn bản đề cương (van_ban_de_cuong) hoặc danh sách id_toan_cuc."
        )

    # Nếu đã có kết quả đối sánh kèm theo, kiểm tra tính nhất quán với danh_sach_id_toan_cuc
    bang_doi_sanh_san = {}
    if ket_qua_doi_sanh is not None:
        if not isinstance(ket_qua_doi_sanh, list):
            raise ValueError("ket_qua_doi_sanh phải là danh sách.")
        for ban_ghi in ket_qua_doi_sanh:
            if not isinstance(ban_ghi, dict) or not ban_ghi.get("id_toan_cuc"):
                raise ValueError("Bản ghi trong ket_qua_doi_sanh thiếu id_toan_cuc.")
            bang_doi_sanh_san[ban_ghi["id_toan_cuc"]] = ban_ghi

    if co_danh_sach_id:
        # Hình thức B (hoặc cả hai -> ưu tiên id_toan_cuc đã đối sánh, không chạy lại BGE-M3)
        cac_id_hop_le = []
        dem_tan_suat = {}
        for idx, phan_tu in enumerate(danh_sach_id_toan_cuc):
            if isinstance(phan_tu, str):
                ma_id = phan_tu.strip()
            elif isinstance(phan_tu, dict):
                ma_id = str(phan_tu.get("id_toan_cuc") or "").strip()
            else:
                raise ValueError(f"Phần tử thứ {idx} trong danh_sach_id_toan_cuc không hợp lệ.")

            if not ma_id:
                raise ValueError(f"Phần tử thứ {idx} có id_toan_cuc rỗng.")

            if ma_id not in bang_db:
                raise ValueError(f"Không tìm thấy id_toan_cuc trong cơ sở dữ liệu: {ma_id}")

            item_db = bang_db[ma_id]
            if mon_loc is not None and item_db.get("mon") != mon_loc:
                raise ValueError(
                    f"Kiến thức {ma_id} thuộc môn {item_db.get('mon')}, không khớp bộ lọc môn {mon_loc}."
                )
            if phan_mon_loc is not None and item_db.get("phan_mon") != phan_mon_loc:
                raise ValueError(
                    f"Kiến thức {ma_id} thuộc phân môn {item_db.get('phan_mon')}, không khớp bộ lọc {phan_mon_loc}."
                )

            if bang_doi_sanh_san and ma_id not in bang_doi_sanh_san:
                raise ValueError(
                    f"Dữ liệu không nhất quán: {ma_id} có trong danh_sach_id_toan_cuc nhưng thiếu trong ket_qua_doi_sanh."
                )

            if ma_id not in dem_tan_suat:
                cac_id_hop_le.append(ma_id)
                dem_tan_suat[ma_id] = 1
            else:
                dem_tan_suat[ma_id] += 1

        danh_sach_match = []
        for ma_id in cac_id_hop_le:
            item_db = bang_db[ma_id]
            bo_sung = bang_doi_sanh_san.get(ma_id, {})
            ban_ghi = {
                "id_toan_cuc": ma_id,
                "mon": item_db.get("mon"),
                "phan_mon": item_db.get("phan_mon"),
                "ma_chuong": item_db.get("ma_chuong"),
                "ten_chuong": item_db.get("ten_chuong"),
                "ma_bai": item_db.get("ma_bai"),
                "ten_bai": item_db.get("ten_bai"),
                "ma_muc": item_db.get("ma_muc"),
                "ten_muc": item_db.get("ten_muc"),
                "ma_kien_thuc": item_db.get("ma_kien_thuc"),
                "loai": item_db.get("loai_kien_thuc", item_db.get("loai")),
                "ten_kien_thuc": item_db.get("ten_kien_thuc"),
                "noi_dung": item_db.get("noi_dung"),
                "diem_hybrid": bo_sung.get("diem_hybrid"),
                "so_lan_duoc_tim_thay": bo_sung.get(
                    "so_lan_duoc_tim_thay", dem_tan_suat[ma_id]
                ),
            }
            danh_sach_match.append(ban_ghi)

        cac_mon_trong_ds = {x.get("mon") for x in danh_sach_match if x.get("mon")}
        if len(cac_mon_trong_ds) > 1:
            raise ValueError(
                "Không được trộn lẫn kiến thức của nhiều môn học khác nhau (Toán và KHTN) trong cùng một lộ trình."
            )
        mon_ket_qua = mon_loc or (next(iter(cac_mon_trong_ds)) if cac_mon_trong_ds else None)

        nguon = "ca_hai_uu_tien_id_toan_cuc" if co_van_ban else "danh_sach_id_toan_cuc"
        return {
            "nguon_de_cuong": nguon,
            "mon": mon_ket_qua,
            "phan_mon": phan_mon_loc,
            "danh_sach_match": danh_sach_match,
            "danh_sach_id_toan_cuc": cac_id_hop_le,
        }

    # Hình thức A: phân tích văn bản đề cương (chỉ import Outline_analyzer khi cần)
    if ham_phan_tich_de_cuong is None:
        try:
            from .Outline_analyzer import phan_tich_de_cuong as ham_phan_tich_de_cuong
        except ImportError:
            from services.Outline_analyzer import phan_tich_de_cuong as ham_phan_tich_de_cuong

    ket_qua_de_cuong = ham_phan_tich_de_cuong(
        van_ban=van_ban_de_cuong,
        mon=mon_loc,
        phan_mon=phan_mon_loc,
        top_k_moi_doan=top_k_moi_doan,
    )

    if ket_qua_de_cuong.get("can_xac_nhan_hoc_sinh"):
        raise ValueError(
            ket_qua_de_cuong.get("thong_bao")
            or "Chưa xác định được môn học từ đề cương. Vui lòng chọn môn học trước khi tạo lộ trình."
        )

    danh_sach_match = ket_qua_de_cuong.get("kien_thuc_tong_hop") or []
    if not danh_sach_match:
        raise ValueError(
            "Không tìm thấy kiến thức đạt ngưỡng tin cậy từ văn bản đề cương."
        )

    cac_id_hop_le = [
        item["id_toan_cuc"]
        for item in danh_sach_match
        if isinstance(item, dict) and item.get("id_toan_cuc")
    ]

    return {
        "nguon_de_cuong": "van_ban_de_cuong",
        "mon": ket_qua_de_cuong.get("mon") or mon_loc,
        "phan_mon": ket_qua_de_cuong.get("phan_mon") or phan_mon_loc,
        "danh_sach_match": danh_sach_match,
        "danh_sach_id_toan_cuc": cac_id_hop_le,
    }


def tinh_diem_uu_tien_kien_thuc(
    ban_ghi_ket_hop,
    so_ngay_con_lai,
    max_tan_suat=1,
    trong_so=None,
):
    trong_so_chuan = chuan_hoa_trong_so(trong_so)
    muc_do = ban_ghi_ket_hop.get("muc_do_hien_tai", "chua_danh_gia")
    ty_le_dung = ban_ghi_ket_hop.get("ty_le_dung")
    do_tin_cay = float(ban_ghi_ket_hop.get("do_tin_cay_knowledge") or 0.0)
    diem_hybrid = ban_ghi_ket_hop.get("diem_hybrid")
    so_lan_xuat_hien = max(1, int(ban_ghi_ket_hop.get("so_lan_duoc_tim_thay") or 1))

    # 1. Mức độ chưa nắm vững [0, 1] - tuyệt đối không biến dữ liệu thiếu thành 0% yếu
    if muc_do == "chua_nam_vung":
        ty_le_chuan = max(0.0, min(50.0, float(ty_le_dung if ty_le_dung is not None else 0.0)))
        diem_yeu = 0.85 + 0.15 * (1.0 - ty_le_chuan / 50.0)
        ly_do_muc_do = f"Chưa nắm vững (tỷ lệ đúng {ty_le_chuan:.1f}%)"
    elif muc_do == "dang_cung_co":
        ty_le_chuan = max(50.0, min(80.0, float(ty_le_dung if ty_le_dung is not None else 50.0)))
        diem_yeu = 0.50 + 0.20 * (1.0 - (ty_le_chuan - 50.0) / 30.0)
        ly_do_muc_do = f"Đang củng cố (tỷ lệ đúng {ty_le_chuan:.1f}%)"
    elif muc_do == "chua_du_du_lieu":
        diem_yeu = 0.45
        ly_do_muc_do = "Chưa đủ dữ liệu đánh giá (cần thêm câu hỏi kiểm tra)"
    elif muc_do == "chua_danh_gia":
        diem_yeu = 0.42
        ly_do_muc_do = "Chưa được đánh giá (không mặc định yếu, cần kiểm tra ban đầu)"
    elif muc_do == "da_nam_vung":
        ty_le_chuan = max(80.0, min(100.0, float(ty_le_dung if ty_le_dung is not None else 80.0)))
        diem_yeu = 0.08 + 0.07 * (1.0 - (ty_le_chuan - 80.0) / 20.0)
        ly_do_muc_do = f"Đã nắm vững (tỷ lệ đúng {ty_le_chuan:.1f}%, giảm ưu tiên)"
    else:
        diem_yeu = 0.42
        ly_do_muc_do = "Trạng thái cần kiểm tra lại"

    # 2. Mức độ thiếu dữ liệu đánh giá [0, 1]
    diem_thieu_du_lieu = max(0.0, min(1.0, 1.0 - do_tin_cay / 100.0))

    # 3. Mức độ liên quan đề cương [0, 1] (Hybrid không chi phối toàn bộ)
    tan_suat_norm = min(1.0, so_lan_xuat_hien / max(1, int(max_tan_suat)))
    if diem_hybrid is not None:
        hybrid_norm = max(0.0, min(1.0, float(diem_hybrid)))
        diem_lien_quan = 0.6 * hybrid_norm + 0.4 * tan_suat_norm
    else:
        # Hình thức B: học sinh/đề cương đã chỉ định trực tiếp id_toan_cuc
        diem_lien_quan = 0.70 + 0.30 * tan_suat_norm

    # 4. Áp lực thời gian trước ngày thi [0, 1]
    ap_luc_co_ban = min(1.0, 14.0 / max(1, int(so_ngay_con_lai)))
    he_so_ap_luc_theo_trang_thai = {
        "chua_nam_vung": 1.0,
        "dang_cung_co": 0.9,
        "chua_du_du_lieu": 0.8,
        "chua_danh_gia": 0.75,
        "da_nam_vung": 0.2,
    }.get(muc_do, 0.75)
    diem_cap_bach = ap_luc_co_ban * he_so_ap_luc_theo_trang_thai

    diem_uu_tien = (
        trong_so_chuan["muc_do_yeu"] * diem_yeu
        + trong_so_chuan["thieu_du_lieu"] * diem_thieu_du_lieu
        + trong_so_chuan["lien_quan_de_cuong"] * diem_lien_quan
        + trong_so_chuan["cap_bach_thoi_gian"] * diem_cap_bach
    )
    diem_uu_tien = round(max(0.0, min(1.0, diem_uu_tien)), 4)

    giai_thich = (
        f"{ly_do_muc_do}; độ tin cậy đánh giá {do_tin_cay:.0f}%; "
        f"mức độ liên quan đề cương {diem_lien_quan:.2f}; "
        f"còn {so_ngay_con_lai} ngày đến kỳ thi."
    )

    return {
        "diem_uu_tien": diem_uu_tien,
        "thanh_phan": {
            "diem_yeu": round(diem_yeu, 4),
            "diem_thieu_du_lieu": round(diem_thieu_du_lieu, 4),
            "diem_lien_quan_de_cuong": round(diem_lien_quan, 4),
            "diem_cap_bach_thoi_gian": round(diem_cap_bach, 4),
        },
        "trong_so_ap_dung": trong_so_chuan,
        "giai_thich_uu_tien": giai_thich,
    }


def _tao_nhiem_vu_cho_kien_thuc(ban_ghi, thoi_luong_phien_phut):
    muc_do = ban_ghi.get("muc_do_hien_tai", "chua_danh_gia")
    ten = ban_ghi.get("ten_kien_thuc") or ban_ghi.get("id_toan_cuc")

    if muc_do == "chua_nam_vung":
        phut_hoc = max(THOI_LUONG_TOI_THIEU_PHUT, min(25, thoi_luong_phien_phut))
        phut_luyen = max(THOI_LUONG_TOI_THIEU_PHUT, min(20, thoi_luong_phien_phut))
        return [
            {
                "loai_nhiem_vu": "hoc_moi",
                "tieu_de": f"Học lại trọng tâm: {ten}",
                "mo_ta": "Đọc lại khái niệm, công thức và ví dụ chuẩn trong cơ sở dữ liệu.",
                "thoi_luong_phut": phut_hoc,
            },
            {
                "loai_nhiem_vu": "cung_co",
                "tieu_de": f"Luyện tập có hướng dẫn: {ten}",
                "mo_ta": "Làm bài tập cơ bản để khắc phục lỗi sai đã ghi nhận.",
                "thoi_luong_phut": phut_luyen,
            },
        ]

    if muc_do == "dang_cung_co":
        phut = max(THOI_LUONG_TOI_THIEU_PHUT, min(30, thoi_luong_phien_phut))
        return [
            {
                "loai_nhiem_vu": "cung_co",
                "tieu_de": f"Luyện tập nâng độ chắc: {ten}",
                "mo_ta": "Luyện tập thêm dạng bài liên quan để nâng tỷ lệ đúng lên từ 80% trở lên.",
                "thoi_luong_phut": phut,
            }
        ]

    if muc_do == "chua_danh_gia":
        phut = max(THOI_LUONG_TOI_THIEU_PHUT, min(20, thoi_luong_phien_phut))
        return [
            {
                "loai_nhiem_vu": "kiem_tra",
                "tieu_de": f"Đánh giá ban đầu: {ten}",
                "mo_ta": "Làm tối thiểu 3 câu hỏi khác nhau để xác định mức độ nắm vững thực tế.",
                "thoi_luong_phut": phut,
            }
        ]

    if muc_do == "chua_du_du_lieu":
        so_cau_hien_tai = int(ban_ghi.get("so_cau_hoi_khac_nhau") or 0)
        so_cau_can_them = max(1, 3 - so_cau_hien_tai)
        phut = max(THOI_LUONG_TOI_THIEU_PHUT, min(20, thoi_luong_phien_phut))
        return [
            {
                "loai_nhiem_vu": "kiem_tra",
                "tieu_de": f"Kiểm tra bổ sung ({so_cau_can_them} câu): {ten}",
                "mo_ta": f"Làm thêm ít nhất {so_cau_can_them} câu hỏi khác nhau để đủ 3 câu đánh giá tin cậy.",
                "thoi_luong_phut": phut,
            }
        ]

    # da_nam_vung
    phut = max(THOI_LUONG_TOI_THIEU_PHUT, min(15, thoi_luong_phien_phut))
    return [
        {
            "loai_nhiem_vu": "on_tap_lai",
            "tieu_de": f"Ôn tập duy trì: {ten}",
            "mo_ta": "Xem nhanh ghi chú trọng tâm và làm 1-2 câu ôn tập định kỳ.",
            "thoi_luong_phut": phut,
        }
    ]


def _xep_lich_theo_ngay(
    danh_sach_kien_thuc_uu_tien,
    danh_sach_ngay_hoc,
    so_phut_moi_ngay,
    thoi_luong_phien_phut,
):
    so_ngay = len(danh_sach_ngay_hoc)
    lich_ngay = [
        {
            "ngay": ngay.isoformat(),
            "thu": TEN_THU_CHUAN[ngay.weekday()],
            "thu_hien_thi": TEN_THU_HIEN_THI[TEN_THU_CHUAN[ngay.weekday()]],
            "tong_phut_da_xep": 0,
            "tong_phut_toi_da": so_phut_moi_ngay,
            "nhiem_vu": [],
        }
        for ngay in danh_sach_ngay_hoc
    ]

    kien_thuc_da_xep = set()
    kien_thuc_chua_xep_lich = []
    chi_so_ngay = 0

    for item in danh_sach_kien_thuc_uu_tien:
        nhiem_vu_goc = _tao_nhiem_vu_cho_kien_thuc(item, thoi_luong_phien_phut)
        nhiem_vu_cho_item = []
        for nv in nhiem_vu_goc:
            phut_nv = min(nv["thoi_luong_phut"], so_phut_moi_ngay)
            nhiem_vu_cho_item.append(dict(nv, thoi_luong_phut=phut_nv))

        tong_phut_item = sum(nv["thoi_luong_phut"] for nv in nhiem_vu_cho_item)
        # Kiểm tra xem có còn đủ chỗ trống cho toàn bộ hoặc từng nhiệm vụ của kiến thức không
        phut_con_lai_tong = sum(
            ngay["tong_phut_toi_da"] - ngay["tong_phut_da_xep"]
            for ngay in lich_ngay[chi_so_ngay:]
        )

        if phut_con_lai_tong < tong_phut_item:
            # Nếu không đủ cho cả kiến thức (hoặc thậm chí 1 nhiệm vụ), thử xếp từng phần nếu ít nhất nhiệm vụ đầu vừa
            if phut_con_lai_tong < nhiem_vu_cho_item[0]["thoi_luong_phut"]:
                kien_thuc_chua_xep_lich.append(
                    {
                        "id_toan_cuc": item["id_toan_cuc"],
                        "ten_kien_thuc": item.get("ten_kien_thuc"),
                        "muc_do_hien_tai": item.get("muc_do_hien_tai"),
                        "diem_uu_tien": item["diem_uu_tien"],
                        "thoi_luong_can_phut": tong_phut_item,
                        "ly_do": "Chưa thể đưa vào kế hoạch do quỹ thời gian đăng ký trước ngày thi đã đầy.",
                    }
                )
                continue

        da_xep_it_nhat_mot = False
        for nv in nhiem_vu_cho_item:
            phut_can = nv["thoi_luong_phut"]
            while chi_so_ngay < so_ngay and (
                lich_ngay[chi_so_ngay]["tong_phut_da_xep"] + phut_can > so_phut_moi_ngay
            ):
                chi_so_ngay += 1

            if chi_so_ngay >= so_ngay:
                break

            lich_ngay[chi_so_ngay]["nhiem_vu"].append(
                {
                    "id_toan_cuc": item["id_toan_cuc"],
                    "ten_kien_thuc": item.get("ten_kien_thuc"),
                    "mon": item.get("mon"),
                    "phan_mon": item.get("phan_mon"),
                    "muc_do_hien_tai": item.get("muc_do_hien_tai"),
                    "diem_uu_tien": item["diem_uu_tien"],
                    "loai_nhiem_vu": nv["loai_nhiem_vu"],
                    "tieu_de": nv["tieu_de"],
                    "mo_ta": nv["mo_ta"],
                    "thoi_luong_phut": phut_can,
                    "giai_thich_uu_tien": item["phan_tich_uu_tien"]["giai_thich_uu_tien"],
                }
            )
            lich_ngay[chi_so_ngay]["tong_phut_da_xep"] += phut_can
            da_xep_it_nhat_mot = True

        if da_xep_it_nhat_mot:
            kien_thuc_da_xep.add(item["id_toan_cuc"])
        else:
            kien_thuc_chua_xep_lich.append(
                {
                    "id_toan_cuc": item["id_toan_cuc"],
                    "ten_kien_thuc": item.get("ten_kien_thuc"),
                    "muc_do_hien_tai": item.get("muc_do_hien_tai"),
                    "diem_uu_tien": item["diem_uu_tien"],
                    "thoi_luong_can_phut": tong_phut_item,
                    "ly_do": "Chưa thể đưa vào kế hoạch do quỹ thời gian đăng ký trước ngày thi đã đầy.",
                }
            )

    # Bố trí thêm phiên ôn tập lại (spaced review) nếu còn ngày trống / thời lượng dư gần ngày thi
    if so_ngay >= 2:
        ung_vien_on_tap = [
            item
            for item in danh_sach_kien_thuc_uu_tien
            if item["id_toan_cuc"] in kien_thuc_da_xep
            and item.get("muc_do_hien_tai") in ("chua_nam_vung", "dang_cung_co")
        ]
        for item in ung_vien_on_tap:
            phut_on = min(15, so_phut_moi_ngay)
            # Tìm ngày từ cuối danh sách lên (ưu tiên gần ngày thi) còn đủ chỗ và chưa chứa kiến thức này
            for ngay_slot in reversed(lich_ngay):
                if ngay_slot["tong_phut_da_xep"] + phut_on > so_phut_moi_ngay:
                    continue
                da_co_trong_ngay = any(
                    nv["id_toan_cuc"] == item["id_toan_cuc"]
                    for nv in ngay_slot["nhiem_vu"]
                )
                if da_co_trong_ngay:
                    continue

                ngay_slot["nhiem_vu"].append(
                    {
                        "id_toan_cuc": item["id_toan_cuc"],
                        "ten_kien_thuc": item.get("ten_kien_thuc"),
                        "mon": item.get("mon"),
                        "phan_mon": item.get("phan_mon"),
                        "muc_do_hien_tai": item.get("muc_do_hien_tai"),
                        "diem_uu_tien": item["diem_uu_tien"],
                        "loai_nhiem_vu": "on_tap_lai",
                        "tieu_de": f"Ôn tập lại trước kỳ thi: {item.get('ten_kien_thuc')}",
                        "mo_ta": "Ôn tập lặp lại ngắt quãng để củng cố trí nhớ dài hạn trước ngày thi.",
                        "thoi_luong_phut": phut_on,
                        "giai_thich_uu_tien": item["phan_tich_uu_tien"]["giai_thich_uu_tien"],
                    }
                )
                ngay_slot["tong_phut_da_xep"] += phut_on
                break

    return lich_ngay, kien_thuc_chua_xep_lich


def _tao_giai_thich_mac_dinh(
    ma_hoc_sinh,
    tom_tat_ho_so,
    danh_sach_uu_tien,
    lich_ngay,
    kien_thuc_chua_xep_lich,
    so_ngay_con_lai,
):
    top_3 = [
        f"{item.get('ten_kien_thuc')} ({item.get('muc_do_hien_tai')}, điểm ưu tiên {item['diem_uu_tien']})"
        for item in danh_sach_uu_tien[:3]
    ]
    tong_phut_xep = sum(ngay["tong_phut_da_xep"] for ngay in lich_ngay)

    loi_gioi_thieu = (
        f"Kế hoạch ôn tập cá nhân hóa cho học sinh {ma_hoc_sinh} trong {len(lich_ngay)} buổi học "
        f"({tong_phut_xep} phút) trước ngày thi (còn {so_ngay_con_lai} ngày)."
    )
    giai_thich_ke_hoach = (
        f"Hệ thống ưu tiên trước các kiến thức chưa nắm vững ({tom_tat_ho_so['chua_nam_vung']}), "
        f"đang củng cố ({tom_tat_ho_so['dang_cung_co']}), sau đó bố trí kiểm tra đánh giá cho "
        f"kiến thức chưa đánh giá ({tom_tat_ho_so['chua_danh_gia']}) hoặc chưa đủ dữ liệu ({tom_tat_ho_so['chua_du_du_lieu']}), "
        f"và giảm tần suất đối với kiến thức đã nắm vững ({tom_tat_ho_so['da_nam_vung']})."
    )
    if kien_thuc_chua_xep_lich:
        giai_thich_ke_hoach += (
            f" Có {len(kien_thuc_chua_xep_lich)} kiến thức chưa thể xếp lịch do quỹ thời gian hạn chế."
        )

    huong_dan_hoc_tap = (
        "Mỗi buổi học hãy hoàn thành theo thứ tự ưu tiên từ trên xuống, ghi chú lại lỗi sai "
        "và làm bài kiểm tra sau khi ôn để hệ thống cập nhật lại lộ trình."
    )
    dien_giai_uu_tien = (
        "Các kiến thức ưu tiên hàng đầu hiện tại: " + "; ".join(top_3) + "."
        if top_3
        else "Chưa có kiến thức trong danh sách ưu tiên."
    )

    return {
        "loi_gioi_thieu": loi_gioi_thieu,
        "giai_thich_ke_hoach": giai_thich_ke_hoach,
        "huong_dan_hoc_tap": huong_dan_hoc_tap,
        "dien_giai_uu_tien": dien_giai_uu_tien,
    }


def _tao_giai_thich_bang_ai(
    ma_hoc_sinh,
    tom_tat_ho_so,
    danh_sach_uu_tien,
    lich_ngay,
    kien_thuc_chua_xep_lich,
    so_ngay_con_lai,
    su_dung_ai=True,
):
    mac_dinh = _tao_giai_thich_mac_dinh(
        ma_hoc_sinh,
        tom_tat_ho_so,
        danh_sach_uu_tien,
        lich_ngay,
        kien_thuc_chua_xep_lich,
        so_ngay_con_lai,
    )

    if not su_dung_ai:
        return mac_dinh, {
            "su_dung_ai": False,
            "hoat_dong": False,
            "nguon": "he_thong_mac_dinh",
            "thong_bao": "AI đang tắt theo cấu hình yêu cầu.",
        }

    trang_thai = kiem_tra_ollama()
    if not trang_thai.get("hoat_dong") or not trang_thai.get("model_da_cai"):
        return mac_dinh, {
            "su_dung_ai": True,
            "hoat_dong": False,
            "nguon": "fallback_he_thong",
            "thong_bao": trang_thai.get("thong_bao", "Ollama không sẵn sàng."),
        }

    du_lieu_tom_tat = {
        "ma_hoc_sinh": ma_hoc_sinh,
        "so_ngay_con_lai": so_ngay_con_lai,
        "so_buoi_hoc": len(lich_ngay),
        "tom_tat_ho_so": tom_tat_ho_so,
        "top_kien_thuc_uu_tien": [
            {
                "ten_kien_thuc": x.get("ten_kien_thuc"),
                "muc_do_hien_tai": x.get("muc_do_hien_tai"),
                "diem_uu_tien": x.get("diem_uu_tien"),
                "giai_thich": x["phan_tich_uu_tien"]["giai_thich_uu_tien"],
            }
            for x in danh_sach_uu_tien[:5]
        ],
        "so_kien_thuc_chua_xep_lich": len(kien_thuc_chua_xep_lich),
    }

    system_prompt = (
        "Bạn là trợ lý giải thích kế hoạch ôn tập cho học sinh lớp 9. "
        "Chỉ giải thích dựa trên JSON được cung cấp, KHÔNG thay đổi điểm ưu tiên, thời lượng hay lịch học. "
        "Trả về duy nhất 1 JSON object hợp lệ có đúng 4 khóa chuỗi: "
        "loi_gioi_thieu, giai_thich_ke_hoach, huong_dan_hoc_tap, dien_giai_uu_tien."
    )
    user_prompt = json.dumps(du_lieu_tom_tat, ensure_ascii=False)

    try:
        phan_hoi = hoi_ollama(
            noi_dung=user_prompt,
            system_prompt=system_prompt,
            temperature=0.2,
            num_predict=512,
        )
        bat_dau = phan_hoi.find("{")
        ket_thuc = phan_hoi.rfind("}")
        if bat_dau == -1 or ket_thuc == -1 or ket_thuc <= bat_dau:
            raise ValueError("AI không trả về JSON hợp lệ.")

        du_lieu_ai = json.loads(phan_hoi[bat_dau : ket_thuc + 1])
        cac_khoa = (
            "loi_gioi_thieu",
            "giai_thich_ke_hoach",
            "huong_dan_hoc_tap",
            "dien_giai_uu_tien",
        )
        if not all(
            isinstance(du_lieu_ai.get(k), str) and du_lieu_ai[k].strip()
            for k in cac_khoa
        ):
            raise ValueError("JSON từ AI thiếu trường giải thích hợp lệ.")

        ket_qua_ai = {k: du_lieu_ai[k].strip() for k in cac_khoa}
        return ket_qua_ai, {
            "su_dung_ai": True,
            "hoat_dong": True,
            "nguon": "ollama_qwen3",
            "model": trang_thai.get("model"),
        }
    except Exception as e:
        return mac_dinh, {
            "su_dung_ai": True,
            "hoat_dong": False,
            "nguon": "fallback_he_thong",
            "thong_bao": f"Fallback do lỗi AI: {e}",
        }


def _luu_lo_trinh_vao_sqlite(
    ma_hoc_sinh,
    ngay_thi_str,
    mon,
    phan_mon,
    so_phut_moi_ngay,
    cac_thu_chuan,
    thoi_luong_phien_phut,
    nguon_de_cuong,
    danh_sach_id_toan_cuc,
    tom_tat_ho_so,
    ke_hoach_day_du,
    ly_do_tao="tao_moi",
    duong_dan_co_so_du_lieu=None,
):
    khoi_tao_bang_lo_trinh(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)
    thoi_diem = _thoi_gian_hien_tai()
    ma_lo_trinh = uuid.uuid4().hex

    try:
        ket_noi.execute("BEGIN IMMEDIATE")

        ket_noi.execute(
            """
            INSERT INTO hoc_sinh (ma_hoc_sinh, ngay_tao, cap_nhat_luc)
            VALUES (?, ?, ?)
            ON CONFLICT(ma_hoc_sinh) DO UPDATE SET
                cap_nhat_luc = excluded.cap_nhat_luc
            """,
            (ma_hoc_sinh, thoi_diem, thoi_diem),
        )

        dong_hien_tai = ket_noi.execute(
            """
            SELECT ma_lo_trinh
            FROM lo_trinh_on_tap
            WHERE ma_hoc_sinh = ? AND trang_thai = 'hien_tai'
            LIMIT 1
            """,
            (ma_hoc_sinh,),
        ).fetchone()
        ma_lo_trinh_truoc = dong_hien_tai["ma_lo_trinh"] if dong_hien_tai else None

        dong_max_pb = ket_noi.execute(
            """
            SELECT COALESCE(MAX(phien_ban), 0) AS max_pb
            FROM lo_trinh_on_tap
            WHERE ma_hoc_sinh = ?
            """,
            (ma_hoc_sinh,),
        ).fetchone()
        phien_ban_moi = int(dong_max_pb["max_pb"]) + 1

        ket_noi.execute(
            """
            UPDATE lo_trinh_on_tap
            SET trang_thai = 'da_thay_the', ngay_cap_nhat = ?
            WHERE ma_hoc_sinh = ? AND trang_thai = 'hien_tai'
            """,
            (thoi_diem, ma_hoc_sinh),
        )

        ke_hoach_luu = dict(ke_hoach_day_du)
        ke_hoach_luu["ma_lo_trinh"] = ma_lo_trinh
        ke_hoach_luu["phien_ban"] = phien_ban_moi
        ke_hoach_luu["trang_thai"] = "hien_tai"
        ke_hoach_luu["ma_lo_trinh_truoc"] = ma_lo_trinh_truoc
        ke_hoach_luu["ngay_tao"] = thoi_diem

        ket_noi.execute(
            """
            INSERT INTO lo_trinh_on_tap (
                ma_lo_trinh, ma_hoc_sinh, phien_ban, trang_thai,
                ngay_tao, ngay_cap_nhat, ngay_thi, mon, phan_mon,
                so_phut_moi_ngay, cac_thu_hoc_json, thoi_luong_phien_phut,
                nguon_de_cuong, danh_sach_id_toan_cuc_json,
                tom_tat_ho_so_json, ke_hoach_json, ly_do_tao, ma_lo_trinh_truoc
            )
            VALUES (?, ?, ?, 'hien_tai', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ma_lo_trinh,
                ma_hoc_sinh,
                phien_ban_moi,
                thoi_diem,
                thoi_diem,
                ngay_thi_str,
                mon,
                phan_mon,
                so_phut_moi_ngay,
                json.dumps(cac_thu_chuan, ensure_ascii=False),
                thoi_luong_phien_phut,
                nguon_de_cuong,
                json.dumps(danh_sach_id_toan_cuc, ensure_ascii=False),
                json.dumps(tom_tat_ho_so, ensure_ascii=False),
                json.dumps(ke_hoach_luu, ensure_ascii=False),
                ly_do_tao,
                ma_lo_trinh_truoc,
            ),
        )
        ket_noi.commit()
        return ke_hoach_luu
    except Exception:
        if ket_noi.in_transaction:
            ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def tao_lo_trinh_on_tap(
    ma_hoc_sinh,
    ngay_thi,
    so_phut_moi_ngay,
    cac_thu_hoc,
    van_ban_de_cuong=None,
    danh_sach_id_toan_cuc=None,
    ket_qua_doi_sanh=None,
    mon=None,
    phan_mon=None,
    thoi_luong_phien_phut=None,
    top_k_moi_doan=3,
    trong_so=None,
    su_dung_ai=True,
    ngay_bat_dau=None,
    ly_do_tao="tao_moi",
    danh_sach_kien_thuc_db=None,
    ham_phan_tich_de_cuong=None,
    duong_dan_co_so_du_lieu=None,
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)

    if type(so_phut_moi_ngay) is not int or not (10 <= so_phut_moi_ngay <= 600):
        raise ValueError("so_phut_moi_ngay phải là số nguyên từ 10 đến 600 phút.")

    if thoi_luong_phien_phut is None:
        thoi_luong_phien_phut = min(30, so_phut_moi_ngay)
    elif type(thoi_luong_phien_phut) is not int or not (
        THOI_LUONG_TOI_THIEU_PHUT <= thoi_luong_phien_phut <= so_phut_moi_ngay
    ):
        raise ValueError(
            f"thoi_luong_phien_phut phải là số nguyên từ {THOI_LUONG_TOI_THIEU_PHUT} đến {so_phut_moi_ngay}."
        )

    ngay_thi_date = kiem_tra_ngay_iso(ngay_thi, "ngay_thi")
    if ngay_bat_dau is None:
        ngay_bat_dau_date = date.today()
    elif isinstance(ngay_bat_dau, date):
        ngay_bat_dau_date = ngay_bat_dau
    else:
        ngay_bat_dau_date = kiem_tra_ngay_iso(ngay_bat_dau, "ngay_bat_dau")

    cac_thu_so, cac_thu_chuan = chuan_hoa_cac_thu_hoc(cac_thu_hoc)
    danh_sach_ngay_hoc = tao_danh_sach_ngay_hoc(
        ngay_bat_dau_date, ngay_thi_date, cac_thu_so
    )
    so_ngay_con_lai = (ngay_thi_date - ngay_bat_dau_date).days

    if danh_sach_kien_thuc_db is None:
        danh_sach_kien_thuc_db = lay_danh_sach_kien_thuc()

    dau_vao_de_cuong = _chuan_bi_danh_sach_kien_thuc_dau_vao(
        van_ban_de_cuong=van_ban_de_cuong,
        danh_sach_id_toan_cuc=danh_sach_id_toan_cuc,
        ket_qua_doi_sanh=ket_qua_doi_sanh,
        mon=mon,
        phan_mon=phan_mon,
        top_k_moi_doan=top_k_moi_doan,
        danh_sach_kien_thuc_db=danh_sach_kien_thuc_db,
        ham_phan_tich_de_cuong=ham_phan_tich_de_cuong,
    )

    ho_so = lay_ho_so_knowledge(
        ma_hoc_sinh=ma_hoc_sinh,
        danh_sach_kien_thuc=danh_sach_kien_thuc_db,
        mon=dau_vao_de_cuong["mon"],
        phan_mon=dau_vao_de_cuong["phan_mon"],
        duong_dan_co_so_du_lieu=duong_dan_co_so_du_lieu,
    )
    bang_ho_so = {
        item["id_toan_cuc"]: item for item in ho_so["danh_sach_kien_thuc"]
    }

    danh_sach_ket_hop = []
    tom_tat_ho_so = {
        "tong_so_kien_thuc": 0,
        "chua_nam_vung": 0,
        "dang_cung_co": 0,
        "chua_du_du_lieu": 0,
        "chua_danh_gia": 0,
        "da_nam_vung": 0,
    }

    max_tan_suat = max(
        (int(x.get("so_lan_duoc_tim_thay") or 1) for x in dau_vao_de_cuong["danh_sach_match"]),
        default=1,
    )

    for kien_thuc_match in dau_vao_de_cuong["danh_sach_match"]:
        ma_id = kien_thuc_match["id_toan_cuc"]
        kt_ho_so = bang_ho_so.get(ma_id)
        if kt_ho_so is None:
            continue

        muc_do = kt_ho_so.get("muc_do", "chua_danh_gia")
        thong_tin_nhom = NHOM_TRANG_THAI_KHOANG_TRONG.get(
            muc_do,
            {
                "phan_loai": "chua_danh_gia",
                "hanh_dong": "Cần kiểm tra lại trạng thái kiến thức.",
            },
        )

        ban_ghi = dict(kien_thuc_match)
        ban_ghi.update(
            {
                "muc_do_hien_tai": muc_do,
                "phan_loai_khoang_trong": thong_tin_nhom["phan_loai"],
                "hanh_dong_de_xuat": thong_tin_nhom["hanh_dong"],
                "so_lan_tra_loi": kt_ho_so.get("so_lan_tra_loi", 0),
                "so_cau_hoi_khac_nhau": kt_ho_so.get("so_cau_hoi_khac_nhau", 0),
                "so_cau_dung": kt_ho_so.get("so_cau_dung", 0),
                "ty_le_dung": kt_ho_so.get("ty_le_dung"),
                "do_tin_cay_knowledge": kt_ho_so.get("do_tin_cay", 0),
                "lan_lam_gan_nhat": kt_ho_so.get("lan_lam_gan_nhat"),
            }
        )

        phan_tich_uu_tien = tinh_diem_uu_tien_kien_thuc(
            ban_ghi,
            so_ngay_con_lai=so_ngay_con_lai,
            max_tan_suat=max_tan_suat,
            trong_so=trong_so,
        )
        ban_ghi["diem_uu_tien"] = phan_tich_uu_tien["diem_uu_tien"]
        ban_ghi["phan_tich_uu_tien"] = phan_tich_uu_tien

        danh_sach_ket_hop.append(ban_ghi)
        tom_tat_ho_so["tong_so_kien_thuc"] += 1
        if muc_do in tom_tat_ho_so:
            tom_tat_ho_so[muc_do] += 1

    if not danh_sach_ket_hop:
        raise ValueError("Không có kiến thức hợp lệ để lập lộ trình ôn tập.")

    danh_sach_ket_hop.sort(
        key=lambda x: (
            -x["diem_uu_tien"],
            -(x.get("so_lan_duoc_tim_thay") or 1),
            x.get("ten_kien_thuc") or "",
        )
    )

    lich_ngay, kien_thuc_chua_xep_lich = _xep_lich_theo_ngay(
        danh_sach_ket_hop,
        danh_sach_ngay_hoc,
        so_phut_moi_ngay,
        thoi_luong_phien_phut,
    )

    giai_thich, trang_thai_ai = _tao_giai_thich_bang_ai(
        ma_hoc_sinh,
        tom_tat_ho_so,
        danh_sach_ket_hop,
        lich_ngay,
        kien_thuc_chua_xep_lich,
        so_ngay_con_lai,
        su_dung_ai=su_dung_ai,
    )

    tong_phut_kha_dung = len(danh_sach_ngay_hoc) * so_phut_moi_ngay
    tong_phut_da_xep = sum(ngay["tong_phut_da_xep"] for ngay in lich_ngay)

    ke_hoach_day_du = {
        "thanh_cong": True,
        "ma_hoc_sinh": ma_hoc_sinh,
        "ly_do_tao": ly_do_tao,
        "thong_tin_lich_hoc": {
            "ngay_bat_dau": ngay_bat_dau_date.isoformat(),
            "ngay_thi": ngay_thi_date.isoformat(),
            "so_ngay_con_lai": so_ngay_con_lai,
            "so_buoi_hoc": len(danh_sach_ngay_hoc),
            "so_phut_moi_ngay": so_phut_moi_ngay,
            "thoi_luong_phien_phut": thoi_luong_phien_phut,
            "cac_thu_hoc": cac_thu_chuan,
            "tong_phut_kha_dung": tong_phut_kha_dung,
            "tong_phut_da_xep": tong_phut_da_xep,
        },
        "pham_vi_on_tap": {
            "mon": dau_vao_de_cuong["mon"],
            "phan_mon": dau_vao_de_cuong["phan_mon"],
            "nguon_de_cuong": dau_vao_de_cuong["nguon_de_cuong"],
            "danh_sach_id_toan_cuc": dau_vao_de_cuong["danh_sach_id_toan_cuc"],
        },
        "tom_tat_ho_so": tom_tat_ho_so,
        "danh_sach_uu_tien": [
            {
                "id_toan_cuc": x["id_toan_cuc"],
                "ten_kien_thuc": x.get("ten_kien_thuc"),
                "mon": x.get("mon"),
                "phan_mon": x.get("phan_mon"),
                "muc_do_hien_tai": x["muc_do_hien_tai"],
                "phan_loai_khoang_trong": x["phan_loai_khoang_trong"],
                "ty_le_dung": x.get("ty_le_dung"),
                "do_tin_cay_knowledge": x.get("do_tin_cay_knowledge"),
                "diem_hybrid": x.get("diem_hybrid"),
                "so_lan_duoc_tim_thay": x.get("so_lan_duoc_tim_thay"),
                "diem_uu_tien": x["diem_uu_tien"],
                "phan_tich_uu_tien": x["phan_tich_uu_tien"],
            }
            for x in danh_sach_ket_hop
        ],
        "lich_hoc_theo_ngay": lich_ngay,
        "kien_thuc_chua_xep_lich": kien_thuc_chua_xep_lich,
        "giai_thich_ai": giai_thich,
        "trang_thai_ai": trang_thai_ai,
    }

    return _luu_lo_trinh_vao_sqlite(
        ma_hoc_sinh=ma_hoc_sinh,
        ngay_thi_str=ngay_thi_date.isoformat(),
        mon=dau_vao_de_cuong["mon"],
        phan_mon=dau_vao_de_cuong["phan_mon"],
        so_phut_moi_ngay=so_phut_moi_ngay,
        cac_thu_chuan=cac_thu_chuan,
        thoi_luong_phien_phut=thoi_luong_phien_phut,
        nguon_de_cuong=dau_vao_de_cuong["nguon_de_cuong"],
        danh_sach_id_toan_cuc=dau_vao_de_cuong["danh_sach_id_toan_cuc"],
        tom_tat_ho_so=tom_tat_ho_so,
        ke_hoach_day_du=ke_hoach_day_du,
        ly_do_tao=ly_do_tao,
        duong_dan_co_so_du_lieu=duong_dan_co_so_du_lieu,
    )


def lay_lo_trinh_hien_tai(
    ma_hoc_sinh,
    bao_gom_lich_su=True,
    mon=None,
    phan_mon=None,
    duong_dan_co_so_du_lieu=None,
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)
    mon_loc, phan_mon_loc = _chuan_hoa_bo_loc(mon, phan_mon)
    khoi_tao_bang_lo_trinh(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)

    try:
        dong_hien_tai = ket_noi.execute(
            """
            SELECT *
            FROM lo_trinh_on_tap
            WHERE ma_hoc_sinh = ? AND trang_thai = 'hien_tai'
            LIMIT 1
            """,
            (ma_hoc_sinh,),
        ).fetchone()

        if dong_hien_tai is None:
            return None

        if mon_loc is not None and dong_hien_tai["mon"] != mon_loc:
            return None

        if phan_mon_loc is not None and dong_hien_tai["phan_mon"] != phan_mon_loc:
            return None

        ke_hoach = json.loads(dong_hien_tai["ke_hoach_json"])
        ke_hoach["trang_thai"] = dong_hien_tai["trang_thai"]
        ke_hoach["phien_ban"] = dong_hien_tai["phien_ban"]

        if bao_gom_lich_su:
            cac_dong_lich_su = ket_noi.execute(
                """
                SELECT ma_lo_trinh, phien_ban, trang_thai, ngay_tao, ngay_cap_nhat,
                       ngay_thi, ly_do_tao, ma_lo_trinh_truoc, tom_tat_ho_so_json
                FROM lo_trinh_on_tap
                WHERE ma_hoc_sinh = ?
                ORDER BY phien_ban DESC
                """,
                (ma_hoc_sinh,),
            ).fetchall()

            ke_hoach["lich_su_lo_trinh"] = [
                {
                    "ma_lo_trinh": d["ma_lo_trinh"],
                    "phien_ban": d["phien_ban"],
                    "trang_thai": d["trang_thai"],
                    "ngay_tao": d["ngay_tao"],
                    "ngay_cap_nhat": d["ngay_cap_nhat"],
                    "ngay_thi": d["ngay_thi"],
                    "ly_do_tao": d["ly_do_tao"],
                    "ma_lo_trinh_truoc": d["ma_lo_trinh_truoc"],
                    "tom_tat_ho_so": json.loads(d["tom_tat_ho_so_json"]),
                }
                for d in cac_dong_lich_su
            ]

        return ke_hoach
    finally:
        ket_noi.close()


def dieu_chinh_lo_trinh(
    ma_hoc_sinh,
    ngay_thi=None,
    so_phut_moi_ngay=None,
    cac_thu_hoc=None,
    thoi_luong_phien_phut=None,
    trong_so=None,
    su_dung_ai=True,
    ngay_bat_dau=None,
    ly_do_tao="dieu_chinh_sau_kiem_tra",
    danh_sach_kien_thuc_db=None,
    duong_dan_co_so_du_lieu=None,
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)
    khoi_tao_bang_lo_trinh(duong_dan_co_so_du_lieu)
    ket_noi = _ket_noi_co_so_du_lieu(duong_dan_co_so_du_lieu)

    try:
        dong_hien_tai = ket_noi.execute(
            """
            SELECT *
            FROM lo_trinh_on_tap
            WHERE ma_hoc_sinh = ? AND trang_thai = 'hien_tai'
            LIMIT 1
            """,
            (ma_hoc_sinh,),
        ).fetchone()
    finally:
        ket_noi.close()

    if dong_hien_tai is None:
        raise LookupError(f"Học sinh {ma_hoc_sinh} chưa có lộ trình ôn tập hiện tại để điều chỉnh.")

    danh_sach_id_cu = json.loads(dong_hien_tai["danh_sach_id_toan_cuc_json"])
    cac_thu_cu = json.loads(dong_hien_tai["cac_thu_hoc_json"])
    ke_hoach_cu = json.loads(dong_hien_tai["ke_hoach_json"])

    # Giữ nguyên điểm hybrid/tần suất đã đối sánh trước đó nếu có để không chạy lại BGE-M3
    ket_qua_doi_sanh_cu = ke_hoach_cu.get("danh_sach_uu_tien")

    return tao_lo_trinh_on_tap(
        ma_hoc_sinh=ma_hoc_sinh,
        ngay_thi=ngay_thi or dong_hien_tai["ngay_thi"],
        so_phut_moi_ngay=(
            so_phut_moi_ngay
            if so_phut_moi_ngay is not None
            else int(dong_hien_tai["so_phut_moi_ngay"])
        ),
        cac_thu_hoc=cac_thu_hoc if cac_thu_hoc is not None else cac_thu_cu,
        danh_sach_id_toan_cuc=danh_sach_id_cu,
        ket_qua_doi_sanh=ket_qua_doi_sanh_cu,
        mon=dong_hien_tai["mon"],
        phan_mon=dong_hien_tai["phan_mon"],
        thoi_luong_phien_phut=(
            thoi_luong_phien_phut
            if thoi_luong_phien_phut is not None
            else int(dong_hien_tai["thoi_luong_phien_phut"])
        ),
        trong_so=trong_so,
        su_dung_ai=su_dung_ai,
        ngay_bat_dau=ngay_bat_dau,
        ly_do_tao=ly_do_tao,
        danh_sach_kien_thuc_db=danh_sach_kien_thuc_db,
        duong_dan_co_so_du_lieu=duong_dan_co_so_du_lieu,
    )
