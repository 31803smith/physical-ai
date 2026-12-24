# Tư thế nghỉ của tay đèn

Khi gập tay, khớp vai hoặc khuỷu có thể chạm điểm tựa trước khi đạt
vị trí đã đo. Nếu tải trên 100, sai lệch lớn hơn 6 đơn vị và khớp
dịch chuyển không quá 6 đơn vị trong 1,5 giây, bộ điều khiển lấy vị trí
hiện tại làm mục tiêu và giữ trong 2 giây.

Nếu khớp đang hướng đến vị trí gập đã đo và dừng cao hơn vị trí đó
từ 7 đến 50 đơn vị, bộ điều khiển giữ mục tiêu mới trong lần nghỉ này.
Điều kiện là các số đo ổn định, khớp không bị nhấc khỏi vị trí nghỉ và
đây không phải lần kẹt lặp lại ở cùng vị trí. Quy tắc này áp dụng cả
khi khớp kẹt ngay trước lúc tay gập xong (#8659).

Điểm tựa được giữ có thể chỉ là một bàn tay hoặc vật đã được lấy đi, nên
sau 3 phút, rồi cứ 5 phút một lần, bộ điều khiển thử gập lại: mục tiêu hạ
10 đơn vị mỗi giây và không bao giờ thấp hơn khớp quá 12 đơn vị. Nếu khớp
đi theo, tay hạ xuống vị trí gập; nếu khớp đứng yên nửa giây, điểm tựa
được giữ nguyên.

Khi có người nhấc tay đèn, khớp vẫn trở về mục tiêu nghỉ trước đó sau
2 giây và tiếp tục nhường nếu còn lực cản. Tư thế đã lưu không thay đổi.

## Tư thế đứng thấp (lamp body v2)

Một đèn có cánh tay v2 (giới hạn lưu trong servo pitch đầu chứa được tư thế đứng thấp) nhưng để ở tư thế đứng v1 nhận tư thế đứng
thấp qua một bản cập nhật, khi không còn lần quay lại 21233 nào có thể chạy
([updates_vi.md](updates_vi.md), "Tư thế đứng thấp của lamp body v2 cho đèn mà
nhà máy để ở tư thế đứng v1 (#12860)").

Tay của lamp body v2 gập xuống một điểm tựa, và hạ thấp hơn sẽ làm gãy tay
(Lead, 24/12/2026, theo lời Leo; hardware lead đã xác nhận trên #12860). Với
`--body v2`, không mục tiêu vai hay khuỷu nào được ghi thấp hơn số đếm lúc gập
của khớp đó, hai số của `--folded-arm`, tức số đo của chính đèn; không có con
số cố định nào khác. Hạ xuống điểm tựa là số đếm giảm xuống dưới vị trí gập:
trên lamp-bde1 vị trí gập là 1956,2051, khuỷu ở tư thế đứng v1 là 2587 và ở tư
thế đứng thấp v2 là 2052. Hướng này được viết ở đúng một chỗ,
`on_arm_support` trong `crates/body/src/body.rs`.

Chốt chặn nằm ở lần sync write duy nhất gửi mục tiêu của cả năm khớp
(`Bus::write_goals`) và kẹp mục tiêu trước mọi kiểm tra có thể dừng lượt chạy;
số đọc không bao giờ bị kẹp hay từ chối, vì tay đang nghỉ đọc lệch vài đơn vị.
Nên khi đứng, khi chùng tay lúc nghỉ, khi gập, khi phục hồi lúc bật nguồn, khi
nhìn theo lease và với mọi cử chỉ (kể cả cử chỉ cắt từ bản ghi V1, cái gật đầu
đòi khuỷu thấp hơn vị trí gập 119 đơn vị), mục tiêu thấp hơn vị trí gập được
ghi bằng vị trí gập, và journal ghi lại mỗi lần việc đó bắt đầu. Quy tắc riêng
của tư thế đứng thấp (cử chỉ và động tác nghiêng giữ ở vị trí gập khi tư thế
đứng có pitch dưới 1670) giữ nguyên; chốt chặn này phủ mọi đường còn lại. Một
move (của skill, của file `--moves` hay của máy tính) có khung hình nào, đặt
lên tư thế đèn đang đứng, đưa vai hoặc khuỷu xuống dưới vị trí gập thì bị bỏ cả
move trước khi chạy, với lý do `dropped: it would lower the arm past its
support`, giống một move vượt quá tầm với của đèn. Mục tiêu ghi riêng một khớp,
giữ khớp tại chỗ vừa đọc khi nắm lại khớp, không phải chuyển động nên được ghi
như trước. Không ghi giới hạn nào vào servo. Không có `--body v2` thì không có
gì thay đổi.

[Xem thêm tài liệu thân đèn bằng tiếng Anh](../body.md).
