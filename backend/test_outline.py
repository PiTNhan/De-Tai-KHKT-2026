
from services.Outline_analyzer import phan_tich_de_cuong


van_ban = """
I. Phương trình bậc hai một ẩn

- Cách giải phương trình bậc hai.
- Công thức nghiệm của phương trình bậc hai.
- Biệt thức delta và số nghiệm của phương trình.

II. Phương trình chứa ẩn ở mẫu

- Điều kiện xác định của phương trình chứa ẩn ở mẫu.
- Cách giải phương trình chứa ẩn ở mẫu.
"""

ket_qua = phan_tich_de_cuong(van_ban)

print("Thành công:", ket_qua["thanh_cong"])
print("Số đoạn:", ket_qua["tong_so_doan"])
print(
    "Số kiến thức tìm thấy:",
    ket_qua["tong_so_kien_thuc_duoc_tim_thay"]
)

print("\n===== KIẾN THỨC ĐƯỢC ĐỐI CHIẾU =====")

for item in ket_qua["kien_thuc_tong_hop"]:
    print(
        item["ten_kien_thuc"],
        "| Điểm Hybrid:",
        item["diem_hybrid"],
        "| Bài:",
        item["ten_bai"]
    )
