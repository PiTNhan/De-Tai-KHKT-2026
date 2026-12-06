
import csv
import time
from collections import defaultdict

from services.Database_reader import lay_danh_sach_kien_thuc
from services.Knowledge_matcher import tim_kiem_tfidf
from services.Semantic_matcher import tim_kiem_semantic
from services.Hybrid_matcher import tim_kiem_hybrid


FILE_BAO_CAO = "ket_qua_so_sanh.csv"


def tao_khoa(item):
    return (
        item["ma_bai"],
        item["ma_muc"],
        item["ma_kien_thuc"]
    )


def tao_bo_kiem_thu(ds):
    nhom_theo_khoa = defaultdict(list)

    for item in ds:
        nhom_theo_khoa[tao_khoa(item)].append(item)

    khoa_mau_thuan = set()

    for khoa, cac_item in nhom_theo_khoa.items():
        cac_noi_dung = {
            (
                item.get("ten_kien_thuc", "").strip(),
                item.get("noi_dung", "").strip(),
                item.get("loai", "")
            )
            for item in cac_item
        }

        if len(cac_noi_dung) > 1:
            khoa_mau_thuan.add(khoa)

    nhom_theo_ten = defaultdict(set)

    for item in ds:
        khoa = tao_khoa(item)
        ten = item.get("ten_kien_thuc", "").strip()

        if ten and khoa not in khoa_mau_thuan:
            nhom_theo_ten[ten].add(khoa)

    bo_kiem_thu = []

    for ten, cac_khoa in nhom_theo_ten.items():
        bo_kiem_thu.append({
            "truy_van": ten,
            "cac_khoa_dung": cac_khoa
        })

    return bo_kiem_thu, khoa_mau_thuan


def danh_gia():
    ds = lay_danh_sach_kien_thuc()

    bo_kiem_thu, khoa_mau_thuan = tao_bo_kiem_thu(ds)

    phuong_phap = [
        ("TF-IDF", tim_kiem_tfidf),
        ("Semantic", tim_kiem_semantic),
        ("Hybrid", tim_kiem_hybrid)
    ]

    print("Số kiến thức:", len(ds))
    print("Số khóa mâu thuẫn:", len(khoa_mau_thuan))
    print("Số truy vấn:", len(bo_kiem_thu))

    if not bo_kiem_thu:
        print("Không có truy vấn để đánh giá.")
        return

    truy_van_khoi_dong = bo_kiem_thu[0]["truy_van"]

    print("\nĐang khởi động các mô hình...")

    for ten, ham in phuong_phap:
        ham(truy_van_khoi_dong, ds, top_k=5)

    thong_ke = {
        ten: {
            "hit1": 0,
            "hit3": 0,
            "hit5": 0,
            "thoi_gian": []
        }
        for ten, ham in phuong_phap
    }

    bao_cao = []
    tong = len(bo_kiem_thu)

    for stt, cau in enumerate(bo_kiem_thu, start=1):
        for ten, ham in phuong_phap:
            bat_dau = time.perf_counter()

            ket_qua = ham(
                cau["truy_van"],
                ds,
                top_k=5
            )

            thoi_gian = time.perf_counter() - bat_dau

            cac_khoa = [
                tao_khoa(item)
                for item in ket_qua
            ]

            khoa_dung = cau["cac_khoa_dung"]

            dung_top1 = (
                bool(cac_khoa)
                and cac_khoa[0] in khoa_dung
            )

            dung_top3 = any(
                khoa in khoa_dung
                for khoa in cac_khoa[:3]
            )

            dung_top5 = any(
                khoa in khoa_dung
                for khoa in cac_khoa[:5]
            )

            thong_ke[ten]["hit1"] += int(dung_top1)
            thong_ke[ten]["hit3"] += int(dung_top3)
            thong_ke[ten]["hit5"] += int(dung_top5)
            thong_ke[ten]["thoi_gian"].append(thoi_gian)

            bao_cao.append({
                "phuong_phap": ten,
                "truy_van": cau["truy_van"],
                "hit1": dung_top1,
                "hit3": dung_top3,
                "hit5": dung_top5,
                "ket_qua_top5": " | ".join(
                    item["ten_kien_thuc"]
                    for item in ket_qua
                ),
                "khoa_dung": " | ".join(
                    str(khoa)
                    for khoa in sorted(khoa_dung)
                ),
                "thoi_gian_giay": round(thoi_gian, 4)
            })

        print(
            f"\rĐang đánh giá: {stt}/{tong}",
            end="",
            flush=True
        )

    print("\n\n========== BẢNG SO SÁNH ==========")

    for ten, ham in phuong_phap:
        kq = thong_ke[ten]

        print("\n", ten)
        print("Hit@1:", round(kq["hit1"] / tong * 100, 2), "%")
        print("Hit@3:", round(kq["hit3"] / tong * 100, 2), "%")
        print("Hit@5:", round(kq["hit5"] / tong * 100, 2), "%")
        print(
            "Thời gian trung bình:",
            round(sum(kq["thoi_gian"]) / tong, 4),
            "giây"
        )

    with open(
        FILE_BAO_CAO,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as f:
        cac_cot = [
            "phuong_phap",
            "truy_van",
            "hit1",
            "hit3",
            "hit5",
            "ket_qua_top5",
            "khoa_dung",
            "thoi_gian_giay"
        ]

        writer = csv.DictWriter(
            f,
            fieldnames=cac_cot
        )

        writer.writeheader()
        writer.writerows(bao_cao)

    print("\nĐã xuất báo cáo:", FILE_BAO_CAO)


if __name__ == "__main__":
    danh_gia()
