# KHO LƯU TRỮ HỒ SƠ ỨNG TUYỂN ĐÃ ĐÓNG (COLD STORAGE)

> 🌐 **Ngôn ngữ**: [English](README.md) | **Tiếng Việt**
> **Điều hướng**: [← Danh Mục Ứng Tuyển](../README.vi.md) • [Trung Tâm Tài Liệu](../../../docs/vi/README.md) • [Quy Tắc Agent Ứng Tuyển](../AGENTS.md)

Thư mục này lưu trữ lịch sử `context.md` và `tailored_payload.json` của các đợt ứng tuyển đã hoàn tất hoặc đã đóng.

## Chuyển Đổi Trạng Thái Vòng Đời
Khi một đợt ứng tuyển kết thúc:
1. Cập nhật `status: "archived"` trong tệp `context.md`.
2. Di chuyển thư mục ứng tuyển từ `metadata/applications/active/<target>` sang `metadata/applications/archived/<target>`.
3. Thao tác này giữ cho `metadata/applications/active/` luôn gọn nhẹ, đảm bảo hiệu năng quét $O(1)$ cho [`.agents/hooks/applications_filter.json`](../../../.agents/hooks/applications_filter.json).
