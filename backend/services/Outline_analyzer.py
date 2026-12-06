import json
import re
import unicodedata
import time
from collections import defaultdict

from services.Database_reader import (
    lay_danh_sach_kien_thuc,
    lay_khoa_kien_thuc
)
from services.Hybrid_matcher import tim_kiem_hybrid_nhieu


DO_DAI_KHOI_TOI_DA = 750
NGUONG_DIEM_TIN_CAY = 0.40
NGUONG_DIEM_CAO = 0.55
CAC_PHAN_MON = ("Vật lí", "Hóa học", "Sinh học")


def _bo_dau(van_ban):
    van_ban = unicodedata.normalize("NFD", van_ban)
    van_ban = "".join(
        ky_tu for ky_tu in van_ban
        if unicodedata.category(ky_tu) != "Mn"
    )
    return van_ban.replace("đ", "d").replace("Đ", "D").lower()


def _chuan_hoa_ten_mon(mon):
    if mon is None:
        return None
    if not isinstance(mon, str):
        raise ValueError("Môn học phải là chuỗi.")
    sach = _bo_dau(mon).strip()
    sach = re.sub(r"\s+", " ", sach)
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
    sach = _bo_dau(phan_mon).strip()
    sach = re.sub(r"\s+", " ", sach)
    if not sach:
        return None
    if sach in ("vat li", "vat ly", "phan mon vat li", "phan mon vat ly"):
        return "Vật lí"
    if sach in ("hoa hoc", "phan mon hoa hoc"):
        return "Hóa học"
    if sach in ("sinh hoc", "phan mon sinh hoc"):
        return "Sinh học"
    raise ValueError(f"Phân môn KHTN không hợp lệ: {phan_mon}")


def _chuan_hoa_bo_loc(mon, phan_mon):
    mon_chuan = _chuan_hoa_ten_mon(mon)
    phan_mon_chuan = _chuan_hoa_ten_phan_mon(phan_mon)

    if mon_chuan in CAC_PHAN_MON:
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


def _nhan_dien_phan_mon(dong):
    if len(dong) > 180:
        return None

    da_chuan_hoa = _bo_dau(dong).strip()
    la_tieu_de_muc = (
        "phan mon" in da_chuan_hoa
        or bool(re.match(r"^\s*(?:i{1,3}|iv|v|[a-c]|\d{1,2})\s*[.):-]", da_chuan_hoa))
        or bool(re.fullmatch(r"(?:phan\s+[a-c1-3]\s*[:.-]?\s*)?(?:vat\s+l[iy]|hoa\s+hoc|sinh\s+hoc)\s*:?", da_chuan_hoa))
    )
    if not la_tieu_de_muc:
        return None

    if re.search(r"\bvat\s+l[iy]\b", da_chuan_hoa):
        return "Vật lí"
    if re.search(r"\bhoa\s+hoc\b", da_chuan_hoa):
        return "Hóa học"
    if re.search(r"\bsinh\s+hoc\b", da_chuan_hoa):
        return "Sinh học"

    return None


def _la_tieu_de_bai(dong):
    da_chuan_hoa = _bo_dau(dong).strip()
    return bool(
        re.match(r"^bai\s+\d+", da_chuan_hoa)
        or re.match(r"^\d{1,2}[.)]\s+\S", da_chuan_hoa)
    )


def _tach_dong_dai(dong, do_dai_toi_da=DO_DAI_KHOI_TOI_DA):
    if len(dong) <= do_dai_toi_da:
        return [dong]

    cac_cau = re.split(r"(?<=[.!?;])\s+", dong)
    ket_qua = []
    phan_hien_tai = ""

    for cau in cac_cau:
        cau = cau.strip()
        if not cau:
            continue

        if len(cau) > do_dai_toi_da:
            cac_tu = cau.split()
            doan_tu = ""
            for tu in cac_tu:
                ung_vien = f"{doan_tu} {tu}".strip()
                if doan_tu and len(ung_vien) > do_dai_toi_da:
                    if phan_hien_tai:
                        ket_qua.append(phan_hien_tai)
                        phan_hien_tai = ""
                    ket_qua.append(doan_tu)
                    doan_tu = tu
                else:
                    doan_tu = ung_vien
            if doan_tu:
                if phan_hien_tai:
                    ket_qua.append(phan_hien_tai)
                    phan_hien_tai = ""
                phan_hien_tai = doan_tu
            continue

        ung_vien = f"{phan_hien_tai} {cau}".strip()
        if phan_hien_tai and len(ung_vien) > do_dai_toi_da:
            ket_qua.append(phan_hien_tai)
            phan_hien_tai = cau
        else:
            phan_hien_tai = ung_vien

    if phan_hien_tai:
        ket_qua.append(phan_hien_tai)

    return ket_qua


def _la_dong_rac(dong):
    da_chuan_hoa = _bo_dau(dong).strip(" .,:;\t")

    if not da_chuan_hoa:
        return True

    if re.fullmatch(r"\d{1,3}", da_chuan_hoa):
        return True

    if da_chuan_hoa in {"het", "ket thuc", "end"}:
        return True

    if re.fullmatch(r"\[/?bang\]", da_chuan_hoa):
        return False

    return False


def _tao_cac_khoi_de_cuong(van_ban, mon_mac_dinh=None, phan_mon_mac_dinh=None):
    cac_dong = van_ban.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cac_khoi = []
    phan_mon_hien_tai = phan_mon_mac_dinh
    tieu_de_hien_tai = None
    muc_tieu_hien_tai = None
    bo_dem = []
    trong_bang = False

    def tao_ngu_canh():
        ngu_canh = []
        if tieu_de_hien_tai:
            ngu_canh.append(tieu_de_hien_tai)
        if muc_tieu_hien_tai:
            ngu_canh.append(muc_tieu_hien_tai)
        return ngu_canh

    def day_khoi():
        nonlocal bo_dem
        if not bo_dem:
            return

        noi_dung = "\n".join(bo_dem).strip()
        if not noi_dung:
            bo_dem = []
            return

        ngu_canh = tao_ngu_canh()
        van_ban_truy_van = "\n".join(ngu_canh + [noi_dung]).strip()
        so_tu_co_nghia = len(re.findall(r"[A-Za-zÀ-ỹĐđ0-9]+", van_ban_truy_van))

        if so_tu_co_nghia >= 4:
            cac_khoi.append({
                "noi_dung": van_ban_truy_van,
                "mon": "KHTN" if phan_mon_hien_tai else mon_mac_dinh,
                "phan_mon": phan_mon_hien_tai,
                "tieu_de": tieu_de_hien_tai,
                "muc_tieu": muc_tieu_hien_tai
            })

        bo_dem = []

    for dong_goc in cac_dong:
        dong = dong_goc.strip()
        if not dong:
            continue

        if _la_dong_rac(dong):
            continue

        if not phan_mon_hien_tai and not tieu_de_hien_tai and not muc_tieu_hien_tai:
            dong_mo_dau = _bo_dau(dong)
            if any(tu in dong_mo_dau for tu in ("de cuong", "nam hoc", "kiem tra giua hoc ki", "mon khoa hoc tu nhien")):
                continue

        phan_mon_phat_hien = _nhan_dien_phan_mon(dong)
        if phan_mon_phat_hien:
            day_khoi()
            phan_mon_hien_tai = phan_mon_phat_hien
            tieu_de_hien_tai = None
            muc_tieu_hien_tai = None
            trong_bang = False
            continue

        da_chuan_hoa = _bo_dau(dong)
        if "[bang]" in da_chuan_hoa:
            trong_bang = True
        if "[/bang]" in da_chuan_hoa:
            trong_bang = False

        if re.match(r"^\*{2,}\s*(het|ket thuc)\s*\*{0,}$", da_chuan_hoa):
            day_khoi()
            continue

        dong_sach = re.sub(
            r"^\s*(?:[-–—•*+]\s*|\d+[.)]\s*)",
            "",
            dong
        ).strip()

        if not dong_sach:
            continue

        if _la_tieu_de_bai(dong) and not trong_bang:
            day_khoi()
            tieu_de_hien_tai = dong_sach
            muc_tieu_hien_tai = None
            continue

        if dong.startswith("*") and not trong_bang:
            day_khoi()
            muc_tieu_hien_tai = dong_sach
            continue

        cac_manh = _tach_dong_dai(dong_sach)
        for manh in cac_manh:
            manh = manh.strip()
            if not manh:
                continue

            do_dai_hien_tai = sum(len(item) for item in bo_dem) + max(0, len(bo_dem) - 1)
            if bo_dem and do_dai_hien_tai + len(manh) + 1 > DO_DAI_KHOI_TOI_DA and not trong_bang:
                day_khoi()

            bo_dem.append(manh)

            if trong_bang:
                do_dai_bang = sum(len(item) for item in bo_dem)
                if do_dai_bang > DO_DAI_KHOI_TOI_DA * 1.5:
                    day_khoi()

    day_khoi()
    return cac_khoi


def tach_doan_de_cuong(van_ban):
    if not isinstance(van_ban, str) or not van_ban.strip():
        return []
    return [item["noi_dung"] for item in _tao_cac_khoi_de_cuong(van_ban)]


def _loc_ket_qua_theo_phan_mon(ket_qua, mon, phan_mon):
    ket_qua_loc = []
    for item in ket_qua:
        if mon is not None and item.get("mon") != mon:
            continue
        if phan_mon is not None and item.get("phan_mon") != phan_mon:
            continue
        ket_qua_loc.append(item)
    return ket_qua_loc


def _gan_nhan_phu_hop(item, nguong_diem):
    ban_ghi = dict(item)
    diem = float(ban_ghi.get("diem_hybrid") or 0.0)

    if diem >= NGUONG_DIEM_CAO:
        nhan = "cao"
    elif diem >= nguong_diem:
        nhan = "trung_binh"
    else:
        nhan = "thap"

    ban_ghi["muc_do_phu_hop"] = nhan
    ban_ghi["can_kiem_tra"] = diem < nguong_diem
    return ban_ghi


def _tong_hop_ket_qua(cac_doan, ket_qua_theo_doan, top_k, nguong_diem):
    ket_qua_cac_doan = []
    bang_kien_thuc_dat_nguong = {}
    bang_kien_thuc_can_xac_minh = {}

    for vi_tri, (doan, ket_qua_day_du) in enumerate(zip(cac_doan, ket_qua_theo_doan)):
        ket_qua_phu_hop = _loc_ket_qua_theo_phan_mon(
            ket_qua_day_du,
            doan.get("mon"),
            doan.get("phan_mon")
        )
        ket_qua_top = [
            _gan_nhan_phu_hop(item, nguong_diem)
            for item in ket_qua_phu_hop[:top_k]
        ]

        ket_qua_cac_doan.append({
            "vi_tri": vi_tri + 1,
            "noi_dung_de_cuong": doan["noi_dung"],
            "mon": doan.get("mon"),
            "phan_mon": doan.get("phan_mon"),
            "tieu_de": doan.get("tieu_de"),
            "muc_tieu": doan.get("muc_tieu"),
            "kien_thuc_tim_duoc": ket_qua_top
        })

        for item in ket_qua_top:
            khoa = lay_khoa_kien_thuc(item)
            diem = float(item.get("diem_hybrid") or 0.0)
            bang = bang_kien_thuc_dat_nguong if diem >= nguong_diem else bang_kien_thuc_can_xac_minh

            if khoa not in bang:
                ban_ghi = dict(item)
                ban_ghi["doan_lien_quan"] = [doan["noi_dung"]]
                ban_ghi["so_lan_duoc_tim_thay"] = 1
                bang[khoa] = ban_ghi
            else:
                ban_ghi = bang[khoa]
                if doan["noi_dung"] not in ban_ghi["doan_lien_quan"]:
                    ban_ghi["doan_lien_quan"].append(doan["noi_dung"])
                    ban_ghi["so_lan_duoc_tim_thay"] += 1
                if diem > float(ban_ghi.get("diem_hybrid") or 0.0):
                    cac_truong_diem = ("diem_tfidf", "diem_semantic", "diem_hybrid", "muc_do_phu_hop", "can_kiem_tra")
                    for truong in cac_truong_diem:
                        if truong in item:
                            ban_ghi[truong] = item[truong]

    for khoa in bang_kien_thuc_dat_nguong:
        bang_kien_thuc_can_xac_minh.pop(khoa, None)

    danh_sach_dat_nguong = sorted(
        bang_kien_thuc_dat_nguong.values(),
        key=lambda item: (
            -(item.get("diem_hybrid") or 0),
            -item.get("so_lan_duoc_tim_thay", 0)
        )
    )
    danh_sach_can_xac_minh = sorted(
        bang_kien_thuc_can_xac_minh.values(),
        key=lambda item: item.get("diem_hybrid") or 0,
        reverse=True
    )

    return ket_qua_cac_doan, danh_sach_dat_nguong, danh_sach_can_xac_minh


def _xac_dinh_mon_dau_ra(mon_yeu_cau, cac_doan, co_tieu_de_khtn):
    if mon_yeu_cau is not None:
        return mon_yeu_cau
    if co_tieu_de_khtn or any(item.get("phan_mon") for item in cac_doan):
        return "KHTN"
    return None



def _trich_loc_noi_dung_cho_ai(van_ban, gioi_han_ky_tu=3500):
    cac_dong = [d.strip() for d in van_ban.splitlines() if d.strip()]
    dong_uu_tien = []
    dong_khac = []

    for idx, dong in enumerate(cac_dong):
        if (
            idx < 15
            or _nhan_dien_phan_mon(dong) is not None
            or _la_tieu_de_bai(dong)
            or dong.startswith(("*", "-", "•"))
            or len(dong) <= 120
        ):
            dong_uu_tien.append(dong)
        else:
            dong_khac.append(dong)

    ket_qua = []
    tong_ky_tu = 0
    for dong in dong_uu_tien + dong_khac:
        them = len(dong) + 1
        if tong_ky_tu + them > gioi_han_ky_tu:
            break
        ket_qua.append(dong)
        tong_ky_tu += them

    return "\n".join(ket_qua) if ket_qua else van_ban[:gioi_han_ky_tu]


def _chuan_hoa_phan_mon_ai(gia_tri, mon_ket_qua):
    if mon_ket_qua == "Toán":
        return []
    if isinstance(gia_tri, str):
        gia_tri = [gia_tri]
    if not isinstance(gia_tri, list):
        return []

    ket_qua = []
    for item in gia_tri:
        try:
            pm = _chuan_hoa_ten_phan_mon(str(item))
        except ValueError:
            pm = None
        if pm in CAC_PHAN_MON and pm not in ket_qua:
            ket_qua.append(pm)
    return ket_qua


def _phan_tich_json_ollama(phan_hoi):
    if not isinstance(phan_hoi, str) or not phan_hoi.strip():
        raise ValueError("Phản hồi AI rỗng.")

    noi_dung = phan_hoi.strip()
    # Loại bỏ Markdown code fence nếu có
    if "```" in noi_dung:
        noi_dung = re.sub(r"^```(?:json)?\s*", "", noi_dung, flags=re.IGNORECASE)
        noi_dung = re.sub(r"\s*```\s*$", "", noi_dung).strip()

    bat_dau = noi_dung.find("{")
    ket_thuc = noi_dung.rfind("}")
    if bat_dau == -1 or ket_thuc == -1 or ket_thuc <= bat_dau:
        raise ValueError("Phản hồi AI không chứa JSON object hợp lệ.")

    du_lieu = json.loads(noi_dung[bat_dau : ket_thuc + 1])
    if not isinstance(du_lieu, dict):
        raise ValueError("JSON trả về từ AI phải là object.")

    mon_raw = du_lieu.get("mon")
    mon_ai = None
    if isinstance(mon_raw, str) and mon_raw.strip():
        try:
            mon_chuan = _chuan_hoa_ten_mon(mon_raw)
            if mon_chuan in ("Toán", "KHTN"):
                mon_ai = mon_chuan
            elif mon_chuan in CAC_PHAN_MON:
                mon_ai = "KHTN"
        except ValueError:
            mon_ai = None

    lop_raw = du_lieu.get("lop")
    lop_ai = str(lop_raw).strip() if lop_raw is not None and str(lop_raw).strip() else None

    phan_mon_ai = _chuan_hoa_phan_mon_ai(du_lieu.get("phan_mon"), mon_ai)
    chu_de_chinh = [
        str(x).strip()
        for x in (du_lieu.get("chu_de_chinh") or [])
        if isinstance(x, (str, int, float)) and str(x).strip()
    ]
    noi_dung_on_tap = [
        str(x).strip()
        for x in (du_lieu.get("noi_dung_can_on_tap") or [])
        if isinstance(x, (str, int, float)) and str(x).strip()
    ]

    do_chac_chan_raw = _bo_dau(str(du_lieu.get("do_chac_chan") or "")).strip()
    do_chac_chan = (
        do_chac_chan_raw
        if do_chac_chan_raw in ("cao", "trung_binh", "thap")
        else "thap"
    )
    can_xac_nhan = bool(du_lieu.get("can_xac_nhan_hoc_sinh", mon_ai is None or do_chac_chan == "thap"))
    if mon_ai is None:
        can_xac_nhan = True

    ly_do = str(du_lieu.get("ly_do") or "").strip()

    return {
        "mon": mon_ai,
        "lop": lop_ai,
        "phan_mon": phan_mon_ai,
        "chu_de_chinh": chu_de_chinh,
        "noi_dung_can_on_tap": noi_dung_on_tap,
        "do_chac_chan": do_chac_chan,
        "can_xac_nhan_hoc_sinh": can_xac_nhan,
        "ly_do": ly_do,
    }


def phan_tich_ngu_canh_de_cuong_bang_ai(
    van_ban,
    mon_da_chon=None,
    su_dung_ai=True,
    ham_kiem_tra_ollama=None,
    ham_hoi_ollama=None,
):
    if not su_dung_ai:
        return {
            "su_dung_ai": False,
            "hoat_dong": False,
            "nguon": "he_thong_quy_tac",
            "thong_bao": "AI đang tắt theo cấu hình.",
            "ket_qua": None,
        }

    try:
        from services.AI_Prompt import tao_prompt_phan_tich_de_cuong
        from services.AI_Service import (
            hoi_ollama as _hoi_ollama_mac_dinh,
            kiem_tra_ollama as _kiem_tra_ollama_mac_dinh,
        )
    except ImportError:
        from .AI_Prompt import tao_prompt_phan_tich_de_cuong
        from .AI_Service import (
            hoi_ollama as _hoi_ollama_mac_dinh,
            kiem_tra_ollama as _kiem_tra_ollama_mac_dinh,
        )

    fn_kiem_tra = ham_kiem_tra_ollama or _kiem_tra_ollama_mac_dinh
    fn_hoi = ham_hoi_ollama or _hoi_ollama_mac_dinh

    trang_thai = fn_kiem_tra()
    if not isinstance(trang_thai, dict) or not trang_thai.get("hoat_dong") or not trang_thai.get("model_da_cai"):
        return {
            "su_dung_ai": True,
            "hoat_dong": False,
            "nguon": "fallback_quy_tac",
            "thong_bao": (trang_thai or {}).get("thong_bao", "Ollama không sẵn sàng."),
            "ket_qua": None,
        }

    van_ban_tom_tat = _trich_loc_noi_dung_cho_ai(van_ban)
    system_prompt, user_prompt = tao_prompt_phan_tich_de_cuong(
        van_ban_tom_tat, mon_da_chon=mon_da_chon
    )

    try:
        phan_hoi = fn_hoi(
            noi_dung=user_prompt,
            system_prompt=system_prompt,
            temperature=0.1,
            num_predict=512,
        )
        ket_qua_ai = _phan_tich_json_ollama(phan_hoi)
        return {
            "su_dung_ai": True,
            "hoat_dong": True,
            "nguon": "ollama_qwen3",
            "model": trang_thai.get("model", "qwen3:0.6b"),
            "thong_bao": "Đã phân tích ngữ cảnh đề cương bằng Ollama.",
            "ket_qua": ket_qua_ai,
        }
    except Exception as e:
        return {
            "su_dung_ai": True,
            "hoat_dong": False,
            "nguon": "fallback_quy_tac",
            "thong_bao": f"Fallback do lỗi phản hồi AI: {e}",
            "ket_qua": None,
        }


def phan_tich_de_cuong(
    van_ban,
    mon=None,
    phan_mon=None,
    top_k_moi_doan=3,
    batch_size=2,
    nguong_diem=NGUONG_DIEM_TIN_CAY,
    su_dung_ai=True,
    ham_kiem_tra_ollama=None,
    ham_hoi_ollama=None
):
    if not isinstance(van_ban, str) or not van_ban.strip():
        raise ValueError("Văn bản rỗng hoặc không hợp lệ.")

    if type(top_k_moi_doan) is not int or top_k_moi_doan < 1:
        raise ValueError("top_k_moi_doan phải là số nguyên dương.")

    if type(batch_size) is not int or batch_size < 1:
        raise ValueError("batch_size phải là số nguyên dương.")

    if isinstance(nguong_diem, bool) or not isinstance(nguong_diem, (int, float)) or not 0 <= nguong_diem <= 1:
        raise ValueError("nguong_diem phải nằm trong khoảng từ 0 đến 1.")

    thoi_diem_bat_dau = time.perf_counter()
    mon_yeu_cau, phan_mon_yeu_cau = _chuan_hoa_bo_loc(mon, phan_mon)
    van_ban_dau = _bo_dau(van_ban[:1500])
    co_tieu_de_khtn = (
        bool(re.search(r"\bkhoa\s+hoc\s+tu\s+nhien\b", van_ban_dau))
        or bool(re.search(r"\bkhtn\b", van_ban_dau))
        or any(_nhan_dien_phan_mon(dong) for dong in van_ban.splitlines()[:40])
    )
    co_tieu_de_toan = (
        bool(re.search(r"\bmon\s+toan\b", van_ban_dau))
        or bool(re.search(r"\btoan\s*9\b", van_ban_dau))
        or bool(re.search(r"\btoan\s+hoc\b", van_ban_dau))
        or bool(re.search(r"\bde\s+cuong(?:\s+on\s+tap)?\s+toan\b", van_ban_dau))
    )

    phan_tich_ai = phan_tich_ngu_canh_de_cuong_bang_ai(
        van_ban=van_ban,
        mon_da_chon=mon_yeu_cau,
        su_dung_ai=su_dung_ai,
        ham_kiem_tra_ollama=ham_kiem_tra_ollama,
        ham_hoi_ollama=ham_hoi_ollama,
    )
    ket_qua_ai = phan_tich_ai.get("ket_qua")
    canh_bao_ai = []
    canh_bao_khong_khop_mon = False

    mon_quy_tac = None
    if co_tieu_de_khtn and not co_tieu_de_toan:
        mon_quy_tac = "KHTN"
    elif co_tieu_de_toan and not co_tieu_de_khtn:
        mon_quy_tac = "Toán"

    if mon_yeu_cau is not None:
        # Học sinh đã chọn môn rõ ràng -> ưu tiên tuyệt đối lựa chọn của học sinh
        if ket_qua_ai and ket_qua_ai.get("mon") and ket_qua_ai["mon"] != mon_yeu_cau:
            canh_bao_khong_khop_mon = True
            canh_bao_ai.append(
                f"Cảnh báo: AI nhận diện môn {ket_qua_ai['mon']}, khác với môn {mon_yeu_cau} bạn đã chọn. "
                f"Hệ thống giữ nguyên môn {mon_yeu_cau} theo lựa chọn của bạn."
            )
    else:
        mon_ai = ket_qua_ai.get("mon") if ket_qua_ai else None
        if mon_quy_tac is not None:
            mon_yeu_cau = mon_quy_tac
            if mon_ai and mon_ai != mon_quy_tac:
                canh_bao_khong_khop_mon = True
                canh_bao_ai.append(
                    f"Cảnh báo: AI nhận diện môn {mon_ai}, nhưng tiêu đề đề cương thể hiện môn {mon_quy_tac}. "
                    f"Hệ thống giữ môn {mon_quy_tac} để đối sánh."
                )
        elif (
            ket_qua_ai
            and mon_ai in ("Toán", "KHTN")
            and ket_qua_ai.get("do_chac_chan") == "cao"
            and not ket_qua_ai.get("can_xac_nhan_hoc_sinh")
        ):
            mon_yeu_cau = mon_ai
        else:
            return {
                "thanh_cong": False,
                "trang_thai": "can_xac_nhan_mon",
                "can_xac_nhan_hoc_sinh": True,
                "mon": None,
                "phan_mon": None,
                "thong_bao": (
                    "Chưa xác định được chắc chắn môn học (Toán hoặc KHTN) từ đề cương. "
                    "Vui lòng chọn môn học để tránh đối sánh nhầm kiến thức."
                ),
                "cac_mon_goi_y": ["Toán", "KHTN"],
                "van_ban_goc": van_ban,
                "tong_so_doan": 0,
                "tong_so_kien_thuc_duoc_tim_thay": 0,
                "tong_so_kien_thuc_can_xac_minh": 0,
                "nguong_diem_tin_cay": float(nguong_diem),
                "thong_ke_phan_mon": [],
                "cac_doan": [],
                "kien_thuc_tong_hop": [],
                "kien_thuc_can_xac_minh": [],
                "phan_tich_ai": phan_tich_ai,
                "canh_bao_khong_khop_mon": False,
                "canh_bao": canh_bao_ai,
                "ghi_chu": [
                    "Không thực hiện tìm kiếm trộn trên toàn bộ cơ sở dữ liệu khi chưa xác định được môn học."
                ]
            }

    thoi_diem_gom_doan = time.perf_counter()
    cac_doan = _tao_cac_khoi_de_cuong(
        van_ban,
        mon_mac_dinh=mon_yeu_cau,
        phan_mon_mac_dinh=phan_mon_yeu_cau
    )

    if not cac_doan:
        raise ValueError("Không trích xuất được nhóm nội dung có đủ ngữ cảnh từ đề cương.")

    if mon_yeu_cau == "Toán":
        cac_doan = [dict(item, mon="Toán", phan_mon=None) for item in cac_doan]
    elif phan_mon_yeu_cau is not None:
        cac_doan = [dict(item, mon="KHTN", phan_mon=phan_mon_yeu_cau) for item in cac_doan]
    elif mon_yeu_cau == "KHTN":
        cac_doan = [
            dict(item, mon="KHTN")
            if item.get("phan_mon") is None else item
            for item in cac_doan
        ]

    thoi_gian_gom_doan = time.perf_counter() - thoi_diem_gom_doan
    danh_sach_kien_thuc = lay_danh_sach_kien_thuc(
        mon=mon_yeu_cau,
        phan_mon=phan_mon_yeu_cau
    )

    if not danh_sach_kien_thuc:
        raise ValueError("Không tìm thấy dữ liệu kiến thức cho môn học.")

    van_ban_truy_van = [item["noi_dung"] for item in cac_doan]
    thoi_diem_tim_kiem = time.perf_counter()
    ket_qua_theo_doan = tim_kiem_hybrid_nhieu(
        van_ban_truy_van,
        danh_sach_kien_thuc,
        top_k=len(danh_sach_kien_thuc),
        batch_size=batch_size
    )

    thoi_gian_tim_kiem = time.perf_counter() - thoi_diem_tim_kiem
    ket_qua_cac_doan, kien_thuc_tong_hop, kien_thuc_can_xac_minh = _tong_hop_ket_qua(
        cac_doan,
        ket_qua_theo_doan,
        top_k_moi_doan,
        float(nguong_diem)
    )

    cac_phan_mon_tim_thay = sorted({
        item.get("phan_mon")
        for item in cac_doan
        if item.get("phan_mon")
    })

    thong_ke_phan_mon = defaultdict(lambda: {"so_doan": 0, "so_kien_thuc": set()})
    for doan in ket_qua_cac_doan:
        ten_phan_mon = doan.get("phan_mon") or "Chưa xác định"
        thong_ke_phan_mon[ten_phan_mon]["so_doan"] += 1
        for item in doan["kien_thuc_tim_duoc"]:
            if not item.get("can_kiem_tra"):
                thong_ke_phan_mon[ten_phan_mon]["so_kien_thuc"].add(lay_khoa_kien_thuc(item))

    danh_sach_thong_ke = [
        {
            "phan_mon": ten,
            "so_doan": gia_tri["so_doan"],
            "so_kien_thuc_dat_nguong": len(gia_tri["so_kien_thuc"])
        }
        for ten, gia_tri in sorted(thong_ke_phan_mon.items())
    ]

    mon_dau_ra = _xac_dinh_mon_dau_ra(mon_yeu_cau, cac_doan, co_tieu_de_khtn)
    phan_mon_dau_ra = (
        phan_mon_yeu_cau
        if phan_mon_yeu_cau is not None
        else cac_phan_mon_tim_thay[0] if len(cac_phan_mon_tim_thay) == 1 else None
    )

    thoi_gian_tong = time.perf_counter() - thoi_diem_bat_dau

    return {
        "thanh_cong": True,
        "mon": mon_dau_ra,
        "phan_mon": phan_mon_dau_ra,
        "van_ban_goc": van_ban,
        "tong_so_doan": len(cac_doan),
        "tong_so_kien_thuc_duoc_tim_thay": len(kien_thuc_tong_hop),
        "tong_so_kien_thuc_can_xac_minh": len(kien_thuc_can_xac_minh),
        "nguong_diem_tin_cay": float(nguong_diem),
        "thoi_gian_gom_doan_giay": round(thoi_gian_gom_doan, 4),
        "thoi_gian_tim_kiem_giay": round(thoi_gian_tim_kiem, 4),
        "thoi_gian_phan_tich_giay": round(thoi_gian_tong, 4),
        "thong_ke_phan_mon": danh_sach_thong_ke,
        "cac_doan": ket_qua_cac_doan,
        "kien_thuc_tong_hop": kien_thuc_tong_hop,
        "kien_thuc_can_xac_minh": kien_thuc_can_xac_minh,
        "phan_tich_ai": phan_tich_ai,
        "canh_bao_khong_khop_mon": canh_bao_khong_khop_mon,
        "canh_bao": canh_bao_ai,
        "ghi_chu": [
            "Đề cương được gom thành các nhóm có ngữ cảnh trước khi tìm kiếm.",
            "Phân môn được nhận diện từ tiêu đề như PHÂN MÔN VẬT LÍ, HÓA HỌC và SINH HỌC.",
            "Kết quả dưới ngưỡng được tách riêng để kiểm tra, không tự động đưa vào danh sách kiến thức chính.",
            "Điểm hybrid là điểm xếp hạng, không phải xác suất đúng. Ngưỡng hiện tại là quy tắc ban đầu và cần hiệu chuẩn bằng dữ liệu thực tế."
        ]
    }
