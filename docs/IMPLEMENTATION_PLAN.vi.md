# Kế hoạch cải thiện UTH Chatbot

Kế hoạch triển khai 16 quyết định trong [nhật ký dự án](DECISIONS.vi.md), bắt đầu
từ đăng nhập và quản lý phiên, sau đó hoàn thiện lịch học, AI và các dữ liệu học
tập khác. Mỗi đợt có điều kiện kiểm tra trước khi ghi nhận chức năng đã hoàn thành.

**Ngày lập:** 20/11/2026.  
**Trạng thái:** Các đợt dưới đây chưa triển khai. Hiện đã chốt yêu cầu và khảo sát
mã nguồn; những chức năng Portal mới còn phụ thuộc kiểm chứng truy xuất thực tế.

Phần frontend có [kết quả rà soát và kế hoạch UX/UI riêng](UI_UX_REVIEW.vi.md),
gồm lỗi đã tái hiện trên trình duyệt, ảnh hiện trạng và các bước UI-0 đến UI-5.
Các bước này phối hợp với từng đợt nghiệp vụ bên dưới; phương án bố cục mới đang
ở mức đề xuất, chưa được tính là giao diện đã triển khai.

## Cơ sở và phạm vi

- Làm trên bản local, kế thừa React, FastAPI, MySQL và module Portal hiện có.
- Ưu tiên API AI miễn phí. Dữ liệu Portal cá nhân xử lý ở backend/giao diện theo
  ADR-010; không tự chuyển sang dịch vụ trả phí khi hết hạn mức.
- Dùng tài liệu UTH công khai đã chọn lọc; không giả định trường cấp API, tài
  khoản quản trị hoặc tài nguyên nội bộ cho dự án.
- Người dùng xác nhận Portal có điểm/GPA, lịch thi, học phí, học phần đã đăng ký
  và nhóm thông tin chương trình/tiến độ. Cần kiểm chứng dữ liệu từng mục qua
  phiên được cấp quyền trước khi công bố hỗ trợ thực tế.

Baseline đã ghi nhận ngày 20/11/2026: frontend build và lint đạt; 22 kiểm thử hiện
có đạt; kiểm tra HTTP với MySQL riêng đạt. Portal và Gemini được giả lập trong
các kiểm tra đó. Đây là kết quả của code hiện có, chưa kiểm chứng các luồng mới.

## Thứ tự thực hiện

| Đợt | Kết quả cần có | Quyết định liên quan |
| --- | --- | --- |
| 1 | Đăng nhập ưu tiên Portal, đăng nhập dự phòng, phiên app và phiên khách đúng quy tắc | ADR-001 đến ADR-006, ADR-010 |
| 2 | Lịch học đúng ngày/tuần, trạng thái và thông báo dữ liệu | ADR-007, ADR-008 |
| 3 | AI hiểu yêu cầu, gọi công cụ và trả lời học vụ có nguồn | ADR-009 đến ADR-011 |
| 4 | Tra cứu điểm/GPA, lịch thi, học phí, học phần và tiến độ từ nguồn đã kiểm chứng | ADR-013 đến ADR-016 |
| 5 | Hỗ trợ môn học và đánh giá các luồng hoàn chỉnh | ADR-012 và tiêu chí của các đợt trước |

## Đợt 1 Đăng nhập và quản lý phiên

Code hiện đăng nhập bằng tài khoản app, tự tạo tài khoản khi chưa có MSSV, lưu mật
khẩu có thể giải mã và cấp JWT 24 giờ. Xác thực Portal là bước riêng. Các phần
cần sửa chính là `server/security.py`, `server/database.py`, các route auth/Portal,
module Portal, lớp gọi API và các trang đăng nhập/chat ở frontend.

### A1 Tách kết quả xác thực Portal

- Phân biệt xác thực thành công, thông tin đăng nhập bị từ chối và sự cố kết nối/
  dịch vụ hoặc phản hồi chưa xác định. Không đánh đồng mọi lỗi Portal với sai mật khẩu.
- Đăng nhập hoặc xác thực lại phải kiểm tra mật khẩu vừa nhập với Portal. Token
  đã lưu theo MSSV không được dùng làm bằng chứng mật khẩu mới đúng.
- Tái sử dụng phiên Portal khi lấy dữ liệu là luồng riêng với kiểm tra mật khẩu.
- Kết quả xác thực tài khoản và kết quả lấy được hồ sơ đầy đủ phải được tách biệt.

### A2 Tách dữ liệu tài khoản và thông tin xác thực

- Lưu mật khẩu dự phòng app bằng hàm băm phù hợp; giữ phiên/token Portal độc lập
  và bỏ việc giải mã mật khẩu app để lấy dữ liệu Portal.
- Tách thông tin đã từng xác minh, lần xác minh gần nhất, trạng thái Portal hiện
  tại và việc còn cho phép đăng nhập dự phòng.
- Chuẩn bị thay đổi schema và phương án chuyển đổi tài khoản AES/bcrypt cũ trên
  bản dữ liệu thử nghiệm trước. Giữ khả năng đối chiếu tài khoản và lịch sử.
- Tài khoản cũ chưa xác minh cần xử lý riêng: không tự nhận quyền sở hữu hoặc gộp
  lịch sử chỉ vì người đăng nhập Portal có MSSV trùng một bản ghi cũ.
- Xử lý việc code đang tự tạo tài khoản `admin` với mật khẩu cố định. Không dùng
  tài khoản này làm danh tính sinh viên đã được Portal xác thực hoặc xóa lịch sử
  hiện có trong quá trình thay đổi.

### A3 Triển khai đăng nhập ưu tiên Portal

- Portal xác thực thành công: tạo/liên kết tài khoản theo căn cứ sở hữu phù hợp,
  cập nhật thông tin và cấp phiên app.
- Portal từ chối thông tin đăng nhập: không chuyển sang kiểm tra mật khẩu dự phòng.
- Portal gặp sự cố: chỉ cấp phiên tài khoản khi mật khẩu app đúng, quyền dự phòng
  còn bật và còn trong hạn 7 ngày từ lần xác thực Portal thành công gần nhất.
- Người mới trong thời gian Portal lỗi có thể dùng phiên khách, chưa tạo hoặc
  giữ chỗ tài khoản sinh viên bằng MSSV vừa nhập.

### A4 Quản lý phiên ở backend

- Không ghi nhớ: tối đa 8 giờ và hết phiên sau 30 phút không hoạt động.
- Có ghi nhớ: quyền ghi nhớ có hạn cố định 30 ngày; mở app/làm mới phiên không
  kéo dài mốc này. Đăng xuất phải kết thúc quyền ghi nhớ tương ứng ở backend.
- Phiên cấp bằng đăng nhập dự phòng không vượt mốc 7 ngày của căn cứ xác thực
  Portal gần nhất. Đăng nhập dự phòng không tự cập nhật lần xác thực Portal.
- Quản lý phiên Portal riêng; hết phiên Portal không làm mất phiên app hợp lệ.
- Cơ chế làm mới/thu hồi phải thực thi ở backend; chỉ xóa token trên trình duyệt
  chưa đủ để chứng minh đã kết thúc phiên.
- Định nghĩa và kiểm thử thời hạn dữ liệu tạm/phiên khách. Không dựa riêng vào
  sự kiện đóng trình duyệt để dọn phiên hoặc dữ liệu ở server.

### A5 Xác thực lại và đồng bộ có xác nhận

- Nhận mật khẩu Portal mới, kiểm tra với đúng danh tính của tài khoản đang xử lý.
- Khi mật khẩu khác, hỏi xác nhận trước khi cập nhật mật khẩu dự phòng app.
- Đồng ý: cập nhật mật khẩu băm, xử lý thu hồi/làm mới các phiên liên quan và
  thông báo kết quả. Không thay đổi mật khẩu trên Portal.
- Để sau: giữ phiên vừa xác thực nhưng tắt đăng nhập dự phòng bằng mật khẩu cũ.
  Không gia hạn khả năng dùng mật khẩu cũ thêm 7 ngày.
- Khôi phục truy cập dùng xác thực Portal mới theo ADR-005; không mở tài khoản
  hoặc đặt lại mật khẩu chỉ từ MSSV.

### A6 Giao diện đăng nhập và phiên khách

- Thêm tùy chọn ghi nhớ mặc định tắt, trạng thái Portal và thông báo đăng nhập
  dự phòng; cung cấp mục Không đăng nhập được theo ADR-005.
- Đồng nhất trạng thái phiên ở lớp API, bảo vệ trang, đăng nhập và chat. Phân biệt
  lỗi phiên app với lỗi xác thực Portal, để nhập sai mật khẩu Portal không tự làm
  người dùng mất phiên app đang hợp lệ.
- Cho khách dùng chức năng chung, giữ riêng hội thoại tạm và kiểm tra quyền sở
  hữu trước khi chuyển nội dung sang tài khoản đã xác thực.
- Hỏi trước khi lưu hội thoại khách vào tài khoản. Sau đăng xuất, dữ liệu tài khoản
  trước không xuất hiện trong phiên khách kế tiếp.

### A7 Kiểm soát dữ liệu gửi AI

- Bỏ việc tự đính kèm họ tên, MSSV và hồ sơ vào prompt thông thường.
- Bỏ việc đưa mật khẩu đã giải mã vào dữ liệu xử lý chat; chọn trường rõ ràng
  cho từng luồng thay vì truyền toàn bộ đối tượng tài khoản.
- Kiểm tra yêu cầu gửi Gemini bằng dữ liệu giả để bảo đảm các trường xác thực,
  dữ liệu Portal cá nhân và bảng lịch đã lưu không bị thêm vào prompt tự động.
- Thiết kế xử lý nội dung cá nhân người dùng tự nhập theo ADR-010. Phần này cần
  tiêu chí kiểm tra riêng; bỏ thông tin tự đính kèm chưa hoàn thành mọi kiểm soát dữ liệu.

### Tiêu chí kiểm tra đợt 1

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Có token Portal được lưu, nhập mật khẩu sai | Vẫn kiểm tra mật khẩu mới và từ chối; không nhận token cũ làm bằng chứng |
| Portal trả sai thông tin đăng nhập | Không đăng nhập dự phòng và không tự tạo tài khoản |
| Portal lỗi, tài khoản có mật khẩu app đúng và còn hạn | Đăng nhập dự phòng, hiển thị rõ trạng thái Portal |
| Portal lỗi, mật khẩu app sai hoặc quá hạn | Không mở tài khoản |
| Trước, đúng và sau thời điểm hết hạn 7 ngày | Thực thi đúng giới hạn, không gia hạn từ một lần đăng nhập dự phòng |
| Người mới gặp lỗi Portal | Phiên khách không giữ chỗ MSSV hoặc truy cập tài khoản có sẵn |
| Không ghi nhớ, chạm mốc 30 phút hoặc 8 giờ | Phiên hết hạn theo quy tắc; tác vụ nền không tự giữ phiên sống mãi |
| Có ghi nhớ, mở lại app và chạm hạn 30 ngày | Khôi phục khi còn hạn; không tự đẩy hạn; hết hạn yêu cầu đăng nhập |
| Phiên Portal hết hạn, phiên app còn hợp lệ | Giữ app/hội thoại; chỉ yêu cầu xác thực lại phần cần Portal |
| Xác thực lại với danh tính khác tài khoản | Không đổi chủ tài khoản hoặc gộp lịch sử |
| Đồng ý đồng bộ mật khẩu | Mật khẩu dự phòng mới dùng được; xử lý đúng các phiên cũ |
| Từ chối đồng bộ mật khẩu | Vẫn dùng phiên vừa xác thực; mật khẩu dự phòng cũ bị tắt |
| Khách đăng nhập rồi chọn lưu hoặc không lưu | Chỉ nhập hội thoại tạm khi đồng ý và đúng quyền sở hữu |
| Tài khoản A yêu cầu dữ liệu của B | Backend từ chối, không dựa vào lời yêu cầu trong chat |
| Đăng xuất rồi quay lại bằng phiên cũ | Phiên đã thu hồi không còn được backend chấp nhận |
| Prompt cho câu hỏi thông thường | Không tự chứa họ tên, MSSV, mật khẩu/token hoặc dữ liệu Portal |
| Chuyển đổi tài khoản cũ | Không mất lịch sử và không tự gộp danh tính theo MSSV đơn thuần |

Các mốc thời gian được kiểm tra bằng đồng hồ điều khiển trong test, không chờ
thực tế 7 hay 30 ngày. Test tích hợp dùng database riêng và Portal/Gemini giả lập.

## Đợt 2 Lịch học đúng thời gian và trạng thái

- Tách việc hiểu yêu cầu khỏi việc tính/kiểm tra ngày. Dùng múi giờ Việt Nam và
  tuần thứ Hai đến Chủ nhật; có thao tác ngày/tuần trực tiếp khi AI không hoạt động.
- Sửa ngày mai/ngày cụ thể, truy vấn tuần trước/tuần sau và ngữ cảnh câu nối tiếp
  theo ADR-007. Tham số ngày không hợp lệ phải được xử lý trước khi gọi Portal.
- Giữ trạng thái từ Portal qua backend đến giao diện. Kiểm tra giá trị boolean/
  chuỗi như `false`, trường bị thiếu và buổi tạm ngưng.
- Phân biệt lịch rỗng hợp lệ, thiếu dữ liệu, lỗi dịch vụ và hết phiên. Lịch thi
  không đi vào nhánh lịch học khi chưa có module lịch thi riêng.
- Kiểm tra ranh giới ngày UTC/Vietnam, đầu/cuối tuần, đổi tháng/năm, dạng ngày
  nguồn và dữ liệu cũ đã lưu trong lịch sử hội thoại.

## Đợt 3 AI gọi công cụ và trả lời có nguồn

- Định nghĩa công cụ nội bộ có tham số kiểm tra được; backend quyết định tài khoản
  và quyền truy cập. Công cụ lịch cá nhân trả bảng cho giao diện theo ADR-010.
- Tạo ngữ cảnh riêng cho AI trong cùng hội thoại, loại dữ liệu Portal cá nhân khỏi
  lịch sử gửi model và giữ thông tin tác vụ/thời gian cần cho câu nối tiếp.
- Kiểm tra model, điều kiện miễn phí và hạn mức thực tế trước khi chọn cấu hình;
  giới hạn lượt gọi, dung lượng và thử lại. Hết hạn mức không tự chuyển sang trả phí.
- Chuẩn bị kho tài liệu công khai có nguồn, phiên bản và phạm vi áp dụng. Bước
  thu thập phải xử lý thực tế các trang hạn chế truy cập đã ghi trong ADR-011.
- Tìm đoạn liên quan ở local và kiểm tra nguồn trích dẫn. Test nguồn mâu thuẫn,
  không có tài liệu, khác khóa/chương trình và link trích dẫn không được truy xuất.
- Đánh giá lỗi gọi công cụ, dữ liệu/tham số không hợp lệ và yêu cầu truy xuất tài
  khoản khác. Việc model đề xuất gọi không tự trở thành quyền được thực thi.

## Đợt 4 Các dữ liệu học tập cá nhân khác

Mỗi mục chỉ chuyển sang triển khai đầy đủ khi đã kiểm chứng truy xuất bằng phiên
được cấp quyền, hiểu cấu trúc dữ liệu và có mẫu kiểm thử không chứa dữ liệu cá nhân.

| Mục | Điều kiện kiểm chứng và nghiệm thu |
| --- | --- |
| Điểm và GPA | Đúng học kỳ/thang điểm; thiếu điểm không thành 0; phân biệt các lần học; GPA Portal giữ nguyên nguồn |
| GPA dự kiến | Đủ quy tắc tín chỉ, học lại và làm tròn; kết quả có nhãn giả định và phép tính kiểm tra được |
| Lịch thi | Nguồn riêng; đúng học kỳ/đợt; phân biệt buổi sắp tới, đã qua thời gian và trạng thái hoãn/hủy |
| Học phí | Đúng kỳ và đơn vị tiền; thiếu số liệu không thành đã đóng đủ; hướng dẫn/liên kết dùng nguồn chính thức |
| Học phần đã đăng ký | Nguồn danh sách đăng ký riêng; giữ trạng thái và không tính trùng tín chỉ |
| Tiến độ học tập | Đúng chương trình/khóa; xử lý quy tắc nhóm tự chọn/tương đương nếu có; phân biệt đối chiếu và gợi ý |

Khi kiểm chứng, giữ mô tả cấu trúc và dữ liệu giả đại diện cho test; mật khẩu,
token và hồ sơ thật không được đưa vào fixture, prompt hoặc tài liệu công khai.

## Đợt 5 Hỗ trợ môn học và đánh giá toàn bộ

- Hoàn thiện giải thích, hướng dẫn bài tập, luyện tập, tóm tắt văn bản và dàn ý ôn
  tập theo ADR-012, với lựa chọn gợi ý/lời giải có giải thích.
- Hoàn thiện hiển thị mã, công thức và nội dung học tập theo phạm vi hỗ trợ thực tế.
- Chuẩn bị câu hỏi đại diện cùng lời giải/tài liệu tham chiếu có thể đối chiếu.
  Ghi kết quả đúng/sai, thiếu nguồn và chưa hỗ trợ; không suy ra chất lượng từ việc
  API đã trả một câu trả lời.
- Kiểm tra luồng nhiều lượt, tải lại trang, gửi lại khi lỗi và đổi tài khoản để
  tránh mất/nghép nhầm/nhân đôi hội thoại.
- Đánh giá khi Portal lỗi, AI hết hạn mức hoặc kết nối chậm, cùng khả năng tiếp
  tục dùng các chức năng backend độc lập.

## Điều kiện ghi nhận hoàn thành

- Mỗi chức năng đáp ứng tiêu chí nghiệp vụ tương ứng và có kiểm thử phù hợp; giao
  diện thay đổi được kiểm tra thao tác thực tế, cùng build và lint khi cần.
- Thay đổi dữ liệu tài khoản được thử trên database riêng trước khi áp dụng cho
  dữ liệu đang dùng; giữ nguyên các thay đổi người dùng đang làm dở.
- Kết quả test giả lập và kết nối Portal/Gemini thật được ghi riêng. Chỉ ghi khả
  năng truy xuất thực tế đã được kiểm chứng; mục chưa xác minh giữ đúng trạng thái.
- Cập nhật trạng thái triển khai và bằng chứng liên quan trong tài liệu. Báo cáo
  của sinh viên sử dụng trạng thái thực tế thay vì coi mọi ADR đã chốt là tính
  năng đã hoàn thành.
