from services.Knowledge_matcher import tim_kiem_tfidf_nhieu
from services.Semantic_matcher import (
    tim_kiem_semantic_nhieu,
    BATCH_SIZE_TRUY_VAN
)
import time

TRONG_SO_TFIDF = 0.3
TRONG_SO_SEMANTIC = 0.7


def _lay_khoa(item):
    id_toan_cuc = item.get("id_toan_cuc")

    if id_toan_cuc:
        return ("id", id_toan_cuc)

    return (
        item.get("mon", ""),
        item.get("phan_mon") or "",
        item.get("ma_bai", ""),
        item.get("ma_muc", ""),
        item.get("ma_kien_thuc", "")
    )


def _gop_hai_bo_ket_qua(ket_qua_tfidf, ket_qua_semantic, top_k):
    bang_diem = {}

    for item in ket_qua_tfidf:
        khoa = _lay_khoa(item)
        bang_diem[khoa] = dict(item)
        bang_diem[khoa]["diem_tfidf"] = item["diem_tfidf"]
        bang_diem[khoa]["diem_semantic"] = 0.0

    for item in ket_qua_semantic:
        khoa = _lay_khoa(item)

        if khoa not in bang_diem:
            bang_diem[khoa] = dict(item)
            bang_diem[khoa]["diem_tfidf"] = 0.0

        bang_diem[khoa]["diem_semantic"] = item["diem_semantic"]

    ket_qua = list(bang_diem.values())

    for item in ket_qua:
        item["diem_hybrid"] = round(
            TRONG_SO_TFIDF * item["diem_tfidf"]
            + TRONG_SO_SEMANTIC * item["diem_semantic"],
            4
        )

    ket_qua.sort(
        key=lambda item: item["diem_hybrid"],
        reverse=True
    )

    return ket_qua[:top_k]


def tim_kiem_hybrid_nhieu(
    danh_sach_truy_van,
    danh_sach_kien_thuc,
    top_k=5,
    batch_size=BATCH_SIZE_TRUY_VAN
):
    if not isinstance(danh_sach_truy_van, (list, tuple)):
        raise TypeError("danh_sach_truy_van phải là danh sách chuỗi.")

    if type(top_k) is not int or top_k < 1:
        raise ValueError("top_k phải là số nguyên dương.")

    if not danh_sach_kien_thuc:
        return [[] for _ in danh_sach_truy_van]

    ket_qua_tfidf = tim_kiem_tfidf_nhieu(
        danh_sach_truy_van,
        danh_sach_kien_thuc,
        top_k=len(danh_sach_kien_thuc)
    )

    ket_qua_semantic = tim_kiem_semantic_nhieu(
        danh_sach_truy_van,
        danh_sach_kien_thuc,
        top_k=len(danh_sach_kien_thuc),
        batch_size=batch_size
    )

    return [
        _gop_hai_bo_ket_qua(tfidf, semantic, top_k)
        for tfidf, semantic in zip(ket_qua_tfidf, ket_qua_semantic)
    ]


def tim_kiem_hybrid(van_ban, danh_sach_kien_thuc, top_k=5):
    if not isinstance(van_ban, str) or not van_ban.strip():
        return []

    return tim_kiem_hybrid_nhieu(
        [van_ban],
        danh_sach_kien_thuc,
        top_k=top_k
    )[0]
