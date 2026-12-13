# 🥗 NutriLens AI

**Ăn gì, còn thiếu gì, trong tủ nấu được gì: xem một chỗ.**

Đồ án 2, môn Nhập môn Công nghệ thông tin (CSC00004), HCMUS.

> Calo và mức tham khảo chỉ là ước tính, không thay lời khuyên của bác sĩ hay chuyên gia dinh dưỡng.

## Ứng dụng làm gì

Người mới vào được hỏi vài câu để tạo **hồ sơ** (tuổi, giới tính, chiều cao, cân nặng, vận động, số bữa, chế độ ăn, mục tiêu cân nặng, dị ứng, bệnh lý). Có nút bỏ qua để dùng thử.

| Tab | Làm được gì | Cần khóa API? |
|---|---|---|
| 🏠 Hôm nay | Ghi món, khẩu phần, giờ ăn; so với mức tham khảo; nước uống; Daily và Weekly Streak | Không |
| 📷 Chụp món ăn | Calo, cảnh báo dị ứng, kéo chỉnh gram; ghi vào nhật ký; trừ nguyên liệu trong tủ lạnh | Có |
| 🧊 Tủ lạnh của tôi | Lưu đồ đang có và hạn dùng (chụp ảnh hoặc nhập tay); gợi ý món, ưu tiên đồ sắp hết hạn; nút "Đã nấu" trừ nguyên liệu | Chỉ khi chụp ảnh hoặc hỏi AI |
| ⚖️ So sánh | Calo, đạm, đường, natri, muối, nguyên liệu của 2 hay nhiều thứ; đọc nhãn sản phẩm bằng ảnh | Chỉ khi đọc nhãn |
| 📊 Báo cáo | Ngày, tuần, tháng; biểu đồ, thói quen, nhận xét theo quy tắc và nhận xét bằng AI | Chỉ phần AI |
| 💬 Trợ lý AI | Hỏi đáp dinh dưỡng; chỉ xem hồ sơ khi người dùng bật công tắc | Có |
| 👤 Hồ sơ | Mức calo, đạm, tinh bột, béo, xơ, nước; gợi ý kiểu huấn luyện viên; sao lưu, xóa dữ liệu | Chỉ phần AI |

Nút **Xem ví dụ** ở tab chụp món và tủ lạnh cho xem kết quả mẫu mà không cần khóa API.

Dưới mỗi kết quả AI thật có mục **🧾 Chi tiết kiểm thử**: model đã trả lời, phiên bản prompt, JSON thô và nút tải JSON. Sửa prompt trong `ai_client.py` thì đổi `PROMPT_VERSION` trong `config.py`.

### 🎓 Góc sinh viên tiết kiệm

Hiện ngay khi chọn nguyên liệu, **không cần khóa API** và không tốn lượt AI.

- Code Python so đồ bạn đang có với sổ món trong `data/student_recipes.json` (29 món rẻ, dễ nấu).
- **Nấu được ngay:** không cần mua gì. **Mua thêm một chút:** ghi rõ mua gì, bao nhiêu gram.
- **Chỉ mua thêm 1 thứ thì nên mua gì:** món hàng mở ra được nhiều món nhất.
- Tùy chọn: chịu mua thêm mấy thứ (0, 1, 2) và đã có gia vị cơ bản chưa.
- Nguyên liệu `"optional": true` (hành lá, tỏi…) không bắt buộc mua.
- App **không ước tính giá tiền**, vì chưa có bảng giá đáng tin.

⚠️ Sổ món được soạn với sự hỗ trợ của AI. Nhóm nên nấu thử, sửa lại cho đúng khẩu vị và ghi rõ trong báo cáo.

### Mức tham khảo được tính thế nào

Toàn bộ là công thức trong `targets.py`, không dùng AI.

- Năng lượng nghỉ theo Mifflin-St Jeor, nhân hệ số vận động 1,2–1,9.
- Giảm cân: ăn ít hơn tối đa 750 kcal/ngày, không dưới 1200 (nữ) hoặc 1500 (nam). Tăng cơ: dư 10%.
- Đạm 1,0–2,0 g mỗi kg cân nặng; béo 25% năng lượng (35% nếu bớt tinh bột); còn lại là tinh bột.
- Xơ ít nhất 25 g; đường tự do dưới 10% năng lượng; natri dưới 2000 mg; nước uống 1,6 L (nữ) hoặc 2 L (nam).
- **An toàn:** dưới 18 tuổi, mang thai, tiểu đường, bệnh thận, tim mạch, từng rối loạn ăn uống, hoặc BMI thấp thì app không đặt mức ăn kiêng.

Một số mức cụ thể trong khoảng khuyến cáo là nhóm tự chọn, có ghi chú trong code.

### Dữ liệu người dùng lưu ở đâu

- Không có đăng nhập. Mỗi người có một mã ngẫu nhiên trên địa chỉ trang (`?ho_so=...`); bookmark trang là lần sau mở lại được.
- Dữ liệu nằm trong `user_data/<mã>.json` trên máy chạy app. Thư mục này nằm trong `.gitignore`, **không đưa lên GitHub**.
- Ai có mã thì xem được dữ liệu. Đủ cho đồ án, chưa đủ cho sản phẩm thật.
- Trên Streamlit Community Cloud, file có thể mất khi app khởi động lại. Dùng nút **Tải bản sao lưu** ở tab Hồ sơ.

### Chia việc giữa AI và code Python

- **Gemini (AI)** nhận diện món và đồ trong ảnh, ước tính gram và hạn dùng, đọc nhãn, đề xuất món, trò chuyện và viết nhận xét.
- **Code Python** tự tính dinh dưỡng từ `data/nutrition.csv`, mức tham khảo, chuỗi ngày, lọc điều kiện và trừ tủ lạnh. Số liệu của món không do AI đoán.

## 1. Cài đặt (MacBook, Terminal)

Cần Python 3.9 trở lên (Mac có sẵn `python3`). Mở Terminal, vào thư mục `nutrilens-ai` rồi chạy lần lượt:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

## 2. Thêm khóa Gemini API

1. Vào <https://aistudio.google.com/apikey>, đăng nhập và tạo khóa (có gói miễn phí).
2. Sao chép file mẫu:

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

3. Mở `.streamlit/secrets.toml`, dán khóa vào giữa hai dấu ngoặc kép:

```toml
GEMINI_API_KEY = "khóa-của-bạn"
```

⚠️ Không ghi khóa vào code, không gửi khóa vào nhóm chat. File `secrets.toml` đã nằm trong `.gitignore`.

Lưu ý: với gói miễn phí, Google có thể dùng ảnh và nội dung gửi lên để cải thiện sản phẩm của họ. Vì vậy không chụp mặt người hoặc giấy tờ.

## 3. Chạy

```bash
streamlit run app.py
```

Trình duyệt mở <http://localhost:8501>. Dừng app bằng `Ctrl + C`.

Lần sau mở Terminal mới, nhớ chạy `source .venv/bin/activate` trước.

## 4. Chạy test

```bash
python -m unittest discover -s tests
```

Test dùng "AI giả", nên không cần mạng, không tốn lượt gọi. Các ca phải thử tay (ảnh, nguyên liệu) nằm ở `tests/manual_test_cases.md`.

## 5. Đưa lên Streamlit Community Cloud

1. Tạo repo trên GitHub và đẩy toàn bộ thư mục `nutrilens-ai` lên. Kiểm tra **không** có file `.streamlit/secrets.toml` và thư mục `.venv`.
2. Vào <https://share.streamlit.io>, đăng nhập bằng GitHub, chọn **Create app**.
3. Chọn repo, nhánh, và file chính là `app.py`.
4. Mở **Advanced settings**: chọn Python 3.12, rồi dán vào ô **Secrets**:

```toml
GEMINI_API_KEY = "khóa-của-bạn"
```

5. Bấm **Deploy**. Khi có link, điền link repo vào `GITHUB_URL` trong `config.py`, và ghi vào file `GitHub_URL.txt` để nộp bài.

## Cấu trúc thư mục

| File | Việc làm |
|---|---|
| `app.py` | Khung giao diện, tab chụp món và tủ lạnh |
| `views/` | Các màn hình: hồ sơ, hôm nay, tủ lạnh đã lưu, so sánh, báo cáo, trợ lý |
| `targets.py` | Mức tham khảo và lời khuyên theo hồ sơ |
| `tracker.py` | Nhật ký, chênh lệch, streak, báo cáo |
| `inventory.py` | Tủ lạnh: hạn dùng, trừ nguyên liệu |
| `storage.py`, `session.py` | Lưu và đọc dữ liệu người dùng |
| `ai_client.py` | Thu nhỏ ảnh, gọi Gemini, thử lại, chuyển model dự phòng |
| `schemas.py` | Cấu trúc JSON AI phải trả về |
| `nutrition.py` | Đọc bảng dinh dưỡng, tính calo và các chất |
| `rules.py` | Lọc dị ứng, calo, thời gian; kiểm tra nguyên liệu đang có |
| `config.py` | Tên model, đường dẫn, link GitHub, thành viên |
| `data/` | Bảng dinh dưỡng, dữ liệu ví dụ, sổ món sinh viên |
| `tests/` | Test tự động và bảng ca kiểm thử tay |
| `IMAGE_CREDITS.md` | Tác giả, giấy phép của ảnh kiểm thử |

## Cách tính calo

$$E = \frac{1}{n}\sum_i \frac{m_i \cdot e_i}{100}$$

- `E`: kcal mỗi người, `n`: số người ăn
- `mᵢ`: khối lượng nguyên liệu i (gram)
- `eᵢ`: kcal trong 100 g nguyên liệu i, lấy từ `data/nutrition.csv`

## Bảng dinh dưỡng

Bảng có 201 dòng:

- **184 dòng** lấy từ [USDA FoodData Central](https://fdc.nal.usda.gov/), bộ SR Legacy, tra ngày 05/12/2026. Mỗi dòng ghi FDC ID và tên gốc để kiểm tra lại.
- Dòng ghi **(món tương đương)** dùng số của một thực phẩm gần giống (ví dụ bún, bánh phở dùng "Rice noodles, cooked"). Nên thay bằng số trong Bảng thành phần thực phẩm Việt Nam nếu có.
- **17 dòng để trống kcal**, ghi `CẦN ĐIỀN`: xôi, miến chín, bánh tráng, trứng vịt lộn, lạp xưởng, chả lụa, tôm khô, chả cá, rau ngót, rau răm, tía tô, thanh long, mắm tôm, mắm ruốc, hạt nêm, bột ngọt, sa tế.

### Cách nhóm điền số còn thiếu

1. Tra trong **Bảng thành phần thực phẩm Việt Nam 2007** (sách in, Viện Dinh dưỡng).
2. Điền số kcal vào cột `kcal_per_100g`.
3. Sửa cột `source`, ví dụ: `Bảng thành phần thực phẩm Việt Nam 2007, trang …`.
4. Chạy lại test và tải lại trang.

File CSV có các cột: `name`, `aliases` (tên gọi khác, cách nhau bằng `;`), `kcal_per_100g`, `protein_g`, `fat_g`, `carb_g`, `fiber_g`, `sugar_g`, `sodium_mg` (đều tính trên 100 g), `source`. Mỗi tên chỉ được xuất hiện ở một dòng.

Các cột đạm, béo, tinh bột, xơ, đường, natri lấy từ cùng FDC ID, qua API của FoodData Central ngày 12/12/2026. USDA không có số xơ cho 7 dòng và không có số đường cho 24 dòng; các ô đó để trống, app không đoán.

## Giới hạn

- Gram do AI ước tính từ ảnh nên có thể sai nhiều. Người dùng nên chỉnh bằng thanh kéo.
- Nguyên liệu không có số liệu không được tính, app sẽ báo rõ.
- Lọc dị ứng và ăn chay dựa trên tên nguyên liệu, nên vẫn phải tự kiểm tra thành phần.
- Không có đăng nhập, không có app di động riêng, và không huấn luyện model.
- Đường trong bảng là đường tổng, còn giới hạn của WHO tính cho đường thêm vào.
- Gram và hạn dùng từ ảnh là AI ước tính; phải kiểm tra lại trước khi lưu.

## Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| "Chưa có khóa Gemini API" | Làm mục 2, rồi tải lại trang |
| "Khóa API không dùng được" | Kiểm tra khóa đã dán đủ, đúng |
| "Đã hết lượt gọi miễn phí" | Đợi 1 phút; nếu vẫn bị thì đợi sang ngày; dùng **Xem ví dụ** khi demo |
| `command not found: streamlit` | Chạy `source .venv/bin/activate` |
| Cảnh báo `NotOpenSSLWarning` / Python 3.9 trong Terminal | Không ảnh hưởng. Muốn hết thì cài Python 3.12 |
| Cổng 8501 đang bận | `streamlit run app.py --server.port 8502` |

## Nhóm

Phạm Trần Thanh Ngọc (nhóm trưởng) · Trần Thị Thương (sản phẩm, slide) · Phạm Mỹ Vy (AI, prompt) · Hà Ngân Châu (dữ liệu, đánh giá) · Nguyễn Thị Minh Thư (giao diện, triển khai)

## Nguồn

- U.S. Department of Agriculture, FoodData Central, <https://fdc.nal.usda.gov/>
- Viện Dinh dưỡng, *Bảng thành phần thực phẩm Việt Nam*, Nhà xuất bản Y học, 2007
- Google Gemini API, <https://aistudio.google.com/docs/>
- Mifflin MD, St Jeor ST và cộng sự (1990), *A new predictive equation for resting energy expenditure in healthy individuals*, Am J Clin Nutr
- WHO, *Healthy diet*, <https://www.who.int/news-room/fact-sheets/detail/healthy-diet>
- Jäger R. và cộng sự (2017), *ISSN position stand: protein and exercise*, <https://doi.org/10.1186/s12970-017-0177-8>
- Institute of Medicine, *Dietary Reference Intakes for Energy, Carbohydrate, Fiber, Fat, ...*, <https://www.nationalacademies.org/news/2002/09/report-offers-new-eating-and-physical-activity-targets-to-reduce-chronic-disease-risk>
- EFSA (2010), *Dietary reference values for water*, <https://www.efsa.europa.eu/en/topics/topic/dietary-reference-values>
- AHA/ACC/TOS (2013), *Guideline for the management of overweight and obesity in adults*, <https://pmc.ncbi.nlm.nih.gov/articles/PMC5819889/>
- Harvard Health, *Calorie counting made easy*, <https://www.health.harvard.edu/staying-healthy/calorie-counting-made-easy>
- Iraki J. và cộng sự (2019), *Nutrition recommendations for bodybuilders in the off-season*, <https://pmc.ncbi.nlm.nih.gov/articles/PMC6680710>
