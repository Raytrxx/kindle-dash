"""Bố cục cyberpunk chữ lớn (chỉ khổ ngang) để đọc từ xa khi Kindle đặt trên bàn.

Giữ nguyên ngôn ngữ thiết kế của cyber.py (khung vát góc, mã khối + nhãn Nhật,
số ngày glitch, sọc cảnh báo, ký hiệu terminal) nhưng bớt chi tiết nhỏ để mọi
chữ nội dung >= 30 px, số chính >= 120 px.
"""
from __future__ import annotations

from datetime import date, timedelta

from PIL import Image, ImageDraw, ImageOps

import dashboard as D
import lunar
from cyber import (BLACK, DARK, MID, LIGHT, WHITE, aqi_info, chakra, chamfer, dot_grid,
                   hazard, jp, mono, panel, warn_triangle, wrap)
from quotes import quote_of_the_day

tw = D.text_w
fit = D.fit
WMO = D.WMO
S = 1.35  # tỉ lệ phóng nhãn khối so với bản thường

AQI_SHORT = ["KHÔNG KHÍ SẠCH", "NHẠY CẢM NÊN TRÁNH", "HẠN CHẾ RA NGOÀI",
             "ĐEO KHẨU TRANG", "TRÁNH RA NGOÀI", "Ở TRONG NHÀ"]


def sized(d, s, maker, sizes, max_w):
    """Chọn cỡ chữ lớn nhất trong sizes mà vẫn vừa max_w."""
    for z in sizes:
        f = maker(z)
        if tw(d, s, f) <= max_w:
            return f
    return maker(sizes[-1])


def tag(d, x, y, code, jp_label, vi_label, inverted=False):
    fg, bg = (BLACK, WHITE) if inverted else (WHITE, BLACK)
    fc, fv, fj = mono(int(17 * S), 700), chakra("SemiBold", int(19 * S)), jp(int(18 * S))
    hgt = int(28 * S)
    w_code, w_vi = tw(d, code, fc), tw(d, vi_label, fv)
    w_jp = tw(d, jp_label, fj) if fj else 0
    total = 12 + w_code + 12 + (w_jp + 10 if fj else 0) + w_vi + 16
    d.polygon([(x, y), (x + total, y), (x + total - 12, y + hgt), (x, y + hgt)], fill=bg)
    cx = x + 12
    d.text((cx, y + 6), code, font=fc, fill=fg)
    cx += w_code + 12
    if fj:
        d.text((cx, y + 2), jp_label, font=fj, fill=fg)
        cx += w_jp + 10
    d.text((cx, y + 3), vi_label, font=fv, fill=fg)
    return x + total


def corner(d, x_right, y, s, fill=MID):
    f = mono(22, 600)
    d.text((x_right - tw(d, s, f), y), s, font=f, fill=fill)


# --------------------------------------------------------------------------- khối

def date_block(im, d, x, y, w, h, now):
    panel(d, x, y, w, h, fill=BLACK)
    tag(d, x + 22, y + 16, "DT-00", "日付", "NGÀY", inverted=True)
    num = f"{now.day:02d}"
    fnum = chakra("Bold", 190)
    bw, bh = int(tw(d, num, fnum)) + 36, 196
    layer = Image.new("L", (bw, bh), BLACK)
    ld = ImageDraw.Draw(layer)
    ld.text((14, -30), num, font=fnum, fill=110)
    ld.text((6, -38), num, font=fnum, fill=WHITE)
    band = layer.crop((0, 86, bw, 104))          # lát cắt "nhiễu tín hiệu"
    layer.paste(band, (16, 86))
    ld.rectangle([0, 82, bw, 83], fill=BLACK)
    im.paste(layer, (x + 12, y + 64))
    nx = x + 12 + bw + 2
    cw = x + w - 18 - nx
    wd = D.WEEKDAYS[now.weekday()].upper()
    d.text((nx, y + 70), wd, font=sized(d, wd, lambda z: chakra("Bold", z), (50, 46, 42, 38), cw), fill=WHITE)
    d.text((nx, y + 132), f"THÁNG {now.month:02d}", font=mono(32, 500), fill=LIGHT)
    ld_, lm, ly, leap = lunar.convert(now.date())
    special = "RẰM" if ld_ == 15 else ("MÙNG 1" if ld_ == 1 else None)
    s1 = special + f" T{lm}" if special else f"ÂL {ld_:02d}/{lm:02d}" + ("N" if leap else "")
    d.text((nx, y + 176), s1, font=mono(32, 800), fill=WHITE)
    s2 = lunar.year_name(ly).upper()
    d.text((nx, y + 218), s2, font=sized(d, s2, lambda z: mono(z, 600), (28, 24, 20), cw), fill=LIGHT)


def weather_block(im, d, x, y, w, h, weather):
    panel(d, x, y, w, h)
    tag(d, x + 22, y + 16, "WX-01", "天気", "THỜI TIẾT")
    if not weather:
        corner(d, x + w - 18, y + 22, "[OFFLINE]", fill=BLACK)
        d.text((x + 24, y + 100), "KHÔNG CÓ DỮ LIỆU", font=chakra("SemiBold", 38), fill=DARK)
        return
    cur, dl = weather["current"], weather["daily"]
    desc, kind = WMO.get(cur["weather_code"], ("—", "cloudy"))
    im.paste(D.icon(kind, 124, bool(cur.get("is_day", 1))), (x + 16, y + 68))
    d.text((x + 156, y + 42), f"{round(cur['temperature_2m'])}°", font=chakra("Bold", 128), fill=BLACK)
    fd = sized(d, desc.upper(), lambda z: chakra("Bold", z), (40, 36, 32), w - 48)
    d.text((x + 24, y + 172), desc.upper(), font=fd, fill=BLACK)
    hi, lo = round(dl["temperature_2m_max"][0]), round(dl["temperature_2m_min"][0])
    rain = (dl.get("precipitation_probability_max") or [None])[0]
    line = f"{hi}°/{lo}°" + (f" · MƯA {rain}%" if rain is not None else "")
    d.text((x + 24, y + h - 46), fit(d, line, mono(30, 700), w - 48), font=mono(30, 700), fill=BLACK)


def aqi_block(im, d, x, y, w, h, weather):
    v = ((weather or {}).get("air") or {}).get("us_aqi")
    if v is None:
        panel(d, x, y, w, h)
        tag(d, x + 22, y + 16, "AQ-02", "空気", "AQI")
        d.text((x + 24, y + 100), "KHÔNG CÓ DỮ LIỆU", font=chakra("SemiBold", 34), fill=DARK)
        return
    band, name, _ = aqi_info(v)
    severe = band >= 3
    fg = WHITE if severe else BLACK
    panel(d, x, y, w, h, fill=BLACK if severe else WHITE)
    tag(d, x + 22, y + 16, "AQ-02", "空気", "AQI", inverted=severe)
    num = f"{round(v)}"
    fnum = chakra("Bold", 128)
    d.text((x + 22, y + 42), num, font=fnum, fill=fg)
    nx = x + 22 + tw(d, num, fnum) + 14
    if band >= 2:
        warn_triangle(d, nx, y + 82, 40, fg=fg, bg=BLACK if severe else WHITE)
    d.text((nx, y + 128), name.upper(), font=sized(d, name.upper(), lambda z: chakra("Bold", z),
                                                   (44, 38, 32), x + w - 18 - nx), fill=fg)
    adv = AQI_SHORT[band]
    d.text((x + 24, y + 176), adv, font=sized(d, adv, lambda z: chakra("SemiBold", z), (32, 28, 24), w - 48),
           fill=fg)
    cells, gx, gw, gy = 12, x + 24, w - 48, y + h - 42
    cw = gw / cells
    filled = min(cells, int(round(v / 300 * cells)))
    for i in range(cells):
        x0 = gx + i * cw
        box = [x0 + 1, gy, x0 + cw - 4, gy + 20]
        if i < filled:
            d.rectangle(box, fill=fg)
        else:
            d.rectangle(box, outline=LIGHT if severe else MID, width=2)


def week_block(im, d, x, y, w, h, now, weather, events, tasks):
    panel(d, x, y, w, h, c=14)
    tag(d, x + 22, y + 14, "WK-03", "週間", "7 NGÀY")
    today = now.date()
    ev = {}
    for e in events or []:
        dd = max(e["start"] if e["all_day"] else e["start"].date(), today)
        ev[dd] = ev.get(dd, 0) + 1
    due = {t["due"] for t in tasks or [] if t["due"]}
    dl = (weather or {}).get("daily") or {}
    top, colw = y + 58, (w - 24) / 7
    for i in range(7):
        dd = today + timedelta(days=i)
        cx = x + 12 + colw * i
        if i == 0:
            d.polygon(chamfer(cx + 4, top - 6, colw - 8, h - 62, 10), fill=BLACK)
            fg = WHITE
        else:
            fg = BLACK
            d.line([cx, top + 2, cx, y + h - 14], fill=LIGHT, width=2)
        head = f"{D.WEEKDAYS_SHORT[dd.weekday()]}.{dd.day:02d}"
        fh = mono(30, 800)
        n = min(3, ev.get(dd, 0)) + (1 if dd in due else 0)
        hw = tw(d, head, fh) + (n * 16 + 6 if n else 0)
        hx = cx + (colw - hw) / 2
        d.text((hx, top), head, font=fh, fill=fg)
        sx = hx + tw(d, head, fh) + 8
        for _ in range(min(3, ev.get(dd, 0))):        # ■ = có lịch, □ = có hạn việc
            d.rectangle([sx, top + 12, sx + 10, top + 22], fill=fg)
            sx += 16
        if dd in due:
            d.rectangle([sx, top + 12, sx + 10, top + 22], outline=fg, width=2)
        if dl.get("time") and i < len(dl["time"]):
            k = WMO.get(dl["weather_code"][i], ("", "cloudy"))[1]
            ic = D.icon(k, 44)
            if i == 0:
                ic = ImageOps.invert(ic)
            t = f"{round(dl['temperature_2m_max'][i])}/{round(dl['temperature_2m_min'][i])}°"
            ft = mono(28, 600)
            rw = 44 + 6 + tw(d, t, ft)
            rx = cx + (colw - rw) / 2
            im.paste(ic, (int(rx), top + 44))
            d.text((rx + 50, top + 50), t, font=ft, fill=fg)


def calendar_block(d, x, y, w, h, now, events, errors, days=3):
    panel(d, x, y, w, h)
    tag(d, x + 22, y + 16, "CAL-04", "予定", "LỊCH")
    today = now.date()
    cy, bottom = y + 74, y + h - 16
    if events is None:
        corner(d, x + w - 18, y + 22, "[ERROR]", fill=BLACK)
        d.text((x + 24, cy), "LỖI TẢI LỊCH", font=chakra("SemiBold", 34), fill=DARK)
        return

    def ev_day(e):
        return max(e["start"] if e["all_day"] else e["start"].date(), today)

    limit = today + timedelta(days=days)
    evs = sorted([e for e in events if ev_day(e) < limit],
                 key=lambda e: (ev_day(e), not e["all_day"], e["start"] if not e["all_day"] else now))
    if not evs:
        d.text((x + 24, cy), f"// TRỐNG {days} NGÀY TỚI", font=mono(26, 700), fill=MID)
        later = sorted([e for e in events if ev_day(e) >= limit], key=ev_day)
        if later:
            e = later[0]
            d.text((x + 24, cy + 50), f"TIẾP > {D.day_label(ev_day(e), today).upper()}",
                   font=mono(26, 800), fill=BLACK)
            d.text((x + 24, cy + 88), fit(d, e["title"], chakra("Medium", 36), w - 48),
                   font=chakra("Medium", 36), fill=BLACK)
        return
    cur, shown = None, 0
    ftt = chakra("SemiBold", 36)
    for e in evs:
        dd = ev_day(e)
        lines = wrap(d, e["title"].strip(), ftt, w - 72, 3)
        while len(lines) > 1 and cy + 44 + 46 * len(lines) + 8 + (40 if dd != cur else 0) > bottom:
            lines = wrap(d, e["title"].strip(), ftt, w - 72, len(lines) - 1)
        eh = 44 + 46 * len(lines) + 8
        need = eh + (40 if dd != cur else 0)
        if cy + need > bottom - (34 if shown < len(evs) - 1 else 0):
            d.text((x + 24, cy + 4), f"+{len(evs) - shown} SỰ KIỆN", font=mono(24, 700), fill=MID)
            break
        if dd != cur:
            cur = dd
            lbl = "HÔM NAY" if dd == today else ("NGÀY MAI" if dd == today + timedelta(days=1)
                                                 else f"{D.WEEKDAYS_SHORT[dd.weekday()]} {dd:%d/%m}")
            d.text((x + 24, cy + 2), f"// {lbl}", font=mono(24, 700), fill=MID)
            cy += 40
        tl = "CẢ NGÀY" if e["all_day"] else f"{e['start']:%H:%M}" + (
            f"–{e['end']:%H:%M}" if e["end"].date() == e["start"].date() else "")
        d.polygon([(x + 24, cy + 4), (x + 34, cy + 4), (x + 34, cy + eh - 14), (x + 24, cy + eh - 6)],
                  fill=BLACK)
        d.text((x + 48, cy), tl, font=mono(30, 800), fill=BLACK)
        for i, ln in enumerate(lines):
            d.text((x + 48, cy + 40 + 46 * i), ln, font=ftt, fill=BLACK)
        cy += eh
        shown += 1


def due_tag(due, today):
    diff = (due - today).days
    if diff < 0:
        return f"TRỄ {-diff} NGÀY", True
    if diff == 1:
        return "MAI", False
    return f"{D.WEEKDAYS_SHORT[due.weekday()]} {due:%d/%m}", False


def tasks_block(im, d, x, y, w, h, now, tasks, errors):
    panel(d, x, y, w, h)
    tag(d, x + 22, y + 16, "TSK-05", "任務", "VIỆC CẦN LÀM")
    today = now.date()
    if tasks is None:
        corner(d, x + w - 18, y + 22, "[ERROR]", fill=BLACK)
        d.text((x + 24, y + 80), "LỖI TẢI VIỆC", font=chakra("SemiBold", 34), fill=DARK)
        return
    overdue = [t for t in tasks if t["due"] and t["due"] < today]
    rx = x + w - 18
    s = f"[{len(tasks):02d}]"
    corner(d, rx, y + 22, s)
    rx -= tw(d, s, mono(22, 600)) + 12
    if overdue:
        lbl = f"{len(overdue)} QUÁ HẠN"
        fl = mono(24, 800)
        lw = tw(d, lbl, fl) + 22
        hazard(im, rx - lw - 22, y + 14, 18, 40)
        d.rectangle([rx - lw, y + 14, rx, y + 54], fill=BLACK)
        d.text((rx - lw + 11, y + 19), lbl, font=fl, fill=WHITE)
    if not tasks:
        d.text((x + 24, y + 84), "// KHÔNG CÒN VIỆC NÀO", font=mono(30, 700), fill=DARK)
        return
    order = sorted(tasks, key=lambda t: (0 if t["due"] and t["due"] < today else
                                         1 if t["due"] == today else 2 if t["due"] else 3,
                                         t["due"] or date.max, t["order"]))
    ROW, LINE = 62, 44
    cy, bottom = y + 74, y + h - 50
    fm, ft, fd = mono(32, 800), chakra("SemiBold", 36), mono(24, 800)
    shown = 0
    for t in order:
        lab, strong = due_tag(t["due"], today) if t["due"] and t["due"] != today else ("", False)
        lw = tw(d, lab, fd) + 20 if lab else 0
        lines = [fit(d, t["title"].strip(), ft, w - 124 - lw - 12)]  # 1 dòng: hiện được nhiều việc hơn
        rh = ROW
        last = shown == len(order) - 1
        if cy + rh > bottom + (36 if last else 0):
            break
        late = t["due"] and t["due"] < today
        mark = "[!]" if late else "[>]" if t["due"] == today else "[ ]"
        if late:
            hazard(im, x + 12, cy + 8, 8, 40)
        d.text((x + 28, cy + 6), mark, font=fm, fill=BLACK)
        if lab:
            bx = x + w - 22 - lw
            if strong:
                d.polygon(chamfer(bx, cy + 9, lw, 38, 8), fill=BLACK)
                d.text((bx + 10, cy + 14), lab, font=fd, fill=WHITE)
            else:
                d.text((bx + 10, cy + 14), lab, font=fd, fill=DARK)
        for i, ln in enumerate(lines):
            d.text((x + 100, cy + 4 + LINE * i), ln, font=ft, fill=BLACK)
        cy += rh
        shown += 1
    if shown < len(order):
        d.text((x + 28, y + h - 46), f"+{len(order) - shown} VIỆC NỮA", font=mono(24, 700), fill=MID)


def quote_block(d, x, y, w, h, now):
    panel(d, x, y, w, h, c=12, brackets=False)
    q, who = quote_of_the_day(now.date())
    pre = ">_ "
    fp = mono(26, 800)
    d.text((x + 18, y + (h - 30) / 2), pre, font=fp, fill=MID)
    qx = x + 18 + tw(d, pre, fp)
    who_s = f"— {who}"
    fw = mono(20, 600)
    room = x + w - 20 - tw(d, who_s, fw) - 24 - qx
    s = f"“{q}”"
    fq = sized(d, s, lambda z: chakra("Medium", z), (32, 30, 28, 26, 24), room)
    s = fit(d, s, fq, room)
    d.text((qx, y + (h - fq.size * 1.25) / 2), s, font=fq, fill=BLACK)
    d.text((x + w - 20 - tw(d, who_s, fw), y + (h - 24) / 2), who_s, font=fw, fill=DARK)


def status_bar(d, x, y, w, now, tasks, errors):
    f = mono(22, 700)
    today = now.date()
    start = date(today.year, 1, 1)
    total = (date(today.year + 1, 1, 1) - start).days
    n = (today - start).days + 1
    sysok = "SYS OK" if not errors else "SYS WARN:" + ",".join(sorted(errors)).upper()
    left = f"{sysok} · CẬP NHẬT {now:%H:%M}"
    d.text((x, y), left, font=f, fill=BLACK if errors else DARK)
    right = f"DAY {n:03d}/{total}"
    rw = tw(d, right, f)
    d.text((x + w - rw, y), right, font=f, fill=DARK)
    bar_w, cells = 220, 20
    bx = x + w - rw - bar_w - 16
    for i in range(cells):
        x0 = bx + i * bar_w / cells
        box = [x0, y + 5, x0 + bar_w / cells - 3, y + 21]
        if i < round(n / total * cells):
            d.rectangle(box, fill=BLACK)
        else:
            d.rectangle(box, outline=MID, width=1)


# --------------------------------------------------------------------------- bố cục

def render(cfg, now, weather, events, tasks, errors):
    W, H = cfg["screen"][1], cfg["screen"][0]          # luôn khổ ngang
    im = Image.new("L", (W, H), WHITE)
    d = ImageDraw.Draw(im)
    dot_grid(d, W, H, step=28)
    M, G = 24, 16
    top_h, week_h, quote_h = 270, 150, 60
    y = M
    w1 = w2 = 480
    date_block(im, d, M, y, w1, top_h, now)
    weather_block(im, d, M + w1 + G, y, w2, top_h, weather)
    ax = M + w1 + w2 + 2 * G
    aqi_block(im, d, ax, y, W - M - ax, top_h, weather)
    y += top_h + G
    week_block(im, d, M, y, W - 2 * M, week_h, now, weather, events, tasks)
    y += week_h + G
    sb_y = H - M - 24
    qy = sb_y - 14 - quote_h
    bh = qy - G - y
    n_ev = len([e for e in (events or []) if max(e["start"] if e["all_day"] else e["start"].date(),
                                                  now.date()) < now.date() + timedelta(days=3)])
    cw = 470 if n_ev <= 2 else 560
    calendar_block(d, M, y, cw, bh, now, events, errors, cfg.get("agenda_days", 3))
    tasks_block(im, d, M + cw + G, y, W - 2 * M - cw - G, bh, now, tasks, errors)
    quote_block(d, M, qy, W - 2 * M, quote_h, now)
    status_bar(d, M + 4, sb_y, W - 2 * M - 8, now, tasks, errors)
    return im
