
from collections import Counter

from services.Database_reader import lay_danh_sach_kien_thuc


ds = lay_danh_sach_kien_thuc()

print("Tổng kiến thức:", len(ds))

dem_mon = Counter(
    (item["mon"], item["phan_mon"])
    for item in ds
)

print("\nPhân bố kiến thức:")

for (mon, phan_mon), so_luong in dem_mon.items():
    print(mon, phan_mon, so_luong)

cac_id = [
    item["id_toan_cuc"]
    for item in ds
]

print("\nSố ID toàn cục:", len(set(cac_id)))
print("Số ID bị trùng:", len(cac_id) - len(set(cac_id)))
