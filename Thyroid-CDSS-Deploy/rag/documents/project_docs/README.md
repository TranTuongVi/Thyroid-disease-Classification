# Module Rule-Based C5.0 (`rule_based/`)

Module phân loại suy giáp dựa trên **9 quy tắc C5.0 kinh điển** trích xuất nguyên trạng từ *See5 / C5.0: An Informal Tutorial* (Ross Quinlan), phục vụ làm bộ phân loại tham chiếu độc lập cho hệ thống **Thyroid-CDSS**.

## 1. Thành phần chính

- [`c5_original_rules.json`](c5_original_rules.json): Đặc tả nguyên bản 9 quy tắc C5.0, độ tin cậy (`confidence`), `support/errors`, `lift`, và `default_class: "negative"`.
- [`feature_mapping.json`](feature_mapping.json): Cấu hình ánh xạ tên cột Allhypo (`snake_case` $\leftrightarrow$ tên chuẩn C5.0), chuẩn hóa boolean (`t`/`f`), ký tự thiếu (`?`), và ánh xạ nhãn 3 lớp (`primary`, `compensated`, `negative`, và `secondary hypothyroid` $\rightarrow$ `out_of_scope`).
- [`data_adapter.py`](data_adapter.py): Lớp `DataAdapter` chuẩn hóa bản ghi từ file Allhypo (`.data`/`.test`), `dict`, hoặc `pandas.DataFrame` sang `AdaptedRecord` mà không làm biến đổi dữ liệu gốc. Hỗ trợ:
  - `fti_mode="calculated"` (mặc định theo `DEC-004`): tính `FTI = TT4 / T4U` khi có đủ `TT4` và `T4U > 0`, tự động fallback sang `FTI` ghi sẵn khi thiếu `TT4`/`T4U` (`fallback_to_recorded_fti=True`).
  - `fti_mode="recorded"`: sử dụng trực tiếp giá trị `FTI` ghi sẵn.
- [`rule_engine.py`](rule_engine.py): Lớp `RuleEngine` thực thi suy luận bất biến trạng thái:
  - Đánh giá độc lập 9 quy tắc (unordered ruleset).
  - Bỏ phiếu có trọng số `confidence` (`weighted_by_confidence`).
  - Phá hòa phiếu 3 bậc tất định: `(class_scores[c], max_rule_confidence[c], CLASS_PRIORITY[c])` với `CLASS_PRIORITY = {"negative": 3, "compensated": 2, "primary": 1}`.
  - Dự đoán mặc định `negative` (`is_default=True`, `evidence_status="DEFAULT_FALLBACK"`) khi 0 quy tắc kích hoạt.
  - Gắn cờ cảnh báo lâm sàng phụ trợ `clinical_alert="SUSPECT_SECONDARY_HYPOTHYROID"` khi `TSH <= 6.0` và (`TT4 <= 61.0` hoặc `FTI <= 65.0`) theo `DEC-004` Quyết định 4 (không làm thay đổi nhãn dự đoán của 9 quy tắc).
- [`evaluate_rules.py`](evaluate_rules.py): Script đánh giá bộ quy tắc trên cả tập `data/allhypo.test` (972 ca) và tập holdout sạch (864 ca, loại trừ 108 ca trong `rule_based/audit/processed/exclusion_candidates.csv`).

## 2. Hướng dẫn sử dụng nhanh

```python
from pathlib import Path
from rule_based.data_adapter import DataAdapter
from rule_based.rule_engine import RuleEngine

adapter = DataAdapter(fti_mode="calculated", fallback_to_recorded_fti=True)
engine = RuleEngine()

records = adapter.load_allhypo_file(Path("data/allhypo.test"))
predictions = engine.predict_batch(records)

print(predictions[0].predicted_class, predictions[0].triggered_rule_ids, predictions[0].clinical_alert)
```

Chạy đánh giá chuẩn trên `allhypo.test` (972) và clean holdout (864):

```bash
python -m rule_based.evaluate_rules
```

## 3. Lưu ý an toàn nghiên cứu

- Không tự ý thay đổi ngưỡng, toán tử hoặc độ tin cậy của 9 quy tắc gốc.
- Dự đoán mặc định (`is_default=True`) không phải là bằng chứng xác nhận lâm sàng.
- Hệ thống phục vụ mục đích nghiên cứu và học tập, chưa được xác nhận để sử dụng lâm sàng.
