Tôi vận hành ViPharmind. Người dùng và tổ chức (ví dụ khoa Dược của một bệnh viện) tự soạn các bộ tài liệu của mình. Hiện bộ tài liệu của tổ chức chỉ là bản nháp: chỉ chủ sở hữu và biên tập viên của tổ chức thấy, thành viên thường không thấy gì. Tôi muốn một bộ tài liệu có thể được chia sẻ ra rộng hơn, và việc đó có kiểm soát.

Mỗi bộ tài liệu có một mức "ai được thấy", người có quyền sửa bộ tài liệu chọn ở trang của bộ tài liệu đó:
- Riêng tư: như hiện nay. Bộ tài liệu cá nhân thì chỉ chủ của nó thấy. Bộ tài liệu của tổ chức thì chỉ chủ sở hữu và biên tập viên của tổ chức thấy, coi như bản nháp.
- Cả tổ chức: chỉ có với bộ tài liệu thuộc về một tổ chức. Mọi thành viên của tổ chức, kể cả thành viên thường, đều thấy bộ tài liệu này trong danh sách bộ tài liệu và dùng nó làm nguồn khi hỏi chatbot. Người ngoài tổ chức vẫn không thấy. Bộ tài liệu cá nhân không có lựa chọn này.
- Công khai: mọi người dùng của hệ thống đều thấy và tìm trong đó được. Mức này nhạy cảm vì nội dung ra khỏi tổ chức, nên chỉ admin hệ thống (superadmin) mới được đặt. Chủ sở hữu hay biên tập viên của tổ chức, kể cả chủ bộ tài liệu cá nhân, đều không được tự công khai bộ tài liệu của mình; họ không thấy lựa chọn đó, và nếu cố gọi trực tiếp thì bị từ chối.

Quy tắc khác:
- Chỉ người có quyền sửa bộ tài liệu mới đổi được mức này. Thành viên thường của tổ chức chỉ xem, không đổi được, dù bộ tài liệu đã chia sẻ cho cả tổ chức.
- Đổi lại về riêng tư thì thành viên thường lập tức không thấy nữa. Lựa chọn được giữ sau khi tải lại trang.
- Nếu superadmin đã công khai một bộ tài liệu của tổ chức, chủ sở hữu hay biên tập viên của tổ chức vẫn rút nó về cả tổ chức hoặc riêng tư được (nội dung là của họ); họ chỉ không tự công khai được. Rút về thì người ngoài tổ chức lập tức không thấy nữa.
- Bộ tài liệu hệ thống của ViPharmind (bộ thuốc chuẩn có sẵn) luôn công khai và không ai đổi được mức này.
- Mỗi lần đổi mức đều được ghi vào nhật ký hoạt động của tổ chức, để chủ tổ chức biết ai đã chia sẻ hay công khai cái gì.
- Tên mức hiện đúng chữ người dùng hiểu ("Riêng tư", "Cả tổ chức", "Công khai") và có ở cả tiếng Việt lẫn tiếng Anh.
