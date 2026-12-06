
import csv
import time
from collections import defaultdict

from services.Database_reader import lay_danh_sach_kien_thuc
from services.Hybrid_matcher import tim_kiem_hybrid


FILE_BAO_CAO = "ket_qua_danh_gia_hybrid.csv"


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
    nhom_theo_ten = defaultdict(set)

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
            continue

        ten = cac_item[0].get("ten_kien_thuc", "").strip()

        if ten:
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

    print("Số kiến thức trong database:", len(ds))
    print("Số khóa mâu thuẫn:", len(khoa_mau_thuan))
    print("Số truy vấn được tạo:", len(bo_kiem_thu))

    if khoa_mau_thuan:
        print("\nCác khóa có nội dung mâu thuẫn:")

        for khoa in sorted(khoa_mau_thuan):
            print(khoa)

    if not bo_kiem_thu:
        print("Không có dữ liệu để kiểm thử.")
        return

    tong = len(bo_kiem_thu)
    hit1 = 0
    hit3 = 0
    hit5 = 0
    tong_thoi_gian = 0
    bao_cao = []

    for stt, cau in enumerate(bo_kiem_thu, start=1):
        bat_dau = time.perf_counter()

        ket_qua = tim_kiem_hybrid(
            cau["truy_van"],
            ds,
            top_k=5
        )

        thoi_gian = time.perf_counter() - bat_dau
        tong_thoi_gian += thoi_gian

        cac_khoa_top = [
            tao_khoa(item)
            for item in ket_qua
        ]

        khoa_dung = cau["cac_khoa_dung"]

        dung_top1 = (
            len(cac_khoa_top) > 0
            and cac_khoa_top[0] in khoa_dung
        )

        dung_top3 = any(
            khoa in khoa_dung
            for khoa in cac_khoa_top[:3]
        )

        dung_top5 = any(
            khoa in khoa_dung
            for khoa in cac_khoa_top[:5]
        )

        hit1 += int(dung_top1)
        hit3 += int(dung_top3)
        hit5 += int(dung_top5)

        bao_cao.append({
            "truy_van": cau["truy_van"],
            "khoa_dung": " ; ".join(
                str(khoa) for khoa in sorted(khoa_dung)
            ),
            "ket_qua_top1": str(cac_khoa_top[0]) if cac_khoa_top else "",
            "top1": dung_top1,
            "top3": dung_top3,
            "top5": dung_top5,
            "thoi_gian_giay": round(thoi_gian, 4)
        })

        print(
            f"\rĐang đánh giá: {stt}/{tong}",
            end="",
            flush=True
        )

    print("\n\n========== KẾT QUẢ ĐÁNH GIÁ ==========")

    print("Số truy vấn:", tong)
    print("Hit@1:", round(hit1 / tong * 100, 2), "%")
    print("Hit@3:", round(hit3 / tong * 100, 2), "%")
    print("Hit@5:", round(hit5 / tong * 100, 2), "%")
    print(
        "Thời gian trung bình:",
        round(tong_thoi_gian / tong, 4),
        "giây"
    )

    with open(
        FILE_BAO_CAO,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as f:
        cac_cot = [
            "truy_van",
            "khoa_dung",
            "ket_qua_top1",
            "top1",
            "top3",
            "top5",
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
