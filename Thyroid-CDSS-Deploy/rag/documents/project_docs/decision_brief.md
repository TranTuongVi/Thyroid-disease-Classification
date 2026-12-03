# BẢN TÓM TẮT QUYẾT ĐỊNH NGHIÊN CỨU (DECISION BRIEF)
**Mã quyết định:** `DEC-004`  
**Dự án:** Thyroid-CDSS | **Module:** `rule_based`  
**Đơn vị thực hiện:** Multi-Agent Swarm (Orchestrator, Data Auditor, Rule Engineer, Test Engineer, Scientific Verifier)  
**Thời điểm lập:** 2026-11-25  
**Trạng thái:** CHỜ NGƯỜI NGHIÊN CỨU PHÊ DUYỆT (PENDING HUMAN APPROVAL)

---

## 1. Tóm tắt Hiện trạng & Bối cảnh

Hệ thống Multi-Agent Swarm đã hoàn thành toàn diện Giai đoạn 1 (Kiểm định dữ liệu, kiểm chứng đặc tả quy tắc và rà soát kiểm thử) nhằm đánh giá khả năng tái sử dụng nguyên trạng 9 quy tắc C5.0 trên bộ dữ liệu Allhypo. 

Mọi quy trình phản biện, đối soát nguồn gốc, tính toán lại số liệu và thiết kế kiến trúc đã được hoàn tất trên Shared Message Board mà **không vi phạm nguyên tắc Human-in-the-Loop** (mã nguồn sản xuất Giai đoạn 2 vẫn được khóa hoàn toàn).

---

## 2. Kết quả Ma trận Kiểm chứng (Verification Matrix)

Chi tiết tại [`verification_matrix.csv`](file:///d:/2026.1/Học%20máy%20trong%20y%20tế/Thyroid-CDSS/rule_based/orchestration/verification_matrix.csv) gồm 14 tiêu chí: **9 PASS**, **4 FAIL**, **1 INCONCLUSIVE**.

| Mã tiêu chí | Tên tiêu chí | Trạng thái | Căn cứ thực nghiệm chính |
|:---:|:---|:---:|:---|
| `V-01` | Mã SHA-256 dữ liệu nguồn | **FAIL** | `source_manifest.csv` còn ghi `calc_on_audit` cho 3 tệp Allhypo; đã đo thực tế nhưng cần duyệt cập nhật. |
| `V-02` | Số lượng & nhãn Allhypo | **PASS** | 2.800 train (64 primary, 154 comp, 2.580 neg, 2 sec) / 972 test (31 primary, 40 comp, 901 neg). |
| `V-03` | Cảnh báo UCI & tệp tham chiếu | **PASS** | `hypothyroid.data` (3.163 ca) bị nghi ngờ chất lượng; 36 ca bất đồng nhãn với train, chỉ dùng tham chiếu lịch sử. |
| `V-04` | Ánh xạ thuộc tính & đơn vị | **PASS** | 6 thuộc tính luật + `T4U` đầy đủ; cờ `*_measured` nhất quán 100%; cô lập an toàn 2 ca `secondary`. |
| `V-05` | Sai lệch FTI ($TT4/T4U$ vs ghi sẵn) | **PASS** | MAE = 0.4375, 93.20% $\le 1.0$; chỉ 3 ca đổi bên ngưỡng $65.0$ (đều là `compensated`); 4 ca thiếu $TT4/T4U$. |
| `V-06` | Rò rỉ dữ liệu & Tập sạch 864 | **PASS** | 11 fingerprint trùng train-test (10 ca khuyết toàn bộ 5 xét nghiệm); 108 ca loại trừ; 864 ca sạch tuyệt đối. |
| `V-07` | Tính chính xác báo cáo Agent 01 | **FAIL** | Nhầm nhãn Precision/Recall `primary`; lệch trung vị/tỷ lệ đo; số liệu tập 864 ghi $99.65\%$ (thực tế $99.77\%$). |
| `V-08` | Đặc tả 9 quy tắc & Laplace | **PASS** | Khớp 100% điều kiện, toán tử, 7 ngưỡng, 2 biến phân loại, support/errors và Laplace $(n-m+1)/(n+2)$. |
| `V-09` | Tái lập số liệu Rule Base | **PASS** | Tái lập 100% `ruleset_metrics.csv` (Test calculated FTI: Acc 99.69%, BalAcc 99.09%, Macro F1 98.71%). |
| `V-10` | Tương đương See5 nhị phân | **INCONCLUSIVE** | Chưa có phần mềm See5 cài cục bộ để so sánh từng dòng; tập tutorial (2.772 ca) không đồng nhất Allhypo (2.800 ca). |
| `V-11` | Thiết kế kiến trúc Giai đoạn 2 | **PASS** | [`rule_design_spec.md`](file:///d:/2026.1/Học%20máy%20trong%20y%20tế/Thyroid-CDSS/rule_based/orchestration/rule_design_spec.md) đáp ứng zero hardcoded path, FTI fallback, và khóa phá hòa 3 bậc tất định. |
| `V-12` | Logic script audit cũ | **FAIL** | `evaluate_c5_rules.py` thiếu tie-breaking và FTI fallback (kết quả Allhypo không đổi nhưng cần sửa ở RuleEngine). |
| `V-13` | Bao phủ bộ test kiểm định cũ | **FAIL** | `audit/tests/` 12/12 PASS nhưng mới phủ 3/9 quy tắc và 2/7 biên; cần thay bằng bộ test Giai đoạn 2. |
| `V-14` | Kế hoạch test Giai đoạn 2 | **PASS** | [`test_audit_findings.md`](file:///d:/2026.1/Học%20máy%20trong%20y%20tế/Thyroid-CDSS/rule_based/audit/tests/test_audit_findings.md) phủ 4 nhóm test (adapter, biên, suy luận, parity) cho cả 9 quy tắc và 7 biên. |

*Ghi chú:* Cả 4 tiêu chí FAIL đều liên quan đến các lỗi số liệu/thiếu sót trong tạo tác cũ của Agent 01 đã được Multi-Agent Swarm phát hiện, bóc tách và lập phương án khắc phục triệt để.

---

## 3. Các Lỗi Đã Tự Phát hiện và Sửa chữa Nội bộ Swarm

1. **Hiệu đính số liệu thống kê & hiệu năng:** Data Auditor đã phát hiện Agent 01 nhầm lẫn giữa Precision và Recall của lớp `primary` (ghi nhận Recall tăng từ $93.94\%$ lên $100\%$, trong khi thực tế Recall luôn là $100\%$ và chỉ có Precision tăng từ $93.94\%$ lên $100\%$). Đồng thời tính toán lại và khẳng định hiệu năng tập Holdout 864 ca sạch thực tế đạt **$99.77\%$ Accuracy, $98.81\%$ Macro F1** (thay vì $99.65\%$ và $98.54\%$ như báo cáo cũ). Bảng hiệu đính đầy đủ được lưu tại [`data_audit_verification.md`](file:///d:/2026.1/Học%20máy%20trong%20y%20tế/Thyroid-CDSS/rule_based/audit/reports/data_audit_verification.md).
2. **Khắc phục khoảng trống phá hòa (Tie-Breaking) bậc 3:** Scientific Verifier phát hiện đặc tả ban đầu của Rule Engineer có nguy cơ bất định khi hai lớp cùng đạt tổng điểm vote và cùng max confidence. Rule Engineer đã bổ sung cơ chế phá hòa bậc 3 tất định tuyệt đối: ưu tiên `default_class` (`negative`), tiếp theo theo thứ tự lớp cố định `negative` $\rightarrow$ `compensated` $\rightarrow$ `primary`.
3. **Bổ sung xử lý biên và ngoại lai:** Test Engineer đã cập nhật kế hoạch kiểm thử cho 4 ca thiếu $TT4/T4U$ nhưng có $FTI$ ghi sẵn (`patient_id`: 2289, 3304, 705, 3167) và ca ngoại lai $age = 455.0$ (`patient_id`: 861) nhằm đảm bảo hệ thống không bị crash.

---

## 4. Các Rủi ro Khoa học Còn Tồn tại

1. **Điểm mù đối với Suy giáp thứ phát (`secondary hypothyroid`):** Cả 2 ca `secondary` trong Allhypo đều có $TSH \le 6.0$ nên bị Rule 5 phân loại nhầm thành `negative` (bình giáp). Dù lớp này nằm ngoài phạm vi phân loại 3 lớp, việc bỏ sót có thể gây rủi ro an toàn nếu không có cơ chế cảnh báo lâm sàng riêng biệt.
2. **Rò rỉ dữ liệu tiềm ẩn giữa Train và Test:** Có 11 fingerprint trùng giữa Train và Test (ảnh hưởng 13 ca test), tuy nhiên 10/11 fingerprint là các ca khuyết toàn bộ xét nghiệm sinh hóa. Tập sạch 864 ca đã được cô lập để đánh giá độc lập nghiêm ngặt.
3. **Giới hạn kiểm chứng với phần mềm See5 nguyên bản:** Do chưa cài đặt binary C5.0 Unix/Windows gốc cục bộ, sự tương đương chỉ được chứng minh ở cấp độ giải thuật toán học (Laplace confidence, weighted voting) chứ chưa thể đối soát từng dòng byte với tệp thực thi độc quyền.

---

## 5. Danh mục 5 Quyết định Đề xuất Người Nghiên cứu Phê duyệt (`DEC-004`)

- [ ] **Quyết định 1 (Chế độ FTI):** Phê duyệt sử dụng chế độ mặc định `calculated_FTI` ($FTI := TT4 / T4U$) kèm cơ chế tự động fallback về $FTI$ ghi sẵn khi thiếu $TT4$ hoặc $T4U \le 0$ (cho 4 bản ghi thực tế).
- [ ] **Quyết định 2 (Cập nhật Hash & Báo cáo cũ):** Phê duyệt cập nhật 3 mã SHA-256 thực tế của `allhypo.data`, `allhypo.test`, `allhypo.names` vào `source_manifest.csv` và đính kèm bảng hiệu đính số liệu vào `compatibility_report.md` và `independent_validation_report.md`.
- [ ] **Quyết định 3 (Chính sách Đánh giá Holdout):** Chấp thuận đánh giá Rule Base song song trên hai tập: Toàn bộ tập Allhypo Test (972 ca) và Tập kiểm thử độc lập nghiêm ngặt (864 ca sạch sau khi loại trừ 108 ca rò rỉ).
- [ ] **Quyết định 4 (Cảnh báo Lâm sàng Ngoài quy tắc):** Đồng ý bổ sung cờ cảnh báo lâm sàng `clinical_alert: "SUSPECT_SECONDARY_HYPOTHYROID"` trong `RuleEngine` khi phát hiện ca bệnh có $TSH \le 6.0$ nhưng $TT4 \le 61.0$ hoặc $FTI \le 65.0$.
- [ ] **Quyết định 5 (Mở khóa Triển khai Giai đoạn 2):** Phê duyệt kết quả kiểm định Giai đoạn 1 và cho phép chuyển sang Giai đoạn 2: xây dựng `rule_based/c5_original_rules.json`, `rule_based/feature_mapping.json`, `rule_based/data_adapter.py`, `rule_based/rule_engine.py`, và bộ test toàn diện trong `rule_based/tests/`.
