
const API_BASE_URL = "http://127.0.0.1:8000";

const navItems = document.querySelectorAll(".nav-item");
const pages = document.querySelectorAll(".page");

const pageTitle = document.getElementById("page-title");
const pageDescription = document.getElementById("page-description");

const pageInformation = {
    home: {
        title: "Trang chủ",
        description: "Không gian học tập thông minh của bạn."
    },
    analysis: {
        title: "Phân tích tài liệu",
        description: "Tải tài liệu và phân tích kiến thức bằng AI."
    },
    search: {
        title: "Tra cứu kiến thức",
        description: "Tìm kiếm kiến thức trong cơ sở dữ liệu."
    },
    roadmap: {
        title: "Lộ trình học tập",
        description: "Theo dõi định hướng ôn tập cá nhân hóa."
    }
};


function showPage(pageName) {
    const targetPage = document.getElementById(pageName);

    if (!targetPage || !pageInformation[pageName]) {
        return;
    }

    pages.forEach(page => {
        page.classList.toggle(
            "active",
            page.id === pageName
        );
    });

    navItems.forEach(item => {
        item.classList.toggle(
            "active",
            item.dataset.page === pageName
        );
    });

    pageTitle.textContent = pageInformation[pageName].title;
    pageDescription.textContent = pageInformation[pageName].description;

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });
}


navItems.forEach(item => {
    item.addEventListener("click", () => {
        showPage(item.dataset.page);
    });
});


document.querySelectorAll("[data-go]").forEach(button => {
    button.addEventListener("click", () => {
        showPage(button.dataset.go);
    });
});


const fileInput = document.getElementById("file-input");
const selectedFile = document.getElementById("selected-file");
const analyzeButton = document.getElementById("analyze-button");
const analysisNotice = document.getElementById("analysis-notice");

const analysisResults = document.getElementById("analysis-results");
const resultMeta = document.getElementById("result-meta");
const resultAnalysis = document.getElementById("result-analysis");
const resultText = document.getElementById("result-text");

let currentFile = null;


function setAnalysisNotice(message, type = "") {
    analysisNotice.textContent = message;
    analysisNotice.className = "notice-area";

    if (type) {
        analysisNotice.classList.add(type);
    }
}


fileInput.addEventListener("change", () => {
    const file = fileInput.files[0];

    if (!file) {
        currentFile = null;
        selectedFile.textContent = "Chưa có tài liệu được chọn.";
        analyzeButton.disabled = true;
        return;
    }

    const fileName = file.name.toLowerCase();
    const allowedExtensions = [".pdf", ".docx"];

    const isValid = allowedExtensions.some(extension =>
        fileName.endsWith(extension)
    );

    if (!isValid) {
        currentFile = null;
        selectedFile.textContent = "Định dạng file không được hỗ trợ.";
        analyzeButton.disabled = true;
        fileInput.value = "";

        setAnalysisNotice(
            "Vui lòng chọn file PDF hoặc DOCX.",
            "error"
        );

        return;
    }

    if (file.size === 0) {
        currentFile = null;
        selectedFile.textContent = "File không có dữ liệu.";
        analyzeButton.disabled = true;
        fileInput.value = "";

        setAnalysisNotice(
            "File bạn chọn đang trống.",
            "error"
        );

        return;
    }

    currentFile = file;

    selectedFile.textContent =
        "Tài liệu đã chọn: " +
        file.name +
        " (" +
        (file.size / (1024 * 1024)).toFixed(2) +
        " MB)";

    analyzeButton.disabled = false;
    analysisResults.hidden = true;

    setAnalysisNotice("");
});


function showFileInformation(data) {
    resultMeta.replaceChildren();

    const metadata = [
        "Tên file: " + (data.filename || "Không rõ"),
        "Định dạng: " + (data.dinh_dang || "Không rõ"),
        "Dung lượng: " + (data.dung_luong ?? "Không rõ") + " MB"
    ];

    metadata.forEach(item => {
        const element = document.createElement("div");

        element.className = "result-meta-item";
        element.textContent = item;

        resultMeta.appendChild(element);
    });
}


function showAnalysisResult(data) {
    showFileInformation(data);

    resultAnalysis.textContent =
        data.phan_tich !== undefined
            ? JSON.stringify(data.phan_tich, null, 2)
            : "Backend không trả về kết quả phân tích.";

    if (Array.isArray(data.noi_dung)) {
        resultText.textContent = data.noi_dung.join("\n");
    } else {
        resultText.textContent =
            data.noi_dung ?? "Không có nội dung.";
    }

    analysisResults.hidden = false;
}


analyzeButton.addEventListener("click", async () => {
    if (!currentFile) {
        setAnalysisNotice(
            "Vui lòng chọn tài liệu trước khi tiếp tục.",
            "error"
        );
        return;
    }

    const formData = new FormData();
    formData.append("file", currentFile);

    const subjectSelect = document.getElementById("subject-select");
    if (subjectSelect && subjectSelect.value) {
        formData.append("mon", subjectSelect.value);
    }

    analyzeButton.disabled = true;
    analyzeButton.textContent = "Đang phân tích...";

    analysisResults.hidden = true;

    setAnalysisNotice(
        "Đang gửi tài liệu đến hệ thống AI. Vui lòng chờ...",
        "loading"
    );

    try {
        const response = await fetch(
            `${API_BASE_URL}/tai-lieu`,
            {
                method: "POST",
                body: formData
            }
        );

        const data = await response.json();

        if (!response.ok) {
            const message =
                typeof data.detail === "string"
                    ? data.detail
                    : JSON.stringify(data.detail);

            throw new Error(message || "Không thể phân tích tài liệu.");
        }

        showAnalysisResult(data);

        if (data.phan_tich && data.phan_tich.can_xac_nhan_hoc_sinh) {
            setAnalysisNotice(
                data.phan_tich.thong_bao || "Vui lòng xác nhận môn học trước khi tiếp tục.",
                "error"
            );
        } else {
            setAnalysisNotice(
                data.thong_bao || "Phân tích tài liệu hoàn tất.",
                "success"
            );
        }

        analysisResults.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

    } catch (error) {
        console.error("Lỗi phân tích tài liệu:", error);

        setAnalysisNotice(
            "Không thể phân tích tài liệu: " + error.message,
            "error"
        );

    } finally {
        analyzeButton.disabled = !currentFile;
        analyzeButton.textContent = "Bắt đầu phân tích →";
    }
});


const searchForm = document.getElementById("search-form");
const searchInput = document.getElementById("search-input");
const searchButton = document.getElementById("search-button");
const searchNotice = document.getElementById("search-notice");
const searchResults = document.getElementById("search-results");
const searchEmpty = document.getElementById("search-empty");


const tenTruongHienThi = {
    noi_dung: "Nội dung",
    bieu_thuc: "Biểu thức",
    cong_thuc: "Công thức",
    vi_du: "Ví dụ",
    tinh_chat: "Tính chất",
    dieu_kien: "Điều kiện",
    ghi_chu: "Ghi chú",
    ky_nang: "Kỹ năng",
    dang_bai: "Dạng bài"
};


function taoDoanVan(noiDung, className = "knowledge-entry-text") {
    const paragraph = document.createElement("p");

    paragraph.className = className;
    paragraph.textContent = String(noiDung);

    return paragraph;
}


function taoNoiDungKienThuc(duLieu, container) {
    if (duLieu === null || duLieu === undefined) {
        return;
    }

    if (typeof duLieu === "string" || typeof duLieu === "number") {
        container.appendChild(taoDoanVan(duLieu));
        return;
    }

    if (typeof duLieu === "boolean") {
        container.appendChild(
            taoDoanVan(duLieu ? "Có" : "Không")
        );
        return;
    }

    if (Array.isArray(duLieu)) {
        duLieu.forEach(item => {
            if (item !== null && typeof item === "object") {
                const entry = document.createElement("article");

                entry.className = "knowledge-entry";

                taoNoiDungKienThuc(item, entry);

                container.appendChild(entry);
            } else {
                container.appendChild(taoDoanVan(item));
            }
        });

        return;
    }

    if (typeof duLieu === "object") {
        const title = duLieu.ten || duLieu.tieu_de || duLieu.title;

        if (title) {
            const heading = document.createElement("h5");

            heading.className = "knowledge-entry-title";
            heading.textContent = title;

            container.appendChild(heading);
        }

        const cacTruong = Object.entries(duLieu);

        cacTruong.forEach(([key, value]) => {
            if (
                key === "id" ||
                key === "ten" ||
                key === "tieu_de" ||
                key === "title" ||
                key.startsWith("ma_")
            ) {
                return;
            }

            if (
                value === null ||
                value === undefined ||
                value === ""
            ) {
                return;
            }

            if (
                key === "bieu_thuc" ||
                key === "cong_thuc"
            ) {
                const formula = document.createElement("div");

                formula.className = "knowledge-expression";
                formula.textContent = Array.isArray(value)
                    ? value.join("\n")
                    : typeof value === "object"
                        ? JSON.stringify(value)
                        : String(value);

                if (Array.isArray(value) || typeof value !== "object") {
                    container.appendChild(formula);
                } else {
                    const label = document.createElement("p");

                    label.className = "knowledge-field-label";
                    label.textContent = tenTruongHienThi[key];

                    container.appendChild(label);

                    taoNoiDungKienThuc(value, container);
                }

                return;
            }

            const labelText =
                tenTruongHienThi[key] ||
                key.replaceAll("_", " ");

            if (key !== "noi_dung") {
                const label = document.createElement("p");

                label.className = "knowledge-field-label";
                label.textContent = labelText;

                container.appendChild(label);
            }

            if (typeof value === "object") {
                taoNoiDungKienThuc(value, container);
            } else {
                container.appendChild(taoDoanVan(value));
            }
        });
    }
}


function hienThiMotKetQua(item) {
    const card = document.createElement("article");

    card.className = "search-result-card";

    const title = document.createElement("h3");

    title.className = "search-result-title";
    title.textContent = item.ten_muc || "Kiến thức";

    card.appendChild(title);

    const subtitle = document.createElement("p");

    subtitle.className = "search-result-subtitle";

    const thongTin = [
        item.ten_bai,
        item.mon,
        item.lop ? "Lớp " + item.lop : null
    ].filter(Boolean);

    subtitle.textContent = thongTin.join(" · ");

    card.appendChild(subtitle);

    const cacPhan = Array.isArray(item.cac_phan)
        ? item.cac_phan
        : [];

    if (cacPhan.length === 0) {
        const empty = document.createElement("p");

        empty.className = "knowledge-empty";
        empty.textContent = "Mục này chưa có nội dung kiến thức.";

        card.appendChild(empty);

        return card;
    }

    cacPhan.forEach(phan => {
        const section = document.createElement("section");

        section.className = "search-result-section";

        const heading = document.createElement("h4");

        heading.textContent = phan.ten_phan || "Nội dung kiến thức";

        section.appendChild(heading);

        const content = document.createElement("div");

        const duLieu = phan.noi_dung;

        if (duLieu === null || duLieu === undefined || (
            Array.isArray(duLieu) && duLieu.length === 0
        )) {
            const empty = document.createElement("p");

            empty.className = "knowledge-empty";
            empty.textContent = "Chưa có nội dung.";

            content.appendChild(empty);
        } else {
            taoNoiDungKienThuc(duLieu, content);
        }

        section.appendChild(content);
        card.appendChild(section);
    });

    return card;
}


function hienThiKetQuaTimKiem(data, keyword) {
    searchResults.replaceChildren();

    const results = Array.isArray(data.ket_qua)
        ? data.ket_qua
        : [];

    if (results.length === 0) {
        searchEmpty.hidden = false;

        searchEmpty.querySelector("h3").textContent =
            "Không tìm thấy kết quả";

        searchEmpty.querySelector("p").textContent =
            "Không có kiến thức phù hợp với từ khóa \"" +
            keyword +
            "\". Hãy thử một từ khóa khác.";

        return;
    }

    searchEmpty.hidden = true;

    const count = document.createElement("p");

    count.className = "result-count";

    count.textContent =
        `Tìm thấy ${data.tong_so_ket_qua ?? results.length} kết quả cho "${keyword}"`;

    searchResults.appendChild(count);

    results.forEach(item => {
        searchResults.appendChild(
            hienThiMotKetQua(item)
        );
    });
}


searchForm.addEventListener("submit", async event => {
    event.preventDefault();

    const keyword = searchInput.value.trim();

    if (!keyword) {
        searchNotice.textContent =
            "Vui lòng nhập từ khóa tìm kiếm.";

        return;
    }

    searchButton.disabled = true;
    searchButton.textContent = "Đang tìm...";

    searchNotice.textContent =
        "Đang tìm kiếm trong cơ sở dữ liệu...";

    searchNotice.className = "notice-area loading";

    searchResults.replaceChildren();
    searchEmpty.hidden = true;

    try {
        const url =
            `${API_BASE_URL}/tim-kiem?q=${encodeURIComponent(keyword)}`;

        const response = await fetch(url);

        const data = await response.json();

        if (!response.ok) {
            const message =
                typeof data.detail === "string"
                    ? data.detail
                    : "Không thể tìm kiếm kiến thức.";

            throw new Error(message);
        }

        hienThiKetQuaTimKiem(data, keyword);

        searchNotice.textContent = "Tìm kiếm thành công.";
        searchNotice.className = "notice-area success";

    } catch (error) {
        console.error("Lỗi tìm kiếm:", error);

        searchNotice.textContent =
            "Không thể tìm kiếm: " + error.message;

        searchNotice.className = "notice-area error";

        searchEmpty.hidden = false;

        searchEmpty.querySelector("h3").textContent =
            "Không thể tải kết quả";

        searchEmpty.querySelector("p").textContent =
            "Hãy kiểm tra kết nối Backend và thử lại.";

    } finally {
        searchButton.disabled = false;
        searchButton.textContent = "Tìm kiếm";
    }
});


showPage("home");
