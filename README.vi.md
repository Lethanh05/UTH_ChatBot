# UTH Chatbot

[English](README.md) | **Tiếng Việt**

**Trợ lý AI dành cho sinh viên UTH — hội thoại, thông tin cá nhân và lịch học trong cùng một ứng dụng.**

UTH Chatbot là ứng dụng web hỗ trợ sinh viên Trường Đại học Giao thông vận tải Thành phố Hồ Chí Minh (UTH). Hệ thống kết hợp hội thoại tiếng Việt qua Google Gemini với dữ liệu cá nhân được truy xuất từ Portal UTH. Sinh viên có thể xác thực tài khoản Portal, xem lịch học và quản lý lịch sử hội thoại trên một giao diện.

Dự án được thiết kế để chạy local theo mô hình client–server, với kiến trúc lựa chọn là **React, Python/FastAPI và MySQL**. Chức năng Gemini và Portal cần kết nối Internet.

> **Trạng thái phát triển:** Ứng dụng hiện có đăng nhập, quản lý hội thoại, trả lời AI cơ bản và tích hợp Portal. API ứng dụng Python hợp nhất là một hạng mục phát triển; sơ đồ bên dưới mô tả thiết kế đích. Các lệnh chạy thành phần chưa phải hướng dẫn khởi động toàn bộ hệ thống.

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
| Tài khoản chatbot | Đăng nhập bằng MSSV và mật khẩu. Tự tạo tài khoản nội bộ khi MSSV chưa tồn tại. Bảo vệ API ứng dụng bằng JWT. |
| Xác thực Portal | Xác thực thông tin đăng nhập Portal riêng và cập nhật họ tên, MSSV, khoa/ngành cùng trạng thái xác thực khi lấy được dữ liệu. |
| Hội thoại AI | Hỏi đáp bằng tiếng Việt. Gemini nhận câu hỏi hiện tại và thông tin sinh viên cơ bản để cá nhân hóa câu trả lời. |
| Lịch học | Lấy lịch học từ Portal theo ngày/tuần, hiển thị ngày, môn học, phòng và giờ dạng bảng. Xem giới hạn xử lý ngày bên dưới. |
| Lịch sử hội thoại | Tạo, mở lại, đổi tên, ghim, bỏ ghim và xóa hội thoại. Tin nhắn đầu tiên được dùng làm tiêu đề ban đầu. |
| Lưu trữ và truy cập | Lưu tài khoản, hội thoại và tin nhắn trong MySQL. Kiểm tra quyền sở hữu hội thoại theo tài khoản đang đăng nhập. |

## Kiến trúc và công nghệ

Kiến trúc backend được lựa chọn tập trung API ứng dụng, xử lý AI và kết nối Portal trong một dịch vụ FastAPI, chia module theo từng trách nhiệm.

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
    AI --> Gemini[Google Gemini API]
    PortalService --> Portal[Portal UTH]
~~~

| Thành phần | Công nghệ | Vai trò |
| --- | --- | --- |
| Frontend | React, Vite, React Router | Giao diện web, công cụ phát triển và điều hướng |
| Giao diện | Tailwind CSS, Lucide React | Bố cục, định dạng và biểu tượng |
| Kiến trúc backend | Python, FastAPI, Uvicorn | API ứng dụng hợp nhất và kết nối Portal |
| Kiểm tra dữ liệu và truy cập Portal | Pydantic, curl_cffi | Kiểm tra đầu vào và gửi yêu cầu HTTP đến Portal |
| Cơ sở dữ liệu | MySQL | Ba bảng students, conversations và messages |
| AI | Google Gemini API | Sinh câu trả lời ngôn ngữ tự nhiên |
| Xác thực | JWT | Xác thực truy cập API ứng dụng |

Node.js và npm được sử dụng cho bộ công cụ frontend React/Vite.

## Cấu trúc dự án

~~~text
UTH_ChatBot/
├── src/
│   ├── assets/            # Hình ảnh và nhận diện
│   ├── components/       # UI dùng chung và bảng lịch học
│   ├── pages/            # Trang đăng nhập và hội thoại
│   ├── App.jsx           # Điều hướng và bảo vệ trang
│   └── main.jsx          # Điểm khởi chạy frontend
├── public/               # Tài nguyên công khai
├── Python_UTH/
│   ├── api_service.py    # API FastAPI lấy hồ sơ và lịch học Portal
│   ├── Start.bat         # Khởi chạy dịch vụ Portal trên Windows
│   └── proxies.txt       # Cấu hình proxy local tùy chọn
├── server/               # Module API ứng dụng và database hiện có
├── package.json          # Dependency và script frontend
├── vite.config.js        # Cấu hình Vite
├── README.md             # Tài liệu tiếng Anh
└── README.vi.md          # Tài liệu tiếng Việt
~~~

Cây thư mục phản ánh cấu trúc local hiện tại. Cách đóng gói backend sẽ được cập nhật cùng bản triển khai FastAPI hợp nhất.

## Phát triển local

### Điều kiện môi trường

- Node.js và npm tương thích với package.json.
- Python có sẵn venv và pip.
- MySQL local để lưu dữ liệu ứng dụng.
- Gemini API key để sử dụng chức năng AI.
- Tài khoản Portal UTH hợp lệ để truy xuất hồ sơ và lịch học cá nhân.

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

### Dịch vụ Portal Python

Mở terminal PowerShell khác tại thư mục gốc dự án:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install fastapi uvicorn pydantic curl_cffi
Set-Location Python_UTH
..\.venv\Scripts\python.exe -m uvicorn api_service:app --host 127.0.0.1 --port 8000
~~~

Tài liệu API tương tác: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

| Phương thức | Endpoint | Mục đích |
| --- | --- | --- |
| POST | /api/auth-and-info | Xác thực Portal và lấy dữ liệu hồ sơ hiện có |
| POST | /api/get-schedule?date=YYYY-MM-DD&scope=day | Lấy lịch học theo ngày |
| POST | /api/get-schedule?date=YYYY-MM-DD&scope=week | Lấy lịch học theo tuần |

Cả hai endpoint nhận JSON body gồm username và password của tài khoản Portal.

Frontend hiện gọi API ứng dụng tại http://localhost:3001/api. Thành phần Portal ở cổng 8000 chưa cung cấp toàn bộ API đăng nhập, hội thoại và Gemini mà frontend sử dụng. Hướng dẫn chạy FastAPI đầy đủ và dependency Python cố định phiên bản sẽ được bổ sung cùng API ứng dụng hợp nhất.

## Cấu hình

Ứng dụng hiện sử dụng các cấu hình bên dưới. Cơ chế nạp cấu hình FastAPI sẽ được mô tả cùng backend hợp nhất.

| Biến | Mục đích |
| --- | --- |
| PORT | Cổng API ứng dụng; frontend hiện sử dụng 3001 |
| DB_HOST | Địa chỉ máy chủ MySQL |
| DB_PORT | Cổng MySQL được cấu hình trên máy local |
| DB_USER | Tài khoản MySQL của ứng dụng |
| DB_PASSWORD | Mật khẩu MySQL |
| DB_NAME | Tên database ứng dụng |
| JWT_SECRET | Khóa ký JWT |
| GEMINI_API_KEY | Thông tin xác thực Gemini API |
| PORTAL_ENCRYPTION_KEY | Khóa mã hóa hai chiều thông tin đăng nhập Portal; định dạng hiện tại yêu cầu 32 byte UTF-8 |

Giữ thông tin xác thực thật trong cấu hình local, không đưa vào Git. Mật khẩu sinh viên và token xác thực không được đưa vào prompt AI hoặc tài liệu công khai.

## Cách sử dụng

Sau khi toàn bộ dịch vụ ứng dụng được cấu hình và khởi chạy:

1. Đăng nhập bằng MSSV và mật khẩu. Đăng nhập nội bộ chưa đồng nghĩa với xác thực Portal.
2. Mở menu người dùng và xác thực Portal trước khi yêu cầu lịch học cá nhân.
3. Tạo hội thoại và nhập câu hỏi, ví dụ “Mình là ai?” hoặc “Xem lịch học tuần này.”
4. Xem bảng lịch học và mở lại hội thoại từ thanh lịch sử.
5. Đổi tên, ghim hoặc xóa hội thoại khi cần.

## Giới hạn hiện tại

- **Ngữ cảnh hội thoại:** Tin nhắn được lưu, nhưng các lượt trao đổi trước chưa được gửi đến Gemini.
- **Ngày tra cứu:** Luồng chat nhận biết một số cách diễn đạt ngày/tuần nhưng vẫn truy vấn ngày hiện tại. “Ngày mai” và ngày cụ thể chưa được hỗ trợ đầy đủ trong chat. Thành phần Portal nhận được ngày truyền trực tiếp qua API.
- **Nguồn tri thức:** Chưa có kho tài liệu UTH được chọn lọc hoặc quy trình dẫn nguồn. Câu trả lời AI về quy chế và thông báo cần được đối chiếu.
- **Dữ liệu sinh viên:** Chưa triển khai điểm số, học phí và tích hợp lịch thi riêng. Từ khóa “lịch thi” hiện đi vào luồng lịch học.
- **Kết nối:** Gemini và Portal cần Internet. Khả năng truy xuất phụ thuộc tình trạng Portal và thay đổi định dạng phản hồi.
- **Thông tin đăng nhập:** Thiết kế hiện tại lưu thông tin xác thực mã hóa hai chiều để truy cập Portal. Tách biệt tài khoản và cải thiện vòng đời thông tin xác thực nằm trong công việc backend.
- **Phạm vi local:** Địa chỉ API frontend và CORS ứng dụng phục vụ localhost. Truy cập từ thiết bị khác cần điều chỉnh cấu hình.

## Lộ trình phát triển

- [ ] Hoàn thiện API Python/FastAPI hợp nhất cho đăng nhập, hội thoại, tin nhắn và gọi Gemini.
- [ ] Chuẩn hóa cấu hình, file môi trường mẫu, khởi tạo database và dependency Python có thể cài đặt tái lập.
- [ ] Sửa nhận diện ngày và dùng múi giờ Asia/Ho_Chi_Minh cho lịch hiển thị đến sinh viên.
- [ ] Bổ sung ngữ cảnh nhiều lượt và tóm tắt hội thoại có giới hạn dung lượng.
- [ ] Tích hợp AI gọi công cụ với kiểm tra quyền phía server khi lấy dữ liệu cá nhân.
- [ ] Bổ sung truy xuất tăng cường sinh câu trả lời (RAG) trên tài liệu UTH đã chọn lọc, có dẫn nguồn và xử lý rõ trường hợp thiếu căn cứ.
- [ ] Khảo sát điểm số, học phí và lịch thi riêng sau khi xác minh nguồn dữ liệu cùng yêu cầu truy cập.
- [ ] Bổ sung kế hoạch học tập, xuất lịch và nhắc việc; nhắc việc chủ động cần dịch vụ nền đang chạy.

---

Đọc tài liệu bằng [English](README.md).
