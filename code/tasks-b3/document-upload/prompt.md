Tôi soạn tài liệu cho các bộ tài liệu của mình trên ViPharmind. Hiện tôi chỉ gõ được tài liệu trực tiếp trong trình soạn của app. Nhưng phần lớn tài liệu tôi đã có sẵn trên máy dưới dạng tệp Markdown (.md) hoặc tệp văn bản thường (.txt), và chép tay từng tệp vào trình soạn thì rất mất công. Tôi muốn tải thẳng tệp lên để nó thành một tài liệu.

Tôi muốn: trong màn hình soạn tài liệu (khi tạo tài liệu mới, và cả khi sửa một tài liệu đã có) có một nút để chọn tệp trên máy. Chọn xong thì app đọc tệp và điền sẵn tiêu đề và nội dung vào trình soạn để tôi xem lại, sửa nếu cần, rồi tự bấm lưu như một tài liệu bình thường. Tải tệp lên chưa phải là lưu: nếu tôi chưa bấm lưu mà rời đi thì không có tài liệu nào được tạo.

Quy tắc:
- Chỉ nhận tệp Markdown (.md, .markdown) và tệp văn bản (.txt). Tệp loại khác (ví dụ PDF, Word, ảnh) thì từ chối và báo cho tôi biết vì sao, không đổ nội dung lạ vào trình soạn.
- Tiêu đề: với tệp Markdown, lấy từ dòng tiêu đề lớn đầu tiên (dòng bắt đầu bằng "# "; tiêu đề nhỏ hơn như dòng "## " thì không tính). Tệp không có dòng như vậy, hoặc tệp .txt, thì lấy tên tệp bỏ phần đuôi làm tiêu đề.
- Nội dung giữ nguyên như trong tệp, kể cả chữ tiếng Việt có dấu.
- Tệp phải là văn bản mã UTF-8. Tệp lưu bằng bảng mã khác (ví dụ tệp cũ từ Windows) thì từ chối kèm thông báo để tôi lưu lại dạng UTF-8, chứ đừng hiện chữ lỗi font.
- Tệp rỗng thì từ chối kèm thông báo.
- Tệp quá lớn (cỡ vài MB trở lên) thì từ chối ngay kèm thông báo tệp quá lớn, không nạp vào trình soạn.
- Nếu tôi đã gõ tiêu đề hoặc nội dung rồi mới chọn tệp, thì hỏi tôi trước khi thay bằng nội dung của tệp. Tôi chọn hủy thì những gì tôi đã gõ còn nguyên; đồng ý thì nội dung tệp thay vào.
- Thông báo lỗi hiện bằng ngôn ngữ đang chọn của app (Việt hoặc Anh).
- Ai soạn được tài liệu trong bộ tài liệu thì dùng được chức năng này; quyền lưu vẫn như khi soạn tay.
