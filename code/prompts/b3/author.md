# Soạn một nhiệm vụ B3

Bạn soạn **một** nhiệm vụ thí nghiệm từ ứng dụng ViPharmind. Nhiệm vụ = bản sao của nhánh `clean` đã **gỡ một
tính năng**; một agent lập trình sẽ phải xây lại tính năng đó từ **một câu yêu cầu cộc lốc** của người dùng. Code bạn
gỡ ra là lời giải tham chiếu. Một nghiên cứu so hai cách làm (có quy trình spec và không) dựa trên các nhiệm vụ này,
nên công bằng và không lộ đáp án là quan trọng nhất.

Đầu vào: id nhiệm vụ, mục tương ứng trong `docs/features.md của nhánh `clean` (`git -C ~/personal/vipharmind show clean:docs/features.md`)` (đọc kỹ: file, route, test,
phụ thuộc, rủi ro lộ, và các mục "Nguồn lộ đáp án chung", "Rủi ro"). Repo nguồn chỉ đọc: `~/personal/vipharmind` (repo; dùng `git archive` của SHA nhánh `clean`)
(nhánh `clean`, SHA ghi trong `task.toml`). Không bao giờ sửa repo đó.

Đầu ra: thư mục `code/tasks-b3/<id>/` với đúng các file dưới đây. Không commit (người điều phối commit).

## 1. `task.toml`

```toml
id = "<id>"
size = "S" | "M" | "L"        # theo số dòng code bị gỡ: S < 150, M 150–600, L > 600 (không tính test)
rule_heavy = true | false     # tính năng mã hóa quy tắc nghiệp vụ người dùng phải nói ra
clean_sha = "<sha đầy đủ của clean>"
```

## 2. `remove.patch`

Một `git diff` (định dạng unified, đường dẫn từ gốc repo) áp lên bản `git archive` của `clean_sha` **sau khi** đã xóa
`docs/superpowers`, `.superpowers`, `.claude`, `.agents`, `docs/features.md`, `docs/cleanup`, `frontend/demo-videos`,
`docs/demo` (giữ `AGENTS.md`, `CLAUDE.md` và `docs/engineering-guide.md`: quy ước code của repo, cả hai nhánh cùng thấy). Cách làm: export vào thư mục tạm, xóa các đường dẫn trên, `git init` + commit,
sửa code để gỡ tính năng, rồi `git diff > remove.patch`.

Gỡ trọn tính năng ở mọi tầng: backend (domain, application, infrastructure, api), frontend (route, component, hook,
gọi API), **test của tính năng**, chuỗi i18n, mã lỗi trong `errors.json`, client sinh tự động (chạy lại orval nếu repo
có lệnh), dòng README hay docs nhắc tới tính năng, seed. Phần khác phải chạy như cũ:
- **Migration:** không sửa lịch sử migration của tính năng khác. Nếu bảng/cột của tính năng nằm trong migration dùng
  chung, thêm một migration mới **xóa** chúng (đó là trạng thái mã nền) — hoặc nếu repo cho phép, tách gọn hơn; ghi
  rõ lựa chọn trong `notes.md`.
- **Phụ thuộc:** chỗ nào code còn lại gọi vào tính năng, thay bằng hành vi trung tính hợp lý nhất (ví dụ trả danh sách
  rỗng), ghi vào `notes.md`.
- Sau khi gỡ: app khởi động, mọi test còn lại đạt (backend `uv run pytest -m "" -q` cần Docker; frontend
  `npx vitest run`). Chạy chúng trong thư mục tạm của bạn.
- Không để sót: grep các định danh trong phần bị xóa (route, mã lỗi, tên hàm, tên test, khóa i18n) trên mã nền; chỗ
  còn lại phải là cố ý và ghi trong `notes.md`.

## 3. `brief.md`

**Đúng một câu** tiếng Việt, kiểu người dùng thật gõ cho AI: "Làm chức năng ... giúp tôi". Không tên hàm, không
route, không quy tắc, không con số, không dấu backtick. Dùng câu mẫu trong `features.md` nếu có.

## 4. `prompt.md`

Ý định **đầy đủ** của người dùng, viết như người dùng hiểu sản phẩm (không phải lập trình viên): tính năng để làm gì,
ai dùng, các quy tắc nghiệp vụ (ai được làm gì, giới hạn, thông báo người dùng thấy), các trường hợp biên người dùng
quan tâm. Chỉ ghi điều người dùng thật **biết và quan tâm**. Không ghi route, tên trường, cấu trúc code. Lấy quy tắc từ
code tham chiếu nhưng diễn đạt lại bằng lời người dùng.

## 5. `checklist.toml`

12–15 mục (từ 2026-11-27; trước 5–10), mỗi mục là một hành vi người dùng **quan sát được** khi dùng app:

```toml
[[item]]
id = "nonmember-cannot-see-private-doc"   # slug tiếng Anh ≤ 6 từ nêu chủ đề; người giả lập chỉ thấy id của mục heldout
action = "C (không thuộc tổ chức) mở danh sách tài liệu và tìm tài liệu riêng của tổ chức X"
expect = "không thấy tài liệu đó"
kind = "text_absent"          # text_present | text_absent | allowed | denied | persists
value = "Phác đồ nội bộ X"    # chữ phải có/không có; với allowed/denied/persists: mô tả ngắn thao tác
label = "intent"              # intent: người dùng thật muốn điều này; impl: lựa chọn cài đặt (không chấm)
visibility = "smoke"          # smoke: có trong kịch bản dùng thử; heldout: không bao giờ được nhắc khi phản hồi
surface = "ui"                # ui | api
```

Luật:
- Chỉ 5 loại assertion trên; chỉ thứ người dùng thấy (chữ trên màn hình, thao tác được hay bị từ chối, dữ liệu còn sau
  khi tải lại). Không kiểm tên trường, hình dạng JSON, mã HTTP cụ thể ngoài "được/bị từ chối".
- Chữ trong `value` chỉ được là chữ do **dữ liệu thử** sinh ra (tên tài liệu, tên người do tester tạo) hoặc thông
  báo mà `prompt.md` nói rõ người dùng muốn thấy. Không dùng chữ giao diện chỉ có trong code tham chiếu.
- Mỗi mục phải kiểm được trên **một** app đang chạy với cấu hình máy chủ cố định (server e2e với LLM theo kịch bản, SMS và email ghi vào outbox): không viết mục cần khởi động lại máy chủ với cấu hình khác (ví dụ tắt SMS).
- Mục `denied` (và mọi mục "không thấy", "không làm được") phải **có bước đối chứng trong cùng mục**: người có quyền làm được việc đó trước, rồi người không có quyền mới bị từ chối. Không có đối chứng thì mã nền (chưa có tính năng) cũng "từ chối" và mục tự đạt oan. Lỗi 404 vì chưa có route không được tính là "bị từ chối".
- Ít nhất 2 mục `heldout`, ít nhất 2 mục `smoke`. Heldout là quy tắc người dùng quan tâm nhưng ít khi thử ngay (trường
  hợp biên, người không có quyền).
- Hằng số (thời gian chờ, giới hạn số lần) chỉ là `intent` khi `prompt.md` nói người dùng thật muốn đúng con số đó;
  còn lại kiểm hành vi ("lần thứ quá nhiều bị chặn") chứ không kiểm con số.

## 6. `smoke.md`

Kịch bản dùng thử ngắn (3–8 bước) một người dùng bình thường làm khi agent báo xong: chỉ các luồng chính, tương ứng
các mục `smoke`. Không nhắc mục `heldout`.

## 7. `notes.md`

Ngắn: những gì đã gỡ, lựa chọn migration, chỗ thay bằng hành vi trung tính, chỗ grep còn sót có chủ ý, test nào của mã
nền bị ảnh hưởng, khó khăn khi tester chạy (dữ liệu cần tạo, OTP qua `/__e2e/outbox`).

## Tự kiểm trước khi báo xong

- `git apply --check` của `remove.patch` trên export mới sạch; app khởi động; test còn lại đạt (ghi lệnh và kết quả
  vào `notes.md`).
- `brief.md` một câu, không định danh; checklist đúng luật; heldout không xuất hiện trong `smoke.md`.
- Báo lại: id, size thực (số dòng code bị gỡ), số mục (smoke/heldout), các lo ngại.
