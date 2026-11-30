# Báo cáo Ngày 5 — dbt + staging models

> Mục tiêu: từ `raw.job_postings` (JSONB) → `stg_job_postings` + `stg_job_skills` có kiểu dữ liệu rõ ràng, có test.
> Ngày: 2026-11-30 · Chi phí: **$0**.

---

## 1. Kết quả

| Hạng mục | Trạng thái |
|---|---|
| dbt-core 1.11.17 + dbt-postgres 1.11.0 | ✅ pin stable (không dùng bản beta 1.13) |
| `dbt_project.yml`, `profiles.yml` | ✅ |
| 2 model: `stg_job_postings`, `stg_job_skills` | ✅ |
| 12 data test | ✅ `PASS=14 WARN=0 ERROR=0` |
| Source freshness | ✅ cảnh báo nếu dữ liệu cũ > 2 ngày |
| Báo cáo + commit | ✅ |

---

## 2. Vì sao có lớp staging

`raw.job_postings.payload` là JSONB. Nếu mỗi dashboard/analyst tự bóc JSON thì:
- logic làm sạch bị lặp ở nhiều nơi → dễ lệch số;
- không ai kiểm chứng được "salary đã parse đúng chưa";
- đổi cách parse phải sửa mọi query.

Staging gom việc đó về **một chỗ**, một grain, có test. Nguyên tắc: chỉ đổi tên, cast, tách — **không join, không tổng hợp**.

---

## 3. Cấu trúc dbt

```
dbt/
├── dbt_project.yml          # profile, materialized=view cho staging
├── profiles.yml             # đọc env POSTGRES_* (an toàn để commit)
└── models/staging/
    ├── sources.yml          # khai báo raw.job_postings + freshness
    ├── schema.yml           # test cho 2 model
    ├── stg_job_postings.sql # JSONB -> cột có kiểu
    └── stg_job_skills.sql   # unnest mảng skills -> 1 dòng/(job, skill)
```

`profiles.yml` dùng `env_var()` với default trùng `docker-compose` → không hard-code secret, vẫn chạy được ngay sau khi clone.

---

## 4. `stg_job_postings` — bóc JSONB

```sql
payload ->> 'title'                  as title,
(payload ->> 'posted_at')::date      as posted_at,
(payload ->> 'salary_min')::bigint   as salary_min,
(payload ->> 'is_salary_negotiable')::boolean as is_salary_negotiable,
payload -> 'skills'                  as skills,   -- giữ JSONB cho model sau unnest
```

Hai cột **derive** đáng chú ý:

| Cột | Công thức | Vì sao |
|---|---|---|
| `is_active` | `valid_through is null or valid_through >= current_date` | job hết hạn vẫn nằm trong DB nhưng không nên tính vào "đang tuyển" |
| `salary_mid` | `(salary_min + salary_max) / 2` khi cả hai tồn tại và hợp lệ | dùng cho so sánh lương; tránh chia cho null |

Lưu ý: `salary_mid` chỉ tính khi `salary_max >= salary_min` — chặn dữ liệu rác.

---

## 5. `stg_job_skills` — tách mảng

```sql
from source,
    lateral jsonb_array_elements_text(coalesce(payload -> 'skills', '[]'::jsonb)) as skill
```

- `coalesce(..., '[]')`: job không có skills vẫn không lỗi.
- `select distinct`: một job nhắc "SQL" 3 lần vẫn chỉ tính 1.
- Grain: **1 dòng / (source_id, skill)** — chuẩn bị cho `fct_job_skills` Ngày 10.

---

## 6. Test — 12 cái, đều có lý do

| Test | Bắt lỗi gì |
|---|---|
| `unique` + `not_null` trên `source_id` | loader bị nhân đôi bản ghi |
| `not_null` trên `title`, `company` | parser trả về rỗng |
| `accepted_values` currency ∈ {VND, USD} (chỉ khi not null) | nguồn mới trả về loại tiền lạ |
| `relationships` skills → postings | unnest sinh ra skill mồ côi |
| `not_null` trên `is_active` | nhánh CASE thiếu xử lý |
| source `freshness` cảnh báo > 2 ngày | pipeline chết mà không ai biết |

`dbt build` = **run model + test** theo thứ tự phụ thuộc. Một lệnh, không cần nhớ chạy test riêng.

---

## 7. Kết quả thật

```
Done. PASS=14 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=14
```

| Chỉ số | Giá trị |
|---|---|
| Số job trong staging | 61 |
| Lương "thoả thuận" | 43 (70%) |
| Đang active | 54 |
| Ngày đăng cũ nhất / mới nhất | 2026-11-16 / 2026-11-26 |

Top skill (từ `stg_job_skills`):

| Skill | Số job |
|---|---|
| SQL | 7 |
| Business Analyst | 7 |
| Python | 6 |
| C# | 5 |
| API | 5 |
| Tester | 5 |

→ Bảng này chính là nền của `mart_skill_demand` (Ngày 11).

---

## 8. Ba lỗi/cảnh báo đã xử lý

1. **dbt cài bản beta 1.13.0-b1** — vì `pip install dbt-postgres` kéo core mới nhất. Sửa: pin `dbt-core==1.11.17` + `dbt-postgres==1.11.0` trong `requirements-dbt.txt`.
2. **`PropertyMovedToConfigDeprecation`** — `freshness` và `loaded_at_field` trong `sources.yml` phải nằm trong `config:`. Đã chuyển.
3. **`tests:` → `data_tests:` và `arguments:`** — dbt 1.11 đổi cú pháp generic test. Đã cập nhật, `dbt build` sạch cảnh báo.

---

## 9. Câu hỏi phỏng vấn

**Q1. Vì sao staging là `view` chứ không phải `table`?**
> "Staging chỉ là rename/cast trên 61 dòng, view gần như miễn phí và luôn phản ánh dữ liệu mới nhất. Khi bảng lên hàng triệu dòng và bị join nhiều, tôi sẽ đổi sang table hoặc incremental — đánh đổi tốc độ đọc lấy chi phí ghi."

**Q2. Làm sao biết dữ liệu nguồn đã cũ?**
> "dbt source freshness dùng `loaded_at_field = last_seen_at`; quá 2 ngày là warn, quá 7 ngày là error. Nó gắn với lịch chạy Airflow ở Tuần 3."

**Q3. Test nào quan trọng nhất?**
> "`unique` + `not_null` trên `source_id` — vì grain sai làm mọi số liệu phía sau sai. Tiếp theo là `relationships` giữa skills và postings, vì unnest là chỗ dễ sinh bản ghi mồ côi."

**Q4. Tại sao không đưa `is_active` vào raw?**
> "Raw phải bất biến theo thời gian. `is_active` phụ thuộc `current_date`, nên nó thuộc về lớp transform — tính lại mỗi lần chạy."

---

## 10. Ngày 6 (chuẩn bị)

- [ ] `dim_company`, `dim_skill`, `dim_location`, `dim_date`
- [ ] `fct_job_postings` (grain: 1 posting), `fct_job_skills`
- [ ] Surrogate key bằng `dbt_utils.generate_surrogate_key`
- [ ] Test `relationships` fact → dim

---

## 11. Chạy end-to-end đầu tiên (cùng ngày)

Lần đầu tiên chạy đủ 3 bước như một pipeline thật:

```bash
make scrape PAGES=40   # 600s, 0 trang lỗi
make load              # partition hôm nay
make dbt-build         # 14/14 PASS
```

| Bước | Kết quả |
|---|---|
| Crawl 40 trang | 800 job đọc · 449 bỏ sớm theo slug · **31 job IT** · 39 trùng |
| Load | 31 rows → **inserted=16, updated=15** (15 job đã có từ 26/11, vẫn còn hạn) |
| `raw.job_postings` | **77 dòng**, dt từ 2026-11-26 → 2026-11-30 |
| `stg_job_postings` | 77 dòng · 71 active · 51 thoả thuận · 22 có `salary_mid` |
| `dbt source freshness` | **PASS** (last_seen = 2026-11-30) |

Top skill sau 2 ngày dữ liệu:

| Skill | Job |
|---|---|
| Python | 11 |
| Java | 8 |
| Oracle | 8 |
| Business Analyst | 7 |
| PostgreSql | 7 |
| SQL | 7 |

Đáng chú ý: `updated=15` chứng minh upsert hoạt động — 15 job được thấy lại và `last_seen_at` trôi lên, `first_seen_at` vẫn giữ 26/11. Đây chính là cơ chế phân biệt "job mới" và "job còn sống".
