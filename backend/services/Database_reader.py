
import json
import hashlib
from pathlib import Path


THU_MUC_GOC = Path(__file__).resolve().parents[2]
DATABASE_GOC = THU_MUC_GOC / "database"

DATABASE_TOAN = DATABASE_GOC / "Toan 9"

THU_MUC_PHAN_MON = {
    "Vật lí": DATABASE_GOC / "vat_li",
    "Hóa học": DATABASE_GOC / "hoa_hoc",
    "Sinh học": DATABASE_GOC / "sinh_hoc"
}


CAC_LOAI_TOAN = [
    "khai_niem",
    "tinh_chat",
    "cong_thuc",
    "ky_nang",
    "dang_bai"
]


CAC_LOAI_KHTN = {
    "Vật lí": [
        "khai_niem",
        "dai_luong",
        "dinh_luat",
        "cong_thuc",
        "hien_tuong",
        "qua_trinh",
        "thi_nghiem",
        "thiet_bi",
        "ung_dung",
        "bang_so_lieu"
    ],

    "Hóa học": [
        "khai_niem",
        "chat",
        "tinh_chat",
        "phan_ung",
        "phuong_trinh",
        "dieu_che",
        "thi_nghiem",
        "ung_dung"
    ],

    "Sinh học": [
        "khai_niem",
        "cau_tao",
        "chuc_nang",
        "qua_trinh",
        "co_che",
        "quy_luat",
        "moi_quan_he",
        "phan_loai",
        "thi_nghiem",
        "ung_dung"
    ]
}


def doc_json_trong_thu_muc(thu_muc):
    danh_sach_bai = []

    if not thu_muc.exists():
        return danh_sach_bai

    for file_json in sorted(thu_muc.rglob("*.json")):
        with open(file_json, "r", encoding="utf-8") as f:
            noi_dung = f.read()

        if not noi_dung.strip():
            continue

        try:
            bai = json.loads(noi_dung)

        except json.JSONDecodeError as e:
            raise ValueError(
                f"Lỗi khi đọc file {file_json}: {e}"
            ) from e

        if not isinstance(bai, dict):
            raise ValueError(
                f"Dữ liệu JSON không phải object: {file_json}"
            )

        danh_sach_bai.append(bai)

    return danh_sach_bai


def lay_bai_toan():
    return doc_json_trong_thu_muc(DATABASE_TOAN)


def lay_bai():
    return lay_bai_toan()


def lay_bai_khtn(phan_mon=None):
    danh_sach_bai = []

    if phan_mon is not None:
        for ten, thu_muc in THU_MUC_PHAN_MON.items():
            if phan_mon == thu_muc.name:
                phan_mon = ten
                break

        if phan_mon not in THU_MUC_PHAN_MON:
            raise ValueError(
                f"Phân môn không hợp lệ: {phan_mon}"
            )

        cac_thu_muc = {
            phan_mon: THU_MUC_PHAN_MON[phan_mon]
        }

    else:
        cac_thu_muc = THU_MUC_PHAN_MON

    for ten_phan_mon, thu_muc in cac_thu_muc.items():
        cac_bai = doc_json_trong_thu_muc(thu_muc)

        for bai in cac_bai:
            bai["_phan_mon"] = ten_phan_mon
            danh_sach_bai.append(bai)

    return danh_sach_bai


def gia_tri_thanh_chu(gia_tri):
    if gia_tri is None:
        return ""

    if isinstance(gia_tri, dict):
        return " ".join(
            gia_tri_thanh_chu(v)
            for v in gia_tri.values()
        )

    if isinstance(gia_tri, list):
        return " ".join(
            gia_tri_thanh_chu(v)
            for v in gia_tri
        )

    return str(gia_tri)


def tao_van_ban_doi_chieu(
    ten_chuong,
    ten_bai,
    ten_muc,
    item
):
    cac_phan = [
        ten_chuong,
        ten_bai,
        ten_muc,
        item.get("ten", ""),
        item.get("noi_dung", "")
    ]

    for khoa, gia_tri in item.items():
        if khoa not in ("id", "ten", "noi_dung"):
            cac_phan.append(
                gia_tri_thanh_chu(gia_tri)
            )

    return " ".join(
        str(x).strip()
        for x in cac_phan
        if x is not None and str(x).strip()
    )


def tao_id_toan_cuc(
    mon,
    phan_mon,
    ma_bai,
    ma_muc,
    ma_kien_thuc,
    loai
):
    khoa = {
        "mon": mon,
        "phan_mon": phan_mon or "",
        "ma_bai": ma_bai,
        "ma_muc": ma_muc,
        "ma_kien_thuc": ma_kien_thuc,
        "loai": loai
    }

    chuoi = json.dumps(
        khoa,
        ensure_ascii=False,
        sort_keys=True
    )

    return hashlib.sha256(
        chuoi.encode("utf-8")
    ).hexdigest()


def lay_khoa_kien_thuc(item):
    if item.get("id_toan_cuc"):
        return item["id_toan_cuc"]

    return (
        item.get("mon", ""),
        item.get("phan_mon") or "",
        item.get("ma_bai", ""),
        item.get("ma_muc", ""),
        item.get("ma_kien_thuc", ""),
        item.get("loai", "")
    )


def chuan_hoa_kien_thuc_toan(danh_sach_bai):
    danh_sach = []

    for bai in danh_sach_bai:
        chuong = bai.get("chuong") or {}
        thong_tin_bai = bai.get("bai") or {}

        for muc in bai.get("muc", []):
            for loai in CAC_LOAI_TOAN:
                cac_item = muc.get(loai, [])

                for item in cac_item:
                    ten = gia_tri_thanh_chu(
                        item.get("ten", "")
                    )

                    noi_dung = gia_tri_thanh_chu(
                        item.get("noi_dung", "")
                    )

                    thong_tin_bo_sung = {
                        k: v
                        for k, v in item.items()
                        if k not in ("id", "ten", "noi_dung")
                    }

                    ma_bai = bai.get("id", "")
                    ma_muc = muc.get("id", "")
                    ma_kien_thuc = item.get("id", "")

                    ban_ghi = {
                        "id": ma_kien_thuc,
                        "mon": "Toán",
                        "phan_mon": None,

                        "ma_chuong": chuong.get("id", ""),
                        "ten_chuong": chuong.get("ten", ""),

                        "ma_bai": ma_bai,
                        "ten_bai": thong_tin_bai.get("ten", ""),

                        "ma_muc": ma_muc,
                        "ten_muc": muc.get("ten", ""),

                        "ma_kien_thuc": ma_kien_thuc,

                        "loai": loai,
                        "loai_kien_thuc": loai,

                        "ten_kien_thuc": ten,
                        "noi_dung": noi_dung,

                        "bieu_thuc": item.get("bieu_thuc", ""),

                        "thong_tin_bo_sung": thong_tin_bo_sung
                    }

                    ban_ghi["van_ban_doi_chieu"] = (
                        tao_van_ban_doi_chieu(
                            ban_ghi["ten_chuong"],
                            ban_ghi["ten_bai"],
                            ban_ghi["ten_muc"],
                            item
                        )
                    )

                    ban_ghi["id_toan_cuc"] = tao_id_toan_cuc(
                        ban_ghi["mon"],
                        None,
                        ma_bai,
                        ma_muc,
                        ma_kien_thuc,
                        loai
                    )

                    danh_sach.append(ban_ghi)

    return danh_sach


def chuan_hoa_kien_thuc_khtn(danh_sach_bai):
    danh_sach = []

    for bai in danh_sach_bai:
        phan_mon = bai.get("_phan_mon", "")

        if phan_mon not in CAC_LOAI_KHTN:
            continue

        cac_loai = CAC_LOAI_KHTN[phan_mon]

        chuong = bai.get("chuong") or {}
        thong_tin_bai = bai.get("bai") or {}

        for muc in bai.get("muc", []):
            for loai in cac_loai:
                cac_item = muc.get(loai, [])

                for item in cac_item:
                    ten = gia_tri_thanh_chu(
                        item.get("ten", "")
                    )

                    noi_dung = gia_tri_thanh_chu(
                        item.get("noi_dung", "")
                    )

                    thong_tin_bo_sung = {
                        k: v
                        for k, v in item.items()
                        if k not in ("id", "ten", "noi_dung")
                    }

                    ma_bai = bai.get("id", "")
                    ma_muc = muc.get("id", "")
                    ma_kien_thuc = item.get("id", "")

                    ban_ghi = {
                        "id": ma_kien_thuc,
                        "mon": "KHTN",
                        "phan_mon": phan_mon,

                        "ma_chuong": chuong.get("id", ""),
                        "ten_chuong": chuong.get("ten", ""),

                        "ma_bai": ma_bai,
                        "ten_bai": thong_tin_bai.get("ten", ""),

                        "ma_muc": ma_muc,
                        "ten_muc": muc.get("ten", ""),

                        "ma_kien_thuc": ma_kien_thuc,

                        "loai": loai,
                        "loai_kien_thuc": loai,

                        "ten_kien_thuc": ten,
                        "noi_dung": noi_dung,

                        "bieu_thuc": item.get("bieu_thuc", ""),

                        "thong_tin_bo_sung": thong_tin_bo_sung
                    }

                    ban_ghi["van_ban_doi_chieu"] = (
                        tao_van_ban_doi_chieu(
                            ban_ghi["ten_chuong"],
                            ban_ghi["ten_bai"],
                            ban_ghi["ten_muc"],
                            item
                        )
                    )

                    ban_ghi["id_toan_cuc"] = tao_id_toan_cuc(
                        ban_ghi["mon"],
                        phan_mon,
                        ma_bai,
                        ma_muc,
                        ma_kien_thuc,
                        loai
                    )

                    danh_sach.append(ban_ghi)

    return danh_sach


def lay_danh_sach_kien_thuc(mon=None, phan_mon=None):
    danh_sach = []

    if mon in THU_MUC_PHAN_MON:
        phan_mon = mon
        mon = "KHTN"

    if phan_mon is not None:
        for ten, thu_muc in THU_MUC_PHAN_MON.items():
            if phan_mon == thu_muc.name:
                phan_mon = ten
                break

    bai_toan = lay_bai_toan()

    danh_sach.extend(
        chuan_hoa_kien_thuc_toan(bai_toan)
    )

    bai_khtn = lay_bai_khtn()

    danh_sach.extend(
        chuan_hoa_kien_thuc_khtn(bai_khtn)
    )

    if mon is not None:
        danh_sach = [
            item
            for item in danh_sach
            if item["mon"] == mon
        ]

    if phan_mon is not None:
        danh_sach = [
            item
            for item in danh_sach
            if item["phan_mon"] == phan_mon
        ]

    return danh_sach
