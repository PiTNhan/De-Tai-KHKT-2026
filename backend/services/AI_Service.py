
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


OLLAMA_URL = "http://127.0.0.1:11434"
TEN_MO_HINH = "qwen3:0.6b"
THOI_GIAN_CHO = 120


def kiem_tra_ollama():
    url = f"{OLLAMA_URL}/api/tags"
    request = Request(url, method="GET")

    try:
        with urlopen(request, timeout=10) as response:
            du_lieu = json.loads(response.read().decode("utf-8"))

        cac_mo_hinh = du_lieu.get("models", [])

        da_cai_dat = any(
            model.get("name") == TEN_MO_HINH
            or model.get("model") == TEN_MO_HINH
            for model in cac_mo_hinh
        )

        return {
            "hoat_dong": True,
            "model_da_cai": da_cai_dat,
            "model": TEN_MO_HINH,
            "thong_bao": (
                "Ollama và mô hình đã sẵn sàng."
                if da_cai_dat
                else f"Chưa tìm thấy mô hình {TEN_MO_HINH}."
            )
        }

    except (URLError, TimeoutError, OSError):
        return {
            "hoat_dong": False,
            "model_da_cai": False,
            "model": TEN_MO_HINH,
            "thong_bao": "Không thể kết nối đến Ollama."
        }

    except (json.JSONDecodeError, ValueError):
        return {
            "hoat_dong": False,
            "model_da_cai": False,
            "model": TEN_MO_HINH,
            "thong_bao": "Ollama trả về dữ liệu không hợp lệ."
        }


def hoi_ollama(
    noi_dung: str,
    system_prompt: str = None,
    temperature: float = 0.2,
    num_predict: int = 512
) -> str:

    if not isinstance(noi_dung, str) or not noi_dung.strip():
        raise ValueError("Nội dung gửi đến AI không được để trống.")

    if not 0 <= temperature <= 2:
        raise ValueError("Temperature phải nằm trong khoảng từ 0 đến 2.")

    if num_predict < 1:
        raise ValueError("num_predict phải lớn hơn 0.")

    messages = []

    if system_prompt:
        messages.append({
            "role": "system",
            "content": system_prompt
        })

    messages.append({
        "role": "user",
        "content": noi_dung
    })

    du_lieu_gui = {
        "model": TEN_MO_HINH,
        "messages": messages,
        "think": False,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_predict": num_predict,
            "num_ctx": 4096
        }
    }

    du_lieu_json = json.dumps(
        du_lieu_gui,
        ensure_ascii=False
    ).encode("utf-8")

    request = Request(
        url=f"{OLLAMA_URL}/api/chat",
        data=du_lieu_json,
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urlopen(request, timeout=THOI_GIAN_CHO) as response:
            ket_qua = json.loads(
                response.read().decode("utf-8")
            )

        noi_dung_tra_ve = (
            ket_qua.get("message", {}).get("content", "").strip()
        )

        if not noi_dung_tra_ve:
            raise RuntimeError("AI không trả về nội dung.")

        return noi_dung_tra_ve

    except HTTPError as e:
        chi_tiet = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Ollama trả về lỗi HTTP {e.code}: {chi_tiet}"
        ) from e

    except URLError as e:
        raise RuntimeError(
            "Không thể kết nối đến Ollama. "
            "Hãy kiểm tra Ollama có đang chạy không."
        ) from e

    except TimeoutError as e:
        raise RuntimeError(
            "Ollama phản hồi quá thời gian cho phép."
        ) from e

    except json.JSONDecodeError as e:
        raise RuntimeError(
            "Không thể đọc dữ liệu phản hồi từ Ollama."
        ) from e
