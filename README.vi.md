# UTH Chatbot

[English](README.md) | **Tiếng Việt**

**Trợ lý AI dành cho sinh viên UTH — hội thoại, thông tin cá nhân và lịch học trong cùng một ứng dụng.**

UTH Chatbot là ứng dụng web hỗ trợ sinh viên Trường Đại học Giao thông vận tải Thành phố Hồ Chí Minh (UTH). Sinh viên có thể xác thực tài khoản Portal, xem lịch học, hỏi đáp học tập và tra cứu hướng dẫn công khai của UTH có dẫn nguồn.

Dự án được thiết kế để chạy local theo mô hình client–server, với kiến trúc **React, Python/FastAPI và MySQL**. Chức năng Gemini và Portal cần kết nối Internet.

> **Trạng thái:** Bản chạy mặc định hỗ trợ chat với tư cách khách. Đăng nhập sinh viên cần bộ kết nối Portal được cấp quyền hoặc quyền đăng nhập dự phòng còn hiệu lực.

## Mục lục

- [Tính năng](#tính-năng)
- [Kiến trúc và công nghệ](#kiến-trúc-và-công-nghệ)
- [Cấu trúc dự án](#cấu-trúc-dự-án)
- [Phát triển local](#phát-triển-local)
- [Cấu hình](#cấu-hình)
- [Cách sử dụng](#cách-sử-dụng)
- [Giới hạn hiện tại](#giới-hạn-hiện-tại)
- [Lộ trình phát triển](#lộ-trình-phát-triển)

## Tính năng

| Nhóm | Khả năng của ứng dụng hiện tại |
| --- | --- |
| Tài khoản chatbot | Kiểm tra Portal trước và tạo tài khoản sinh viên sau khi xác thực thành công. Khi Portal gián đoạn, tài khoản đủ điều kiện có thể dùng mật khẩu app. |
| Xác thực Portal | Khi có bộ kết nối được cấp quyền, kiểm tra thông tin đăng nhập mới cho tài khoản đang dùng và cập nhật họ tên, khoa/ngành nếu lấy được. |
| Hội thoại AI | Hỏi đáp bằng tiếng Việt hoặc tiếng Anh. Model tùy chọn nhận câu hỏi đã kiểm tra cùng ngữ cảnh lịch tối thiểu. Dữ liệu cá nhân từ Portal được xử lý trong app. |
| Lịch học | Dùng phiên Portal còn hiệu lực để xem lịch theo ngày hoặc tuần, kèm phòng, giờ và trạng thái buổi học. |
| Lịch sử hội thoại | Tạo, mở lại, đổi tên, ghim, bỏ ghim và xóa hội thoại. Tin nhắn đầu tiên được dùng làm tiêu đề ban đầu. |
| Lưu trữ và truy cập | Lưu tài khoản, hội thoại và tin nhắn trong MySQL. Kiểm tra quyền sở hữu hội thoại theo tài khoản đang đăng nhập. |

## Kiến trúc và công nghệ

Backend quản lý API ứng dụng và xử lý AI. Kết nối Portal được đặt sau một adapter FastAPI riêng, chỉ backend gọi adapter đó bằng khóa dùng chung.

~~~mermaid
flowchart TD
    Student[Sinh viên] --> Frontend[Giao diện web React]
    Frontend --> Backend[Python / FastAPI]
    Backend --> Auth[Đăng nhập và phân quyền]
    Backend --> Chat[Hội thoại và tin nhắn]
    Backend --> AI[Dịch vụ AI]
    Backend --> PortalService[Tích hợp Portal]
    Auth --> DB[(MySQL)]
    Chat --> DB
    Chat --> Sources[Các đoạn nguồn UTH đã kiểm tra]
    AI --> Model[Ollama local hoặc Gemini tùy chọn]
    PortalService --> Portal[Portal UTH]
~~~

| Thành phần | Công nghệ | Vai trò |
| --- | --- | --- |
| Frontend | React, Vite, React Router | Giao diện web, công cụ phát triển và điều hướng |
| Giao diện | Tailwind CSS, Lucide React | Bố cục, định dạng và biểu tượng |
| Kiến trúc backend | Python, FastAPI, Uvicorn | API ứng dụng và kết nối Portal |
| Kiểm tra dữ liệu và truy cập Portal | Pydantic, HTTPX | Kiểm tra đầu vào và gửi yêu cầu HTTP đến Portal |
| Cơ sở dữ liệu | MySQL | Ba bảng students, conversations và messages |
| AI | Ollama hoặc Gemini | Hỗ trợ hỏi đáp và đề xuất khoảng tra lịch |
| Xác thực | Phiên máy chủ, cookie HttpOnly | Kiểm tra quyền, hạn phiên và thu hồi khi đăng xuất |

Node.js và npm được sử dụng cho bộ công cụ frontend React/Vite.

## Cấu trúc dự án

~~~text
UTH_ChatBot/
├── src/                  # Trang, component, điều hướng và tài nguyên React
├── public/               # Tài nguyên frontend công khai
├── server/
│   ├── app.py            # Ứng dụng FastAPI và CORS
│   ├── __main__.py       # Khởi chạy backend
│   ├── config.py         # Nạp server/.env
│   ├── database.py       # Pool MySQL, bảng và cập nhật cấu trúc hiện có
│   ├── security.py       # Kiểm tra phiên, băm mật khẩu app và tương thích dữ liệu cũ
│   ├── routes/           # Đăng nhập, hội thoại, tin nhắn và Portal
│   ├── services/         # Xử lý Gemini và kết nối Portal
│   ├── .env.example      # Cấu hình mẫu
│   ├── requirements.txt  # Dependency backend cố định phiên bản
│   └── Start.bat         # Khởi chạy trên Windows
├── tests/                # Kiểm thử API và tương thích dữ liệu
├── package.json          # Dependency và script frontend
├── vite.config.js        # Cấu hình Vite
├── README.md             # Tài liệu tiếng Anh
└── README.vi.md          # Tài liệu tiếng Việt
~~~

Cấu hình local, danh sách proxy, môi trường ảo và file sinh tự động được loại khỏi Git.

## Phát triển local

### Điều kiện môi trường

- Node.js và npm tương thích với package.json.
- Python 3.12 trở lên, có sẵn venv và pip.
- MySQL local để lưu dữ liệu ứng dụng.
- Cấu hình model khi cần AI. Xem lịch trực tiếp và tra cứu hướng dẫn công khai hoạt động khi tắt AI.
- Bộ kết nối xác thực được cấp quyền và tài khoản Portal hợp lệ để truy xuất lịch học cá nhân.

Các lệnh sau áp dụng cho bản dự án local đầy đủ, có những file được liệt kê ở trên.

### Frontend

Tại thư mục dự án có package.json:

~~~powershell
npm ci
npm run dev
~~~

Mở địa chỉ do Vite hiển thị.

| Lệnh | Mục đích |
| --- | --- |
| npm run build | Build frontend |
| npm run preview | Xem trước bản frontend đã build |
| npm run lint | Kiểm tra mã nguồn bằng ESLint |

### Backend Python

Tại thư mục gốc dự án, tạo môi trường và cài dependency đã cố định phiên bản:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r server/requirements.txt
if (-not (Test-Path server/.env)) { Copy-Item server/.env.example server/.env }
~~~

> Hai bộ kết nối Portal là thành phần tùy chọn, được lưu riêng ngoài kho mã nguồn. Bạn có thể bỏ qua bước cấu hình bộ kết nối khi dùng chat khách.

Sửa server/.env theo kết nối MySQL và cấu hình model nếu cần. Để xác thực Portal, chọn một adapter: `Python_UTH` (cổng 8000) hoặc `Python_UTH_Android` (cổng 8001). Chạy adapter đã chọn, đặt cùng một khóa bí mật ngẫu nhiên trong file `.env` adapter đó và `server/.env`, rồi đặt `PORTAL_ADAPTER_URL` về cổng tương ứng. Chỉ mở adapter trên loopback hoặc mạng riêng; dùng HTTPS nếu các dịch vụ đi qua mạng. Để trống khóa nếu chưa có kết nối Portal được cấp quyền. Giữ PORTAL_ENCRYPTION_KEY để đọc thông tin xác thực cũ và phiên Portal đã lưu. MySQL phải đang chạy. Backend tự tạo bảng còn thiếu và cập nhật cấu trúc khi khởi động. Frontend và proxy /api dùng cùng origin để trình duyệt gửi cookie phiên.

Khởi chạy adapter trên cùng máy local bằng một terminal riêng. Chỉ cấu hình và bật adapter khi bạn có quyền sử dụng kết nối Portal này:

~~~powershell
Set-Location Python_UTH
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
~~~

Đặt PORTAL_ADAPTER_KEY trong Python_UTH/.env giống server/.env, rồi chạy:

~~~powershell
python -m uvicorn api_service:app --host 127.0.0.1 --port 8000
~~~

~~~powershell
.\.venv\Scripts\python.exe -m server
~~~

Trên Windows, server/Start.bat khởi chạy cùng backend này. Địa chỉ API mặc định: [http://localhost:3001/api](http://localhost:3001/api). Tài liệu API tương tác: [http://localhost:3001/docs](http://localhost:3001/docs). Thành phần kết nối Portal chạy bên trong backend.

| Phương thức | Endpoint | Mục đích |
| --- | --- | --- |
| GET | /api/health | Kiểm tra trạng thái server |
| POST | /api/auth/login | Ưu tiên Portal rồi xét điều kiện dự phòng khi Portal gặp sự cố |
| GET | /api/auth/session | Đọc phiên hiện tại mà không tính là hoạt động |
| POST | /api/auth/activity | Ghi nhận hoạt động của người dùng |
| POST | /api/auth/refresh | Đổi cookie phiên đã ghi nhớ và giữ hạn gốc |
| POST | /api/auth/logout | Thu hồi phiên app hiện tại |
| POST | /api/auth/guest | Bắt đầu phiên khách tạm |
| GET / POST | /api/conversations | Liệt kê hoặc tạo hội thoại |
| GET / DELETE | /api/conversations/{id} | Xem hoặc xóa hội thoại thuộc tài khoản |
| PATCH | /api/conversations/{id}/title | Đổi tên hội thoại |
| PATCH | /api/conversations/{id}/pin | Ghim hoặc bỏ ghim hội thoại |
| POST | /api/conversations/{id}/messages | Gửi tin nhắn và lưu phản hồi bot |
| POST | /api/portal/authenticate | Kiểm tra mật khẩu Portal vừa nhập khi có bộ kết nối được cấp quyền |
| POST | /api/portal/schedule | Lấy lịch học với `date` dạng YYYY-MM-DD và `scope` tùy chọn `day` hoặc `week` |
| GET | /api/portal/academic-summary | Xem GPA và tiến độ học tập bằng phiên UTH Android đã xác thực |

API được bảo vệ dùng cookie uth_session. Yêu cầu thay đổi dữ liệu cần header X-UTH-Request với giá trị 1. Phiên thường hết hạn sau tối đa 8 giờ hoặc 30 phút không hoạt động. Phiên ghi nhớ có hạn cố định 30 ngày. Phiên dự phòng kết thúc muộn nhất 7 ngày sau lần xác thực Portal gần nhất. API lịch học và chat dùng giờ Việt Nam, với tuần từ thứ Hai đến Chủ nhật.

## Cấu hình

Backend nạp các cấu hình sau từ server/.env. Biến môi trường đã có của tiến trình được ưu tiên.

| Biến | Mục đích |
| --- | --- |
| PORT | Cổng API ứng dụng; frontend hiện sử dụng 3001 |
| DB_HOST | Địa chỉ máy chủ MySQL |
| DB_PORT | Cổng MySQL được cấu hình trên máy local |
| DB_USER | Tài khoản MySQL của ứng dụng |
| DB_PASSWORD | Mật khẩu MySQL |
| DB_NAME | Tên database ứng dụng |
| GEMINI_API_KEY | Thông tin xác thực Gemini API |
| AI_PROVIDER | Mặc định `off`. `ollama` dùng model local. `gemini` chỉ dùng khi triển khai đáp ứng điều khoản. |
| OLLAMA_MODEL | Tên model đã có trên dịch vụ Ollama local |
| GEMINI_FREE_TIER_CONFIRMED | Áp dụng cho triển khai đủ điều kiện với dự án miễn phí đã xác nhận |
| AI_REQUESTS_PER_MINUTE, AI_REQUESTS_PER_DAY | Giới hạn lượt gọi của mỗi tiến trình backend |
| AI_MAX_INPUT_CHARS, AI_MAX_OUTPUT_TOKENS, AI_RETRIES | Giới hạn dung lượng và số lần gọi lại |
| PORTAL_ADAPTER_URL, PORTAL_ADAPTER_KEY | URL nội bộ và khóa dùng chung của adapter Portal. Dùng HTTPS khi không chạy trên loopback; để trống khóa để tắt xác thực Portal. |
| PORTAL_ADAPTER_SOURCE | Đặt `android` cho adapter được cấp quyền phát hành phiên UTH Android, hoặc `web` cho adapter Portal web. Xác thực lại sau khi đặt hoặc đổi nguồn. |
| PORTAL_ENCRYPTION_KEY | Khóa gốc để mã hóa phiên Portal và đọc thông tin đăng nhập app trong quá trình chuyển đổi. Đúng 32 byte UTF-8. |

Giữ thông tin xác thực thật trong cấu hình local, không đưa vào Git. Mật khẩu sinh viên và token xác thực không được đưa vào prompt AI hoặc tài liệu công khai.

## Cách sử dụng

Sau khi toàn bộ dịch vụ ứng dụng được cấu hình và khởi chạy:

1. Đăng nhập bằng MSSV và mật khẩu Portal, hoặc vào với tư cách khách để hỏi đáp học tập chung.
2. Khi có bộ kết nối được cấp quyền, mở menu người dùng và xác thực Portal trước khi tra lịch học cá nhân.
3. Tạo hội thoại và nhập câu hỏi, ví dụ “Mình là ai?” hoặc “Xem lịch học tuần này.”
4. Xem bảng lịch học và mở lại hội thoại từ thanh lịch sử.
5. Đổi tên, ghim hoặc xóa hội thoại khi cần.

## Giới hạn hiện tại

- **Ngữ cảnh hội thoại:** Công cụ lịch dùng lại mốc ngày/tuần của đúng hội thoại. Toàn bộ tin nhắn lưu trong app.
- **Ngày tra cứu:** Chat nhận biết các cách nói ngày/tuần phổ biến, ngày cụ thể và câu nối tiếp ngắn trong cùng hội thoại. App hỏi lại khi ngày chưa rõ.
- **Nguồn tri thức:** Kho ban đầu có một số hướng dẫn công khai của UTH. App báo thiếu căn cứ khi chưa có tài liệu phù hợp với câu hỏi hoặc chương trình.
- **Dữ liệu sinh viên:** Điểm số, học phí và lịch thi cần nguồn dữ liệu riêng. Yêu cầu xem lịch thi được hướng dẫn sang Portal UTH.
- **Kết nối:** Gemini và Portal cần Internet. Khả năng truy xuất phụ thuộc tình trạng Portal và thay đổi định dạng phản hồi.
- **Thông tin đăng nhập:** App băm mật khẩu mới bằng scrypt và chuyển đổi tài khoản cũ khi chủ tài khoản đăng nhập thành công. Phiên Portal được lưu riêng và tra cứu lịch không cần mật khẩu app.
- **Phạm vi local:** Địa chỉ API frontend và CORS ứng dụng phục vụ localhost. Truy cập từ thiết bị khác cần điều chỉnh cấu hình.

## Lộ trình phát triển

- [x] Cung cấp API Python/FastAPI cho đăng nhập, hội thoại, tin nhắn và gọi Gemini.
- [x] Tài liệu hóa cấu hình, file môi trường mẫu, khởi tạo database và dependency Python cố định phiên bản.
- [x] Sửa nhận diện ngày và dùng múi giờ Asia/Ho_Chi_Minh cho lịch hiển thị đến sinh viên.
- [ ] Bổ sung ngữ cảnh nhiều lượt và tóm tắt hội thoại có giới hạn dung lượng.
- [x] Kiểm tra đề xuất tra lịch của AI trước khi lấy dữ liệu của tài khoản đang đăng nhập.
- [x] Truy xuất đoạn tài liệu công khai đã kiểm tra, dẫn nguồn và thông báo khi thiếu căn cứ. Mở rộng kho khi có tài liệu phù hợp.
- [ ] Khảo sát điểm số, học phí và lịch thi riêng sau khi xác minh nguồn dữ liệu cùng yêu cầu truy cập.
- [ ] Bổ sung kế hoạch học tập, xuất lịch và nhắc việc; nhắc việc chủ động cần dịch vụ nền đang chạy.

---

Đọc tài liệu bằng [English](README.md).
