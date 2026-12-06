# 🥗 NutriLens AI

**Chụp món ăn để biết calo. Nhập tủ lạnh để biết nấu gì.**

Đồ án 2, môn Nhập môn Công nghệ thông tin (CSC00004), HCMUS.

> Calo chỉ là ước tính, không thay lời khuyên của chuyên gia dinh dưỡng.

## Ứng dụng làm gì

| Tab | Người dùng đưa vào | Kết quả |
|---|---|---|
| 📷 Chụp món ăn | Ảnh món ăn | Calo cả đĩa, calo mỗi người, cảnh báo dị ứng và ảnh mờ, thanh kéo chỉnh gram |
| 🧊 Tủ lạnh của tôi | Nguyên liệu đang có (có thể kèm số lượng) | 3 món AI gợi ý đạt điều kiện calo, thời gian nấu, dị ứng, ăn chay; nêu giả định của AI |
| 🎓 Góc sinh viên tiết kiệm (trong tab Tủ lạnh) | Nguyên liệu đang có | Món nấu được ngay, món chỉ cần mua thêm 1–2 thứ, nên mua gì |

Nút **Xem ví dụ** ở mỗi tab cho xem kết quả mẫu mà không cần khóa API.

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

### Chia việc giữa AI và code Python

- **Gemini (AI)** chỉ nhận diện món, nguyên liệu, khoảng gram và đề xuất 5 món. Kết quả là JSON đúng cấu trúc trong `schemas.py`.
- **Code Python** tự tính calo từ `data/nutrition.csv` và tự lọc điều kiện. AI không được đoán calo.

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
| `app.py` | Giao diện Streamlit |
| `config.py` | Tên model, đường dẫn, link GitHub, thành viên |
| `ai_client.py` | Thu nhỏ ảnh, gọi Gemini, thử lại, chuyển model dự phòng |
| `schemas.py` | Cấu trúc JSON AI phải trả về |
| `nutrition.py` | Đọc bảng dinh dưỡng, tính calo |
| `rules.py` | Lọc dị ứng, calo, thời gian; kiểm tra nguyên liệu đang có |
| `data/nutrition.csv` | Bảng năng lượng (kcal/100 g) |
| `data/sample_*.json` | Dữ liệu cho nút **Xem ví dụ** |
| `data/student_recipes.json` | Sổ món cho Góc sinh viên tiết kiệm |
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

File CSV có 4 cột: `name`, `aliases` (tên gọi khác, cách nhau bằng `;`), `kcal_per_100g`, `source`. Mỗi tên chỉ được xuất hiện ở một dòng.

## Giới hạn

- Gram do AI ước tính từ ảnh nên có thể sai nhiều. Người dùng nên chỉnh bằng thanh kéo.
- Nguyên liệu không có số liệu không được tính, app sẽ báo rõ.
- Lọc dị ứng và ăn chay dựa trên tên nguyên liệu, nên vẫn phải tự kiểm tra thành phần.
- Không có đăng nhập, lịch sử, app di động, và không huấn luyện model.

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
