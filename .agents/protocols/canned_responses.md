# STANDARDIZED CANNED RESPONSE PROTOCOLS (ARCHITECTURE v2.2.3)

> **Navigation**: [← Master Rules](../../RULE.template.md) • [Tool Routing Matrix](tool_routing_matrix.md) • [ReAct Workflow](../workflows/information_update_react_workflow.md) • [Gemini Web Protocol](gemini_web_import_code_protocol.md)

> This document defines the canonical markdown templates returned to the candidate upon completing an update interaction.
> Every response must adhere strictly to these formats, ensuring verifiable metrics, file links, and clear next steps.

---

## 1. Mẫu 1: `CANNED_EXP_CONFIRMATION` (Cập Nhật Kinh Nghiệm Mới)

```markdown
### 🏢 XÁC NHẬN CẬP NHẬT KINH NGHIỆM: [{COMPANY}] — [{ROLE}]

- **Mã Thực Thể (Entity ID)**: `{entity_id}`
- **Thời Gian & Địa Điểm**: `{duration}` | `{location}`
- **Phòng Ban**: `{department}`
- **Số Liệu Đã Neo (Verified Metric Anchors)**: `{verified_numbers}`

#### 📝 Các Gạch Đầu Dòng Harvard / Google XYZ Đã Chuẩn Hóa:
- **Engineered** automated reporting pipeline using Python and SQL, eliminating 12 hours of weekly reconciliation overhead.
- **Formulated** quantitative variance analysis model across 15 enterprise accounts with zero audit discrepancies.
- **Collaborated** with senior leadership to design dynamic executive dashboards, accelerating monthly close cycle by 40%.

#### 🛡️ Trạng Thái Kiểm Định Kỹ Thuật:
- ✅ **SSOT Integrity**: Đã vượt qua `scripts/validate_ssot.py` (394+ assertions verified).
- ✅ **YAML Frontmatter**: Đã ghi nhận `verified_numbers` vào schema Tầng 2.
- 📁 **Tệp Lưu Trữ**: [{rel_path}](file:///{abs_path})

👉 **Khuyến Nghị Bước Kế Tiếp**: Chạy `python3 scripts/compile_cv.py --active-only` để đồng bộ kinh nghiệm mới vào bản nháp CV Harvard 1 trang.
```

---

## 2. Mẫu 2: `CANNED_PROJ_CONFIRMATION` (Cập Nhật Dự Án Kỹ Thuật Mới)

```markdown
### 💻 XÁC NHẬN CẬP NHẬT DỰ ÁN: [{PROJECT_NAME}]

- **Mã Dự Án (Project ID)**: `{entity_id}`
- **Kho Mã Nguồn (Repository)**: [{repo_url}]({repo_url})
- **Tech Stack**: `{tech_stack}`
- **Thời Gian Thực Hiện**: `{timeline}`
- **Số Liệu Định Lượng (Verified Metrics)**: `{verified_numbers}`

#### 🏗️ Sơ Đồ Kiến Trúc Luồng Dữ Liệu (STAR Breakdown):
$$\text{Data Ingestion (APIs)} \longrightarrow \text{Processing and Normalization} \longrightarrow \text{Core Engine} \longrightarrow \text{Output / Visualization}$$

#### 📝 Các Bullet Points Định Lượng Cho CV:
- **Architected** quantitative optimization engine in Python using SciPy across 10,000 simulation runs.
- **Engineered** automated ETL pipeline extracting market telemetry via RESTful APIs, reducing latency by 60%.
- **Deployed** containerized web dashboard visualizing real-time metrics with Docker.

#### 🛡️ Trạng Thái Kiểm Định Kỹ Thuật:
- ✅ **Project Link**: Đã xác thực liên kết repository hợp lệ trong `scripts/validate_cv_rules.py`.
- ✅ **SSOT Veracity**: Toàn bộ số liệu đã neo trực tiếp vào YAML Frontmatter.
- 📁 **Tệp Lưu Trữ**: [{rel_path}](file:///{abs_path})

👉 **Khuyến Nghị Bước Kế Tiếp**: Cập nhật các công nghệ mới (`{tech_stack}`) vào `metadata/core/skills.md` nếu chưa có.
```

---

## 3. Mẫu 3: `CANNED_CRED_CONFIRMATION` (Cập Nhật Chứng Chỉ / Bằng Cấp Mới)

```markdown
### 📜 XÁC NHẬN CẬP NHẬT CHỨNG CHỈ: [{CERTIFICATION_NAME}]

- **Mã Chứng Chỉ (Credential ID)**: `{entity_id}`
- **Tổ Chức Cấp**: `{issuing_org}`
- **Ngày Cấp / Hiệu Lực**: `{issue_date}`
- **Liên Kết Xác Minh (Verification URL)**: [{credential_url}]({credential_url})
- **Trạng Thái Kiểm Định**: Verified (Chính thức)

#### 🎯 Năng Lực & Khung Kiến Thức Đã Chứng Nhận:
- `{topic_1}`: Phương pháp luận và kỹ thuật chuyên sâu.
- `{topic_2}`: Kiến trúc cơ sở dữ liệu và xử lý truy vấn nâng cao.
- `{topic_3}`: Báo cáo phân tích và trực quan hóa dữ liệu điều hành.

#### 🛡️ Trạng Thái Kiểm Định Kỹ Thuật:
- ✅ **Zero-Hallucination Gate**: Xác nhận không vi phạm danh mục chứng chỉ cấm (Forbidden Terms).
- ✅ **SSOT Registry**: Đã cập nhật vào `metadata/portfolio/credentials/`.
- 📁 **Tệp Lưu Trữ**: [{rel_path}](file:///{abs_path})

👉 **Khuyến Nghị Bước Kế Tiếp**: Kiểm tra `metadata/career_roadmap/skills_development_matrix.md` để đánh dấu hoàn thành mục tiêu chứng chỉ quý.
```

---

## 4. Mẫu 4: `CANNED_CORE_CONFIRMATION` (Cập Nhật Thông Tin Tối Cao Tầng 1)

```markdown
### ⚓ XÁC NHẬN ĐỒNG BỘ THÔNG TIN TỐI CAO TẦNG 1 (SSOT SUPREME)

- **Họ Và Tên Pháp Lý**: `{candidate_name}`
- **Email Chuẩn Mực**: `{canonical_email}`
- **Số Điện Thoại**: `{phone_number}`
- **Học Vị / Niên Khóa**: `{graduation_status}` tại `{university_name}`
- **Điểm GPA Chính Thức**: `{gpa}`
- **Định Hướng Sự Nghiệp**: `{target_role}`

#### 🔄 Bảng Đối Soát Đồng Bộ 2 Chiều:
| Anchor | Đường Dẫn | Trạng Thái Đối Soát |
| :--- | :--- | :---: |
| **Ground Truth Anchor** | `metadata/core/GROUND_TRUTH.md` | ✅ Khớp 100% |
| **Core Profile Anchor** | `metadata/core/profile.md` | ✅ Khớp 100% |

#### 🛡️ Trạng Thái Kiểm Định Kỹ Thuật:
- ✅ **SSOT Sentinel**: 0 xung đột dữ liệu, 0 vi phạm email cấm trên toàn bộ 26+ tệp dự án.
- ✅ **LaTeX Heading**: Sẵn sàng đồng bộ sang khối tiêu đề của `cv/Harvard_Master_Resume.template.tex`.

👉 **Khuyến Nghị Bước Kế Tiếp**: Chạy `python3 scripts/compile_cv.py Harvard_Master_Resume.template.tex` (hoặc `Harvard_Master_Resume.tex` sau khi bootstrap) để cập nhật tiêu đề CV.
```

---

## 5. Mẫu 5: `CANNED_ROADMAP_LIA_CONFIRMATION` (Đánh Giá Mốc LIA & Roadmap)

```markdown
### 🧭 XÁC NHẬN ĐÁNH GIÁ MỐC LIA & LỘ TRÌNH NGHỀ NGHIỆP

- **Giai Đoạn Phát Triển**: `{stage_name}` (Ví dụ: Stage 1 Foundation $\to$ Stage 2 Builder)
- **Mục Tiêu Định Hướng**: `{target_role}`
- **Khoảng Thời Gian Đánh Giá**: `{evaluation_period}`

#### 📊 Kết Quả Benchmark 5 Trục Năng Lực (Gap Analysis):
1. **Quantitative / Technical Skills**: `{score_tech}`
2. **Domain Functional Expertise**: `{score_domain}`
3. **Systems & Data Infrastructure**: `{score_systems}`
4. **AI & Autonomous Automation**: `{score_ai}`
5. **Strategic Communication & Leadership**: `{score_comm}`

#### 🎯 Mục Tiêu OKR Quý Kế Tiếp:
- **Key Result 1**: Hoàn thành dự án Flagship `{next_flagship_project}`.
- **Key Result 2**: Nâng cao năng lực kỹ thuật định lượng và đạt chứng chỉ chuyên môn.
- **Key Result 3**: Hoàn thiện bộ hồ sơ ứng tuyển mục tiêu với ATS Match Score $\ge 85\%$.

#### 🏷️ Gắn Nhãn Phiên Bản Bất Biến (Git Tagging):
- **Trạng thái**: `{applied_state}`
- **Lệnh gắn nhãn khuyến nghị**: `git tag applied/{company}-{role}-{date}`

👉 **Khuyến Nghị Bước Kế Tiếp**: Lưu kế hoạch hành động vào `metadata/career_roadmap/gap_analysis_and_action_plan.md`.
```

---

## 6. Mẫu 6: `CANNED_STAGE_TOKEN_VERIFICATION` (Xác Minh Trạng Thái Mật Mã StageToken)

```markdown
### 🔐 XÁC NHẬN KIỂM ĐỊNH MẬT MÃ STAGETOKEN (RFC 7519 JWT)

- **Mã Token Định Danh (Token JTI)**: `{jti}`
- **Định Danh Tiến Trình (Run ID)**: `{run_id}`
- **Giai Đoạn Xác Thực (Stage Claim)**: `{stage}` (Giai đoạn hợp lệ)
- **Phương Thức AI (AI Mode)**: `{ai_mode}` (`BYOK` | `MCP` | `BRIDGE`)
- **Liên Kết Chuỗi Xích (Previous Token JTI)**: `{prev_jti}`

#### 🛡️ Kết Quả Kiểm Tra Rào Chắn Mật Mã:
- ✅ **Chữ Ký Mật Mã (Signature)**: Thuật toán `HS256` khớp khóa `STAGE_SIGNING_KEY` trong Secret Vault.
- ✅ **Tính Toàn Vẹn Dữ Liệu (Payload SHA-256)**: Digest `{payload_sha256}` khớp 100% nội dung tải nạp.
- ✅ **Thời Hạn Hiệu Lực (TTL Expiration)**: Còn hiệu lực (`exp: {exp}` > hiện tại, thời lượng 1800s).
- ✅ **Chuỗi Xích Trạng Thái (Stage Hash Chain)**: Đảm bảo tính liên tục của chuỗi tiến trình.

👉 **Khuyến Nghị Bước Kế Tiếp**: Chuyển tiếp payload sang giai đoạn kế tiếp `{next_stage}` với mã token `{jti}` làm `prev_jti`.
```

---

## 7. Mẫu 7: `CANNED_FASTMCP_CONFIRMATION` (Xác Nhận Thực Thi Công Cụ FastMCP)

```markdown
### ⚡ XÁC NHẬN THỰC THI CÔNG CỤ FASTMCP: [{MCP_TOOL_NAME}]

- **Công Cụ Đã Gọi (MCP Tool Invoked)**: `{mcp_tool_name}` (`get_ssot_context` | `submit_tailored_payload` | `run_sentinel_audit` | `compile_cv_pdf`)
- **Mã Token Đầu Vào (Input Token)**: `{input_stage_token}` (Giai đoạn `{input_stage}`)
- **Mã Token Đầu Ra (Output Token)**: `{output_stage_token}` (Giai đoạn `{output_stage}`)
- **Kênh Truyền Thông (Transport)**: `stdio` (Zero Stdout Pollution, logging redirected to `career_os.log`)

#### 📦 Kết Quả Thực Thi & Tạo Artifact:
- **Trạng Thái Kiểm Định**: `{execution_status}` (Exit code 0)
- **Tệp Artifact Đã Tạo**: `{artifact_path}` (Ví dụ: `dist/aux/{output_name}.tex` hoặc `dist/pdf/{output_name}.pdf`)
- **Rào Chắn An Ninh**: Đã xác nhận `_verify_path_within_root` (Ngăn chặn 100% path-traversal).

👉 **Khuyến Nghị Bước Kế Tiếp**: Gửi phản hồi JSON-RPC tới desktop client `{desktop_client}` (Claude Desktop / Cursor) và tiếp tục chu trình tiếp theo.
```

---

## 8. Mẫu 8: `CANNED_GEMINI_WEB_HANDSHAKE` (Xác Nhận Kết Nối Gemini Web `Import code`)

```markdown
### 🌐 XÁC NHẬN KẾT NỐI GEMINI WEB `IMPORT CODE` (CODEBASE-AWARE GATEWAY)

- **Chế Độ Vận Hành (AI Mode)**: `GEMINI_WEB_IMPORT` (Read-Only Snapshot, Zero-API)
- **Giao Thức Tham Chiếu**: `.agents/protocols/gemini_web_import_code_protocol.md`
- **Trạng Thái Sẵn Sàng**: `READY_FOR_GW_TASKS`

#### 📂 Danh Mục Ngữ Cảnh Đã Nạp Từ Kho Mã Nguồn (Codebase Manifest):
- **Tier 1 Core Anchors**: `{core_anchors_loaded}` (`metadata/core/GROUND_TRUTH*`, `profile*`, `skills*`)
- **Tier 2 Portfolio Entities**: `{portfolio_entity_ids}` (Experiences, Projects, Credentials)
- **Tier 3 Active Applications**: `{active_applications}` (`metadata/applications/active/`)
- **Vùng Cấm Đã Cô Lập (Dead Zone Excluded)**: `metadata/archive/`, `dist/`, `.git/`, `.env*`

#### 🛡️ Rào Chắn Đã Kích Hoạt Từ `template.config.json`:
- **Giới hạn độ dài Bullet**: $\le$ `{max_char_per_bullet}` ký tự | **Tối đa**: `{max_bullets_per_entry}` bullets/mục.
- **Số thuật ngữ cấm đã nạp**: `{forbidden_terms_count}` quy tắc.
- **Cam Kết Thực Thi**: Không sửa trực tiếp `.tex`, không bịa đặt số liệu ($\text{Nums}(y) \subseteq \text{Nums}(\text{SSOT})$), luôn xuất JSON / YAML-MD chuẩn kèm lệnh kiểm định cục bộ.

👉 **Khuyến Nghị Bước Kế Tiếp**: Gửi một trong 4 hợp đồng tác vụ (`GW_TASK_TAILOR_CV`, `GW_TASK_UPDATE_SSOT`, `GW_TASK_AUDIT_REVIEW`, `GW_TASK_INTERVIEW_PREP`) hoặc gói `DELTA_SYNC` khi mã nguồn cục bộ thay đổi.
```
