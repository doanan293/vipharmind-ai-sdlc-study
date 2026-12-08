Tôi là người vận hành ViPharmind. Hiện tôi không có chỗ nào trong app để biết hệ thống đang có những ai, những tổ chức và bộ tài liệu nào, và khi cần chặn một tài khoản hay nới hạn mức cho ai đó thì tôi phải làm thẳng vào cơ sở dữ liệu. Tôi cần một trang quản trị dành riêng cho tôi và những người vận hành khác (gọi là superadmin).

Tôi muốn: một mục "Quản trị" trong thanh điều hướng của app, chỉ superadmin mới thấy. Mở ra là một trang có các phần:
- Tổng quan: vài thẻ số liệu (số bộ tài liệu, số tài liệu, số điểm vector trong kho tìm kiếm, số tác vụ xuất bản lỗi gần đây).
- Người dùng: danh sách mọi tài khoản, mới nhất đứng đầu, mỗi dòng có tên, email hoặc số điện thoại, trạng thái (đang hoạt động hay đã khoá, có phải superadmin không), hạn mức và ngày tạo. Có ô tìm theo tên, email hoặc số điện thoại (không phân biệt hoa thường). Danh sách dài thì có nút tải thêm. Ở mỗi dòng có nút khoá hoặc mở khoá tài khoản và nút chỉnh hạn mức.
- Tổ chức: danh sách mọi tổ chức với tên, số thành viên, hạn mức và ngày tạo, cũng có nút chỉnh hạn mức.
- Bộ tài liệu: mọi bộ tài liệu trong hệ thống (kể cả bộ riêng của người dùng hay tổ chức khác mà tôi không phải thành viên), cho biết ai sở hữu, ai được thấy, bao nhiêu tài liệu, bao nhiêu điểm vector và đang ở bản phát hành nào.
- Tác vụ xuất bản: các tác vụ xuất bản gần đây của mọi bộ tài liệu, cho biết bộ nào, trạng thái (đang chờ, đang chạy, hoàn tất, thất bại), đang ở bước nào, tiến độ, bắt đầu lúc nào và lỗi nếu có.
- Nhật ký: nhật ký hoạt động chung của cả hệ thống, mới nhất đứng đầu, có tải thêm.

Quy tắc:
- Chỉ superadmin được vào. Với mọi người khác, kể cả chủ tổ chức, trang quản trị coi như không tồn tại: không có mục trên thanh điều hướng, gõ thẳng đường dẫn thì ra trang "không tìm thấy", và dữ liệu quản trị cũng không lấy được bằng cách gọi trực tiếp.
- Quyền superadmin chỉ cấp và thu hồi trên máy chủ bằng một lệnh quản trị (có lệnh liệt kê người đang có quyền), không có nút nào trên giao diện web để tự nâng quyền.
- Khoá tài khoản: có hộp xác nhận nói rõ người đó sẽ bị đăng xuất khỏi mọi thiết bị và không đăng nhập lại được cho tới khi được mở khoá. Khoá xong thì phiên đang mở của họ chấm dứt ngay, lần thao tác kế tiếp họ phải đăng nhập lại và bị từ chối. Mở khoá thì họ đăng nhập bình thường trở lại. Tôi không được khoá chính tài khoản của mình.
- Hạn mức gồm tổng số ký tự nội dung và số bộ tài liệu mà một người hay một tổ chức được có. Tôi đặt riêng cho từng người, từng tổ chức; để trống nghĩa là quay về mức mặc định của hệ thống. Khi đã đặt thì người đó, tổ chức đó bị giới hạn đúng theo mức mới: vượt thì không tạo thêm được. Chỉ cần sửa một trong hai con số thì con số kia giữ nguyên.
- Khoá, mở khoá và đổi hạn mức đều được ghi vào nhật ký hoạt động (ai làm, với tài khoản hay tổ chức nào; đổi hạn mức thì ghi mức mới).
- Chỉ xem được ở các phần tổ chức, bộ tài liệu, tác vụ; không có nút sửa ở đó ngoài hạn mức của tổ chức.
- Các danh sách chia trang để không tải quá nhiều một lúc.
