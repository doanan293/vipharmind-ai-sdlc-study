Tôi là người soạn tài liệu cho một bộ tài liệu (của cá nhân hoặc của tổ chức). Tài liệu tôi viết trong bộ tài liệu chỉ là bản nháp: chatbot chưa dùng được cho đến khi tôi "xuất bản". Tôi muốn bấm một nút "Xuất bản" trên trang của bộ tài liệu để chatbot bắt đầu tìm và trích dẫn được các tài liệu đó, giống như với bộ tài liệu có sẵn của hệ thống.

Cách hoạt động tôi muốn:
- Xuất bản mất vài giây đến vài phút nên không bắt tôi chờ màn hình đứng yên: bấm xong việc chạy ở nền, tôi thấy một thanh tiến độ và tên bước đang làm (chuẩn bị nội dung, chia đoạn, tạo vector, đánh chỉ mục, phát hành). Xong thì hiện "Đã xuất bản bản 1." (số là số thứ tự của bản). Nếu lỗi thì hiện "Xuất bản thất bại" kèm lý do. Lỗi tạm thời thì hệ thống tự thử lại vài lần trước khi báo thất bại.
- Mỗi lần xuất bản tạo ra một "bản phát hành" mới, đánh số 1, 2, 3... Có thẻ "Bản phát hành" liệt kê các bản (Bản 1, Bản 2...), mới nhất ở trên, kèm thời điểm, và bản đang được chatbot dùng được đánh dấu "Đang dùng". Chưa xuất bản lần nào thì hiện "Chưa xuất bản lần nào."
- Chatbot luôn dùng bản "Đang dùng". Tôi sửa tài liệu nháp sau khi xuất bản thì chatbot vẫn trả lời theo bản cũ cho đến khi tôi xuất bản lại.
- Nếu tôi xuất bản lại mà nội dung chưa đổi gì thì không sinh thêm bản mới, vẫn báo bản hiện tại.
- Nếu bản mới có vấn đề tôi muốn bấm "Quay lại bản trước" để chatbot dùng lại bản liền trước; xong hiện "Đã quay lại bản 1." (số là bản vừa quay lại) và bản đó được đánh dấu "Đang dùng". Nút này chỉ có khi có bản trước để quay lại; không có bản trước thì không quay lại được.

Quy tắc:
- Chỉ người được sửa bộ tài liệu (chủ bộ tài liệu cá nhân, người có vai trò biên tập hoặc chủ trong tổ chức) mới được xuất bản và quay lại bản trước. Thành viên chỉ có quyền xem vẫn xem được danh sách các bản phát hành nhưng không thấy nút xuất bản hay quay lại, và nếu cố gọi trực tiếp cũng bị từ chối. Người không được thấy bộ tài liệu thì với họ nó như không tồn tại.
- Bộ tài liệu chưa có tài liệu nào thì không xuất bản được; báo rõ là cần thêm tài liệu trước.
- Mỗi bộ tài liệu chỉ có một lần xuất bản chạy cùng lúc. Bấm xuất bản khi một lần khác đang chạy thì bị từ chối với thông báo bộ tài liệu đang được xuất bản. Nếu một lần xuất bản treo quá lâu (khoảng năm phút rưỡi) vì máy chủ khởi động lại hay sự cố thì coi như đã chết và lần xuất bản sau được phép thay chỗ nó, không để bộ tài liệu bị kẹt mãi.
- Bộ tài liệu hệ thống (có sẵn của sản phẩm) do quản trị nạp riêng, không xuất bản hay quay lại bản từ trang này.
- Superadmin có một mục trong trang quản trị liệt kê các lần xuất bản gần đây của mọi bộ tài liệu: tên bộ tài liệu, trạng thái (đang chờ, đang chạy, hoàn tất, thất bại), bước, tiến độ, thời điểm bắt đầu và lỗi nếu có. Danh sách tự cập nhật khi còn lần xuất bản đang chạy. Trang quản trị cũng có thẻ số liệu đếm các lần xuất bản thất bại gần đây. Người dùng thường không thấy mục này.
- Mỗi lần xuất bản và mỗi lần quay lại bản đều được ghi vào nhật ký hoạt động của tổ chức (ai làm, bộ tài liệu nào, bản số mấy).
