# B3: dữ liệu nằm ở đâu, dọn thế nào

Kết quả thí nghiệm không nằm trong repo (quá lớn: mỗi lượt có bản sao ViPharmind, node_modules, môi trường Python).
Agent không được chạy trong thư mục home (bộ chạy chặn), nên dữ liệu chạy nằm ở `/var/tmp/b3`. Thư mục này không bị xóa khi
khởi động lại máy, khác với `/tmp`.

| Đường dẫn | Chứa gì | Dọn khi nào |
|---|---|---|
| `/var/tmp/b3/` | toàn bộ lượt chạy: `pilot2/`, `calibration/`, sau này `main/` | sau khi đã lưu số liệu và bằng chứng cần cho báo cáo |
| `/var/tmp/b3/main/runs/*/*/*/r*/snapshots/`, `/var/tmp/b3/snapshot-grading/` | phân tích khám phá: cây mã và điểm tại mỗi vòng góp ý (`grade_snapshots.py`), và đầu ra của giám khảo khi chấm các cây đó (tên không lộ nhánh) | cùng lúc với `/var/tmp/b3/main` |
| `~/b3-work/` | script điều phối (`scripts/resume.sh` chạy tiếp, `scripts/stop.sh` dừng hết, `calib.py`), log (`logs/`) | cuối dự án |
| `~/personal/resource/b3-pilot-archive-2026-11-26/` | bản lưu một phần pilot 1 (2026-11-26) | cuối dự án |
| Docker: project tên `b3-*` | Postgres, Qdrant của app khi chấm (thường tự dừng sau mỗi lượt) | khi thấy còn sót |
| Docker: container `b3-agent-*` (nhãn `b3.agent`) | mỗi lượt agent là một `docker run --rm`; chỉ còn sót khi harness bị giết | `stop.sh` hoặc `sdlc-harness b3 sandbox clean` |
| Docker: image `b3-agent:1`, container `b3dind`, volume `b3dind-data`, `b3cache-npm`, `b3cache-uv`, network `b3net` | hạ tầng sandbox dùng chung (xem dưới); tên không bắt đầu bằng `b3-` nên `stop.sh` không xóa | cuối dự án |

## Sandbox của agent

Agent không chạy trực tiếp trên máy: mỗi lượt là một container của image `b3-agent:1`, chỉ mount cây
`work/`, HOME của lượt (`config/home`), `/tmp` riêng (`config/tmp`) và hai cache gói (npm, uv). Docker cho
agent (testcontainers, compose) là một daemon riêng `b3dind` (docker:dind), agent không thấy socket của máy.
Cài gói (`uv sync`, `npm ci`) của cây chạy cũng làm trong image. claude đăng nhập bằng token dài hạn,
truyền qua biến môi trường, mỗi tài khoản một file: 1 = Teams `~/.config/claude/oauth-token-sun` (dùng trước,
mỗi khi còn quota), 2 = Max `~/.config/claude/oauth-token` (dự phòng); đổi đường dẫn:
`SDLC_CLAUDE_TOKEN_FILES="1=...,2=..."`. Tài khoản hết quota được đo (lệnh gọi 1 token) và nghỉ tới lúc reset
5 giờ hoặc 7 ngày + 30 giây (1 phút..6 giờ; đo lỗi hay vẫn còn quota: 5 phút), rồi được thử lại; đặt
`SDLC_CLAUDE_COOLDOWN_S` thì nghỉ cố định chừng đó giây; agent và giám khảo dùng chung trạng thái này; `meta.json` của mỗi lượt / phiên giám khảo ghi số tài
khoản. Max bị giới hạn theo tuần: khi mức dùng 7 ngày đạt 70% (`SDLC_CLAUDE_WEEKLY_CAPS="2=0.70"`) thì không
chọn Max nữa cho tới lúc reset tuần (đo bằng một lệnh gọi 1 token, lưu kết quả 5 phút, đo lại mỗi 30 phút; đo
lỗi thì nghỉ Max 5 phút); phiên đang chạy không bị dừng. Không có file Teams thì chỉ dùng Max như trước. Harness không đọc hay ghi `~/.claude/.credentials.json`
nữa. agy vẫn chép file token vào HOME của lượt.

```bash
code/harness/docker/agent/build.sh        # dựng image (một lần; khi đổi phiên bản claude/agy/codex/uv)
uv run sdlc-harness b3 sandbox up         # dựng b3dind, cache, nạp image Postgres/Qdrant (b3 run tự gọi)
uv run sdlc-harness b3 sandbox clean      # xóa container agent sót và container/volume agent để lại trong b3dind
uv run sdlc-harness b3 run ... --no-docker  # chỉ để gỡ lỗi: agent chạy thẳng trên máy như trước
```

Giới hạn mỗi container: `B3_AGENT_MEMORY` (mặc định `6g`), `B3_AGENT_CPUS` (`2`); image: `B3_AGENT_IMAGE`.

Những thứ **giữ lại** nằm trong repo: nhiệm vụ và bản cài đặt khác (`code/tasks-b3/`), báo cáo kiểm judge
(`code/tasks-b3/*/calibration/report.json`), số liệu tổng hợp và báo cáo trong `docs/b3/`.

## Dọn cuối dự án

```bash
# dừng mọi tiến trình B3 (cả agent, phiên Opus, app, container còn sót)
~/b3-work/scripts/stop.sh
# container còn sót
docker ps -a --format '{{.Names}}' | grep '^b3-' | xargs -r docker rm -f
docker volume ls -q | grep '^b3-' | xargs -r docker volume rm
# hạ tầng sandbox
docker rm -f b3dind; docker volume rm b3dind-data b3cache-npm b3cache-uv; docker network rm b3net
docker rmi b3-agent:1 docker:29.10.1-dind
# dữ liệu chạy và script
rm -rf /var/tmp/b3 ~/b3-work ~/personal/resource/b3-pilot-archive-2026-11-26
```
