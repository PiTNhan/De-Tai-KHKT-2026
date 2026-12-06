import json
import random

try:
    from .AI_Service import hoi_ollama, kiem_tra_ollama
    from .Database_reader import lay_danh_sach_kien_thuc
    from .Knowledge_Assessor import (
        cham_bai,
        tai_ngan_hang_cau_hoi,
        tao_khoa_tham_chieu,
    )
    from .Knowledge_Exam_Manager import (
        lay_phien_kiem_tra,
        luu_ket_qua_phien,
        tao_phien_kiem_tra,
    )
    from .Knowledge_Profile import (
        SO_CAU_HOI_TOI_THIEU,
        _chuan_hoa_ma_hoc_sinh,
        lay_ho_so_knowledge,
    )
except ImportError:
    from services.AI_Service import hoi_ollama, kiem_tra_ollama
    from services.Database_reader import lay_danh_sach_kien_thuc
    from services.Knowledge_Assessor import (
        cham_bai,
        tai_ngan_hang_cau_hoi,
        tao_khoa_tham_chieu,
    )
    from services.Knowledge_Exam_Manager import (
        lay_phien_kiem_tra,
        luu_ket_qua_phien,
        tao_phien_kiem_tra,
    )
    from services.Knowledge_Profile import (
        SO_CAU_HOI_TOI_THIEU,
        _chuan_hoa_ma_hoc_sinh,
        lay_ho_so_knowledge,
    )


def _la_cau_hoi_da_kiem_duyet(cau):
    trang_thai = cau.get("trang_thai_kiem_duyet")
    if trang_thai is None:
        return True
    return trang_thai == "da_kiem_duyet"


def tao_bai_danh_gia_ban_dau(
    ma_hoc_sinh,
    danh_sach_id_toan_cuc,
    mon=None,
    phan_mon=None,
    so_cau_moi_kien_thuc=SO_CAU_HOI_TOI_THIEU,
    tong_so_cau_toi_da=30,
    seed=None,
    danh_sach_kien_thuc_db=None,
    ngan_hang_cau_hoi=None,
    duong_dan_db_phien=None,
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)

    if not isinstance(danh_sach_id_toan_cuc, list) or not danh_sach_id_toan_cuc:
        raise ValueError("danh_sach_id_toan_cuc phải là danh sách không rỗng.")

    if danh_sach_kien_thuc_db is None:
        danh_sach_kien_thuc_db = lay_danh_sach_kien_thuc()

    bang_db = {
        item["id_toan_cuc"]: item
        for item in danh_sach_kien_thuc_db
        if isinstance(item, dict) and item.get("id_toan_cuc")
    }

    cac_id_sach = []
    for ma_id in danh_sach_id_toan_cuc:
        s_id = str(ma_id or "").strip()
        if not s_id:
            continue
        if s_id not in bang_db:
            raise ValueError(f"Không tìm thấy id_toan_cuc trong cơ sở dữ liệu: {s_id}")
        item_db = bang_db[s_id]
        if mon is not None and item_db.get("mon") != mon:
            raise ValueError(f"Kiến thức {s_id} không thuộc môn {mon}.")
        if phan_mon is not None and item_db.get("phan_mon") != phan_mon:
            raise ValueError(f"Kiến thức {s_id} không thuộc phân môn {phan_mon}.")
        if s_id not in cac_id_sach:
            cac_id_sach.append(s_id)

    if not cac_id_sach:
        raise ValueError("Không có id_toan_cuc hợp lệ để tạo bài đánh giá ban đầu.")

    if ngan_hang_cau_hoi is None:
        ngan_hang_cau_hoi = tai_ngan_hang_cau_hoi()

    bang_khoa_sang_kt = {
        tao_khoa_tham_chieu(bang_db[ma_id]): bang_db[ma_id] for ma_id in cac_id_sach
    }
    cau_theo_id = {ma_id: [] for ma_id in cac_id_sach}

    for cau in ngan_hang_cau_hoi:
        if not isinstance(cau, dict) or not _la_cau_hoi_da_kiem_duyet(cau):
            continue
        if cau.get("loai_cau_hoi") != "trac_nghiem":
            continue
        lua_chon = cau.get("lua_chon")
        dap_an = cau.get("dap_an", "")
        if not isinstance(lua_chon, dict) or dap_an not in lua_chon or len(lua_chon) < 2:
            continue

        id_cau_kt = cau.get("id_toan_cuc")
        if id_cau_kt and id_cau_kt in cau_theo_id:
            cau_theo_id[id_cau_kt].append((cau, bang_db[id_cau_kt]))
            continue

        khoa = tao_khoa_tham_chieu(cau)
        if khoa in bang_khoa_sang_kt:
            kt = bang_khoa_sang_kt[khoa]
            cau_theo_id[kt["id_toan_cuc"]].append((cau, kt))

    bo_chon = random.Random(seed)
    de_noi_bo = []
    de_hien_thi = []
    bao_cao_do_phu = []
    kien_thuc_thieu_cau_hoi = []

    for ma_id in cac_id_sach:
        kt = bang_db[ma_id]
        ds_cau = cau_theo_id[ma_id]
        so_kha_dung = len(ds_cau)
        so_lay = min(so_cau_moi_kien_thuc, so_kha_dung)

        duoc_chon = bo_chon.sample(ds_cau, so_lay) if so_lay > 0 else []
        for cau, item_kt in duoc_chon:
            if len(de_noi_bo) >= tong_so_cau_toi_da:
                break
            de_hien_thi.append(
                {
                    "id_cau_hoi": cau["id_cau_hoi"],
                    "id_toan_cuc": item_kt["id_toan_cuc"],
                    "ten_kien_thuc": item_kt.get("ten_kien_thuc"),
                    "noi_dung": cau["noi_dung"],
                    "lua_chon": cau["lua_chon"],
                    "diem": cau.get("diem", 1),
                }
            )
            ban_ghi = dict(cau)
            ban_ghi["id_toan_cuc"] = item_kt["id_toan_cuc"]
            ban_ghi["ten_kien_thuc"] = item_kt.get("ten_kien_thuc", "")
            de_noi_bo.append(ban_ghi)

        trang_thai_phu = (
            "du_du_lieu"
            if so_kha_dung >= SO_CAU_HOI_TOI_THIEU
            else "thieu_mot_phan"
            if so_kha_dung > 0
            else "chua_co_cau_hoi"
        )
        muc_bao_cao = {
            "id_toan_cuc": ma_id,
            "ten_kien_thuc": kt.get("ten_kien_thuc"),
            "so_cau_kha_dung": so_kha_dung,
            "so_cau_duoc_chon": so_lay,
            "trang_thai_cau_hoi": trang_thai_phu,
        }
        bao_cao_do_phu.append(muc_bao_cao)
        if so_kha_dung < SO_CAU_HOI_TOI_THIEU:
            kien_thuc_thieu_cau_hoi.append(muc_bao_cao)

    if not de_noi_bo:
        return {
            "thanh_cong": False,
            "trang_thai": "thieu_cau_hoi_kiem_duyet",
            "ma_phien": None,
            "ma_hoc_sinh": ma_hoc_sinh,
            "thong_bao": (
                "Ngân hàng câu hỏi chính thức hiện chưa có đủ câu hỏi đã kiểm duyệt "
                "cho các kiến thức trong đề cương này."
            ),
            "de_hien_thi": None,
            "bao_cao_do_phu_cau_hoi": bao_cao_do_phu,
            "kien_thuc_thieu_cau_hoi": kien_thuc_thieu_cau_hoi,
        }

    ma_phien = tao_phien_kiem_tra(
        ma_hoc_sinh,
        de_noi_bo,
        duong_dan=duong_dan_db_phien,
    )

    return {
        "thanh_cong": True,
        "trang_thai": "san_sang",
        "ma_phien": ma_phien,
        "ma_hoc_sinh": ma_hoc_sinh,
        "de_hien_thi": {
            "mon": mon,
            "phan_mon": phan_mon,
            "tong_so_cau": len(de_hien_thi),
            "cau_hoi": de_hien_thi,
        },
        "bao_cao_do_phu_cau_hoi": bao_cao_do_phu,
        "kien_thuc_thieu_cau_hoi": kien_thuc_thieu_cau_hoi,
    }


def _tao_phan_hoi_ai_sau_danh_gia(ket_qua, tom_tat_ho_so_pham_vi, su_dung_ai=True):
    mac_dinh = {
        "nhan_xet_tong_quan": (
            f"Bạn trả lời đúng {ket_qua.get('so_cau_dung', 0)}/{ket_qua.get('tong_so_cau', 0)} câu "
            f"({ket_qua.get('ty_le', 0)}%)."
        ),
        "diem_can_cai_thien": (
            f"Có {tom_tat_ho_so_pham_vi.get('chua_nam_vung', 0)} kiến thức chưa nắm vững và "
            f"{tom_tat_ho_so_pham_vi.get('dang_cung_co', 0)} kiến thức đang củng cố cần ưu tiên ôn tập."
        ),
        "huong_on_tap": (
            "Hãy xem lại giải thích của các câu làm sai, ôn tập khái niệm gốc và làm thêm bài tập củng cố."
        ),
    }

    if not su_dung_ai:
        return mac_dinh, {"su_dung_ai": False, "hoat_dong": False, "nguon": "he_thong_mac_dinh"}

    trang_thai = kiem_tra_ollama()
    if not trang_thai.get("hoat_dong") or not trang_thai.get("model_da_cai"):
        return mac_dinh, {
            "su_dung_ai": True,
            "hoat_dong": False,
            "nguon": "fallback_he_thong",
            "thong_bao": trang_thai.get("thong_bao", "Ollama không sẵn sàng."),
        }

    du_lieu = {
        "tong_so_cau": ket_qua.get("tong_so_cau"),
        "so_cau_dung": ket_qua.get("so_cau_dung"),
        "ty_le": ket_qua.get("ty_le"),
        "ket_qua_theo_kien_thuc": ket_qua.get("ket_qua_theo_kien_thuc", [])[:8],
    }
    system_prompt = (
        "Bạn là trợ lý phản hồi sau bài đánh giá kiến thức lớp 9. "
        "Chỉ dựa trên JSON kết quả đã chấm bằng quy tắc, KHÔNG tự chấm lại hay đổi trạng thái kiến thức. "
        "Trả về duy nhất 1 JSON object có 3 khóa chuỗi: nhan_xet_tong_quan, diem_can_cai_thien, huong_on_tap."
    )
    try:
        phan_hoi = hoi_ollama(
            noi_dung=json.dumps(du_lieu, ensure_ascii=False),
            system_prompt=system_prompt,
            temperature=0.2,
            num_predict=400,
        )
        bat_dau = phan_hoi.find("{")
        ket_thuc = phan_hoi.rfind("}")
        if bat_dau == -1 or ket_thuc == -1 or ket_thuc <= bat_dau:
            raise ValueError("AI không trả về JSON hợp lệ.")
        obj = json.loads(phan_hoi[bat_dau : ket_thuc + 1])
        for k in ("nhan_xet_tong_quan", "diem_can_cai_thien", "huong_on_tap"):
            if not isinstance(obj.get(k), str) or not obj[k].strip():
                raise ValueError(f"Thiếu trường {k}")
        return (
            {k: obj[k].strip() for k in ("nhan_xet_tong_quan", "diem_can_cai_thien", "huong_on_tap")},
            {"su_dung_ai": True, "hoat_dong": True, "nguon": "ollama_qwen3"},
        )
    except Exception as e:
        return mac_dinh, {
            "su_dung_ai": True,
            "hoat_dong": False,
            "nguon": "fallback_he_thong",
            "thong_bao": f"Fallback do lỗi AI: {e}",
        }


def nop_va_phan_tich_danh_gia_ban_dau(
    ma_phien,
    ma_hoc_sinh,
    cau_tra_loi,
    su_dung_ai=True,
    danh_sach_kien_thuc_db=None,
    duong_dan_db_phien=None,
    duong_dan_db_ho_so=None,
):
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)
    phien = lay_phien_kiem_tra(ma_phien, ma_hoc_sinh, duong_dan=duong_dan_db_phien)
    if phien is None:
        raise LookupError("Không tìm thấy phiên đánh giá của học sinh này.")

    # Idempotent: không ghi Knowledge_Profile 2 lần nếu phiên đã chấm
    if phien["trang_thai"] == "da_cham" and phien["ket_qua"] is not None:
        ket_qua = phien["ket_qua"]
    else:
        ket_qua = cham_bai(
            de_noi_bo=phien["de_noi_bo"],
            cau_tra_loi=cau_tra_loi,
            ma_hoc_sinh=ma_hoc_sinh,
            ma_phien=ma_phien,
        )
        ket_qua = luu_ket_qua_phien(
            ma_phien,
            ma_hoc_sinh,
            ket_qua,
            duong_dan=duong_dan_db_phien,
        )

    cac_id_pham_vi = sorted(
        {
            cau.get("id_toan_cuc")
            for cau in phien["de_noi_bo"]
            if cau.get("id_toan_cuc")
        }
    )

    ho_so = lay_ho_so_knowledge(
        ma_hoc_sinh=ma_hoc_sinh,
        danh_sach_kien_thuc=danh_sach_kien_thuc_db,
        duong_dan_co_so_du_lieu=duong_dan_db_ho_so,
    )
    bang_ho_so = {
        x["id_toan_cuc"]: x for x in ho_so.get("danh_sach_kien_thuc", [])
    }

    phan_loai_kien_thuc = []
    tom_tat = {
        "chua_nam_vung": 0,
        "dang_cung_co": 0,
        "da_nam_vung": 0,
        "chua_du_du_lieu": 0,
        "chua_danh_gia": 0,
    }
    for ma_id in cac_id_pham_vi:
        kt = bang_ho_so.get(ma_id)
        if kt:
            muc_do = kt.get("muc_do", "chua_danh_gia")
            if muc_do in tom_tat:
                tom_tat[muc_do] += 1
            phan_loai_kien_thuc.append(kt)

    du_du_lieu_tin_cay = (
        len(phan_loai_kien_thuc) > 0
        and tom_tat["chua_du_du_lieu"] == 0
        and tom_tat["chua_danh_gia"] == 0
    )

    phan_hoi_ai, trang_thai_ai = _tao_phan_hoi_ai_sau_danh_gia(
        ket_qua, tom_tat, su_dung_ai=su_dung_ai
    )

    return {
        "thanh_cong": True,
        "ma_phien": ma_phien,
        "ma_hoc_sinh": ma_hoc_sinh,
        "ket_qua": ket_qua,
        "tom_tat_phan_loai": tom_tat,
        "phan_loai_kien_thuc": phan_loai_kien_thuc,
        "du_du_lieu_tin_cay": du_du_lieu_tin_cay,
        "phan_hoi_ai": phan_hoi_ai,
        "trang_thai_ai": trang_thai_ai,
    }
