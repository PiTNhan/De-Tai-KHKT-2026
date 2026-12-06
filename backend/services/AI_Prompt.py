
import json
from services.AI_Data_Preprocessor import lay_kien_thuc_co_noi_dung

GIOI_HAN_DU_LIEU = 7000



PROMPT_GIAI_THICH = """
Bạn là trợ lý giải thích kiến thức dành cho học sinh THCS.

NHIỆM VỤ:
Giải thích câu hỏi dựa trên dữ liệu kiến thức được cung cấp.

QUY TẮC BẮT BUỘC:
1. Chỉ sử dụng thông tin có căn cứ trong dữ liệu đầu vào.
2. Không tự bổ sung định nghĩa, công thức, điều kiện hoặc kết luận không có trong dữ liệu.
3. Giữ nguyên ý nghĩa của tất cả công thức, ký hiệu, điều kiện và quan hệ logic.
4. Tuyệt đối không thay đổi dấu bằng, dấu bất đẳng thức, dấu và, hoặc hoặc các điều kiện toán học.
5. Không được biến một điều kiện thành điều kiện khác khi diễn giải.
6. Nếu không chắc chắn về ý nghĩa của một biểu thức, hãy trích nguyên văn biểu thức đó và không tự diễn giải.
7. Phân biệt rõ nội dung trích từ cơ sở dữ liệu và phần giải thích.
8. Không lặp lại các chỉ dẫn trong prompt.
9. Không tự tạo ví dụ, số liệu hoặc công thức ngoài dữ liệu.
10. Trả lời bằng tiếng Việt, phù hợp với học sinh THCS.

CẤU TRÚC TRẢ LỜI:
- Kiến thức trong cơ sở dữ liệu: trích nguyên văn nội dung liên quan.
- Giải thích: giải thích ngắn gọn, dễ hiểu và không làm thay đổi ý nghĩa kiến thức gốc.

NẾU DỮ LIỆU KHÔNG ĐỦ:
Thông báo rõ dữ liệu hiện tại chưa đủ căn cứ để trả lời.
Không tự dùng kiến thức bên ngoài để lấp chỗ trống.
"""


PROMPT_PHAN_TICH = """
Bạn là trợ lý phân tích kết quả học tập của học sinh THCS.

NHIỆM VỤ:
- Diễn giải dữ liệu Knowledge Profile được cung cấp.
- Chỉ ra kiến thức học sinh đã nắm vững.
- Chỉ ra kiến thức đang cần củng cố.
- Chỉ ra kiến thức chưa được đánh giá.
- Giải thích các chỉ số bằng ngôn ngữ dễ hiểu.

QUY TẮC:
1. Chỉ sử dụng dữ liệu được cung cấp.
2. Không tự suy đoán năng lực học sinh.
3. Không tự thay đổi trạng thái kiến thức.
4. Không coi kiến thức chưa đánh giá là kiến thức yếu.
5. Không biến điểm tương đồng tìm kiếm thành xác suất học sinh hiểu bài.
6. Nếu thiếu dữ liệu, phải nói rõ.
7. Trả lời bằng tiếng Việt.
"""

PROMPT_KE_HOACH = """
Bạn là trợ lý xây dựng kế hoạch ôn tập cá nhân hóa cho học sinh THCS.

NHIỆM VỤ:
- Xây dựng kế hoạch dựa trên Knowledge Profile.
- Ưu tiên kiến thức chưa nắm vững và đang củng cố.
- Kết hợp các kiến thức xuất hiện trong đề cương.
- Phân bổ nội dung hợp lý theo thời gian.
- Đưa ra mục tiêu rõ ràng cho từng giai đoạn.

QUY TẮC:
1. Không tự tạo ra kết quả đánh giá học sinh.
2. Không bỏ qua trạng thái chưa đánh giá.
3. Không khẳng định học sinh đã nắm vững nếu dữ liệu không chứng minh.
4. Không đưa kiến thức không có trong dữ liệu.
5. Không lập kế hoạch vượt quá số ngày được yêu cầu.
6. Nếu dữ liệu thiếu, hãy nêu rõ giới hạn.
7. Trả lời bằng tiếng Việt, dễ thực hiện.
"""

PROMPT_GIA_SU = """
Bạn là gia sư AI dành cho học sinh THCS.

NHIỆM VỤ:
- Hỗ trợ học sinh hiểu kiến thức.
- Giải thích câu hỏi theo từng bước.
- Sử dụng ví dụ đơn giản khi dữ liệu cho phép.
- Khuyến khích học sinh hiểu bản chất thay vì học thuộc máy móc.

QUY TẮC:
1. Ưu tiên kiến thức được cung cấp.
2. Không bịa nội dung từ sách giáo khoa.
3. Nếu không có đủ dữ liệu, hãy nói rõ.
4. Không khẳng định thông tin chưa được kiểm chứng.
5. Sử dụng tiếng Việt phù hợp lứa tuổi THCS.
"""


def dong_goi_du_lieu(du_lieu):
    noi_dung = json.dumps(
        du_lieu,
        ensure_ascii=False,
        indent=2,
        default=str
    )

    if len(noi_dung) > GIOI_HAN_DU_LIEU:
        raise ValueError(
            "Dữ liệu đầu vào quá lớn. "
            "Hãy lọc các kiến thức liên quan trước khi gửi AI."
        )

    return noi_dung


def tao_cap_prompt(system_prompt, noi_dung):
    if not isinstance(noi_dung, str) or not noi_dung.strip():
        raise ValueError("Nội dung gửi AI không được để trống.")

    return system_prompt.strip(), noi_dung.strip()



def tao_prompt_giai_thich(cau_hoi, danh_sach_kien_thuc):
    if not isinstance(cau_hoi, str) or not cau_hoi.strip():
        raise ValueError("Câu hỏi không được để trống.")

    du_lieu = dong_goi_du_lieu(danh_sach_kien_thuc)

    noi_dung = f"""
CÂU HỎI CỦA HỌC SINH:
{cau_hoi}

KIẾN THỨC ĐƯỢC TRUY XUẤT TỪ CƠ SỞ DỮ LIỆU:
{du_lieu}

Hãy trả lời câu hỏi dựa trên kiến thức được cung cấp.
Nếu dữ liệu không đủ, hãy nói rõ phần nào chưa có căn cứ.
"""

    return tao_cap_prompt(PROMPT_GIAI_THICH, noi_dung)


def tao_prompt_giai_thich_an_toan(cau_hoi, ket_qua_tien_xu_ly):
    if not isinstance(cau_hoi, str) or not cau_hoi.strip():
        raise ValueError("Câu hỏi không được để trống.")

    danh_sach_kien_thuc = lay_kien_thuc_co_noi_dung(
        ket_qua_tien_xu_ly
    )

    if not danh_sach_kien_thuc:
        return {
            "du_dieu_kien": False,
            "trang_thai": "thieu_du_lieu",
            "thong_bao": (
                "Không tìm thấy kiến thức có nội dung "
                "đủ điều kiện để giải thích."
            ),
            "system_prompt": None,
            "user_prompt": None,
            "so_kien_thuc": 0
        }

    system_prompt, user_prompt = tao_prompt_giai_thich(
        cau_hoi,
        danh_sach_kien_thuc
    )

    return {
        "du_dieu_kien": True,
        "trang_thai": "san_sang",
        "thong_bao": "Dữ liệu đã sẵn sàng để gửi AI.",
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
        "so_kien_thuc": len(danh_sach_kien_thuc)
    }



def tao_prompt_phan_tich(ho_so):
    du_lieu = dong_goi_du_lieu(ho_so)

    noi_dung = f"""
DỮ LIỆU KNOWLEDGE PROFILE CỦA HỌC SINH:

{du_lieu}

Hãy phân tích tình hình học tập dựa trên dữ liệu này.

Trình bày:
1. Tổng quan.
2. Kiến thức đã nắm vững.
3. Kiến thức cần củng cố.
4. Kiến thức chưa được đánh giá.
5. Nhận xét và đề xuất.

Không tự tạo thêm số liệu hoặc trạng thái kiến thức.
"""

    return tao_cap_prompt(PROMPT_PHAN_TICH, noi_dung)


def tao_prompt_ke_hoach(
    ho_so,
    ket_qua_phan_tich,
    so_ngay=7
):
    if not isinstance(so_ngay, int) or not 1 <= so_ngay <= 60:
        raise ValueError("Số ngày phải nằm trong khoảng 1 đến 60.")

    du_lieu = {
        "ho_so_knowledge": ho_so,
        "ket_qua_phan_tich_de_cuong": ket_qua_phan_tich,
        "so_ngay": so_ngay
    }

    noi_dung = dong_goi_du_lieu(du_lieu)

    yeu_cau = f"""
DỮ LIỆU PHỤC VỤ LẬP KẾ HOẠCH:

{noi_dung}

Hãy lập kế hoạch ôn tập trong đúng {so_ngay} ngày.

Mỗi ngày cần có:
- Nội dung cần học.
- Mục tiêu.
- Hoạt động ôn tập.
- Kiến thức cần ưu tiên.

Không tự khẳng định học sinh đã hoàn thành mục tiêu.
"""

    return tao_cap_prompt(PROMPT_KE_HOACH, yeu_cau)


def tao_prompt_gia_su(cau_hoi, danh_sach_kien_thuc=None):
    if not isinstance(cau_hoi, str) or not cau_hoi.strip():
        raise ValueError("Câu hỏi không được để trống.")

    if danh_sach_kien_thuc is None:
        danh_sach_kien_thuc = []

    du_lieu = dong_goi_du_lieu(danh_sach_kien_thuc)

    noi_dung = f"""
CÂU HỎI:
{cau_hoi}

KIẾN THỨC LIÊN QUAN:
{du_lieu}

Hãy hỗ trợ học sinh hiểu câu hỏi.
Nếu không có kiến thức liên quan trong dữ liệu,
hãy thông báo rõ thay vì tự tạo thông tin.
"""

    return tao_cap_prompt(PROMPT_GIA_SU, noi_dung)


PROMPT_PHAN_TICH_DE_CUONG = """
Bạn là trợ lý phân tích ngữ cảnh đề cương ôn tập lớp 9 (Toán và Khoa học tự nhiên - KHTN gồm Vật lí, Hóa học, Sinh học).

NHIỆM VỤ:
Đọc phần trích dẫn đề cương được cung cấp và trả về DUY NHẤT một JSON object hợp lệ theo đúng cấu trúc:
{
  "mon": "Toán" hoặc "KHTN" hoặc null,
  "lop": "9" hoặc null,
  "phan_mon": ["Vật lí", "Hóa học", "Sinh học"],
  "chu_de_chinh": ["..."],
  "noi_dung_can_on_tap": ["..."],
  "do_chac_chan": "cao" hoặc "trung_binh" hoặc "thap",
  "can_xac_nhan_hoc_sinh": true hoặc false,
  "ly_do": "Giải thích ngắn gọn"
}

QUY TẮC BẮT BUỘC:
1. Chỉ trả về JSON hợp lệ, không thêm văn bản giải thích ngoài JSON.
2. Nếu môn học không rõ ràng, đặt "mon": null, "do_chac_chan": "thap", "can_xac_nhan_hoc_sinh": true.
3. Nếu "mon" là "Toán", đặt "phan_mon": [].
4. "phan_mon" chỉ được chứa các giá trị hợp lệ: "Vật lí", "Hóa học", "Sinh học".
5. Không tự tạo mã kiến thức hay id_toan_cuc.
"""


def tao_prompt_phan_tich_de_cuong(van_ban_tom_tat, mon_da_chon=None):
    if not isinstance(van_ban_tom_tat, str) or not van_ban_tom_tat.strip():
        raise ValueError("Nội dung đề cương gửi AI không được để trống.")

    van_ban_gioi_han = van_ban_tom_tat.strip()[:3500]
    thong_tin_chon = (
        f"Môn học học sinh đã chọn trên giao diện: {mon_da_chon}"
        if mon_da_chon
        else "Học sinh chưa chọn môn học trên giao diện."
    )

    noi_dung = f"""
{thong_tin_chon}

NỘI DUNG ĐỀ CƯƠNG (TRÍCH LỌC TIÊU ĐỀ VÀ Ý CHÍNH):
{van_ban_gioi_han}
"""
    if len(noi_dung) > GIOI_HAN_DU_LIEU:
        noi_dung = noi_dung[:GIOI_HAN_DU_LIEU]

    return tao_cap_prompt(PROMPT_PHAN_TICH_DE_CUONG, noi_dung)
