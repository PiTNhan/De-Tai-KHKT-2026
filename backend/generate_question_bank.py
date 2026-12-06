import json
import random
import re
import unicodedata

from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from services.Database_reader import lay_danh_sach_kien_thuc


THU_MUC_BACKEND = Path(__file__).resolve().parent
THU_MUC_DATA = THU_MUC_BACKEND / "data"

FILE_DAU_RA = THU_MUC_DATA / "question_bank_draft_v6.json"
FILE_BAO_CAO = THU_MUC_DATA / "question_bank_draft_v6_report.json"

SEED = 20261203
SO_PHUONG_AN_NHIET = 3
DO_DAI_CANH_BAO = 500



NGUONG_BGE_TOI_THIEU = 0.22
NGUONG_TFIDF_TOI_THIEU = 0.025

CAC_TEN_KIEN_THUC_CHUNG = {
    "chú ý",
    "nhận xét",
    "định lí 1",
    "định lí 2",
    "định lý 1",
    "định lý 2",
    "ví dụ",
    "ghi nhớ",
    "luyện tập",
    "vận dụng",
    "mở rộng",
}


def ten_kien_thuc_qua_chung(ten):
    ten_chuan = chuan_hoa_chuoi(ten)

    if ten_chuan in {chuan_hoa_chuoi(x) for x in CAC_TEN_KIEN_THUC_CHUNG}:
        return True

    mau = (
        r"^(?:ví dụ|bài tập|dạng(?: bài)?|nhận xét|chú ý|ghi nhớ|"
        r"lưu ý|định lí|định lý)\\s*(?:số\\s*)?\\d*$"
    )
    return re.fullmatch(mau, ten_chuan) is not None


def chuan_hoa_chuoi(gia_tri):
    van_ban = unicodedata.normalize("NFC", str(gia_tri or ""))
    return " ".join(van_ban.casefold().split())


def chuan_hoa_ma(gia_tri):
    return str(gia_tri or "").strip()


def tao_khoa_nhom(item):
    return (
        chuan_hoa_ma(item.get("mon")),
        chuan_hoa_ma(item.get("phan_mon")),
    )


def tao_van_ban_embedding(item):
    van_ban = item.get("van_ban_doi_chieu")
    if van_ban and str(van_ban).strip():
        return str(van_ban).strip()

    cac_phan = [
        item.get("ten_chuong", ""),
        item.get("ten_bai", ""),
        item.get("ten_muc", ""),
        item.get("ten_kien_thuc", ""),
        item.get("noi_dung", ""),
    ]
    return " ".join(str(x).strip() for x in cac_phan if str(x or "").strip())


def tao_khoa_noi_dung(van_ban):
    van_ban = chuan_hoa_chuoi(van_ban)
    van_ban = re.sub(r"\s+", " ", van_ban)
    return van_ban


def tao_doan_van_ban(van_ban):
    van_ban = str(van_ban or "").replace("\r\n", "\n").replace("\r", "\n")
    cac_doan = re.split(r"(?<=[.!?])\s+|\n+", van_ban)
    return [doan.strip() for doan in cac_doan if doan.strip()]


def ten_xuat_hien_nguyen_van(ten, van_ban):
    ten_chuan = chuan_hoa_chuoi(ten)
    van_ban_chuan = chuan_hoa_chuoi(van_ban)

    if not ten_chuan or not van_ban_chuan:
        return False

    mau = re.compile(r"(?<!\w)" + re.escape(ten_chuan) + r"(?!\w)")
    return mau.search(van_ban_chuan) is not None


def kiem_tra_cau_truc_van_ban(van_ban):
    van_ban = str(van_ban or "").strip()

    if not van_ban:
        return "Nội dung rỗng"

    if re.search(r"\b(?:là|của|với|và)\s*\)", van_ban, flags=re.IGNORECASE):
        return "Có dấu đóng ngoặc thừa sau từ nối"

    if van_ban.count("_____") > 1:
        return "Có nhiều hơn một chỗ trống"

    return None


def tao_noi_dung_cau_hoi(item):
    ten = str(item.get("ten_kien_thuc") or "").strip()
    noi_dung = str(item.get("noi_dung") or "").strip()

    if not ten or not noi_dung:
        return None, None, "Thiếu tên hoặc nội dung kiến thức"

    mau_ten = re.compile(
        r"(?<!\w)" + re.escape(ten) + r"(?!\w)",
        flags=re.IGNORECASE
    )


    for doan in tao_doan_van_ban(noi_dung):
        cac_vi_tri = list(mau_ten.finditer(doan))
        if len(cac_vi_tri) == 1:
            cau_hoi = mau_ten.sub("_____", doan, count=1)
            if not mau_ten.search(cau_hoi):
                return (
                    "Điền tên kiến thức thích hợp vào chỗ trống:\n\n" + cau_hoi,
                    "dien_khuyet",
                    None,
                )


    tong_so_lan = len(mau_ten.findall(noi_dung))
    if tong_so_lan == 1:
        cau_hoi = mau_ten.sub("_____", noi_dung, count=1)
        return (
            "Điền tên kiến thức thích hợp vào chỗ trống:\n\n" + cau_hoi,
            "dien_khuyet",
            None,
        )


    if tong_so_lan > 1:
        return (
            None,
            None,
            "Tên kiến thức xuất hiện nhiều lần, không thể tạo câu hỏi không lộ đáp án",
        )

    cau_hoi = (
        "Kiến thức nào được mô tả bởi nội dung sau?\n\n"
        + noi_dung
    )

    if ten_xuat_hien_nguyen_van(ten, cau_hoi):
        return None, None, "Đáp án bị lộ trong nội dung câu hỏi"

    return cau_hoi, "nhan_dien_noi_dung", None


def lay_thong_tin_embedding(danh_sach_kien_thuc):
    """
    Ưu tiên dùng embedding BGE-M3 đã lưu trong backend/data.
    Nếu chưa có cache hoặc không thể đọc cache, dùng TF-IDF làm phương án dự phòng.
    Không tự tải mô hình mới trong bước dự phòng.
    """
    van_ban = [tao_van_ban_embedding(item) for item in danh_sach_kien_thuc]

    try:
        from services.Semantic_matcher import (
            FILE_EMBEDDING,
            FILE_THONG_TIN,
            lay_embedding_co_so_du_lieu,
        )

        if Path(FILE_EMBEDDING).exists() and Path(FILE_THONG_TIN).exists():
            embedding = lay_embedding_co_so_du_lieu(danh_sach_kien_thuc)
            embedding = np.asarray(embedding, dtype=np.float32)

            if embedding.ndim == 2 and embedding.shape[0] == len(danh_sach_kien_thuc):
                chuan = np.linalg.norm(embedding, axis=1, keepdims=True)
                chuan[chuan == 0] = 1.0
                embedding_chuan = embedding / chuan
                ma_tran = embedding_chuan @ embedding_chuan.T
                ma_tran = np.clip(ma_tran, -1.0, 1.0)

                return ma_tran.astype(np.float32), "BGE-M3"

    except Exception as loi:
        print(
            "\nKhông sử dụng được cache BGE-M3; chuyển sang TF-IDF:",
            str(loi)[:250]
        )

    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    vectorizer = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(2, 5),
        sublinear_tf=True,
        min_df=1,
        max_features=100000,
    )

    ma_tran_tfidf = vectorizer.fit_transform(van_ban)
    ma_tran = cosine_similarity(ma_tran_tfidf).astype(np.float32)

    return ma_tran, "TF-IDF dự phòng"


def tinh_diem_cau_truc(item, ung_vien):
    diem = 0.0
    pham_vi = "cung_phan_mon"

    cung_chuong = (
        bool(item.get("ma_chuong"))
        and item.get("ma_chuong") == ung_vien.get("ma_chuong")
    )
    cung_bai = (
        bool(item.get("ma_bai"))
        and item.get("ma_bai") == ung_vien.get("ma_bai")
    )
    cung_muc = (
        cung_bai
        and bool(item.get("ma_muc"))
        and item.get("ma_muc") == ung_vien.get("ma_muc")
    )

    if cung_chuong:
        diem += 0.025
        pham_vi = "cung_chuong"

    if cung_bai:
        diem += 0.045
        pham_vi = "cung_bai"

    if cung_muc:
        diem += 0.065
        pham_vi = "cung_muc"

    if item.get("loai") == ung_vien.get("loai"):
        diem += 0.015

    return diem, pham_vi


def ten_qua_giong(ten_a, ten_b):
    a = chuan_hoa_chuoi(ten_a)
    b = chuan_hoa_chuoi(ten_b)

    if not a or not b:
        return True

    if a == b:
        return True





    if a in b or b in a:
        ten_ngan = a if len(a) < len(b) else b
        if len(ten_ngan.split()) <= 2:
            return True



    return SequenceMatcher(None, a, b).ratio() >= 0.97


def lay_phuong_an_nhieu(index_dich, item, ds, ma_tran, phuong_phap, rng):
    nhom_dich = tao_khoa_nhom(item)
    ten_dich = str(item.get("ten_kien_thuc") or "").strip()
    noi_dung_dich = str(item.get("noi_dung") or "")
    id_dich = chuan_hoa_ma(item.get("id_toan_cuc"))

    nguong = (
        NGUONG_BGE_TOI_THIEU
        if phuong_phap == "BGE-M3"
        else NGUONG_TFIDF_TOI_THIEU
    )

    ung_vien = []

    for index, item_khac in enumerate(ds):
        if index == index_dich:
            continue

        if tao_khoa_nhom(item_khac) != nhom_dich:
            continue

        id_khac = chuan_hoa_ma(item_khac.get("id_toan_cuc"))
        ten_khac = str(item_khac.get("ten_kien_thuc") or "").strip()

        if not id_khac or id_khac == id_dich or not ten_khac:
            continue

        if ten_kien_thuc_qua_chung(ten_khac):
            continue

        if ten_qua_giong(ten_dich, ten_khac):
            continue

        noi_dung_khac = str(item_khac.get("noi_dung") or "").strip()
        if (
            noi_dung_khac
            and chuan_hoa_chuoi(noi_dung_khac) == chuan_hoa_chuoi(noi_dung_dich)
        ):
            continue

        if ten_xuat_hien_nguyen_van(ten_khac, noi_dung_dich):
            continue

        do_tuong_dong = float(ma_tran[index_dich, index])

        if not np.isfinite(do_tuong_dong) or do_tuong_dong < nguong:
            continue

        diem_cau_truc, pham_vi = tinh_diem_cau_truc(item, item_khac)
        diem_tong = do_tuong_dong + diem_cau_truc

        ung_vien.append({
            "index": index,
            "item": item_khac,
            "do_tuong_dong": round(do_tuong_dong, 4),
            "diem_tong": round(diem_tong, 4),
            "pham_vi": pham_vi,
        })


    rng.shuffle(ung_vien)
    ung_vien.sort(key=lambda x: x["diem_tong"], reverse=True)

    da_chon = []
    ten_da_chon = set()
    id_da_chon = set()

    for ung_vien_item in ung_vien:
        item_khac = ung_vien_item["item"]
        ten_khac = str(item_khac.get("ten_kien_thuc") or "").strip()
        id_khac = chuan_hoa_ma(item_khac.get("id_toan_cuc"))

        khoa_ten = chuan_hoa_chuoi(ten_khac)
        if not khoa_ten or khoa_ten in ten_da_chon or id_khac in id_da_chon:
            continue


        if any(ten_qua_giong(ten_khac, ten_cu) for ten_cu in ten_da_chon):
            continue

        da_chon.append(ung_vien_item)
        ten_da_chon.add(khoa_ten)
        id_da_chon.add(id_khac)

        if len(da_chon) == SO_PHUONG_AN_NHIET:
            return da_chon

    return []


def kiem_tra_cau_hoi(cau_hoi, tap_id):
    lua_chon = cau_hoi.get("lua_chon") or {}
    thong_tin = cau_hoi.get("thong_tin_phuong_an") or {}
    dap_an = cau_hoi.get("dap_an")

    if set(lua_chon) != {"A", "B", "C", "D"}:
        return False, "Không có đúng 4 phương án A, B, C, D"

    if len({chuan_hoa_chuoi(v) for v in lua_chon.values()}) != 4:
        return False, "Phương án bị trùng"

    if dap_an not in lua_chon:
        return False, "Đáp án không hợp lệ"

    if set(thong_tin) != set(lua_chon):
        return False, "Thiếu metadata của phương án"

    so_dap_an_dung = sum(
        1 for gia_tri in thong_tin.values()
        if gia_tri.get("vai_tro") == "dap_an_dung"
    )

    if so_dap_an_dung != 1:
        return False, "Không có duy nhất một đáp án đúng"

    if thong_tin[dap_an].get("vai_tro") != "dap_an_dung":
        return False, "Metadata đáp án đúng không khớp"

    for ky, metadata in thong_tin.items():
        if metadata.get("id_toan_cuc") not in tap_id:
            return False, f"ID nguồn của phương án {ky} không tồn tại"

    noi_dung = chuan_hoa_chuoi(cau_hoi.get("noi_dung"))
    ten_dung = chuan_hoa_chuoi(lua_chon[dap_an])

    if "_____" not in noi_dung and ten_dung and ten_dung in noi_dung:
        return False, "Đáp án bị lộ trong câu hỏi"

    if noi_dung.count("_____") > 1:
        return False, "Có nhiều hơn một chỗ trống"

    if cau_hoi.get("dang_cau_hoi") == "dien_khuyet" and noi_dung.count("_____") != 1:
        return False, "Câu điền khuyết phải có đúng một chỗ trống"

    return True, None


def tao_mot_cau_hoi(index, item, ds, ma_tran, phuong_phap, tap_id, rng):
    ten = str(item.get("ten_kien_thuc") or "").strip()
    noi_dung_goc = str(item.get("noi_dung") or "").strip()
    ma_id = chuan_hoa_ma(item.get("id_toan_cuc"))

    if not ten or not noi_dung_goc:
        return None, "Thiếu tên hoặc nội dung kiến thức"

    if not ma_id:
        return None, "Thiếu ID toàn cục"

    for truong in ("ma_bai", "ma_muc"):
        if not chuan_hoa_ma(item.get(truong)):
            return None, f"Thiếu {truong}"

    noi_dung_cau_hoi, dang_cau_hoi, ly_do = tao_noi_dung_cau_hoi(item)
    if ly_do:
        return None, ly_do

    loi_cau_truc = kiem_tra_cau_truc_van_ban(noi_dung_cau_hoi)
    if loi_cau_truc:
        return None, loi_cau_truc

    cac_phuong_an_nhieu = lay_phuong_an_nhieu(
        index,
        item,
        ds,
        ma_tran,
        phuong_phap,
        rng,
    )

    if len(cac_phuong_an_nhieu) != 3:
        return None, "Không tìm được 3 phương án nhiễu đủ liên quan trong cùng môn/phân môn"

    cac_phuong_an = [{
        "ten": ten,
        "id_toan_cuc": ma_id,
        "vai_tro": "dap_an_dung",
        "pham_vi": "kien_thuc_goc",
        "do_tuong_dong": 1.0,
    }]

    for ung_vien in cac_phuong_an_nhieu:
        item_khac = ung_vien["item"]
        cac_phuong_an.append({
            "ten": str(item_khac["ten_kien_thuc"]).strip(),
            "id_toan_cuc": chuan_hoa_ma(item_khac["id_toan_cuc"]),
            "vai_tro": "phuong_an_nhieu",
            "pham_vi": ung_vien["pham_vi"],
            "do_tuong_dong": ung_vien["do_tuong_dong"],
        })

    rng.shuffle(cac_phuong_an)

    lua_chon = {}
    thong_tin_phuong_an = {}
    dap_an = None

    for ky, phuong_an in zip(("A", "B", "C", "D"), cac_phuong_an):
        lua_chon[ky] = phuong_an["ten"]
        thong_tin_phuong_an[ky] = {
            "id_toan_cuc": phuong_an["id_toan_cuc"],
            "vai_tro": phuong_an["vai_tro"],
            "pham_vi": phuong_an["pham_vi"],
            "do_tuong_dong": phuong_an["do_tuong_dong"],
        }
        if phuong_an["vai_tro"] == "dap_an_dung":
            dap_an = ky

    cau_hoi = {
        "id_cau_hoi": "q_" + ma_id,
        "id_toan_cuc": ma_id,
        "mon": item.get("mon", ""),
        "phan_mon": item.get("phan_mon"),
        "ma_chuong": item.get("ma_chuong", ""),
        "ten_chuong": item.get("ten_chuong", ""),
        "ma_bai": item.get("ma_bai", ""),
        "ten_bai": item.get("ten_bai", ""),
        "ma_muc": item.get("ma_muc", ""),
        "ten_muc": item.get("ten_muc", ""),
        "ma_kien_thuc": item.get("ma_kien_thuc", ""),
        "loai_kien_thuc": item.get("loai_kien_thuc", item.get("loai", "")),
        "loai_cau_hoi": "trac_nghiem",
        "dang_cau_hoi": dang_cau_hoi,
        "do_kho": "nhan_biet",
        "noi_dung": noi_dung_cau_hoi,
        "lua_chon": lua_chon,
        "dap_an": dap_an,
        "diem": 1,
        "giai_thich": noi_dung_goc,
        "thong_tin_phuong_an": thong_tin_phuong_an,
        "trang_thai_kiem_duyet": "cho_kiem_duyet",
        "canh_bao_kiem_duyet": [
            "Câu hỏi được tạo tự động từ database; cần người kiểm duyệt trước khi sử dụng.",
            "Dạng câu hỏi hiện tại chủ yếu đánh giá mức nhận biết.",
        ],
    }

    if len(noi_dung_cau_hoi) > DO_DAI_CANH_BAO:
        cau_hoi["canh_bao_kiem_duyet"].append(
            f"Nội dung dài hơn {DO_DAI_CANH_BAO} ký tự."
        )


    if noi_dung_cau_hoi.count("(") != noi_dung_cau_hoi.count(")"):
        cau_hoi["canh_bao_kiem_duyet"].append(
            "Số lượng dấu ngoặc tròn không cân bằng; cần kiểm tra công thức nguồn."
        )

    hop_le, ly_do = kiem_tra_cau_hoi(cau_hoi, tap_id)
    if not hop_le:
        return None, ly_do

    return cau_hoi, None


def kiem_tra_database(ds):
    if not ds:
        raise ValueError("Không tìm thấy kiến thức trong database.")

    cac_id = []
    for vi_tri, item in enumerate(ds, start=1):
        ma_id = chuan_hoa_ma(item.get("id_toan_cuc"))
        if not ma_id:
            raise ValueError(f"Kiến thức thứ {vi_tri} thiếu id_toan_cuc.")
        cac_id.append(ma_id)

    dem = Counter(cac_id)
    trung = [ma_id for ma_id, so_lan in dem.items() if so_lan > 1]

    if trung:
        raise ValueError(
            "Database có ID toàn cục trùng: " + ", ".join(trung[:10])
        )

    return set(cac_id)


def kiem_tra_toan_bo_ngan_hang(questions, danh_sach_kien_thuc, tap_id):
    loi = []
    tap_id_to_item = {
        chuan_hoa_ma(item.get("id_toan_cuc")): item
        for item in danh_sach_kien_thuc
    }

    ids_cau_hoi = [q.get("id_cau_hoi") for q in questions]
    ids_kien_thuc = [q.get("id_toan_cuc") for q in questions]

    if len(ids_cau_hoi) != len(set(ids_cau_hoi)):
        loi.append("Có ID câu hỏi bị trùng")

    if len(ids_kien_thuc) != len(set(ids_kien_thuc)):
        loi.append("Một kiến thức được tạo thành nhiều câu hỏi")

    for vi_tri, cau in enumerate(questions, start=1):
        hop_le, ly_do = kiem_tra_cau_hoi(cau, tap_id)
        if not hop_le:
            loi.append(f"Câu thứ {vi_tri}: {ly_do}")
            continue

        nhom_cau = tao_khoa_nhom(cau)

        for ky, metadata in cau["thong_tin_phuong_an"].items():
            if ky == cau["dap_an"]:
                continue

            item_id = metadata.get("id_toan_cuc")
            item_nguon = tap_id_to_item.get(item_id)

            if item_nguon is None:
                loi.append(f"Câu {cau['id_cau_hoi']}: không tìm thấy nguồn phương án {ky}")
                continue

            if tao_khoa_nhom(item_nguon) != nhom_cau:
                loi.append(f"Câu {cau['id_cau_hoi']}: phương án {ky} khác môn/phân môn")

    if loi:
        raise ValueError(
            "Ngân hàng không vượt qua kiểm tra tổng thể:\\n- "
            + "\\n- ".join(loi[:30])
        )

    return {
        "so_cau_kiem_tra": len(questions),
        "so_loi": 0,
        "id_cau_hoi_trung": 0,
        "id_kien_thuc_trung": 0,
    }


def ghi_json_an_toan(duong_dan, du_lieu):
    duong_dan.parent.mkdir(parents=True, exist_ok=True)
    file_tam = duong_dan.with_suffix(duong_dan.suffix + ".tmp")

    with open(file_tam, "w", encoding="utf-8") as f:
        json.dump(du_lieu, f, ensure_ascii=False, indent=4)

    file_tam.replace(duong_dan)


def tao_ngan_hang():
    rng = random.Random(SEED)

    ds = lay_danh_sach_kien_thuc()
    tap_id = kiem_tra_database(ds)

    print("Tổng kiến thức:", len(ds))
    print("Đang chuẩn bị ma trận tương đồng để chọn phương án nhiễu...")

    ma_tran, phuong_phap = lay_thong_tin_embedding(ds)
    print("Phương pháp tìm phương án nhiễu:", phuong_phap)

    if ma_tran.shape != (len(ds), len(ds)):
        raise ValueError(
            f"Kích thước ma trận tương đồng không hợp lệ: {ma_tran.shape}"
        )

    cac_cau_hoi = []
    cac_bo_qua = []
    cac_khoa_noi_dung = set()

    for index, item in enumerate(ds):
        cau_hoi, ly_do = tao_mot_cau_hoi(
            index,
            item,
            ds,
            ma_tran,
            phuong_phap,
            tap_id,
            rng,
        )

        if cau_hoi is None:
            cac_bo_qua.append({
                "id_toan_cuc": item.get("id_toan_cuc", ""),
                "mon": item.get("mon", ""),
                "phan_mon": item.get("phan_mon"),
                "ma_bai": item.get("ma_bai", ""),
                "ma_muc": item.get("ma_muc", ""),
                "ten_kien_thuc": item.get("ten_kien_thuc", ""),
                "ly_do": ly_do,
            })
        else:
            khoa = tao_khoa_noi_dung(cau_hoi["noi_dung"])
            if khoa in cac_khoa_noi_dung:
                cac_bo_qua.append({
                    "id_toan_cuc": item.get("id_toan_cuc", ""),
                    "mon": item.get("mon", ""),
                    "phan_mon": item.get("phan_mon"),
                    "ma_bai": item.get("ma_bai", ""),
                    "ma_muc": item.get("ma_muc", ""),
                    "ten_kien_thuc": item.get("ten_kien_thuc", ""),
                    "ly_do": "Câu hỏi trùng nội dung với câu hỏi đã tạo",
                })
            else:
                cac_khoa_noi_dung.add(khoa)
                cac_cau_hoi.append(cau_hoi)

        print(
            f"\rĐang tạo câu hỏi: {index + 1}/{len(ds)}",
            end="",
            flush=True,
        )

    ket_qua_kiem_tra = kiem_tra_toan_bo_ngan_hang(
        cac_cau_hoi,
        ds,
        tap_id,
    )

    thong_ke_nhom = Counter(
        (cau["mon"], cau.get("phan_mon"))
        for cau in cac_cau_hoi
    )
    thong_ke_dang = Counter(cau["dang_cau_hoi"] for cau in cac_cau_hoi)
    thong_ke_bo_qua = Counter(item["ly_do"] for item in cac_bo_qua)
    thong_ke_pham_vi = Counter(
        metadata.get("pham_vi", "khong_ro")
        for cau in cac_cau_hoi
        for ky, metadata in cau["thong_tin_phuong_an"].items()
        if ky != cau["dap_an"]
    )

    du_lieu = {
        "version": 6,
        "trang_thai": "ban_nhap_can_kiem_duyet",
        "phuong_phap_tuong_dong": phuong_phap,
        "nguyen_tac_tao": [
            "Chỉ sử dụng kiến thức có trong database hiện tại.",
            "Phương án nhiễu chỉ lấy từ cùng môn và cùng phân môn.",
            "Ưu tiên kiến thức cùng mục, cùng bài; có thể mở rộng sang bài khác trong cùng phân môn khi có độ tương đồng đủ cao.",
            "Độ tương đồng được tính từ BGE-M3 nếu cache hợp lệ; nếu không có cache thì dùng TF-IDF.",
            "Không đủ 3 phương án nhiễu đạt ngưỡng thì bỏ qua, không tự bịa phương án.",
            "Tất cả câu hỏi phải được người kiểm duyệt trước khi sử dụng chính thức.",
        ],
        "tong_so_kien_thuc": len(ds),
        "tong_so_cau_hoi": len(cac_cau_hoi),
        "so_kien_thuc_bo_qua": len(cac_bo_qua),
        "so_cau_hoi_da_kiem_duyet": 0,
        "phan_bo_cau_hoi": {
            f"{mon} - {phan_mon or 'Không có phân môn'}": so_luong
            for (mon, phan_mon), so_luong in thong_ke_nhom.items()
        },
        "phan_bo_dang_cau_hoi": dict(thong_ke_dang),
        "phan_bo_pham_vi_phuong_an_nhieu": dict(thong_ke_pham_vi),
        "thong_ke_ly_do_bo_qua": dict(thong_ke_bo_qua),
        "ly_do_bo_qua": cac_bo_qua,
        "questions": cac_cau_hoi,
    }

    bao_cao = {
        "version": 6,
        "phuong_phap_tuong_dong": phuong_phap,
        "tong_so_kien_thuc": len(ds),
        "tong_so_cau_hoi": len(cac_cau_hoi),
        "so_kien_thuc_bo_qua": len(cac_bo_qua),
        "ty_le_tao_cau_hoi": round(len(cac_cau_hoi) / len(ds) * 100, 2),
        "phan_bo_cau_hoi": du_lieu["phan_bo_cau_hoi"],
        "phan_bo_dang_cau_hoi": du_lieu["phan_bo_dang_cau_hoi"],
        "phan_bo_pham_vi_phuong_an_nhieu": du_lieu["phan_bo_pham_vi_phuong_an_nhieu"],
        "thong_ke_ly_do_bo_qua": du_lieu["thong_ke_ly_do_bo_qua"],
        "tong_cau_co_canh_bao": sum(
            bool(cau.get("canh_bao_kiem_duyet"))
            for cau in cac_cau_hoi
        ),
        "kiem_tra_toan_bo": ket_qua_kiem_tra,
        "trang_thai": "ban_nhap_can_kiem_duyet",
    }

    ghi_json_an_toan(FILE_DAU_RA, du_lieu)
    ghi_json_an_toan(FILE_BAO_CAO, bao_cao)

    print("\n\n========== KẾT QUẢ TẠO NGÂN HÀNG V6 ==========")
    print("Tổng kiến thức:", len(ds))
    print("Câu hỏi được tạo:", len(cac_cau_hoi))
    print("Kiến thức bị bỏ qua:", len(cac_bo_qua))
    print(
        "Tỷ lệ tạo câu hỏi:",
        round(len(cac_cau_hoi) / len(ds) * 100, 2),
        "%"
    )

    print("\nPhân bố câu hỏi:")
    for nhom, so_luong in du_lieu["phan_bo_cau_hoi"].items():
        print(nhom, ":", so_luong)

    print("\nPhạm vi phương án nhiễu:")
    for pham_vi, so_luong in thong_ke_pham_vi.items():
        print(pham_vi, ":", so_luong)

    print("\nLý do bỏ qua:")
    for ly_do, so_luong in thong_ke_bo_qua.items():
        print(ly_do, ":", so_luong)

    print("\nFile draft:", FILE_DAU_RA)
    print("File báo cáo:", FILE_BAO_CAO)
    print("Tất cả câu hỏi vẫn ở trạng thái chờ kiểm duyệt.")


if __name__ == "__main__":
    tao_ngan_hang()
