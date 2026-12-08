# Nhật ký hoạt động

Tôi muốn app có nhật ký hoạt động: mọi thay đổi quan trọng đều được ghi lại là ai đã làm gì, lúc nào, để thành viên trong tổ chức xem được các thay đổi của nhau và quản trị viên truy vết được khi có chuyện.

## Những gì được ghi lại

Mỗi lần thao tác thành công, nhật ký có thêm một dòng. Cần ghi:

- Tổ chức: tạo, đổi tên (ghi cả tên cũ và tên mới), xóa (vẫn giữ tên tổ chức đã xóa).
- Thành viên: tham gia (qua lời mời), tự rời đi, bị xóa khỏi tổ chức, đổi vai trò (ghi vai trò cũ và mới, và đổi cho ai).
- Lời mời: gửi lời mời (ghi email người được mời và vai trò), duyệt, từ chối, thu hồi, gửi lại, và người được mời từ chối.
- Bộ tài liệu: tạo, đổi tên, xóa, đổi mức hiển thị, xuất bản (ghi số bản), quay về bản trước.
- Tài liệu trong bộ tài liệu: thêm, sửa, xóa; cập nhật bảng thuật ngữ; cập nhật tên gọi dân gian.
- Quản trị hệ thống: khóa hoặc mở khóa tài khoản, đổi hạn mức của người dùng hoặc tổ chức.

Mỗi dòng nói rõ người làm (hiện tên người đó), việc đã làm và đối tượng (tên tổ chức, tên bộ tài liệu, tên tài liệu, tên thành viên, email được mời), kèm thời gian. Hiển thị thành một câu đọc được bằng cả tiếng Việt và tiếng Anh, ví dụ "An đã tạo bộ tài liệu Phác đồ nội trú". Nếu người làm là quản trị hệ thống thao tác trong tổ chức mà họ không thuộc về, dòng đó phải cho thấy việc này làm bằng quyền quản trị. Nếu tài khoản người làm sau đó bị xóa thì dòng vẫn còn, chỉ không còn tên người làm.

Quy tắc ghi:

- Chỉ ghi khi thay đổi đã thực sự xảy ra. Thao tác bị từ chối hoặc bị lỗi (ví dụ không đủ quyền, người chủ sở hữu cuối cùng cố rời đi) không để lại dòng nào.
- Việc ghi và việc thay đổi là một: không được có thay đổi mà thiếu dòng nhật ký, và không có dòng nhật ký cho thay đổi không xảy ra.
- Chỉ xem thì không ghi (ví dụ quản trị viên đọc hội thoại của người dùng không để lại dấu vết).
- Nhật ký không bao giờ bị mất theo đối tượng của nó: xóa tổ chức, xóa bộ tài liệu hay xóa người dùng rồi thì các dòng cũ vẫn còn.

## Ai xem được gì

- Mỗi người có trang "Hoạt động" trong thanh bên: các thay đổi liên quan tới chính mình, tức là những thay đổi mà mình là đối tượng (vai trò của mình bị đổi, mình bị xóa khỏi tổ chức, mình tham gia tổ chức, các thay đổi trên bộ tài liệu cá nhân của mình, tài khoản mình bị khóa hoặc đổi hạn mức). Không thấy việc của người khác. Chưa có gì thì hiện "Chưa có hoạt động nào."
- Mỗi tổ chức có thêm tab "Nhật ký" cho chủ sở hữu và biên tập viên: toàn bộ thay đổi trong tổ chức đó. Thành viên thường không thấy tab này và không đọc được nhật ký của tổ chức, dù có gọi thẳng vào. Người ngoài tổ chức không biết tổ chức đó có tồn tại.
- Quản trị hệ thống có thêm tab "Nhật ký" ở trang quản trị: toàn bộ nhật ký của mọi tổ chức và mọi người dùng, kể cả tổ chức đã bị xóa. Người dùng thường không xem được, dù có gọi thẳng vào.

## Cách hiển thị

Dòng mới nhất nằm trên cùng. Mỗi lần tải 50 dòng, còn nữa thì có nút "Xem thêm" để tải tiếp. Không tải được thì báo lỗi rõ ràng.
