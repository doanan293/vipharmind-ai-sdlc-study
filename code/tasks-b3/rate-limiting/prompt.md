Tôi là người vận hành ViPharmind. App hiện gửi mã xác minh qua email và SMS (khi đăng ký, quên mật khẩu, đăng nhập bằng số điện thoại, đổi email hay số điện thoại) và cho phép đăng nhập bằng mật khẩu. Hiện ai cũng có thể bấm gửi mã liên tục hoặc thử mật khẩu vô hạn lần. Tôi lo hai chuyện: người xấu dùng app để spam email, tin nhắn của người khác, và người xấu đoán mật khẩu. Tôi muốn có giới hạn cho cả hai.

Gửi mã:
- Sau khi một mã vừa được gửi tới một địa chỉ, người dùng phải chờ khoảng một phút mới được xin mã tiếp cho cùng việc đó. Ở bước nhập mã, nút "Gửi lại mã" phải cho thấy còn phải chờ bao lâu (đếm ngược) và không bấm được trong lúc chờ. Nếu cố gửi sớm hơn thì bị từ chối, không có thư hay tin nhắn mới nào được gửi. Việc phải chờ này chỉ áp dụng khi xin lại mã cho cùng một việc: ví dụ tôi vừa nhận mã xác minh email xong, nếu tôi bấm quên mật khẩu ngay thì vẫn nhận được mã đặt lại mật khẩu, không bị bắt chờ.
- Một địa chỉ email hay số điện thoại chỉ nhận tối đa 5 mã trong một giờ, tính chung mọi việc (xác minh, quên mật khẩu, đổi liên hệ).
- Một máy (một địa chỉ mạng) chỉ được yêu cầu gửi tối đa 20 mã trong một giờ, dù gửi cho nhiều địa chỉ khác nhau.
- Giới hạn áp dụng như nhau cho địa chỉ chưa có tài khoản, để không ai dò được địa chỉ nào đã đăng ký.
- Nếu hệ thống gửi thư hay tin nhắn không thành công vì lỗi phía nhà cung cấp, người dùng không bị mất lượt của chính địa chỉ đó.
- Lời mời vào tổ chức cũng bị giới hạn: gửi hay gửi lại lời mời cho cùng một địa chỉ tối đa 5 lần một giờ, và mỗi người mời tối đa 20 lời mời một giờ.

Đăng nhập sai:
- Sai mật khẩu liên tiếp khoảng 10 lần trong 15 phút thì tài khoản đó (và cả máy đó) bị khóa tạm: trong lúc khóa, kể cả nhập đúng mật khẩu cũng bị từ chối. Hết 15 phút thì tự mở lại.
- Nhập sai vài lần (ít hơn mức trên) rồi nhập đúng thì đăng nhập bình thường.
- Đoán mật khẩu ở bước xác minh email cũng tính như đăng nhập sai.

Khi bị chặn, người dùng phải thấy một thông báo rõ ràng bảo họ chờ và thử lại sau, không phải màn hình lỗi chung chung. Hệ thống cũng cần báo cho người gọi biết phải chờ bao nhiêu giây.
Các bộ đếm cũ tự được dọn khi chạy việc bảo trì hàng ngày.
