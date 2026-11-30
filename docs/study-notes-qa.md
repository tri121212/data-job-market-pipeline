# Sổ tay ôn tập — Q&A dự án Data Job Market Pipeline

> Cách dùng: mỗi câu có **trả lời ngắn 30 giây** (để nói khi phỏng vấn) và **giải thích sâu** (để hiểu).
> File này được bổ sung sau mỗi ngày làm việc. Cập nhật gần nhất: **Ngày 5**.

---

## Phần 1 — Nguồn dữ liệu & crawler (Ngày 2–3)

### Q1. Vì sao lấy dữ liệu từ sitemap thay vì crawl trang `/it-jobs`?

**Ngắn:** Trang listing render bằng JavaScript nên HTML tải về rỗng; sitemap là XML tĩnh, đầy đủ và ổn định.

**Sâu:** `/it-jobs` là Next.js client-rendered — `requests` + BeautifulSoup nhận về 0 link job, tiêu đề còn ghi "Recruiting 0 positions". Sitemap trả về 480 trang × 20 URL ≈ 9.600 job, có `lastmod`, và `robots.txt` cho phép. Đi qua sitemap cũng tránh phải chạy headless browser (nặng, dễ bị chặn).

**Bẫy:** tưởng "fetch được trang là lấy được dữ liệu" — phải kiểm tra HTML có chứa dữ liệu thật hay chỉ là khung.

---

### Q2. Vì sao không lọc job IT bằng field `industry`?

**Ngắn:** Field đó do nhà tuyển dụng tự khai, sai rất nhiều.

**Sâu:** Đo trên 8 job liên tiếp: cả 8 ghi `"industry": "Information Technology"` nhưng thực chất là telesales/ngân hàng (MBBANK "Tập sự Chuyên viên Khách hàng"). Cách đúng: lọc theo title + skills, dùng `industry` làm tín hiệu phụ.

**Bài học:** không tin một field free-text duy nhất để phân loại; luôn kiểm chứng bằng dữ liệu thật.

---

### Q3. Vì sao dedupe theo `source_id` mà không theo URL?

**Ngắn:** Một job có thể có nhiều URL; `source_id` ổn định hơn.

**Sâu:** URL có thể kèm tracking (`?src=topdev_home`), slug đổi khi sửa tiêu đề, job bị đăng lại. `source_id` (đuôi số của URL job) là khoá tự nhiên ổn định. Nhờ đó loader dùng được `ON CONFLICT (source_id) DO UPDATE`.

**Bẫy:** tưởng `identifier.value` trong JSON-LD là ID job — thực ra **đó là ID công ty** (xem Q4).

---

### Q4. Vì sao `identifier.value` không dùng làm ID job?

**Ngắn:** Vì nó là ID công ty, không phải ID bài đăng.

**Sâu:** JSON-LD có `identifier: {name: "MBBANK", value: 94346}` và `hiringOrganization.sameAs: ".../companies/mbbank-94346"` — cùng số 94346. MBBANK đăng cùng một vị trí cho 20 địa điểm (mỗi địa điểm một job id riêng) nhưng chung company id → dedupe theo nó sẽ gộp mất 19 job.

**Cách phát hiện:** lần chạy đầu có 38/40 record bị coi là trùng — tỷ lệ bất thường là dấu hiệu bug, không phải "dữ liệu bẩn".

---

### Q5. Vì sao đặt `sleep(1)` giữa các request?

**Ngắn:** Lịch sự với nguồn, tránh 429/403 và ban IP, và có throughput dự đoán được.

**Sâu:** 1 req/s → 9.600 job mất ~2h40. Biết trước để thiết kế lịch chạy (chỉ crawl trang mới mỗi ngày). Kèm retry 3 lần với exponential backoff cho lỗi tạm thời.

**Nếu bị hỏi "làm sao nhanh hơn":** tăng số trang mỗi lần chạy hoặc backfill ngoài giờ, không bắn song song vô tội vạ.

---

### Q6. Crawler chết giữa chừng thì sao?

**Ngắn:** State lưu sau từng trang nên chạy lại chỉ làm tiếp phần còn thiếu.

**Sâu:** `_state/dt=.../pages_done.json` ghi danh sách trang đã xong; mỗi job lỗi chỉ thêm warning, không kill cả trang; trang lỗi vào `failed_pages` để retry lần sau.

**Từ khoá:** fail-soft, checkpoint theo đơn vị việc nhỏ nhất.

---

### Q7. Vì sao lưu cả HTML nếu đã có JSON đã parse?

**Ngắn:** Để re-parse khi sửa parser, không cần crawl lại.

**Sâu:** Ngày 3 mình sửa bộ lọc và chạy `reclassify.py` trên raw đã lưu — 21 record → 11 record đúng, **không tốn request nào**. Đó là giá trị của lớp raw: dữ liệu gốc là nguồn sự thật, logic xử lý có thể đổi.

---

### Q8. Vì sao phải pre-filter theo slug?

**Ngắn:** Slug chứa tiêu đề, nên loại được job rõ ràng không phải IT trước khi gọi mạng.

**Sâu:** 44% URL bị loại sớm (333/760) → tiết kiệm gần một nửa request. Chỉ dùng **negative keyword** (kinh doanh, tư vấn, kế toán…) để tránh bỏ sót job IT có tiêu đề lạ.

---

### Q9. Làm sao biết bộ lọc chính xác?

**Ngắn:** Đo precision trên dữ liệu thật, và lưu lý do loại để audit.

**Sâu:** v1 giữ 21 job nhưng ~10 là QC nhà máy/nhập liệu kho (precision ~50%). v2 bỏ các từ quá rộng (`qa`, `qc`, `analyst`, `du lieu`), thêm negative cho ngành gần giống → giữ 11/11 đúng. Mọi tiêu đề bị loại lưu ở `_rejects/` kèm lý do, để lần sau chỉnh có bằng chứng.

---

## Phần 2 — Lưu trữ & loader (Ngày 4)

### Q10. Vì sao dùng upsert thay vì insert?

**Ngắn:** Job tồn tại nhiều ngày; mỗi job chỉ nên có 1 dòng.

**Sâu:** Insert thường sẽ nhân bản theo số ngày crawl. Upsert theo `source_id` giữ 1 dòng/job, cập nhật payload mới nhất, và giữ `first_seen_at` không đổi.

---

### Q11. `first_seen_at` và `last_seen_at` để làm gì?

**Ngắn:** `first_seen_at` = job mới; `last_seen_at` = job còn sống.

**Sâu:** `first_seen_at` chỉ set khi insert → đếm "job mới trong 7 ngày". `last_seen_at` cập nhật mỗi lần load → job không thấy quá 7 ngày coi như hết hạn. Đây là SCD-lite: giữ lịch sử tồn tại, không giữ mọi thay đổi nội dung.

---

### Q12. `RETURNING (xmax = 0)` nghĩa là gì?

**Ngắn:** Trong Postgres, dòng vừa insert có `xmax = 0`; dòng bị update thì khác 0.

**Sâu:** Nhờ đó **một câu lệnh** vừa upsert vừa cho biết insert hay update, không cần SELECT trước (tránh race condition). Dùng để in `inserted=11 updated=0`.

---

### Q13. Nếu job bị sửa nội dung (đổi lương) thì sao?

**Ngắn:** Hiện tại payload bị ghi đè, `first_seen_at` giữ nguyên.

**Sâu:** Đủ cho phân tích xu hướng. Nếu cần audit lịch sử thay đổi thì phải thêm bảng history (SCD Type 2), đánh đổi bằng dung lượng — chưa cần ở giai đoạn này.

---

## Phần 3 — dbt & modeling (Ngày 5)

### Q14. Vì sao `is_active` không đặt trong bảng `raw`?

**Ngắn:** Vì nó phụ thuộc `current_date`, không phải sự thật thu được từ nguồn.

**Sâu:** Raw phải bất biến và tái lập được. Nếu lưu `is_active`, mỗi ngày phải UPDATE raw, và nếu pipeline không chạy thì giá trị sai mà không ai biết. Raw giữ `valid_through` (sự thật), staging suy ra `is_active`.

---

### Q15. Vì sao staging là `view` chứ không phải `table`?

**Ngắn:** Vì staging chỉ rename/cast trên dữ liệu nhỏ; view luôn mới và không tốn lưu trữ.

**Sâu:** `table` nhân đôi dữ liệu và có thể stale nếu chưa chạy `dbt run`. Với 61 dòng, chi phí tính lại bằng 0. Chỉ đổi sang `table`/`incremental` khi dữ liệu lớn, join nặng, hoặc BI quét liên tục.

---

### Q16. `coalesce(payload -> 'skills', '[]'::jsonb)` để làm gì?

**Ngắn:** Chuẩn hoá "không có skills" thành mảng rỗng thay vì NULL.

**Sâu:** `jsonb_array_elements_text(NULL)` trả 0 dòng (không crash), nhưng `jsonb_array_length(NULL)` sẽ **error**. `coalesce` giúp semantics rõ ràng và an toàn cho mọi hàm JSONB dùng sau này.

**Số liệu thật:** 0 job thiếu key `skills`, nhưng **9 job có mảng rỗng** → chúng không sinh dòng nào trong `stg_job_skills`, đó là hành vi đúng.

---

### Q17. Test nào quan trọng nhất trong dbt?

**Ngắn:** `unique` + `not_null` trên khoá grain.

**Sâu:** Grain sai làm mọi số liệu phía sau sai. Tiếp theo là `relationships` giữa bảng con và bảng cha (ví dụ skills → postings) vì `unnest` dễ sinh bản ghi mồ côi.

---

## Phần 3.5 — Vận hành (Ngày 5 tối)

### Q18. Vì sao không chạy crawler 24/7 mà chỉ chạy theo lịch?

**Ngắn:** Dữ liệu chỉ thay đổi vài giờ một lần; chạy liên tục tốn băng thông gấp 24 lần và dễ bị chặn.

**Sâu:** 40 trang/ngày ≈ 300 MB băng thông → chạy 24/7 sẽ thành ~7 GB/ngày, gấp 24 lần mà không thêm dữ liệu. Ngoài ra mỗi request là tài nguyên của nguồn, chạy dồn dập là thiếu tôn trọng và dễ bị rate-limit/ban.

**Cách nói khi phỏng vấn:** *"Em chạy theo lịch 1 lần/ngày với rate limit 1 req/s, có resume và freshness check."*

### Q19. Chạy pipeline tốn tài nguyên gì?

| Tài nguyên | Đo thật (40 trang/ngày) |
|---|---|
| Dữ liệu ghi | ~3 MB/ngày (JSONL 191KB + HTML gz 2,7MB + reject 135KB) |
| Băng thông | ~300 MB/ngày (351 trang × ~0,9 MB) |
| CPU | ~3% trong 10 phút, chủ yếu chờ mạng |
| RAM | ~150–200 MB |

**Sâu:** nút thắt là **băng thông tải HTML**, không phải CPU. Muốn giảm: pre-filter theo slug (đã làm, bỏ 44% request) và chỉ lưu HTML của job IT (đã làm).

## Phần 4 — Tự kiểm tra nhanh (flashcard)

| Câu hỏi | Đáp án một dòng |
|---|---|
| Sitemap hay listing? | Sitemap — listing render bằng JS |
| ID job lấy từ đâu? | Đuôi số URL, không phải `identifier` |
| Chống trùng ở storage? | Partition theo `dt` + dedupe `source_id` |
| Chống trùng ở DB? | `ON CONFLICT (source_id) DO UPDATE` |
| Biết job mới? | `first_seen_at` |
| Biết job còn sống? | `last_seen_at` + `valid_through` |
| Staging materialization? | `view` |
| Lý do lưu raw HTML? | Re-parse không cần crawl lại |
| Đếm insert/update 1 câu? | `RETURNING (xmax = 0)` |
| 9 job mảng skill rỗng nghĩa là? | Không có skill — đúng, không phải bug |

---

## Phần 5 — Từ điển thuật ngữ

| Thuật ngữ | Nghĩa trong dự án |
|---|---|
| **Raw zone** | Nơi lưu dữ liệu gốc, bất biến (MinIO + bảng `raw.*`) |
| **Staging** | Lớp làm sạch nhẹ: rename, cast, tách bảng |
| **Grain** | Ý nghĩa "1 dòng đại diện cho cái gì" (vd 1 job, hoặc 1 job × 1 skill) |
| **Idempotent** | Chạy lại bao nhiêu lần cũng ra cùng kết quả |
| **Upsert** | Insert nếu chưa có, update nếu đã có |
| **SCD** | Slowly Changing Dimension — cách xử lý thuộc tính thay đổi theo thời gian |
| **Surrogate key** | Khoá thay thế (hash) dùng trong dim/fact |
| **Freshness** | Kiểm tra dữ liệu có mới không (dbt source) |
| **Fail-soft** | Lỗi một phần không làm chết cả pipeline |

---

## Nhật ký cập nhật

- **Ngày 5**: tạo file, gom Q&A Ngày 2–5.
- **Ngày 5 (tối)**: chạy end-to-end đầu tiên — 77 job trong DB, freshness PASS, 14/14 dbt test.
- **Ngày 5 (khuya)**: cài launchd chạy 7h sáng mỗi ngày (miễn phí), test script 5 trang thành công.
- **Ngày 6+**: bổ sung dims/facts, Airflow, data quality.
