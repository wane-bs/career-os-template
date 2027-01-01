# DANH MỤC HỒ SƠ & TRẠNG THÁI ỨNG TUYỂN

> 🌐 **Ngôn ngữ**: [English](README.md) | **Tiếng Việt**
> **Điều hướng**: [← Trung Tâm Tài Liệu](../../docs/vi/README.md) • [Quy Tắc Hệ Thống](../../docs/vi/RULE.md) • [Quy Tắc Agent Ứng Tuyển](AGENTS.md) • [Kho Lưu Trữ Lạnh](archived/README.vi.md) • [Quy Trình Tùy Biến CV](../../.agents/workflows/cv_tailor_workflow.md)

Thư mục này theo dõi toàn bộ hồ sơ ứng tuyển tùy biến theo hai tầng lưu trữ tách biệt:

- `active/`: Các đợt tuyển dụng đang mở, vị trí đang theo đuổi, `tailored_payload.json` và lịch phỏng vấn sắp tới (ví dụ: `active/sample_role/`).
- `archived/`: Các đợt ứng tuyển đã khép lại, offer đã nhận, hồ sơ bị từ chối hoặc đã rút (lưu trữ lạnh phục vụ phân tích hồi cứu).

AI Agent tự động bỏ qua các hồ sơ trong `archived/` thông qua [`.agents/hooks/applications_filter.json`](../../.agents/hooks/applications_filter.json) để giữ tốc độ quét hồ sơ đang hoạt động ở mức $O(1)$.
