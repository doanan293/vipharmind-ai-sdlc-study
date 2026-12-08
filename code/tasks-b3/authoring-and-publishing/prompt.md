Tôi vận hành ViPharmind. Người dùng và tổ chức đã tạo được bộ tài liệu của riêng mình, nhưng bộ đó đang trống và chatbot không có gì để tìm trong đó. Tôi muốn người có quyền tự viết tài liệu ngay trong app, hoặc tải tệp có sẵn lên, rồi bấm xuất bản để chatbot trả lời dựa trên chính những tài liệu đó, có trích dẫn.

Soạn tài liệu:
- Trong trang của một bộ tài liệu có phần Tài liệu: danh sách các tài liệu (tên, số ký tự, lần sửa gần nhất) và nút thêm tài liệu mới. Bấm vào một tài liệu để sửa, có nút xóa.
- Một tài liệu có: tiêu đề (bắt buộc), loại tài liệu (chuyên luận về thuốc, chuyên luận chung, hoặc tờ hướng dẫn), nguồn và đường dẫn nguồn (không bắt buộc), và nội dung viết bằng Markdown (bắt buộc). Trình soạn thân thiện cho người không rành Markdown: có thanh công cụ cho tiêu đề, chữ đậm, chữ nghiêng, danh sách và bảng; viết xong lưu lại thì nội dung vẫn còn khi mở lại.
- Tải tệp: tôi chọn tệp .md, .markdown hoặc .txt (mã hóa UTF-8, tối đa 1 MB). App lấy tiêu đề từ dòng đầu tiên bắt đầu bằng "# " (tệp .txt thì lấy từ tên tệp bỏ đuôi) và đổ nội dung vào trình soạn để tôi xem lại, sửa rồi mới lưu; chưa lưu thì chưa có tài liệu nào được tạo. Tệp sai loại, không phải UTF-8, rỗng hoặc quá lớn thì báo lỗi dễ hiểu.
- Giới hạn: mỗi tài liệu tối đa 200.000 ký tự, mỗi bộ tối đa 100 tài liệu. Số ký tự của các tài liệu cũng tính vào hạn mức văn bản của chủ bộ, cái mà thanh hạn mức ở trang danh sách bộ tài liệu đang hiển thị; vượt thì báo hết hạn mức chứ không lưu. Sửa một tài liệu chỉ tính phần tăng thêm.
- Tên tài liệu trong cùng một bộ có thể trùng nhau, app tự xử lý để không đè lên nhau.

Xuất bản:
- Có nút Xuất bản. Bấm thì việc xử lý chạy nền, tôi thấy tiến độ theo từng bước (chuẩn bị nội dung, chia đoạn, tạo vector, lập chỉ mục, xuất bản) cho đến khi báo "Đã xuất bản bản N", hoặc báo lỗi nếu hỏng. Tôi không phải ngồi chờ trên một trang bị treo.
- Tài liệu được chia thành các đoạn theo tiêu đề Markdown; bảng được giữ nguyên. Sau khi xuất bản, chatbot tìm được trong bộ đó và câu trả lời trích dẫn đúng tên tài liệu và mục. Tài liệu sửa hoặc thêm mà chưa xuất bản thì chatbot chưa thấy. Bảng thuật ngữ và tên thông dụng của bộ vẫn được dùng khi xuất bản như hiện nay; ở tab Tên thông dụng, tôi chọn các mục của tài liệu (ví dụ "Paracetamol › Liều dùng") để tên đó trỏ tới.
- Bộ chưa có tài liệu nào thì không xuất bản được, báo rõ lý do. Mỗi bộ chỉ chạy một lần xuất bản tại một thời điểm: bấm tiếp khi đang chạy thì báo bộ đang được xuất bản. Nếu một lần xuất bản bị treo quá vài phút (máy chủ tắt giữa chừng) thì không được chặn mãi, lần bấm sau được thay chỗ nó. Xuất bản lại khi nội dung không đổi thì không tạo thêm bản mới.
- Có danh sách các bản phát hành của bộ (số bản, thời điểm, bản nào đang dùng) và nút quay lui về bản trước: chatbot lập tức trả lời theo bản cũ. Chỉ có một bản thì quay lui báo là không có bản trước.
- Superadmin xem được ở trang quản trị danh sách các lần xuất bản gần đây (bộ nào, trạng thái, bước, tiến độ, lỗi nếu có).

Quyền:
- Bộ cá nhân: chủ bộ làm được tất cả.
- Bộ của tổ chức: chỉ người có vai trò biên tập trở lên (và chủ tổ chức) được thêm, sửa, xóa tài liệu, xuất bản và quay lui. Thành viên thường chỉ xem được danh sách tài liệu, nội dung và các bản phát hành của bộ nếu bộ đó hiển thị cho họ; các nút sửa, xuất bản không hiện hoặc không dùng được với họ. Người không thuộc tổ chức thì với họ bộ riêng của tổ chức coi như không tồn tại.
- Bộ hệ thống (dược thư dùng chung) chỉ đọc, không ai soạn hay xuất bản trong app. Superadmin được làm như chủ bộ ở các bộ khác.
- Xóa bộ tài liệu thì tài liệu của nó cũng bị xóa theo.

Nhật ký hoạt động của tổ chức ghi: thêm, sửa, xóa tài liệu; xuất bản; quay lui, kèm tên bộ và số bản.
