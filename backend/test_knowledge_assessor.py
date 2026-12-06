
from services.Database_reader import lay_danh_sach_kien_thuc

from services.Knowledge_Assessor import (
    tao_de_kiem_tra,
    cham_bai
)


ds = lay_danh_sach_kien_thuc()

de = tao_de_kiem_tra(
    ds,
    mon="KHTN",
    phan_mon="Vật lí",
    so_cau=5
)

print("===== ĐỀ KIỂM TRA =====")

for cau in de["de_hien_thi"]["cau_hoi"]:
    print("\n", cau["id_cau_hoi"])
    print(cau["noi_dung"])

    for ma, noi_dung in cau["lua_chon"].items():
        print(ma, noi_dung)

cau_tra_loi = {}

for cau in de["de_hien_thi"]["cau_hoi"]:
    cau_tra_loi[cau["id_cau_hoi"]] = input(
        f"Đáp án câu {cau['id_cau_hoi']}: "
    )

ket_qua = cham_bai(
    de["de_noi_bo"],
    cau_tra_loi
)

print("\n===== KẾT QUẢ =====")
print("Số câu đúng:", ket_qua["so_cau_dung"])
print("Điểm:", ket_qua["diem_dat_duoc"], "/", ket_qua["tong_diem"])
print("Tỷ lệ:", ket_qua["ty_le"], "%")

print("\n===== ĐÁNH GIÁ THEO KIẾN THỨC =====")

for item in ket_qua["ket_qua_theo_kien_thuc"]:
    print(
        item["ten_kien_thuc"],
        "|",
        item["ty_le"],
        "%",
        "|",
        item["muc_do"]
    )
