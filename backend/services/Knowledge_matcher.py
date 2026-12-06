import hashlib
import json
import threading
from collections import OrderedDict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


SO_BO_NHO_DEM_TFIDF_TOI_DA = 8
_khoa_cache = threading.RLock()
_cache_tfidf = OrderedDict()


def _lay_van_ban_database(danh_sach_kien_thuc):
    cac_van_ban = []

    for vi_tri, item in enumerate(danh_sach_kien_thuc):
        if not isinstance(item, dict):
            raise ValueError(f"Bản ghi kiến thức tại vị trí {vi_tri} không hợp lệ.")

        van_ban = item.get("van_ban_doi_chieu")

        if not isinstance(van_ban, str) or not van_ban.strip():
            raise ValueError(
                f"Kiến thức tại vị trí {vi_tri} thiếu van_ban_doi_chieu hợp lệ."
            )

        cac_van_ban.append(van_ban.strip())

    return cac_van_ban


def _tao_fingerprint(cac_van_ban, danh_sach_kien_thuc):
    khoa = [
        item.get("id_toan_cuc") or [
            item.get("mon"),
            item.get("phan_mon"),
            item.get("ma_bai"),
            item.get("ma_muc"),
            item.get("ma_kien_thuc")
        ]
        for item in danh_sach_kien_thuc
    ]

    du_lieu = json.dumps(
        [khoa, cac_van_ban],
        ensure_ascii=False,
        separators=(",", ":")
    )

    return hashlib.sha256(du_lieu.encode("utf-8")).hexdigest()


def _lay_khoa_kien_thuc(item):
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


def _tao_ban_ghi(item, diem):
    return {
        "id_toan_cuc": item.get("id_toan_cuc"),
        "mon": item.get("mon"),
        "phan_mon": item.get("phan_mon"),
        "ma_bai": item.get("ma_bai"),
        "ten_bai": item.get("ten_bai"),
        "ma_muc": item.get("ma_muc"),
        "ten_muc": item.get("ten_muc"),
        "ma_kien_thuc": item.get("ma_kien_thuc"),
        "loai": item.get("loai", item.get("loai_kien_thuc")),
        "ten_kien_thuc": item.get("ten_kien_thuc"),
        "noi_dung": item.get("noi_dung"),
        "diem_tfidf": round(float(diem), 4)
    }


def _lay_mo_hinh_tfidf(danh_sach_kien_thuc):
    cac_van_ban = _lay_van_ban_database(danh_sach_kien_thuc)
    fingerprint = _tao_fingerprint(cac_van_ban, danh_sach_kien_thuc)

    with _khoa_cache:
        bo_nho = _cache_tfidf.get(fingerprint)

        if bo_nho is not None:
            _cache_tfidf.move_to_end(fingerprint)
            return bo_nho

        vectorizer = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(2, 5),
            sublinear_tf=True
        )

        ma_tran = vectorizer.fit_transform(cac_van_ban)
        bo_nho_moi = (vectorizer, ma_tran)
        _cache_tfidf[fingerprint] = bo_nho_moi
        _cache_tfidf.move_to_end(fingerprint)

        while len(_cache_tfidf) > SO_BO_NHO_DEM_TFIDF_TOI_DA:
            _cache_tfidf.popitem(last=False)

        return bo_nho_moi


def tim_kiem_tfidf_nhieu(danh_sach_truy_van, danh_sach_kien_thuc, top_k=5):
    if not isinstance(danh_sach_truy_van, (list, tuple)):
        raise TypeError("danh_sach_truy_van phải là danh sách chuỗi.")

    if type(top_k) is not int or top_k < 1:
        raise ValueError("top_k phải là số nguyên dương.")

    ket_qua_rong = [[] for _ in danh_sach_truy_van]

    vi_tri_hop_le = [
        i for i, van_ban in enumerate(danh_sach_truy_van)
        if isinstance(van_ban, str) and van_ban.strip()
    ]

    if not vi_tri_hop_le or not danh_sach_kien_thuc:
        return ket_qua_rong

    vectorizer, ma_tran_database = _lay_mo_hinh_tfidf(danh_sach_kien_thuc)
    van_ban_hop_le = [danh_sach_truy_van[i].strip() for i in vi_tri_hop_le]
    ma_tran_truy_van = vectorizer.transform(van_ban_hop_le)

    diem_tuong_dong = cosine_similarity(
        ma_tran_truy_van,
        ma_tran_database
    )

    for vi_tri, diem_theo_ban_ghi in zip(vi_tri_hop_le, diem_tuong_dong):
        ket_qua_theo_ma = {}

        for i, diem in enumerate(diem_theo_ban_ghi):
            item = danh_sach_kien_thuc[i]
            khoa = _lay_khoa_kien_thuc(item)

            if khoa not in ket_qua_theo_ma or diem > ket_qua_theo_ma[khoa]["diem_tfidf"]:
                ket_qua_theo_ma[khoa] = _tao_ban_ghi(item, diem)

        ket_qua = sorted(
            ket_qua_theo_ma.values(),
            key=lambda item: item["diem_tfidf"],
            reverse=True
        )

        ket_qua_rong[vi_tri] = ket_qua[:top_k]

    return ket_qua_rong


def tim_kiem_tfidf(van_ban, danh_sach_kien_thuc, top_k=5):
    if not isinstance(van_ban, str) or not van_ban.strip():
        return []

    return tim_kiem_tfidf_nhieu(
        [van_ban],
        danh_sach_kien_thuc,
        top_k=top_k
    )[0]


def xoa_cache_tfidf_trong_ram():
    with _khoa_cache:
        _cache_tfidf.clear()


def thong_tin_cache_tfidf():
    with _khoa_cache:
        return {
            "so_bo_tfidf_trong_ram": len(_cache_tfidf),
            "kich_thuoc_bo_nho_dem_toi_da": SO_BO_NHO_DEM_TFIDF_TOI_DA
        }
