"""Câu nói mỗi ngày: tục ngữ Việt Nam và các câu kinh điển (bản dịch tự viết).
Thêm/bớt thoải mái: mỗi dòng là (câu, nguồn)."""
from __future__ import annotations

import random
from datetime import date

QUOTES = [
    ("Có công mài sắt, có ngày nên kim.", "Tục ngữ"),
    ("Đi một ngày đàng, học một sàng khôn.", "Tục ngữ"),
    ("Một cây làm chẳng nên non, ba cây chụm lại nên hòn núi cao.", "Ca dao"),
    ("Thất bại là mẹ thành công.", "Tục ngữ"),
    ("Kiến tha lâu cũng đầy tổ.", "Tục ngữ"),
    ("Uống nước nhớ nguồn.", "Tục ngữ"),
    ("Lửa thử vàng, gian nan thử sức.", "Tục ngữ"),
    ("Muốn biết phải hỏi, muốn giỏi phải học.", "Tục ngữ"),
    ("Học thầy không tày học bạn.", "Tục ngữ"),
    ("Tốt gỗ hơn tốt nước sơn.", "Tục ngữ"),
    ("Ăn quả nhớ kẻ trồng cây.", "Tục ngữ"),
    ("Chớ thấy sóng cả mà ngã tay chèo.", "Tục ngữ"),
    ("Không thầy đố mày làm nên.", "Tục ngữ"),
    ("Nước chảy đá mòn.", "Tục ngữ"),
    ("Cẩn tắc vô áy náy.", "Tục ngữ"),
    ("Mất lòng trước, được lòng sau.", "Tục ngữ"),
    ("Một miếng khi đói bằng một gói khi no.", "Tục ngữ"),
    ("Lời nói chẳng mất tiền mua, lựa lời mà nói cho vừa lòng nhau.", "Ca dao"),
    ("Ai ơi bưng bát cơm đầy, dẻo thơm một hạt, đắng cay muôn phần.", "Ca dao"),
    ("Gần mực thì đen, gần đèn thì sáng.", "Tục ngữ"),
    ("Biết thì thưa thốt, không biết thì dựa cột mà nghe.", "Tục ngữ"),
    ("Năng nhặt chặt bị.", "Tục ngữ"),
    ("Việc hôm nay chớ để ngày mai.", "Tục ngữ"),
    ("Đường đi khó không khó vì ngăn sông cách núi, mà khó vì lòng người ngại núi e sông.", "Nguyễn Bá Học"),
    ("Hành trình ngàn dặm bắt đầu từ một bước chân.", "Lão Tử"),
    ("Biết người là trí, biết mình là sáng.", "Lão Tử"),
    ("Người thắng người khác là có sức, tự thắng mình mới là mạnh.", "Lão Tử"),
    ("Việc lớn trong thiên hạ ắt bắt đầu từ việc nhỏ.", "Lão Tử"),
    ("Học mà không nghĩ thì uổng công, nghĩ mà không học thì nguy.", "Khổng Tử"),
    ("Điều mình không muốn, chớ làm cho người.", "Khổng Tử"),
    ("Ba người cùng đi, ắt có một người là thầy ta.", "Khổng Tử"),
    ("Biết thì nói là biết, không biết thì nói là không biết – thế mới thật là biết.", "Khổng Tử"),
    ("Biết người biết ta, trăm trận không nguy.", "Tôn Tử"),
    ("Chúng ta khổ trong tưởng tượng nhiều hơn ngoài đời thực.", "Seneca"),
    ("Không phải vì việc khó mà ta không dám, chính vì ta không dám mà việc trở nên khó.", "Seneca"),
    ("Đừng phí thời gian bàn xem người tốt là thế nào. Hãy là người tốt.", "Marcus Aurelius"),
    ("Thứ cản đường hành động lại trở thành con đường.", "Marcus Aurelius"),
    ("Bạn có quyền với tâm trí mình, không phải với sự việc bên ngoài. Hiểu điều đó, bạn sẽ tìm thấy sức mạnh.", "Marcus Aurelius"),
    ("Không phải sự việc làm ta bất an, mà là cách ta nhìn sự việc.", "Epictetus"),
    ("Chúng ta là những gì ta lặp đi lặp lại. Xuất sắc không phải một hành động mà là một thói quen.", "Theo Aristotle"),
    ("Không ai tắm hai lần trên cùng một dòng sông.", "Heraclitus"),
    ("Khởi đầu là phần quan trọng nhất của công việc.", "Plato"),
    ("Cuộc sống không được xem xét là cuộc sống không đáng sống.", "Socrates"),
    ("Mỗi ngày làm tốt một việc nhỏ, cộng lại thành việc lớn.", "Châm ngôn"),
    ("Chi tiết nhỏ làm nên trải nghiệm lớn.", "Châm ngôn nghề dịch vụ"),
    ("Đội ngũ vui thì khách mới vui.", "Châm ngôn nghề dịch vụ"),
]


def quote_of_the_day(d: date) -> tuple[str, str]:
    """Cùng một ngày luôn ra cùng một câu; sang ngày mới đổi câu ngẫu nhiên."""
    return random.Random(d.isoformat()).choice(QUOTES)
