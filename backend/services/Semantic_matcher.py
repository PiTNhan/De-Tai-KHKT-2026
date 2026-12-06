
import hashlib
import json
import os
import threading
import time
from collections import OrderedDict, defaultdict, deque
from pathlib import Path

import numpy as np
from FlagEmbedding import BGEM3FlagModel
from sklearn.metrics.pairwise import cosine_similarity


TEN_MO_HINH = "BAAI/bge-m3"
MAX_LENGTH = 512
BATCH_SIZE_TRUY_VAN = 4
BATCH_SIZE_DATABASE = 2
SO_BO_NHO_DEM_TOI_DA = 8

THU_MUC_BACKEND = Path(__file__).resolve().parents[1]
THU_MUC_LUU = THU_MUC_BACKEND / "data"
FILE_EMBEDDING_CU = THU_MUC_LUU / "bge_m3_embeddings.npy"
FILE_THONG_TIN_CU = THU_MUC_LUU / "bge_m3_metadata.json"

_mo_hinh = None
_khoa_mo_hinh = threading.RLock()
_khoa_cache = threading.RLock()
_khoa_encode = threading.RLock()
_cache_embedding = OrderedDict()


def _lay_van_ban_database(danh_sach_kien_thuc):
    van_ban = []

    for vi_tri, item in enumerate(danh_sach_kien_thuc):
        if not isinstance(item, dict):
            raise ValueError(
                f"Bản ghi kiến thức tại vị trí {vi_tri} không hợp lệ."
            )

        noi_dung = item.get("van_ban_doi_chieu")

        if not isinstance(noi_dung, str) or not noi_dung.strip():
            raise ValueError(
                f"Kiến thức tại vị trí {vi_tri} thiếu van_ban_doi_chieu hợp lệ."
            )

        van_ban.append(noi_dung.strip())

    return van_ban


def _tao_fingerprint(danh_sach_van_ban):
    noi_dung = json.dumps(
        {
            "model": TEN_MO_HINH,
            "max_length": MAX_LENGTH,
            "texts": danh_sach_van_ban
        },
        ensure_ascii=False,
        separators=(",", ":")
    )

    return hashlib.sha256(noi_dung.encode("utf-8")).hexdigest()


def lay_mo_hinh():
    global _mo_hinh

    if _mo_hinh is None:
        with _khoa_mo_hinh:
            if _mo_hinh is None:
                _mo_hinh = BGEM3FlagModel(
                    TEN_MO_HINH,
                    use_fp16=False
                )

    return _mo_hinh


def tao_embedding(
    van_ban,
    batch_size=BATCH_SIZE_TRUY_VAN,
    max_length=MAX_LENGTH
):
    if isinstance(van_ban, str):
        danh_sach_van_ban = [van_ban]
    elif isinstance(van_ban, (list, tuple)):
        danh_sach_van_ban = list(van_ban)
    else:
        raise TypeError(
            "van_ban phải là chuỗi hoặc danh sách chuỗi."
        )

    if not danh_sach_van_ban:
        return np.empty((0, 0), dtype=np.float32)

    if any(
        not isinstance(item, str) or not item.strip()
        for item in danh_sach_van_ban
    ):
        raise ValueError(
            "Danh sách văn bản có phần tử rỗng hoặc không phải chuỗi."
        )

    if type(batch_size) is not int or batch_size < 1:
        raise ValueError("batch_size phải là số nguyên dương.")

    if type(max_length) is not int or max_length < 1:
        raise ValueError("max_length phải là số nguyên dương.")

    mo_hinh = lay_mo_hinh()

    with _khoa_encode:
        ket_qua = mo_hinh.encode(
            danh_sach_van_ban,
            batch_size=batch_size,
            max_length=max_length
        )

    embedding = np.asarray(
        ket_qua["dense_vecs"],
        dtype=np.float32
    )

    if (
        embedding.ndim != 2
        or embedding.shape[0] != len(danh_sach_van_ban)
    ):
        raise RuntimeError(
            "BGE-M3 trả về embedding có kích thước không hợp lệ."
        )

    return embedding


def _them_cache_ram(fingerprint, embedding):
    _cache_embedding[fingerprint] = embedding
    _cache_embedding.move_to_end(fingerprint)

    while len(_cache_embedding) > SO_BO_NHO_DEM_TOI_DA:
        _cache_embedding.popitem(last=False)


def _luu_embedding_cache(fingerprint, embedding):
    THU_MUC_LUU.mkdir(parents=True, exist_ok=True)

    file_embedding = (
        THU_MUC_LUU
        / f"bge_m3_embeddings_{fingerprint[:20]}.npy"
    )

    file_metadata = (
        THU_MUC_LUU
        / f"bge_m3_metadata_{fingerprint[:20]}.json"
    )

    file_tam_embedding = file_embedding.with_suffix(".tmp")
    file_tam_metadata = file_metadata.with_suffix(".tmp")

    with open(file_tam_embedding, "wb") as f:
        np.save(f, embedding, allow_pickle=False)

    with open(file_tam_metadata, "w", encoding="utf-8") as f:
        json.dump(
            {
                "fingerprint": fingerprint,
                "model": TEN_MO_HINH,
                "max_length": MAX_LENGTH,
                "so_ban_ghi": int(embedding.shape[0]),
                "chieu_embedding": int(embedding.shape[1])
            },
            f,
            ensure_ascii=False
        )

    os.replace(file_tam_embedding, file_embedding)
    os.replace(file_tam_metadata, file_metadata)


def _doc_cache_cu_neu_khop(danh_sach_van_ban):
    if (
        not FILE_EMBEDDING_CU.exists()
        or not FILE_THONG_TIN_CU.exists()
    ):
        return None

    try:
        with open(FILE_THONG_TIN_CU, "r", encoding="utf-8") as f:
            metadata_cu = json.load(f)

        if not isinstance(metadata_cu, list):
            return None

        embedding = np.load(
            FILE_EMBEDDING_CU,
            allow_pickle=False
        )

        if (
            embedding.ndim != 2
            or embedding.shape[0] != len(metadata_cu)
        ):
            return None

        embedding = np.asarray(
            embedding,
            dtype=np.float32
        )

        if metadata_cu == danh_sach_van_ban:
            return embedding

        vi_tri_theo_van_ban = defaultdict(deque)

        for vi_tri, van_ban in enumerate(metadata_cu):
            vi_tri_theo_van_ban[van_ban].append(vi_tri)

        cac_vi_tri = []

        for van_ban in danh_sach_van_ban:
            cac_vi_tri_kha_dung = vi_tri_theo_van_ban.get(van_ban)

            if not cac_vi_tri_kha_dung:
                return None

            cac_vi_tri.append(
                cac_vi_tri_kha_dung.popleft()
            )

        return embedding[
            np.asarray(cac_vi_tri, dtype=np.int64)
        ]

    except (
        OSError,
        ValueError,
        json.JSONDecodeError
    ):
        return None


def lay_embedding_co_so_du_lieu(danh_sach_kien_thuc):
    if not danh_sach_kien_thuc:
        return np.empty((0, 0), dtype=np.float32)

    danh_sach_van_ban = _lay_van_ban_database(
        danh_sach_kien_thuc
    )

    fingerprint = _tao_fingerprint(
        danh_sach_van_ban
    )

    with _khoa_cache:
        embedding_ram = _cache_embedding.get(fingerprint)

        if embedding_ram is not None:
            _cache_embedding.move_to_end(fingerprint)
            return embedding_ram

        THU_MUC_LUU.mkdir(
            parents=True,
            exist_ok=True
        )

        file_embedding = (
            THU_MUC_LUU
            / f"bge_m3_embeddings_{fingerprint[:20]}.npy"
        )

        file_metadata = (
            THU_MUC_LUU
            / f"bge_m3_metadata_{fingerprint[:20]}.json"
        )

        if file_embedding.exists() and file_metadata.exists():
            try:
                with open(
                    file_metadata,
                    "r",
                    encoding="utf-8"
                ) as f:
                    metadata = json.load(f)

                if metadata.get("fingerprint") == fingerprint:
                    embedding = np.load(
                        file_embedding,
                        allow_pickle=False
                    )

                    if (
                        embedding.ndim == 2
                        and embedding.shape[0] == len(danh_sach_van_ban)
                    ):
                        embedding = np.asarray(
                            embedding,
                            dtype=np.float32
                        )

                        _them_cache_ram(
                            fingerprint,
                            embedding
                        )

                        return embedding

            except (
                OSError,
                ValueError,
                json.JSONDecodeError,
                AttributeError
            ):
                pass

        embedding_cu = _doc_cache_cu_neu_khop(
            danh_sach_van_ban
        )

        if embedding_cu is not None:
            _luu_embedding_cache(
                fingerprint,
                embedding_cu
            )

            _them_cache_ram(
                fingerprint,
                embedding_cu
            )

            return embedding_cu

        embedding_moi = tao_embedding(
            danh_sach_van_ban,
            batch_size=BATCH_SIZE_DATABASE,
            max_length=MAX_LENGTH
        )

        _luu_embedding_cache(
            fingerprint,
            embedding_moi
        )

        _them_cache_ram(
            fingerprint,
            embedding_moi
        )

        return embedding_moi


def _tao_ket_qua_semantic(
    diem_tuong_dong,
    danh_sach_kien_thuc,
    top_k
):
    so_luong = min(
        top_k,
        len(danh_sach_kien_thuc)
    )

    thu_tu = np.argsort(-diem_tuong_dong)[:so_luong]

    ket_qua = []

    for i in thu_tu:
        item = danh_sach_kien_thuc[int(i)]

        ket_qua.append({
            "id_toan_cuc": item.get("id_toan_cuc"),
            "mon": item.get("mon"),
            "phan_mon": item.get("phan_mon"),
            "ma_bai": item.get("ma_bai"),
            "ten_bai": item.get("ten_bai"),
            "ma_muc": item.get("ma_muc"),
            "ten_muc": item.get("ten_muc"),
            "ma_kien_thuc": item.get("ma_kien_thuc"),
            "loai": item.get(
                "loai",
                item.get("loai_kien_thuc")
            ),
            "ten_kien_thuc": item.get("ten_kien_thuc"),
            "noi_dung": item.get("noi_dung"),
            "diem_semantic": round(
                float(diem_tuong_dong[i]),
                4
            )
        })

    return ket_qua


def tim_kiem_semantic_nhieu(
    danh_sach_truy_van,
    danh_sach_kien_thuc,
    top_k=5,
    batch_size=BATCH_SIZE_TRUY_VAN
):
    if not isinstance(danh_sach_truy_van, (list, tuple)):
        raise TypeError(
            "danh_sach_truy_van phải là danh sách chuỗi."
        )

    if type(top_k) is not int or top_k < 1:
        raise ValueError(
            "top_k phải là số nguyên dương."
        )

    ket_qua_rong = [
        [] for _ in danh_sach_truy_van
    ]

    vi_tri_hop_le = [
        i
        for i, van_ban in enumerate(danh_sach_truy_van)
        if isinstance(van_ban, str) and van_ban.strip()
    ]

    if not vi_tri_hop_le or not danh_sach_kien_thuc:
        return ket_qua_rong

    van_ban_hop_le = [
        danh_sach_truy_van[i].strip()
        for i in vi_tri_hop_le
    ]

    # 1. Đo thời gian tạo embedding cho truy vấn
    bat_dau = time.perf_counter()

    embedding_truy_van = tao_embedding(
        van_ban_hop_le,
        batch_size=batch_size,
        max_length=MAX_LENGTH
    )

    thoi_gian_truy_van = (
        time.perf_counter() - bat_dau
    )

    # 2. Đo thời gian lấy embedding database
    bat_dau = time.perf_counter()

    embedding_database = lay_embedding_co_so_du_lieu(
        danh_sach_kien_thuc
    )

    thoi_gian_database = (
        time.perf_counter() - bat_dau
    )

    # 3. Đo thời gian tính cosine similarity
    bat_dau = time.perf_counter()

    diem_tuong_dong = cosine_similarity(
        embedding_truy_van,
        embedding_database
    )

    thoi_gian_cosine = (
        time.perf_counter() - bat_dau
    )

    print(
        f"[SEMANTIC] Truy vấn: {thoi_gian_truy_van:.2f}s | "
        f"Database: {thoi_gian_database:.2f}s | "
        f"Cosine: {thoi_gian_cosine:.2f}s"
    )

    # 4. Tạo kết quả cho từng truy vấn
    for vi_tri, diem in zip(
        vi_tri_hop_le,
        diem_tuong_dong
    ):
        ket_qua_rong[vi_tri] = _tao_ket_qua_semantic(
            diem,
            danh_sach_kien_thuc,
            top_k
        )

    return ket_qua_rong


def tim_kiem_semantic(
    van_ban,
    danh_sach_kien_thuc,
    top_k=5
):
    if not isinstance(van_ban, str) or not van_ban.strip():
        return []

    return tim_kiem_semantic_nhieu(
        [van_ban],
        danh_sach_kien_thuc,
        top_k=top_k
    )[0]


def xoa_cache_embedding_trong_ram():
    with _khoa_cache:
        _cache_embedding.clear()


def thong_tin_cache_semantic():
    with _khoa_cache:
        return {
            "model_da_nap": _mo_hinh is not None,
            "so_bo_embedding_trong_ram": len(_cache_embedding),
            "kich_thuoc_bo_nho_dem_toi_da": SO_BO_NHO_DEM_TOI_DA
        }
