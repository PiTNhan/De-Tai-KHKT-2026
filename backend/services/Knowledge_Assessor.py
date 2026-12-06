import json
import random
from pathlib import Path
from collections import defaultdict


THU_MUC_GOC = Path(__file__).resolve().parents[1]
FILE_NGAN_HANG = THU_MUC_GOC / "data" / "question_bank.json"


def chuan_hoa_cau_tra_loi(van_ban):
    return " ".join(str(van_ban).strip().upper().split())


def tao_khoa_tham_chieu(item):
    return (
        item.get("mon", ""),
        item.get("phan_mon") or "",
        item.get("ma_bai", ""),
        item.get("ma_muc", ""),
        item.get("ma_kien_thuc", ""),
        item.get("loai_kien_thuc", item.get("loai", ""))
    )


def tai_ngan_hang_cau_hoi():
    if not FILE_NGAN_HANG.exists():
        raise FileNotFoundError(
            f"Không tìm thấy ngân hàng câu hỏi: {FILE_NGAN_HANG}"
        )

    with open(FILE_NGAN_HANG, "r", encoding="utf-8") as f:
        du_lieu = json.load(f)

    if not isinstance(du_lieu, dict):
        raise ValueError("Ngân hàng câu hỏi phải là một object.")

    if not isinstance(du_lieu.get("questions"), list):
        raise ValueError("Không tìm thấy danh sách questions.")

    return du_lieu["questions"]


def tao_de_kiem_tra(
    danh_sach_kien_thuc,
    mon=None,
    phan_mon=None,
    so_cau=10,
    do_kho=None,
    seed=None
):
    if type(so_cau) is not int or so_cau < 1:
        raise ValueError("Số câu phải là số nguyên dương.")

    if mon in ("Vật lí", "Hóa học", "Sinh học"):
        phan_mon = mon
        mon = "KHTN"

    bang_kien_thuc = {
        tao_khoa_tham_chieu(item): item
        for item in danh_sach_kien_thuc
    }

    ngan_hang = tai_ngan_hang_cau_hoi()
    cac_id = [item.get("id_cau_hoi") for item in ngan_hang]

    if any(not ma for ma in cac_id):
        raise ValueError("Ngân hàng có câu hỏi thiếu id_cau_hoi.")

    if len(cac_id) != len(set(cac_id)):
        raise ValueError("Ngân hàng có ID câu hỏi bị trùng.")

    cac_cau_phu_hop = []

    for cau in ngan_hang:
        if not isinstance(cau, dict):
            raise ValueError("Có bản ghi câu hỏi không hợp lệ trong ngân hàng.")

        if mon is not None and cau.get("mon") != mon:
            continue

        if phan_mon is not None and cau.get("phan_mon") != phan_mon:
            continue

        if do_kho is not None and cau.get("do_kho") != do_kho:
            continue

        khoa = tao_khoa_tham_chieu(cau)

        if khoa not in bang_kien_thuc:
            raise ValueError(
                f"Câu hỏi {cau.get('id_cau_hoi')} "
                "không liên kết được với database kiến thức."
            )

        if cau.get("loai_cau_hoi") != "trac_nghiem":
            raise ValueError(
                f"Loại câu hỏi chưa được hỗ trợ: "
                f"{cau.get('loai_cau_hoi')}"
            )

        lua_chon = cau.get("lua_chon")
        dap_an = cau.get("dap_an", "")

        if not isinstance(lua_chon, dict) or dap_an not in lua_chon:
            raise ValueError(
                f"Đáp án không hợp lệ ở câu {cau.get('id_cau_hoi')}"
            )

        if len(lua_chon) < 2:
            raise ValueError(
                f"Câu {cau.get('id_cau_hoi')} chưa đủ lựa chọn."
            )

        cac_cau_phu_hop.append((cau, bang_kien_thuc[khoa]))

    if not cac_cau_phu_hop:
        raise ValueError("Không có câu hỏi phù hợp với yêu cầu.")

    bo_chon = random.Random(seed)
    so_cau_lay = min(so_cau, len(cac_cau_phu_hop))
    cac_cau_duoc_chon = bo_chon.sample(cac_cau_phu_hop, so_cau_lay)

    de_hien_thi = []
    de_noi_bo = []

    for cau, kien_thuc in cac_cau_duoc_chon:
        de_hien_thi.append({
            "id_cau_hoi": cau["id_cau_hoi"],
            "noi_dung": cau["noi_dung"],
            "lua_chon": cau["lua_chon"],
            "diem": cau.get("diem", 1)
        })

        ban_ghi_noi_bo = dict(cau)
        ban_ghi_noi_bo["id_toan_cuc"] = kien_thuc["id_toan_cuc"]
        ban_ghi_noi_bo["ten_kien_thuc"] = kien_thuc["ten_kien_thuc"]
        de_noi_bo.append(ban_ghi_noi_bo)

    return {
        "de_hien_thi": {
            "mon": mon,
            "phan_mon": phan_mon,
            "tong_so_cau": so_cau_lay,
            "cau_hoi": de_hien_thi
        },
        "de_noi_bo": de_noi_bo
    }


def danh_gia_muc_do(ty_le, so_cau_hoi_khac_nhau=None):
    if so_cau_hoi_khac_nhau is not None and so_cau_hoi_khac_nhau < 3:
        return "chua_du_du_lieu"

    if ty_le >= 80:
        return "da_nam_vung"

    if ty_le >= 50:
        return "dang_cung_co"

    return "chua_nam_vung"


def cham_bai(de_noi_bo, cau_tra_loi, ma_hoc_sinh=None, ma_phien=None):
    if not isinstance(de_noi_bo, list) or not de_noi_bo:
        raise ValueError("Đề kiểm tra nội bộ phải là danh sách không rỗng.")

    if not isinstance(cau_tra_loi, dict):
        raise ValueError("Câu trả lời phải là dictionary.")

    id_cau_hoi = [cau.get("id_cau_hoi") for cau in de_noi_bo]

    if any(not ma for ma in id_cau_hoi):
        raise ValueError("Đề kiểm tra có câu hỏi thiếu ID.")

    if len(id_cau_hoi) != len(set(id_cau_hoi)):
        raise ValueError("Đề kiểm tra có ID câu hỏi bị trùng.")

    tap_id_cau_hoi = set(id_cau_hoi)
    id_tra_loi = set(cau_tra_loi.keys())

    if not id_tra_loi.issubset(tap_id_cau_hoi):
        raise ValueError("Có ID câu trả lời không thuộc đề kiểm tra.")

    tong_diem = 0.0
    diem_dat_duoc = 0.0
    so_cau_dung = 0

    thong_ke_kien_thuc = defaultdict(
        lambda: {
            "id_toan_cuc": "",
            "ten_kien_thuc": "",
            "mon": "",
            "phan_mon": None,
            "so_cau": 0,
            "so_cau_dung": 0,
            "tong_diem": 0.0,
            "diem_dat_duoc": 0.0,
            "cac_id_cau_hoi": set()
        }
    )

    chi_tiet = []

    for cau in de_noi_bo:
        ma_cau = cau["id_cau_hoi"]
        dap_an = chuan_hoa_cau_tra_loi(cau["dap_an"])
        tra_loi = chuan_hoa_cau_tra_loi(cau_tra_loi.get(ma_cau, ""))
        diem = float(cau.get("diem", 1))

        if diem < 0:
            raise ValueError(f"Điểm câu hỏi {ma_cau} không được âm.")

        dung = tra_loi == dap_an
        diem_nhan_duoc = diem if dung else 0.0

        tong_diem += diem
        diem_dat_duoc += diem_nhan_duoc
        so_cau_dung += int(dung)

        id_kien_thuc = cau.get("id_toan_cuc")

        if not id_kien_thuc:
            raise ValueError(f"Câu hỏi {ma_cau} thiếu id_toan_cuc.")

        thong_ke = thong_ke_kien_thuc[id_kien_thuc]
        thong_ke["id_toan_cuc"] = id_kien_thuc
        thong_ke["ten_kien_thuc"] = cau.get("ten_kien_thuc", "")
        thong_ke["mon"] = cau.get("mon", "")
        thong_ke["phan_mon"] = cau.get("phan_mon")
        thong_ke["so_cau"] += 1
        thong_ke["so_cau_dung"] += int(dung)
        thong_ke["tong_diem"] += diem
        thong_ke["diem_dat_duoc"] += diem_nhan_duoc
        thong_ke["cac_id_cau_hoi"].add(ma_cau)

        chi_tiet.append({
            "id_cau_hoi": ma_cau,
            "id_toan_cuc": id_kien_thuc,
            "tra_loi": tra_loi,
            "dung": dung,
            "diem_dat_duoc": diem_nhan_duoc,
            "diem_toi_da": diem,
            "dap_an_dung": dap_an,
            "giai_thich": cau.get("giai_thich", "")
        })

    ket_qua_kien_thuc = []

    for thong_ke in thong_ke_kien_thuc.values():
        ty_le = (
            thong_ke["diem_dat_duoc"] / thong_ke["tong_diem"] * 100
            if thong_ke["tong_diem"] > 0
            else 0
        )
        so_cau_hoi_khac_nhau = len(thong_ke["cac_id_cau_hoi"])

        ket_qua_kien_thuc.append({
            "id_toan_cuc": thong_ke["id_toan_cuc"],
            "ten_kien_thuc": thong_ke["ten_kien_thuc"],
            "mon": thong_ke["mon"],
            "phan_mon": thong_ke["phan_mon"],
            "so_cau": thong_ke["so_cau"],
            "so_cau_dung": thong_ke["so_cau_dung"],
            "tong_diem": thong_ke["tong_diem"],
            "diem_dat_duoc": thong_ke["diem_dat_duoc"],
            "ty_le": round(ty_le, 2),
            "so_cau_hoi_khac_nhau": so_cau_hoi_khac_nhau,
            "muc_do": danh_gia_muc_do(ty_le, so_cau_hoi_khac_nhau)
        })

    ty_le_tong = diem_dat_duoc / tong_diem * 100 if tong_diem > 0 else 0.0

    ket_qua = {
        "tong_so_cau": len(de_noi_bo),
        "so_cau_dung": so_cau_dung,
        "tong_diem": tong_diem,
        "diem_dat_duoc": diem_dat_duoc,
        "ty_le": round(ty_le_tong, 2),
        "chi_tiet": chi_tiet,
        "ket_qua_theo_kien_thuc": ket_qua_kien_thuc,
        "luu_knowledge": None
    }

    if ma_hoc_sinh is not None:
        try:
            from .Knowledge_Profile import ghi_nhan_lan_kiem_tra
        except ImportError:
            from Knowledge_Profile import ghi_nhan_lan_kiem_tra

        ket_qua["luu_knowledge"] = ghi_nhan_lan_kiem_tra(
            ma_hoc_sinh=ma_hoc_sinh,
            de_noi_bo=de_noi_bo,
            ket_qua=ket_qua,
            ma_phien=ma_phien,
            metadata={
                "nguon": "Knowledge_Assessor.cham_bai"
            }
        )

    return ket_qua
