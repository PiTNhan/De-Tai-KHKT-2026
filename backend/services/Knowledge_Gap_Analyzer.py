from collections import Counter

from services.Outline_analyzer import phan_tich_de_cuong
from services.Knowledge_Profile import lay_ho_so_knowledge


NHOM_TRANG_THAI = {
    "chua_nam_vung": {
        "phan_loai": "can_hoc_lai",
        "hanh_dong": "Uu tien hoc lai kien thuc nay va lam bai tap co huong dan."
    },
    "dang_cung_co": {
        "phan_loai": "can_cung_co",
        "hanh_dong": "Tiep tuc luyen tap de cung co kien thuc nay."
    },
    "chua_du_du_lieu": {
        "phan_loai": "can_kiem_tra_bo_sung",
        "hanh_dong": "Can them cau hoi khac nhau de danh gia dang tin cay hon."
    },
    "chua_danh_gia": {
        "phan_loai": "chua_danh_gia",
        "hanh_dong": "Can kiem tra kien thuc nay truoc khi ket luan hoc sinh da nam vung hay chua."
    },
    "da_nam_vung": {
        "phan_loai": "da_nam_vung",
        "hanh_dong": "Co the chuyen sang kien thuc tiep theo va on tap dinh ky."
    }
}


THU_TU_UU_TIEN = {
    "chua_nam_vung": 1,
    "dang_cung_co": 2,
    "chua_du_du_lieu": 3,
    "chua_danh_gia": 4,
    "da_nam_vung": 5
}


def _chuan_hoa_bo_loc(mon, phan_mon):
    if mon in ("Vật lí", "Hóa học", "Sinh học"):
        return "KHTN", mon
    return mon, phan_mon


def _kiem_tra_ma_hoc_sinh(ma_hoc_sinh):
    if not isinstance(ma_hoc_sinh, str) or not ma_hoc_sinh.strip():
        raise ValueError("Ma hoc sinh khong hop le.")
    if len(ma_hoc_sinh.strip()) > 128:
        raise ValueError("Ma hoc sinh khong duoc dai qua 128 ky tu.")
    return ma_hoc_sinh.strip()


def phan_tich_khoang_trong_knowledge(
    van_ban,
    ma_hoc_sinh,
    mon=None,
    phan_mon=None,
    top_k_moi_doan=3
):
    ma_hoc_sinh = _kiem_tra_ma_hoc_sinh(ma_hoc_sinh)

    ket_qua_de_cuong = phan_tich_de_cuong(
        van_ban=van_ban,
        mon=mon,
        phan_mon=phan_mon,
        top_k_moi_doan=top_k_moi_doan
    )

    mon_ho_so, phan_mon_ho_so = _chuan_hoa_bo_loc(mon, phan_mon)

    ho_so = lay_ho_so_knowledge(
        ma_hoc_sinh=ma_hoc_sinh,
        mon=mon_ho_so,
        phan_mon=phan_mon_ho_so
    )

    danh_sach_ho_so = ho_so.get("danh_sach_kien_thuc")
    if not isinstance(danh_sach_ho_so, list):
        raise ValueError("Ho so Knowledge khong co danh sach kien thuc hop le.")

    bang_ho_so = {}
    for item in danh_sach_ho_so:
        id_toan_cuc = item.get("id_toan_cuc")
        if not id_toan_cuc:
            raise ValueError("Ho so co kien thuc thieu id_toan_cuc.")
        if id_toan_cuc in bang_ho_so:
            raise ValueError(f"Ho so co ID kien thuc bi trung: {id_toan_cuc}")
        bang_ho_so[id_toan_cuc] = item

    danh_sach_match = ket_qua_de_cuong.get("kien_thuc_tong_hop")
    if not isinstance(danh_sach_match, list):
        raise ValueError("Ket qua phan tich de cuong khong co danh sach kien thuc hop le.")

    danh_sach_ket_hop = []
    so_khong_co_ho_so = 0
    dem_trang_thai = Counter()

    for kien_thuc_match in danh_sach_match:
        id_toan_cuc = kien_thuc_match.get("id_toan_cuc")
        if not id_toan_cuc:
            so_khong_co_ho_so += 1
            continue

        kien_thuc_ho_so = bang_ho_so.get(id_toan_cuc)
        if kien_thuc_ho_so is None:
            so_khong_co_ho_so += 1
            continue

        muc_do = kien_thuc_ho_so.get("muc_do", "khong_xac_dinh")
        thong_tin_nhom = NHOM_TRANG_THAI.get(
            muc_do,
            {
                "phan_loai": "khong_xac_dinh",
                "hanh_dong": "Can kiem tra lai du lieu Knowledge cua kien thuc nay."
            }
        )

        ban_ghi = dict(kien_thuc_match)
        ban_ghi.update({
            "muc_do_hien_tai": muc_do,
            "phan_loai_khoang_trong": thong_tin_nhom["phan_loai"],
            "hanh_dong_de_xuat": thong_tin_nhom["hanh_dong"],
            "so_lan_tra_loi": kien_thuc_ho_so.get("so_lan_tra_loi", 0),
            "so_cau_hoi_khac_nhau": kien_thuc_ho_so.get("so_cau_hoi_khac_nhau", 0),
            "so_cau_dung": kien_thuc_ho_so.get("so_cau_dung", 0),
            "ty_le_dung": kien_thuc_ho_so.get("ty_le_dung"),
            "do_tin_cay_knowledge": kien_thuc_ho_so.get("do_tin_cay", 0),
            "lan_lam_gan_nhat": kien_thuc_ho_so.get("lan_lam_gan_nhat")
        })

        danh_sach_ket_hop.append(ban_ghi)
        dem_trang_thai[muc_do] += 1

    danh_sach_ket_hop.sort(
        key=lambda item: (
            THU_TU_UU_TIEN.get(item["muc_do_hien_tai"], 99),
            -(item.get("diem_hybrid") or 0),
            item.get("ten_kien_thuc") or ""
        )
    )

    tong_so = len(danh_sach_ket_hop)
    so_can_hoc_lai = dem_trang_thai["chua_nam_vung"]
    so_can_cung_co = dem_trang_thai["dang_cung_co"]
    so_can_danh_gia = (
        dem_trang_thai["chua_danh_gia"]
        + dem_trang_thai["chua_du_du_lieu"]
    )

    return {
        "thanh_cong": True,
        "ma_hoc_sinh": ma_hoc_sinh,
        "mon": ket_qua_de_cuong.get("mon"),
        "phan_mon": ket_qua_de_cuong.get("phan_mon"),
        "tong_quan": {
            "tong_so_kien_thuc_tim_thay_trong_de_cuong": tong_so,
            "can_hoc_lai": so_can_hoc_lai,
            "can_cung_co": so_can_cung_co,
            "chua_du_du_lieu": dem_trang_thai["chua_du_du_lieu"],
            "chua_danh_gia": dem_trang_thai["chua_danh_gia"],
            "da_nam_vung": dem_trang_thai["da_nam_vung"],
            "can_danh_gia_bo_sung": so_can_danh_gia,
            "khong_tim_thay_trong_ho_so": so_khong_co_ho_so
        },
        "kien_thuc": danh_sach_ket_hop,
        "cac_doan": ket_qua_de_cuong.get("cac_doan", []),
        "ghi_chu": [
            "Danh sach kien thuc la ket qua goi y tu bo may tim kiem de cuong, can doi chieu lai neu diem khop thap.",
            "Diem hybrid la diem xep hang, khong phai xac suat dung hay phan tram hoc sinh da nam vung.",
            "Kien thuc chua du du lieu hoac chua danh gia khong duoc ket luan la hoc sinh khong biet kien thuc do."
        ]
    }
