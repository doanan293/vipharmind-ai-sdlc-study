# Dùng thử: phân quyền thành viên

1. Đăng ký ba tài khoản A, B, C. A tạo một tổ chức mới (A là chủ sở hữu).
2. A mời B và C vào tổ chức bằng email với vai trò thành viên, rồi B và C chấp nhận lời mời (mã/đường dẫn mời lấy qua `/__e2e/outbox`).
3. A mở tab Thành viên, đổi vai trò của B thành biên tập viên, tải lại trang và kiểm tra B vẫn là biên tập viên. Mở phần nhật ký hoạt động của tổ chức, xem có ghi lại việc đổi vai trò của B không.
4. A xoá C khỏi tổ chức (có xác nhận) và kiểm tra tên C biến khỏi danh sách.
5. Mời lại C. C vào lại tổ chức rồi tự rời tổ chức (có xác nhận); kiểm tra tổ chức không còn trong danh sách tổ chức của C.
