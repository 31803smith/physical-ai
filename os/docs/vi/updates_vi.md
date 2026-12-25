# Cập nhật mô hình qua CDN

Các đường dẫn cài mô hình và thông báo giọng nói trong `deploy/product/models.json`
nằm dưới `/opt/pai/`. URL tải, kích thước, tên tệp trong gói và mã băm giữ nguyên.

Trên bản đã đổi tên, dịch vụ giọng nói là `pai-voice.service`.
Kênh phát hành đã ký vẫn là `lamp-voice`. Trình cập nhật giữ tên
`lamp-update.service` và các đường dẫn `/opt/lampOS/update/`,
`/etc/lampOS/update/key.pub` và `/usr/local/lib/lampos/lamp-update-back`.
Không tự đổi tên thư mục cha. Trình cập nhật cần dữ liệu gốc để khôi phục.

Khi có `pai.target`, trình cập nhật đọc trực tiếp `pai-voice.service`,
`PAI_ONBOARDING` và `PAI_ONBOARDING_FILE`. Đường dẫn mặc định là
`/var/lib/pai/voice/onboarding/progress.json`. Trước khi chuyển, trình cập
nhật đọc `lamp-voice.service`, `LAMP_ONBOARDING` và `LAMP_ONBOARDING_FILE`,
mặc định ở `/var/lib/lampOS/voice/onboarding/progress.json`. Chỉ đọc tiến độ
của phiên bản đang cài. Khi đã thiết lập xong và bật hướng dẫn, nếu chưa có
tệp tiến độ thì hoãn cài tác nhân nhưng vẫn cho phép lần cập nhật đầu còn
chờ. Khi đã ghi ít nhất một bước, ngoại lệ này hết hiệu lực. Nếu hướng dẫn
chưa xong, trình cập nhật tạm dừng trước khi tải hoặc khi chờ yên lặng,
tối đa tám lượt. Khi hoàn tất hướng dẫn, có thể lên lịch cài tác nhân lại.

Khi cài mới, địa chỉ phát hành thuộc `autonomous-ai/lampOS` hoặc
`autonomous-ai/physical-ai` đều dùng cùng bản sao trên `cdn.autonomous.ai`.
Tên thẻ và tệp phải hợp lệ. Đèn thử `/lampos/models/<tag>/<file>` trước,
với 5 giây để kết nối và bắt đầu nhận dữ liệu, rồi mới thử địa chỉ gốc.
Khi bản kê đã ký trỏ tới `/lampos/stable/<sequence>/models/<tag>/<file>`,
đèn thử địa chỉ đó rồi bản sao không kèm số bản dựng trước khi thử GitHub.
Địa chỉ CDN không kèm số bản dựng được tải trực tiếp.

Giữ các tệp cũ và kiểm tra kích thước cùng SHA-256 ở cả hai đường dẫn.
Với tệp nén, kiểm tra cả gói và tệp đã giải nén. Sao chép chương trình,
dịch vụ và kỹ năng vào `files/` của từng bản dựng. Chỉ đưa bản kê đã ký
lên CDN sau khi xác minh tất cả bản sao. Thử cài mới, cập nhật và khôi phục
khi đèn không truy cập được GitHub. Xem [quy trình](../updates.md).

# Thử lại bản cập nhật sau khi một dịch vụ không khởi động được

Nếu một dịch vụ đang chạy trước khi cập nhật gặp lỗi lúc khởi động hoặc
systemd tự khởi động lại dịch vụ trước khi thấy nó chạy, đèn khôi phục bản cũ.
Chỉ khi đã khôi phục đủ tệp và bản cũ qua kiểm tra, đèn mới cho phép thử
thêm một lần trong kỳ cập nhật bình thường. Hai lần khởi động nội bộ của
`pai-body` vẫn chỉ tính là một lần cài đặt.

Đèn giữ nguyên bản ghi từ chối. Kênh, số thứ tự, mã commit và bản cũ phải
khớp. Trước khi tải và trước khi chuyển bản, các dịch vụ đã khôi phục phải
đang chạy và không bị giữ. Báo cáo mới nhất của đèn và bộ phận bị lỗi đều
phải còn hạn và ở mức OK. Các kiểm tra khác vẫn giữ nguyên. Không có bộ
hẹn giờ mới. Lỗi kỹ năng, mất điện, lỗi sau khi dịch vụ đã chạy và nguyên
nhân không rõ không được cấp lượt thử này.

Đèn ghi nhận đã dùng lượt thứ hai trước khi đổi tệp. Mất điện, khởi động
lại hoặc yêu cầu từ ứng dụng không tạo lượt thứ ba. Nếu chủ đèn yêu cầu
thử lại hoặc thời gian tạm giữ đã hết, lỗi khởi động trong lần thử đó
vẫn được tính là lần cài thứ hai. Khi cài thành công,
đèn bỏ bản ghi từ chối. Trường `retry` trong `update/status` và `update.status`
ghi số thứ tự bản cập nhật (`sequence`), nguyên nhân ban đầu
(`cause` là `part_unwell`) và số lần cài đặt (`attempts` là 1 hoặc 2).

## Bổ sung các tệp .path và .slice còn thiếu (#11395)

Trên đèn đã dùng `pai.target` và có trình cập nhật được quản lý, trình
cập nhật chỉ bổ sung các tệp còn thiếu từ bảng cài đặt tích hợp khi kích
thước và mã SHA-256 của chính nó khớp với bản phát hành đã ký. Nếu trình
cập nhật cũ đã ghi nhận bản này, trình mới có thể bổ sung trong lượt được
phép tiếp theo có cùng số thứ tự và commit. Đèn vẫn giữ bản trước và các
tệp sao lưu. Mỗi tệp .path cần có unit đích, được bật theo danh sách cài
đặt và bắt đầu sau thời gian theo dõi nếu sản phẩm đang chạy. Đèn giữ
nguyên tệp có sẵn, unit bị khóa và liên kết hợp lệ. Sau khi chờ yên
lặng, đèn kiểm tra lại các vị trí còn trống. Nhật ký ghi tên thư mục
riêng của mỗi mục. Dòng `adding <unit>` cho biết đèn sắp cài tệp và
các liên kết còn thiếu. Nếu đã có mục khác ở vị trí đó, thao tác sẽ dừng.
Đèn dùng liên kết cứng để đưa từng tệp hoặc liên kết
tượng trưng vào vị trí trống. Đến khi xóa nhật ký, đèn vẫn phân biệt
được inode đã cài với tệp khác có cùng nội dung hoặc liên kết khác có
cùng đích. Khi khôi phục, đèn không dừng slice vì có thể vẫn có dịch vụ
đang chạy bên trong.

## Giữ nguyên tệp đã cài khi đổi cấu trúc kho mã

Trình cập nhật so sánh toàn bộ nội dung tệp, kể cả chú thích. Vì vậy, đổi
tên thư mục mã nguồn có thể khiến tệp unit trên đèn bị coi là đã đổi dù
systemd vẫn chạy cùng các lệnh. Một số chú thích, tham chiếu trong kỹ năng
và mã định danh lược đồ vẫn dùng đường dẫn cũ của bản 21233, commit
`0fc31b4f00`.

Báo cáo trên PR so sánh kết quả gộp với hai bản có chữ ký, bản ổn định
và bản mới nhất của `main` đã phát hành trên `lampos-lamp-voice`. Cột PR
so sánh với commit cha thứ nhất của bản gộp. Các thay đổi do PR tạo ra
đứng trước những khác biệt đã có trên nhánh đích. Dấu sao chỉ tệp nguồn
nằm ngoài danh sách có chữ ký của bản tương ứng.

Từ `os/`, chạy `cargo test --locked -p pai-update --test stable_writes` và
`cargo test --locked -p pai-update --lib the_github_stable_feed_moves`.
Các mẫu trong `crates/update/tests/fixtures/21233` lấy từ bảng cài đặt,
trình đóng gói, trình tạo tập lệnh với cả sáu tổ hợp kỹ năng, tác vụ và
đường chạy chung, các tệp Python đã chuẩn bị để cài và lần thử chuyển từ
GitHub sang CDN. Gói kỹ năng cùng 83 tệp unit đã được đối chiếu với bản kê
phát hành có chữ ký.

Trên đèn đã cài Codex hoặc Claude từ bản 21365, trình cập nhật nhận diện
chính xác từng byte của tập lệnh khởi chạy cũ và đưa nó về nội dung bản
21233 mà không cài lại gói. Nếu người dùng đã chỉnh sửa tập lệnh, trình
cập nhật không ghi đè.

Khi chuyển sang CDN, tệp cấu hình bổ sung bỏ tên công tắc cũ khỏi chú thích
(#10932). Tiêu đề lược đồ kỹ năng đổi thành PhysicalAI (#10971). Gói kỹ năng
thêm câu hỏi “what can you do?” vào dòng `when:` của kỹ năng `faq` (#10682).
Trong `skill.toml` của `light-out`, một dòng chú thích nay nói rằng Messages
không đọc `room/presence` và pai-skills giữ tín hiệu đó 20 giây (#11135);
kỹ năng vẫn làm đúng như trước. Phép thử dùng hai mã băm SHA-256 riêng để
kiểm tra gói gốc và gói được cài
trên đèn.

Hai tệp `pai-eyes.service` và `pai-npu.service` của sản phẩm đều thêm
`,gaze` vào `PAI_EYES_NPU` và một dòng chú thích (#10797). Phép thử chỉ áp
dụng những thay đổi này lên hai tệp gốc trước khi so sánh. Khi Store chưa
có mô hình `gaze/`, pai-npu thử lại sau 30 giây rồi tăng gấp đôi thời gian
chờ đến tối đa 30 phút. Mắt chỉ dùng lưới mặt. Khi quay về 21233, đèn
khôi phục hai tệp của bản đó, không có `,gaze`.

Sau đó, hai tệp này thêm `,expression` vào sau `,gaze`, mỗi tệp có dòng chú
thích riêng đặt sau chú thích của `,gaze` (#10790). Phép thử cũng chỉ áp
dụng đúng những thay đổi này. Khi Store chưa có mô hình `expression/`,
pai-npu trả lời yêu cầu này là `unavailable` và thử tải lại sau 30 giây rồi
tăng gấp đôi thời gian chờ đến tối đa 30 phút; mắt hỏi lại mỗi 5 phút, và
việc đọc nét mặt chỉ dùng Blendshape V2. Khi quay về 21233, đèn khôi phục
hai tệp của bản đó, không có `,expression`.

Sau đó, hai tệp này thêm `,activity` vào sau `,expression`, mỗi tệp có dòng
chú thích riêng đặt sau chú thích của `,expression` (#10814). Phép thử cũng
chỉ áp dụng đúng những thay đổi này. Khi Store chưa có mô hình `activity/`,
pai-npu trả lời yêu cầu này là `unavailable` và thử tải lại sau 30 giây rồi
tăng gấp đôi thời gian chờ đến tối đa 30 phút; mắt hỏi lại mỗi 5 phút và
trong lúc đó không đọc hoạt động. Khi quay về 21233, đèn khôi phục hai tệp
của bản đó, không có `,activity`.

Tệp unit của pai-npu không còn `--socket`, và chú thích của pai-control
nêu `npu/app` của bus thay cho `npu.sock` (#10152: `npu.sock` chuyển sang
bus). Tệp unit của pai-npu cũng không còn `--faces-socket`, và chú thích
của nó cùng của pai-eyes nêu `npu/look` của bus thay cho `faces.sock`
(#10152: `faces.sock` chuyển sang bus). Phép thử chỉ áp dụng đúng những
thay đổi này (`stable_writes.rs`, `CHANGED`) sau các thay đổi ở trên.

Trình hỗ trợ camera của mắt cũng chuyển sang bus (#10152): `pai-eyes.service`
truyền `--camera-helper on` thay cho socket của trình hỗ trợ, và chú thích
của nó nêu `camera/reauthorize` của bus. Phép thử chỉ áp dụng đúng hai thay
đổi này (`CHANGED`). Trình hỗ trợ là một unit mà 21233 không có,
`pai-eyes-camera-helper.service`, chạy thường trực và thuộc target; vì không
có tệp mẫu để so, phép thử ghim nội dung đã duyệt của nó bằng SHA-256
(`added_digest`). `pai-eyes-camera.socket` và `pai-eyes-camera@.service` của
21233 không còn được cài.

Không vòng cập nhật nào xóa một unit, và bước chuyển sang tên mới cũng không:
unit mà đèn có nhưng bản dựng không còn mang theo được để nguyên, dù có bật
hay không. Vì vậy một đèn cập nhật từ bản cũ vẫn giữ `pai-eyes-camera.socket`
(hoặc `lamp-eyes-camera.socket` của 21233) đang lắng nghe, cùng mẫu của nó.
Phần còn lại đó không làm gì: socket có `Accept=yes`, nên một kết nối chỉ
khởi chạy mẫu, mà lệnh của mẫu (`pai-eyes reauthorize-camera`) không còn
trong chương trình mắt mới; nó kết thúc bị từ chối, không trả lời gì và không
bao giờ chạm vào camera. Mắt mới không bao giờ kết nối tới đó, và không gì
trong phần còn lại nêu tên, khởi chạy hay chuyển socket cho trình hỗ trợ mới,
vì thế tên của nó là tên riêng. Việc gỡ những unit như vậy là một bước của
trình cập nhật chưa được làm.

`pai-cloud.service` chạy được khi không có tài khoản của bước cài đặt
(#11536, #10751: robot được cài trên mạng nó đang dùng sẽ chỉ chạy bộ
chuyển tiếp cho các agent, bằng khóa của giọng nói). Tệp bỏ dòng
`ConditionPathExists` về tài khoản đó, thêm chú thích nêu lý do, và có thêm
một credential `account` rỗng (`SetCredential=account:\n`), được pai-cloud
hiểu là không có tài khoản. `ExecStartPre` chỉ dừng os-server khi có tài
khoản của bước cài đặt. Phép thử chỉ áp dụng đúng ba thay đổi này
(`CHANGED`). Khi quay về 21233, đèn khôi phục tệp của bản đó, tệp này lại
cần tài khoản.

Tập lệnh namespace của Codex và Claude Code cùng wrapper của OpenClaw đọc
token forwarder riêng của engine mình, `engine-token-<engine>`, trước
`hermes-token` (#10758 phần 2, docs/cloud.md). Phép thử chỉ thêm đúng lần
đọc đó vào dòng token của mỗi tệp (`stable_writes.rs`), trước `CHANGED`;
phần còn lại của mỗi tập lệnh giữ nguyên byte của 21233. Một vòng cập nhật
ghi lại chúng như mọi entry point đã đổi, không cần cài lại.

Hai tệp `pai-eyes.service` và `pai-seen.service` của sản phẩm bỏ tệp ghé
thăm (visits) của mắt, có chủ ý: số lần ghé thăm của mắt theo `seen/opt_in`
(seen.md, "The opt-in on the bus"). pai-eyes mất chú thích của tệp,
`Environment=PAI_EYES_VISITS=`, dòng `EnvironmentFile=` và
`$PAI_EYES_VISITS`; pai-seen mất `ExecStartPre=` và thư mục chạy của nó,
cùng các chú thích. Phép thử chỉ áp dụng đúng những thay đổi này lên các
unit lịch sử, mỗi thay đổi tìm thấy đúng một lần.

Khi cần đổi nội dung, hãy rà soát phần khác
biệt cùng tác động đến cập nhật và khôi phục, giữ nguyên các mẫu lịch sử.
Kết quả khớp từng byte chưa chứng minh rằng có thể hạ phiên bản trên đèn.

## Giao dịch cài sản phẩm 21233 đã ký

Khi trình cập nhật đã xác nhận thấy bản đổi tên có chữ ký trên kênh
ổn định, `serve` ở chế độ áp dụng chọn theo biên nhận sản phẩm đang cài.
Bản dưới 21233 cài sản phẩm 21233 đã ký trước. Hai bản gốc đúng 21233
và 21434 bỏ qua bước này. Nếu bản mới hơn không thuộc danh sách, quá
trình dừng lại. Trình cập nhật giữ nguyên số thứ tự đã xác nhận.

Trong khi giữ khóa, trình cập nhật lưu trình cài đặt và bản kê đã xác
minh, rồi ghi bản nguồn vào `legacy-21233-intent.json`. Khi khởi động
lại, nó dùng các tệp này để khôi phục ngoại tuyến nhật ký tương ứng,
kể cả khi biên nhận đã ghi 21233. Khôi phục kết thúc lượt hiện tại.
Lượt tiếp theo phải xác minh lại quyền cập nhật.

Sau khi chuyển bản, trình cập nhật kiểm tra lại kênh, quyền, bản đã cài
và tình trạng dịch vụ trước khi chạy tác vụ chuyển đổi riêng qua systemd.
Kênh ổn định cần quyền còn hiệu lực cho đèn trên kênh đó, hoặc quyền gate
ghi rõ đèn (gate trước một đợt). Kênh thử nghiệm
GitHub cố định phải khớp số thứ tự đã xác nhận và có quyền còn hiệu lực
ghi rõ đèn. Đèn thử nghiệm ở bản gốc không có ý định cập nhật trung gian
vẫn cần quy trình thủ công. Lệnh thủ công không nhận quyền kênh ổn định.

Khi sản phẩm cũ còn chạy, vòng lặp chỉ dành cho trình cập nhật là nơi duy
nhất báo `update/status` (#12192), ngay từ khi bắt đầu: lần tự xác nhận
sau khi trình cập nhật được nâng cấp được báo là kết quả gần nhất, nên cảnh
báo cập nhật của sản phẩm cũ gửi `self-confirmed`. Mỗi lần thử chuyển đổi
tự động cũng được báo, chỉ bằng các giá trị cố định, không bao giờ kèm nội
dung lý do hoãn vì nội dung đó có thể chứa đường dẫn. Lần thử khởi động
được tác vụ báo `switching` kèm bản sẽ chuyển sang. Lần thử bị hoãn kết
thúc `refused` cho bản trên kênh (`sequence` của bản đó, khi đã đọc bản
kê), và `reason` là bước nó đã tới (`job::Said`):

| `reason` | Lần thử dừng ở đâu |
|---|---|
| `checking` | các bước tự kiểm của đèn (Auto update và quy trình thiết lập, sản phẩm cũ đã ổn định, trình cập nhật đã xác nhận) hoặc khi đọc kênh |
| `fetching` | quyền cập nhật theo đợt: chưa có, hoặc đèn nằm ngoài phần được cấp |
| `switching` | sau khi có quyền, cho đến lúc khởi động tác vụ |

Đèn dưới 21233 cài bước 21233 đã ký rồi đi lại các bước kiểm tra, nên lần
thử dừng ở đó báo `checking`.

Cùng một lý do hoãn lặp lại mỗi 900 giây được coi là cùng một kết quả,
nên cảnh báo của sản phẩm cũ chỉ gửi một lần, và gửi lại khi bước dừng
thay đổi. Khi Auto update tắt, lần thử vẫn kết thúc `not-quiet`, với bản
đang chờ người dùng bấm Update now. Nội dung lý do hoãn vẫn chỉ nằm trong
nhật ký của lamp-update, dạng `automatic migration deferred: …`.

Quy trình thiết lập giữ lại một lần thử chuyển đổi tự động như cách nó giữ
một vòng cập nhật thường (#3689): tối đa `walk::MOST_HELD` lần thử, đếm
trong cùng tệp `walk-held`, sau đó lần thử tiếp tục. Khi Auto update tắt,
mỗi lần người dùng bấm Update now cũng được đếm như vậy. Vòng lặp chỉ dành cho
trình cập nhật không chạy vòng thường nào, nên việc chuyển đổi tự đếm số
lần thử của mình; nếu không, một quy trình thiết lập bỏ dở sẽ giữ việc
chuyển đổi mãi mãi (#12192).

Bước kiểm tra các mục `/run` đã duyệt đọc bảng mount của máy chủ (của
PID 1), không phải của chính trình cập nhật. Trên sản phẩm cũ, sandbox của
dịch vụ cập nhật bind thư mục bus của sản phẩm cũ lên chính nó (`ReadWritePaths`),
nên trong bảng của trình cập nhật, bus luôn là một điểm mount trên mọi đèn.
Điều đó khiến mọi lần thử tự động bị từ chối với `unverified product runtime
path`. Tác vụ chuyển đổi và lệnh `migrate --check` chạy trong namespace của
máy chủ, nơi hai bảng giống nhau (#12192).

Lần chuyển đã giữ (`migration-kept.json`), trình cập nhật đang chờ
(`self.json`) hoặc lần hoàn tác sau rào chắn (`migration-reversed.json` ở
Stopping, Graph, Settings hay Switch) dừng hẳn việc chuyển đổi tự động.
Lần hoàn tác trước rào chắn (Programs hoặc Parking) chưa làm thay đổi gì:
chưa dừng dịch vụ nào, chưa đổi tên kho nào. Nguyên nhân thường chỉ thoáng
qua: lỗi khi lấy quyền, hoặc một
tác tử được bật khi đang chuẩn bị chương trình. Việc chuyển đổi tự động thử
lại sau 6 giờ tính từ thời điểm của biên nhận đó (`switch::retry_allowed`).
Nếu đồng hồ chậm hơn thời điểm biên nhận, đèn tiếp tục chờ.

Một kiểu hoàn tác sau rào chắn cũng được thử lại: lần quay về mà lỗi duy
nhất là Body, vốn đang chạy trước lần chuyển, nay không chạy. Lần quay về
khởi động mọi phần còn lại, xác nhận chúng theo mốc ban đầu không tính Body
(`Before::without_body`), xếp Body vào hàng đợi và kết thúc như một lần
hoàn tác có đánh dấu `body_only` (`switch::body_only_return`). Giọng nói và
các phần khác chạy trên sản phẩm cũ, `migration-active.json` không còn và
các vòng cập nhật bình thường tiếp tục: đèn không bao giờ chỉ chạy vòng của
trình cập nhật để chờ Body. Việc chuyển đổi tự động thử lại khi Body của sản
phẩm cũ chạy và đã qua 6 giờ. Lần chuyển tiếp đó được đánh dấu
`after_body_only`. Lần quay về thứ hai chỉ vì Body, hoặc khi người dùng tự
quay về từ lần chuyển đã giữ (`chosen_return`), dừng hẳn việc chuyển đổi tự
động, để một bản dựng làm hỏng Body không thể lặp mãi. Mọi lỗi khác sau rào
chắn vẫn như trước.

Khi lần quay về đã xác minh các tệp trở lại (kho dữ liệu, thiết lập và văn
bản) và đã khởi động các dịch vụ của sản phẩm cũ, việc sản phẩm cũ khởi động
chậm không bao giờ giữ lần quay về lại (cùng quy tắc như lần chuyển đã giữ,
#9961). Một phần sức khỏe chưa báo lại trong thời gian chờ, số lần khởi động
lại lớn hơn không, hoặc một dịch vụ chưa chạy trong thời gian chờ, mỗi điều
là một dòng (`lamp-update: returned; the old OS did not confirm: ...`), và
lần quay về kết thúc như đã quay về (`switch::back`): không hoàn tác lần
hai, không cô lập và không có `migration-held.json`. Chỉ khi sản phẩm mới
vẫn đang chạy thì mới từ chối ở bước này. Các tệp hoặc kho dữ liệu chưa xác
minh trở lại, hoặc lần kiểm tra điểm gắn kết, vẫn từ chối trước đó như trên.

Mỗi lần kiểm tra khi áp dụng bản cập nhật, trình cập nhật ghi số phiên
bản quyền đã xác minh đúng đối tượng trước khi quyết định tiếp tục.
Lệnh tạm dừng vẫn có hiệu lực khi khởi động lại hoặc đổi máy chủ tải.
Chỉ quyền có số phiên bản cao hơn mới cho phép tiếp tục bản phát hành đó.
Kiểm tra thủ công và quyền sai đối tượng không thay đổi biên nhận.

Trình cài trung gian xác minh bản kê 21233 cố định trên GitHub bằng khóa
của đèn và kiểm tra tệp lamp-update gồm 9.602.800 byte. Khi khôi phục
ngoại tuyến, bên gọi cung cấp lại cả hai tệp. Trình cài kiểm tra trình
cập nhật mới hơn đã xác nhận trước và sau giao dịch. Trình cài cũ chạy
một lượt với chức năng tự cập nhật đã tắt và chức năng ghi cấu hình đã
bật. Bản kê lấy từ thư mục tạm tại chỗ. Các tệp sản phẩm lấy từ địa chỉ
trong bản kê đã ký.

Trước khi cài mới, trình cập nhật lưu biên nhận sản phẩm cũ vào
`legacy-21233-before.json`, thay và kiểm tra trình ghi cấu hình khi đang
giữ khóa, rồi nhả khóa cho giao dịch cũ. Nếu nhật ký 21233 còn tồn tại,
tác vụ khôi phục không thay trình ghi. Nếu bị ngắt sau khi ghi biên nhận
mới, tác vụ khôi phục các trường của sản phẩm cũ trước để biên nhận khớp
với các tệp sau khi hoàn tác. Nhật ký khác, hoàn tác chưa xong hoặc kết quả
tạm giữ đều chặn việc đổi tên. Bên gọi phải kiểm tra riêng tình trạng hoạt
động và quyền thực hiện hiện tại.

## Kiểm tra dữ liệu riêng tư khi đổi tên

Danh sách sao chép gồm cặp tệp mô tả robot, dấu bật sysstat và khóa công khai Store của nhà máy. Nếu thiếu một trong hai tệp mô tả, quá trình đổi tên dừng lại. Khi không chỉ định robot, lần cài đầu đọc cặp tệp cũ trước khi dùng Lamp mặc định, tạo lại các dấu bộ phận và giữ dấu bật sysstat trước khi dọn nhật ký. Các lần cài sau không dùng lại bản sao lưu. Với một dòng `LAMP_SKILLS_STORE=off`, quá trình đổi tên sao chép nguyên tệp và ghi vào nhật ký hai tệp cấu hình mặc định tắt Store cho Cloud và trình quản lý kỹ năng. Phải có cả hai tệp mới được xác nhận. Khi máy thử khởi động lại, chỉ chấp nhận tệp ghi đè ở đường dẫn chính của Cloud khi cấu hình cũ tắt Store và kiểm tra từng byte của cả hai tệp. Cài đặt mới ghi rõ trong tệp sau đó được ưu tiên. Khai báo mâu thuẫn hoặc không nhận diện được sẽ chặn quá trình đổi tên. Giá trị `PAI_SKILLS_STORE=off` được giữ nguyên. Khi cài trực tiếp lần đầu, cả hai cách ghi tắt Store hoặc khai báo mâu thuẫn đều chặn việc ghi tệp sản phẩm. Trình cài đặt kiểm tra khóa công khai Store của nhà máy khi đang giữ khóa cài đặt, sao chép mà không thay thế khóa khác và bỏ qua bản sao lưu cũ trong các lần cài sau.

Quá trình đổi tên mang theo `controls/controls.json`, `controls/controls-pins.json` và `expression/expression.json` riêng của đèn từ `/etc/lampOS/` sang `/etc/pai/`, thay cho bản mặc định của bản dựng. Chân mặc định của bản dựng là của bo v1, nên nếu không mang theo, đèn HAT v2 sẽ đọc ngược công tắc riêng tư và mọi đèn sẽ mất hiệu chỉnh đầu từ nhà máy (`head_pads`, `head_rest`). Các tệp cũ được giữ nguyên, và khi quay lại chỉ các bản mới bị gỡ. `records.json` có ghi đường dẫn nên vẫn dùng bản của bản dựng. Chân của đèn HAT v2 được thêm `button_chip` theo cùng quy tắc mà một vòng cập nhật dùng (`hatv2_buttons::given_text`, #9865), trừ khi tại `/etc/systemd/system/lamp-hatv2-reset.service` có một unit không phải của bộ kit. Khi chân được mang theo đọc BT_3, quá trình chuyển dừng dịch vụ reset thay thế của bộ kit và cất unit của nó theo mã băm thành `lamp-hatv2-reset.service.before-pai`, giữ nguyên liên kết kích hoạt, để Controls mới đọc nút reset ngay sau khi chuyển. Mọi lần quay lại đều đặt unit về đúng từng byte và khởi động lại nó, vì Controls cũ không đọc được BT_3.

Unit đặt mức loa chuyển tên cùng các drop-in của nó (`migration/speaker_unit.rs`). Unit này do image cài, còn bản phát hành không mang các tệp của image, trong khi quá trình đổi tên chuyển hai drop-in của nó, `zz-factory-speaker.conf` (mức của nhà máy) và `zzz-loudness-boost.conf`, vào `pai-cmedia-speaker.service.d/`. Trên đèn làm từ image cũ không có unit nào mang tên đó, nên luật udev cũ chạy unit cũ mà không có hai drop-in: từ lần bật nguồn đầu tiên sau khi đổi tên, loa ở mức -28 dB của image. Giờ chính `lamp-cmedia-speaker.service` của đèn mang tên `pai-cmedia-speaker.service`, và tên cũ là alias của nó, nên luật cũ chạy unit mới với cả hai drop-in. Quá trình đổi tên làm việc này trước lần bật nguồn kế tiếp. Đèn đã đổi tên từ trước được sửa ở vòng cập nhật kế tiếp: vòng đó nạp lại systemd và khởi động lại unit một lần nếu có card loa, nên mức loa trở lại mà không cần tắt bật nguồn. Nội dung unit là của chính đèn, nên mức của từng biến thể hay chỉnh sửa tay được giữ nguyên; nếu cả hai unit cùng có mà khác nhau, cả hai được để nguyên và vòng cập nhật nói rõ. Không drop-in nào được đặt lại ở tên cũ: lần khôi phục cài đặt gốc kế tiếp sẽ coi đó là quá trình đổi tên chưa xong và từ chối. Quay lại tên cũ không cần thêm bước nào, vì systemd cũng nạp drop-in của alias.

Đèn được bộ kit phần cứng gắn lamp body v2 trên 21233 có một drop-in trên `lamp-body`, `zz-hw-body-v2.conf`, chạy `lamp-body` v2 riêng của bộ kit với tư thế đứng thấp trong `/opt/hw-first/body-v2/stand.env`; bộ kit không bao giờ sửa `lamp.env`. Quá trình chuyển cất mọi tệp `*.conf` trong `lamp-body.service.d` sang bên cạnh theo đúng mã băm thực của nó thành `<tên>.before-pai`, khi Body đã dừng, và trả lại từng tệp đúng từng byte khi quay lại; không tệp nào bị xét hay bị từ chối. `lamp-body.service` trở thành bí danh của `pai-body.service`, và systemd nạp drop-in của bí danh, nên một tệp còn để lại ở đó sẽ chạy Body mới với dòng khởi động cũ. Chỉ `exit-note.conf` đã ghim của nó được kiểm tra theo byte, như trên mọi đơn vị cũ. Một drop-in ở đó không phải tệp thường, hoặc tên `.before-pai` của nó đã bị chiếm, được để nguyên như trên mọi đơn vị cũ (#11562); chỉ khi tên `zz-hw-body-v2.conf.before-pai` của chính bộ kit đã bị chiếm thì bước ghi nhận mới dừng lại và nêu đường dẫn đó. Sau đó quá trình đổi tên nhận đúng bộ kit (`migration/host/body_v2.rs`): drop-in đúng từng byte như bộ kit ghi cho tên của đèn này và dòng khởi động `lamp-body` của 21233, tệp tư thế đứng đúng như bộ kit suy ra từ `lamp.env` của đèn này (pitch thấp hơn home 994, vai cao hơn tư thế gập 431 và khuỷu 1, giữ roll và yaw của đèn), và tệp chạy của bộ kit theo mã băm. Với đèn đó, sau khi việc di chuyển được xác nhận, quá trình chuyển còn giữ `/etc/pai/body/lamp.env` đã chuyển sang bên cạnh thành `lamp.env.before-pai` rồi ghi vào chỗ đó cùng tệp ấy với tư thế đứng của bộ kit và `--body v2` trên dòng tư thế, dưới một dòng chú thích: đúng dạng của đèn v2 trên sản phẩm này ([body.md](../body.md), "The low stand"), để Body mới đứng thấp như cũ và thả servo khi nghỉ. Khi quay lại, tệp đó được gỡ, `lamp.env` riêng của đèn và drop-in được đặt lại đúng từng byte trước khi sản phẩm cũ khởi động, nên `lamp-body` của bộ kit chạy lại. Nếu `lamp.env` đã đổi sau khi chuyển thì việc quay lại tùy chọn bị từ chối, như khi hồ sơ robot đã đổi. Bất cứ tệp nào ở đường dẫn của drop-in mà không đúng của bộ kit cũng được cất sang bên cạnh như vậy nhưng không được mang theo: Body của đèn đó chạy các tư thế trong `lamp.env` riêng của nó, cùng các servo với tư thế đứng mặc định. `lamp.env` mang theo cần Body có lamp body v2, nên thay đổi này đi cùng bản dựng có nó.

`lamp-amp-auto.service` của bộ kit phần cứng không phải đơn vị của sản phẩm và không bao giờ là bí danh, nên các drop-in của nó (`zz-hatv2.conf` của HAT v2: `PYTHONPATH` của gpiod và các card âm thanh bộ khuếch đại theo dõi) không bị cất sang bên cạnh mà vẫn chạy. Đèn đã đổi tên trước đó (có `zz-hatv2.conf.before-pai`, không còn tệp đang chạy) được sao tệp trở lại, giữ nguyên bản `.before-pai`, khi việc chuyển không còn quay lại được (quay lại trả tệp `.before-pai` theo mã băm), rồi chạy `systemctl daemon-reload` và `try-restart lamp-amp-auto.service`; chỉ dùng bản sao lưu là tệp thường, thuộc root, 0644, và lệnh lỗi chỉ được nêu (hw-first c8019834658).

#### Tư thế đứng thấp của lamp body v2 cho đèn mà nhà máy để ở tư thế đứng v1 (#12860)

Một đèn có cánh tay v2 vẫn có thể đang ở tư thế đứng v1: drop-in của bộ kit chưa bao giờ cho nó tư thế đứng, và đèn đã giao không thể chạy lại bộ kit của nhà máy, nên chỉ một bản cập nhật mới tới được chúng (7 đèn như vậy, hw-first c8021657717). `give_low_stand` (`migration/host/body_v2.rs`) chạy ở bộ ghi cài đặt của một vòng (`lamp-update-back apply`, `lamp-update-apply.service`), khi không còn lần quay lại 21233 nào có thể chạy (`migration::job::return_gone`, cùng lúc các tên cài đặt cũ trở thành liên kết). Nó chỉ tác động lên đèn có cánh tay v2, nhận ra qua giới hạn lưu trong chính servo pitch đầu: mục thứ năm (`5:<offset>/<min>-<max>`) của dòng `SERVO_CAL=` cuối trong bản ghi nhà máy `/var/lib/lamp-test/factory.env` (reset vẫn giữ tệp này) phải chứa pitch mới, cách mỗi đầu 20 count như pai-body đòi (đúng phép kiểm Body làm lúc khởi động). Giới hạn dưới của tay v1 (1172 đến 1441 trong hồ sơ nhà máy) cao hơn nhiều so với home − 994, còn của tay v2 (738 đến 892) thì thấp hơn (hw-first c8025756195), nên không cần số mới nào để phân biệt; không dùng `SERVO_STRESS_BODY`, vì 11 trong 39 tay v2, trong đó có lamp-bde1, không có dòng đó. Đèn đó `/etc/pai/body/lamp.env` có đúng một dòng `BODY_POSES` nguyên văn vẫn ở tư thế đứng v1 (pitch đứng 1772, của lamp-4ace) và không có `--body`. Nó cho dòng đó tư thế đứng thấp: pitch = pitch home - 994, roll và yaw giữ như tư thế đứng đang có, vai = vai gập + 431, khuỷu = khuỷu gập + 1 (các độ lệch do trưởng nhóm phần cứng đo, hw-first c8020450421; giống `factory-run.sh` của kit 5739be198d cho đèn mới), cộng `--body v2`, với một dòng chú thích phía trên. Tệp cũ được giữ thành `/etc/pai/body/lamp.env.before-v2-stand`, tệp đầu tiên được giữ và không bao giờ bị ghi đè. Sau đó chạy `systemctl try-restart pai-body.service`, và trong tối đa 16 giây bộ ghi đọc journal của pai-body để tìm lần chính Body từ chối tư thế đứng đó lúc khởi động (giới hạn lưu trong servo pitch không chứa nó, [body.md](../body.md), "The low stand"). Nếu bị từ chối, `lamp.env` riêng của đèn được đặt lại, tệp `/etc/pai/body/lamp.env.v2-stand-refused` được để lại để không vòng nào sau hạ nó nữa, và pai-body khởi động lại với tư thế đứng cũ. Lỗi chỉ được nói trong journal (`lamp-update-apply`), và bộ ghi thử lại ở lần apply sau hoặc ở vòng đầu tiên của bản build kế tiếp (bên dưới).

Nó chờ `return_gone` vì `lamp-body` của 20540 và 21233 không có `--body` và sẽ không khởi động với nó; mọi Body đọc `/etc/pai/body/lamp.env` đều là 23970 trở lên, và bản đó có `--body`. Đèn mà drop-in của bộ kit đã cho tư thế đứng lúc đổi tên (phần nhận diện ở trên) đã có `--body v2` và được để nguyên. Xem [body.md](../body.md), "The low stand (lamp body v2)".

#### Các bước host của bộ ghi khi không có cài đặt nào (`Op::Host`, #12860)

Các liên kết của tên cài đặt cũ, drop-in bộ khuếch đại của HAT v2 và tư thế đứng thấp (ba việc ở trên, `apply::host_steps`) là việc của bộ ghi, sau lần apply của nó, khi không còn lần quay lại nào có thể chạy. Vòng chuyển đèn sang một bản build chạy bộ ghi mà đèn đang có, nên đèn nhận một bản build không có cài đặt nào sẽ không bao giờ tới các bước của bộ ghi mới, còn đèn nhận bản build có cài đặt thì chỉ chạy các bước của bộ ghi cũ (R15a trên lamp-bde1, C 25419: apply của vòng chuyển chạy bộ ghi 016fd2c93181, bộ ghi mới tới sau đó 3 giây). Vì vậy vòng đầu tiên báo "đã mới nhất" của updater thuộc chính bản build đó, khi đèn đã có bộ ghi của nó (`writer_swap::holds`), đặt một yêu cầu `Op::Host`: `lamp-update-back apply` chỉ chạy các bước đó, không có envelope, và để lại một `done.json` cho đúng op và bản build đó, không có cài đặt nào. Yêu cầu chỉ được đặt một lần cho mỗi bản build và bộ ghi, ghi lại thành `<sequence> <sha256 của bộ ghi>` trong `host-steps` ở thư mục records sau khi đã chạy; bộ ghi mà lần làm mới để lại bản cũ thì không bao giờ được hỏi, vì nó không đọc được yêu cầu như vậy. Vòng chạy thử (dry) không hỏi gì.

Sau khi khởi động, khôi phục có thể làm mất dữ liệu vừa ghi hoặc đưa
bản ghi đã xóa trở lại. Khi kho thay đổi, quá trình khôi phục ngoại tuyến
dừng và báo những đường dẫn gốc cố định mới tạo, đã đổi, bị thiếu hoặc
không xác minh được. Kho của các ứng dụng dùng chung một nhãn. Nhật ký
không chứa mã ứng dụng, tên bản ghi hay nội dung. Kho mới cũng chặn lần
thử lại sau khi bị ngắt. Giữ cả hai bản sao và tiếp tục chặn ghi. Cần
đối chiếu lại và xác minh dữ liệu đã đồng bộ trước khi khôi phục. Chỉ
khớp số lượng theo từng người chưa đủ để cho phép quay lại.

Phép thử cũ chỉ dành cho công cụ phụ, không tính vào S6.

Trên bản sao máy khách dùng một lần vừa chuyển thành công, trước khi
các tiến trình ghi chạy, gọi `guest-forward restore-cut`. Sau khi đổi tên
cả hai tệp quy tắc khởi động, mã thoát phải là 86, hàng rào vẫn bật và
bản ghi vẫn chỉ đến bản mới. Chạy `guest-forward restore` hai lần bằng
hai tiến trình riêng với cùng chương trình và mã băm. Kiểm tra trạng thái,
quy tắc, dịch vụ và bằng chứng của từng người rồi khởi động lại bản cũ.
Phép thử ngắt tiến trình thất bại nếu mã thoát khác 86. Không bỏ qua
thay đổi trong kho dữ liệu.

Máy khách thử nâng cấp kiểm tra các tệp ghi đè systemd trong /etc và /run trước khi sao chép. Nếu tệp Store đã được sửa hoặc có cấu hình bổ sung cho tên cũ, tên mới, phiên bản của mẫu, tiền tố có dấu gạch ngang hay loại đơn vị, quá trình chuyển dừng lại. Các tệp ghi đè do chính ảnh hệ thống cài đặt được chấp nhận và giữ nguyên chỗ, khi khớp đúng đường dẫn và nội dung trong danh mục ảnh đã phát hành (`deploy/image/shipped.json`), ví dụ `lamp-fault-keep.conf` của Voice trên mọi đèn 21233. Bước kiểm tra sức khỏe sau khi chuyển cũng chấp nhận các tệp này, kể cả `pai-voice.service.d/pai-fault-keep.conf` của chính sản phẩm mới, tệp mà một vòng cập nhật của sản phẩm mới để lại trên đèn đã quay lại. Nếu không, lần đổi tên tiếp theo của đèn đó sẽ tự quay lại. Nội dung bị sửa vẫn bị coi là ghi đè cục bộ. Tệp ghi đè thuộc kho riêng đã phân loại cũng được chấp nhận, vì việc chuyển kho mang chúng theo. Mọi tệp `*.conf` trong `lamp-body.service.d` cũng được chấp nhận, vì quá trình chuyển cất từng tệp sang bên cạnh theo đúng mã băm thực và trả lại khi quay lại (lamp body v2 của bộ kit phần cứng ở trên, chỉ được mang theo khi đúng của bộ kit). Khi không niêm phong được một kho, thông báo từ chối nêu đường dẫn cố định của kho, không bao giờ nêu đường dẫn bên trong hay đích của liên kết. `migrate --check` đọc mọi kho, kể cả sau khi một kho bị từ chối, và liệt kê mỗi kho bị từ chối một dòng cho mỗi loại mục bị từ chối, kèm số lượng khi có nhiều hơn một (`cannot seal private store (symlink, Other; 2 entries) in /var/lib/lampos-tasks`), nên một lần kiểm tra tìm ra mọi vấn đề. Bước chuyển đọc các kho theo cùng cách trước khi dừng; chỉ việc sao chép dừng ở lỗi đầu tiên. Trên một đèn đang chạy, tác tử có thể ghi vào kho của nó trong lúc `migrate --check` đọc kho đó. Khi đó lần kiểm tra đọc kho tối đa ba lần, cách nhau một giây. Nếu kho thay đổi ở mọi lần đọc, lần kiểm tra đọc `/proc` để xem ai có thể ghi vào nó: mọi tiến trình chạy với chủ sở hữu của kho, hoặc có thư mục làm việc hay một tệp đang mở bên trong kho. Nếu chính hàng rào của bước chuyển dừng được tất cả các tiến trình đó (mỗi tiến trình chạy trong một unit mà hàng rào đó giữ, hoặc một phiên bản của một mẫu unit của nó, theo đồ thị của bước chuyển mà lần kiểm tra tính ra), lần kiểm tra in `live writes in /var/lib/lampos-hermes on 3 reads; the switch seals it again after stopping writers` và không tính đó là một lần từ chối. Nếu có tiến trình ghi chạy ngoài hàng rào, chẳng hạn dưới trình quản lý của một người dùng lingering, đó vẫn là một lần từ chối và chỉ nêu loại tiến trình ghi: `… in /var/lib/lampos-hermes, written live by the user manager, which the switch does not stop`. Một ảnh chụp `--root` thay đổi thì bị từ chối như vốn có. Hình dạng riêng của kho, như liên kết, socket hay liên kết cứng, vẫn bị từ chối ngay ở lần đọc đầu. Bản thân bước chuyển niêm phong mọi kho một cách nghiêm ngặt, sau khi dừng các tiến trình ghi. Nhật ký giữ tệp store.conf gốc nếu có. Sau khi chuyển, chỉ mẫu mới đọc /etc/pai/skills/store.env. Khi khôi phục, hệ thống rút tệp mới và trả lại đúng inode cũ hoặc để trống nếu trước đó không có tệp.

Khi `/etc/asound.conf` thay đổi, trình cập nhật khởi động lại dịch vụ giọng nói theo target đã cài. Nếu tệp không đổi, trình cập nhật dùng cùng tên dịch vụ để bỏ qua lần khởi động lại. Thông báo thử khởi động lại phần thân dùng tên thực tế trên cả hai phiên bản. Trước khi chuyển, trình cập nhật chạy đúng chương trình kiểm tra kỹ năng trong từng thư mục bản dựng (`lamp-skills` hoặc `pai-skills`). Nếu thiếu chương trình của bản mới, quá trình chuyển sẽ dừng.

Trình cập nhật theo dõi dịch vụ `lamp-` và `pai-` theo cùng tên bộ phận. Trước khi kiểm tra giọng nói hoặc khởi động dịch vụ mới bật, trình cập nhật xác định target đã cài. Để tiếp tục phục vụ điện thoại sau khi thiết lập xong, tệp đánh dấu, tệp dịch vụ và thuộc tính systemd đã nạp phải khớp với phiên bản đã cài. Nếu có cấu hình ghi đè lạ, dịch vụ vẫn phải khởi động lại và qua kiểm tra sức khỏe như thường lệ. Systemd có thể báo cả hai tên dịch vụ thiết lập theo thứ tự bất kỳ chỉ khi tên cũ liên kết trực tiếp tới tên mới. Trình cập nhật cũng kiểm tra cấu hình bổ sung theo cả hai tên và tiền tố.

Các hàm sao chép và kiểm tra ngoại tuyến trong `crates/update/src/migration`
chưa thay đổi quy trình cập nhật đang chạy. Phải dừng các tiến trình ghi và
dùng thư mục tạm riêng. Các tệp mới phải độc lập, khớp từng byte, chủ sở hữu,
quyền và thuộc tính mở rộng. Liên kết lạ, tệp đặc biệt hoặc bản sao chưa hoàn
tất sẽ chặn việc sử dụng bản sao.

Bộ kiểm tra đọc cơ sở dữ liệu hiện có mà không khởi tạo lại, kiểm tra từng
người, chủ sở hữu từng tầng, khóa dùng khi quên và liên kết khuôn mặt.
Biên nhận riêng chỉ lưu số lượng và mã băm có khóa. Giữ nguyên dữ liệu gốc.
Không ghi tên, nội dung, dữ liệu khuôn mặt hoặc khóa vào nhật ký.

Khi phục hồi, `private_stores::valid_pair` chỉ chấp nhận các cặp đường dẫn
tương đối khớp chính xác với danh sách hoặc cùng tên ứng dụng trong vùng
riêng. Hai cây thư mục có thể chưa tồn tại. Phải kiểm tra riêng hệ thống
tệp trước khi đọc hoặc đưa dữ liệu vào sử dụng.

Sau khi dừng các tiến trình ghi, `private_stores::Plan::inspect` tạo mã kiểm
tra cho các vùng dữ liệu riêng và đếm lời nhắc, lịch sử đã đọc và mục quá
hạn theo từng người. Các mục chưa gán được giữ riêng. Bên gọi dự trù dung
lượng bản sao, thư mục cha, vùng phục hồi và phần dự phòng, rồi tạo các thư
mục cha riêng theo đường dẫn đích tương đối. `duplicate` từ chối đích đã tồn
tại. `verify` đối chiếu cả hai bản với kết quả ban đầu, kể cả thư mục vắng
mặt, bộ nhớ, liên kết khuôn mặt và dữ liệu riêng của ứng dụng. Để systemd
tạo lại liên kết công khai của ứng dụng. Giữ khóa trên máy và chỉ dùng trong
giao dịch này. Thư viện không tự kích hoạt việc chuyển đổi.

### SDK Python khi chuyển phiên bản

Trên đèn đã cài đặt, trình ghi khôi phục giữ nguyên quyền và không sửa SDK
cũ trong lúc chờ cho phép chuyển. Sau khi dừng các dịch vụ ghi và trước khi
đổi dịch vụ Tasks, tiến trình chuyển kiểm tra thư mục cha, cài và xác minh
SDK tại `/usr/local/lib/pai/sdk-python`. SDK cũ vẫn dùng được khi hoàn tác.

Trước khi dừng dịch vụ, tiến trình từ chối nếu đã có `sdk-python.new`
hoặc `sdk-python.old`, hoặc nếu nội dung SDK khác dự kiến. Biên nhận ghi
rõ SDK và thư mục cha đã tồn tại hay chưa. Nếu SDK khớp hoàn toàn, tiến
trình giữ nguyên. Nếu chưa có SDK, tiến trình ghi các tệp nhúng vào
`sdk-python.new` rồi đổi tên thư mục mà không ghi đè. Khi hoàn tác, tiến
trình đối chiếu với SDK nhúng, chỉ xóa tệp do lần chuyển này tạo, kể cả
tệp ghi dở, và chỉ xóa thư mục mới tạo khi thư mục đã trống.
Quy tắc này cũng áp dụng cho `/usr/local/lib/pai/ns-bin` khi cài hook
Harness. Khi hoàn tác, tiến trình kiểm tra thư mục này trước thư mục cha
dùng chung với SDK và giữ nguyên thư mục có sẵn cùng các tệp khác.

Sau khi chuyển, trình cập nhật kiểm tra đích, biên nhận và dấu chặn trước
khi yêu cầu `pai-sdk-refresh.service`. Lệnh `lamp-update sdk-refresh` cần
khóa do tiến trình cập nhật giữ và yêu cầu còn hiệu lực cho đúng mã đang
chạy. Dịch vụ chỉ được ghi thư mục trợ giúp và hồ sơ cập nhật. Trình cập
nhật kiểm tra lại các tệp khi dịch vụ kết thúc.

### Chuẩn bị và hoàn tác dữ liệu riêng

Tác vụ mới dùng nhật ký phiên bản 2. Trình cập nhật kiểm tra chỗ trống
cho hai lần ghi biên nhận 4 MiB, bốn inode và phần dự phòng yêu cầu.
Di chuyển trên cùng điểm gắn kết giữ nguyên inode, kể cả hành động và
khóa của Keeper, kết quả tự kiểm tra và hiệu chuẩn loa. Cấu hình chưa
phân loại vẫn chặn chuyển đổi. Chỉ phiên bản 1 xử lý bản sao cũ và dọn
các bản sao đó khi đặt lại.

Trước khi chuyển các dịch vụ cần tài khoản mới, trình cập nhật khóa
`/etc/.pwd.lock` và kiểm tra nguồn tên cục bộ. Biên nhận chỉ lưu mã kiểm
tra có khóa của bốn tệp passwd, group, shadow và gshadow. UID, GID, quyền
và thành viên nhóm được giữ nguyên. Sau khi mất điện, mỗi tệp phải khớp
bản gốc hoặc bản đã đổi tên. Chỉnh sửa cục bộ sẽ chặn cả hai chiều.
Khi hoàn tác, hệ thống khôi phục tên cũ trước khi cho dịch vụ chạy lại.

Khi đặt lại thiết bị, tiến trình thiết lập riêng chạy `lamp-update retire-rename`
sau khi dừng các dịch vụ ghi và gỡ dấu hoàn tất, trước bước xóa thông thường.
Trình cập nhật giữ khóa, kiểm tra nhật ký đặt lại tương ứng, xóa bản gốc đã
sao lưu sau khi chuyển thành công và các bản sao tạm hoặc đã thu hồi. Sau
khi hoàn tác, bản gốc đang dùng sẽ do bước xóa thông thường xử lý. Biên nhận
chuyển đổi cùng khóa kiểm chứng riêng được xóa cuối cùng. Nếu chưa xong,
phải giữ nhật ký và thử lại trước khi đăng ký chủ mới.

Trước khi chạy lại các dịch vụ cũ sau khi hoàn tác, trình cập nhật xóa
bản sao đã thu hồi, khóa và bằng chứng kiểm tra từng người. Trình thiết lập
cũ có thể đặt lại các kho gốc. Nếu dọn dẹp thất bại, dịch vụ vẫn dừng để
chờ khôi phục.

Trình cập nhật đối chiếu 60 tên unit tĩnh trong `migration/original-units.txt`.
Một trong số đó, `lamp-eyes-camera-helper.service`, không đèn nào có: unit
mới của nó được thêm sau 21233 (#10152), nên bước chuyển thêm nó như thêm
trình theo dõi vùng mà một đèn cũ thiếu (`catalog::ADDED`,
`Graph::adding_unit`): tệp và liên kết `pai.target` của nó, cả hai được rút
lại khi quay về. Socket và mẫu camera của 21233 không có dòng nào: bước
chuyển để nguyên chúng.
Các ảnh xuất xưởng có thể chứa các phiên bản khác nhau của cùng một unit.
Tác vụ chỉ đọc tệp thường thuộc root, từ 1 đến 65.536 byte, không cho phép
nhóm hay người khác ghi. Tác vụ lưu tên và mã băm SHA-256 vào biên nhận,
kiểm tra lại trước khi chuẩn bị tệp, rồi giữ tệp
gốc để hoàn tác. Các unit mới chỉ lấy từ gói cài đặt. Gateway được sinh
tự động vẫn có bước kiểm tra nội dung riêng. Bản kê phải khớp với trình
cập nhật đang chạy và toàn bộ tệp dịch vụ đi kèm. Target và slice lấy từ
cùng chương trình đó. Trình cập nhật gốc và cây slice của nó vẫn giữ nguyên.

Bộ chuyển dịch vụ chuẩn bị các tệp đã duyệt, bí danh cũ và liên kết đã
bật trong thư mục riêng trên cùng phân vùng với systemd. Chỉ mục được lưu
trước khi thay đổi dịch vụ hiện hành. Khi khôi phục, bộ cập nhật kiểm tra
định danh và mã băm trước mỗi lần đổi tên. Nếu chỉ mục hỏng hoặc hướng
khôi phục trái với quyết định về dữ liệu riêng, cả hai nhóm dịch vụ vẫn dừng.

Lần di chuyển không chờ lúc yên tĩnh nào (lệnh của chủ sở hữu, #9961). Khi
đã chuẩn bị xong chương trình, tác vụ dừng Voice cũ cùng các phần cũ khác rồi
tiếp tục. Lượt hội thoại đang diễn ra lúc đó kết thúc cùng lần dừng. Khi khôi
phục hoặc quay về bản cũ, tác vụ cũng không chờ yên tĩnh.

Sau khi chờ, tác vụ kiểm tra lại quyền và tình trạng hoạt động, chặn cả
tên cũ và tên mới của từng đơn vị sản phẩm kể cả sau khi khởi động lại,
rồi nạp lại cấu hình systemd. Tác vụ kiểm tra lại Voice trước khi dừng bất kỳ
dịch vụ nào. Nếu vừa bắt đầu hội thoại, tác vụ hoàn tác mà không dừng sản
phẩm. Nếu vẫn yên tĩnh, tác vụ dừng Voice trước vì dừng `lampos.target`
cũng dừng Voice. Sau đó tác vụ dừng nguồn kích hoạt trước các dịch vụ còn
lại và chỉ di chuyển khi đã xác nhận tất cả đều dừng.
Có thể hủy trước
lần di chuyển đầu tiên. Khi đã bắt đầu di chuyển, phải hoàn tất hoặc hoàn tác giao
dịch trước khi gỡ chặn. Trình cập nhật và trình dự phòng vẫn hoạt động.

Sau khi dừng tiến trình ghi và giữ khóa cập nhật, thư viện kiểm kê các kho
riêng trong `/var/lib`, `/etc` và `/opt`. Khi khôi phục, nhật ký kiểm tra
cùng danh sách, gồm chủ sở hữu lời nhắc, thư mục riêng của ứng dụng và
`/etc/lampOS/body/lamp.env`. Trong thư mục trạng thái thiết lập, chỉ di
chuyển dấu hoàn tất và dấu cập nhật lần đầu. Thư mục `lampos-update` giữ nguyên vị trí.
Thư mục trong `/var/lib/lampos-*` hoặc `/var/lib/lampOS/` mà không kho nào
nêu tên thuộc hệ điều hành cũ, hoặc do người tạo bằng tay: nó được để nguyên
chỗ, không bao giờ bị di chuyển hay từ chối, và được đếm trong một dòng nhật
ký không ghi tên (#9961). Liên kết chưa phân loại hoặc dữ liệu DynamicUser
chưa xử lý sẽ chặn bước chuẩn bị.

Trước lần đổi tên đầu tiên, trình cập nhật lưu kế hoạch Moving trong
`rename-data.json`, gồm các kho vắng mặt, định danh thư mục cha, thiết bị
và inode nguồn, mã băm có khóa và bằng chứng từng người. Mỗi lần đổi tên
đều từ chối ghi đè và đồng bộ cả hai thư mục cha. Khi phục hồi, mỗi kho
phải có đúng một tên khớp. Kho vắng mặt phải thiếu cả hai tên. Nếu không
rõ, tác vụ dừng. Với ứng dụng đã xóa, cả hai tên liên kết công khai đều
phải vắng mặt, kể cả liên kết mất đích. Kiểm tra lại khi phục hồi.
Sau khi đổi tên từng thư mục hoặc tệp, trình cập nhật để lại tên cũ dưới dạng liên
kết tới thư mục mới (`lampos-hermes` → `pai-hermes`, `voice` của thư mục dữ liệu cũ →
`../pai/voice`), do root tạo trong thư mục cha thuộc root (#9961). Đường dẫn
được ghi dạng văn bản trong tệp của người dùng, như trình khởi chạy của tác
nhân ghi thư mục nhà cũ, vẫn hoạt động; không sửa gì bên trong kho. Mọi thư
mục và tệp được chuyển đều có liên kết, kể cả trạng thái riêng của ứng dụng và
từng tệp cài đặt đơn lẻ trong `/etc/lampOS` (quy tắc của Lead: mọi tên cũ trỏ
tới tên mới); tệp bổ sung của unit thì không, vì liên kết ở đó sẽ nạp vào unit
đã đổi tên lần thứ hai. Mỗi bước kiểm tra đọc tên cũ (cặp hồ sơ robot, cài đặt
Store, việc ghim lại hồ sơ khi giữ) coi đúng liên kết đó là tệp đã được chuyển;
mọi liên kết khác ở tên cũ vẫn bị từ chối.
Không gian tên của tác nhân, vốn ẩn `/var/lib`, liên kết thư mục gốc cũ của
mỗi thư mục nó hiển thị (`lampos-agents` → `pai-agents` cho thư mục nhà lồng
nhau của tác nhân). Khi phục hồi và khi đặt
lại, đúng liên kết đó được coi là tên cũ vắng mặt. Khi quay về, các liên kết
được gỡ trước khi đổi tên ngược lại. Tác vụ lưu Switch với quyền sở hữu tệp tạm, xác nhận
dữ liệu, cài kỹ năng, lưu Switch đã bỏ quyền rồi lưu trạng thái trước khi
cho phép ghi.

Khi hoàn tác, tác vụ dừng ghi, kiểm tra nhóm dịch vụ và ghi lại quyền
sở hữu nếu cần trước khi khôi phục kỹ năng. Kế hoạch Restoring mới ghi
nhận thay đổi, kho mới và kho đã xóa. Sau đó khi chạy lại sẽ bỏ qua bước
khôi phục kỹ năng. Thư mục cha còn thiếu được tạo tạm và ghi định danh
trước khi đưa vào dùng. Withdrawing đưa các kho hiện tại về tên cũ.
Hệ thống kiểm tra khả năng đọc của bản cũ trước khi gỡ chặn. Cuối cùng
tác vụ xóa khóa, bằng chứng và chỉ xóa thư mục tạm rỗng. Khi đặt lại,
phiên bản 2 để trình thiết lập xử lý kho đang dùng.

Các tệp lệnh tác tử của lamp cũ trong `/usr/local/lib/lampos` và
`/usr/local/bin` giữ nguyên nội dung từ bản dựng đã cài tác tử: một vòng
cập nhật thường không ghi lại chúng. Quá trình đổi tên chỉ nhận một tệp
khi mã băm chính xác của nó có trong `migration/host/helpers/scripts.txt`,
nơi cũng ghi các cờ (skills, tasks, đường chạy chung) để tạo lại tệp. Danh
sách này gồm mọi nội dung các hàm sinh đã tạo ở mọi commit đi tới được từ
main và các bản dựng `lampos-lamp-voice-*` đã phát hành.
`os/tools/agent-script-history.py` dựng danh sách bằng cách chạy các hàm
sinh của từng commit với mọi tổ hợp cờ; không có dòng nào chọn bằng tay.
Tệp namespace của OpenClaw từ các bản dựng 12–16/11 giống hệt nhau dù bật
hay tắt đường chạy chung, nên dòng của nó kết thúc bằng `w`. Quá trình đổi
tên lấy cờ đó từ tệp bọc OpenClaw của chính lamp, vì nội dung tệp bọc luôn
phân biệt được hai trường hợp. Nếu không có tệp bọc được nhận diện, namespace
đó lấy đường chạy chung của bản dựng. Tệp script cũ thuộc hệ điều hành cũ,
nên không tệp nào dừng quá trình đổi tên (#9961): tệp không khớp dòng nào được
thay bằng nội dung của chính bản dựng, cho các tác nhân như sản phẩm phát hành
(`preinstall::wanted`), kèm một dòng nhật ký `skipped old-OS agent script`.
Vòng cập nhật đầu tiên của hệ điều hành mới ghi lại nó theo các công tắc lamp
đã đổi. Khi quay về, byte cũ được đặt lại. Tệp bọc thiếu namespace vốn cũng
không chạy trên hệ điều hành cũ, nên chỉ được ghi nhật ký, không bị từ chối. `skill-start` không nằm trong danh sách: nó được thay bằng
`pai-tasks` đã ký của bản dựng, bản gốc được giữ để quay lại. Ba unit sinh
ra (`migration/host/generated.rs`) phải khớp đúng các byte mà 21233 và 21434
ghi. Không bản dựng đã phát hành nào ghi một unit skill-start khác. Một vòng
21233 ghi lại unit gateway của OpenClaw khi OpenClaw đang bật, và gỡ nó khi
OpenClaw tắt. Không vòng 21233 nào ghi unit gateway của Hermes, nên lamp giữ
nguyên nội dung do lần ghi cuối để lại. Các bản dựng từ 17269 đến 21434 ghi
nội dung được nhận diện. Một unit do bản dựng từ 16022 đến 17262 (25/11 đến
1/12) ghi và chưa từng được ghi lại, hay bất kỳ nội dung nào khác, được thay
bằng unit của chính bản dựng cho tên đó, vẫn bật như trước, kèm một dòng nhật
ký; khi quay về, unit cũ được đặt lại. Unit không phải tệp văn bản thường,
hoặc liên kết bật không trỏ tới unit nào được mang theo, được để nguyên và
không mang theo. Gateway đang bật mà thiếu các điểm vào của tác nhân vốn cũng
không chạy trên hệ điều hành cũ: nó được mang theo, ghi nhật ký, và vòng cập
nhật đầu tiên của hệ điều hành mới cài những gì tác nhân cần.

## Vì sao một lượt cập nhật bị từ chối

`last.detail` trong `update/status` (và `update.status` của ứng dụng, cùng
dòng `detail:` trong cảnh báo cập nhật) là một tên cố định cho điều đã dừng
lượt cập nhật hoặc hoãn việc chuyển từ cách bố trí sản phẩm cũ. Nội dung lý
do vẫn chỉ nằm trong nhật ký. Tên được đọc từ dòng nhật ký đó
(`crates/update/src/refusal.rs`, nơi liệt kê lời của từng tên), nên khi đổi
một dòng nhật ký phải sửa cả dòng tương ứng ở đó. Chỉ lượt bị từ chối, không
đọc được kênh hoặc không có lúc yên lặng mới có tên; dòng chưa có tên riêng là
`other`. Bước lên bản 21233 bị trả về vì một thành phần không khỏe được báo
là `part_unwell` của bản 21233, dù kênh đang đưa bản mới hơn.
`lamp-update` cũ không gửi trường này, và bản đọc cũ bỏ qua nó.

| `detail` | Điều đã dừng lượt cập nhật |
|---|---|
| `job_start` | không khởi chạy được tác vụ chuyển đổi |
| `local_override` | unit đi kèm có ghi đè cục bộ |
| `needs_migration` | đổi tên sản phẩm cần tác vụ chuyển đổi, hoặc một tác vụ thủ công đã duyệt |
| `updater_too_old` | bản dựng cần trình cập nhật mới hơn |
| `hat_unsure` | đèn không phân biệt được bo mạch HAT v1 hay v2, nên giữ sản phẩm hiện tại |
| `hatv2_hold` | bo mạch HAT v2 được giữ ở sản phẩm hiện tại |
| `rollout_no_grant` | không đọc được quyền cập nhật có chữ ký |
| `rollout_wave` | chưa tới đợt của đèn |
| `rollout_grant_invalid` | chính quyền cập nhật sai dạng, sai chữ ký hoặc bị lùi |
| `rollout_identity` | thiếu, sai hoặc đổi định danh của đèn dùng cho đợt cập nhật |
| `rollout_record` | bản ghi hoặc biên nhận đợt cập nhật đã lưu không dùng được |
| `rollout_refused` | quyền không cho đèn hoặc bản phát hành này |
| `feed_unreachable` | không đọc được kênh |
| `file_missing` | kênh không có tệp đó |
| `checksum_mismatch` | tệp khác mã SHA-256 |
| `release_policy` | bản phát hành trái quy tắc của bản phát hành theo đợt, đã đổi tên |
| `feed_unapproved` | kênh không phải loại mà việc chuyển đổi tự động chấp nhận |
| `manifest_rejected` | bản kê có chữ ký không được chấp nhận |
| `wrong_channel` | bản dựng hoặc kênh khác loại |
| `older_build` | cũ hơn bản đang chạy |
| `build_put_back` | bản dựng từng bị trả về trên đèn này |
| `retry_spent` | lượt thử lại khi khởi động đã dùng |
| `own_switch_unconfirmed` | lần tự chuyển của `lamp-update` chưa được xác nhận |
| `migration_held` | một lần chuyển đổi đang chờ xem xét |
| `migration_running` | tác vụ chuyển đổi đang chạy |
| `migration_fenced` | việc chuyển đổi sản phẩm còn đang bị rào |
| `product_layout` | không xác định được bố cục thư mục sản phẩm |
| `head_pins` | chân cảm ứng đầu của bản dựng |
| `settings_writer` | trình ghi cài đặt thiếu, chưa dừng hẳn hoặc chưa xác minh được |
| `unit_start_mismatch` | unit không khởi chạy đúng thứ bản dựng mang theo |
| `disk_full` | không đủ chỗ trống |
| `skills_incompatible` | bản dựng không nạp được các kỹ năng này |
| `unit_failed` | một unit bị lỗi, đang khởi động lại hoặc bị giữ |
| `target_inactive` | một target không hoạt động |
| `unit_result` | một unit kết thúc không thành công |
| `unit_not_ready` | unit kích hoạt chưa sẵn sàng |
| `unit_restarted` | một unit đã khởi động lại |
| `unit_skipped` | một unit bị bỏ qua do điều kiện |
| `unit_no_process` | một unit không có tiến trình đang chạy hay kết thúc sạch |
| `lamp_part_missing` | thiếu một thành phần của đèn hoặc dấu của nó |
| `part_unwell` | một thành phần không khỏe (không có tên hẹp hơn) |
| `auto_update_off` | tự cập nhật đang tắt |
| `setup_walk` | đang thiết lập |
| `reset_hold` | đang đặt lại hoặc vừa khởi động |
| `no_quiet_moment` | không có lúc yên lặng |
| `updater_busy` | một `lamp-update` khác đang chạy |
| `migration_unavailable` | lượt chạy này không thuộc việc chuyển đổi tự động |
| `migration_blocked` | đang chờ lần chuyển trình cập nhật hoặc lần chuyển đổi trước |
| `target_state` | target của sản phẩm cũ không ở trạng thái việc chuyển đổi cần |
| `activation_receipt` | biên nhận kích hoạt có unit không mong đợi |
| `dormant_unit` | unit phải nằm yên không giữ được như vậy |
| `unit_not_started` | một unit bắt buộc không khởi động |
| `runtime_path` | một đường dẫn dưới `/run` không như đã duyệt |
| `unreviewed_baseline` | bản đã cài không phải bản được chuyển từ đó |
| `activation_without_unit` | liên kết kích hoạt không có unit đã cài |
| `unit_inventory` | unit đã cài thiếu, không an toàn hoặc chưa duyệt |
| `unknown_activation` | liên kết kích hoạt mà sản phẩm không biết |
| `model_inventory` | mô hình khác với trình cập nhật đã ký |
| `sysstat_condition` | điều kiện sysstat của sản phẩm cũ không như lúc giao |
| `unit_overrides` | unit bị đổi, cũ hoặc có ghi đè lạ |
| `units_changed` | unit hoặc liên kết kích hoạt khác với lúc ghi lại |
| `agent_entry` | điểm vào của agent không như mong đợi |
| `harness_unit` | unit hoặc trình khởi chạy Harness |
| `robot_profile` | hồ sơ robot |
| `control_settings` | cài đặt điều khiển lạ hoặc đang đổi |
| `developer_access` | quyền nhà phát triển khác hoặc thiếu biên nhận |
| `lamp_body_v2` | cài đặt thân đèn v2 |
| `setting_path` | đường dẫn cài đặt không an toàn hoặc đã bị chiếm |
| `settings_unverified` | một cài đặt khác không như mong đợi |
| `sdk_contents` | nội dung thư mục SDK |
| `late_install` | unit cài sau đang cản |
| `systemctl_query` | không hỏi được systemd về các unit |
| `unit_snapshot` | có unit lạ, chưa nạp hoặc không quan sát được |
| `observation_incomplete` | không thấy đủ các unit đang chạy hoặc unit sức khỏe |
| `gateway_unit` | gateway được chọn vắng mặt hoặc chưa sẵn sàng |
| `unit_not_loaded` | một unit chưa được nạp |
| `product_files` | thiếu hoặc sai tệp sản phẩm hay dấu thiết lập |
| `executable_wrong` | unit chạy chương trình thiếu hoặc sai |
| `bridge_inconsistent` | cầu nối không khớp cài đặt của chủ đèn |
| `health_missing` | không có báo cáo sức khỏe mới |
| `health_invalid` | không đọc được báo cáo sức khỏe |
| `health_degraded` | thành phần từng khỏe bị thiếu hoặc suy giảm |
| `ask_unsaved` | không lưu được lệnh Cập nhật ngay của chủ đèn |
| `recovery_not_ready` | khôi phục độc lập chưa sẵn sàng |
| `stepup_inputs` | không xác minh hoặc chuẩn bị được tệp của bước lên bản 21233 |
| `stepup_intent` | không lưu được ý định của bước lên |
| `stepup_previous` | không giữ hoặc khôi phục được sản phẩm để quay lại |
| `stepup_not_settled` | bước lên chưa ngã ngũ |
| `stepup_receipt` | không có biên nhận bản 21233 sau bước lên |
| `rename_changed` | bản được đưa ra đổi trong lúc đang thử |
| `recovery_pending` | đang chờ khôi phục hoặc nhật ký sản phẩm |
| `stepup_refused` | bước lên bản 21233 từng bị từ chối |
| `stepup_failed` | bước lên bản 21233 không hoàn tất |
| `updater_not_confirmed` | trình cập nhật phải chuyển sản phẩm chưa được xác nhận |
| `updater_not_current` | trình cập nhật đang chạy không phải bản đã xác nhận |
| `not_rename_build` | bản được đưa ra không phải bản đổi tên |
| `unsupported_product` | biên nhận của sản phẩm đã cài không được hỗ trợ |
| `product_missing` | không ghi nhận sản phẩm đã cài |
| `legacy_not_set_up` | sản phẩm cũ chưa thiết lập và ổn định |
| `image_journal_layout` | bố cục nhật ký ảnh không như mong đợi |
| `models_off` | mô hình của bản dựng khác và công tắc mô hình đang tắt |
| `other` | mọi trường hợp khác |

`last.reason` cho biết lượt thử đã đi tới đâu (`checking`, `fetching`,
`switching`), nên cùng một tên trước và sau khi có quyền đọc được khác nhau.

**Cấp 19** là trình cập nhật đầu tiên gửi `detail`. Mọi
bản dựng đổi tên đều yêu cầu cấp này hoặc mới hơn (`rollout::LEVEL`, 20 từ #12862), nên đèn ở cấp 17 hoặc 18 nhận trình cập
nhật mới trước, không cần quyền, kể cả khi việc chuyển sản phẩm vẫn bị từ
chối, rồi báo lý do.

## Cập nhật theo từng đợt có chữ ký

Sản phẩm đổi tên yêu cầu trình cập nhật cấp 20 (`rollout::LEVEL`), tệp
`lamp-update` và `rollout_bps=1000` trong bản kê có chữ ký. **Cấp 18 từ
R12e** (#12192): trình cập nhật của 23970 ở cấp 17, và bản #12550 sửa cũng ở
cấp 17, nên đèn đã chạy cấp 17 của 23970 không bao giờ nhận bản sửa trước khi
chuyển sản phẩm. Bản dựng yêu cầu 18 khiến đèn đó coi mình quá cũ và trước
hết chuyển sang `lamp-update` mà bản dựng mang theo, không cần quyền, như
đèn cấp 15 và 16 đã làm. Mức tối thiểu mà một bản phát hành theo đợt được
yêu cầu vẫn là 17 (`rollout::ROLLOUT_LEVEL`, `check_policy`), nên trình cập
nhật cấp 20 vẫn đọc được bản phát hành yêu cầu 17. **Cấp 19** thêm `detail`
vào `update/status` (mục dưới). **Cấp 20 từ #12862:** bản dựng có thể mang
tệp ảnh của phần cứng bổ sung (`manifest::PARTS_UPDATER`), mà trình cấp 19
trở xuống từ chối đường dẫn, nên đèn cấp 19 cũng chuyển trước sang trình cập
nhật của bản dựng theo cùng cách. Bản cũ có thể nhận riêng trình
cập nhật. Bước kiểm tra chỉ đọc có thể xác nhận nó trước khi mở đợt cập nhật.
Quyền cài sản phẩm nằm trong `lampos-rollout.json` có chữ ký riêng cho hai
mã băm của cùng bản phát hành trên hai nguồn. Thiếu quyền, hết hạn, tạm dừng,
đổi danh tính hoặc dùng phiên bản quyền cũ đều phải chờ. Trình cập nhật kiểm
tra lại quyền trước khi chuyển bản.
Lần kiểm tra cuối cùng diễn ra sau rào chắn, khi sản phẩm cũ đã dừng và các
kho dữ liệu đã được chuyển, nơi một lần hoàn tác không bao giờ được thử lại.
Ở đó, nếu không đọc được quyền (Wi-Fi vừa có lại sau khi mất, nguồn trả lỗi
5xx, trình ký đang thay quyền) hoặc quyền chưa dành cho bản phát hành này,
trình cập nhật hỏi lại mỗi 20 giây, 30 lần: khoảng 10 đến 20 phút, vì mỗi
lần tải không có phản hồi cũng tự thử lại (`switch::approved_after_fence`, #12192). Lệnh tạm dừng hoặc lý do từ chối
khác có hiệu lực ngay.

Đợt cập nhật và quyền chỉ dành cho lần chuyển từ 21233 (chủ sản phẩm, 22/12,
#12192). Đèn đã chạy sản phẩm đổi tên nhận bản đổi tên sau đó như một bản cập
nhật thường, không cần quyền, và lệnh tạm dừng không giữ nó lại
(`rollout::ordinary_grant`). Bản lỗi được sửa bằng cách đưa lên một bản mới
hơn: đèn không bao giờ nhận bản cũ hơn bản đang chạy. Đèn còn ở 21233 chỉ
chuyển khi có quyền cho đúng bản mà kênh ổn định đang phát, nên lần đưa bản
nào cần mang theo các đèn này thì cũng ký một quyền. Bản phát hành theo đợt
nhưng không đổi tên vẫn cần quyền. Lần xem thử (`lamp-update check`, và lần
tự xác nhận của trình cập nhật mới) dừng trước phần sản phẩm của mọi bản phát
hành theo đợt, đổi tên hay không: trên đèn còn ở 21233, sản phẩm đổi tên được
lập kế hoạch cạnh các unit cũ sẽ có một phần mang hai tên, và trình cập nhật
mới không tự xác nhận được (bản 24132).

### Một tỷ lệ stable nhận những đèn nào

Đèn đọc nguồn stable nhận quyền Stable: quyền này không ghi tên đèn nào, và
`share_bps` chỉ là 0, 1.000 (10%) hoặc 10.000 (tất cả) (`rollout.rs`
`admit`). Nó cũng nhận quyền gate, quyền chỉ cho phép các đèn có tên trong
danh sách chuyển: đó là cách một đèn khách chuyển trên nguồn stable bằng chính
các vòng cập nhật của nó trước một đợt (#12192, gate trước một đợt, bên dưới). Những
đèn mà tỷ lệ 10% nhận được cố định theo tên máy của từng đèn và SHA-256 của
phong bì bản phát hành (`member`), nên biết được ngay khi phong bì đã ký,
trước khi công bố quyền.

Tên máy được đọc lại ở mỗi lần kiểm tra quyền (`rollout::authorize_for`), và
phải là `lamp-` cùng bốn ký tự hex viết thường. Khi lamp-update chạy không có
`--lamp`, như mọi unit của sản phẩm vẫn chạy, định danh là tên máy lúc kiểm
tra, không phải tên nó đọc lúc khởi động (`Config::lamp_from_host`): điểm phát
Wi-Fi của bước cài đặt đặt tên `lamp-xxxx` cho đèn mới sau khi lamp-update đã
chạy, và một tên chỉ đọc một lần khiến mọi vòng bị từ chối `rollout_identity`
cho tới khi khởi động lại (#12192 c8054687844, đèn 21233 trên nguồn stable).
`--lamp` ghi trên dòng lệnh vẫn phải trùng tên máy. Để in các đèn được nhận:

    python3 -IB .github/scripts/lampos-rollout-members.py \
        --envelope-sha256 <github_envelope_sha256> [--share-bps 1000] < hosts.txt

Nó đọc tên máy (`lamp-xxxx`) từ đầu vào chuẩn, in ra các đèn được nhận và số
lượng (dòng không phải tên đèn nào có thể có, vì trình cập nhật chỉ nhận quyền
trên tên máy `lamp-xxxx`, được đếm là bị từ chối); không tải hay gửi gì, nên danh sách khách hàng ở yên trên máy chạy nó.
Bài kiểm tra của nó và `the_members_script_names_the_lamps_a_share_takes`
trong `rollout.rs` ghim cùng một danh sách, nên hai bên không lệch nhau. Cách
này không chọn được đèn: muốn ghi tên, hãy trỏ từng đèn tới thư mục bản phát
hành cố định và cấp quyền gate cho nó (bên dưới).

### Cấp quyền Gate cho một bản dựng cố định

Chỉ chạy thủ công `lampos-gate-grant.yml` trên `main` sau khi thử nghiệm
đạt yêu cầu. Nhập ID lần chạy ARM64 thành công khi đẩy lên main, số bản
dựng **lớn hơn 21525**, SHA-256 của toàn bộ `lampos-manifest.json` đã ký,
thời điểm hết hạn tính bằng giây Unix trong vòng sáu giờ kể từ lúc yêu cầu
và 1–32 mã băm chữ thường khác nhau, cách nhau bằng dấu phẩy. Mỗi mã là
SHA-256 của chuỗi ASCII `lampos-rollout/1`, một byte 0 rồi tên máy chính xác
của đèn. Không nhập tên máy. Trước khi chạy, người phụ trách phát hành đối
chiếu các mã với danh sách đèn đã được phép thử, kiểm tra bản dựng và hạn
dùng. Lệnh chạy thủ công cho phép phát hành. Khi kiểm thử ngoại tuyến và
kiểm tra bản xem trước đạt yêu cầu, tác vụ ký mà không cần duyệt lần nữa.

Tác vụ dùng môi trường bảo vệ `lampos-update-publish` như khi đưa bản dựng
lên Stable và dùng khóa sẵn có với `LAMPOS_UPDATE_PUBLISH=on`. Tác vụ kiểm
tra lại bản dựng đã ký
và tải quyền phiên bản 1 lên cạnh bản kê cố định. Lần chạy khi đẩy của bản dựng
được tính khi đã thành công, hoặc khi ký và phát hành cùng mọi tác vụ khác đã
đạt, chỉ trừ tác vụ làm mới bộ nhớ đệm cho pull request (đang chạy hoặc đã đạt)
và tác vụ cấp quyền cho nguồn của đèn phát triển (ở bất kỳ trạng thái nào): cả
hai không đổi bản dựng, việc làm mới có thể mất 20 phút, và tác vụ cấp quyền
nguồn bị lỗi hay bị hủy không bao giờ chặn quyền của bản dựng. Cả hai mã băm trỏ đến
cùng dãy byte đã ký. Chỉ các đèn trong danh sách nhận 10.000 điểm cơ bản.
Bản kê giữ 1.000 điểm cơ bản. Không ghi lên Stable hoặc CDN.

Tác vụ từ chối chạy lại. Một bản dựng đã có quyền chỉ nhận quyền mới khi
quyền đó mở rộng danh sách đèn. Quyền đang dùng phải xác minh được bằng cùng
khóa và trỏ đến cùng bản kê đã ký. Danh sách mới phải giữ mọi đèn mà quyền cũ
cho phép và thêm ít nhất một đèn, hoặc, khi quyền đang dùng đã hết hạn, ghi
lại đúng các đèn đó để gia hạn cho một lần chuyển đổi chưa xong trong hạn. Quyền mới mang số phiên bản tiếp theo, và đèn
nhận nó thay cho quyền đang giữ. Quyền mới được tải lên cạnh quyền đang dùng,
quyền cũ được đổi tên thành `lampos-rollout-r<N>.json` (giữ lại, không xóa),
rồi quyền mới được đổi tên thành `lampos-rollout.json`. Giữa hai lần đổi tên,
đèn không tìm thấy quyền nào, nên chỉ cấp quyền mới khi không đèn nào trong
danh sách đang chuyển đổi: mỗi giai đoạn của tác vụ chuyển đổi đều kiểm tra
lại quyền. Nếu không xác minh được tệp sau khi tải lên, kiểm tra tệp trên bản
dựng đó trước khi làm tiếp.
Hết hạn thì ngừng nhận. Tác vụ không gia hạn quyền, khởi động chuyển đổi
hay đưa bản dựng lên Stable.

### Quyền theo đợt Stable cho bản dựng đã đưa lên

`lampos-stable-grant.yml` ký quyền mở một bản dựng đã đưa lên Stable cho các
đèn Stable, với cùng môi trường bảo vệ và khóa như quyền Gate. Chạy thủ công
trên `main` **sau** khi đưa bản dựng lên Stable và sau khi CDN sao chép nó.
Quyền gắn với mã băm của cả hai bản kê, và đèn giữ quyền đầu tiên nó đọc cho
một bản dựng: nó từ chối quyền sau mang mã băm khác. Quyền ký trước khi bản kê
trên CDN tồn tại sẽ chặn mọi đèn đã đọc nó. Giữa lúc đưa lên Stable và lúc có
quyền, đèn chỉ nhận trình cập nhật cấp 20 và chờ.

Nhập số bản dựng, tỷ lệ (`1000` cho đợt đầu, `10000` cho mọi đèn, `0` để tạm
dừng), SHA-256 của toàn bộ `lampos-manifest.json` trên GitHub Stable và trên
CDN, và thời điểm hết hạn tính bằng giây Unix trong vòng 365 ngày. Đèn Stable
có thể ngoại tuyến nhiều tháng mà vẫn tìm được lần chuyển, nên hạn dùng là một
năm. Tạm dừng là một quyền sau với
tỷ lệ 0, và mọi đèn nhận phiên bản sau thay cho quyền đang giữ. Trước khi ký,
tác vụ kiểm tra:

- bản kê trên GitHub Stable giống từng byte bản kê của chính bản dựng cố định
  (`lampos-lamp-voice-<seq>`), và mang cấp 19 hoặc 20, `lamp-update` và 1.000 điểm
  cơ bản. Bản dựng mang tệp của một bộ phận phần cứng đòi cấp 20, vì `lamp-update`
  từ chối khi thấp hơn (`manifest::PARTS_UPDATER`), nên bản dựng cấp 19 không mang
  bộ phận nào. Bản dựng đòi cấp 18 vẫn được ký khi lần cấp là tạm dừng (phần 0) hoặc
  bản dựng đó đã có lần cấp stable đang có hiệu lực: vẫn tạm dừng, giảm, giữ
  nguyên và chạy lại sau khi tạm dừng được, nhưng không bao giờ nhận đợt đầu
  hay Gate. Quyền Gate và quyền của kênh phát triển cũng chỉ gia hạn cho
  bản dựng cấp 18 với đúng các đèn đã có, còn bàn thử chỉ nhận cấp 19 hoặc 20;
- bản kê trên CDN xác minh được bằng cùng khóa và là bản sao của nó: cùng nội
  dung, chỉ khác địa chỉ tệp và mô hình, với tệp nằm dưới
  `lampos/stable/<seq>/files/`;
- hai mã băm được nhập khớp với những gì hai nguồn đang phục vụ;
- hai nguồn phục vụ cùng một quyền đang dùng, nếu có.

Quyền đang dùng phải là quyền Stable hoặc gate, cho bản dựng này hoặc bản cũ
hơn. Với bản dựng này, nó phải gắn cùng mã băm, và quyền mới mang phiên bản
tiếp theo.

**Gate trước một đợt (#12192).** Trước mọi đợt Stable, một đèn khách 21233
giống đèn Stable chuyển bằng chính các vòng cập nhật của nó trên nguồn stable.
Nhập `gate_ids`, mã băm danh tính rollout của đèn khách
(`sha256("lampos-rollout/1\0<hostname>")`, từ 1 đến 32, không bao giờ là của
khách hàng), với tỷ lệ `10000` và hạn trong vòng 6 giờ. Quyền là
`audience: gate` trên cả hai nguồn stable: chỉ các đèn có tên trong danh sách
được chuyển, mọi đèn khác chờ với `outside gate`. Khi lần chuyển của đèn khách
đã đạt, đợt cập nhật là lần chạy tiếp theo không có `gate_ids`, một quyền
Stable với phiên bản tiếp theo. Không có gì tự kiểm tra đèn khách, nên hãy
kiểm tra trước: `update/status` của nó ghi bản dựng đã được cài. Đèn khách
còn ở giữa các bước kiểm tra khi đợt mở sẽ thuộc tỷ lệ của đợt như mọi đèn
khác. Bản tóm tắt của lần chạy nhắc điều này mỗi khi quyền Stable đi sau một
quyền gate. Quyền gate không bao giờ đi sau quyền Stable
của cùng bản dựng, vì nó sẽ lấy quyền của đợt khỏi mọi đèn không có tên trong
danh sách, kể cả đèn đang chuyển. Quyền gate sau phải giữ mọi đèn mà quyền
đang dùng có.
Việc chọn đèn dùng hàm `member()` của trình cập nhật trên mã băm bản kê GitHub
và tên máy của đèn, nên có thể biết các đèn của một đợt từ mã băm đó trước khi mở.

Tác vụ ghi lên GitHub trước, rồi CDN, và đọc lại từng nơi. Trên GitHub, quyền
mới được tải lên với tên `lampos-rollout-<seq>-r<N>.json`, quyền đang dùng được
đổi về tên lưu của nó (giữ lại, không xóa), rồi quyền mới được đổi tên thành
`lampos-rollout.json`. Trên CDN, mỗi phiên bản được ghi một lần vào
`lampos/stable/lampos-rollout-<seq>-r<N>.json`, không bao giờ ghi đè, rồi vào
`lampos/stable/lampos-rollout.json` với `no-cache`. Tác vụ phát hành chạy
trong nhóm đồng thời của tác vụ sao chép CDN, không bao giờ chạy cùng lúc với
nó. Nếu lần chạy sau thấy hai nguồn phục vụ hai quyền khác nhau, nó không ký
gì. Điều đó xảy ra khi ghi lên CDN lỗi sau khi đã ghi lên GitHub. Hoàn tất
bằng tay: chép các byte của `lampos-rollout.json` đang dùng trên GitHub vào
`lampos/stable/lampos-rollout-<seq>-r<N>.json` và
`lampos/stable/lampos-rollout.json` trên CDN (với `no-cache`), rồi đọc lại cả
hai. Trước đó, lệnh tạm dừng chỉ đến các đèn đọc GitHub. Tác vụ từ chối chạy
lại, và không đưa bản dựng lên Stable hay sao chép nó.

### Nguồn cập nhật của đèn phát triển

Các đèn phát triển theo bản phát hành cuốn `lampos-lamp-voice`, không cần
cấp quyền cho từng bản dựng. Biến kho `LAMPOS_DEV_LAMPS` liệt kê chúng theo
tên máy (1–32, ví dụ `lamp-dbda,lamp-361f`); để trống thì không cấp gì. Ngay
sau khi lần chạy khi đẩy phát hành một bản dựng, tác vụ `dev-feed` của nó ký
quyền Gate cho bản dựng đứng đầu bản phát hành đó, đúng cho các đèn này, từ
lúc đó trong sáu giờ, bằng cùng môi trường và khóa như khi phát hành.
`lampos-dev-feed.yml` chạy mỗi giờ và gia hạn quyền khi còn dưới 90 phút,
hoặc cấp quyền cho bản dựng đứng đầu mà lần chạy khi đẩy chưa cấp. Cả hai
đều chạy `lampos-dev-feed.py`.

Trước khi ký, tác vụ kiểm tra bản kê đứng đầu trùng từng byte với bản kê
của bản dựng cố định (`lampos-lamp-voice-<seq>`, trên 21525), lần chạy khi
đẩy lên main của bản dựng đã phát hành nó, và chính sách của bản dựng, như
quyền Gate. Chỉ bản phát hành cuốn được ghi: quyền mới được tải lên với tên
`lampos-rollout-<seq>-r<N>.json`, quyền đang dùng được đổi sang tên
`lampos-rollout-<seq>-r<N>.json` của chính nó, rồi quyền mới thành
`lampos-rollout.json`. Bốn quyền cũ mới nhất được giữ, quyền cũ hơn bị xóa:
mỗi quyền đó đã hết hạn hoặc thuộc bản dựng khác. Quyền cho cùng bản dựng
chỉ gia hạn hoặc mở rộng danh sách, không bao giờ thu hẹp, và quyền cho bản
dựng mới hơn không bao giờ bị thay bằng quyền của bản dựng cũ hơn. Bỏ một đèn
khỏi `LAMPOS_DEV_LAMPS` làm mọi lần gia hạn cho bản dựng hiện tại bị từ chối:
quyền đang dùng hết hạn trong vòng sáu giờ, và quyền của bản dựng sau có danh
sách ngắn hơn. Một lần chạy dùng danh sách như lúc nó bắt đầu: lần chạy khi
đẩy đã bắt đầu trước khi danh sách đổi vẫn cấp bản dựng của nó cho danh sách
cũ, và vì quyền cho cùng một bản dựng không bao giờ bị thu hẹp, mọi đèn trong
đó đều nhận bản dựng ấy. Vì vậy hãy đổi danh sách trước lần hợp nhất mà bản
dựng của nó chỉ nên đến ít đèn hơn (20/12: 22693 đến cả tám đèn, vì danh sách
đổi năm phút sau khi lần chạy khi đẩy của nó bắt đầu, #9961). Một đèn rời
nguồn bằng cách xóa tệp drop-in của chính nó. Lần
chạy bị cắt sau khi tải lên hoặc giữa hai lần đổi tên được lần chạy sau làm
nốt: quyền còn nằm dưới tên mới bị xóa rồi tải lên lại, và khi không có quyền
nào đang dùng thì số phiên bản tiếp nối quyền mới nhất được giữ. Tác vụ
`dev-feed` của lần chạy khi đẩy không bao giờ làm lần chạy thất bại
(`continue-on-error`). Stable, CDN, các bản phát hành cố định và quyền của
chúng không bị đụng đến.

Một đèn tham gia sau lần chuyển đổi đầu tiên, một lần, bằng một tệp drop-in
chỉ đổi `--channel-url` trong `ExecStart` của chính `lamp-update.service`
(như `systemctl cat lamp-update.service` hiển thị) thành
`https://github.com/autonomous-ai/physical-ai/releases/download/lampos-lamp-voice/`,
đặt tại `/etc/systemd/system/lamp-update.service.d/zzzz-dev-feed.conf` (dòng
`ExecStart=` trống trước), rồi `systemctl daemon-reload` và khởi động lại
`lamp-update`. Tên tệp xếp sau các drop-in CDN nên được ưu tiên. Xóa tệp thì
đèn quay lại nguồn cũ. Trên nguồn này Harness không bị giữ phiên bản, như mọi
đèn canary. Đèn còn chạy hệ điều hành cũ vẫn chuyển đổi lần đầu bằng tay như
trước.

### Chỉ dùng cho máy khách thử nghiệm

Sau khi ký bản kê mới, chạy `.github/scripts/lampos-gate-grant-bench.py`
trên máy ký biệt lập. Truyền `--build /opt/pai-bench/build --lamp lamp-f3a7`,
`--key-file` và `--public-file` của bộ khóa thử nghiệm, `--commit` đã kiểm
tra, `--sequence` lớn hơn 21525 và `--digest` là SHA-256 của bản kê đã ký.
Giữ khóa riêng ngoài thư mục xuất. Chỉ đưa khóa công khai và bản dựng đã
ký sang máy khách. Cả hai lệnh dùng `file:///opt/pai-bench/build/`. Quyền
chỉ có hiệu lực sáu giờ cho tên máy giả lập đó. Công cụ không liên hệ
GitHub và không thực hiện chuyển đổi.

### Hai bố cục sản phẩm

Khi cài đặt, trình cập nhật đọc cả `PAI_ZONE` và `LAMP_ZONE` trong `/etc/pai/zone.env`, ưu tiên `PAI_ZONE`. Nếu múi giờ khớp, tệp được giữ nguyên từng byte. Tệp mới hoặc được cập nhật dùng `PAI_ZONE` và `PAI_UTC_OFFSET_MINUTES`.

Dịch vụ `lamp-update-apply.service` giữ nguyên quyền đã phát hành. Sau
khi chuyển, `pai-settings-stage.service` chạy cùng chương trình và giao
thức nhưng được ghi `/var/lib/pai` thay cho `/var/lib/lampOS`. Cả hai
đều bảo vệ khóa cập nhật. Trình cập nhật kiểm tra dịch vụ đã nạp trước
khi gửi yêu cầu. Trình ghi đối chiếu tên đã ký hoặc biên nhận hoàn tác
với đích đã cài và từ chối khi việc chuyển đổi chưa hoàn tất.

Các mẫu và tập lệnh chạy tác tử dùng `PAI_NS_*`, tài khoản `pai`, thư mục
`/var/lib/pai-*` và socket `/run/pai-*` như Tasks. Trình cài Harness chuẩn
bị `/usr/local/lib/pai` cho tập lệnh. Trình ghi SDK vẫn dùng đường dẫn cũ. Trình cập nhật vẫn đọc
`LAMP_HERMES_GATEWAY` và `LAMP_SKILL_DEFAULT_AGENT` từ cấu hình riêng.
Trong `pai-tasks.service`, thiết lập tương ứng cho tác nhân mặc định là
`PAI_SKILL_DEFAULT_AGENT`. Khi pai-tasks chưa báo tác nhân mặc định (nó
khởi động lại cùng lúc với lamp-update), một lượt có OpenClaw đã cài không
chạy bảo trì OpenClaw và giữ nguyên bản ghi; lượt kế tiếp biết tác nhân mặc
định sẽ chạy (#11316). Đèn chưa chọn tác nhân trong app vẫn được báo tác
nhân đầu tiên theo thứ tự, nên việc chờ kết thúc ngay khi pai-tasks trả lời.

Khi các tiến trình ghi đã dừng, trình cập nhật đổi đích của liên kết
`/usr/local/bin/harness` từ `/var/lib/lampos-tasks/.local/bin/harness` sang
`/var/lib/pai-tasks/.local/bin/harness`. Nếu thiếu liên kết thì không tạo mới.
Đích khác hoặc tệp không mong đợi sẽ chặn chuyển đổi. Biên nhận riêng của
tác vụ lưu tập lệnh gốc (tối đa 64 KiB). Sau khi xác minh việc di chuyển,
trình cập nhật đổi đường dẫn tuyệt đối trước khi khởi động Tasks. Ngay cả
lệnh kiểm tra phiên bản cũng có thể ghi lại tập lệnh. Khi hoàn tác, trình
cập nhật khôi phục nội dung gốc trước khi chốt danh sách dữ liệu để chuyển
về và khôi phục liên kết ban đầu. Dữ liệu khác do Tasks ghi vẫn được giữ.
Tập lệnh đã xóa sẽ không được tạo lại.
Các bản ghi riêng của Harness về thư mục cũ cũng đi theo (#11635, 20 Dec):
sau khi di chuyển, trình cập nhật đổi thư mục gốc ban đầu thành
`/var/lib/pai-tasks` trong `.harness/runtime/current-node`, `current-grid` và
`current-tmux`, `.harness/hook-routes/*.json`, `.harness/dsh/installed.json`,
thiết lập hook của các tác tử (`.claude/settings.json`, `.codex/config.toml`)
và `.config/autostart/harnessd.desktop`; khi chuyển về, nội dung cũ được trả
lại nguyên từng byte (`migration/host/texts.rs`). Một `current-node` còn trỏ
vào thư mục cũ khiến tiến trình nền của Harness khởi động từ một thư mục
không tồn tại, nên `harness start` không bao giờ gắn được cổng. Đèn đã di
chuyển trước bản dựng này được chính Tasks sửa ba bản ghi `current-*` khi
khởi động sau lần cập nhật kế tiếp (`crates/tasks/src/moved_home.rs`): chỉ
theo chiều tiến, chỉ với bản ghi là một đường dẫn có bản tương ứng dưới thư
mục mới. Các tệp còn lại vẫn truy cập được qua liên kết từ thư mục cũ sang
thư mục mới, liên kết này được giữ nguyên.
Đặt lại về trạng thái xuất xưởng giữ tệp thực thi Harness vì đây là phần
mềm đã cài. Tác vụ di chuyển cả thư mục Tasks nên hai đường dẫn cũ và mới
trỏ đến cùng chương trình. Kế hoạch đặt lại xóa dữ liệu xác thực, kết nối,
mã máy tính, dữ liệu CLI, tin nhắn, tuyến hook và nhật ký của chủ cũ trong
`/var/lib/pai-tasks/.harness`.

Tác vụ dành riêng tên `.pai-migration-launcher` cạnh tập lệnh. Trước khi
chốt dữ liệu chuyển về, tác vụ chỉ dọn tệp ghi dở hoặc đã ghi xong sau khi
kiểm tra nội dung. Tệp `.harness.lampos-pin` của trình cài vẫn được giữ.

Với `pai-controls.service`, trình cập nhật kiểm tra
`/etc/pai/controls/controls-pins.json` cùng `pai-voice.service`,
`pai-expression.service` và `pai-body.service`. Các biến tương ứng là
`PAI_HEAD_TOUCH`, `PAI_PRIVACY_CONTROLS` và `PAI_BUS_ROOT` (mặc định
`/run/pai-bus`). Với `lamp-controls.service`, trình cập nhật dùng bộ tên cũ.

Trước khi ghi, trình cài đối chiếu cấu hình chân của Controls với cả bốn
dịch vụ đọc tín hiệu. Khi cập nhật, tên Controls xác định nhóm dịch vụ,
cấu hình chân, tệp ghi đè, bus mặc định và đường dẫn hiệu chuẩn. Tệp ghi
đè có thể đổi cách xử lý chạm sẽ chặn chuyển bản.

Trình cài đặt ghi trang thiết lập và kế hoạch đặt lại vào `/etc/pai/setup`.
Cả hai dùng dấu `/var/lib/pai-setup/done`. Khi đặt lại, hệ thống dừng
`pai.target` trước khi xóa dữ liệu ở các kho mới. Trong lúc chuyển đổi,
trình cập nhật kiểm tra cả hai nhật ký, mỗi nhật ký chỉ dùng dấu hoàn tất
trong chính thư mục chứa nó.

Trình ghi chọn một bộ đường dẫn theo tên chương trình và dịch vụ đã ký.
Bản ghi hoàn tác lưu lựa chọn đó. Bản ghi cũ dùng đường dẫn ban đầu.
Liên kết và bản sao khôi phục mô hình dùng kho cùng thư mục gốc với mô hình.

Sau khi dừng các tiến trình ghi và xóa dấu hoàn tất, cả lần đặt lại ban đầu
và lần tiếp tục đều giữ nhật ký và chờ
`/opt/lampOS/update/current/lamp-update retire-rename`. Trước khi xóa dữ liệu
đang dùng, trình cập nhật phải giữ khóa và xác nhận đã xóa bản sao lưu,
bản thu hồi, bản tạm và khóa phục hồi của chủ cũ hoặc chưa từng chuyển đổi.
Nếu lệnh không chạy được hoặc trả về mã khác 0, hệ thống giữ nhật ký để thử
lại và chặn đăng ký chủ mới. Khi quay về bản thiết lập cũ thiếu bước này,
trình cập nhật phải xử lý các bản sao trước khi giao lại quyền điều khiển.

Khi đặt lại, hệ thống dừng các dịch vụ trợ giúp `pai-setup-*` và `pai-skills-manage`, xóa ứng dụng ở `/opt/pai/apps`, trạng thái ở `/var/lib/pai-apps-state`, gói tạm ở `/var/lib/pai-apps-staging` và dọn thư mục thật `/run/lampos-bus` mà `/run/pai-bus` trỏ tới.
Hệ thống cũng xóa dữ liệu trong `/var/lib/pai-agents`, các bản Hermes
`.old` và `.new` và các bản OpenClaw tạm. Thư mục `/var/lib/pai-openclaw.old`
có thể chứa toàn bộ dữ liệu của chủ trước nên cũng bị xóa.

Khi cài mới, tên tệp đơn vị lấy từ chính tệp nhúng. Bản đổi tên tạo tài khoản `pai` và `pai-memory`, cài
`pai.conf` và giữ hai slice gốc của trình cập nhật. Bộ đọc kiểm tra đường dẫn
cấu hình, kế hoạch đặt lại và mô hình theo tên trong bản phát hành. Bộ ghi
chỉ ghi theo bố cục đã cài. Kênh, khóa, hồ sơ và đường dẫn trình cập nhật giữ nguyên.

Các lệnh chuyển đổi của trình cập nhật đã xác nhận dùng cú pháp sau.

```text
lamp-update migration-check|migrate --channel-url URL --release-sha256 HEX
lamp-update migrate --check [--root DIR]
lamp-update migrate-back --release-sha256 HEX
lamp-update migration-health
```

Trước khi xin giấy phép, dùng quyền root chạy trình cập nhật ứng viên từ
đường dẫn tạm với `migrate --check`. Lệnh kiểm tra bố cục, tệp dịch vụ và
chương trình phụ, liên kết kích hoạt, cấu hình, tài khoản, kho dữ liệu,
đường dẫn khi chạy, cơ chế khôi phục, các điểm gắn của trình cập nhật và
sức khỏe sản phẩm. Lệnh ghi `will install` cho các tệp đích còn thiếu mà bản dựng cung cấp,
gồm chương trình, mô hình, dịch vụ, SDK, cấu hình, dấu bộ phận và cặp hồ
sơ khi cả hai tệp gốc đều vắng. Chỉ các tệp mà quá trình chuyển cần đọc
hoặc khôi phục mới phải có sẵn. Cặp tệp thiếu một hoặc đích bị chiếm vẫn
chặn quá trình chuyển. Lệnh liệt kê cùng lúc các lý do từ chối độc lập và trả
mã lỗi nếu có mục không đạt. Lệnh không cài tệp, giữ khóa ghi, dừng dịch vụ,
xin giấy phép hay sửa hồ sơ. Dùng `migrate --check --root DIR` cho ảnh
thử nghiệm gốc đã gắn. Cách này chỉ đọc hệ thống tệp, bỏ qua systemd đang
chạy, danh tính động, điểm gắn của tiến trình và bus. Dữ liệu cá nhân ở lại
trên đèn. Có thể phải kiểm tra lại kho đang thay đổi. Khi chuyển thật,
trình cập nhật vẫn xác thực bản phát hành và giấy phép đã ký, rồi kiểm tra
lại bố cục các kho sau khi chặn các tiến trình ghi.

Phân vùng chứa hồ sơ cập nhật phải còn trống ít nhất 3 GB (3.000.000.000
byte khả dụng). Trên đèn, `migrate --check` báo thiếu dung lượng cùng các
lỗi khác. Khi kiểm tra ảnh bằng `--root`, lệnh bỏ qua phép đo này.
Trước khi lấy khóa để chuyển đổi, trình cập nhật đo lại dung lượng. Nếu
không đủ chỗ hoặc không đo được, trình cập nhật giữ nguyên trạng thái
đèn và kiểm tra lại ở lần thử sau. Khi dung lượng dưới ngưỡng này, đèn
vẫn có thể khôi phục hoặc quay về phiên bản cũ.

Trên máy kiểm thử, chạy trình cập nhật đã xác nhận bằng lệnh
`/opt/lampOS/update/current/lamp-update migration-check --channel-url URL --release-sha256 HEX`.
Dùng thư mục đã ghim và SHA256 của phong bì có chữ ký đã duyệt. Lệnh
giữ khóa cập nhật, dùng khóa công khai và tên máy đã cài, yêu cầu máy đã
thiết lập xong, có cơ chế khôi phục độc lập, đúng trình cập nhật đã xác
nhận và giấy phép kiểm thử còn hạn ghi đúng máy này. **Hiện tại mọi máy HAT
v2 đều bị giữ lại** (Leo trên #12192, c7984578274): máy có bất kỳ dấu vết nào
của bộ công cụ (dịch vụ thay thế nút reset, trình đọc riêng tư, các chân mà
cách dev đã để riêng, hoặc drop-in dev dưới một trong hai unit Controls) bị từ
chối "HAT v2 reset kit present; rename held for its handoff" trước các kiểm
tra bên dưới, như trên 23970, cho đến khi các hàng nghe của HAT v2 (R11) đạt.
**Trình cập nhật hỏi cả bo mạch** (`hat_board.rs`), vì máy mới thiết lập từ ứng
dụng không có tệp nào của bộ công cụ: một máy như vậy đã chuyển với pin của v1
và công tắc riêng tư bị đọc ngược (#12192, c8022344962). PL4
(`/dev/gpiochip1`, chân 4) được nối trên v2, tới đầu thứ hai của công tắc
trượt, nên giữ nguyên mức dù đặt điện trở kéo nào; trên v1 nó đi theo điện trở
kéo. Trình cập nhật đọc chân này với mỗi điện trở kéo, hai lần, ở chế độ ngõ
vào, không bao giờ xuất tín hiệu. Máy có bo mạch v2 bị từ chối "HAT v2 board;
rename held". Máy không phân biệt được (chân đang bị dùng, không đọc được, hoặc
đổi mức trong lúc đọc) bị từ chối "cannot tell a HAT v1 board from a v2; rename
held", kèm nguyên nhân, và được hỏi lại ở vòng sau. Khi dưới thư mục gốc không
có chip này, như ở bản chụp đĩa, chỉ các tệp của bộ công cụ được đọc.
Đó là `HATV2_MOVES` trong `migration/job.rs`, đang tắt; khi bật, các kiểm tra
bên dưới quyết định. **Máy thử Gate là ngoại lệ** (Lead, #12192 c7991906886,
để R11a, R11d và R11e2 thử lần chuyển thật): máy HAT v2 được một giấy phép Gate
còn hạn ghi tên cho bản phát hành đang có thì không bị giữ, và các kiểm tra bên
dưới quyết định nó có chuyển hay không (`hatv2_held`, cách đọc của bước kiểm
tra Gate, không ghi lại gì). Máy khách hàng không bao giờ có tên trong giấy
phép Gate, nên mọi máy HAT v2 của khách hàng vẫn bị giữ; không đọc được bản phát
hành hay giấy phép cũng giữ máy lại. Cả tác vụ thủ công lẫn vòng tự động (Cập
nhật ngay, bước lên 21233) đều đọc nó. `precheck` ngoại tuyến không đọc giấy
phép nên vẫn báo mọi máy HAT v2 bị giữ; với máy Gate có tên, lệnh `check` thủ
công cho câu trả lời. Máy có bộ công cụ nhà
máy HAT v2 (#9865, #11461) chỉ được qua khi lần chuyển bàn giao nút reset,
BT_3, cho Controls mới: unit ở
`/etc/systemd/system/lamp-hatv2-reset.service` đúng là dịch vụ thay thế của
bộ công cụ, và pin được mang theo của máy khi đó đọc BT_3 (cùng quyết định
mà lần chuyển ghi lại, ở trên). Dịch vụ thay thế đọc BT_3 qua các đường dẫn
setup cũ mà lần chuyển này di dời. Máy bị từ chối, "HAT v2 reset kit
present; rename held for its handoff", khi:
- có một unit khác ở đường dẫn đó;
- pin không đọc BT_3, chẳng hạn pin không có phần công tắc trượt của v2;
- hoặc có drop-in dev cũ `zz-hatv2-dev.conf` của bộ công cụ trong
  `pai-controls.service.d`, hoặc trong `lamp-controls.service.d` nhưng không
  đúng như bộ công cụ đã ghi.

Drop-in dev đó nằm trên các máy HAT v2 mà bộ công cụ nhà máy thiết lập theo
cách đầu tiên (9–11/12), dù máy tên gì. Mỗi lần khởi động, nó chép
pin của bộ công cụ đè lên pin của Controls và bắt Controls cũ đọc công tắc
trượt qua trình đọc của bộ công cụ, `lamp-dev-privacy.service`. Máy như vậy
được qua khi drop-in trong `lamp-controls.service.d` đúng từng byte của bộ
công cụ (SHA-256 `314ae6d5…`), trình đọc là của bộ công cụ hoặc không có, và
unit ở đường dẫn của dịch vụ thay thế là của bộ công cụ hoặc không có (máy có
cả hai bộ thì chuyển cùng lúc). Khi đó lần chuyển cất drop-in cùng các
drop-in khác của unit cũ, dừng trình đọc và đặt unit của nó sang bên theo
digest, như với dịch vụ thay thế,
rồi mang pin của máy theo, có thêm phần công tắc trượt của v2 và
`button_chip` (BT_2 là nút chính, BT_3 là nút reset), để Controls mới tự đọc
cả hai. Pin của bộ công cụ mang phần công tắc trượt của v1, nên không bao giờ
được mang theo nguyên trạng. Bo mạch âm thanh được đọc như bộ công cụ đọc,
từ các card trong `/proc/asound` (`hatv2_buttons::sound`):
- **ReSpeaker Lite** (card `Lite`): máy chưa có
  `/etc/autonomous/hardware-profile` được ghi `pro-respeaker-lite`, như bộ
  công cụ ghi, để OS mới ghi các tệp image của ReSpeaker.
- **Bản Basic** (DAC của nó, USB ID `001f:0b23`, card tên gì cũng được: `lamp_dac` của bộ công cụ, `Audio` của bản bộ công cụ cũ, hay tên của nhà sản xuất trên đèn chưa qua bộ công cụ; không bao giờ là một card lạ): không ghi profile, vì
  bộ công cụ không ghi. Bản này chưa có biến thể image riêng, nên máy vẫn là
  `standard` và `asound.conf` do bộ công cụ ghi vẫn là của máy.
- **Không có cả hai:** máy giữ sản phẩm của mình, "early HAT v2 lamp with
  neither the ReSpeaker Lite nor the Basic DAC; rename held".

Profile máy đã có là của máy. Khi quay lại, drop-in và trình đọc được trả về đúng từng byte và
trình đọc được khởi động lại, profile do lần chuyển ghi được gỡ đi nếu chưa
bị đổi; pin cũ của máy không hề bị đổi. Trình đọc chỉ được coi là của bộ
công cụ khi unit của nó đúng từng byte của bộ công cụ
(`hatv2_buttons::DEV_PRIVACY_SHA256`, `e27f8290…`: phiên bản duy nhất của
`robots/lamp/hardware/test/tools/hatv2/lamp-dev-privacy.service`, mà
`hatv2-setup.sh` cài nguyên trạng). Máy có bất kỳ unit nào khác ở đường dẫn
đó bị từ chối.

Công tắc trượt của HAT v2 nằm trên cùng đường của v1 nhưng theo chiều ngược
lại, và lần chuyển mang theo pin riêng của máy đúng như đang có. Vì vậy máy
mà bộ công cụ đã đánh dấu là HAT v2 (có dịch vụ thay thế nút reset, có trình
đọc riêng tư `lamp-dev-privacy.service`, hoặc có pin mà cách dev cất riêng,
`controls-pins.before-hatv2-dev.json`, bất kỳ thứ gì ở một trong các đường
dẫn đó) chỉ được chuyển khi `controls-pins.json` của chính máy đọc công tắc
theo kiểu v2: chip 1 đường 9, `active_low: false`. Nếu không, Controls mới
sẽ đọc chế độ riêng tư BẬT thành mở và cho phép micro. Máy như vậy bị từ
chối, "HAT v2 board whose pins read v1's slide; rename held", và máy không có
pin riêng cũng vậy, vì pin của bản dựng là của v1 (#12192). Trình đọc riêng
tư của bộ công cụ, nếu vẫn bật sau khi drop-in dev đã được gỡ, giữ đường của
công tắc trượt, và lần chuyển chỉ cất nó đi trên máy đời đầu mà nó chuyển,
nên mọi máy khác có nó cũng được giữ lại ("HAT v2 reset kit present"). Máy
đời đầu mà lần chuyển chuyển đi (ở trên) qua được cả hai kiểm tra này: pin
trên đĩa là của bộ công cụ, theo kiểu v1, nhưng lần chuyển mang chúng theo
kiểu v2 và cất trình đọc đi. Máy v1 không có những thứ này và được chuyển
như trước.

Giấy phép phát hành ổn định không thay thế được. Lệnh không chuyển sản phẩm hay lưu phê duyệt.

Người vận hành máy kiểm thử chạy tác vụ độc lập với quyền root bên ngoài
`lamp-update.service`, dùng cùng tệp thực thi và tham số nhưng thay
`migration-check` bằng `migrate`. Tác vụ lấy lại khóa và kiểm tra giấy phép
có chữ ký trước khi chuẩn bị, trước khi dừng các tiến trình ghi và trước
khi xác nhận. Tác vụ kiểm tra mã chương trình trong vùng riêng, lưu cấu
hình và danh sách dịch vụ ban đầu, dừng cả hai nhóm tiến trình ghi, di
chuyển các kho khi đang chặn ghi, kiểm tra dữ liệu từng người rồi cài cấu
hình và chuyển nhóm dịch vụ. Trình cập nhật phải khởi động lại với đúng
quyền gắn kết.

Lần chuyển đầu tiên cần đủ 22 tệp mô hình và thông báo trong danh mục
đã ký (244.495.855 byte). Sau khi tải chương trình và trước khi dừng dịch
vụ, tác vụ kiểm tra dung lượng trống trên phân vùng `/opt/pai` cho các
chương trình chính và phụ, mô hình và phần dự phòng đã cấu hình. Tác vụ
đối chiếu kích thước cùng SHA-256 đã ký trong khi
sao chép từng tệp từ `/opt/lampOS`. Liên kết nguồn duy nhất được chấp nhận
là `current` của Voice trỏ đến phiên bản đã duyệt trên 21233 hoặc 21434.
Tác vụ mở trực tiếp thư mục đó. Ba tệp nằm cạnh chương trình Voice mới
trong thư mục mang tên mã băm. 19 tệp còn lại giữ đường dẫn tương ứng
dưới `/opt/pai`. Quyền của các tệp là 0644.
Tệp nguồn phải thuộc trình cập nhật với quyền 0644 nhưng có thể có
nhiều liên kết: vòng cập nhật của 21233 liên kết cứng mô hình không đổi
từ bản dựng trước và cũng giữ nó trong kho mô hình bằng một liên kết.
Mô hình nằm ngoài một phần có thể là liên kết tương đối mà 21233 ghi tới
mục của nó trong kho (`../…/models/<sha256>`): chỉ đúng nội dung đó, cho
đúng đường dẫn và mã băm đã ký, do trình cập nhật sở hữu. Khi đó tác vụ
đọc mục từ thư mục kho mà không đi theo liên kết. Mọi cách sắp xếp khác
ở đường dẫn cũ (liên kết khác, `current` của Voice trỏ tới phiên bản khác,
không có tệp) thuộc hệ điều hành cũ và không bao giờ bị xét (#9961): tác vụ
đọc cùng mô hình đó từ thư mục kho theo mã băm đã ký, kèm một dòng nhật ký.
Chỉ khi byte ở cả hai nơi đều không phải bản đã ký thì mới từ chối. Mỗi bản
sao có đúng một liên kết. `migrate --check` đọc mọi mô hình cũ theo cùng cách và tính mã
băm, không ghi gì, nên lamp nó cho qua cũng qua được bước Programs. Lời
từ chối nêu đường dẫn cũ.

Mỗi phần được đưa vào sử dụng cùng các mô hình của nó và dùng chung một
danh mục inode. Tác vụ kiểm tra các tệp trước khi đặt vào vị trí chính thức
và kiểm tra lại trước khi khởi động. Mã băm mô hình được ghi cùng các thiết
lập đã cài. Nếu thiếu tệp hoặc nguồn đã đổi, tác vụ dừng chuẩn bị. Khi
hoàn tác, tác vụ kiểm tra định danh trước khi thu hồi bản mới, giữ nguyên
mô hình cũ và liên kết Voice. Bước này không tải mô hình qua mạng.

Tác vụ kiểm tra kích thước và mã băm của gói kỹ năng sản phẩm đã ký.
Khi vẫn chặn ghi, tác vụ đối chiếu từng tệp trong kho đã di chuyển
với biên nhận tại `/var/lib/lampOS/skills`. Nếu tệp đã bị sửa gây xung
đột hoặc tệp có biên nhận đã bị xóa, tác vụ dừng chuyển đổi. Tác vụ lưu
dữ liệu hoàn tác, cài các tệp đã ký rồi kiểm tra từng tệp và mã băm mới
tại `/var/lib/pai/skills` trước khi lưu trạng thái và cho phép ghi lại.
Trước khi chốt danh sách kho hiện tại, tác vụ chỉ hoàn tác các tệp
vẫn khớp với nội dung đã ghi, giữ nguyên các lần sửa và xóa sau đó.
Tác vụ ghi riêng quyền sở hữu tệp tạm để khi thử lại không xóa tệp của
tiến trình khác.

Khóa công khai của Store tại `/var/lib/pai/skills/store-key.pub` là một
thiết lập được ký riêng. Sau khi xác nhận di chuyển, tác vụ ghi khóa còn
thiếu với quyền `0644` hoặc thay khóa khớp với biên nhận cũ. Khóa trùng
khớp giữ nguyên inode. Biên nhận thiết lập mới lưu mã băm đã ký. Trước khi
chốt dữ liệu chuyển về, tác vụ chỉ xóa khóa vừa cài hoặc khôi phục khóa
trước đó nếu tệp vẫn khớp với nội dung tác vụ đã ghi.

Trên ảnh hệ thống Orange Pi gốc, chỉ `/usr`, `/usr/local`, `/usr/local/bin`
và `/opt` được phép có quyền ghi theo nhóm khi kiểm tra thư mục cha.
Trình cập nhật yêu cầu đúng chế độ `0775`, UID và GID bằng 0, không có ACL
truy cập hay ACL mặc định, nguồn tài khoản cục bộ (có thể kèm systemd trên
đèn đang chạy) và chỉ root thuộc nhóm 0. Trình cập nhật đối chiếu inode
của thư mục đã mở với inode đã ghi nhận. Quy tắc này áp dụng cho đường
dẫn khởi chạy, bước chuẩn bị chương trình và hoàn tác. Khi chuẩn bị và cập
nhật SDK, tác vụ cũng kiểm tra `/usr` và `/usr/local` theo quy tắc này.
Cả `/usr/local/lib` và `/usr/local/lib/pai` đều không được cho phép nhóm
hay người khác ghi. Quyền truy cập
của ảnh hệ thống được giữ nguyên.

Khi kiểm tra trước và khi chuyển đổi, `lampos.target` và
`lamp-health.service` phải đang chạy, còn `pai.target` phải đang dừng.
Tác vụ kiểm tra lại sau khi chuẩn bị và trước khi dừng các tiến trình ghi,
để tránh khởi động sản phẩm đang dừng hoặc chuyển đổi khi không thể phát
báo cáo sức khỏe mới.

Khi xét điều kiện chuyển đổi, tác vụ kiểm tra đường dẫn chạy của cả hai
cấu hình mà không sửa chúng. Tác vụ kiểm tra lại sau bước chuẩn bị và
trước khi dừng sản phẩm cũ. Thư mục tác nhân cũ `/run/lampos-agent` trở thành
một liên kết tới `/run/pai-agent` (#9961), chỉ thay thư mục cũ khi trong đó
chỉ có socket cũ của Control hoặc liên kết `agent.sock` của sản phẩm trước;
mục khác ở đó khiến tác vụ từ chối chuyển đổi ngay cả khi tác nhân tùy chọn
đang tắt, và được giữ nguyên. Bước kiểm tra chấp nhận liên kết này, và khi
quay lại, thư mục của cấu hình cũ được tạo lại.

Lần chuyển đầu tải từng chương trình và gói kỹ năng vào tệp vô danh trên
phân vùng của trình cập nhật. Linux phải hỗ trợ `O_TMPFILE` trên phân vùng
này. Trình cập nhật đối chiếu kích thước và mã băm đã ký trước và trong khi
cài đặt. Khi tiến trình thoát hoặc máy khởi động lại, các tệp tải xuống
được giải phóng kể cả trước biên nhận Programs đầu tiên. Lần thử lại giữ
nguyên các thư mục `.gate-*` khác. Nếu không thể tạo tệp vô danh, tác vụ
dừng trước khi chặn ghi.

Với ứng dụng đã cài từ Store, tác vụ chỉ chấp nhận liên kết
`<app>/current` và `<app>/.current.new` của trình cài đặt. Đích phải là
thư mục phiên bản cùng cấp đã tồn tại, với ba thành phần số. Đường dẫn
tuyệt đối, liên kết lồng nhau hoặc trỏ đến ứng dụng khác làm tác vụ dừng.

Tác vụ chỉ công bố `pai.conf` sau Committed để lần khởi động lại ở
Switch không thay đổi danh mục đã niêm phong.
Connect SDK mặc định bật sau khi cài mới. Bản 21233 và 21434 xóa tệp
thiết lập khi người dùng tắt quyền truy cập. Khi chuyển từ hai bản này,
nếu không có tệp cũ, kể cả khi chưa từng bật, tác vụ ghi rõ trạng thái
tắt và ghi quyền sở hữu tệp mới vào biên nhận. Tác vụ kiểm tra lựa chọn
trước khi kích hoạt và khi kiểm tra sức khỏe. Trước khi người dùng hoàn tác,
trình cập nhật giữ khóa và kiểm tra sự hiện diện cùng từng byte của cả
hai tệp quyền nhà phát triển và Local Agent. Nếu lựa chọn đã đổi hoặc
quyền đang được thay đổi, tác vụ giữ nguyên biên nhận, sản phẩm đang chạy
và lựa chọn hiện tại. Khi tiếp tục hoàn tác bị gián đoạn, tác vụ vẫn chấp
nhận tệp đã gỡ. Tệp bật có sẵn được khôi phục với inode ban đầu.
Khi bật Local Agent, Setup chờ khóa này tối đa tám giây kể cả khi tài
khoản đã có. Setup kiểm tra lại quyền nhà phát triển, chuẩn bị tài khoản
và ghi tệp cấu hình trước khi nhả khóa. Control khởi động lại riêng sau
khi gửi phản hồi.
Khi tắt Local Agent, Setup giữ khóa trước khi kiểm tra tệp, kể cả khi không có tệp để xóa.

Nếu thiếu cả `/etc/lampOS/robot.toml` và `/etc/lampOS/ROBOT.md`, tác vụ
lấy danh sách bộ phận từ hồ sơ đèn đi kèm trình cập nhật đã ký. Sau
Committed, tác vụ cài cả hai tệp vào `/etc/pai` với đường dẫn mới đến
danh mục biểu cảm và cấu hình chân điều khiển. Khi hoàn tác, tác vụ kiểm
tra rồi gỡ cặp tệp vừa cài trước khi kiểm kê dữ liệu chuyển về. Hai đường
dẫn cũ vẫn trống. Nếu máy đã có đủ hai tệp, tác vụ chuyển chúng cùng các
kho riêng. Nếu thiếu một tệp, có liên kết tượng trưng hoặc hồ sơ không
hợp lệ, tác vụ từ chối trước khi chuyển.

Trước khi di chuyển kho, tác vụ đổi tên `lampos.conf` để tmpfiles không
đọc khi khởi động. Quy tắc khởi động và các drop-in đã ghim của hệ điều hành
cũ (ghi chú thoát, drop-in Store, quyền nhà phát triển và drop-in tác nhân
cục bộ) không bao giờ bị xét: nội dung nào đang có cũng được cất đi nguyên
trạng theo mã băm, kèm một dòng nhật ký nếu không phải bản đã phát hành, và
khi quay về được đặt lại đúng từng byte. Nếu không có quy tắc khởi động thì
không cất gì và khi quay về vẫn không có. Quyền nhà phát triển luôn là lựa
chọn của người dùng: có `developer.conf` thì sản phẩm mới bật quyền này. Khi
quay về, chỉ quy tắc đã duyệt mới tạo các mục `/run` của hồ sơ cũ; với quy
tắc khác, tmpfiles của hệ điều hành cũ tự tạo ở lần khởi động sau. Khi hoàn tác, tác vụ gỡ `pai.conf` trước
khi di chuyển kho về. Biên nhận trạng thái cũ được ghi trước Reversed.
Quy tắc cũ chỉ được khôi phục khi Reversed đã ghi bền vững và rào chắn
ghi vẫn còn hiệu lực.
Nếu máy khởi động lại giữa chừng, tmpfiles không tạo lại thư mục trống
cho giọng nói, sự đồng ý, kỹ năng phát triển hay đèn ở phía vừa rời đi.

Trước khi gỡ rào chắn ghi, tác vụ chỉ áp dụng các quy tắc thư mục đã duyệt
trong `/run`. Tác vụ đặt `/run/lampos-bus` thành `root:pai` với quyền
2770, tạo liên kết `/run/pai-bus` tới đó và trỏ tên socket tác nhân cũ tới
`/run/pai-agent/agent.sock`. Bước này không sửa kho đã niêm phong hay
thiết lập của người dùng. Khi hoàn tác, kể cả khi cách ly kho, tác vụ
khôi phục tài khoản rồi tạo lại các thư mục chạy cũ và gỡ hai liên kết
khớp trước khi khởi động lại dịch vụ cũ. Nếu kiểm tra thất bại, rào chắn
ghi vẫn còn hiệu lực.

Sau khi khởi động lại, sản phẩm mới có thể khai báo chủ đề dùng chung trước.
Với chủ đề giữ nguyên đường dẫn trên hai thư mục bus của sản phẩm, tệp khai báo
ghi tên cũ của kiểu thông điệp đã có ánh xạ. Nhờ vậy khi hoàn tác, tiến trình
phát cũ có thể chạy lại ngay trong cùng phiên khởi động. Ví dụ, tệp của
`speaker/state` ghi `lamp_msgs/SpeakerState`, còn trình đọc mới vẫn trả về
`pai_msgs/SpeakerState`. Tiêu đề và nội dung thông điệp không đổi.

Khi hoàn tác, sau khi dừng các tiến trình ghi và nguồn kích hoạt, tác vụ
xóa trạng thái lỗi systemd theo đúng tên từng unit mới đã cài trước khi
gỡ tệp. Tác vụ kiểm tra lại từng unit vừa đặt lại đã ngừng hoạt động và
không còn tiến trình chính. Trạng thái lỗi của các unit cũ vẫn được giữ.

Ở cả hai chiều, tác vụ giữ các liên kết kích hoạt và khởi động các unit
đã bật, các phụ thuộc trực tiếp và gián tiếp qua `Wants=` và các unit đang
chạy độc lập. Unit bị lỗi hoặc đang khởi động lại vẫn nhận yêu cầu chạy
với `--no-block`. Cổng đã tắt và đang dừng vẫn dừng. Các điều kiện systemd
và lựa chọn của chủ đèn đối với cầu nối vẫn có hiệu lực. Chỉ cổng đã bật
mới cần các điểm vào đang dùng (trình bọc của agent, namespace của nó và
harness hook). Các image cũ được nâng lên 21233 để lại một
`lamp-hermes-gateway.service` đã tắt mà không có điểm vào nào. Unit này được
mang theo nguyên vẹn, không bao giờ được khởi động, và khi chuyển về thì giữ
đúng từng byte.

Trên máy đã cài, bộ hẹn giờ, trình lưu nhật ký khi tắt máy và móc ghi lỗi
giữ tên cũ. Nhật ký vẫn ở `/var/lib/lamp-journal` khi chuyển và hoàn tác.
Trình lưu tiếp tục xóa dữ liệu sau 72 giờ tại đó. Khi chủ đèn yêu cầu quên
hoặc đặt lại máy, dấu của lần khởi động này được ghi tại đó ngay cả khi
chưa có nhật ký. Nếu đã có thư mục nhật ký thứ hai, máy từ chối chuyển.
Ảnh cài mới dùng `/var/lib/pai-journal`. Bridge không truy cập được cả hai.

Systemd cũng nạp cấu hình ghi lỗi Voice qua tên cũ. Khi kiểm tra hệ thống
đang chạy, tác vụ chỉ chấp nhận cấu hình này cho `pai-voice.service` tại
`/etc/systemd/system/lamp-voice.service.d/lamp-fault-keep.conf` nếu nội dung
khớp từng byte với bản 21233 và 21434. Tệp bị sửa hoặc liên kết tượng trưng
đều bị từ chối. Khi chuyển đổi, tác vụ giữ nguyên tệp này trên máy.

Nếu một tệp thường thay đổi trước khi dừng dịch vụ, tác vụ hủy chuyển đổi,
khôi phục quy tắc khởi động đã cất và giữ nguyên thay đổi. Biên nhận ghi
riêng giai đoạn có thể dừng dịch vụ và di chuyển kho nhưng chưa được phép
đưa unit mới vào sử dụng. Khi hủy, tác vụ trả kho về chỗ cũ, kiểm tra lại
chủ sở hữu, quyền, tên và liên kết kích hoạt rồi khởi động lại dịch vụ cũ.
Nếu liên kết kích hoạt thay đổi, liên kết phải phù hợp với quy tắc trong
gói cài đặt. Khi hủy, tác vụ giữ liên kết và khởi động lại dịch vụ theo
danh sách đã ghi trước đó.
Kể từ lúc được phép đưa unit mới vào sử dụng, khi hoàn tác phải kiểm tra
đúng mã băm ban đầu.

Một số ảnh xuất xưởng thiếu `lampos.slice`, `lamp-region.path` hoặc cả hai.
Khi chuyển đổi, tác vụ cài đủ các unit mới, kể cả `pai.slice`. Nếu trước đó
chưa có unit theo dõi vùng, tác vụ bật và khởi chạy `pai-region.path` rồi
kiểm tra unit đang hoạt động. Nếu unit cũ đã có nhưng bị tắt, unit mới vẫn
tắt. Liên kết kích hoạt bị đứt hoặc unit bị che bằng mask vẫn chặn chuyển đổi.
Khi quay lại, tác vụ gỡ các mục đã thêm rồi đối chiếu tệp và liên kết với
danh sách ban đầu của chính đèn đó.

Ngay trước khi chặn ghi, tác vụ lưu tên các unit đang chạy, các unit đã
hoàn tất thành công có bằng chứng và các thành phần tốt từ báo cáo thật
trên `lamp/health`. Tác vụ đọc trực tiếp chủ đề cũ trước khi đổi tên bus.
Báo cáo `robot/health` phải còn mới và được phát sau khi chặn ghi. Trong
hai phút, mỗi thành phần và unit sản phẩm vốn tốt được kiểm tra lại, kể cả
dịch vụ tạo thư mục skill-start và phép thử sẵn sàng của các cổng đã chạy.
**Khi hệ điều hành mới đã khởi động, lần chuyển được giữ, bất kể sức khỏe
hay các unit nói gì (phán quyết của chủ sản phẩm, #9961, 18/12).** Hệ điều
hành mới được coi là đã khởi động khi rào chặn ghi được mở, sau khi các kho
và tài khoản đã đổi tên và bản dựng đã được cài. Khi đó mọi unit được xếp
hàng khởi động mà không chờ. Một unit khởi động lỗi, một thành phần suy
giảm hoặc thiếu, các điểm gắn của trình cập nhật và Harness lúc khởi động,
mỗi thứ là một dòng nhật ký `lamp-update: the move is kept; <unit or part>:
<why>`, và không bao giờ dẫn tới quay lại. Chỉ lỗi xảy ra trước thời điểm
đó (kho hoặc tài khoản chưa đổi tên, bản dựng chưa cài) mới đưa hệ điều
hành cũ trở lại. Tác vụ lưu giai đoạn `Started` ngay khi rào chặn được mở,
nên nếu mất điện hoặc tiến trình dừng giữa lúc khởi động hay trong hai phút
chờ sức khỏe, lần phục hồi tiếp theo hoàn tất nó như một lần chuyển được
giữ, và `migrate-back` cho tác vụ đó cũng giữ nó và từ chối. Một lần quay
lại được chọn từ một lần chuyển đã giữ được ghi lại trước khi bất cứ thứ gì
được đưa về, nên một lần quay lại bị cắt giữa chừng sẽ được tiếp tục như
một lần quay lại, không bao giờ bị giữ với các kho mới về được một nửa. Bản thân lần quay lại vẫn chờ mọi unit đã chạy trước đó. Các thành phần đã
thiếu, cảnh báo hoặc lỗi và các dịch vụ ngoài sản phẩm không cản trở
chuyển đổi. Báo cáo thiếu hoặc không hợp lệ không thể dùng làm mốc hay
chứng minh đã phục hồi. Tuổi của selftest là thời gian từ lần chạy gần
nhất. Kết quả OK trong báo cáo mới vẫn hợp lệ sau năm giây.

Trình cập nhật và tiến trình Health mới cùng dùng đồng hồ đơn điệu của
hệ thống để ghi mốc chuyển đổi và thời điểm trong tiêu đề `robot/health`.
Báo cáo đầu tiên và các báo cáo sau phải mới hơn mốc đó, còn hạn và
không muộn hơn thời điểm kiểm tra.

Trình cập nhật cố định giữ `lampos-parts.slice` và nhóm cha `lampos.slice`
hoạt động. Mỗi lần kiểm tra sức khỏe, tác vụ đọc cây cgroup v2 cũ. Chỉ PID
của trình cập nhật đã xác minh khi kiểm tra điểm gắn kết được phép còn lại,
trong nhóm dịch vụ riêng. Nhóm giọng nói đang hoạt động nhưng rỗng vẫn hợp
lệ. Tiến trình khác, dữ liệu nhóm không đọc được hoặc dịch vụ hay bộ kích
hoạt của sản phẩm cũ còn chạy đều chặn việc chấp nhận bản mới.

Trước khi dừng sản phẩm, tác vụ dành 48 MiB và 256 inode trong thư mục
biên nhận riêng của trình cập nhật, trên cùng hệ thống tệp với các unit
systemd và kho dữ liệu. Hai tệp riêng, mỗi tệp 8 KiB, giúp khởi
động lại tiến trình bảo vệ khi hết chỗ. Mỗi lần cấp phát thất bại có thể
giải phóng một tệp. Lần ghi PID đầu có thể dùng hết inode vừa giải phóng.
Lần khởi động tiếp theo cần inode thứ hai để thay tệp một cách nguyên tử.
Cả hai lần đều giữ nguyên 256 inode dành cho khôi phục. Phần dự trữ vẫn còn nếu tác vụ bị
gián đoạn. Khi thành công, tác vụ đổi tên biên nhận đang hoạt động và đồng
bộ thư mục trước khi giải phóng phần dự trữ. Nếu gián đoạn lúc dọn dẹp,
khi khởi động lại, trình cập nhật lấy khóa và chỉ dọn tiếp nếu có biên nhận
kết thúc và không có tác vụ đang chạy. Dọn dẹp không đảo ngược quyết định
giữ bản mới. Nếu hoàn tác lỗi khi còn dưới 256 inode trống hoặc dưới
48 MiB và vẫn còn phần dự trữ, tác vụ giải phóng phần này rồi thử hoàn tác
có kiểm tra thêm một lần. Khi ở bước Restoring hoặc Withdrawing, tác vụ
di chuyển phiên bản 2 dùng bản kiểm kê đã lưu và kiểm tra lại các dấu xác
thực khi vẫn chặn ghi. Tác vụ không lập bản kiểm kê mới. Nếu lần thử này
thất bại, nhật ký hiện tại quyết định có thể cách ly hay không. Nếu đã lưu
quyết định cách ly, đang ở bước Committed hoặc có thể cách ly khi hoàn tác
phiên bản 1, tác vụ bỏ qua lần thử này và giải phóng phần dự trữ
trước khi ghi quyết định cách ly, điều kiện dịch vụ và biên nhận tạm giữ.

Khi được yêu cầu hoàn tác, tác vụ kiểm tra dung lượng ghi nhật ký trước
khi dừng sản phẩm và kiểm tra lại khi đã chặn ghi. Nếu hoàn tác lỗi sau
khi xác nhận chuyển đổi, tác vụ lưu quyết định cách ly, khôi phục nhóm dịch
vụ và tài khoản cũ đã kiểm tra, rồi đối chiếu từng kho với cả hai đường dẫn và
biên nhận. Kho chưa xác minh vẫn nằm trên đĩa. Điều kiện systemd lâu dài
chặn chương trình liên quan và giới hạn gắn kết che cả hai đường dẫn khỏi
các dịch vụ khác. Bộ nhớ và nhận diện dùng chung bằng chứng từng người.
Khi chặn nhận diện, giọng nói chạy ở chế độ phòng riêng, không dùng mẫu
giọng chủ nhân. Nếu kho phiên thoại bị chặn, phiên dùng vùng lưu tạm.
Trong vùng này, dịch vụ gắn các thư mục riêng có quyền 0700 cho phiên
thoại, trạng thái tắt tiếng và thiết lập ban đầu. Bản giọng nói cũ chỉ
tạo thư mục cuối cùng của từng phiên. Khi khôi phục, tác vụ chờ tối đa
20 giây để các dịch vụ cũ đang khởi động chạy xong bước khởi động,
rồi kiểm tra tiến trình và bản tin từ vòng đèn.
Cấu hình nhà cung cấp giọng nói hoặc hiệu chuẩn thân máy chưa xác minh
sẽ chặn khởi động.

Chỉ gỡ rào chắn chung sau khi lưu bền vững biện pháp cách ly. Tác vụ xác
nhận target cũ chạy, target mới dừng và chương trình bị chặn không chạy.
Trong trường hợp đặc biệt này, tác vụ khởi động cả giọng nói, biểu cảm và
thân máy cũ dù trước đó đang dừng. Trên đèn thật, Body phải có trong kế
hoạch khởi động của lần chuyển đổi. Lần chuyển đổi chỉ chờ Body chạy khi
trạng thái đã lưu cho thấy Body đang chạy, hoặc không thấy Health chạy.
Đèn có Body đã dừng từ trước, ví dụ do rút bộ điều khiển, được xếp hàng
khởi động Body mà không chờ. Lần chuyển đổi không thể làm Body chạy khi sản
phẩm cũ cũng không làm được, và chờ Body chỉ khiến lần chuyển đổi bị hoàn
tác. Chỉ khi `systemd-detect-virt --vm` xác nhận máy ảo, không có
`/dev/ttyACM0` và trạng thái đã lưu cho thấy Health đang chạy còn Body
không chạy, Body mới được bỏ khỏi kế hoạch. Nếu không xác nhận được máy ảo,
Body vẫn ở trong kế hoạch. Khi quay lại, đèn được trả về như
cũ: tác vụ chỉ chờ Body nếu trạng thái đã lưu cho thấy Body đang chạy, còn
không thì xếp hàng khởi động Body mà không chờ. Nhờ vậy, đèn có Body đã
dừng từ trước khi chuyển đổi, ví dụ do rút bộ điều khiển, vẫn quay lại xong
với giọng nói đang chạy. Bản thân lệnh tạm giữ vẫn chặn các bản cập nhật
tiếp theo cho đến khi được gỡ. Nếu thiếu trạng thái
đã lưu, vẫn cần đủ ba tiến trình. Trước khi ghi biên nhận tạm giữ, các tiến trình
bắt buộc phải giữ nguyên PID qua hai bản tin `light/state` còn hạn từ cùng
nguồn vòng đèn với số thứ tự và thời điểm tăng dần. Tác vụ kiểm tra
mỗi 250 ms trong tối đa 20 giây. Đèn tắt vẫn hợp lệ. Phép kiểm tra không
gửi lệnh cho vòng đèn. Nếu dọn dẹp chưa xong, sản phẩm cũ đã xác minh
cũng có thể tiếp tục chạy.
Cả hai trường hợp đều là lỗi. Biên nhận riêng
`/var/lib/lampos-update/migration-held.json` chặn chuyển đổi và bảo trì
thông thường, không tự hoàn tác lại. Lệnh `lamp-update migration-health`
thoát với mã 1 và in JSON gồm `status` là `held`, `held_units`,
`automatic_retry` là false và mô tả lỗi `failure` không chứa dữ liệu riêng.
Không công bố toàn bộ biên nhận. Nếu chưa xác nhận khởi động an toàn,
biên nhận đang hoạt động vẫn được giữ để khôi phục.

Trước khi di chuyển dữ liệu riêng, tác vụ ghi lại các thư mục cha còn thiếu trong `/opt/pai`, `/etc/pai`, `/var/lib/pai` và `/var/lib/pai-setup`, kể cả bốn thư mục gốc này. Tác vụ tạo các thư mục còn thiếu và giữ trạng thái thiết lập ở chế độ 0700. Tác vụ cũng ghi lại các thư mục cấu hình bổ sung và kích hoạt systemd còn thiếu của cả hai thế hệ. Sau khi gỡ các điều kiện tạm thời và liên kết kích hoạt, tác vụ khôi phục kiểm tra lại cùng danh sách đơn vị và chỉ xóa thư mục trống đã ghi nhận là chưa tồn tại. Tác vụ dừng nếu gặp liên kết tượng trưng trong đường dẫn cha.

Khi còn `migration-active.json`, hệ thống tạm dừng bảo trì thông thường.
Nếu lỗi, tác vụ cố khôi phục sản phẩm cũ. Khi chờ giữa các vòng, trình cập nhật kiểm tra tác vụ bị gián đoạn
mỗi hai giây. Nếu khóa đang bận thì không tính là một lần thử. Dịch vụ
yêu cầu khôi phục ngoại tuyến tối đa ba lần trong mỗi phiên chạy,
mỗi lần cách nhau ít nhất 30 giây.
Để hoàn tác sau khi đã giữ bản thử, dùng cùng tệp thực thi với
`migrate-back --release-sha256 HEX`. Trước khi thu hồi dữ liệu, kể cả khi thử lại, tác vụ kiểm tra tiến trình hiện tại của dịch vụ cập nhật đang giữ khóa và chưa chạy bảo trì thông thường. Nếu tác vụ dừng trước khi khởi động lại dịch vụ, dịch vụ phát hiện biên nhận giữa các vòng và tự chạy lại để vào chế độ khôi phục. Lệnh kiểm tra lại bản ghi đã ký
ngoại tuyến. Không xóa biên nhận để thử lại.

Sau khi chuyển, nếu kiểm tra sức khỏe thất bại hoặc có lệnh hoàn tác hợp lệ,
tác vụ dừng cả hai nhóm dịch vụ trước khi đọc dữ liệu. Với nhật ký v2,
tác vụ lập lại danh mục khi đã chặn ghi, kể cả kho mới và thư mục rỗng.
Tác vụ di chuyển từng kho hiện tại về tên cũ mà không ghi đè, rồi kiểm tra
dữ liệu và bằng chứng theo từng người. Kho đã xóa và liên kết công khai
tương ứng vẫn vắng mặt. Khi thử lại, inode đã ghi phải có ở đúng một bên
và mã kiểm tra phải khớp.

Kho lưu cấu hình systemd theo dõi riêng hai quy tắc sysstat. Trước khi
Region chạy, tác vụ chuyển lưu từng tệp `lampos.conf` gốc của
`sysstat-collect.service` và `sysstat-summary.service`, sau đó cài điều kiện
dùng `/etc/pai/sysstat-on`. Khi hoàn tác, tác vụ khôi phục các tệp gốc với
điều kiện `/etc/lampOS/sysstat-on` trước khi systemd nạp lại cấu hình.
Quy tắc vốn không có sẽ được gỡ. Khi khởi động lại bản cũ, Region bị
chặn nên không ghi đè các điều kiện đã khôi phục. Tệp cho phép thu thập
được chuyển cùng cấu hình hiện tại, kể cả thay đổi sau khi chuyển.

Biên nhận mới cũng ghi lại các dịch vụ bảo trì chưa có trước khi chuyển.
Khi cả hai nhóm đã dừng, tác vụ hoàn tác gỡ các dịch vụ OpenClaw, Hermes
và khởi động kỹ năng được tạo thêm cùng các liên kết kích hoạt khớp chính
xác, kể cả liên kết mất đích được thêm sau khi xác nhận. Các mục đã có
trong danh mục được hoàn tác theo danh mục đó. Tác vụ gỡ các dịch vụ mới
cài cho cấu hình, SDK, trình ghi và Harness, đồng thời khôi phục dịch vụ
Harness cũ nếu đã bị thay thế. Dịch vụ hoặc liên kết không khớp sẽ chặn
việc dọn dẹp. Nếu đường dẫn tạm của dịch vụ Harness đã có tệp, yêu cầu
hoàn tác mới bị từ chối trước khi dừng dịch vụ. Chỉ khi tiếp tục khôi phục
bị gián đoạn mới được xử lý tệp ghi dở đã xác minh.
Biên nhận cũ không cấp thêm quyền xóa. Tác vụ giữ lại hồ
sơ khôi phục đã xác minh và các kho dữ liệu cá nhân, kể cả thư mục nhà
của Tasks.

Sau khi khởi động lại các dịch vụ, tác vụ hoàn tác thông thường chờ tối đa
hai phút để xác nhận chỉ đích cũ hoạt động, các dịch vụ từng chạy đã sẵn
sàng, các tác vụ cần thiết từng hoàn tất vẫn thành công và các mục chẩn
đoán từng tốt vẫn tốt. Tác vụ đã hoàn tất có thể được bỏ qua nếu điều kiện
khởi chạy không còn đúng. Tác vụ lỗi, còn chờ hoặc Body đang bị giữ không
đủ để xác nhận. Health cũ tính thời gian từ lúc tiến trình bắt đầu nên
trình cập nhật chờ nguồn phát mới hoặc số thứ tự tăng sau khi khởi động
lại dịch vụ. Nếu chưa xác nhận được, tác vụ giữ trạng thái khôi phục và
không ghi biên nhận đã hoàn tác.

Chỉ nhật ký v1 dùng bản sao tạm cho dữ liệu đã đổi. Tác vụ chuyển các kho
dự phòng sang một bên, đặt bản sao dưới tên cũ rồi đối chiếu hai danh mục.
Nếu gián đoạn, tác vụ sao chép lại từ nguồn đã xác minh.
Kho mới có thể cần thư mục cha bên tên cũ. Tác vụ ghi
định danh thư mục còn thiếu vào nhật ký rồi đặt thư mục cha trước với
quyền 0755 (0700 cho `/var/lib/lampos-setup`). Khi thử lại, tác vụ kiểm
tra định danh và quyền, giữ nguyên quyền của thư mục có sẵn.
Nếu không đọc được cơ sở dữ liệu, thiếu chỗ hoặc nguồn
thay đổi khi thử lại, tác vụ vẫn chặn ghi vào kho bị ảnh hưởng và không dùng bản dự phòng chưa
xác minh. Bài kiểm tra ngoại tuyến vẫn đòi hỏi khớp biên nhận ban đầu.

Khi máy còn dùng target cũ, trình cập nhật mới có thể tự xác nhận và nhận
trình cập nhật mới hơn có chữ ký. Khi hồ sơ cũ thiếu số thứ tự, bản phát
hành có chữ ký phải khớp với trình cập nhật đang chạy và liên kết hiện tại.
Nếu mã trình cập nhật không đổi, bản mới có chữ ký tăng số thứ tự mà
không cần khởi động lại. Nó lưu số thứ tự đã xác nhận trong
`self-confirmed-sequence` cạnh biên nhận tự cập nhật. Biên nhận sản phẩm,
các unit, trình khởi chạy và hồ sơ cài đặt tác nhân vẫn giữ nguyên. Dịch vụ
bỏ qua việc bảo trì khi khởi động và chạy nền, kể cả Harness. Các lệnh
chạy một lần cho sản phẩm cũng phải chờ. Bộ hẹn giờ khôi phục vẫn hoạt
động. Chỉ tác vụ chuyển đổi riêng mới được đổi sản phẩm lần đầu.

Ảnh máy phát triển độc lập có thể dùng trình cập nhật được quản lý và
ghim `lamp-voice` tại `/opt/lampOS/releases/<hash>/`. Bố cục này không có
target sản phẩm, liên kết target cũ hoặc slice cũ. Máy sản phẩm chạy
giọng nói qua liên kết vẫn phải chờ chuyển đổi nếu thiếu target.

Nếu còn biên nhận chưa hoàn tất hoặc dấu chặn chuyển đổi, vòng cập nhật
thông thường dừng trước khi thay trình ghi. Lần đổi tên đầu tiên không
được tính là bản cập nhật rỗng. Các bản sau cần tệp thường `pai.target`
và bí danh cũ chính xác nếu có. Trình cập nhật kiểm tra lại quyền trước khi
ghi cấu hình hoặc chuyển dịch vụ.

Bộ đọc chấp nhận đường dẫn cũ `/opt/lampOS/<part>/…/lamp-*` và đường dẫn
mới `/opt/pai/<part>/…/pai-*`. Trình cập nhật vẫn ở `/opt/lampOS/update`.
Đơn vị kích hoạt và dịch vụ tương ứng phải dùng cùng bố cục. Khi sắp xếp
thứ tự khởi động, hai tên của một dịch vụ chỉ được có một chủ thể. Chu trình
phụ thuộc qua hai tên cũng bị từ chối.

### Quyền ghi khi đổi tên

Tác vụ chuyển đổi chạy riêng và giữ khóa cập nhật. Tệp dịch vụ gốc của
7071 và các dịch vụ khôi phục giữ nguyên nội dung. Sau khi kiểm tra các
thư mục có thật và không đi qua liên kết tượng trưng, tác vụ ghi
`lamp-update.service.d/90-pai-product.conf` cuối cùng trong giao dịch.
Tệp chỉ cấp thêm quyền ghi cho `/opt/pai`, `/var/lib/pai/skills` và
`/var/lib/pai-skills-state`. Dấu `-` cho phép trình cập nhật khởi động để
khôi phục nếu thiếu thư mục. Khi hoàn tác, tác vụ rút tệp này trước tiên.
Ở cả hai chiều, tác vụ nạp lại cấu hình systemd và khởi động lại trình
cập nhật để áp dụng quyền trong không gian gắn kết mới. Nếu khởi động lại
thất bại, các dịch vụ sản phẩm vẫn bị chặn.

### Dựng gói kiểm thử của đoàn tàu trên Mac 3

Khi biến kho `LAMPOS_MAC3` là `on`, tác vụ `arm64` (dựng) của một pull request
`first/train-*` từ chính kho này chạy trên Mac 3, máy dựng riêng của nhóm
(nhãn `self-hosted`, `lampos-mac3`; nhóm máy chạy `lampos-mac3`). Đó là một máy
ảo Ubuntu 22.04 ARM64 có 22 CPU và đúng một máy chạy. Mỗi lần đều dựng mới:
tác vụ xóa `os/target` trước, nên không gì do lần chạy trước dựng, trên bất kỳ
phiên bản nào, lọt vào gói. Dựng mới ở đó mất 7 phút, so với 21 đến 23 phút có
bộ nhớ đệm trên máy của GitHub, và giữ thư mục dựng cũng không nhanh hơn. Chỉ
tác vụ đó chuyển đi. Tác vụ phát hành, các máy chạy kiểm thử và
bước ký vẫn chạy trên máy của GitHub, và các máy kiểm thử vẫn lấy gói từ
artifact của lần chạy. Lần chạy lại, nhánh khác, pull request từ fork hoặc khi
biến chưa bật thì chạy trên máy của GitHub. Tác vụ ghi bộ nhớ đệm đã khôi phục
là `none`, đúng với thực tế, nên lần đẩy lên lamp-voice vẫn có thể dùng lại bản
đã kiểm thử của đoàn tàu. Như với Studio, Mac 3 và máy ảo của nó khi đó là một
phần của điều chữ ký bảo đảm.

## `lampos-update-publish` · `min_updater >= 17`

```text
rename_gate_pass = https://github.com/autonomous-ai/physical-ai/issues/10966#issuecomment-<id>
LAMPOS_RENAME_GATE_PASS = PASS <rename_gate_pass> <promote_sequence> <commit> <sha256(manifest.json)>
```

[Stable promotion](../updates.md#selecting-a-published-build-for-the-stable-feed)

### S1–S7 qua trình cập nhật đã cài

Chỉ chạy trên máy ảo ARM64 systemd mới, cách ly và chỉ chứa dữ liệu giả.
Giữ khóa riêng trên máy ký ngoại tuyến. Trước khi tự nâng cấp, đặt tên máy
và /etc/hostname thành `lamp-f3a7`, cài khóa công khai thử nghiệm tại
`/etc/lampOS/update/key.pub` và hoàn tất thiết lập. Xác nhận trình cập nhật
mới và bộ hẹn giờ khôi phục. Gắn bản thử có `lampos-manifest.json` và
`lampos-rollout.json` đã ký cho đúng một máy vào `/opt/pai-bench/build/`.
Không dùng ảnh máy khách hàng, khóa phát hành hay bản 21525.

Đặt hai tệp Python từ `os/tools` trên đĩa chỉ đọc. Trong check.sh, chạy với
quyền root bên ngoài dịch vụ cập nhật. PIN là SHA-256 của tệp kê khai đã ký,
được kiểm tra độc lập. Mỗi lượt dùng máy mới. Dừng ngay khi gặp lỗi.

```sh
set -eu
printf '%s\n' 'synthetic stores only' > /run/pai-guest-rollback
python3 /media/seed/guest_migration.py "$LEG" --channel-url file:///opt/pai-bench/build/ --release-sha256 "$PIN"
```

Công cụ gọi `migration-check` rồi `migrate` với cùng tham số, kiểm tra biên
nhận của trình cập nhật và chỉ in thông tin bản dựng. Lưu cùng kết quả.
Phải so sánh độc lập trước và sau khi chuyển.

Với mỗi lỗi, máy chủ phải xác minh điểm ngắt, danh tính bản sao và toàn bộ
dữ liệu đã phục hồi trước khi khởi động lại chính máy khách đó để thử lại.
Đặt `guest_retry.py` cạnh `guest_migration.py` trên đĩa mồi. Tạo lại dấu máy
thử và gắn cùng bản dựng đã ký. Chạy
`python3 /media/seed/guest_retry.py "$BASELINE" "$PIN" "$CASE_ID"`.
Dùng 21233 hoặc 21434 và mã gồm chữ thường ASCII, chữ số hoặc dấu gạch nối.
Tách stdout khỏi stderr. Chỉ nhận một biên nhận JSON khớp với `ok` bằng
true khi mã thoát bằng 0. Thiếu biên nhận hoàn tác hoặc trạng thái thay đổi
sẽ chặn lần thử lại. Nếu có nhật ký dữ liệu, phải chờ lần ghi `Reversed`
cuối cùng khi thông tin bản sao riêng tư đã được xóa. Lần ghi `Reversed`
đầu tiên xảy ra trước khi dọn dẹp. Lưu bằng chứng của máy chủ cùng biên nhận.

- S1 so sánh sức khỏe cùng thời điểm sau khi khởi động lại, tác nhân và quyền ghi.
- S2 tạo dữ liệu trước rồi so sánh số lượng, mã băm và liên kết khuôn mặt từng người ở cả hai cây.
- S3 dùng bản sao sau khi chuyển. Trên máy ký ngoại tuyến chạy
  `python3 os/tools/guest_s3.py build S1_DIR "$PIN" GUEST_KEY lamp-f3a7 NEW_DIR LAMP_UPDATE`.
  Gắn NEW_DIR vào `/opt/pai-bench/s3`. Trên bản sao chạy
  `python3 /media/seed/guest_s3.py guest "$PIN" "$SECOND_PIN"` để cập nhật lần hai
  theo cách thông thường. SECOND_PIN là mã băm của tệp kê khai mới đã ký.
- S4 dùng hai bản sao riêng cho đặt lại và quên từng người. Kiểm tra cả hai cây và thử lại.
- S5 tạo liên kết và ứng dụng trước khi chuyển, so sánh kết quả chạy và tệp giữ lại.
- S6 chạy ngoại tuyến `python3 /media/seed/guest_migration.py S6-back --release-sha256 "$PIN"`
  sau khi chuyển. Kiểm tra dữ liệu sau khi khởi động lại. Dùng bản sao riêng
  cho ngắt tiến trình và ghi mới. Nếu bị từ chối thì chưa đạt.
- S7 ghi lại quá trình tự nâng cấp và khởi động lại. Chạy **từng** lượt từ cả
  21233 đã cài hai tác nhân và 21434. Kiểm tra riêng bốn bản cũ hơn.
  Chính trình cập nhật phải từ chối khi thiếu giấy phép, hết hạn, sai bản
  hoặc máy ngoài danh sách. Ghi mã thoát và thông báo. Lỗi công cụ thử
  không đủ làm bằng chứng. Chạy lại sau khi thành công và đối chiếu trạng thái.

Các ví dụ dưới đây chỉ dùng để chẩn đoán bản cũ. Không dùng thay cho
lệnh sản phẩm khi gặp lỗi hoặc làm bằng chứng cho S1–S7.

### Buộc quay lui trong máy ảo ARM64 dùng một lần

Ví dụ Cargo `guest-rollback` chỉ dùng trên máy thử. Trình cập nhật không
cài công cụ này. Khi biên dịch, đặt `GUEST_ENVELOPE_SHA256` bằng mã băm đã
đối chiếu độc lập của gói kê khai cục bộ có chữ ký. Dùng máy ảo systemd
`m3-trusted-test` mới, cách ly, chỉ có dữ liệu giả lập. Bật bộ hẹn giờ
khôi phục, chạy trình cập nhật đã tự nâng cấp, đặt bản phát hành thử và
khóa công khai trong `/opt/pai-bench`. Chỉ trên máy ảo đó, ghi
`synthetic stores only` vào `/run/pai-guest-rollback`. Chạy ví dụ bên ngoài
dịch vụ cập nhật. Công cụ chờ khóa tối đa 110 giây. Thư mục kỹ năng cũ
và thư mục trạng thái phải có sẵn như sau lần chạy kỹ năng đầu tiên.
Chẩn đoán nêu thao tác và đường dẫn dịch vụ hoặc quyền ghi, không ghi
nội dung dữ liệu riêng tư. Công cụ giữ khóa cập nhật, kiểm tra quyền có chữ ký,
chặn khởi động dịch vụ khi đổi tên và sao chép, kiểm tra dữ liệu từng
người cùng quyền ghi trong không gian gắn kết của trình cập nhật, rồi
buộc quay lui trước khi xác nhận. Hủy máy ảo sau mỗi lần thử. Phép thử
này chưa kiểm tra khởi động sản phẩm, xác nhận thành công hay triển khai
cho khách hàng.

### Giữ bản mới và kiểm tra khôi phục trên máy thử

Biên dịch ví dụ riêng `guest-forward` với cùng mã băm và giới hạn máy ảo
như trên. Bắt đầu từ máy ảo 21233 đã thiết lập xong, bật target cũ và có
thư mục trạng thái kỹ năng cũ. Giữ máy ảo cách ly. Sau khi khởi động lại,
gắn lại đĩa bản phát hành có chữ ký và tạo lại dấu hiệu máy thử trong RAM.

* `keep` kiểm tra trình cập nhật đã tự nâng cấp, chuẩn bị chương trình và
  tệp đi kèm theo chữ ký, sao chép dữ liệu riêng khi đã chặn ghi rồi xác
  nhận dịch vụ và quy tắc khởi động mới. Bản ghi riêng giữ danh sách đã
  bật, phiên bản cũ, bằng chứng từng người và mã lần khởi động. Nhân bản
  tại đây để thử độc lập. Lỗi khi chuẩn bị có thể để máy ảo bị chặn ghi.
* Sau khi khởi động lại, `verify` kiểm tra mã lần khởi động, bản đã cài,
  chương trình, quyền ghi, bản gốc và bản sao, danh tính dịch vụ và tình
  trạng trực tiếp. Thiếu phần cứng hoặc mô hình có thể làm phép thử thất
  bại. Chỉ xác nhận bản mới chưa chứng minh dịch vụ hoạt động.
* Trên bản sao máy ảo chưa thay đổi sau khi xác nhận, `restore` chặn cả
  hai nhóm tên, kiểm tra dữ liệu gốc, bản sao và tài khoản rồi khôi phục
  dịch vụ, danh tính, quy tắc khởi động và bản ghi phiên bản cũ. Dữ liệu
  thay đổi sẽ chặn khôi phục. Khởi động lại để thử bản cũ. Trình cập nhật
  vẫn ở mức của nó (20). Không cho phép tự hạ cấp hay đặt lại máy. Chương trình
  và cấu hình không hoạt động có thể còn trên đĩa máy thử.

Khi bắt đầu từ bản cũ hơn, lưu bằng chứng bản có chữ ký, mức trình cập nhật,
lần tự nâng cấp và lần từ chối chuyển sản phẩm trước khi chạy các lệnh trên.
Số phiên bản giả lập không xác định được bản cũ nhất đang dùng.

Hai máy thử dùng ảnh nhà máy 17946 và bản nhóm 20631 kiểm tra commit phát
hành, chương trình khôi phục mức 14 và mã băm của 60 và 61 tệp unit tương
ứng theo thẻ `lampos-lamp-voice-<sequence>`. Cả hai ra đời trước hồ sơ
rô-bốt. Chỉ dùng hồ sơ đèn nhúng nếu cả hai tệp đều vắng mặt ở cả hai vị
trí. Hồ sơ thiếu một tệp sẽ chặn phép thử. Riêng bản 17946 thêm dịch vụ
Phonon và liên kết kích hoạt ở vị trí còn trống, rồi thu hồi khi khôi phục.

Chạy `guest-forward preflight` trên máy thử 17946 hoặc 20631 trước khi
tự nâng cấp. Sau khi xác nhận, cả hai chương trình cập nhật hiện tại và
khôi phục phải khớp bản ứng viên có chữ ký. Khi khởi động lại, báo riêng
thay đổi byte của SQLite đang dùng vì lúc mở bộ nhớ có thể ghi lại chỉ
mục tìm kiếm và cài đặt chung. Vẫn kiểm tra sự hiện diện và tính toàn vẹn
của cơ sở dữ liệu, dữ liệu từng người, các tầng, liên kết khuôn mặt và
tình trạng thực của sản phẩm. Bản sao lưu, bước sao chép, xác nhận và
khôi phục vẫn phải khớp từng byte.

Với 8474 (mức 8, 40 tệp unit tĩnh) và 9980 (mức 10, 41 tệp), cũng chạy
`preflight` trước khi tự nâng cấp. Máy thử xác định unit thiếu từ danh sách
đã chốt, chỉ thêm liên kết kích hoạt cho unit mới mà trình cài đặt bật,
từ chối xung đột và giữ trạng thái bật trước đó. Slice cha vẫn là tệp
thật. Ghi riêng kết quả tự nâng cấp và kết quả chuyển bản sản phẩm.

Với máy thử chưa có hồ sơ, chỉ tạo cặp tệp rô-bốt mặc định và dấu bộ phận
sau khi xác nhận bản sao dữ liệu riêng khớp từng byte, trước khi cho dịch
vụ chạy. Nếu ghi hồ sơ thất bại, dịch vụ vẫn bị chặn. Bỏ bản máy thử đó.
Kết quả khôi phục 21233 không áp dụng cho các bản cũ này.

Khi chạy trên máy thử mới, ghi các tệp `exit-note.conf` của sản phẩm vào
nhật ký cùng với unit. systemd cũng đọc cấu hình từ bí danh. Chỉ thu hồi
tệp cũ có mã băm đã chốt và cài tệp mới dưới tên unit chính. Khi quay lại
thì trả tệp gốc về chỗ cũ. Giữ nguyên tệp của trình cập nhật và khôi phục.

### So sánh hai lần khởi động máy thử

Dùng hai bản sao ARM64 cô lập từ cùng một ảnh, một bản chạy 21233 trước
khi chuyển và một bản khởi động lại sau khi chuyển sang 21436 có chữ ký.
Ở cùng thời điểm sau khởi động (60 và 90 giây), chạy
`guest-forward capture > baseline.json` trên 21233 và
`guest-forward compare < baseline.json` trên máy còn lại. Chỉ chuyển bản
ghi tương ứng. Vẫn cần dấu máy thử, mã băm bản ký và dữ liệu giả như trên.
Bản ghi không chứa thông báo trạng thái, giá trị môi trường hay khóa.

Mỗi dòng ghi tên và trạng thái unit cũ, tên và trạng thái unit mới rồi
kết quả. Các trường lần lượt là trạng thái nạp, hoạt động, trạng thái con,
kết quả, điều kiện và mã thoát. Với mẫu unit chỉ kiểm tra tệp. So sánh 61
unit đổi tên và bốn unit cập nhật giữ nguyên. Có thể chấp nhận cùng lỗi
cài đặt có sẵn nếu tệp khớp từng bản và systemd không yêu cầu nạp lại.
Thiếu unit, lỗi mới, tăng số lần khởi động lại hoặc mất chẩn đoán đều
không đạt. Vẫn kiểm tra bản sao lưu và dữ liệu từng người. Dùng `verify`
để kiểm tra sức khỏe tuyệt đối. Máy thử không thay thế kiểm tra trên đèn.

Máy thử 21233 phải có bốn mô hình khuôn mặt của Eyes. Khi chạy `keep`,
sao chép riêng các mô hình này cùng những mô hình mắt khác có trong danh
mục nếu đã cài. Đối chiếu kích thước và SHA-256 với danh mục tích hợp
và từ chối nếu bản ký ghi thông tin khác. Nguồn phải là tệp thường hoặc
liên kết chính xác tới kho mô hình. Giữ nguyên bản gốc. Dùng bản sao máy
thử mới cho lần diễn tập này.

Đối với dịch vụ Records chạy mỗi giờ, cả khi đã kết thúc thành công và
khi đang chờ lần kích hoạt đầu tiên đều được coi là bình thường. Trường
hợp chờ yêu cầu tệp cấu hình khớp từng byte, bộ hẹn giờ đã nạp và đang
chờ, chưa khởi động lại, cả thời điểm xét điều kiện và thời điểm chạy
đều bằng không. Điều kiện đã được xét mà không đạt vẫn chặn phép so sánh.

### Kiểm tra khi di chuyển dữ liệu (#10966)

Trong kho Engine và Hermes, một tệp thường có thể có nhiều liên kết cứng.
Trình kiểm tra đếm mọi tên trong cùng một kho và đối chiếu với số liên kết
của inode. Dấu xác minh ghi nhận những tên dùng chung một tệp. Nếu có liên
kết cứng bên ngoài kho, quá trình di chuyển dừng lại.

**Quy tắc của chủ sản phẩm (#9961): việc chuyển đổi là hệ điều hành mới
cộng dữ liệu của người dùng, không gì khác.** Chỉ khi dữ liệu của người dùng
không sao chép đúng mới được dừng việc di chuyển. `migration/scope.rs` là
nơi duy nhất xác định kho nào thuộc loại nào. Các kho riêng của hệ điều hành
cũ (locks, peek, cloud, services, bridge, apps staging, các thế hệ Hermes và
OpenClaw, cổng Hermes, selftest, khóa kho và khóa quyết định, tệp backend
và các drop-in của nhà máy) vẫn được di chuyển cùng
phần còn lại nhưng không bao giờ bị niêm phong, xác minh hay từ chối:
`copy::seal_of` cho mỗi kho một dấu cố định, giống nhau ở cả hai chiều. Mọi
kho khác chứa dữ liệu của người dùng và giữ nguyên các bước kiểm tra. Khi
không chắc, kho được tính là dữ liệu.

Mọi tệp `*.conf` trong thư mục drop-in của unit cũ (`lamp-*` hay `lampos*`,
`.d`) mà không bản dựng nào phát hành, như của bộ phần cứng, được cất theo mã
băm khi chuyển đổi giống tệp đã ghim, kèm một dòng bỏ qua. Unit cũ trở thành
bí danh của unit mới, nên drop-in để lại sẽ nạp vào sản phẩm mới. Khi quay về,
tệp được trả lại như cũ. Cặp hồ sơ robot cũ mà hệ điều hành mới không dùng được
(thiếu một tệp, là liên kết, không đọc được, hoặc không phải của đèn với đủ các
phần) được để nguyên tại chỗ, ngoài việc di chuyển, kèm một dòng bỏ qua, và
cặp của bản dựng được dùng.

Đường quay về giữ nguyên hệ điều hành cũ trên đĩa và không kiểm tra nó. Khi
quay về, unit, unit được sinh ra, cài đặt, tệp SDK hay trình trợ giúp tác nhân
đã khôi phục mà khác với bản đã ghi lại khi di chuyển chỉ tạo một dòng,
`lamp-update: skipped old-OS restored …: differs from the capture; the way
back is not checked`, không bao giờ là từ chối hay giữ lại lần quay về. Các kho
của người dùng giữ nguyên bước kiểm tra khi quay về (cây thư mục, người dùng và
định dạng bên dưới).

Trong mọi kho, chỉ tệp và thư mục là dữ liệu. Socket (các engine như Hermes
và tiến trình nền của Harness CLI để lại trong thư mục nhà, kể cả sau khi
dừng), pipe và thiết bị được bỏ khỏi niêm phong, kích thước và bản sao; khi
di chuyển thì chúng đi theo nguyên vẹn. Liên kết không bao giờ được đi theo:
ở kho có viết lại liên kết (Engine, Hermes, ứng dụng), liên kết được kiểm tra
như dưới đây; ở kho khác, liên kết được bỏ khỏi niêm phong và bản sao. Một
tệp có liên kết cứng trong kho không nhóm liên kết, hoặc một kho mà bản thân
là tệp có liên kết cứng, được niêm phong và sao chép như một tệp. Những gì bị
bỏ ra được đếm trong một dòng nhật ký, `lamp-update: skipped old-OS entries:
…`, không kèm đường dẫn.

**Di chuyển bằng đổi tên không duyệt kho nào (#9961).** Đổi tên tại chỗ không
thể thay đổi byte của tệp, nên lần di chuyển v2 không niêm phong cũng không đo
kích thước kho nào, ở cả chiều đi lẫn chiều về: `Plan::layout` liệt kê các kho
đang có và đếm số người cùng lời nhắc, còn `inventory::preflight_layout` kiểm
tra tên và vị trí của các kho, cả hai đều không mở nội dung kho. Thay đổi sau
khi lập kế hoạch đi theo kho của nó. Niêm phong chỉ còn ở nơi nó bảo vệ một
thứ gì đó: hồ sơ của robot (`etc/lampOS/robot.toml`), mà lần quay về có giữ
dùng để so sánh, và các bản sao của tác vụ v1. `migrate --check` vẫn đọc mọi
kho, nên lần kiểm tra cho biết điều gì một bản sao sẽ từ chối.

Khi đã khóa các tiến trình ghi, ngay trước khi niêm phong các kho ở cả hai
chiều, quá trình di chuyển dọn hai thứ còn sót mà chính tiến trình ghi ra
chúng lẽ ra sẽ xóa (`migration/scratch.rs`):
- Thư mục `make-*` của một lần tạo skill, trong thư mục làm việc của kho
  tasks (`harnesses/lamp-tasks/lamp`, hoặc `harnesses/pai-tasks/lamp` khi
  quay lại). Thư mục nhà của nó có liên kết vào kho Hermes, nên niêm phong
  từ chối. lamp-tasks chỉ dọn các thư mục này khi khởi động lại, mà rào chắn
  có thể dừng nó giữa chừng. Chỉ xóa thư mục thật, không bao giờ xóa liên
  kết, và chỉ khi mọi thư mục từ kho trở xuống đều là thư mục thật.
- `body/lamp.env.new` khi nó là tên thứ hai của `lamp.env`. Lần đứng đầu
  tiên liên kết `lamp.env.new` vào `lamp.env` rồi xóa nó, nên mất điện giữa
  hai bước để lại một liên kết cứng mà niêm phong từ chối, và lần đứng đầu
  tiên không bao giờ chạy lại. Mọi `lamp.env.new` khác, hoặc khi có tên thứ
  ba, đều được giữ nguyên.

`migrate --check` không ghi gì, nên vẫn liệt kê hai thứ còn sót này.

Khi đã khóa các tiến trình ghi, kế hoạch ghi nhận các liên kết tuyệt đối
nằm trong thư mục Hermes cũ và trỏ vào đó, cùng với mỗi thư mục engine cũ
có liên kết như vậy (trường `engine_links` của nhật ký, chỉ ghi khi có).
Liên kết tuyệt đối trỏ tới nơi khác thuộc hệ điều hành cũ: nó được bỏ khỏi
kế hoạch và niêm phong, đi theo kho của nó mà không đổi, không bao giờ bị từ
chối (quy tắc của chủ sản phẩm). Liên kết thoát ra ngoài kho vẫn chặn việc
di chuyển. Đổi chúng thành
liên kết tương đối trước khi di chuyển thư mục. Khi chuyển thư mục về, chỉ khôi phục đường
dẫn gốc cho liên kết còn tồn tại và chưa thay đổi. Sau khi chuyển đổi,
chương trình của engine có thể ghi liên kết mới bằng thư mục đã đổi tên
(`/var/lib/pai-tasks/…`). Khi chuyển về, nhật ký ghi chúng vào `back_links`,
đổi chúng thành liên kết tương đối ở thư mục đã đổi tên trước khi chuyển thư
mục về, và giữ chúng ở dạng tương đối, vì thư mục đã đổi tên không còn sau
khi chuyển về. Mỗi tên chỉ được trỏ vào thư mục của chính nó: kho gốc không
trỏ vào đường dẫn đã đổi tên, và kho đã đổi tên không trỏ vào kho gốc. Khi thử lại, kiểm tra
liên kết tạm trước khi dùng. Đối chiếu cây thư mục và dữ liệu từng người
với bản kiểm kê hiện tại lập khi đang khóa. Trước khi cho chương trình cũ
đọc, kiểm tra ở chế độ chỉ đọc định dạng bộ nhớ, danh sách khuôn mặt và
dữ liệu lịch và tác vụ trực tiếp từ các byte đã lưu. Kiểm tra các trường
bắt buộc, mã định danh, bộ đếm, thông tin ghi tác vụ và phiên bản lược đồ.
Từ chối trường trạng thái đã biết bị lặp, cho phép các mục và biên nhận
thử lại chưa biết. Dịch vụ kiểm tra ý nghĩa từng mục. Bước này không khởi
động dịch vụ hay sửa dữ liệu.

Chạy `python3 os/tools/return-readers/check.py` từ gốc kho mã khi đã có
hai bản mã 21233 và 21434 cùng các phụ thuộc Cargo trong bộ nhớ đệm.
Bài kiểm tra biên dịch trình đọc của từng bản trong thư mục làm việc tạm,
thử cùng các mẫu hợp lệ và lỗi dùng trong kiểm thử bước kiểm tra dữ liệu,
rồi tạo hai người giả lập, di chuyển dữ liệu, quên một người và thêm một ký
ức cho người còn lại. Chương trình hiện tại cũng tạo lời nhắc và chuẩn bị
một tác vụ nhưng không chạy tác vụ. Sau khi chuyển về, bài kiểm tra đối
chiếu mã băm của từng tệp và mở từng kho hai lần bằng mã đã phát hành.
Bài này đổi tên thư mục cục bộ. Bài kiểm tra trên máy ảo cùng kiến trúc
kiểm tra nhật ký cập nhật và việc khởi động các dịch vụ.

## Tệp của các part phần cứng khi công tắc tắt (#12862, R16b)

Mọi bản dựng mang tệp riêng của từng part (`manifest --parts-image
robots/lamp`, `deploy/image/parts.json`) và không mang gì khác của ảnh hệ
thống, nên yêu cầu `min_updater` 20. Với bản dựng như vậy, đèn đọc part của
mình cả khi công tắc ảnh hệ thống (`image::SWITCH`) tắt (`parts_of`), và lượt cập nhật chỉ nhờ
`lamp-update-apply` ghi tệp nhật ký và tệp của part đèn có (`image_journal`
cùng `parts` trong `request.json`, `image` tắt). Cả hai bên chọn cùng một tập
theo một luật, `image::carried_alone`: đường dẫn là tệp nhật ký, hoặc là tệp
của một part mà đèn có. Tệp của part thay tệp của cấu hình ở cùng đường dẫn
(`image::for_parts`) và chỉ được ghi khi tệp trên đèn là một bản mà part hay
cấu hình đó đã phát hành. Đèn v1, hay đèn không có part nào, không ghi tệp
nào trong số đó, không ghi nhận part nào và không báo gì về chúng. Đèn bật
công tắc ảnh hệ thống vẫn ghi như trước.

## Nhật ký hệ thống (#7254)

Quy trình phát hành không dùng `--image` hay `--journal-image`; nó chỉ
truyền `--parts-image` (xem bên dưới). Sau khi
chuyển đổi, đèn vẫn cần `lamp-journal-setup.timer` để xoá nhật ký hết hạn
trong `/var/lib/lamp-journal`. Nếu chỉ đổi bộ hẹn giờ, nhật ký cũ sẽ còn lại.

Khi tạo bản kê ngoại tuyến, `--journal-image robots/lamp` chỉ đưa sáu tệp nhật ký
trong `JOURNAL_FILES` (gồm cả bộ hẹn giờ xoá nhật ký đã giữ sau 72 giờ)
vào bản kê cho từng cấu hình phần cứng. Tùy chọn
`--image` dùng riêng cho toàn bộ ảnh hệ thống. Khi cập nhật, máy giữ lại
các chỉnh sửa cục bộ. journald đọc `ForwardToSyslog=no` ở lần khởi động
kế tiếp. Giới hạn 20 MiB không đảm bảo thời gian lưu cố định.

## Tệp riêng của ảnh hệ thống (công tắc `image::SWITCH`, mặc định tắt)

Ảnh hệ thống tự đặt một số tệp mà `install` không bao giờ đặt
(`robots/lamp/rootfs/`, và `robots/lamp/overrides/<variant>/rootfs/` đè lên).
Một bản dựng có thể mang chúng (`image.rs`): danh sách `image` trong bản kê đã
ký, mỗi mục gồm `variant`, `path`, `text`, `sha256` và `shipped`.

- **Tệp nào.** Chỉ các đường dẫn trong `manifest::IMAGE_FILES`, được kiểm
  khi đọc bản kê và kiểm lại trong lamp-update-apply trước lần ghi đầu tiên.
  Bản dựng nêu đường dẫn khác, hoặc một đường dẫn vừa là thiết lập vừa là tệp
  ảnh, thì không ghi gì. Không bao giờ đụng tới drop-in do đèn hay người dùng
  tự tạo.
- **Cấu hình phần cứng (variant).** `lamp-update manifest --image robots/lamp`
  gộp từng cấu hình như `apply-overrides.py`: tệp riêng của cấu hình nếu có,
  không thì tệp chuẩn. Trên đèn, cấu hình là nội dung
  `/etc/autonomous/hardware-profile` (không có, rỗng hoặc `standard` là đèn
  chuẩn). `min_updater` khi đó ít nhất là 4 (`manifest::IMAGE_UPDATER`).
- **Đã phát hành.** Bản trước của bản dựng còn gồm mọi SHA-256 mà ảnh từng
  phát hành tại đường dẫn đó cho cấu hình đó (`deploy/image/shipped.json`).
  Tệp của đèn không khớp mã nào trong đó, và không phải tệp một bản cập nhật
  đã ghi, là tệp riêng của đèn: được giữ lại và có ghi nhật ký.
- **Phần cứng bổ sung (part, #12862).** Ngoài cấu hình, đèn
  có thể có `hat-v2` và `body-v2` (`image::PARTS`), mỗi cái nằm trong
  `robots/lamp/overrides/<part>/rootfs` và không bao giờ là một cấu hình.
  SHA-256 của chúng nằm trong `deploy/image/parts.json`, tách khỏi
  `shipped.json`, có cả các bản do bộ kit nhà máy ghi. `image::for_parts` đặt
  tệp của từng part đè lên tệp của cấu hình, theo thứ tự `PARTS`; tại đường
  dẫn đó, danh sách SHA-256 đã phát hành là hợp của cả hai. Hiện `hat-v2` mang
  `lamp-amp-auto.service.d/zz-hatv2.conf` (đường dẫn gpiod thay thế của kit
  và các card mà bộ khuếch đại theo, `Lite,lamp_dac`). `lamp-update manifest
  --image` thêm tệp riêng của từng part sau tệp của các cấu hình, và bản dựng
  mang chúng yêu cầu `min_updater` ít nhất 20 (`manifest::PARTS_UPDATER`).
  `--parts-image robots/lamp` chỉ mang tệp riêng của từng part, không mang gì
  khác của ảnh hệ thống, và quy trình phát hành truyền nó cho mọi bản dựng
  (#12862, R16b), nên đèn ở cấp 19 leo lên trình cập nhật của bản dựng trước.
- **Đèn có part nào.** Chỉ đọc khi bản dựng mang tệp của một part, dù công tắc
  bật hay tắt, bằng chính bộ đọc tạo ra `hardware` (`hardware::Reader::parts`):
  `hat-v2` khi bo mạch đọc ra v2, hoặc bo mạch không chắc và dòng `HAT=` cuối
  của `factory.env` là `v2`; `body-v2` khi cánh tay là v2 (`ARM=`, không thì
  giới hạn dưới của servo gật đầu trong mục 5 của `SERVO_CAL=`). Bo mạch đọc
  ra v1, hay bất cứ gì không rõ hoặc không đọc được, là không có part. Part
  được ghi vào `parts` của `state.json`, và đã ghi thì giữ luôn, để một lần
  đọc không chắc hay không đọc được về sau không lấy mất tệp của nó, trừ một
  trường hợp: `hat-v2` đã ghi bị bỏ khi bo mạch đọc ra v1
  (`hardware::Reader::ruled_out`), vì đèn có lần đọc đầu không chắc với
  `HAT=v2` lúc đó đã được biết là v1. Bo mạch vẫn không chắc hay không có
  chip thì không bỏ gì, và `body-v2` không bao giờ bị bỏ. Lượt cập nhật chuyển chúng
  cho lamp-update-apply trong trường `parts` của yêu cầu, cạnh `image`. Không
  có part thì `parts` vắng mặt trong yêu cầu lẫn trạng thái, và tệp được ghi
  giống hệt từng byte như trước (`image::for_variant`). lamp-update-apply cũ
  hơn trường này bỏ qua nó và chỉ ghi tệp của cấu hình.
- **Ghi.** lamp-update-apply ghi cùng với thiết lập, theo cùng quy tắc ba
  chiều, khi yêu cầu có `image`. Mỗi unit (không phải drop-in) được kiểm bằng
  `systemd-analyze verify` trước; unit systemd không nạp được thì không ghi gì.
  Sau khi ghi: `systemctl daemon-reload` cho unit hay drop-in, `udevadm control
  --reload` cho rule, `pai-cmedia-speaker.service` được khởi động một lần khi
  thay đổi, và `systemctl try-restart lamp-amp-auto.service` sau khi ghi drop-in
  khuếch đại của `hat-v2` (đèn không có unit của kit thì để nguyên, lỗi chỉ
  được ghi nhật ký). Hoàn tác trả lại từng tệp nguyên từng byte.
- **journald không bao giờ bị khởi động lại** hay nhận tín hiệu từ bản cập
  nhật; drop-in của nó được đọc ở lần khởi động kế tiếp. Mọi lệnh đều qua
  `image::guard`, vốn từ chối lệnh nào nêu tên journald.
- **Giọng nói, lúc yên lặng.** `/etc/asound.conf` thay đổi thì khởi động lại
  giọng nói (`image::restarts`), chỉ sau cổng yên lặng của lượt chuyển đổi.

## Phần cứng của đèn (`hardware`)

`update/status` còn mang `hardware`; `system.info` và báo cáo sức khỏe chuyển
tiếp nguyên giá trị này:

```json
"hardware": {"hat": "v1", "body": "unknown", "hat_from": "board", "sound_cards": ["c-media", "usb-mic"]}
```

`hat` và `body` là `v1`, `v2` hoặc `unknown`; `hat_from` là `board`, `factory`
hoặc `none`. Trường này để báo, và cũng chính những lần đọc đó chọn phần
cứng bổ sung của đèn (#12862, `hardware::Reader::parts`, xem mục tệp riêng
của ảnh hệ thống ở trên). Ngoài ra không quyết định cập nhật, giữ lại hay
giọng nói nào đọc nó, và các trường con là riêng tư trong thông điệp nên
không crate nào đọc được. Cơ chế giữ HAT v2 vẫn tự hỏi bo mạch như trước.

- **HAT.** Theo câu trả lời của bo mạch (chân mà cơ chế giữ đọc, chỉ đọc đầu
  vào). Nếu bo mạch không trả lời rõ hoặc không có chip GPIO, lấy dòng `HAT=`
  cuối cùng trong `/var/lib/lamp-test/factory.env`. Không nguồn nào trả lời
  thì là `unknown`, không bao giờ đoán v1.
- **Thân đèn.** Xác định theo cánh tay, chỉ từ `factory.env`: từ đầu tiên của
  dòng `ARM=` cuối cùng, `v1` hoặc `v2`. Nếu không, xét dải quay của servo gật
  đầu trong dòng `SERVO_CAL=` cuối cùng (`5:offset/thấp-cao`), theo ngưỡng của
  bộ kiểm tra nhà máy: `v2` khi đầu thấp từ 600 đến 999 và đầu cao dưới 2650,
  `v1` khi đầu thấp trên 1100 và đầu cao từ 2651 đến 3299. Còn lại là
  `unknown`.
- **Card âm thanh.** Mọi card dưới đây mà ALSA liệt kê trong `/proc/asound`,
  theo đúng thứ tự này, không suy ra từ HAT: `c-media` (`device_cmedia`),
  `respeaker-lite` (`Lite`), `basic-dac` (`lamp_dac`), `usb-mic`
  (`device_micro2`). Card được nhận ra theo mã ALSA đó, hoặc theo mã USB
  (`/proc/asound/card<N>/usbid`): `0d8c:0014`, `2886:0019`, `001f:0b23` và
  `4c4a:4155` theo cùng thứ tự, và chỉ nêu một lần. `[]` là đọc được danh sách
  nhưng không có card nào trong số đó; không có trường `sound_cards` là không
  đọc được danh sách. Card khác không được nêu tên. Danh sách được đọc mỗi lần
  tạo trạng thái, vì card USB có thể xuất hiện muộn hoặc rớt ra, nên thay đổi
  đi cùng trạng thái kế tiếp và không làm gửi thêm.

lamp-update hỏi bo mạch một lần mỗi khi khởi động; chỉ khi chưa rõ mới hỏi lại
lúc bắt đầu một đợt cập nhật. Tệp ghi của nhà máy được đọc cùng những lúc đó,
không đọc lại mỗi lần phát trạng thái. Tệp phải là tệp thường, tối đa 64 KiB,
không đi qua liên kết, và chỉ các giá trị cố định trên được gửi ra. Bản
lamp-update chưa gửi `hardware` thì cả hai câu trả lời đều không có trường này.
