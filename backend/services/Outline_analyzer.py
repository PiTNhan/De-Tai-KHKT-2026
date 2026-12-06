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


def _chuan_hoa_bo_loc(mon, phan_mon):
    if mon in CAC_PHAN_MON:
        return "KHTN", mon

    if phan_mon is not None:
        if phan_mon not in CAC_PHAN_MON:
            raise ValueError("Phân môn KHTN không hợp lệ.")
        if mon not in (None, "KHTN"):
            raise ValueError("Chỉ KHTN mới có phân môn Vật lí, Hóa học hoặc Sinh học.")
        return "KHTN", phan_mon

    if mon not in (None, "Toán", "KHTN"):
        raise ValueError("Môn học không hợp lệ.")

    return mon, None


def _nhan_dien_phan_mon(dong):
    if len(dong) > 180:
        return None

    da_chuan_hoa = _bo_dau(dong)
    if "phan mon" not in da_chuan_hoa and not re.match(r"^\s*(?:i{1,3}|iv|v)\s*[.)-]", da_chuan_hoa):
        return None

    if re.search(r"\bvat\s+li\b|\bvat\s+ly\b", da_chuan_hoa):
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


def phan_tich_de_cuong(
    van_ban,
    mon=None,
    phan_mon=None,
    top_k_moi_doan=3,
    batch_size=2,
    nguong_diem=NGUONG_DIEM_TIN_CAY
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
    van_ban_dau = _bo_dau(van_ban[:1200])
    co_tieu_de_khtn = (
        bool(re.search(r"\bmon\s+khoa hoc tu nhien\b", van_ban_dau))
        or bool(re.search(r"\bkhtn\s*9\b", van_ban_dau))
        or any(_nhan_dien_phan_mon(dong) for dong in van_ban.splitlines()[:30])
    )

    if mon_yeu_cau is None and co_tieu_de_khtn:
        mon_yeu_cau = "KHTN"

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
        "ghi_chu": [
            "Đề cương được gom thành các nhóm có ngữ cảnh trước khi tìm kiếm.",
            "Phân môn được nhận diện từ tiêu đề như PHÂN MÔN VẬT LÍ, HÓA HỌC và SINH HỌC.",
            "Kết quả dưới ngưỡng được tách riêng để kiểm tra, không tự động đưa vào danh sách kiến thức chính.",
            "Điểm hybrid là điểm xếp hạng, không phải xác suất đúng. Ngưỡng hiện tại là quy tắc ban đầu và cần hiệu chuẩn bằng dữ liệu thực tế."
        ]
    }
