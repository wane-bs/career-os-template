# HƯỚNG DẪN PHÁT HÀNH: FORK & KHỞI TẠO KHO CAREEROS CÁ NHÂN (v2.2.3)

> 🌐 **Ngôn ngữ**: [English](../../PUBLISH_GUIDE.md) | **Tiếng Việt**
> **Điều hướng**: [← README (VI)](../../README.vi.md) • [Trung Tâm Tài Liệu](README.md) • [Cẩm Nang Vận Hành](SYSTEM_GUIDE.md) • [Sổ Tay PDK](PDK_DEVELOPER_GUIDE.md) • [Ghi Chú v2.2](RELEASE_NOTES_v2.2.md)

Tài liệu này hướng dẫn từng bước cách tách mẫu, khởi tạo dữ liệu cá nhân, kiểm định an ninh và phát hành CareerOS thành kho lưu trữ GitHub độc lập của riêng bạn, cũng như hướng dẫn cài đặt cho người dùng cuối.

---

## Bước 1: Sao Chép Template Sang Thư Mục Làm Việc Mới

Từ thư mục gốc của kho mẫu, sao chép sang thư mục dự án độc lập trên máy cá nhân:

```bash
# Ví dụ trên Linux/macOS
cp -r career-os-template ~/my-career-os
cd ~/my-career-os
```

---

## Bước 2: Khởi Tạo Một Chạm (`scripts/bootstrap.py`)

Ở Kiến trúc v2.2, bạn không cần đổi tên thủ công 14 tệp `.template.*` hay tìm-thay thế bằng tay. Hãy dùng công cụ bootstrap tích hợp:

```bash
# Khởi tạo một chạm với thông tin cá nhân của bạn
python3 scripts/bootstrap.py \
  --name "Jane Doe" \
  --email "jane.doe@example.com" \
  --phone "(+1) 555-0199" \
  --location "New York, NY, USA" \
  --role "Quantitative Analyst" \
  --university "Columbia University" \
  --gpa "3.85 / 4.0"
```

Script sẽ tự động:
1. Sinh toàn bộ tệp vận hành `*.md` và `*.tex` từ các tệp `*.template.*`.
2. Thay thế toàn bộ token giữ chỗ trong `metadata/`, `cv/` và tài liệu.
3. Chạy ngay `validate_ssot.py` và `validate_cv_rules.py` để bảo đảm 0 lỗi quy tắc.

*(Tùy chọn: chạy thêm `--dry-run` để xem trước các thay đổi mà không ghi xuống ổ đĩa).*

---

## Bước 3: Cài Đặt Phụ Thuộc Cục Bộ

Đảm bảo máy trạm đã cài đặt TeX Live, Poppler và Python 3.11+:

```bash
# Ubuntu / Debian
sudo apt-get update
sudo apt-get install -y texlive-latex-base texlive-latex-extra texlive-fonts-recommended poppler-utils python3

# macOS (Homebrew)
brew install --cask mactex-no-gui
brew install poppler python3

# Windows
# Cài đặt MiKTeX hoặc TeX Live cho Windows, Python 3.11+ và Poppler cho Windows.
```

---

## Bước 4: Kiểm Định & Biên Dịch Master CV Ban Đầu

```bash
# 1. Kiểm toán toàn vẹn SSOT & tính xác thực số liệu
python3 scripts/validate_ssot.py

# 2. Kiểm tra quy tắc cấu trúc CV & độ phủ từ khóa ATS
python3 scripts/validate_cv_rules.py

# 3. Biên dịch Master Resume (chuẩn Harvard 1 trang)
python3 scripts/compile_cv.py Harvard_Master_Resume.template.tex
# (Hoặc sau khi bootstrap: python3 scripts/compile_cv.py Harvard_Master_Resume.tex)
```

---

## Bước 5: Kiểm Toán Zero-Leakage Trước Khi Đẩy Lên GitHub

Trước khi công khai kho mã nguồn, chạy trọn bộ sentinel và 175 bài kiểm thử để đảm bảo tuyệt đối không rò rỉ bí mật hay PII:

```bash
# 1. Chạy các sentinel tất định
python3 scripts/validate_ssot.py
python3 scripts/validate_cv_rules.py
python3 scripts/tailor_pipeline.py --self-test
python3 scripts/react_update_engine.py --self-test

# 2. Chạy đủ 175 kiểm thử & rào chắn Zero-Leakage
python3 -m unittest discover tests/ -v
python3 -m unittest tests/test_security_leakage.py -v

# 3. Xác minh launcher smoke test & PDK CLI
python3 launcher.py --smoke-test
python3 launcher.py --pdk info
python3 launcher.py --pdk list
```

### Chuỗi 4 Lệnh Commit & Push Chuẩn Hóa:

```bash
# 1. Khởi tạo kho git
git init
git branch -M main

# 2. Đưa tệp vào vùng chờ và tạo commit
git add .
git commit -m "feat: CareerOS Architecture v2.2.3 - Multi-Mode Launcher, Packaging CI/CD, Stage Tokens, Campaign Analytics & UI"

# 3. Gắn nhãn phiên bản chuẩn
git tag -a v2.2.3 -m "Release CareerOS v2.2.3 (Standalone Desktop, FastMCP & Security Hardened Release)"

# 4. Liên kết remote và đẩy kèm tags
git remote add origin https://github.com/YOUR_ACCOUNT/career-os.git
git push -u origin main --tags
```

GitHub Actions CI (`.github/workflows/ci.yml`) sẽ tự động chạy toàn bộ sentinel và kiểm thử trên mọi pull request và lần push.

---

## Bước 6: Pipeline Phát Hành Đa Nền Tảng Tự Động (v2.2.3)

CareerOS tích hợp pipeline phát hành đa nền tảng (`.github/workflows/release.yml`) kích hoạt tự động khi đẩy tag `v*` (hoặc chạy thủ công qua `workflow_dispatch`):

1. **Kiểm toán trước phát hành**: Chạy đủ 175 unit tests, SSOT sentinels và quét Gitleaks.
2. **Ma trận build đa nền tảng**:
   - **Windows**: `CareerOS-Setup.exe` (bộ cài Inno Setup) và `CareerOS-Windows-Portable.zip`.
   - **Linux**: `CareerOS-Linux-x64.tar.gz`.
   - **macOS**: `CareerOS-macOS.zip`.
3. **Smoke Test gói đóng gói**: Tự động chạy `--smoke-test` trên từng bản build (`CAREER_OS_SMOKE_TEST_OK`).
4. **Cam kết Zero-Leakage**: Đảm bảo 0 tệp `.env` hoặc khóa bí mật trong gói phát hành.
5. **Tài sản phát hành & Checksums**: Đính kèm toàn bộ bộ cài và tệp `SHA256SUMS.txt` hợp nhất lên GitHub Release.

---

## 🚀 Hướng Dẫn Cài Đặt & Vận Hành Cho Người Dùng Cuối

Dành cho người dùng chạy trực tiếp tệp thực thi độc lập mà không cần cài Python:

### 1. Tải & Khởi Chạy Gói Độc Lập
- Tải gói cài đặt tương ứng hệ điều hành từ GitHub Releases.
- **Windows**: Chạy `CareerOS-Setup.exe` (hoặc giải nén `CareerOS-Windows-Portable.zip` rồi mở `CareerOS.exe`).
- **Linux**: Giải nén `tar -xzf CareerOS-Linux-x64.tar.gz` và chạy `./CareerOS/CareerOS`.
- **macOS**: Giải nén `CareerOS-macOS.zip` và chạy `./CareerOS/CareerOS`.

### 2. Xử Lý Cảnh Báo Bảo Mật Hệ Điều Hành (Unsigned Binary)
CareerOS là dự án mã nguồn mở và tệp thực thi chưa gắn chữ ký số thương mại. Khi hệ điều hành hiển thị cảnh báo ở lần chạy đầu tiên:
- **Windows (Microsoft Defender SmartScreen)**: Nhấn **More info (Thông tin thêm)** $\rightarrow$ **Run anyway (Vẫn chạy)**.
- **macOS (Apple Gatekeeper)**: Mở **System Settings $\rightarrow$ Privacy & Security $\rightarrow$ Open Anyway**, hoặc chạy lệnh:
  ```bash
  xattr -cr /path/to/CareerOS
  ```
- **Linux**: Cấp quyền thực thi: `chmod +x CareerOS`.
- **Kiểm chứng tính toàn vẹn (`SHA256SUMS.txt`)**:
  - Linux: `sha256sum -c SHA256SUMS.txt`
  - macOS: `shasum -a 256 -c SHA256SUMS.txt`
  - Windows: `Get-FileHash CareerOS-Setup.exe -Algorithm SHA256`

### 3. Kiến Trúc Không Gian Dữ Liệu (`CareerOS_Workspace`)
Ứng dụng tách biệt hoàn toàn mã nhị phân khỏi dữ liệu nghề nghiệp cá nhân:
- **Đường dẫn mặc định**: `~/CareerOS_Workspace` (Linux/macOS) hoặc `%USERPROFILE%\CareerOS_Workspace` (Windows).
- **Đường dẫn tùy biến**: Đặt biến môi trường `CAREER_OS_HOME`.
- **Bảo toàn dữ liệu**: Nâng cấp hoặc gỡ cài đặt CareerOS **không bao giờ xóa** workspace cá nhân, hồ sơ SSOT (`metadata/`) hay các bản CV PDF đã xuất.

### 4. Cấu Hình 4 Chế Độ AI
Mở giao diện web CareerOS và chọn chế độ AI tại thanh bên:
1. **Zero-API Prompt Bridge (Stage Token)**: Miễn phí 100%, không cần API key; sinh mã JWT `S0` kèm prompt dán vào mọi Web AI (ChatGPT, Claude, Gemini, DeepSeek) và dán JSON trả về để chuyển sang `S3`.
2. **Gemini Web `Import code` (Codebase-Aware Zero-API)**: Đính kèm trực tiếp kho mã nguồn vào Gemini Web qua **`+` -> `More uploads` -> `<> Import code`** (xem [`.agents/protocols/gemini_web_import_code_protocol.md`](../../.agents/protocols/gemini_web_import_code_protocol.md)).
3. **Direct Gemini / OpenAI API (BYOK)**: Nhập API key cá nhân (hỗ trợ SafeSSL Gemini + dự phòng tương thích OpenAI), lưu an toàn trong OS Keyring với RAM fallback — tuyệt đối không ghi key ra ổ đĩa.
4. **Local MCP Server (`--mcp`)**: Chạy FastMCP qua `stdio` không mở trình duyệt, giữ chuẩn JSON-RPC sạch 100%.

### 5. Kết Nối MCP 1 Chạm (Claude Desktop / Cursor)
Thêm cấu hình sau vào `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "career-os": {
      "command": "CareerOS",
      "args": ["--mcp"],
      "env": {
        "CAREER_OS_HOME": "${CAREER_OS_HOME}"
      }
    }
  }
}
```

### 6. Cài Đặt LaTeX & Xuất PDF (Hoặc Dùng Overleaf)
- **Windows**: Cài [MiKTeX](https://miktex.org/) hoặc TeX Live.
- **Linux**: `sudo apt-get install -y texlive-latex-base texlive-latex-extra texlive-fonts-recommended poppler-utils`.
- **macOS**: `brew install --cask mactex-no-gui && brew install poppler`.
- **Chiến Lược B (Overleaf Fallback)**: Nếu chưa cài LaTeX cục bộ, nhấn **"Copy LaTeX Code"** ở Tab 2 (Auto CV Compiler) và dán trực tiếp vào [Overleaf](https://www.overleaf.com/) để xuất PDF.
