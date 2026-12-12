import hashlib
import json
import random
from pathlib import Path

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
        _chuan_hoa_ma_hoc_sinh,
        lay_ho_so_knowledge,
    )
    from .Personalized_Planner import lay_lo_trinh_hien_tai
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
        _chuan_hoa_ma_hoc_sinh,
        lay_ho_so_knowledge,
    )
    from services.Personalized_Planner import lay_lo_trinh_hien_tai


SO_CAU_TOI_THIEU_MAC_DINH = 20
SO_CAU_TOI_DA_MAC_DINH = 25

TRONG_SO_MUC_DO = {
    "chua_nam_vung": 4,
    "dang_cung_co": 3,
    "chua_du_du_lieu": 2,
    "chua_danh_gia": 2,
    "da_nam_vung": 1,
}

GIOI_HAN_CAU_MOI_KIEN_THUC = {
    "chua_nam_vung": 4,
    "dang_cung_co": 3,
    "chua_du_du_lieu": 3,
    "chua_danh_gia": 3,
    "da_nam_vung": 2,
}


def _la_cau_hoi_duoc_su_dung(cau):
    trang_thai = cau.get("trang_thai_kiem_duyet")
    return trang_thai in (
        None,
        "da_kiem_duyet",
        "tu_dong_tao",
        "cho_kiem_duyet",
    )


def _duong_dan_lich_su_cau_hoi():
    return Path(__file__).resolve().parents[1] / "data" / "student_question_history.json"


def _tai_lich_su_cau_hoi(ma_hoc_sinh):
    path = _duong_dan_lich_su_cau_hoi()

    if not path.exists():
        return []

    try:
        with open(path, "r", encoding="utf-8") as f:
            du_lieu = json.load(f)

        ds = du_lieu.get(str(ma_hoc_sinh), [])
        return [str(x) for x in ds] if isinstance(ds, list) else []

    except (OSError, json.JSONDecodeError):
        return []


def _luu_lich_su_cau_hoi(ma_hoc_sinh, danh_sach_id):
    path = _duong_dan_lich_su_cau_hoi()
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with open(path, "r", encoding="utf-8") as f:
            du_lieu = json.load(f)

        if not isinstance(du_lieu, dict):
            du_lieu = {}

    except (FileNotFoundError, json.JSONDecodeError):
        du_lieu = {}

    khoa = str(ma_hoc_sinh)
    lich_su = [str(x) for x in du_lieu.get(khoa, []) if x]
    da_co = set(lich_su)

    for ma_id in danh_sach_id:
        ma_id = str(ma_id)

        if ma_id and ma_id not in da_co:
            lich_su.append(ma_id)
            da_co.add(ma_id)

    du_lieu[khoa] = lich_su

    tep_tam = path.with_suffix(".tmp")

    with open(tep_tam, "w", encoding="utf-8") as f:
        json.dump(du_lieu, f, ensure_ascii=False, indent=2)

    tep_tam.replace(path)


def _tai_tat_ca_ngan_hang_cau_hoi(ngan_hang_cau_hoi=None):
    if ngan_hang_cau_hoi is not None:
        return list(ngan_hang_cau_hoi)

    ket_qua = []
    da_co_id = set()

    try:
        chinh = tai_ngan_hang_cau_hoi()
    except FileNotFoundError:
        chinh = []

    for cau in chinh:
        if isinstance(cau, dict):
            ma = str(cau.get("id_cau_hoi", "")).strip()
            if ma and ma not in da_co_id:
                da_co_id.add(ma)
                ban_ghi = dict(cau)
                ban_ghi.setdefault("nguon_cau_hoi", "ngan_hang_chinh")
                ket_qua.append(ban_ghi)

    draft_path = Path(__file__).resolve().parents[1] / "data" / "question_bank_draft_v6.json"
    if draft_path.exists():
        try:
            with open(draft_path, "r", encoding="utf-8") as f:
                du_lieu_draft = json.load(f)
            for cau in du_lieu_draft.get("questions", []):
                if isinstance(cau, dict):
                    ma = str(cau.get("id_cau_hoi", "")).strip()
                    if ma and ma not in da_co_id:
                        da_co_id.add(ma)
                        ban_ghi = dict(cau)
                        ban_ghi.setdefault("nguon_cau_hoi", "ngan_hang_bo_sung")
                        ket_qua.append(ban_ghi)
        except (OSError, json.JSONDecodeError):
            pass

    return ket_qua


def _chuan_hoa_bo_loc_mon(mon, phan_mon):
    if mon in ("Vật lí", "Hóa học", "Sinh học"):
        return "KHTN", mon
    return mon, phan_mon


def _rut_gon_van_ban(text, gioi_han=220):
    sach = " ".join(str(text or "").split())
    if len(sach) <= gioi_han:
        return sach
    cat = sach[:gioi_han].rsplit(" ", 1)[0].strip()
    return f"{cat}..." if cat else f"{sach[:gioi_han]}..."


def _lay_chuoi_bieu_thuc(kt):
    for key in ("bieu_thuc", "cong_thuc", "phuong_trinh"):
        val = kt.get(key)
        if isinstance(val, list):
            val = "; ".join(str(x).strip() for x in val if str(x).strip())
        elif val is not None:
            val = str(val).strip()
        if val:
            return val
    return ""


def _phan_bo_so_cau_theo_uu_tien(ds_kien_thuc_uu_tien, tong_so_cau):
    """Phân bổ đều và có trọng số tổng cộng `tong_so_cau` (20-25 câu) theo các phần kiến thức."""
    if not ds_kien_thuc_uu_tien:
        return {}

    phan_bo = {item["id_toan_cuc"]: 0 for item in ds_kien_thuc_uu_tien}
    so_luong_da_chon = 0

    # Vòng 1: Đảm bảo mỗi phần kiến thức ưu tiên có ít nhất 1 câu (tối đa tong_so_cau phần)
    for item in ds_kien_thuc_uu_tien:
        if so_luong_da_chon >= tong_so_cau:
            break
        phan_bo[item["id_toan_cuc"]] += 1
        so_luong_da_chon += 1

    # Vòng 2: Phân bổ thêm theo trọng số mức độ cá nhân hóa
    vong = 0
    while so_luong_da_chon < tong_so_cau and vong < 20:
        co_them = False
        vong += 1
        for item in ds_kien_thuc_uu_tien:
            if so_luong_da_chon >= tong_so_cau:
                break
            ma_id = item["id_toan_cuc"]
            muc_do = item.get("muc_do_hien_tai", "chua_danh_gia")
            gioi_han = GIOI_HAN_CAU_MOI_KIEN_THUC.get(muc_do, 3)
            if phan_bo[ma_id] < gioi_han:
                phan_bo[ma_id] += 1
                so_luong_da_chon += 1
                co_them = True
        if not co_them:
            break

    # Vòng 3 (fallback khi số phần kiến thức ít hơn nhiều so với 20-25 câu)
    while so_luong_da_chon < tong_so_cau:
        for item in ds_kien_thuc_uu_tien:
            if so_luong_da_chon >= tong_so_cau:
                break
            phan_bo[item["id_toan_cuc"]] += 1
            so_luong_da_chon += 1

    return phan_bo


def _tao_cau_hoi_ai_ollama(item_kt, stt_mau, bo_chon):
    ten = str(item_kt.get("ten_kien_thuc") or "").strip()
    noi_dung = str(item_kt.get("noi_dung") or "").strip()
    bieu_thuc = _lay_chuoi_bieu_thuc(item_kt)
    if not ten and not noi_dung:
        return None

    ngu_canh = (
        f"Môn: {item_kt.get('mon', '')} {item_kt.get('phan_mon') or ''}\n"
        f"Bài: {item_kt.get('ten_bai', '')}\n"
        f"Kiến thức: {ten}\n"
        f"Nội dung: {_rut_gon_van_ban(noi_dung, 500)}\n"
        + (f"Công thức/Biểu thức: {bieu_thuc}\n" if bieu_thuc else "")
    )

    system_prompt = (
        "Bạn là giáo viên THCS lớp 9. Hãy tạo 1 câu hỏi trắc nghiệm 4 lựa chọn A, B, C, D "
        "bám sát tuyệt đối kiến thức được cung cấp. "
        "Trả về DUY NHẤT 1 JSON object có khóa: noi_dung, lua_chon (object A,B,C,D), "
        "dap_an (1 chữ cái A/B/C/D), giai_thich."
    )
    user_prompt = f"Tạo câu hỏi trắc nghiệm (mẫu #{stt_mau}) cho kiến thức sau:\n{ngu_canh}"

    try:
        phan_hoi = hoi_ollama(
            noi_dung=user_prompt,
            system_prompt=system_prompt,
            temperature=0.35,
            num_predict=420,
        )
        bat_dau = phan_hoi.find("{")
        ket_thuc = phan_hoi.rfind("}")
        if bat_dau == -1 or ket_thuc <= bat_dau:
            return None
        obj = json.loads(phan_hoi[bat_dau : ket_thuc + 1])

        noi_dung_cau = str(obj.get("noi_dung", "")).strip()
        lua_chon_raw = obj.get("lua_chon")
        dap_an = str(obj.get("dap_an", "")).strip().upper()
        if not noi_dung_cau or not isinstance(lua_chon_raw, dict):
            return None

        lua_chon = {
            str(k).strip().upper(): str(v).strip()
            for k, v in lua_chon_raw.items()
        }
        if set(lua_chon) != {"A", "B", "C", "D"} or any(not v for v in lua_chon.values()):
            return None
        if len(set(lua_chon.values())) < 4 or dap_an not in ("A", "B", "C", "D"):
            return None

        # Xáo trộn lại thứ tự A/B/C/D để tránh lệch đáp án đúng
        dap_an_text = lua_chon[dap_an]
        cac_gia_tri = list(lua_chon.values())
        bo_chon.shuffle(cac_gia_tri)
        chu_cai = ["A", "B", "C", "D"]
        lua_chon_moi = {chu_cai[i]: cac_gia_tri[i] for i in range(4)}
        dap_an_moi = chu_cai[cac_gia_tri.index(dap_an_text)]

        ma_hash = hashlib.sha1(
            f"{item_kt['id_toan_cuc']}_{noi_dung_cau}_{stt_mau}".encode("utf-8")
        ).hexdigest()[:12]

        return {
            "id_cau_hoi": f"ai_{ma_hash}",
            "id_toan_cuc": item_kt["id_toan_cuc"],
            "ten_kien_thuc": ten,
            "mon": item_kt.get("mon", ""),
            "phan_mon": item_kt.get("phan_mon"),
            "loai_cau_hoi": "trac_nghiem",
            "noi_dung": noi_dung_cau,
            "lua_chon": lua_chon_moi,
            "dap_an": dap_an_moi,
            "diem": 1,
            "giai_thich": str(obj.get("giai_thich") or noi_dung or ten).strip(),
            "nguon_cau_hoi": "ai_ollama",
            "trang_thai_kiem_duyet": "tu_dong_tao",
        }
    except Exception:
        return None


def _lay_nhieu_ung_vien(item_kt, tat_ca_db, lay_gia_tri_fn, gia_tri_dung, bo_chon, so_luong=3):
    chuan_dung = " ".join(str(gia_tri_dung).split()).lower()
    da_dung = {chuan_dung}

    cung_mon_phan_mon = []
    cung_mon = []
    con_lai = []

    for other in tat_ca_db:
        if not isinstance(other, dict) or other.get("id_toan_cuc") == item_kt.get("id_toan_cuc"):
            continue
        val = lay_gia_tri_fn(other)
        if not val:
            continue
        val_sach = " ".join(str(val).split())
        if val_sach.lower() in da_dung:
            continue

        if other.get("mon") == item_kt.get("mon") and other.get("phan_mon") == item_kt.get("phan_mon"):
            cung_mon_phan_mon.append(val_sach)
        elif other.get("mon") == item_kt.get("mon"):
            cung_mon.append(val_sach)
        else:
            con_lai.append(val_sach)

    bo_chon.shuffle(cung_mon_phan_mon)
    bo_chon.shuffle(cung_mon)
    bo_chon.shuffle(con_lai)

    ket_qua = []
    for ds in (cung_mon_phan_mon, cung_mon, con_lai):
        for v in ds:
            if v.lower() not in da_dung:
                da_dung.add(v.lower())
                ket_qua.append(v)
                if len(ket_qua) >= so_luong:
                    return ket_qua
    return ket_qua


def _tao_cau_hoi_tu_csdl(item_kt, tat_ca_db, stt_mau, bo_chon, tap_id_da_dung):
    ten = str(item_kt.get("ten_kien_thuc") or "Kiến thức").strip()
    noi_dung_goc = str(item_kt.get("noi_dung") or "").strip()
    bieu_thuc = _lay_chuoi_bieu_thuc(item_kt)
    ten_bai = str(item_kt.get("ten_bai") or item_kt.get("ten_chuong") or "").strip()
    mon_hien_thi = " - ".join(
        [x for x in (item_kt.get("mon"), item_kt.get("phan_mon")) if x]
    ) or "Chương trình lớp 9"

    cac_kieu = []
    if noi_dung_goc:
        cac_kieu.append("noi_dung_tu_ten")
        cac_kieu.append("ten_tu_noi_dung")
    if bieu_thuc:
        cac_kieu.append("cong_thuc")
    if ten_bai:
        cac_kieu.append("bai_hoc")
    if not cac_kieu:
        cac_kieu.append("ten_tu_noi_dung")

    kieu = cac_kieu[stt_mau % len(cac_kieu)]
    noi_dung_cau = ""
    dap_an_dung_text = ""
    nhieu = []

    if kieu == "cong_thuc":
        dap_an_dung_text = _rut_gon_van_ban(bieu_thuc, 180)
        nhieu = _lay_nhieu_ung_vien(
            item_kt,
            tat_ca_db,
            lambda x: _rut_gon_van_ban(_lay_chuoi_bieu_thuc(x), 180),
            dap_an_dung_text,
            bo_chon,
        )
        noi_dung_cau = f"[{mon_hien_thi}] Biểu thức / công thức nào sau đây đúng với «{ten}»?"

    if (kieu == "noi_dung_tu_ten" or (kieu == "cong_thuc" and len(nhieu) < 3)) and noi_dung_goc:
        dap_an_dung_text = _rut_gon_van_ban(noi_dung_goc, 220)
        nhieu = _lay_nhieu_ung_vien(
            item_kt,
            tat_ca_db,
            lambda x: _rut_gon_van_ban(x.get("noi_dung", ""), 220),
            dap_an_dung_text,
            bo_chon,
        )
        noi_dung_cau = f"[{mon_hien_thi}] Phát biểu nào sau đây mô tả đúng về «{ten}»?"

    if (kieu == "ten_tu_noi_dung" or len(nhieu) < 3) and noi_dung_goc:
        dap_an_dung_text = ten
        nhieu = _lay_nhieu_ung_vien(
            item_kt,
            tat_ca_db,
            lambda x: str(x.get("ten_kien_thuc") or "").strip(),
            dap_an_dung_text,
            bo_chon,
        )
        noi_dung_cau = (
            f"[{mon_hien_thi}] Nội dung sau đề cập đến đơn vị kiến thức nào?\n\n"
            f"«{_rut_gon_van_ban(noi_dung_goc, 240)}»"
        )

    if (kieu == "bai_hoc" or len(nhieu) < 3) and ten_bai:
        dap_an_dung_text = ten_bai
        nhieu = _lay_nhieu_ung_vien(
            item_kt,
            tat_ca_db,
            lambda x: str(x.get("ten_bai") or x.get("ten_chuong") or "").strip(),
            dap_an_dung_text,
            bo_chon,
        )
        noi_dung_cau = f"[{mon_hien_thi}] Kiến thức «{ten}» thuộc bài học / chủ đề nào sau đây?"

    if len(nhieu) < 3:
        return None

    cac_lua_chon = [dap_an_dung_text] + nhieu[:3]
    bo_chon.shuffle(cac_lua_chon)
    chu_cai = ["A", "B", "C", "D"]
    lua_chon = {chu_cai[i]: cac_lua_chon[i] for i in range(4)}
    dap_an = chu_cai[cac_lua_chon.index(dap_an_dung_text)]

    so_thu_tu = stt_mau
    while True:
        ma_cau = f"auto_{str(item_kt['id_toan_cuc'])[:10]}_{kieu}_{so_thu_tu}"
        if ma_cau not in tap_id_da_dung:
            tap_id_da_dung.add(ma_cau)
            break
        so_thu_tu += 1

    return {
        "id_cau_hoi": ma_cau,
        "id_toan_cuc": item_kt["id_toan_cuc"],
        "ten_kien_thuc": ten,
        "mon": item_kt.get("mon", ""),
        "phan_mon": item_kt.get("phan_mon"),
        "loai_cau_hoi": "trac_nghiem",
        "noi_dung": noi_dung_cau,
        "lua_chon": lua_chon,
        "dap_an": dap_an,
        "diem": 1,
        "giai_thich": noi_dung_goc or f"{ten} ({ten_bai})",
        "nguon_cau_hoi": "tu_dong_csdl",
        "trang_thai_kiem_duyet": "tu_dong_tao",
    }


def tao_bai_danh_gia_ban_dau(
    ma_hoc_sinh,
    danh_sach_id_toan_cuc=None,
    mon=None,
    phan_mon=None,
    so_cau_moi_kien_thuc=3,
    tong_so_cau_toi_da=20,
    seed=None,
    su_dung_lo_trinh=True,
    su_dung_ai=True,
    danh_sach_kien_thuc_db=None,
    ngan_hang_cau_hoi=None,
    duong_dan_db_phien=None,
    duong_dan_db_ho_so=None,
):
    del so_cau_moi_kien_thuc  # Giữ tham số để tương thích ngược với caller cũ
    ma_hoc_sinh = _chuan_hoa_ma_hoc_sinh(ma_hoc_sinh)
    mon_loc, phan_mon_loc = _chuan_hoa_bo_loc_mon(mon, phan_mon)

    if danh_sach_kien_thuc_db is None:
        danh_sach_kien_thuc_db = lay_danh_sach_kien_thuc()

    bang_db = {
        str(item["id_toan_cuc"]): item
        for item in danh_sach_kien_thuc_db
        if isinstance(item, dict) and item.get("id_toan_cuc")
    }

    # Lấy lộ trình cá nhân hóa hiện tại (nếu có) để đồng bộ phần kiến thức ôn tập & mức ưu tiên
    lo_trinh_hien_tai = None
    if su_dung_lo_trinh:
        try:
            lo_trinh_hien_tai = lay_lo_trinh_hien_tai(
                ma_hoc_sinh=ma_hoc_sinh,
                bao_gom_lich_su=False,
                mon=mon_loc,
                phan_mon=phan_mon_loc,
                duong_dan_co_so_du_lieu=duong_dan_db_ho_so,
            )
        except Exception:
            lo_trinh_hien_tai = None

    bang_uu_tien_lo_trinh = {}
    ds_id_tu_lo_trinh = []
    if lo_trinh_hien_tai:
        for uu_tien in lo_trinh_hien_tai.get("danh_sach_uu_tien", []):
            ma_id = str(uu_tien.get("id_toan_cuc") or "").strip()
            if ma_id:
                bang_uu_tien_lo_trinh[ma_id] = uu_tien
                ds_id_tu_lo_trinh.append(ma_id)

    nguon_dau_vao = danh_sach_id_toan_cuc if danh_sach_id_toan_cuc else ds_id_tu_lo_trinh
    if not isinstance(nguon_dau_vao, list) or not nguon_dau_vao:
        raise ValueError(
            "Chưa có danh sách kiến thức từ đề cương hoặc lộ trình cá nhân hóa."
        )

    cac_id_sach = []
    for ma_id in nguon_dau_vao:
        s_id = str(ma_id or "").strip()
        if not s_id or s_id not in bang_db:
            continue
        item_db = bang_db[s_id]
        if mon_loc is not None and item_db.get("mon") != mon_loc:
            continue
        if phan_mon_loc is not None and item_db.get("phan_mon") != phan_mon_loc:
            continue
        if s_id not in cac_id_sach:
            cac_id_sach.append(s_id)

    if not cac_id_sach:
        raise ValueError("Không tìm thấy kiến thức phù hợp với đề cương hoặc lộ trình.")

    # Đọc hồ sơ kiến thức để sắp xếp ưu tiên theo năng lực hiện tại (cá nhân hóa)
    try:
        ho_so = lay_ho_so_knowledge(
            ma_hoc_sinh=ma_hoc_sinh,
            danh_sach_kien_thuc=danh_sach_kien_thuc_db,
            mon=mon_loc,
            phan_mon=phan_mon_loc,
            duong_dan_co_so_du_lieu=duong_dan_db_ho_so,
        )
        bang_ho_so = {
            str(x["id_toan_cuc"]): x
            for x in ho_so.get("danh_sach_kien_thuc", [])
            if x.get("id_toan_cuc")
        }
    except Exception:
        bang_ho_so = {}

    ds_kien_thuc_uu_tien = []
    for idx, ma_id in enumerate(cac_id_sach):
        kt_db = bang_db[ma_id]
        kt_hs = bang_ho_so.get(ma_id, {})
        kt_lt = bang_uu_tien_lo_trinh.get(ma_id, {})
        muc_do = kt_lt.get("muc_do_hien_tai") or kt_hs.get("muc_do") or "chua_danh_gia"
        diem_uu_tien = float(kt_lt.get("diem_uu_tien") or 0.0)
        ds_kien_thuc_uu_tien.append({
            "id_toan_cuc": ma_id,
            "ten_kien_thuc": kt_db.get("ten_kien_thuc"),
            "mon": kt_db.get("mon"),
            "phan_mon": kt_db.get("phan_mon"),
            "muc_do_hien_tai": muc_do,
            "diem_uu_tien": diem_uu_tien,
            "trong_so_muc_do": TRONG_SO_MUC_DO.get(muc_do, 2),
            "thu_tu_goc": idx,
        })

    ds_kien_thuc_uu_tien.sort(
        key=lambda x: (
            -x["trong_so_muc_do"],
            -x["diem_uu_tien"],
            x["thu_tu_goc"],
        )
    )

    # Luôn đảm bảo bài đánh giá nằm trong khoảng 20 - 25 câu hỏi
    so_cau_muc_tieu = max(
        SO_CAU_TOI_THIEU_MAC_DINH,
        min(SO_CAU_TOI_DA_MAC_DINH, int(tong_so_cau_toi_da or SO_CAU_TOI_THIEU_MAC_DINH)),
    )

    ke_hoach_phan_bo = _phan_bo_so_cau_theo_uu_tien(ds_kien_thuc_uu_tien, so_cau_muc_tieu)

    tat_ca_ngan_hang = _tai_tat_ca_ngan_hang_cau_hoi(ngan_hang_cau_hoi)
    id_da_lam = set(_tai_lich_su_cau_hoi(ma_hoc_sinh))

    bang_khoa_sang_kt = {
        tao_khoa_tham_chieu(bang_db[ma_id]): bang_db[ma_id]
        for ma_id in cac_id_sach
    }
    cau_theo_id = {ma_id: [] for ma_id in cac_id_sach}

    for cau in tat_ca_ngan_hang:
        if not isinstance(cau, dict) or not _la_cau_hoi_duoc_su_dung(cau):
            continue
        if cau.get("loai_cau_hoi") != "trac_nghiem":
            continue

        lua_chon = cau.get("lua_chon")
        dap_an = str(cau.get("dap_an", "")).strip().upper()
        if not isinstance(lua_chon, dict):
            continue

        lua_chon = {
            str(k).strip().upper(): str(v).strip()
            for k, v in lua_chon.items()
        }
        if set(lua_chon) != {"A", "B", "C", "D"} or any(not v for v in lua_chon.values()):
            continue
        if dap_an not in ("A", "B", "C", "D") or not cau.get("id_cau_hoi"):
            continue

        id_cau_kt = str(cau.get("id_toan_cuc", "")).strip()
        if id_cau_kt in cau_theo_id:
            cau_theo_id[id_cau_kt].append((cau, bang_db[id_cau_kt]))
            continue

        khoa = tao_khoa_tham_chieu(cau)
        if khoa in bang_khoa_sang_kt:
            kt = bang_khoa_sang_kt[khoa]
            ma_kt = str(kt["id_toan_cuc"])
            if ma_kt in cau_theo_id:
                cau_theo_id[ma_kt].append((cau, kt))

    bo_chon = random.Random(seed)
    ollama_san_sang = False
    if su_dung_ai:
        try:
            tt = kiem_tra_ollama()
            ollama_san_sang = bool(tt.get("hoat_dong") and tt.get("model_da_cai"))
        except Exception:
            ollama_san_sang = False

    so_lan_goi_ai = 0
    gioi_han_ai_moi_de = 4

    de_noi_bo = []
    de_hien_thi = []
    bao_cao_do_phu = []
    kien_thuc_thieu_cau_hoi = []
    tap_id_cau_da_dung = set()
    thong_ke_nguon = {
        "ngan_hang": 0,
        "ai_ollama": 0,
        "tu_dong_csdl": 0,
    }

    for info in ds_kien_thuc_uu_tien:
        ma_id = info["id_toan_cuc"]
        kt = bang_db[ma_id]
        so_cau_can = ke_hoach_phan_bo.get(ma_id, 0)
        ds_cau = cau_theo_id[ma_id]
        so_kha_dung_ngan_hang = len(ds_cau)

        cau_chua_lam = [
            x for x in ds_cau
            if str(x[0].get("id_cau_hoi")) not in id_da_lam
            and str(x[0].get("id_cau_hoi")) not in tap_id_cau_da_dung
        ]
        cau_da_lam = [
            x for x in ds_cau
            if str(x[0].get("id_cau_hoi")) in id_da_lam
            and str(x[0].get("id_cau_hoi")) not in tap_id_cau_da_dung
        ]
        bo_chon.shuffle(cau_chua_lam)
        bo_chon.shuffle(cau_da_lam)

        cau_duoc_chon_cho_kt = []
        for cau, item_kt in cau_chua_lam + cau_da_lam:
            if len(cau_duoc_chon_cho_kt) >= so_cau_can:
                break
            ma_cau = str(cau["id_cau_hoi"])
            if ma_cau in tap_id_cau_da_dung:
                continue
            tap_id_cau_da_dung.add(ma_cau)
            nguon = cau.get("nguon_cau_hoi") or "ngan_hang"
            cau_chuan = {
                **cau,
                "id_toan_cuc": item_kt["id_toan_cuc"],
                "ten_kien_thuc": item_kt.get("ten_kien_thuc", ""),
                "nguon_cau_hoi": nguon,
                "muc_do_hien_tai": info["muc_do_hien_tai"],
            }
            cau_duoc_chon_cho_kt.append(cau_chuan)
            thong_ke_nguon["ngan_hang"] += 1

        # Bù câu hỏi bằng Ollama hoặc sinh từ CSDL nếu ngân hàng chưa đủ cho phần kiến thức này
        stt_mau = 0
        while len(cau_duoc_chon_cho_kt) < so_cau_can:
            cau_moi = None
            if ollama_san_sang and so_lan_goi_ai < gioi_han_ai_moi_de:
                so_lan_goi_ai += 1
                cau_moi = _tao_cau_hoi_ai_ollama(kt, stt_mau, bo_chon)
                if cau_moi and cau_moi["id_cau_hoi"] not in tap_id_cau_da_dung:
                    tap_id_cau_da_dung.add(cau_moi["id_cau_hoi"])
                    cau_moi["muc_do_hien_tai"] = info["muc_do_hien_tai"]
                    cau_duoc_chon_cho_kt.append(cau_moi)
                    thong_ke_nguon["ai_ollama"] += 1
                    stt_mau += 1
                    continue

            cau_csdl = _tao_cau_hoi_tu_csdl(
                kt,
                danh_sach_kien_thuc_db,
                stt_mau,
                bo_chon,
                tap_id_cau_da_dung,
            )
            stt_mau += 1
            if cau_csdl is None:
                break
            cau_csdl["muc_do_hien_tai"] = info["muc_do_hien_tai"]
            cau_duoc_chon_cho_kt.append(cau_csdl)
            thong_ke_nguon["tu_dong_csdl"] += 1

        for cau_chuan in cau_duoc_chon_cho_kt:
            de_noi_bo.append(cau_chuan)
            de_hien_thi.append({
                "id_cau_hoi": cau_chuan["id_cau_hoi"],
                "id_toan_cuc": cau_chuan["id_toan_cuc"],
                "ten_kien_thuc": cau_chuan.get("ten_kien_thuc"),
                "muc_do_hien_tai": info["muc_do_hien_tai"],
                "nguon_cau_hoi": cau_chuan.get("nguon_cau_hoi", "ngan_hang"),
                "noi_dung": cau_chuan["noi_dung"],
                "lua_chon": cau_chuan["lua_chon"],
                "diem": cau_chuan.get("diem", 1),
            })

        muc_bao_cao = {
            "id_toan_cuc": ma_id,
            "ten_kien_thuc": kt.get("ten_kien_thuc"),
            "muc_do_hien_tai": info["muc_do_hien_tai"],
            "so_cau_kha_dung": so_kha_dung_ngan_hang,
            "so_cau_duoc_chon": len(cau_duoc_chon_cho_kt),
            "trang_thai_cau_hoi": (
                "du_du_lieu" if so_kha_dung_ngan_hang >= so_cau_can else "bo_sung_tu_dong"
            ),
        }
        bao_cao_do_phu.append(muc_bao_cao)
        if so_kha_dung_ngan_hang == 0:
            kien_thuc_thieu_cau_hoi.append(muc_bao_cao)

    if not de_noi_bo:
        return {
            "thanh_cong": False,
            "trang_thai": "thieu_cau_hoi",
            "ma_phien": None,
            "ma_hoc_sinh": ma_hoc_sinh,
            "thong_bao": "Không thể tạo bài đánh giá từ danh sách kiến thức hiện tại.",
            "de_hien_thi": None,
            "bao_cao_do_phu_cau_hoi": bao_cao_do_phu,
            "kien_thuc_thieu_cau_hoi": kien_thuc_thieu_cau_hoi,
        }

    so_cau_chua_lam_duoc_chon = sum(
        1 for c in de_noi_bo if str(c.get("id_cau_hoi")) not in id_da_lam
    )

    ma_phien = tao_phien_kiem_tra(
        ma_hoc_sinh,
        de_noi_bo,
        duong_dan=duong_dan_db_phien,
    )

    nguon_de = (
        "lo_trinh_ca_nhan_hoa"
        if (lo_trinh_hien_tai and bang_uu_tien_lo_trinh)
        else "de_cuong_va_ho_so"
    )

    return {
        "thanh_cong": True,
        "trang_thai": "san_sang",
        "nguon_de": nguon_de,
        "ma_phien": ma_phien,
        "ma_hoc_sinh": ma_hoc_sinh,
        "de_hien_thi": {
            "mon": mon_loc or (lo_trinh_hien_tai or {}).get("pham_vi_on_tap", {}).get("mon"),
            "phan_mon": phan_mon_loc or (lo_trinh_hien_tai or {}).get("pham_vi_on_tap", {}).get("phan_mon"),
            "tong_so_cau": len(de_hien_thi),
            "cau_hoi": de_hien_thi,
        },
        "thong_ke_nguon_cau_hoi": thong_ke_nguon,
        "so_cau_chua_lam": so_cau_chua_lam_duoc_chon,
        "so_cau_lap_lai": len(de_noi_bo) - so_cau_chua_lam_duoc_chon,
        "bao_cao_do_phu_cau_hoi": bao_cao_do_phu,
        "kien_thuc_thieu_cau_hoi": kien_thuc_thieu_cau_hoi,
    }


def _tao_phan_hoi_ai_sau_danh_gia(
    ket_qua,
    tom_tat_ho_so_pham_vi,
    su_dung_ai=True,
):
    mac_dinh = {
        "nhan_xet_tong_quan": (
            f"Bạn trả lời đúng "
            f"{ket_qua.get('so_cau_dung', 0)}/"
            f"{ket_qua.get('tong_so_cau', 0)} câu "
            f"({ket_qua.get('ty_le', 0)}%)."
        ),
        "diem_can_cai_thien": (
            f"Có {tom_tat_ho_so_pham_vi.get('chua_nam_vung', 0)} "
            f"kiến thức chưa nắm vững và "
            f"{tom_tat_ho_so_pham_vi.get('dang_cung_co', 0)} "
            f"kiến thức đang củng cố cần ưu tiên ôn tập."
        ),
        "huong_on_tap": (
            "Hãy xem lại giải thích của các câu làm sai, "
            "ôn tập kiến thức gốc và bấm Điều chỉnh lộ trình để cập nhật kế hoạch."
        ),
    }

    if not su_dung_ai:
        return mac_dinh, {
            "su_dung_ai": False,
            "hoat_dong": False,
            "nguon": "he_thong_mac_dinh",
        }

    trang_thai = kiem_tra_ollama()

    if not trang_thai.get("hoat_dong") or not trang_thai.get("model_da_cai"):
        return mac_dinh, {
            "su_dung_ai": True,
            "hoat_dong": False,
            "nguon": "fallback_he_thong",
            "thong_bao": trang_thai.get(
                "thong_bao",
                "Ollama không sẵn sàng.",
            ),
        }

    du_lieu = {
        "tong_so_cau": ket_qua.get("tong_so_cau"),
        "so_cau_dung": ket_qua.get("so_cau_dung"),
        "ty_le": ket_qua.get("ty_le"),
        "ket_qua_theo_kien_thuc": (
            ket_qua.get("ket_qua_theo_kien_thuc", [])[:8]
        ),
    }

    system_prompt = (
        "Bạn là trợ lý phản hồi sau bài đánh giá kiến thức lớp 9. "
        "Chỉ dựa trên JSON kết quả đã chấm bằng quy tắc, "
        "không tự chấm lại hay đổi trạng thái kiến thức. "
        "Trả về duy nhất một JSON object có ba khóa chuỗi: "
        "nhan_xet_tong_quan, diem_can_cai_thien, huong_on_tap."
    )

    try:
        phan_hoi = hoi_ollama(
            noi_dung=json.dumps(du_lieu, ensure_ascii=False),
            system_prompt=system_prompt,
            temperature=0.2,
            num_predict=400,
        )

        if isinstance(phan_hoi, dict):
            obj = phan_hoi
        else:
            bat_dau = phan_hoi.find("{")
            ket_thuc = phan_hoi.rfind("}")

            if bat_dau == -1 or ket_thuc <= bat_dau:
                raise ValueError("AI không trả về JSON hợp lệ.")

            obj = json.loads(phan_hoi[bat_dau:ket_thuc + 1])

        cac_khoa = (
            "nhan_xet_tong_quan",
            "diem_can_cai_thien",
            "huong_on_tap",
        )

        for k in cac_khoa:
            if not isinstance(obj.get(k), str) or not obj[k].strip():
                raise ValueError(f"Thiếu trường {k}")

        return (
            {k: obj[k].strip() for k in cac_khoa},
            {
                "su_dung_ai": True,
                "hoat_dong": True,
                "nguon": "ollama_qwen3",
            },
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

    phien = lay_phien_kiem_tra(
        ma_phien,
        ma_hoc_sinh,
        duong_dan=duong_dan_db_phien,
    )

    if phien is None:
        raise LookupError(
            "Không tìm thấy phiên đánh giá của học sinh này."
        )

    if (
        phien["trang_thai"] == "da_cham"
        and phien["ket_qua"] is not None
    ):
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

        _luu_lich_su_cau_hoi(
            ma_hoc_sinh,
            [
                cau.get("id_cau_hoi")
                for cau in phien.get("de_noi_bo", [])
                if cau.get("id_cau_hoi")
            ],
        )

    if danh_sach_kien_thuc_db is None:
        danh_sach_kien_thuc_db = lay_danh_sach_kien_thuc()

    cac_id_pham_vi = sorted({
        cau.get("id_toan_cuc")
        for cau in phien["de_noi_bo"]
        if cau.get("id_toan_cuc")
    })

    ho_so = lay_ho_so_knowledge(
        ma_hoc_sinh=ma_hoc_sinh,
        danh_sach_kien_thuc=danh_sach_kien_thuc_db,
        duong_dan_co_so_du_lieu=duong_dan_db_ho_so,
    )

    bang_ho_so = {
        x["id_toan_cuc"]: x
        for x in ho_so.get("danh_sach_kien_thuc", [])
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
        ket_qua,
        tom_tat,
        su_dung_ai=su_dung_ai,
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
