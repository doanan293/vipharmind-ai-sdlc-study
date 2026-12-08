# Phân quyền thành viên trong tổ chức

Ứng dụng đã có tổ chức: một nhóm người (ví dụ khoa Dược của một bệnh viện) dùng chung bộ tài liệu, và trang tổ chức có tab Thành viên liệt kê tên, email, vai trò của từng người. Hiện tab này chỉ để xem. Tôi muốn thêm phần phân quyền cho các thành viên đó.

## Ba vai trò

Mỗi thành viên có đúng một trong ba vai trò: chủ sở hữu, biên tập viên, thành viên. Chủ sở hữu có quyền cao nhất, rồi đến biên tập viên, rồi thành viên. Người tạo tổ chức mặc định là chủ sở hữu. Người vào tổ chức theo lời mời nhận vai trò ghi trong lời mời.

## Ai được làm gì

- Chỉ chủ sở hữu được đổi vai trò của một thành viên (lên hay xuống đều được, kể cả cho chủ sở hữu khác) và được xoá một thành viên khỏi tổ chức. Biên tập viên và thành viên thường không được: họ chỉ xem danh sách, không thấy ô đổi vai trò hay nút xoá, và nếu cố gọi thẳng thì bị từ chối.
- Chủ sở hữu đổi vai trò ngay trong danh sách thành viên và thấy kết quả ngay; tải lại trang vẫn đúng vai trò mới.
- Xoá thành viên phải có bước xác nhận (hộp thoại hỏi lại, nói rõ người đó sẽ mất quyền truy cập tổ chức) để tránh bấm nhầm. Chủ sở hữu không tự xoá chính mình bằng nút này.
- Bất kỳ thành viên nào cũng được tự rời tổ chức, có bước xác nhận. Rời xong thì tổ chức biến khỏi danh sách tổ chức của người đó và họ không còn thấy bộ tài liệu của tổ chức.

## Quy tắc quan trọng: luôn còn ít nhất một chủ sở hữu

Một tổ chức không bao giờ được ở trạng thái không có chủ sở hữu, vì khi đó không ai quản lý được nó nữa. Vì vậy:

- Chủ sở hữu cuối cùng không được rời tổ chức.
- Chủ sở hữu cuối cùng không bị xoá khỏi tổ chức và không bị hạ vai trò.
- Khi bị chặn như vậy, người dùng thấy một thông báo dễ hiểu bảo rằng tổ chức cần ít nhất một chủ sở hữu và hãy giao quyền chủ sở hữu cho người khác trước.
- Nếu tổ chức có từ hai chủ sở hữu trở lên thì từng người trong số đó rời đi hoặc bị hạ vai trò đều được (miễn là vẫn còn một người).

## Hiệu lực ngay

Thay đổi có hiệu lực ngay ở lần thao tác kế tiếp của người bị ảnh hưởng, không phải đăng nhập lại. Người vừa bị xoá khỏi tổ chức mà mở lại trang tổ chức thì không còn vào được (như người ngoài chưa từng tham gia). Người vừa bị hạ vai trò thì mất ngay các quyền của vai trò cũ.

## Trường hợp biên

- Đổi vai trò thành chính vai trò hiện tại thì không có gì thay đổi và không báo lỗi.
- Xoá hoặc đổi vai trò một người không còn là thành viên (ví dụ vừa có người khác xoá họ) thì báo không tìm thấy thành viên.
- Người không thuộc tổ chức không biết được tổ chức đó có tồn tại, cũng không thử rời hay quản lý được.
- Mọi thay đổi vai trò, xoá và rời tổ chức được ghi vào nhật ký của tổ chức mà chủ sở hữu và biên tập viên đọc được (ai làm, với ai, đổi từ vai trò nào sang vai trò nào).
