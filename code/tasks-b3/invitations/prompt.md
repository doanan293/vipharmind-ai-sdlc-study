# Mời thành viên vào tổ chức qua email

Trong ViPharmind, một tổ chức (ví dụ khoa dược của một bệnh viện) có các thành viên với ba vai trò: chủ sở hữu,
biên tập viên và thành viên. Tôi muốn người trong tổ chức mời thêm đồng nghiệp bằng địa chỉ email, người được mời
nhận thư, mở liên kết, xem lời mời rồi chấp nhận hoặc từ chối. Chức năng nằm ngay trong trang của tổ chức, cho những
người đã thuộc tổ chức đó.

## Ai mời được ai

- Chủ sở hữu mời được người khác ở bất kỳ vai trò nào (chủ sở hữu, biên tập viên, thành viên).
- Biên tập viên mời được biên tập viên và thành viên, không mời được ai làm chủ sở hữu.
- Thành viên thường chỉ mời được người khác làm thành viên.
- Người không thuộc tổ chức thì không mời được, không xem được danh sách lời mời của tổ chức đó, và với họ tổ chức
  như không tồn tại. Quản trị viên toàn hệ thống thì được như chủ sở hữu.
- Khi một thành viên thường mời, lời mời chưa được gửi đi ngay. Nó nằm ở trạng thái "Chờ duyệt" cho tới khi một chủ sở
  hữu hoặc biên tập viên duyệt. Duyệt xong thì thư mới được gửi; từ chối thì lời mời đóng lại và không có thư nào đi
  ra. Người mời phải thấy rõ lời mời của mình đang chờ duyệt. Lời mời của chủ sở hữu và biên tập viên thì gửi thư ngay.

## Người được mời

- Thư mời nêu tên người mời, tên tổ chức, vai trò sẽ nhận và có một liên kết riêng. Mỗi liên kết chỉ dùng cho một lời
  mời, không đoán ra được.
- Ai cầm liên kết cũng mở được trang xem trước mà không cần đăng nhập. Trang này chỉ cho biết tên tổ chức, người mời
  là ai, vai trò, và địa chỉ email được mời ở dạng che bớt (chỉ lộ chữ cái đầu và tên miền), để người nhận nhận ra mình
  mà người khác nhặt được liên kết không biết email đầy đủ.
- Muốn chấp nhận hay từ chối, người đó phải đăng nhập bằng đúng tài khoản có email được mời (đã xác minh, không phân
  biệt hoa thường). Chưa có tài khoản thì được hướng tới đăng ký. Đăng nhập bằng tài khoản khác thì bị từ chối và được
  báo lời mời dành cho email khác; họ không trở thành thành viên.
- Chấp nhận: người đó vào tổ chức ngay với đúng vai trò trong lời mời, tổ chức hiện trong danh sách tổ chức của họ
  và vẫn còn sau khi tải lại trang. Từ chối: không vào tổ chức, lời mời đóng lại.
- Lời mời có hạn, khoảng một tuần kể từ lúc thư được gửi. Liên kết quá hạn, đã bị thu hồi, đã dùng rồi hoặc đã bị
  từ chối thì không dùng được nữa; trang hiện thông báo "Lời mời không còn hiệu lực".

## Quản lý lời mời

- Chủ sở hữu và biên tập viên xem được mọi lời mời của tổ chức, kèm email được mời, vai trò, trạng thái (chờ duyệt,
  đã gửi, đã chấp nhận, đã từ chối, bị từ chối duyệt, đã thu hồi, hết hạn), người mời và hạn dùng. Thành viên thường chỉ
  thấy những lời mời do chính mình gửi.
- Một địa chỉ email chỉ có một lời mời đang mở trong cùng một tổ chức; mời lại khi lời mời cũ chưa đóng thì bị từ chối
  và có thông báo rõ. Lời mời cũ đã đóng (từ chối, hết hạn, thu hồi) thì mời lại được.
- Không mời được người đang là thành viên của tổ chức; có thông báo rõ.
- Chủ sở hữu, biên tập viên và chính người đã gửi được thu hồi lời mời đang chờ duyệt hoặc đã gửi; thu hồi xong liên
  kết trong thư hết dùng. Thành viên thường không thu hồi được lời mời của người khác.
- Gửi lại: với lời mời đã gửi hoặc đã hết hạn, những người trên được gửi lại một thư mới với liên kết mới và hạn mới;
  liên kết cũ thôi dùng được.
- Không được gửi dồn dập quá nhiều lời mời trong thời gian ngắn, cả từ một người mời lẫn tới một địa chỉ email, để
  tránh bị lạm dụng làm thư rác. Vượt giới hạn thì báo thử lại sau, không gửi thư.
- Nếu thư không gửi đi được thì báo lỗi và lời mời không bị coi là đã gửi.
- Thư mời có tiếng Việt và tiếng Anh, theo ngôn ngữ người mời đang dùng.
- Mọi thao tác mời, duyệt, từ chối, thu hồi, gửi lại và chấp nhận đều được ghi vào nhật ký hoạt động của tổ chức.
