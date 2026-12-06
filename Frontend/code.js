
/* =========================================
   STUDYAI - FRONTEND JAVASCRIPT
========================================= */


/* =========================================
   1. CHUYỂN TRANG
========================================= */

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
        description: "Tải tài liệu và hỗ trợ phân tích kiến thức."
    },

    search: {
        title: "Tra cứu kiến thức",
        description: "Khám phá hệ thống kiến thức học tập."
    },

    roadmap: {
        title: "Lộ trình học tập",
        description: "Theo dõi định hướng ôn tập cá nhân hóa."
    }
};


function showPage(pageName) {

    const targetPage = document.getElementById(pageName);

    if (!targetPage || !pageInformation[pageName]) {
        console.error("Không tìm thấy trang:", pageName);
        return;
    }


    // Ẩn tất cả trang và hiện trang được chọn
    pages.forEach(page => {

        page.classList.toggle(
            "active",
            page.id === pageName
        );

    });


    // Cập nhật trạng thái Sidebar
    navItems.forEach(item => {

        item.classList.toggle(
            "active",
            item.dataset.page === pageName
        );

    });


    // Cập nhật tiêu đề
    pageTitle.textContent =
        pageInformation[pageName].title;

    pageDescription.textContent =
        pageInformation[pageName].description;


    // Cuộn lên đầu trang
    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });

}


/* =========================================
   2. SỰ KIỆN SIDEBAR
========================================= */

navItems.forEach(item => {

    item.addEventListener("click", () => {

        showPage(item.dataset.page);

    });

});


/* =========================================
   3. SỰ KIỆN CÁC NÚT ĐIỀU HƯỚNG
========================================= */

const navigationButtons =
    document.querySelectorAll("[data-go]");


navigationButtons.forEach(button => {

    button.addEventListener("click", () => {

        showPage(button.dataset.go);

    });

});


/* =========================================
   4. CHỌN FILE TÀI LIỆU
========================================= */

const fileInput =
    document.getElementById("file-input");

const selectedFile =
    document.getElementById("selected-file");

const analyzeButton =
    document.getElementById("analyze-button");

const analysisNotice =
    document.getElementById("analysis-notice");


let currentFile = null;


fileInput.addEventListener("change", () => {

    const file = fileInput.files[0];

    if (!file) {
        currentFile = null;
        selectedFile.textContent =
            "Chưa có tài liệu được chọn.";

        analyzeButton.disabled = true;
        return;
    }


    // Kiểm tra định dạng
    const allowedExtensions = [".pdf", ".docx"];

    const fileName = file.name.toLowerCase();

    const isValid = allowedExtensions.some(
        extension => fileName.endsWith(extension)
    );


    if (!isValid) {

        currentFile = null;

        selectedFile.textContent =
            "Định dạng file không được hỗ trợ.";

        analyzeButton.disabled = true;

        fileInput.value = "";

        analysisNotice.textContent =
            "Vui lòng chọn file PDF hoặc DOCX.";

        return;
    }


    // Kiểm tra dung lượng: giới hạn giao diện 20 MB
    const maxSize = 20 * 1024 * 1024;

    if (file.size > maxSize) {

        currentFile = null;

        selectedFile.textContent =
            "File vượt quá giới hạn 20 MB.";

        analyzeButton.disabled = true;

        fileInput.value = "";

        analysisNotice.textContent =
            "Vui lòng chọn tài liệu có dung lượng nhỏ hơn 20 MB.";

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

    analysisNotice.textContent = "";

});


/* =========================================
   5. NÚT PHÂN TÍCH TÀI LIỆU
========================================= */

analyzeButton.addEventListener("click", () => {

    if (!currentFile) {

        analysisNotice.textContent =
            "Vui lòng chọn tài liệu trước khi tiếp tục.";

        return;
    }


    const subject =
        document.getElementById("subject-select").value;

    const grade =
        document.getElementById("grade-select").value;


    analysisNotice.textContent =
        "Đã chọn tài liệu " +
        currentFile.name +
        ", môn " +
        subject +
        ", lớp " +
        grade +
        ". Giao diện đã sẵn sàng; cần kết nối API Backend để thực hiện phân tích thực tế.";

});


/* =========================================
   6. TÌM KIẾM KIẾN THỨC
========================================= */

const searchForm =
    document.getElementById("search-form");

const searchInput =
    document.getElementById("search-input");

const searchNotice =
    document.getElementById("search-notice");


searchForm.addEventListener("submit", event => {

    event.preventDefault();

    const keyword = searchInput.value.trim();


    if (!keyword) {

        searchNotice.textContent =
            "Vui lòng nhập nội dung cần tìm kiếm.";

        searchInput.focus();

        return;
    }


    searchNotice.textContent =
        'Đã nhận từ khóa "' +
        keyword +
        '". Cần kết nối API tìm kiếm Backend để trả về kiến thức phù hợp.';

});


/* =========================================
   7. KHỞI TẠO WEBSITE
========================================= */

showPage("home");

