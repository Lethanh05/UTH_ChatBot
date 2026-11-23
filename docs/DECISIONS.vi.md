# Nhật ký quyết định dự án UTH Chatbot

Tài liệu lưu các quyết định đã thống nhất trong quá trình thảo luận và phát triển,
làm căn cứ triển khai, kiểm thử và để sinh viên tham khảo khi tự viết báo cáo.
Một quyết định được chấp thuận không đồng nghĩa chức năng đã được triển khai.

Thứ tự sửa code và tiêu chí kiểm tra nằm trong
[Kế hoạch cải thiện UTH Chatbot](IMPLEMENTATION_PLAN.vi.md).

## Bối cảnh và phạm vi đã thống nhất

- Ngày ghi nhận: 20/11/2026, theo múi giờ Việt Nam.
- Phát triển tiếp trên bản dự án local, kế thừa mã nguồn hiện có và cải thiện từng
  nghiệp vụ; không xây lại toàn bộ từ đầu.
- Mục tiêu là trợ lý đồng hành trong quá trình học của sinh viên UTH, với việc học
  làm trọng tâm. Từng chức năng được xác định theo nhu cầu và nguồn dữ liệu có thật.
- Đây là dự án sinh viên độc lập, không phải hệ thống được nhà trường triển khai.
  Không giả định trường sẽ cung cấp API, quyền truy cập hay tài nguyên nội bộ.
- Lịch học và dữ liệu học tập cá nhân phải dựa vào Portal và khả năng thực tế của
  Portal. Không thay luồng này bằng yêu cầu sinh viên tự nhập hoặc tải lịch lên.
- Sinh viên tự thực hiện phần báo cáo; công việc hỗ trợ tập trung vào thực hành,
  đồng thời lưu lại lý do thiết kế và bằng chứng triển khai để tham khảo.
- Người dùng đã chọn ưu tiên API AI miễn phí. Chưa có quyết định sử dụng dịch vụ
  trả phí; cần chọn model, công cụ và luồng dữ liệu phù hợp với điều kiện miễn phí.

## ADR-001 — Đăng nhập ưu tiên Portal, có đăng nhập dự phòng

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai tại thời điểm ghi nhận:** Chưa triển khai luồng mới; mới
thống nhất thiết kế. Cần sửa mã nguồn và kiểm thử trước khi công bố chức năng đã có.

### Vấn đề cần giải quyết

Ứng dụng cần xác thực sinh viên với Portal ngay khi đăng nhập, đồng thời duy trì
khả năng sử dụng ứng dụng khi Portal gặp sự cố. Cần tránh việc lỗi kết nối trở thành
cách bỏ qua kiểm tra mật khẩu hoặc nhận nhầm danh tính sinh viên.

Trong mã nguồn được khảo sát, tài khoản chatbot đang được tự tạo nếu MSSV chưa tồn
tại; xác thực Portal là bước riêng và sử dụng lại mật khẩu đã lưu. Thiết kế mới
thay đổi hành vi này.

### Quy tắc đăng nhập

| Tình huống | Hành vi đã thống nhất |
| --- | --- |
| Portal xác thực tài khoản, mật khẩu thành công | Cho đăng nhập; tạo hoặc cập nhật tài khoản app tương ứng, cập nhật thông tin lấy được và thiết lập phiên Portal. |
| Portal xác nhận sai tài khoản hoặc mật khẩu | Báo thông tin đăng nhập không hợp lệ; không chuyển sang đăng nhập dự phòng. |
| Portal không truy cập được hoặc phản hồi không đủ để kết luận xác thực | Với tài khoản app đã tồn tại, kiểm tra mật khẩu dự phòng đã lưu. Chỉ cho đăng nhập khi mật khẩu khớp và đáp ứng chính sách thời hạn dự phòng. |
| Portal lỗi và mật khẩu app không khớp | Không cho truy cập tài khoản app. |
| Người dùng lần đầu và Portal đang lỗi | Chỉ cung cấp phiên tạm cho các chức năng chung; chưa xác nhận danh tính sinh viên, không chiếm giữ MSSV hoặc truy cập tài khoản/lịch sử của người khác. |
| Người dùng xác thực lại Portal thành công | Cập nhật trạng thái kết nối và mở lại chức năng cần Portal; xử lý đồng bộ mật khẩu nếu có khác biệt. |

Thông báo khi đăng nhập dự phòng phải thể hiện đúng ý nghĩa: đã vào được ứng dụng,
nhưng chưa kết nối/xác thực lại được Portal ở thời điểm hiện tại.

### Xác thực lại và đồng bộ mật khẩu

1. Sinh viên có thể chủ động xác thực lại sau khi đã đăng nhập app bằng phương án
   dự phòng; cần nhập thông tin Portal chính xác.
2. Tài khoản Portal được xác thực phải tương ứng với MSSV của tài khoản app đang
   xử lý; không dùng thao tác này để chuyển danh tính tài khoản sang sinh viên khác.
3. Chỉ coi mật khẩu vừa nhập là hợp lệ sau khi kiểm tra thực sự với Portal.
4. Nếu mật khẩu vừa xác thực khác mật khẩu dự phòng của app, phải hiển thị yêu cầu
   xác nhận trước khi cập nhật mật khẩu app theo Portal.
5. Chỉ cập nhật khi người dùng đồng ý; không đổi mật khẩu trên hệ thống Portal.
6. Sau khi cập nhật, làm mới phiên đăng nhập của app và thông báo kết quả.

Ví dụ thông báo dự kiến:

> Xác thực Portal thành công. Mật khẩu Portal khác mật khẩu đăng nhập dự phòng của
> ứng dụng. Bạn có muốn cập nhật mật khẩu ứng dụng theo mật khẩu Portal vừa xác
> thực không?

Ví dụ nghiệp vụ: app đang ghi nhận mật khẩu A; sinh viên xác thực thành công với
Portal bằng mật khẩu B; sau khi xác nhận, mật khẩu dự phòng của app được cập nhật
thành B. Đây là đồng bộ phía app sau xác thực, không phải đổi mật khẩu Portal.

### Trạng thái và lưu trữ

- Tách biệt việc tài khoản đã từng được Portal xác minh với việc phiên hiện tại
  có đang kết nối được Portal hay không. Một cờ `portal_verified` duy nhất chưa đủ
  mô tả đầy đủ hai trạng thái này.
- Portal gặp sự cố không làm mất sự kiện xác minh trước đó; cũng không có nghĩa
  ứng dụng hiện truy xuất được dữ liệu mới từ Portal.
- Dữ liệu đã lấy trước đó, nếu được lưu và hiển thị lại, phải có thời điểm cập nhật;
  không thể hiện như dữ liệu vừa lấy thành công.
- Mật khẩu dự phòng của app lưu dưới dạng băm một chiều phù hợp để kiểm tra mật
  khẩu, thay cho lưu mật khẩu app có thể giải mã như mã nguồn hiện tại.
- Ưu tiên sử dụng phiên/token Portal sau đăng nhập; hết phiên thì yêu cầu xác thực
  lại. Không lấy nhu cầu truy cập Portal làm lý do để lưu mật khẩu app có thể giải mã.
- AI không tham gia quyết định xác thực tài khoản hoặc cấp quyền truy cập.

### Điểm kỹ thuật cần sửa trước khi sử dụng luồng mới

Trong `server/services/portal_client.py`, `get_portal_token` hiện có thể trả token
đã lưu theo username mà không kiểm tra lại mật khẩu mới được truyền vào. Token cũ
có thể phục vụ yêu cầu dữ liệu trong một phiên hợp lệ, nhưng không chứng minh mật
khẩu mới là đúng. Đăng nhập, xác thực lại và đồng bộ mật khẩu phải có đường kiểm tra
thông tin mới với Portal, tách khỏi việc tái sử dụng token.

Việc phân loại lỗi phải phân biệt kết luận sai thông tin đăng nhập với lỗi mạng,
timeout, lỗi dịch vụ và phản hồi không xác định. Không đánh đồng mọi lỗi Portal
với sai mật khẩu hoặc mặc định cho đăng nhập.

### Lý do lựa chọn và giới hạn

- Ưu tiên xác thực với nguồn dữ liệu sinh viên mà dự án thực sự sử dụng.
- Duy trì khả năng sử dụng các chức năng app khi Portal gặp sự cố mà vẫn kiểm tra
  được thông tin đăng nhập app đã lưu.
- Giảm việc sinh viên phải quản lý hai mật khẩu khác nhau bằng đồng bộ có xác nhận.
- Khi mất kết nối, app không biết ngay mật khẩu Portal đã bị đổi hoặc tài khoản
  Portal đã bị thu hồi. Vì vậy cần giới hạn thời gian đăng nhập dự phòng kể từ lần
  xác thực Portal thành công gần nhất.

### Những điểm còn cần chốt

- Thời hạn và cơ chế dọn dữ liệu phiên khách phía server, theo ADR-006.
- Cách chuyển đổi các tài khoản cũ đã tạo trong app nhưng chưa từng xác thực Portal.
- Thời hạn lưu token Portal và cách xử lý phiên hết hạn hoặc bị thu hồi.
- Cơ chế làm mới/thu hồi các phiên app cũ sau khi cập nhật mật khẩu.

Thời hạn đăng nhập dự phòng đã được chốt là 7 ngày, theo cách tính và các giới hạn
được nêu tại ADR-003.

Cách xử lý khi người dùng từ chối đồng bộ mật khẩu đã được chốt tại ADR-004.

Quyền sử dụng và quy tắc hỏi trước khi chuyển hội thoại khách sang tài khoản đã
được chốt tại ADR-006; thời hạn dọn dữ liệu tạm phía server vẫn cần xác định.

### Các tình huống cần kiểm thử khi triển khai

- Đăng nhập Portal đúng, sai mật khẩu và Portal không truy cập được là các nhánh
  độc lập, có kết quả và thông báo đúng.
- Khi Portal lỗi, chỉ mật khẩu app khớp mới mở được tài khoản app đã tồn tại.
- Người dùng lần đầu trong thời gian Portal lỗi không thể nhận danh tính, chiếm
  giữ MSSV hoặc xem lịch sử của một tài khoản sinh viên khác.
- Xác thực lại yêu cầu mật khẩu Portal mới thực sự đúng, kể cả khi có token được
  lưu trước đó cho cùng MSSV.
- Xác thực lại bằng MSSV khác không chuyển danh tính tài khoản đang sử dụng.
- Mật khẩu app chỉ thay đổi sau xác thực Portal thành công và xác nhận đồng bộ.
- Lỗi Portal hoặc lỗi đọc hồ sơ không bị diễn giải thành thông tin sinh viên
  không có thật; trạng thái xác thực và trạng thái truy xuất hồ sơ được xử lý rõ.
- Thời hạn đăng nhập dự phòng và vòng đời phiên được kiểm thử sau khi chính sách
  cụ thể được chốt.

### Tài liệu tham khảo đã dùng trong thảo luận

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html):
  nguyên tắc lưu mật khẩu bằng hàm băm phù hợp.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html):
  xác thực lại khi thay đổi thông tin nhạy cảm và quản lý phiên liên quan.

Các tài liệu trên hỗ trợ nguyên tắc bảo mật. Luồng kết hợp Portal và đăng nhập dự
phòng là quyết định thiết kế riêng của dự án, không phải một luồng do OWASP quy định.

## ADR-002 — Ghi nhớ đăng nhập trên thiết bị là tùy chọn, mặc định tắt

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai tại thời điểm ghi nhận:** Chưa triển khai; mới thống nhất
hành vi. Thời hạn cụ thể của các loại phiên đã được chốt tại ADR-003.

### Quy tắc đã thống nhất

- Màn hình đăng nhập có tùy chọn **Ghi nhớ đăng nhập trên thiết bị này**.
- Tùy chọn mặc định tắt; người dùng chủ động bật nếu muốn duy trì đăng nhập trên
  thiết bị đang sử dụng.
- Không chọn: phiên app phục vụ lần sử dụng trình duyệt hiện tại, không chủ đích
  duy trì đăng nhập qua các lần mở lại trình duyệt.
- Có chọn: người dùng có thể mở lại trình duyệt và tiếp tục vào app trong thời hạn
  30 ngày đã được chốt tại ADR-003, với các điều kiện về căn cứ cấp phiên tại đó.
- Ghi nhớ đăng nhập app không đồng nghĩa phiên Portal còn hiệu lực, không bỏ qua
  xác thực Portal và không đồng nghĩa ghi nhớ mật khẩu Portal dạng có thể giải mã.
- Khi Portal hết phiên, app vẫn giữ hội thoại đang mở; yêu cầu xác thực lại khi cần
  truy xuất dữ liệu Portal, thay vì mặc định đăng xuất người dùng khỏi app.
- Khi bấm đăng xuất, kết thúc phiên app trên thiết bị đó và dọn thông tin phiên
  liên quan. Cơ chế cụ thể phía trình duyệt và backend sẽ được thiết kế khi triển khai.

### Ba thời hạn cần tách biệt

| Loại | Ý nghĩa | Trạng thái chốt thời hạn |
| --- | --- | --- |
| Phiên đăng nhập app | Thời gian tiếp tục truy cập tài khoản và chức năng của app; phân biệt trường hợp có/không ghi nhớ. | Không ghi nhớ: tối đa 8 giờ, hết phiên sau 30 phút không hoạt động. Có ghi nhớ: 30 ngày theo ADR-003. |
| Phiên kết nối Portal | Thời gian còn truy xuất được dữ liệu bằng phiên Portal hợp lệ. | Phụ thuộc hiệu lực thực tế từ Portal; chính sách lưu và xử lý hết phiên chưa chốt. |
| Thời hạn đăng nhập dự phòng | Khoảng thời gian kể từ lần xác thực Portal thành công gần nhất mà app còn chấp nhận mật khẩu dự phòng khi Portal gặp sự cố. | 7 ngày, theo ADR-003. |

### Lý do lựa chọn

- Hỗ trợ cả thiết bị cá nhân và máy dùng chung.
- Người dùng chủ động chọn việc duy trì đăng nhập trên từng thiết bị.
- Hết phiên Portal không làm gián đoạn các chức năng app không cần truy xuất Portal.
- Trạng thái đăng nhập và thông báo lỗi phải phản ánh đúng phiên nào đã hết hạn.

### Điểm kỹ thuật hiện có cần sửa

Tại thời điểm khảo sát, `server/security.py` cấp JWT app có hạn 24 giờ. JWT không
hợp lệ hoặc hết hạn được trả về với HTTP 403, trong khi `handleSessionError` ở
`src/pages/Chat.jsx` chỉ dọn phiên và chuyển về đăng nhập khi gặp HTTP 401.
`src/App.jsx` và `src/pages/Login.jsx` cũng chỉ kiểm tra token có tồn tại trong
localStorage. Các hành vi này có thể giữ người dùng ở giao diện chat dù phiên app
đã hết hạn và API từ chối thao tác. Cần thống nhất xử lý lỗi xác thực giữa frontend
và backend; không coi mọi lỗi thiếu quyền hoặc lỗi Portal là hết phiên app.

Mốc JWT 24 giờ là hành vi code cũ, không phải thời hạn đã được phê duyệt cho thiết
kế mới. Mốc cache Portal 6300 giây trong code cũng không tự chứng minh phiên còn
hiệu lực trên Portal.

### Những điểm còn cần chốt và kiểm thử

- Cơ chế cấp, làm mới và thu hồi phiên; kiểm thử việc thực thi các mốc ADR-003.
- Hành vi đóng tab, đóng/mở trình duyệt và khôi phục phiên trình duyệt; không đánh
  đồng việc đóng một tab với đăng xuất.
- Kiểm tra hiệu lực phiên khi mở lại app, xử lý hết hạn trong lúc đang sử dụng và
  kết thúc phiên tương ứng khi người dùng đăng xuất.
- Đảm bảo ghi nhớ app không mở quyền truy xuất Portal sau khi phiên Portal hết hạn.

## ADR-003 — Thời hạn 8 giờ / 30 phút / 30 ngày / 7 ngày

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận, bao gồm việc ghi nhớ
30 ngày và phân biệt với mốc đăng nhập dự phòng 7 ngày.  
**Trạng thái triển khai:** Chưa triển khai. Đây là chính sách riêng của dự án,
không phải các thời hạn bắt buộc chung cho mọi ứng dụng.

### Các mốc đã thống nhất

| Thành phần | Thời hạn | Cách tính |
| --- | --- | --- |
| Phiên app thông thường, không ghi nhớ | Tối đa 8 giờ | Từ lúc đăng nhập; không chủ đích duy trì qua các lần mở lại trình duyệt. |
| Không hoạt động trong phiên thông thường | 30 phút | Kể từ hoạt động hợp lệ gần nhất của người dùng; không để yêu cầu kiểm tra trạng thái nền giữ phiên sống mãi. |
| Ghi nhớ đăng nhập trên thiết bị | 30 ngày | Từ lần đăng nhập bằng mật khẩu có chọn ghi nhớ; hết hạn yêu cầu đăng nhập lại. |
| Đăng nhập dự phòng khi Portal lỗi | 7 ngày | Từ lần xác thực Portal thành công gần nhất, không tính lại từ mỗi lần đăng nhập dự phòng. |

### Cách hiểu mốc ghi nhớ 30 ngày

- Thời hạn 30 ngày là hạn tuyệt đối của quyền ghi nhớ trên thiết bị. Mở lại app
  hoặc tự làm mới phiên làm việc không tự đẩy hạn này thêm 30 ngày.
- Trong hạn ghi nhớ còn hiệu lực, app có thể khôi phục phiên làm việc mà không yêu
  cầu người dùng nhập lại mật khẩu app. Không lấy mốc không hoạt động 30 phút của
  phiên thông thường làm lý do buộc người đã chọn ghi nhớ phải nhập mật khẩu liên tục.
- Hết 30 ngày cần đăng nhập lại. Nếu Portal đang lỗi, luồng đăng nhập mới phải
  kiểm tra điều kiện đăng nhập dự phòng của ADR-001, bao gồm mốc 7 ngày.
- Đăng xuất chủ động kết thúc quyền ghi nhớ trên thiết bị trước hạn. Khi app biết
  mật khẩu đã thay đổi/đồng bộ, các phiên liên quan phải được xử lý theo chính sách
  thu hồi và làm mới; không mặc định token cũ vẫn hợp lệ đến đủ 30 ngày.
- Hiệu lực Portal vẫn phụ thuộc Portal. Người dùng có thể cần nhập lại mật khẩu
  Portal để lấy lịch học hoặc dữ liệu cá nhân trước khi hết 30 ngày của app.

### Điểm cần phân biệt giữa 30 ngày và 7 ngày

Mốc 7 ngày kiểm soát việc đăng nhập mới bằng mật khẩu dự phòng khi không xác thực
được với Portal. Nó không mặc định thu hồi một phiên app đã cấp qua xác thực Portal
và còn hạn chỉ vì Portal gặp sự cố; điều này phù hợp nguyên tắc giữ phiên app khi
Portal hết phiên của ADR-002.

Đối với phiên mới được cấp bằng đăng nhập dự phòng, thời hạn tiếp tục sử dụng theo
căn cứ dự phòng không được vượt mốc 7 ngày kể từ lần xác thực Portal thành công gần
nhất, kể cả khi chọn ghi nhớ. Xác thực Portal thành công sau đó cho phép cập nhật
căn cứ xác thực; quy tắc cấp lại phiên cần được kiểm thử rõ khi triển khai.

Hai mốc áp dụng cho căn cứ xác thực khác nhau. Cần giữ rõ cách phân biệt này trong
đặc tả và kiểm thử khi triển khai.

### Lý do và tài liệu tham khảo

Mốc 30 ngày hỗ trợ sinh viên sử dụng thường xuyên trên thiết bị cá nhân, trong khi
tùy chọn ghi nhớ vẫn mặc định tắt cho người dùng không muốn duy trì đăng nhập.
Đổi lại, quyền ghi nhớ bị lộ có thể tồn tại lâu hơn, nên phải có khả năng thu hồi
phía backend và giới hạn thời gian thực sự được kiểm tra ở backend.

[OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-expiration)
được dùng để tham khảo nguyên tắc cân bằng khả năng sử dụng với giới hạn phiên,
kiểm soát hết hạn phía server và vô hiệu hóa phiên khi đăng xuất. Mốc ghi nhớ
30 ngày và dự phòng 7 ngày là quyết định riêng của dự án, không phải thời hạn OWASP
quy định cho hệ thống này.

## ADR-004 — Xử lý khi từ chối đồng bộ mật khẩu

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai.

### Tình huống

App đang ghi nhận mật khẩu dự phòng A. Sinh viên xác thực lại đúng MSSV với Portal
bằng mật khẩu B, khác A, nhưng chọn chưa đồng bộ mật khẩu app.

### Hành vi đã thống nhất

- Giữ kết quả xác thực Portal thành công và cho tiếp tục dùng phiên app/Portal
  vừa xác thực, theo thời hạn và chính sách phiên đã chốt.
- Không tự đổi mật khẩu dự phòng khi chưa có xác nhận của người dùng.
- Tạm vô hiệu hóa việc đăng nhập dự phòng bằng A từ thời điểm đã biết A khác mật
  khẩu Portal vừa xác thực. Không gia hạn khả năng dùng A thêm 7 ngày chỉ vì vừa
  xác thực Portal bằng B.
- Người dùng có thể chọn đồng bộ sau. Nếu phiên Portal đã hết hạn, cần xác thực
  lại với Portal trước khi cập nhật; không giữ mật khẩu B dạng rõ để dùng về sau.
- Khi đã đồng bộ thành công, bật lại đăng nhập dự phòng với mật khẩu mới và xử lý
  các phiên cũ theo chính sách thay đổi mật khẩu.

### Lý do lựa chọn và thông báo

Tôn trọng việc chưa đồng ý đổi mật khẩu, đồng thời tránh duy trì mật khẩu cũ làm
đường đăng nhập dự phòng sau khi ứng dụng đã biết thông tin đó khác với Portal.

Thông báo dự kiến khi chọn để sau:

> Bạn vẫn có thể sử dụng ứng dụng và Portal trong phiên hiện tại. Đăng nhập dự
> phòng khi Portal gặp sự cố sẽ tạm ngừng cho đến khi bạn đồng bộ mật khẩu.

Đây là chính sách sản phẩm đã được thống nhất, không phải hành vi đã có trong code hoặc
một yêu cầu được suy ra trực tiếp từ tài liệu tham khảo bảo mật.

## ADR-005 — Khôi phục truy cập tài khoản

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai.

- Với tài khoản app đã liên kết đúng với Portal, nếu sinh viên quên mật khẩu app
  nhưng còn đăng nhập được Portal: xác thực mới với Portal bằng đúng MSSV, rồi cho
  truy cập tài khoản và đề nghị đồng bộ mật khẩu dự phòng theo ADR-001/ADR-004.
  Không bắt buộc nhớ mật khẩu app cũ khi đã chứng minh được quyền kiểm soát đúng
  tài khoản Portal liên kết.
- Nếu quên cả mật khẩu Portal: hướng dẫn tìm kênh khôi phục tài khoản chính thức
  của Portal/nhà trường. Cần kiểm chứng quy trình và địa chỉ cụ thể trước khi đưa
  vào giao diện. App không tự thay mật khẩu Portal và không giả định trường cung
  cấp API đặt lại mật khẩu, email hoặc OTP cho dự án.
- Nếu Portal đang lỗi và người dùng không nhớ mật khẩu dự phòng: không tạo phiên
  truy cập tài khoản bằng MSSV đơn thuần. Nếu còn phiên app hợp lệ thì tiếp tục
  dùng trong giới hạn đã cấp; nếu không thì chỉ dùng phiên khách và thử xác thực
  lại khi Portal hoạt động.
- Giao diện có mục **Không đăng nhập được?** giải thích từng tình huống,
  thay vì hứa hẹn một luồng đặt lại mật khẩu app độc lập chưa có căn cứ xác minh.
- Các tài khoản app cũ chưa từng liên kết/xác thực Portal cần quy tắc chuyển đổi
  riêng; không mặc định ghép lịch sử cũ vào tài khoản chỉ dựa trên MSSV trùng nhau.

Tham khảo nguyên tắc cần xác minh quyền sở hữu trước khi thay đổi thông tin truy
cập tại [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).
Việc dùng xác thực Portal cho luồng dự án này là quyết định thiết kế riêng.

## ADR-006 — Quyền sử dụng và lịch sử của phiên khách

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai.

### Phạm vi đã thống nhất

- Khi không thể đăng nhập theo các luồng đã thống nhất, người dùng có thể chọn
  tiếp tục với tư cách khách. Luồng chính của tài khoản sinh viên vẫn ưu tiên
  xác thực Portal khi đăng nhập.
- Khách dùng được chức năng chung: hỏi đáp kiến thức, hỗ trợ học tập và tra cứu
  tài liệu công khai trong phạm vi ứng dụng có nguồn dữ liệu đáp ứng.
- Khách chưa có danh tính sinh viên được xác minh; không xem dữ liệu Portal cá
  nhân, hồ sơ hay lịch sử của tài khoản sinh viên. Không tạo hoặc chiếm giữ tài
  khoản chỉ vì người dùng đã nhập một MSSV.
- Phiên khách khác với đăng nhập dự phòng: đăng nhập dự phòng vẫn phải chứng minh
  quyền truy cập tài khoản app và tuân thủ ADR-001/ADR-003.

### Lịch sử tạm và chuyển sang tài khoản

- Hội thoại khách chỉ được giữ tạm, gắn riêng với phiên khách hiện tại; không cung
  cấp kho lịch sử lâu dài của khách như tài khoản đã xác thực.
- Khi đăng nhập thành công từ phiên khách, hỏi người dùng có muốn lưu cuộc trò
  chuyện khách hiện tại vào tài khoản vừa xác thực hay không. Không tự động gộp.
- Chỉ chuyển nội dung của đúng phiên khách do người dùng đang kiểm soát, sau khi
  đồng ý rõ ràng; backend phải kiểm tra quyền sở hữu phiên tạm trước khi chuyển.
- Nếu đồng ý, lưu hội thoại vào tài khoản. Nếu từ chối, không nhập nội dung khách
  vào lịch sử tài khoản và dọn phiên khách khi hoàn tất chuyển sang tài khoản.
- Khi kết thúc phiên khách hoặc chủ động xóa hội thoại tạm, không tiếp tục cung
  cấp truy cập nội dung đó trên giao diện. Cần chốt thời hạn và cơ chế dọn dữ liệu
  tạm phía server khi triển khai; không coi sự kiện đóng trình duyệt là bằng chứng
  chắc chắn server đã xóa dữ liệu.
- Sau khi đăng xuất tài khoản sinh viên, không đưa dữ liệu cá nhân/lịch sử tài
  khoản vừa đăng xuất vào phiên khách kế tiếp trên cùng thiết bị.

### Lý do lựa chọn

Cho phép tiếp tục hỗ trợ học tập khi chưa xác thực được, đồng thời phân biệt rõ
dữ liệu tạm với lịch sử thuộc tài khoản. Hỏi trước khi nhập hội thoại giúp người
dùng trên máy chung kiểm soát nội dung sẽ được gắn vào tài khoản của mình.

## ADR-007 — Hiểu yêu cầu tra cứu lịch học

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai.

### Quy tắc thời gian đã thống nhất

- Tính ngày theo múi giờ Việt Nam (`Asia/Ho_Chi_Minh`), không lấy ngày UTC làm
  mặc định cho sinh viên.
- Tuần được tính từ thứ Hai đến Chủ nhật.
- Hỏi chung "xem lịch học" mà không có mốc thời gian hoặc ngữ cảnh liên quan:
  mặc định tuần hiện tại và nêu rõ khoảng ngày trong kết quả.
- "Hôm nay", "ngày mai", "hôm qua" và ngày cụ thể phải được chuyển thành ngày
  truy vấn thực tế. Không chỉ nhận diện đó là yêu cầu theo ngày rồi dùng ngày hôm nay.
- "Tuần này", "tuần sau", "tuần trước" phải dùng đúng khoảng ngày tương ứng;
  khả năng lấy được lịch ở khoảng đó vẫn phụ thuộc dữ liệu Portal trả về.
- Với "thứ Hai" hoặc yêu cầu thiếu thông tin, sử dụng ngữ cảnh thời gian đã rõ
  trong hội thoại; nếu chưa đủ căn cứ thì hỏi lại tuần/ngày cụ thể.
- Các câu nối tiếp như "còn ngày mai?" trong ngữ cảnh lịch học cần giữ được mục
  đích xem lịch; không bắt người dùng lặp lại từ khóa "lịch học" mỗi lần.
- Kết quả luôn thể hiện ngày hoặc khoảng ngày thực tế đang tra cứu để người dùng
  kiểm tra được cách chatbot đã hiểu yêu cầu.

### Nguồn dữ liệu và loại yêu cầu

- Lịch học cá nhân lấy từ Portal qua đúng tài khoản và phiên được cấp quyền.
- Phân biệt lịch học với lịch thi. Yêu cầu lịch thi không được trả bằng dữ liệu
  lịch học; cần khảo sát nguồn dữ liệu lịch thi trước khi xác định có hỗ trợ hay không.
- Chỉ thông báo không có lịch cho khoảng đã hỏi khi truy xuất thành công và dữ
  liệu hợp lệ thể hiện kết quả rỗng. Lỗi kết nối, phiên hết hạn, phản hồi sai định
  dạng hoặc thiếu dữ liệu phải được diễn đạt là chưa lấy được lịch.
- AI không được tự tạo môn, giờ, phòng hoặc kết luận nghỉ học khi Portal lỗi.

### Những điểm quan sát được trong code hiện tại

- `server/services/chatbot.py` nhận diện phạm vi ngày/tuần nhưng vẫn dùng ngày
  UTC hiện tại để gọi Portal, kể cả khi người dùng hỏi ngày mai hoặc ngày cụ thể.
- Từ khóa "lịch thi" hiện đi vào cùng nhánh truy xuất lịch học.
- `server/services/portal_client.py` đã có luồng lấy lịch tuần theo tham số ngày
  và lọc theo ngày; chưa kiểm chứng trực tiếp khả năng Portal cung cấp mọi khoảng
  ngày được người dùng yêu cầu trong buổi thảo luận này.
- Luồng hiện tại chưa gửi lịch sử hội thoại cho Gemini; nhận biết yêu cầu nối
  tiếp và mốc thời gian cần được thiết kế và kiểm thử khi triển khai.

## ADR-008 — Nội dung kết quả lịch học và buổi tạm ngưng

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận, bao gồm việc giữ hiển thị
buổi tạm ngưng và gắn nhãn rõ ràng.  
**Trạng thái triển khai:** Chưa triển khai.

### Thông tin hiển thị đã thống nhất

- Hiển thị ngày/thứ, tên môn, giờ bắt đầu/kết thúc hoặc thông tin tiết học mà
  Portal cung cấp, phòng/địa điểm và trạng thái buổi học.
- Giảng viên, mã môn hoặc mã lớp chỉ bổ sung khi Portal thực sự cung cấp và đã
  kiểm tra cách ánh xạ; không tự suy đoán các trường này.
- Nhóm theo ngày, sắp xếp theo thời gian; ghi rõ ngày hoặc khoảng ngày đang tra cứu.
- Thể hiện nguồn Portal và thời điểm app lấy dữ liệu. Không đánh đồng thời điểm
  lấy dữ liệu với thời điểm nhà trường cập nhật nội dung.
- Trường bị thiếu ghi rõ chưa có thông tin từ Portal. Không tự đặt phòng, giờ,
  ngày hoặc trạng thái để làm bảng trông đầy đủ.

### Buổi tạm ngưng và phản hồi khác

- Giữ hiển thị buổi mà Portal đánh dấu tạm ngưng, nhưng có nhãn dễ nhận biết.
  Không tính buổi này như một buổi học đang diễn ra bình thường trong phần tóm tắt.
- Nếu Portal không cung cấp đủ căn cứ về trạng thái, không mặc định khẳng định
  buổi học diễn ra hoặc tạm ngưng.
- Lịch rỗng hợp lệ, lỗi truy xuất, phiên Portal hết hạn và thiếu dữ liệu là các
  trường hợp khác nhau, cần thông báo đúng theo ADR-007.
- Nếu sau này có hiển thị dữ liệu Portal đã lưu trước đó khi chưa làm mới được,
  phải nêu đó là dữ liệu cũ và thời điểm lấy lần cuối. Chính sách lưu dữ liệu vẫn
  cần được thiết kế riêng.

### Các điểm code cần kiểm tra khi triển khai

- `portal_client.get_schedule` tạo `trang_thai`, nhưng `normalize_schedule_rows`
  chưa chuyển trạng thái vào dữ liệu trả về giao diện; `RichUI.jsx` lại đọc trường
  `status`, nên thông tin trạng thái chưa được truyền xuyên suốt luồng chat.
- Bộ đọc XML trả nội dung thẻ dưới dạng chuỗi. Cách kiểm tra trực tiếp
  `if c.get('isTamNgung')` có thể hiểu chuỗi `"false"` là đúng vì chuỗi không rỗng.
  Cần kiểm tra định dạng thực tế của trường này và chuẩn hóa đúng giá trị trạng
  thái; không chỉ dựa vào tính đúng/sai của chuỗi trong Python.
- Các test lịch hiện tại chưa kiểm tra đầy đủ việc giữ trạng thái từ Portal đến
  dữ liệu giao diện. Cần kiểm thử cả buổi bình thường, buổi tạm ngưng, giá trị
  boolean/chuỗi và trường bị thiếu khi triển khai.

## ADR-009 — AI hiểu yêu cầu và gọi công cụ nghiệp vụ

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai. Phạm vi dữ liệu gửi AI đã được chốt
tại ADR-010; lựa chọn model và hạn mức cụ thể vẫn cần kiểm tra khi triển khai.

### Mục tiêu và ví dụ

Sinh viên có thể hỏi "Mai mình học lúc mấy giờ?" hoặc nối tiếp "Còn tuần sau?"
thay vì phải dùng đúng từ khóa cố định. AI hiểu mục đích và ngữ cảnh, rồi đề xuất
gọi chức năng phù hợp do backend cung cấp. Backend chịu trách nhiệm xác thực,
kiểm tra tham số và lấy dữ liệu; nguồn sự thật của lịch học vẫn là Portal.

### Luồng đã thống nhất cho lịch học

1. AI đọc câu hỏi cùng phần ngữ cảnh hội thoại liên quan để nhận biết yêu cầu xem
   lịch, biểu thức thời gian và thông tin còn thiếu.
2. AI trả yêu cầu gọi công cụ nội bộ có cấu trúc, ví dụ công cụ xem lịch của chính
   người đang đăng nhập. Chưa đủ thông tin thì hỏi lại theo ADR-007.
3. Backend kiểm tra công cụ có được phép dùng, tài khoản/phiên và tham số; tính
   hoặc kiểm tra ngày theo múi giờ Việt Nam và quy tắc đã chốt.
4. Backend lấy lịch qua module Portal hiện có, kiểm tra và chuẩn hóa kết quả.
5. Bảng lịch được dựng từ dữ liệu đã chuẩn hóa; phần diễn đạt/tóm tắt phải bám sát
   kết quả thực tế, trạng thái tạm ngưng và lỗi theo ADR-007/ADR-008.

### Ranh giới đã thống nhất

- Công cụ chỉ phục vụ tài khoản được xác định từ phiên app ở backend. Không cho
  model tự chọn một MSSV khác làm đối tượng truy xuất dữ liệu.
- Chỉ cho gọi danh sách công cụ nội bộ đã định nghĩa và kiểm tra tham số; việc
  AI đề xuất gọi không đồng nghĩa được phép thực hiện.
- Mật khẩu, token và phản hồi Portal thô không được đưa vào prompt AI. Phạm vi
  dữ liệu cá nhân cần thiết cho diễn đạt kết quả phải được thiết kế tối thiểu và
  chốt rõ khi xây luồng ngữ cảnh/dữ liệu AI.
- Tái sử dụng backend và module kết nối Portal của dự án; không giả định trường
  cung cấp thêm API, MCP server hay hạ tầng dành cho AI.
- Khi AI không hoạt động, vẫn có thao tác xem lịch cơ bản theo ngày/tuần
  để gọi backend trực tiếp, với cùng kiểm tra quyền và nguồn dữ liệu Portal.
- Giới hạn lượt gọi AI/công cụ và xử lý thất bại rõ ràng để phù hợp tài nguyên
  dự án sinh viên; chưa thống nhất các định mức cụ thể.

### Liên hệ mã nguồn và tài liệu tham khảo

`is_schedule_query` hiện dựa vào một danh sách từ khóa; câu hỏi tự nhiên thiếu
các từ khóa đó có thể đi vào nhánh Gemini thông thường thay vì lấy lịch Portal.
`generate_bot_response` cũng chưa nhận lịch sử nhiều lượt. Luồng đề xuất cần thay
đổi có kiểm thử, không chỉ thêm câu hướng dẫn vào prompt hiện tại.

[Tài liệu function calling của Gemini](https://aistudio.google.com/docs/function-calling)
được tham khảo cho khả năng model đề xuất hàm và tham số để ứng dụng thực thi.
Danh sách công cụ, kiểm tra quyền, cách tính ngày, cấu hình chi phí và cách hiển
thị dữ liệu là trách nhiệm thiết kế riêng của dự án.

## ADR-010 — API miễn phí, dữ liệu và ngữ cảnh gửi AI

**Ngày quyết định:** 20/11/2026.  
**Lựa chọn đã được người dùng xác nhận:** Ưu tiên API AI miễn phí.  
**Trạng thái quyết định:** Phần thiết kế dữ liệu đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai.

### Căn cứ cần tính đến

Theo [điều khoản Gemini API](https://aistudio.google.com/docs/terms#data-use-unpaid)
được kiểm tra ngày 20/11/2026, dịch vụ miễn phí dùng nội dung gửi lên để cải thiện
sản phẩm và yêu cầu không gửi thông tin cá nhân, nhạy cảm hoặc bí mật. Cần đối chiếu
điều kiện áp dụng thực tế trước khi triển khai, không mặc định mọi API miễn phí có
cùng chính sách dữ liệu.

### Hướng xử lý dữ liệu đã thống nhất cho Gemini miễn phí

- AI nhận câu hỏi phù hợp và phần ngữ cảnh cần thiết đã được xử lý, thuộc đúng
  cuộc trò chuyện hiện tại. Không gửi toàn bộ kho lịch sử hoặc lịch sử người khác.
- Không tự động đính kèm họ tên, MSSV hay hồ sơ sinh viên vào mọi prompt.
- Không gửi mật khẩu, token, phản hồi Portal thô, hồ sơ, điểm số hoặc dữ liệu
  lịch học cá nhân thật sang dịch vụ Gemini miễn phí.
- Với yêu cầu lịch học, AI nhận biết ý định và biểu thức thời gian để đề xuất
  gọi công cụ. Backend xác định tài khoản, kiểm tra quyền, lấy dữ liệu Portal và
  dựng bảng/tóm tắt cơ bản bằng code. Kết quả lịch cá nhân không cần quay lại model.
- Lưu riêng ngữ cảnh công cụ không chứa lịch cá nhân, như loại tác vụ và khoảng
  ngày đang hỏi, để hiểu câu nối tiếp. Không sao chép nguyên bảng Portal đã lưu
  trong lịch sử vào ngữ cảnh AI ở lượt sau.
- Tài liệu học tập và thông tin UTH công khai được chọn lọc có thể làm nguồn hỏi
  đáp, sau khi kiểm tra nội dung phù hợp để gửi dịch vụ đang sử dụng.
- Việc người dùng tự nhập dữ liệu cá nhân trong câu hỏi cần cơ chế xử lý trước
  khi gửi API. Chỉ bỏ tên/MSSV tự động đính kèm chưa đủ để bảo đảm mọi tin nhắn đã
  an toàn. Cần định nghĩa bộ lọc, luồng giữ xử lý ở backend và hướng dẫn phù hợp;
  không hứa hẹn một bộ lọc có thể nhận diện hoàn hảo mọi thông tin nhạy cảm.

### Phạm vi năng lực và tài nguyên

- Hướng trên vẫn dùng AI để hiểu ngôn ngữ tự nhiên, giữ ngữ cảnh phù hợp và gọi
  công cụ, đồng thời giữ xử lý lịch cá nhân ở backend của app.
- Các tác vụ cần model trực tiếp đọc lịch/điểm cá nhân thật để tư vấn phải khảo
  sát phương án xử lý dữ liệu khác trước khi hỗ trợ; chưa coi là đã đáp ứng chỉ
  vì đã có cơ chế gọi công cụ.
- Chỉ chọn model và tính năng có điều kiện miễn phí phù hợp đã kiểm chứng; không
  tự bật thanh toán hoặc tự chuyển sang tính năng trả phí khi hết hạn mức.
- Giới hạn số lượt, dung lượng ngữ cảnh và số lần thử lại ở mức cấu hình; chưa
  chốt các con số cụ thể khi chưa đo được nhu cầu và hạn mức dự án API thực tế.
- Khi hết hạn mức hoặc AI không hoạt động, thông báo rõ và giữ các chức năng
  backend độc lập như thao tác xem lịch theo ADR-009.

Tham khảo [bảng giá](https://aistudio.google.com/docs/pricing) và
[hạn mức Gemini API](https://aistudio.google.com/docs/rate-limits). Các hạn mức
phụ thuộc model và dự án, nên không dùng một con số cố định chưa được kiểm tra
trên cấu hình thực tế.

### Liên hệ mã nguồn hiện tại

Prompt trong `server/services/chatbot.py` hiện tự đính kèm họ tên, MSSV và ngành
của sinh viên ở mỗi câu hỏi thông thường. Cần thay đổi hành vi này khi triển khai
luồng dữ liệu mới. Chưa sửa code trong giai đoạn thảo luận và không gọi thử API
bằng dữ liệu thật để kiểm tra quyết định này.

## ADR-011 — Kho tri thức UTH công khai và trả lời có nguồn

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai; các nguồn mới ở mức khảo sát danh mục.

### Nguồn dữ liệu đã thống nhất

- Chọn tài liệu công khai từ website chính thức của trường và các đơn vị phụ
  trách, như quy định, thông báo, hướng dẫn học vụ và thủ tục sinh viên.
- Chủ đề khảo sát gồm đăng ký/học lại học phần, thi và đánh giá học phần, cảnh
  báo học vụ, chuẩn đầu ra/tốt nghiệp và các thủ tục liên quan đến quá trình học.
  Chỉ công bố hỗ trợ từng chủ đề sau khi có tài liệu phù hợp.
- Kho tài liệu do người phát triển dự án chọn lọc, lưu và cập nhật; không giả định
  trường cung cấp API nội bộ hoặc hạ tầng tri thức cho chatbot.
- Tài liệu công khai vẫn phải được kiểm tra nội dung. Các danh sách sinh viên,
  MSSV, điểm hay dữ liệu cá nhân trong phụ lục không tự động trở thành dữ liệu
  được gửi Gemini miễn phí chỉ vì file có thể tải công khai, theo ADR-010.

### Quy trình trả lời đã thống nhất

1. Tìm các đoạn liên quan trong kho tài liệu đã chuẩn bị ở local/backend.
2. Kiểm tra nguồn và phạm vi áp dụng, như khóa tuyển sinh, chương trình hoặc
   học kỳ. Thiếu thông tin quyết định câu trả lời thì hỏi lại.
3. Chỉ đưa câu hỏi/ngữ cảnh phù hợp và đoạn tài liệu công khai đã được xử lý sang
   Gemini để giải thích; không trộn dữ liệu Portal cá nhân vào bước này.
4. Trả lời kèm nguồn thực tế đã dùng, có tên văn bản, liên kết gốc và mục/trang
   nếu xác định được. Backend quản lý nguồn trích dẫn; không chấp nhận link do
   model tự tạo mà không khớp nguồn đã lấy.

### Phạm vi áp dụng, hiệu lực và thiếu căn cứ

- Mỗi nguồn cần có tên tài liệu, đơn vị ban hành, số/ngày văn bản nếu có, URL gốc,
  thời điểm thu thập và phạm vi áp dụng đã kiểm tra.
- Phân biệt ngày đăng trang web, ngày ban hành, thời điểm có hiệu lực và thời điểm
  dự án lấy tài liệu. Không mặc định tài liệu mới đăng là quy định áp dụng cho
  mọi khóa/chương trình.
- Không suy ra tài liệu còn hiệu lực chỉ vì vẫn xuất hiện trên website. Tình trạng
  thay thế/hiệu lực chưa xác minh phải được thể hiện rõ; cần kiểm tra khi cập nhật.
- Thiếu đoạn tài liệu hỗ trợ, nguồn mâu thuẫn hoặc chưa rõ phạm vi áp dụng: nêu
  đúng giới hạn, hỏi thêm khi có ích và chỉ hướng tới nguồn chính thức đã kiểm tra.
  Không dùng kiến thức chung của model để tạo ra quy định riêng của UTH.
- Quy tắc yêu cầu căn cứ này áp dụng cho thông tin cụ thể của trường/học vụ.
  Hỏi đáp kiến thức môn học chung là một luồng khác, không bắt mọi câu giải toán
  hoặc lập trình phải có nguồn văn bản UTH.

### Tài nguyên và trạng thái khảo sát

- Dự kiến bước lưu/tìm kiếm tài liệu chạy local; chưa chọn dịch vụ tìm kiếm,
  embedding hoặc lưu trữ trả phí. Việc chọn thư viện/cách lập chỉ mục cần kiểm tra
  chất lượng và tài nguyên khi triển khai.
- Đã xác định các danh mục nguồn để khảo sát:
  [Thông báo Phòng Đào tạo](https://daotao.ut.edu.vn/thong-bao/),
  [Quy định của trường](https://daotao.ut.edu.vn/quy-dinh-cua-truong/) và
  [Hướng dẫn](https://daotao.ut.edu.vn/huong-dan/).
- Kết quả tìm kiếm đã cho thấy các nguồn trên, nhưng một số trang trả HTTP 403
  khi mở bằng công cụ đọc web; trang Portal công khai không trả nội dung đọc được
  trong công cụ này. Chưa xác nhận có thể tự thu thập đầy đủ hoặc ổn định.
- Chưa tải/nhập tài liệu vào ứng dụng và chưa xác minh đầy đủ nội dung, hiệu lực
  hay phạm vi áp dụng của từng văn bản. Cần lấy tài liệu qua phương thức truy cập
  công khai được phép, giữ nguồn gốc và kiểm tra trước khi dùng.

## ADR-012 — Hỗ trợ học tập môn học

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai các luồng hỗ trợ chuyên biệt.

### Nhóm hỗ trợ đã thống nhất

- Giải thích khái niệm, so sánh kiến thức và minh họa bằng ví dụ phù hợp với câu
  hỏi, như giải thích thuật toán hoặc so sánh giao thức mạng.
- Hướng dẫn giải bài tập theo bước, xem cách làm hoặc đoạn mã người dùng cung
  cấp, giải thích lỗi và gợi ý cách sửa trong phạm vi nội dung phù hợp để gửi AI.
- Tạo câu hỏi luyện tập, trắc nghiệm và giải thích đáp án theo chủ đề người dùng
  yêu cầu; thể hiện đây là nội dung luyện tập do AI tạo, không mặc định là đề thi
  hay câu hỏi chính thức của trường.
- Tóm tắt nội dung học tập dạng văn bản phù hợp mà người dùng cung cấp hoặc nguồn
  công khai đã chọn lọc. Hỗ trợ tải/đọc từng định dạng file cần khảo sát riêng;
  không coi là đã có chỉ vì model có thể tóm tắt văn bản.
- Gợi ý dàn ý và kế hoạch ôn tập theo chủ đề, mục tiêu và quỹ thời gian chung do
  người dùng mô tả, tuân thủ phạm vi dữ liệu gửi AI của ADR-010.

### Cách trả lời đã thống nhất

- Mặc định trả lời trực tiếp kèm giải thích ngắn gọn và ví dụ khi có ích.
- Bài cần suy luận hoặc tính toán được trình bày thành các bước người học có thể
  kiểm tra. Hỏi thêm khi thiếu đề bài hoặc có cách hiểu làm thay đổi lời giải.
- Cho phép người dùng yêu cầu **Gợi ý** hoặc **Lời giải có giải thích**; không bắt
  buộc đi qua một chuỗi câu hỏi gợi mở trước khi được xem lời giải.
- Giữ ngữ cảnh cần thiết trong cùng cuộc trò chuyện theo ADR-010 để hỗ trợ các
  câu nối tiếp như "giải thích bước 2" hoặc "cho ví dụ dễ hơn".
- Khi dựa trên nội dung người dùng/tài liệu cung cấp, bám sát nội dung đó và nêu
  rõ phần chưa đủ dữ kiện; không tự thêm thông tin cụ thể của UTH để hoàn thiện lời giải.

### Ranh giới với dữ liệu trường và Portal

- Câu hỏi về quy định học vụ, đề cương, cấu trúc đánh giá hoặc nội dung thi cụ thể
  của UTH phải dùng nguồn đã kiểm tra theo ADR-011; không suy ra từ kiến thức môn
  học chung của model.
- Không đưa lịch/điểm/hồ sơ cá nhân từ Portal vào Gemini miễn phí để tạo kế hoạch.
  Việc ghép kế hoạch vào lịch thực tế cần xử lý riêng ở backend hoặc một phương
  án xử lý dữ liệu phù hợp đã được xác định trước.
- Khi AI hết hạn mức hoặc không hoạt động, thông báo đúng tình trạng; chức năng
  backend độc lập tiếp tục theo các quyết định trước đó.

### Kiểm chứng cần làm khi triển khai

Chuẩn bị các tình huống đại diện và lời giải tham chiếu có thể kiểm tra cho các
môn được chọn để đánh giá. Việc đã gọi được Gemini không chứng minh giải thích,
tính toán, đáp án trắc nghiệm hoặc góp ý mã nguồn luôn đúng. Phạm vi hỗ trợ cụ thể
cần phản ánh kết quả kiểm chứng và tài nguyên thực tế của dự án.

## Khảo sát tiếp theo — Dữ liệu Portal ngoài lịch học

**Ngày ghi nhận:** 20/11/2026.  
**Trạng thái:** Người dùng đã xác nhận sự hiện diện của các mục trên Portal;
khả năng truy xuất từ backend chưa được kiểm chứng. Chưa phải xác nhận đã triển
khai các chức năng mới.

- Đã đối chiếu `server/services/portal_client.py`, các route Portal và bản sao
  `.migration-backup/Python_UTH/api_service.py`. Có luồng code đăng nhập, lấy hồ sơ
  và lấy lịch học theo ngày/tuần; điều này không thay thế kiểm chứng kết nối thật.
- Chưa thấy luồng riêng truy xuất điểm/GPA, lịch thi hoặc học phí trong các module
  kết nối đã khảo sát. README hiện cũng xác định các chức năng này chưa triển khai.
- Người dùng xác nhận Portal đang sử dụng có đủ bốn mục: điểm/GPA, lịch thi,
  học phí và danh sách học phần đã đăng ký. Đây là thông tin người dùng cung cấp,
  chưa phải kết quả agent đăng nhập hoặc kiểm tra trực tiếp.
- Sau đó người dùng cũng xác nhận có nhóm thông tin chương trình đào tạo/khung
  môn học hoặc tiến độ tích lũy. Chưa xác định chi tiết từng trường/mục qua kiểm
  tra trực tiếp, không mặc định đã có đầy đủ dữ liệu để tính mọi điều kiện tốt nghiệp.
- Cần kiểm chứng cách truy xuất từng mục bằng phiên được cấp quyền, định dạng
  phản hồi và mức độ đầy đủ của dữ liệu trước khi cam kết khả năng hoạt động.
- Không suy ra dữ liệu tồn tại hoặc truy xuất được chỉ từ tên menu, từ khóa trong
  prompt hay khả năng model tạo câu trả lời. Lịch thi phải có nguồn riêng theo ADR-007.
- Dữ liệu cá nhân, nếu truy xuất được, vẫn được xử lý ở backend/giao diện theo
  ADR-010; không đưa sang Gemini miễn phí.

## ADR-013 — Tra cứu điểm/GPA và tính toán dự kiến

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai; cần kiểm chứng truy xuất điểm/GPA và
quy tắc tính toán thực tế trước khi cung cấp chức năng.

### Tra cứu dữ liệu từ Portal

- Hỗ trợ xem điểm theo học kỳ, tìm điểm một môn, xem GPA học kỳ/tích lũy và các
  thông tin tín chỉ mà Portal thực sự cung cấp, sau khi kiểm chứng truy xuất.
- Kết quả nêu rõ học kỳ/phạm vi và thời điểm app lấy dữ liệu; giữ đúng tên môn,
  mã môn, tín chỉ, loại điểm/thang điểm và trạng thái có trong dữ liệu nguồn.
- Khi hỏi chung "xem điểm", hiển thị tổng quan và học kỳ gần nhất có dữ
  liệu điểm, đồng thời nêu rõ học kỳ đang xem. Yêu cầu có học kỳ cụ thể phải dùng
  đúng học kỳ đó, không mặc định thay bằng học kỳ khác khi kết quả rỗng.
- Ưu tiên hiển thị GPA do Portal trả về. Không tự tính một con số khác rồi trình
  bày như GPA chính thức của trường.
- Điểm thiếu hoặc chưa xác định không được chuyển thành điểm 0. Chỉ kết luận
  đạt/chưa đạt khi Portal có trạng thái rõ hoặc có quy tắc áp dụng đã kiểm chứng.
- Nếu môn xuất hiện ở nhiều học kỳ/lần học, cần phân biệt các lần học; không tự
  chọn điểm cao nhất hoặc điểm lần cuối khi chưa kiểm tra quy tắc cần áp dụng.

### Tính toán dự kiến

- Có luồng riêng cho câu hỏi giả định, như GPA có thể thay đổi thế nào
  nếu một môn đạt mức điểm mục tiêu. Kết quả phải có nhãn **Dự kiến/giả định**.
- Điểm và tín chỉ hiện có lấy từ Portal; chỉ các mục tiêu/giả định mới do người
  dùng nêu. Không thay nguồn điểm thật bằng yêu cầu người dùng tự nhập bảng điểm.
- Trước khi hỗ trợ tính toán phải xác minh đủ quy tắc liên quan: thang điểm,
  tín chỉ được tính, cách xử lý học lại/học cải thiện và làm tròn, theo đúng
  chương trình/khóa nếu có khác biệt. Chưa chốt bất kỳ công thức UTH cụ thể nào.
- Tính toán thực hiện ở backend và có kiểm thử; dữ liệu điểm cá nhân không gửi
  sang Gemini miễn phí. AI chỉ giúp hiểu yêu cầu trong phạm vi dữ liệu ADR-010.
- Kết quả dự kiến không thay đổi điểm/GPA từ Portal và không được thể hiện như
  kết quả xét tốt nghiệp, học bổng hay cảnh báo học vụ chính thức.

### Thứ tự đã thống nhất

Kiểm chứng và hoàn thiện tra cứu điểm/GPA từ Portal trước; bổ sung tính toán dự
kiến sau khi có đủ dữ liệu, quy tắc và các tình huống kiểm thử tham chiếu. Lịch
thi, học phí và học phần đã đăng ký tiếp tục cần khảo sát truy xuất riêng.

## ADR-014 — Tra cứu lịch thi cá nhân

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận.  
**Trạng thái triển khai:** Chưa triển khai; cần kiểm chứng nguồn lịch thi riêng.

### Nguồn và nội dung kết quả đã thống nhất

- Dùng dữ liệu lịch thi riêng của Portal cho tài khoản đã xác thực, sau khi kiểm
  chứng truy xuất. Không dùng lịch học để trả lời câu hỏi lịch thi theo ADR-007.
- Hiển thị tên/mã môn, ngày thi, giờ hoặc ca thi, phòng/địa điểm và các thông tin
  như thời lượng, hình thức, lần thi hoặc số báo danh nếu Portal thực sự cung cấp.
- Nêu rõ học kỳ/đợt thi/phạm vi đang xem và thời điểm app lấy dữ liệu từ Portal.
- Không tự đặt giờ bắt đầu từ tên ca thi, tự điền phòng hoặc xác định số báo danh
  nếu chưa có dữ liệu/quy tắc nguồn đáng tin cậy.

### Phạm vi thời gian và cách hỏi

- Mặc định ưu tiên các lịch thi sắp tới trong học kỳ/đợt thi đang xét,
  sắp xếp theo ngày giờ gần nhất.
- Xác định học kỳ/đợt từ yêu cầu, ngữ cảnh đã rõ hoặc lựa chọn hiện hành được nguồn
  xác nhận. Nếu chưa xác định được thì hỏi lại; không quét mọi kỳ hoặc tự chọn một
  kỳ không rõ căn cứ.
- Cho phép yêu cầu một môn, ngày, khoảng thời gian hoặc học kỳ cụ thể; yêu cầu rõ
  về lịch thi trước đây vẫn được xử lý trong phạm vi Portal cung cấp.
- Phân biệt mốc thi đã qua thời gian với việc sinh viên thực sự đã dự thi; không
  suy ra tình trạng dự thi/hoàn thành chỉ từ ngày thi đã qua.

### Trạng thái, thiếu dữ liệu và quyền truy cập

- Giữ các thông báo hoãn/hủy/thay đổi mà Portal thực sự cung cấp, có nhãn rõ;
  không diễn đạt một mốc đã bị hủy như lịch thi bình thường.
- Chỉ thông báo không tìm thấy lịch thi trong phạm vi vừa tra cứu khi truy xuất
  thành công và dữ liệu hợp lệ rỗng. Không suy ra đã được miễn thi, không cần thi
  hoặc chưa công bố lịch chỉ từ một kết quả rỗng.
- Portal lỗi, phiên hết hạn hoặc dữ liệu không đọc được phải thông báo đúng lý do
  phù hợp; giữ nguyên phiên app hợp lệ theo các quyết định quản lý phiên trước đó.
- Dữ liệu cá nhân xử lý ở backend/giao diện theo ADR-010. AI chỉ hỗ trợ nhận biết
  yêu cầu và phạm vi thời gian, không nhận bảng lịch thi thật qua Gemini miễn phí.

### Trạng thái kiểm chứng

Người dùng đã xác nhận có mục lịch thi trên Portal. Chưa khảo sát phiên đăng nhập,
endpoint, định dạng phản hồi hay các trường dữ liệu thực tế; danh sách trường
hiển thị ở trên là phạm vi mong muốn có điều kiện, không phải xác nhận Portal
cung cấp đủ mọi trường dữ liệu.

## ADR-015 — Tra cứu học phí

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận, với phạm vi tra cứu và
chuyển về kênh chính thức cho các thao tác thanh toán.  
**Trạng thái triển khai:** Chưa triển khai; cần kiểm chứng nguồn dữ liệu học phí.

### Phạm vi đã thống nhất

- Hỗ trợ tra cứu các khoản học phí/phải nộp, khoản đã nộp và số còn phải nộp theo
  dữ liệu thực tế Portal cung cấp cho đúng tài khoản, sau khi kiểm chứng truy xuất.
- Hiển thị học kỳ/đợt thu, nội dung khoản thu và thời điểm app lấy dữ liệu. Chi
  tiết theo học phần, hạn nộp hoặc lịch sử giao dịch chỉ hiển thị khi nguồn có.
- Khi câu hỏi chưa rõ học kỳ/phạm vi, dùng ngữ cảnh đã xác định hoặc lựa chọn hiện
  hành có căn cứ; nếu chưa đủ thì hỏi lại, không tự cộng mọi học kỳ thành một tổng
  mà người dùng không biết phạm vi.
- Chỉ tra cứu và dẫn về Portal chính thức khi người dùng muốn thực hiện
  thanh toán/kiểm tra chi tiết. Không tạo công cụ AI thực hiện giao dịch hoặc tự
  tạo hướng dẫn chuyển tiền, tài khoản ngân hàng hay mã thanh toán.

### Tính đúng của số liệu và trạng thái

- Ưu tiên số tổng và trạng thái do Portal trả về. Không mặc định số còn nộp luôn
  bằng tổng thu trừ tổng nộp khi chưa biết các khoản điều chỉnh, miễn giảm hoặc
  cách Portal tổng hợp theo kỳ.
- Không chuyển số tiền/trạng thái bị thiếu thành 0 hoặc "đã thanh toán đủ".
- Khi Portal vẫn ghi nhận chưa nộp nhưng người dùng nói đã nộp, trình bày đúng
  dữ liệu và thời điểm truy xuất; không tự xác nhận giao dịch thành công từ lời
  nhắn hoặc suy đoán nguyên nhân chậm cập nhật.
- Nếu có hạn nộp, giữ đúng ngày và phạm vi áp dụng. Không suy ra hạn nộp riêng của
  tài khoản từ một thông báo công khai chưa đối chiếu học kỳ/đối tượng.
- Lỗi Portal, phiên hết hạn, dữ liệu sai định dạng và kết quả rỗng được thông báo
  riêng, không diễn đạt thành đã hoàn tất nghĩa vụ học phí.
- Giữ đúng đơn vị tiền tệ và độ chính xác của số liệu nguồn. Khi triển khai phải
  kiểm thử việc đọc/định dạng số tiền và các trường hợp có điều chỉnh, nếu nguồn có.

### Dữ liệu và điều kiện triển khai

- Số liệu học phí và chi tiết giao dịch cá nhân xử lý ở backend/giao diện theo
  ADR-010, không gửi Gemini miễn phí. AI hỗ trợ hiểu yêu cầu trong phạm vi phù hợp.
- Người dùng đã xác nhận có mục học phí trên Portal; chưa kiểm chứng endpoint,
  cấu trúc dữ liệu, các trường số tiền hay khả năng dẫn tới từng trang chi tiết.
- Các liên kết/hướng dẫn đưa lên giao diện phải xuất phát từ nguồn chính thức đã
  kiểm tra. Danh sách trường và hành vi trên là phạm vi có điều kiện, chưa phải
  chức năng đã hoạt động trong app.

## ADR-016 — Học phần đã đăng ký và tiến độ học tập

**Ngày quyết định:** 20/11/2026.  
**Trạng thái quyết định:** Đã được người dùng chấp thuận với phạm vi theo dõi,
đối chiếu và gợi ý chuẩn bị; đăng ký/hủy/đổi học phần thực hiện trên Portal.  
**Trạng thái triển khai:** Chưa triển khai; nguồn dữ liệu và quy tắc đối chiếu
vẫn cần kiểm chứng thực tế.

### Học phần đã đăng ký

- Tra cứu theo học kỳ từ danh sách đăng ký thực tế trên Portal, với tên/
  mã học phần, tín chỉ, nhóm/lớp và trạng thái đăng ký mà nguồn cung cấp.
- Không suy ra danh sách đã đăng ký chỉ từ các môn xuất hiện trong lịch học của
  một tuần; cần kiểm chứng nguồn riêng của danh sách đăng ký.
- Phân biệt đăng ký thành công, chờ xử lý hoặc đã hủy nếu Portal có các trạng
  thái này; không mặc định mọi mục trả về đều là học phần đang được học.
- Tổng tín chỉ lấy theo nguồn hoặc chỉ tính khi đã rõ quan hệ học phần, nhóm/lớp
  và phần lý thuyết/thực hành để tránh tính trùng.
- App phục vụ tra cứu và gợi ý chuẩn bị; thao tác đăng ký/hủy/đổi học phần do sinh
  viên thực hiện trên Portal.

### Tiến độ học tập có điều kiện

- Nếu Portal có sẵn chỉ số tiến độ/tín chỉ tích lũy, ưu tiên hiển thị đúng chỉ số,
  phạm vi và thời điểm truy xuất, sau khi kiểm tra dữ liệu.
- Muốn trả lời "còn thiếu môn nào?" hoặc tính mức hoàn thành cần có chương trình
  đào tạo đúng ngành, chương trình, khóa và phiên bản áp dụng, cùng kết quả học
  tập thực tế từ Portal.
- Phải kiểm tra các quy tắc liên quan như học phần tự chọn, thay thế/tương đương,
  công nhận hoặc miễn học phần, nếu có. Không đối chiếu danh sách môn bằng tên
  gần giống hoặc chỉ cộng tín chỉ rồi kết luận sinh viên đủ điều kiện tốt nghiệp.
- Nếu chưa đủ nguồn để đối chiếu, chỉ trả các thông tin đã có từ Portal và nêu
  rõ chưa xác định được phần còn thiếu.
- Các phép đối chiếu/tính toán dùng backend; dữ liệu cá nhân không gửi Gemini
  miễn phí theo ADR-010. Gợi ý học tập không được thể hiện như kết luận chính thức
  về điều kiện tốt nghiệp hoặc kết quả đăng ký học phần.

### Gợi ý chuẩn bị học kỳ tiếp theo

- Khi đủ nguồn để đối chiếu, hỗ trợ câu hỏi về môn cần hoàn thành và môn
  nên chuẩn bị/ưu tiên cho kỳ tới. Nêu rõ căn cứ như học phần bắt buộc còn thiếu
  hoặc điều kiện tiên quyết đã được xác nhận.
- Chỉ đánh giá điều kiện đăng ký khi có đủ quy tắc và dữ liệu cần thiết; không
  mặc định biết trước kế hoạch mở lớp, sĩ số hay khả năng đăng ký thành công.
- Nếu chưa có kế hoạch mở lớp của kỳ tới, danh sách chỉ là gợi ý môn nên chuẩn
  bị, không khẳng định các môn đó sẽ được mở hoặc chắc chắn đăng ký được.
- Phân biệt rõ thông tin tổng quan do Portal cung cấp, kết quả đối chiếu của app
  và gợi ý chuẩn bị. Người dùng quyết định và thực hiện thao tác trên Portal.

### Nguồn đã được người dùng xác nhận, còn cần kiểm chứng

Người dùng xác nhận có mục học phần đã đăng ký và nhóm thông tin chương trình đào
tạo/khung môn học hoặc tiến độ tích lũy. Cần kiểm tra phiên bản chương trình áp dụng,
các trường dữ liệu, quy tắc học phần và cách truy xuất qua phiên được cấp quyền.
Chưa xác nhận nguồn này qua đăng nhập thực tế trong quá trình thảo luận và chưa
coi sự hiện diện của menu là bằng chứng mọi chức năng đối chiếu đều thực hiện được.
