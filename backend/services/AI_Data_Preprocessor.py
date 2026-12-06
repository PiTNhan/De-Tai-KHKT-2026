
from pathlib import Path
import json


CAC_TRUONG_NOI_DUNG = [
    "noi_dung",
    "bieu_thuc",
    "phuong_trinh",
    "cong_thuc"
]


def doc_json(duong_dan):
    duong_dan = Path(duong_dan)

    if not duong_dan.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file: {duong_dan}"
        )

    try:
        with duong_dan.open("r", encoding="utf-8") as file:
            du_lieu = json.load(file)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"File JSON không hợp lệ: {e}"
        ) from e

    if not isinstance(du_lieu, dict):
        raise ValueError(
            "Dữ liệu JSON phải có cấu trúc object."
        )

    return du_lieu


def co_noi_dung(record):
    for truong in CAC_TRUONG_NOI_DUNG:
        gia_tri = record.get(truong)

        if isinstance(gia_tri, str) and gia_tri.strip():
            return True

        if isinstance(gia_tri, list) and gia_tri:
            return True

        if isinstance(gia_tri, dict) and gia_tri:
            return True

    return False


def chuan_hoa_kien_thuc(du_lieu):
    if not isinstance(du_lieu, dict):
        raise ValueError("Dữ liệu đầu vào phải là object.")

    muc_list = du_lieu.get("muc")

    if not isinstance(muc_list, list):
        raise ValueError("Không tìm thấy danh sách muc hợp lệ.")

    ket_qua = []
    canh_bao = []
    cac_id = set()

    for chi_so_muc, muc in enumerate(muc_list):
        if not isinstance(muc, dict):
            canh_bao.append(
                f"Mục thứ {chi_so_muc + 1} không hợp lệ."
            )
            continue

        ma_muc = muc.get("id")
        ten_muc = muc.get("ten")

        if not ten_muc:
            canh_bao.append(
                f"Mục thứ {chi_so_muc + 1} thiếu tên."
            )

        for loai_kien_thuc, danh_sach in muc.items():
            if not isinstance(danh_sach, list):
                continue

            if loai_kien_thuc in ["id", "ten"]:
                continue

            for chi_so, item in enumerate(danh_sach):
                if not isinstance(item, dict):
                    canh_bao.append(
                        f"Mục {ma_muc}: phần {loai_kien_thuc}, "
                        f"phần tử {chi_so + 1} không hợp lệ."
                    )
                    continue

                ma_kien_thuc = item.get("id")
                ten_kien_thuc = item.get("ten")

                khoa = (
                    du_lieu.get("id"),
                    ma_muc,
                    loai_kien_thuc,
                    ma_kien_thuc
                )

                if ma_kien_thuc:
                    if khoa in cac_id:
                        canh_bao.append(
                            f"ID kiến thức bị trùng: {khoa}"
                        )
                    else:
                        cac_id.add(khoa)

                if not ten_kien_thuc:
                    canh_bao.append(
                        f"Kiến thức tại mục {ma_muc}, "
                        f"nhóm {loai_kien_thuc}, "
                        f"vị trí {chi_so + 1} thiếu tên."
                    )

                du_lieu_kien_thuc = {
                    "id": ma_kien_thuc,
                    "ten": ten_kien_thuc,
                    "noi_dung": item.get("noi_dung"),
                    "bieu_thuc": item.get("bieu_thuc"),
                    "phuong_trinh": item.get("phuong_trinh"),
                    "cong_thuc": item.get("cong_thuc")
                }

                hop_le = co_noi_dung(du_lieu_kien_thuc)

                if not hop_le:
                    canh_bao.append(
                        f"Kiến thức {ma_kien_thuc or ten_kien_thuc} "
                        f"chưa có nội dung."
                    )

                ket_qua.append({
                    "mon": du_lieu.get("mon"),
                    "lop": du_lieu.get("lop"),
                    "ma_chuong": (
                        du_lieu.get("chuong", {}).get("id")
                        if isinstance(du_lieu.get("chuong"), dict)
                        else None
                    ),
                    "ten_chuong": (
                        du_lieu.get("chuong", {}).get("ten")
                        if isinstance(du_lieu.get("chuong"), dict)
                        else None
                    ),
                    "ma_bai": du_lieu.get("id"),
                    "so_bai": (
                        du_lieu.get("bai", {}).get("so")
                        if isinstance(du_lieu.get("bai"), dict)
                        else None
                    ),
                    "ten_bai": (
                        du_lieu.get("bai", {}).get("ten")
                        if isinstance(du_lieu.get("bai"), dict)
                        else None
                    ),
                    "ma_muc": ma_muc,
                    "ten_muc": ten_muc,
                    "loai_kien_thuc": loai_kien_thuc,
                    **du_lieu_kien_thuc,
                    "co_noi_dung": hop_le
                })

    return {
        "thong_tin": {
            "mon": du_lieu.get("mon"),
            "lop": du_lieu.get("lop"),
            "ma_bai": du_lieu.get("id"),
            "ten_bai": (
                du_lieu.get("bai", {}).get("ten")
                if isinstance(du_lieu.get("bai"), dict)
                else None
            )
        },
        "tong_so": len(ket_qua),
        "so_co_noi_dung": sum(
            1 for item in ket_qua
            if item["co_noi_dung"]
        ),
        "so_thieu_noi_dung": sum(
            1 for item in ket_qua
            if not item["co_noi_dung"]
        ),
        "kien_thuc": ket_qua,
        "canh_bao": canh_bao
    }


def xu_ly_file(duong_dan):
    du_lieu = doc_json(duong_dan)
    return chuan_hoa_kien_thuc(du_lieu)


def lay_kien_thuc_co_noi_dung(ket_qua):
    if not isinstance(ket_qua, dict):
        raise ValueError("Kết quả đầu vào không hợp lệ.")

    return [
        item
        for item in ket_qua.get("kien_thuc", [])
        if item.get("co_noi_dung") is True
    ]
