# Rà soát giao diện và kế hoạch cải thiện UTH Chatbot

Giao diện hiện có đủ nền để tiếp tục phát triển: đăng nhập, hội thoại, lịch sử và
thẻ lịch học. Vấn đề lớn nhất là trải nghiệm vẫn xoay quanh một khung chat,
trong khi các luồng sử dụng và quy tắc dữ liệu đã chốt rộng hơn nhiều. Cần sửa
lỗi tương tác, làm nội dung học tập dễ đọc, rồi bổ sung điều hướng và trạng thái
đúng nghiệp vụ trước khi hoàn thiện phần trang trí.

**Ngày rà soát:** 20/11/2026.  
**Bản làm việc:** `C:\Users\tl432\Documents\UTH_ChatBot\UTH_ChatBot`.  
**Trạng thái tại ngày rà soát:** Kết quả kiểm tra và phương án đề xuất.
Các quyết định nghiệp vụ tiếp tục theo [nhật ký dự án](DECISIONS.vi.md).

## Cập nhật frontend ngày 24/11/2026

- Đổi bố cục đăng nhập và thêm ảnh đã duyệt, dùng mẫu đồng phục và mặt tiền
  do người dùng cung cấp. Bổ sung trợ giúp đăng nhập với liên kết Portal.
- Sửa lỗi đổi ngôn ngữ làm chuyển hội thoại, giữ bản nháp khi chuyển giữa
  chat và lịch học, tách trạng thái gửi thất bại và thử lại. Hộp thoại và
  menu điện thoại quản lý focus, đóng được bằng Escape.
- Hiển thị code, bảng Markdown và công thức trong chat. Có màn lịch riêng đọc
  API theo ngày hiện có, kèm trạng thái xác thực, đang tải, trống, lỗi, buổi
  tạm ngưng và thời điểm lấy dữ liệu.
- Đã kiểm tra với API giả lập trên Chrome qua các cỡ 320, 390, 768 và 1366 px.
  Luồng khách, ghi nhớ 30 ngày, đăng nhập dự phòng và xác thực lại theo quy
  tắc mới thuộc đợt tích hợp backend.

Sau khi đối chiếu với ảnh mẫu người dùng chọn, trang đăng nhập dùng nền xanh ngọc
dịu và hai khối riêng. Logo cùng tên trường nằm trên khung giới thiệu bên trái,
form và trợ giúp ở bên phải. Trên điện thoại, nhận diện trường nằm ngay trên form.

Ảnh sau khi sửa: [đăng nhập laptop](ui-review-assets/uth-login-reference-desktop.jpg),
[đăng nhập mobile](ui-review-assets/uth-login-reference-mobile.jpg),
[chat học tập](ui-review-assets/frontend-chat-laptop.jpg) và
[lịch học mobile](ui-review-assets/frontend-schedule-mobile.jpg).

## Phạm vi kiểm tra

Đã đọc router, trang đăng nhập/chat, bộ hiển thị nội dung, thẻ lịch học, lớp API,
ngôn ngữ và CSS; đối chiếu phần chuẩn hóa lịch học ở backend. Đã thao tác trên
frontend thực tế qua trình duyệt tại các kích thước 1920×889, 1366×768,
768×1024 và 390×844; thêm 390×420 để kiểm tra vùng nhìn thấp.

API trong phiên kiểm tra được giả lập bằng tài khoản, hội thoại và lịch học minh
họa. Cách này kiểm tra được hiển thị, đổi ngôn ngữ, gửi lỗi và bàn phím; không
chứng minh kết nối Portal/Gemini thật, độ chính xác học vụ hoặc bàn phím ảo trên
thiết bị thật. Các ảnh bên dưới đều dùng dữ liệu minh họa.

`npm run build` và `npm run lint` đều đạt trên bản local sau khi rà soát. Đây chưa
phải đánh giá WCAG toàn diện, đo hiệu năng Lighthouse hay kiểm thử với người dùng.

## Những phần nên giữ

- Biểu mẫu có nhãn, tự điền tài khoản/mật khẩu, nút hiện mật khẩu và trạng thái
  đang đăng nhập; ô nhập trên điện thoại có chữ 16 px và chiều cao 48 px.
- Lịch sử đã có tìm theo tiêu đề, chia nhóm thời gian, ghim, đổi tên và xác nhận xóa.
- Hội thoại đã phân biệt người gửi, có sao chép, vùng thông báo `aria-live` và thử
  gửi lại. Các nền tảng này cần sửa hành vi và trình bày, không cần bỏ toàn bộ.
- Thẻ lịch học đã chia theo ngày; giao diện điện thoại ở 390 px không tràn ngang.
- CSS đã có `100dvh`, focus hiển thị và xử lý giảm chuyển động. Không coi những
  mục này là chức năng còn thiếu; cần kiểm tra lại sau khi đổi bố cục.

## Các vấn đề đã xác nhận

P1 là lỗi hoặc thiếu sót ảnh hưởng trực tiếp đến thao tác, hiểu dữ liệu hoặc đọc
nội dung. P2 là chất lượng bố cục và khả năng bảo trì cần hoàn thiện trong đợt sửa.

| Mức | Vấn đề | Bằng chứng và tác động | Hướng sửa |
| --- | --- | --- | --- |
| P1 | Đổi ngôn ngữ làm đổi hội thoại đang mở | Đang ở “Ôn tập cơ sở dữ liệu”, chuyển VI sang EN thì mở lại hội thoại ghim đầu tiên. Effect khởi tạo phụ thuộc callback thay đổi theo ngôn ngữ (`Chat.jsx:120–170`). | Tách tải dữ liệu khỏi đổi nhãn giao diện; giữ hội thoại, tin nhắn và bản nháp khi chuyển ngôn ngữ. |
| P1 | Gửi lỗi vẫn hiện đang xử lý | Khi API trả 503, đã có nút “Thử gửi lại” nhưng tin người dùng vẫn ghi “Đang tìm câu trả lời…”. Nhánh catch không cập nhật tin pending đã tồn tại (`Chat.jsx:221–278`). | Dùng trạng thái gửi rõ ràng, kết thúc pending ở mọi nhánh; giữ nội dung để sửa/gửi lại và tránh nhân đôi. |
| P1 | Code, bảng và công thức chưa hiển thị đúng | SQL có dấu ``` nguyên văn; bảng vẫn là các dòng dấu `\|`; công thức LaTeX hiện dưới dạng mã. Renderer chỉ tách dòng và xử lý một số mẫu inline (`MessageContent.jsx:3–35`). | Hỗ trợ Markdown có cấu trúc, bảng, code block và công thức trong phạm vi công bố; giữ xử lý HTML/link an toàn. |
| P1 | Chữ lịch học quá nhỏ | Trên laptop: tên môn 11 px, phòng 9 px, trạng thái 8 px, tổng số buổi 10 px. Nội dung chat trên điện thoại là 12 px. | Tăng cỡ chữ và khoảng dòng; ưu tiên môn, giờ, phòng; không thu nhỏ toàn bộ nội dung để nhét vừa màn hình. |
| P1 | Một số chữ thiếu tương phản | Các cặp màu đo được ở bảng bên dưới thấp hơn 4,5:1 cho chữ thường. | Sửa token chữ phụ, màu bong bóng và nền; kiểm tra cả hover, focus, disabled có liên quan. |
| P1 | Trạng thái lịch chưa phân biệt đúng | Với payload minh họa có `status`, “Bình thường” và “Tạm ngưng” đều cùng màu hồng/đỏ; tổng đếm cả ba dòng thành ba buổi học. | Dùng nhãn và kiểu riêng theo trạng thái; tách số buổi học thực sự và buổi hủy/tạm ngưng theo ADR-008. |
| P1 | Bàn phím thoát khỏi hộp thoại/menu di động | Trong hộp thoại đổi tên, Tab qua các nút đưa focus ra ngoài dialog. Khi menu điện thoại mở, Tab từ nút mở menu đi đến nút đổi ngôn ngữ ở nền phía sau. | Quản lý focus, giữ Tab trong lớp modal, vô hiệu hóa nền và trả focus về nút mở khi đóng. |
| P1 | Giao diện xác thực chưa theo yêu cầu đã chốt | Chưa có ghi nhớ 30 ngày, dùng khách, trợ giúp đăng nhập, biểu mẫu xác thực lại bằng mật khẩu mới nhập và xác nhận đồng bộ mật khẩu. | Thiết kế và triển khai cùng hợp đồng trạng thái auth mới; không thêm nhãn thành công dựa trên dữ liệu cũ. |
| P1 | Thiếu ngữ cảnh dữ liệu và lối tra cứu trực tiếp | Thẻ chỉ ghi “Lịch học”, chưa có phạm vi truy vấn, lần lấy dữ liệu và điều khiển tuần/ngày. Router chỉ có login/chat (`App.jsx`). | Có màn xem dữ liệu trực tiếp, phạm vi thời gian và nguồn; thao tác lịch không phụ thuộc AI. |
| P2 | Login chưa cân đối giữa các màn hình | 1366×768 có cuộn và thẻ giới thiệu bị khuất ở đáy; 768×1024 vẫn hai cột khiến nội dung bên trái quá hẹp. | Rút gọn giới thiệu; đổi sang một cột sớm hơn theo độ rộng nội dung; giữ biểu mẫu là trọng tâm. |
| P2 | Vùng nhìn thấp đẩy ô nhập xuống dưới | 390×420: trang cao 480 px; đáy textarea ở 425 px. `min-height:480px` thắng chiều cao vùng nhìn. | Điều chỉnh chiều cao tối thiểu và vùng cuộn; kiểm tra lại khi bàn phím ảo mở trên thiết bị thật. |
| P2 | Nhận diện và câu chữ gây hiểu nhầm | Logo trường nổi bật, “Cổng hỗ trợ sinh viên”, “© UTH”; thông báo yêu cầu người dùng “kiểm tra backend”; mô tả lưu mật khẩu trong DB. | Nêu rõ dự án sinh viên độc lập, dùng tên ứng dụng nhất quán; viết thông báo bằng hành động người dùng có thể thực hiện. |
| P2 | CSS và trang chat khó sửa nhất quán | `index.css` có hai cụm `:root`, lớp màu mới ghi đè lớp cũ; `Chat.jsx` gộp dữ liệu, menu, modal và nhiều trạng thái. | Gom token, bỏ override dư sau đối chiếu, tách thành phần và state theo nhiệm vụ. |
| P2 | Tài nguyên nhận diện nặng | Logo nhập vào bundle khoảng 443 KB; favicon trỏ tới PNG khoảng 4,07 MB (`index.html:5`). | Chuẩn bị favicon và logo đúng kích thước sử dụng, tối ưu tải và đồng bộ theme-color. |

Phần trạng thái lịch cần sửa cả hai phía: `RichUI.jsx:41` đang đếm `rows.length`,
`RichUI.jsx:59` dùng chung lớp trạng thái; `server/services/chatbot.py:58` hiện chưa
giữ trường trạng thái trong dữ liệu chuẩn hóa. Màu trạng thái trong phiên thử là
bằng chứng renderer với payload đại diện, không phải bằng chứng Portal thật đã
trả đầy đủ trường này.

### Tương phản chữ đo được

Các giá trị được tính từ màu CSS thực tế trên trình duyệt theo độ chói tương đối
sRGB. Đây là các mẫu có nền màu đặc; không suy rộng thành kết quả cho toàn ứng dụng.

| Thành phần | Màu chữ và nền | Tỷ lệ xấp xỉ | Cỡ chữ khi kiểm tra |
| --- | --- | --- | --- |
| Phòng học | `#809394` trên `#ffffff` | 3,22:1 | 9 px |
| Tổng số buổi học | `#7e9293` trên `#f6fbfa` | 3,13:1 | 10 px |
| Nội dung tin người dùng | `#ffffff` trên `#078b8d` | 4,13:1 | 14 px desktop, 12 px mobile |
| Hướng dẫn dưới ô nhập | `#809394` trên `#e5f5f4` | 2,87:1 | 9 px desktop |
| Thời gian tin nhắn | `#99a5b4` trên `#e5f5f4` | 2,23:1 | 10 px desktop |

WCAG yêu cầu tối thiểu 4,5:1 cho chữ thường và 3:1 cho chữ lớn; cỡ chữ không có
một mức tối thiểu chung do WCAG quy định. Cỡ chữ trong kế hoạch bên dưới là lựa
chọn thiết kế để đọc thoải mái, cần kiểm tra cùng nội dung thật.
[Giải thích tiêu chí tương phản của W3C](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html).

### Ảnh đối chiếu hiện trạng

Login trên laptop có cuộn dọc và phần giới thiệu chiếm nhiều diện tích:

![Login hiện tại ở 1366×768](ui-review-assets/login-laptop.jpg)

Nội dung học tập chưa hiển thị đúng code, bảng và công thức:

![Nội dung học tập với dữ liệu minh họa](ui-review-assets/chat-learning-format.jpg)

Tin thất bại còn giữ trạng thái đang xử lý:

![Trạng thái gửi lỗi chưa nhất quán](ui-review-assets/chat-send-error.jpg)

Lịch học trên điện thoại vừa chiều ngang nhưng chữ phụ quá nhỏ:

![Lịch học minh họa ở 390×844](ui-review-assets/chat-mobile.jpg)

Các góc nhìn bổ sung: [login màn hình lớn](ui-review-assets/login-desktop.jpg),
[login tablet](ui-review-assets/login-tablet.jpg),
[login điện thoại](ui-review-assets/login-mobile.jpg),
[chat laptop](ui-review-assets/chat-laptop.jpg).

## Cấu trúc giao diện đề xuất

Giữ chat làm nơi hỏi và học, đồng thời tạo lối vào trực tiếp cho thông tin có cấu
trúc. Sinh viên không cần nhớ câu lệnh hoặc chờ AI chỉ để đổi tuần lịch học.
Không bổ sung lịch cá nhân riêng thay Portal, không tự động đăng ký môn hay thanh
toán thay sinh viên.

| Khu vực chính | Nội dung | Cách thể hiện |
| --- | --- | --- |
| Trò chuyện | Hỏi bài, giải thích, bài tập, tóm tắt văn bản, hỏi học vụ và yêu cầu tra cứu | Màn khởi đầu có ví dụ gắn với việc học; lịch sử nằm trong khu vực này. |
| Việc học của tôi | Lịch học; sau khi kiểm chứng nguồn thì bổ sung lịch thi, điểm/GPA, học phần và tiến độ; học phí là mục phụ | Chọn mục và kỳ/ngày trực tiếp; chỉ mở khả năng có dữ liệu thực tế. |
| Tài liệu UTH | Tìm và đọc tài liệu công khai đã chọn lọc | Có nguồn, ngày hiệu lực và phạm vi khóa/chương trình khi xác định được. |
| Tài khoản | Phiên app, trạng thái Portal, xác thực lại, đăng xuất, ngôn ngữ | Đặt ở vị trí ổn định; không giấu hành động cần làm sau khi Portal hết phiên. |

Desktop dùng thanh điều hướng gọn bên trái, vùng nội dung ở giữa. Lịch sử hội
thoại không chiếm vai trò của toàn bộ thanh điều hướng ứng dụng. Mobile dùng
header ngắn và drawer có quản lý focus; chỉ hiện điều khiển phù hợp màn đang xem.
Chưa cần thêm nhiều thanh điều hướng cố định quanh bàn phím.

Các khu vực trên là phương án thiết kế, không phải cam kết đã có API. Không đưa
một lưới dashboard chứa số GPA, tín chỉ hay học phí giả lên màn khởi đầu. Mục chưa
đủ dữ liệu giữ trong kế hoạch phát triển, không biến thành nút hoạt động giả.

## Hướng thiết kế hình ảnh

Giữ màu xanh ngọc làm màu nhấn có thể kế thừa, giảm diện tích nền bão hòa. Dùng
nền sáng trung tính, chữ đậm rõ, khoảng trống vừa đủ và đường phân cách nhẹ.
Logo gọn ở khu vực nhận diện; tên “UTH Chatbot” và dòng “Dự án sinh viên hỗ trợ
học tập tại UTH” giúp xác định đúng chủ thể. Tránh cách ghi khiến ứng dụng giống
cổng chính thức do trường vận hành.

| Thành phần | Mục tiêu thiết kế ban đầu |
| --- | --- |
| Nội dung chat và học tập | 15–16 px cả desktop/mobile, khoảng dòng 1,6–1,75; đoạn văn có chiều rộng đọc thoải mái. |
| Nhãn, thời gian, thông tin phụ | Thường 12–14 px; giờ học/phòng học cần đọc nhanh nên ưu tiên khoảng 14 px. |
| Tiêu đề | Khoảng 20–28 px cho trang; phân cấp rõ, không dùng quá nhiều dòng chữ in hoa nhỏ. |
| Khoảng cách | Dùng thang nhất quán như 4/8/12/16/24/32; tránh mỗi thành phần một giá trị tùy ý. |
| Nút và ô nhập | Vùng chạm chính khoảng 44–48 px; phân biệt primary, secondary và thao tác nguy hiểm. |
| Trạng thái | Bình thường trung tính/xanh; cảnh báo vàng; lỗi đỏ; luôn có nhãn chữ, không dựa riêng vào màu. |
| Thẻ dữ liệu | Tiêu đề, phạm vi truy vấn, nội dung, trạng thái nguồn/lần cập nhật và hành động liên quan. |

Mục tiêu vùng chạm 44–48 px là lựa chọn cho sản phẩm. WCAG 2.2 AA quy định
24×24 CSS px hoặc các ngoại lệ về khoảng cách; không gọi 44 px là mức AA bắt buộc.
[Giải thích kích thước mục tiêu của W3C](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).

## Luồng và trạng thái cần thiết kế đầy đủ

### Đăng nhập và xác thực Portal

Form gồm MSSV, mật khẩu, hiện/ẩn mật khẩu, “Ghi nhớ đăng nhập 30 ngày” mặc định
không chọn, “Đăng nhập”, “Dùng với tư cách khách” và “Không đăng nhập được?”.
Trang giới thiệu chỉ cần giải thích ích lợi, giới hạn khách và tính độc lập của
dự án. Nội dung kỹ thuật về cơ sở dữ liệu không đặt trong hành trình đăng nhập.

| Tình huống | Giao diện cần thể hiện |
| --- | --- |
| Đang xác thực | Trạng thái chờ rõ; chống gửi lặp; hết thời gian chờ có cách thử lại. |
| Sai thông tin Portal | Lỗi gắn biểu mẫu, giữ MSSV, cho sửa mật khẩu; không mô tả là sự cố dịch vụ. |
| Portal lỗi, đủ điều kiện dự phòng | Cho vào app theo ADR-001/003; banner nói dữ liệu Portal hiện chưa truy cập được, có hành động xác thực lại. |
| Portal lỗi, không đủ điều kiện dự phòng | Giải thích và cung cấp dùng khách/thử lại; không tự tạo trạng thái sinh viên đã xác minh. |
| Khách mở dữ liệu cá nhân | Giải thích cần đăng nhập/xác thực và đưa hành động tại chỗ; không hiển thị bảng trống như thể không có dữ liệu. |
| Phiên Portal hết nhưng phiên app còn | Giữ quyền app hợp lệ; yêu cầu nhập lại mật khẩu Portal cho chức năng cần Portal. |
| Xác thực lại thành công, mật khẩu khác | Hiện xác nhận đồng bộ mật khẩu và hệ quả khi từ chối theo ADR-004; không đổi âm thầm. |
| Phiên app hết hạn | Thông báo cần đăng nhập lại, không đổ lỗi cho AI hay làm mất bản nháp không cần thiết. |
| Khách chuyển sang tài khoản | Hỏi có nhập lịch sử tạm vào tài khoản không, không gộp tự động. |

Không đặt mọi mốc 8 giờ/30 phút/30 ngày/7 ngày thành thông báo thường trực.
Hiển thị 30 ngày ngay cạnh tùy chọn ghi nhớ, giải thích các giới hạn còn lại ở
trợ giúp và khi chúng ảnh hưởng đến thao tác. Chi tiết hết hạn do backend quyết
định; frontend không tự suy đoán quyền từ một nhãn “đã xác thực”.

### Hội thoại và nội dung học tập

- Màn bắt đầu gợi ý “Giải thích một khái niệm”, “Hướng dẫn bài tập”, “Tạo câu hỏi
  ôn tập”, “Tóm tắt đoạn văn”, cùng lối tra cứu lịch. Không lấy giới thiệu trường
  hoặc hỏi lại hồ sơ làm nội dung chính của trợ lý học tập.
- Ô nhập tự giãn theo dòng, có giới hạn hợp lý rồi cuộn bên trong. Enter gửi,
  Shift+Enter xuống dòng, giữ hỗ trợ bộ gõ; mobile kiểm tra thao tác gửi riêng.
- Tách gửi thành công, đang chờ, thất bại và thử lại. Không dùng duy nhất dòng
  “Đang tìm câu trả lời” cho cả gọi Portal và xử lý học tập bằng AI.
- Giữ bản nháp khi đang chờ nếu có thể; không khóa việc đọc lịch sử. Nếu cho đổi
  hội thoại trong lúc chờ, phản hồi phải gắn đúng conversation, không chèn nhầm.
- Chỉ có nút dừng khi thực sự có cơ chế hủy phù hợp. Request cần thời gian chờ,
  lỗi hạn mức AI cần thông báo và đường tiếp tục các chức năng không cần AI.
- Dùng renderer Markdown an toàn; hỗ trợ code block có nút sao chép, danh sách,
  bảng cuộn trong vùng riêng và công thức. Không bật HTML thô không được kiểm soát.
- Tin dài có phân cấp nội dung; nguồn học vụ có tên và đoạn liên quan/phạm vi áp
  dụng. Phân biệt câu trả lời có căn cứ từ tài liệu và lời giải thích học tập.
- Khi người dùng đang đọc phía trên, không kéo họ xuống cuối ở mọi cập nhật;
  hiện chỉ báo tin mới. Gửi tin của chính người dùng có thể đưa về cuối phù hợp.
- Đổi ngôn ngữ chỉ đổi giao diện; không tự dịch hoặc mở hội thoại khác. Nội dung
  lịch sử giữ ngôn ngữ đã lưu. Đổi ngôn ngữ trả lời AI phải là yêu cầu riêng rõ ràng.

### Lịch học và các dữ liệu cá nhân

Làm lịch học trước: nút tuần trước/tuần sau/tuần này, chọn ngày hoặc tuần,
phạm vi ngày rõ, múi giờ Việt Nam, nguồn và lần lấy dữ liệu thành công. Mobile
ưu tiên danh sách theo ngày; desktop có thể dùng danh sách hoặc bảng phù hợp
dữ liệu thực tế. Chưa cần lịch dạng lưới phức tạp nếu tên môn dài làm khó đọc.

| Trạng thái dữ liệu | Nội dung cần thấy |
| --- | --- |
| Đang tải | Giữ phạm vi đang chọn, có trạng thái chờ; không hiện “không có lịch”. |
| Có dữ liệu | Giờ, môn, phòng và trạng thái dễ quét; các trường khác chỉ hiện nếu nguồn có. |
| Không có dữ liệu | Nêu rõ “Không có lịch học trong tuần …”; phân biệt với lỗi lấy dữ liệu. |
| Thiếu một trường | Ghi “Chưa có thông tin phòng” hoặc nhãn tương ứng; không tự điền. |
| Portal lỗi/hết phiên | Lỗi có hành động thử lại/xác thực; không ghi thành lịch trống. |
| Có dữ liệu cũ được phép lưu | Chỉ dùng nếu cơ chế lưu đã được quyết định và triển khai; có nhãn thời điểm/độ cũ, không trình bày là dữ liệu mới. |
| Buổi hủy/tạm ngưng | Nhãn rõ, vẫn giữ thông tin, tách khỏi số buổi học bình thường theo quy tắc nguồn. |

Lịch thi có màn và nguồn riêng. Điểm/GPA cần học kỳ và phân biệt kết quả Portal
với giả định; học phí có đơn vị tiền/kỳ và lối đến Portal chính thức. Học phần và
tiến độ cần đúng chương trình; không biến gợi ý của AI thành xác nhận của trường.
Các mẫu giao diện này chỉ triển khai đầy đủ sau khi kiểm chứng nguồn tương ứng.

### Bàn phím và thông báo

Modal và drawer dạng modal cần đưa focus vào bên trong khi mở, giữ Tab/Shift+Tab
trong vùng, hỗ trợ Escape, ngăn tương tác nền và trả focus về chỗ mở khi đóng.
Drawer ẩn trên mobile không được tiếp tục nằm trong thứ tự Tab. Đây là hành vi
theo [mẫu dialog modal của W3C](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).

Lỗi quan trọng của đăng nhập/Portal cần thông báo trong ngữ cảnh và tồn tại đủ
để đọc/thao tác; toast ngắn phù hợp với “Đã sao chép” hơn là yêu cầu xác thực.
Lỗi trường nhập liên kết qua mô tả truy cập được; không đánh cả MSSV và mật khẩu
là sai khi chỉ có lỗi mạng. Khi đổi trang cần tiêu đề và vị trí focus phù hợp.

## Kế hoạch thực hiện

Các bước UI dưới đây phối hợp với các đợt backend trong
[kế hoạch triển khai](IMPLEMENTATION_PLAN.vi.md), không thay đổi thứ tự nghiệp vụ.

| Bước | Công việc | Điều kiện xong |
| --- | --- | --- |
| UI-0 Sửa lỗi trên nền hiện có | Đổi ngôn ngữ không đổi hội thoại; pending chuyển sang failed đúng; focus modal/drawer; sửa chữ quá nhỏ và các cặp màu đã đo. | Tái hiện các kịch bản lỗi cũ không còn lỗi; không mất bản nháp hoặc gửi lặp. |
| UI-1 Chốt bố cục và hệ thống thành phần | Wireframe login, chat, lịch học ở desktop/mobile; token màu/chữ/khoảng cách; mẫu Button, Input, Alert, Dialog, Drawer, DataState. | Luồng chính rõ trước khi làm chi tiết; một bộ token, các trạng thái tương tác thống nhất. |
| UI-2 Hoàn thiện xác thực | Login/khách/ghi nhớ/trợ giúp, banner dự phòng, xác thực lại và xác nhận đồng bộ mật khẩu. | Đáp ứng ma trận auth ở trên bằng trạng thái backend thật; phối hợp đợt 1. |
| UI-3 Hoàn thiện chat để học tập | Renderer, composer, gợi ý học, nguồn, gửi lại, chờ/hạn mức, cuộn và điều hướng lịch sử. | Code/bảng/công thức đọc được trên mobile; câu trả lời gắn đúng hội thoại; lỗi không làm kẹt UI. |
| UI-4 Tra cứu trực tiếp | Lịch học trước; các tab khác lần lượt theo nguồn đã kiểm chứng; tài liệu công khai theo kho được chọn lọc. | Điều khiển lịch không gọi AI; dữ liệu, phạm vi, nguồn và các trạng thái rỗng/lỗi đúng; phối hợp đợt 2–4. |
| UI-5 Kiểm tra hoàn thiện | Responsive, bàn phím, đọc nội dung dài, mạng chậm, dữ liệu thiếu, ảnh/tài nguyên, đánh giá sử dụng. | Đạt các tiêu chí dưới đây; ghi riêng kết quả giả lập và kết nối thật. |

Không dồn toàn bộ thay đổi vào `Chat.jsx`. Sau khi có token và mẫu trạng thái,
tách app shell/điều hướng, danh sách hội thoại, composer, message, thẻ dữ liệu,
dialog và hook quản lý dữ liệu. Giữ một nguồn sự thật cho phiên app và Portal;
không sao chép nhiều boolean rời rạc để dựng trạng thái.

Hợp đồng API cần mô tả được lỗi app/Portal/AI khác nhau, phạm vi truy vấn,
trạng thái nguồn, thời điểm lấy dữ liệu và trường dữ liệu thiếu. Đây là phụ
thuộc thực sự của UX; CSS không thể thay thế các thông tin đó.

## Tiêu chí kiểm tra sau khi sửa

- Thử 320/390 px, tablet khoảng 768 px, laptop 1366×768 và màn lớn; không tràn
  ngang toàn trang. Bảng/code rộng được cuộn trong vùng có chỉ dẫn phù hợp.
- Thử mức zoom 200%, chữ Việt có dấu, tiêu đề/môn học dài, danh sách dài; vùng
  nội dung không đè nút và không mất hành động chính. Kiểm tra reflow khi zoom lớn.
- Trên điện thoại thật, mở bàn phím, nhập nhiều dòng và đổi hướng màn hình:
  ô nhập/nút gửi nhìn thấy, không bị khóa bởi chiều cao tối thiểu.
- Chỉ dùng bàn phím đi qua đăng nhập, điều hướng, menu và modal; focus thấy rõ,
  không lọt ra nền modal, không đi vào drawer ẩn và quay lại hợp lý khi đóng.
- Các cặp chữ thông thường đạt 4,5:1; trạng thái có nhãn chữ và vùng chạm được
  đo. Kiểm tra thông báo bằng công cụ hỗ trợ đọc khi hoàn thiện tương tác.
- Thử sai mật khẩu, Portal lỗi, AI hết hạn mức, mạng chậm/mất mạng, app hết phiên
  và Portal hết phiên; mỗi tình huống có đường tiếp tục đúng quyền.
- Thử gửi lỗi rồi gửi lại; đổi ngôn ngữ; đổi/tải lại hội thoại; gửi trong lúc có
  phản hồi chậm. Không gắn nhầm, nhân đôi hoặc giữ trạng thái chờ vô hạn.
- Thử lịch rỗng, thiếu phòng, môn dài, buổi hủy, đổi tuần và ranh giới ngày/tuần
  Việt Nam; không coi lỗi là rỗng, không đếm buổi hủy vào số buổi bình thường.
- Thử nội dung học có code, bảng, công thức, link và chuỗi giống HTML/script;
  nội dung hiển thị đúng, không chạy nội dung không tin cậy.
- Build/lint đạt; thêm kiểm thử hồi quy cho lỗi tương tác và trạng thái dữ liệu
  quan trọng, kết hợp thao tác trình duyệt. Không lấy build thành công làm bằng
  chứng UX đã đạt.

Khi các luồng chính chạy được, có thể mời một nhóm nhỏ sinh viên tự nguyện thử
các việc cụ thể như xem lịch tuần sau, tìm phòng, hỏi bài và xử lý Portal lỗi.
Ghi tỷ lệ hoàn thành, chỗ hiểu nhầm và số bước cần trợ giúp để ưu tiên vòng sửa
tiếp theo; việc này không cần API hoặc tài nguyên chính thức của trường.
