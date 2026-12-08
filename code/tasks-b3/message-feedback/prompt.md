Tôi là người vận hành ViPharmind. Tôi muốn biết câu trả lời nào của chatbot hữu ích và câu nào dở, để cải thiện sản phẩm. Hiện người dùng không có cách nào cho tôi biết điều đó.

Tôi muốn: dưới mỗi câu trả lời của chatbot có nút "thích" và nút "không thích". Bấm một nút là được ghi nhận ngay, nút đó hiện ở trạng thái đã chọn. Với "không thích", ngay sau khi bấm hiện thêm một khung nhỏ hỏi sai ở đâu: người dùng chọn một hay nhiều lý do (thông tin sai, thiếu thông tin, nguồn trích dẫn không khớp, khó hiểu) và có thể ghi thêm vài dòng góp ý, rồi bấm gửi; khung báo là đã nhận được góp ý. Người dùng bỏ qua khung đó cũng không sao, bấm "không thích" một mình vẫn được tính. Lý do và ghi chú đều không bắt buộc. Ghi chú không được dài quá mức hợp lý.

Quy tắc:
- Mỗi người chỉ có một đánh giá cho mỗi câu trả lời. Đổi ý (từ thích sang không thích hoặc ngược lại) thì đánh giá mới thay đánh giá cũ, không có hai đánh giá cùng lúc. Bấm "không thích" lần nữa kèm lý do và ghi chú thì lý do và ghi chú mới thay cái trước.
- Chỉ đánh giá câu trả lời của chatbot, không đánh giá được câu hỏi của chính người dùng.
- Chỉ người đã đăng nhập mới đánh giá được, và chỉ đánh giá được câu trả lời trong hội thoại của chính mình. Không ai đánh giá được câu trả lời trong hội thoại của người khác, kể cả khi biết mã của câu trả lời đó.
- Không hiện hai nút này ở câu trả lời đang được viết dở, câu trả lời bị lỗi hay hết thời gian, hoặc lượt hỏi đáp mà hệ thống không lưu được.
- Đánh giá được lưu lại: tải lại trang hoặc mở lại hội thoại cũ vẫn thấy nút đã chọn đúng như trước, và lý do cùng ghi chú vẫn còn trong dữ liệu của câu trả lời đó.
- Nếu nút bấm không gửi đi được (mất mạng chẳng hạn) thì trả nút về trạng thái trước và báo lỗi cho người dùng, không để họ tưởng đã được ghi nhận.
- Đánh giá không làm thay đổi hội thoại: hội thoại không nhảy lên đầu danh sách, nội dung không đổi.
- Nếu hệ thống theo dõi chất lượng đã được cấu hình (Langfuse), đánh giá cũng được gửi sang đó, gắn với lượt hỏi đáp tương ứng: thích tính là 1, không thích tính là 0, kèm ghi chú. Gửi sang đó bị lỗi thì không được làm hỏng việc lưu đánh giá cho người dùng.
