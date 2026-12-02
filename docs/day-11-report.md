# Báo cáo ngày 11 — Marts

Ngày 02/12/2026: tạo ba marts phân tích và một model incremental.

- `mart_skill_demand`: số job đầu tiên được hệ thống quan sát trong 7 và 30 ngày gần nhất (tính cả hôm nay); không phải số tin được đăng.
- `mart_salary_by_skill`: thống kê trung vị, thấp nhất, cao nhất của `salary_mid`; tách theo currency và salary_unit, loại dòng thiếu midpoint hoặc đơn vị.
- `mart_top_companies`: số job và skill phân biệt theo company.
- `mart_job_first_seen`: incremental theo `last_seen_at`, khóa `source_id`; test so sánh hai chiều với fact. Giả định timestamp không lùi; đồng hồ sai hoặc thay đổi logic cũ có thể cần `--full-refresh`.

Kiểm chứng trên dữ liệu thật lúc chạy: 139 dòng skill, 41 nhóm lương, 52 công ty, incremental 104 dòng. Chạy incremental lần hai: `PASS=1`; so sánh hai chiều với fact: 0 dòng lệch. `make test`: 74 passed, 1 skipped; `make lint`: đạt; `dbt build`: PASS=69 WARN=0 ERROR=0. Dữ liệu chỉ phản ánh mẫu TopDev.

Ví dụ trong mẫu: Python xuất hiện ở 13 job đầu tiên được quan sát trong 30 ngày; MBBANK có 13 job. Đây không đại diện toàn thị trường.
