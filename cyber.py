"""Phong cách "Tactical cyberpunk" (nền sáng) cho bố cục thẻ ô.

Chi tiết: khung vát góc + góc ngắm, nền lưới chấm, mã khối (WX-01…) kèm nhãn
tiếng Nhật, số ngày glitch, sọc cảnh báo cho AQI xấu và việc quá hạn, ký hiệu
[!] [>] [ ] kiểu terminal, câu nói dạng dòng lệnh, thanh trạng thái và tiến độ năm.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from PIL import Image, ImageDraw, ImageFont, ImageOps

import dashboard as D
import lunar
from quotes import quote_of_the_day

AQI_BANDS = [(50, "Tốt", "Không khí trong lành."),
             (100, "Trung bình", "Người rất nhạy cảm nên hạn chế ở ngoài lâu."),
             (150, "Kém", "Trẻ nhỏ, người già, người bệnh hô hấp nên hạn chế ra ngoài."),
             (200, "Xấu", "Nên đeo khẩu trang, hạn chế vận động ngoài trời."),
             (300, "Rất xấu", "Tránh ra ngoài, đóng cửa sổ, bật máy lọc không khí."),
             (500, "Nguy hại", "Ở trong nhà, đeo khẩu trang N95 nếu phải ra ngoài.")]


def aqi_info(v: float):
    for i, (top, name, advice) in enumerate(AQI_BANDS):
        if v <= top:
            return i, name, advice
    return len(AQI_BANDS) - 1, AQI_BANDS[-1][1], AQI_BANDS[-1][2]


def wrap(d, s: str, f, max_w: float, max_lines: int = 3) -> list[str]:
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if D.text_w(d, t, f) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = D.fit(d, lines[-1] + " …", f, max_w)
    return lines

BLACK, DARK, MID, LIGHT, WHITE = 0, 70, 120, 200, 255
DOT = 196
FONT_DIR = D.FONT_DIR
_cache: dict = {}


def chakra(weight: str, size: int):
    k = ("c", weight, size)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(str(FONT_DIR / f"ChakraPetch-{weight}.ttf"), size)
    return _cache[k]


def mono(size: int, weight: int = 400):
    k = ("m", weight, size)
    if k not in _cache:
        f = ImageFont.truetype(str(FONT_DIR / "JetBrainsMono-VF.ttf"), size)
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
        _cache[k] = f
    return _cache[k]


def jp(size: int):
    k = ("j", size)
    if k not in _cache:
        f = None
        sub, vf = FONT_DIR / "NotoSansJP-Bold-sub.ttf", FONT_DIR / "NotoSansJP-VF.ttf"
        if sub.exists():
            f = ImageFont.truetype(str(sub), size)
        elif vf.exists():
            f = ImageFont.truetype(str(vf), size)
            try:
                f.set_variation_by_axes([700])
            except Exception:
                pass
        _cache[k] = f  # không có phông Nhật thì bỏ nhãn chữ Nhật
    return _cache[k]


tw = D.text_w
fit = D.fit
icon = D.icon
WMO = D.WMO


# --------------------------------------------------------------------------- hình khối

def dot_grid(d, W, H, step=24):
    for yy in range(step // 2, H, step):
        for xx in range(step // 2, W, step):
            d.rectangle([xx, yy, xx + 1, yy + 1], fill=DOT)


def chamfer(x, y, w, h, c=18):
    return [(x + c, y), (x + w, y), (x + w, y + h - c), (x + w - c, y + h), (x, y + h), (x, y + c)]


def panel(d, x, y, w, h, fill=WHITE, c=18, brackets=True):
    pts = chamfer(x, y, w, h, c)
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=BLACK, width=3, joint="curve")
    if brackets:   # góc ngắm ở 2 góc không vát
        L, o = 16, 7
        d.line([(x + w + o - L, y - o), (x + w + o, y - o), (x + w + o, y - o + L)], fill=BLACK, width=2)
        d.line([(x - o, y + h + o - L), (x - o, y + h + o), (x - o + L, y + h + o)], fill=BLACK, width=2)


def hazard(im, x, y, w, h, gap=14, inverted=False):
    """Sọc chéo cảnh báo trong hình chữ nhật."""
    tile = Image.new("L", (int(w), int(h)), BLACK if inverted else WHITE)
    td = ImageDraw.Draw(tile)
    for k in range(-int(h), int(w) + int(h), gap):
        td.polygon([(k, h), (k + gap / 2, h), (k + gap / 2 + h, 0), (k + h, 0)],
                   fill=WHITE if inverted else BLACK)
    im.paste(tile, (int(x), int(y)))


def tag(d, x, y, code, jp_label, vi_label, inverted=False):
    """Nhãn khối: [WX-01] 天気 THỜI TIẾT"""
    fg, bg = (BLACK, WHITE) if inverted else (WHITE, BLACK)
    fc = mono(17, 700)
    fv = chakra("SemiBold", 19)
    fj = jp(18)
    w_code = tw(d, code, fc)
    w_jp = tw(d, jp_label, fj) if fj else 0
    w_vi = tw(d, vi_label, fv)
    total = 10 + w_code + 10 + (w_jp + 8 if fj else 0) + w_vi + 12
    d.polygon([(x, y), (x + total, y), (x + total - 10, y + 28), (x, y + 28)], fill=bg)
    cx = x + 10
    d.text((cx, y + 4), code, font=fc, fill=fg)
    cx += w_code + 10
    if fj:
        d.text((cx, y + 1), jp_label, font=fj, fill=fg)
        cx += w_jp + 8
    d.text((cx, y + 2), vi_label, font=fv, fill=fg)
    return x + total


def status_text(d, x_right, y, s, fill=MID):
    f = mono(15, 500)
    d.text((x_right - tw(d, s, f), y), s, font=f, fill=fill)


def warn_triangle(d, x, y, s=24, fg=BLACK, bg=WHITE):
    d.polygon([(x + s / 2, y), (x + s, y + s * 0.9), (x, y + s * 0.9)], fill=fg)
    d.text((x + s / 2 - 3, y + s * 0.18), "!", font=chakra("Bold", int(s * 0.62)), fill=bg)


# --------------------------------------------------------------------------- khối nội dung

def date_block(im, d, x, y, w, h, now):
    panel(d, x, y, w, h, fill=BLACK)
    tag(d, x + 22, y + 16, "DT-00", "日付", "NGÀY", inverted=True)
    status_text(d, x + w - 18, y + 22, "[LOCAL]", fill=LIGHT)
    # số ngày glitch: bóng xám lệch + một lát cắt bị dịch ngang
    num = f"{now.day:02d}"
    fnum = chakra("Bold", 148)
    bw, bh = int(tw(d, num, fnum)) + 30, 150
    layer = Image.new("L", (bw, bh), BLACK)
    ld = ImageDraw.Draw(layer)
    ld.text((10, -22), num, font=fnum, fill=110)
    ld.text((4, -28), num, font=fnum, fill=WHITE)
    band = layer.crop((0, 66, bw, 80))      # lát cắt "nhiễu tín hiệu"
    layer.paste(band, (12, 66))
    ld.rectangle([0, 63, bw, 64], fill=BLACK)
    im.paste(layer, (x + 14, y + 56))
    nx = x + 14 + bw + 4
    d.text((nx, y + 64), D.WEEKDAYS[now.weekday()].upper(), font=chakra("Bold", 36), fill=WHITE)
    d.text((nx, y + 108), f"THÁNG {now.month:02d}", font=mono(24, 500), fill=LIGHT)
    d.text((nx, y + 140), f"{now.year}", font=mono(24, 500), fill=LIGHT)
    lday, lmonth, lyear, leap = lunar.convert(now.date())
    special = " · MÙNG 1" if lday == 1 else (" · RẰM" if lday == 15 else "")
    s = f"ÂL {lday:02d}/{lmonth:02d}{' NHUẬN' if leap else ''}{special} · {lunar.year_name(lyear).upper()}"
    d.text((x + 24, y + h - 44), fit(d, s, mono(21, 600), w - 48), font=mono(21, 600), fill=WHITE)


def weather_block(im, d, x, y, w, h, weather):
    panel(d, x, y, w, h)
    tag(d, x + 22, y + 16, "WX-01", "天気", "THỜI TIẾT")
    if not weather:
        status_text(d, x + w - 18, y + 22, "[OFFLINE]", fill=BLACK)
        d.text((x + 24, y + 70), "KHÔNG CÓ DỮ LIỆU", font=chakra("SemiBold", 28), fill=DARK)
        return
    status_text(d, x + w - 18, y + 22, "[ONLINE]")
    cur, dl = weather["current"], weather["daily"]
    desc, kind = WMO.get(cur["weather_code"], ("—", "cloudy"))
    im.paste(icon(kind, 100, bool(cur.get("is_day", 1))), (x + 18, y + 58))
    tx = x + 134
    d.text((tx, y + 44), f"{round(cur['temperature_2m'])}°", font=chakra("Bold", 86), fill=BLACK)
    d.text((tx + 4, y + 138), fit(d, desc.upper(), chakra("SemiBold", 26), w - 160),
           font=chakra("SemiBold", 26), fill=BLACK)
    hi, lo = round(dl["temperature_2m_max"][0]), round(dl["temperature_2m_min"][0])
    rain = (dl.get("precipitation_probability_max") or [None])[0]
    l1 = f"CAO {hi}° / THẤP {lo}°" + (f" / MƯA {rain}%" if rain is not None else "")
    l2 = (f"CẢM GIÁC {round(cur['apparent_temperature'])}° / ẨM {cur['relative_humidity_2m']}% / "
          f"GIÓ {round(cur['wind_speed_10m'])}KM/H")
    d.text((x + 24, y + h - 64), fit(d, l1, mono(20, 700), w - 48), font=mono(20, 700), fill=BLACK)
    d.text((x + 24, y + h - 36), fit(d, l2, mono(17, 400), w - 48), font=mono(17, 400), fill=DARK)


def aqi_block(im, d, x, y, w, h, weather, horizontal=False):
    air = (weather or {}).get("air") or {}
    v = air.get("us_aqi")
    if v is None:
        panel(d, x, y, w, h)
        tag(d, x + 22, y + 16, "AQ-02", "空気", "KHÔNG KHÍ")
        status_text(d, x + w - 18, y + 22, "[NO DATA]", fill=BLACK)
        return
    band, name, advice = aqi_info(v)
    severe = band >= 3
    panel(d, x, y, w, h, fill=BLACK if severe else WHITE)
    fg, sub = (WHITE, LIGHT) if severe else (BLACK, MID)
    tag(d, x + 22, y + 16, "AQ-02", "空気", "KHÔNG KHÍ · AQI", inverted=severe)
    status_text(d, x + w - 18, y + 22, "[ALERT]" if band >= 2 else "[NORMAL]", fill=fg if band >= 2 else sub)
    fnum = chakra("Bold", 70 if not horizontal else 62)
    num = f"{round(v)}"
    d.text((x + 24, y + 46), num, font=fnum, fill=fg)
    d.text((x + 34 + tw(d, num, fnum), y + 72 if not horizontal else y + 66), name.upper(),
           font=chakra("Bold", 30), fill=fg)
    # thước đo dạng ô: 20 ô = 0..300
    if horizontal:
        gx, gy, gw = x + w * 0.40, y + 58, w * 0.60 - 28
    else:
        gx, gy, gw = x + 24, y + 126, w - 48
    cells = 20
    cw = gw / cells
    filled = min(cells, int(round(v / 300 * cells)))
    for i in range(cells):
        x0 = gx + i * cw
        if i < filled:
            d.rectangle([x0 + 1, gy, x0 + cw - 3, gy + 16], fill=fg)
        else:
            d.rectangle([x0 + 1, gy, x0 + cw - 3, gy + 16], outline=fg if not severe else LIGHT, width=1)
    ft = mono(13, 500)
    for val in (0, 100, 200, 300):
        lx = gx + gw * val / 300
        d.text((min(lx, gx + gw - tw(d, str(val), ft)), gy + 20), str(val), font=ft, fill=sub)
    ty = gy + 40
    ax = gx
    if band >= 2:
        warn_triangle(d, ax, ty, 24, fg=fg, bg=BLACK if severe else WHITE)
        ax += 34
    fa = chakra("Medium", 21)
    step = 27 if not horizontal else 25
    for i, line in enumerate(wrap(d, advice, fa, gx + gw - ax, 2)):
        d.text((ax, ty + i * step), line, font=fa, fill=fg)
    if band >= 2 and not horizontal:   # dải sọc cảnh báo dưới đáy thẻ
        hazard(im, x + 22, y + h - 16, w - 60, 8, inverted=severe)


def week_block(im, d, x, y, w, h, now, weather, events, tasks):
    panel(d, x, y, w, h, c=14)
    tag(d, x + 22, y + 14, "WK-03", "週間", "7 NGÀY")
    today = now.date()
    days = [today + timedelta(days=i) for i in range(7)]
    ev = {}
    for e in events or []:
        dd = e["start"] if e["all_day"] else e["start"].date()
        ev[dd] = ev.get(dd, 0) + 1
    due = {t["due"] for t in tasks or [] if t["due"]}
    dl = (weather or {}).get("daily") or {}
    top = y + 48
    colw = (w - 24) / 7
    for i, dd in enumerate(days):
        cx = x + 12 + colw * i
        if dd == today:
            d.polygon(chamfer(cx + 6, top - 4, colw - 12, h - 52, 10), fill=BLACK)
            fg, sub = WHITE, LIGHT
        else:
            fg, sub = BLACK, MID
            if i:
                d.line([cx, top + 6, cx, y + h - 18], fill=LIGHT, width=1)
        head = f"{D.WEEKDAYS_SHORT[dd.weekday()]}.{dd.day:02d}"
        fh = mono(21, 700)
        d.text((cx + (colw - tw(d, head, fh)) / 2, top), head, font=fh, fill=fg)
        if dl.get("time") and i < len(dl["time"]):
            k = WMO.get(dl["weather_code"][i], ("", "cloudy"))[1]
            ic = icon(k, 34)
            if dd == today:
                ic = ImageOps.invert(ic)
            im.paste(ic, (int(cx + colw / 2 - 52), top + 26))
            t = f"{round(dl['temperature_2m_max'][i])}/{round(dl['temperature_2m_min'][i])}°"
            d.text((cx + colw / 2 - 12, top + 33), t, font=mono(17, 500), fill=fg)
        n = min(3, ev.get(dd, 0))
        marks = n + (1 if dd in due else 0)
        sx = cx + colw / 2 - marks * 8 + 2
        my = y + h - 38
        for _ in range(n):
            d.rectangle([sx, my, sx + 9, my + 9], fill=fg)
            sx += 16
        if dd in due:
            d.rectangle([sx, my, sx + 9, my + 9], outline=fg, width=2)
        ld, lm, _, _ = lunar.convert(dd)
        lt = "RẰM" if ld == 15 else ("MÙNG 1" if ld == 1 else f"ÂL {ld}/{lm}")
        fl = mono(13, 500)
        d.text((cx + (colw - tw(d, lt, fl)) / 2, y + h - 24), lt, font=fl, fill=sub)


def calendar_block(d, x, y, w, h, now, events, errors, days=3):
    panel(d, x, y, w, h)
    tag(d, x + 22, y + 16, "CAL-04", "予定", "LỊCH")
    today = now.date()
    limit = today + timedelta(days=days)
    cy, bottom = y + 62, y + h - 18
    if events is None:
        status_text(d, x + w - 18, y + 22, "[ERROR]", fill=BLACK)
        for i, line in enumerate(wrap(d, errors.get("calendar", ""), chakra("Medium", 22), w - 48, 3)):
            d.text((x + 24, cy + i * 30), line, font=chakra("Medium", 22), fill=DARK)
        return

    def ev_day(e):
        return max(e["start"] if e["all_day"] else e["start"].date(), today)

    evs = sorted([e for e in events if ev_day(e) < limit],
                 key=lambda e: (ev_day(e), 0 if e["all_day"] else 1,
                                e["start"] if not e["all_day"] else datetime.min.replace(tzinfo=now.tzinfo)))
    status_text(d, x + w - 18, y + 22, f"[{len(evs):02d} EVT]")
    if not evs:
        d.text((x + 24, cy), f"// KHÔNG CÓ LỊCH {days} NGÀY TỚI", font=mono(18, 600), fill=MID)
        upcoming = sorted([e for e in events if ev_day(e) >= limit], key=ev_day)
        if upcoming:
            e = upcoming[0]
            d.text((x + 24, cy + 36), f"NEXT > {D.day_label(ev_day(e), today).upper()}", font=mono(18, 700), fill=BLACK)
            d.text((x + 24, cy + 64), fit(d, e["title"], chakra("Medium", 24), w - 48), font=chakra("Medium", 24), fill=BLACK)
        return
    cur, shown = None, 0
    for e in evs:
        dd = ev_day(e)
        need = 64 + (36 if dd != cur else 0)
        if cy + need > bottom - (28 if shown < len(evs) - 1 else 0):
            d.text((x + 24, cy + 2), f"+{len(evs) - shown} SỰ KIỆN", font=mono(17, 600), fill=MID)
            break
        if dd != cur:
            cur = dd
            d.text((x + 24, cy + 4), f"// {D.day_label(dd, today).upper()}", font=mono(17, 600), fill=MID)
            cy += 36
        tl = "CẢ NGÀY" if e["all_day"] else f"{e['start']:%H:%M}" + (
            f"–{e['end']:%H:%M}" if e["end"].date() == e["start"].date() else "")
        d.polygon([(x + 24, cy + 4), (x + 32, cy + 4), (x + 32, cy + 50), (x + 24, cy + 58)], fill=BLACK)
        d.text((x + 44, cy), tl, font=mono(20, 700), fill=BLACK)
        d.text((x + 44, cy + 26), fit(d, e["title"], chakra("Medium", 24), w - 68), font=chakra("Medium", 24), fill=BLACK)
        cy += 64
        shown += 1


def tasks_block(im, d, x, y, w, h, now, tasks, errors):
    panel(d, x, y, w, h)
    tag(d, x + 22, y + 16, "TSK-05", "任務", "VIỆC CẦN LÀM")
    today = now.date()
    if tasks is None:
        status_text(d, x + w - 18, y + 22, "[ERROR]", fill=BLACK)
        for i, line in enumerate(wrap(d, errors.get("tasks", ""), chakra("Medium", 22), w - 48, 3)):
            d.text((x + 24, y + 62 + i * 30), line, font=chakra("Medium", 22), fill=DARK)
        return
    overdue = [t for t in tasks if t["due"] and t["due"] < today]
    groups = [("QUÁ HẠN", "[!]", overdue),
              ("HÔM NAY", "[>]", [t for t in tasks if t["due"] == today]),
              ("SẮP TỚI", "[ ]", [t for t in tasks if t["due"] and t["due"] > today]),
              ("CHƯA CÓ HẠN", "[ ]", [t for t in tasks if not t["due"]])]
    groups = [(n, m, sorted(g, key=lambda t: (t["due"] or date.max, t["order"]))) for n, m, g in groups if g]
    # góc phải: [13 TASKS] + nhãn quá hạn có sọc
    rx = x + w - 18
    s = f"[{len(tasks):02d} VIỆC]"
    status_text(d, rx, y + 22, s)
    rx -= tw(d, s, mono(15, 500)) + 12
    if overdue:
        lbl = f"{len(overdue)} QUÁ HẠN"
        fl = mono(16, 800)
        lw = tw(d, lbl, fl) + 18
        hazard(im, rx - lw - 18, y + 16, 14, 28)
        d.rectangle([rx - lw, y + 16, rx, y + 44], fill=BLACK)
        d.text((rx - lw + 9, y + 21), lbl, font=fl, fill=WHITE)
    if not tasks:
        d.text((x + 24, y + 70), "// KHÔNG CÒN VIỆC NÀO", font=mono(20, 600), fill=DARK)
        return
    ROW_G, ROW_T = 32, 40
    cy, bottom = y + 60, y + h - 46   # chừa dòng "+N việc nữa" cố định ở đáy thẻ
    left = len(tasks)
    fm, ft = mono(20, 800), chakra("Medium", 24)
    for gname, mark, items in groups:
        if cy + ROW_G + ROW_T > bottom:
            break
        d.text((x + 24, cy + 6), f"// {gname} [{len(items)}]", font=mono(16, 600), fill=MID)
        cy += ROW_G
        for t in items:
            if cy + ROW_T > bottom:
                break
            if mark == "[!]":
                hazard(im, x + 14, cy + 6, 6, 28)
            d.text((x + 26, cy + 4), mark, font=fm, fill=BLACK)
            lab, strong = D.due_label(t["due"], today)
            lw = 0
            if lab and gname != "HÔM NAY":
                lab = lab.upper()
                fd = mono(15, 700)
                lw = tw(d, lab, fd) + 16
                bx = x + w - 20 - lw
                if strong:
                    d.polygon(chamfer(bx, cy + 5, lw, 26, 6), fill=BLACK)
                    d.text((bx + 8, cy + 8), lab, font=fd, fill=WHITE)
                else:
                    d.text((bx + 8, cy + 8), lab, font=fd, fill=DARK)
            d.text((x + 70, cy + 2), fit(d, t["title"], ft, w - 94 - lw - 10), font=ft, fill=BLACK)
            cy += ROW_T
            left -= 1
    if left > 0:
        d.text((x + 24, y + h - 40), f"+{left} VIỆC NỮA", font=mono(17, 600), fill=MID)


def quote_block(d, x, y, w, h, now):
    panel(d, x, y, w, h, c=12, brackets=False)
    q, who = quote_of_the_day(now.date())
    d.text((x + 22, y + 12), "> MSG.OF.THE.DAY", font=mono(15, 700), fill=MID)
    fq = chakra("Medium", 23)
    who_s = f"// {who.upper()}"
    fw = mono(15, 600)
    lines = wrap(d, f"“{q}”", fq, w - 60 - tw(d, who_s, fw) - 30, 2)
    ly = y + 34
    for i, line in enumerate(lines):
        d.text((x + 22, ly + i * 28), line, font=fq, fill=BLACK)
    last = lines[-1] if lines else ""
    cx = x + 22 + tw(d, last, fq) + 8
    cy = ly + (len(lines) - 1) * 28
    d.rectangle([cx, cy + 4, cx + 12, cy + 26], fill=BLACK)  # con trỏ █
    d.text((x + w - 20 - tw(d, who_s, fw), y + h - 30), who_s, font=fw, fill=DARK)


def next_sync(now: datetime) -> str:
    t = now.replace(second=0, microsecond=0)
    for _ in range(48 * 2):
        t += timedelta(minutes=1)
        if t.minute in (7, 37) and 5 <= t.hour <= 23:
            return f"{t:%H:%M}"
    return "--:--"


def status_bar(d, x, y, w, now, tasks, errors):
    f = mono(16, 600)
    today = now.date()
    late = len([t for t in tasks or [] if t["due"] and t["due"] < today])
    start = date(today.year, 1, 1)
    total = (date(today.year + 1, 1, 1) - start).days
    n = (today - start).days + 1
    pct = n / total
    sysok = "SYS OK" if not errors else "SYS WARN:" + ",".join(sorted(errors)).upper()
    left = (f"{sysok} · SYNC {now:%H:%M} · NEXT {next_sync(now)} · "
            f"TASK {len(tasks or []):02d} · LATE {late:02d}")
    d.text((x, y), left, font=f, fill=BLACK if errors else DARK)
    right = f"DAY {n:03d}/{total} {round(pct * 100):02d}%"
    rw = tw(d, right, f)
    bar_w = 180
    bx = x + w - rw - bar_w - 14
    d.text((x + w - rw, y), right, font=f, fill=DARK)
    cells = 18
    for i in range(cells):
        x0 = bx + i * bar_w / cells
        if i < round(pct * cells):
            d.rectangle([x0, y + 4, x0 + bar_w / cells - 3, y + 16], fill=BLACK)
        else:
            d.rectangle([x0, y + 4, x0 + bar_w / cells - 3, y + 16], outline=MID, width=1)


# --------------------------------------------------------------------------- bố cục

def render_cyber(cfg, now, weather, events, tasks, errors, orientation):
    if cfg.get("large_text") and orientation == "landscape":
        import cyber_xl  # bố cục chữ lớn để đọc từ xa (đặt Kindle trên bàn)
        return cyber_xl.render(cfg, now, weather, events, tasks, errors)
    portrait = orientation == "portrait"
    W, H = (cfg["screen"][0], cfg["screen"][1]) if portrait else (cfg["screen"][1], cfg["screen"][0])
    im = Image.new("L", (W, H), WHITE)
    d = ImageDraw.Draw(im)
    dot_grid(d, W, H)
    days = cfg.get("agenda_days", 3)
    lim = now.date() + timedelta(days=days)
    ev_in = [e for e in (events or []) if max(e["start"] if e["all_day"] else e["start"].date(), now.date()) < lim]
    if not portrait:
        M, G = 28, 18
        y = M
        dw, ww = 420, 420
        date_block(im, d, M, y, dw, 250, now)
        weather_block(im, d, M + dw + G, y, ww, 250, weather)
        ax = M + dw + ww + 2 * G
        aqi_block(im, d, ax, y, W - M - ax, 250, weather)
        y += 250 + G
        week_block(im, d, M, y, W - 2 * M, 150, now, weather, events, tasks)
        y += 150 + G
        sb_y = H - M - 18
        qh = 86
        qy = sb_y - 14 - qh
        ch = qy - G - y
        cw = 440 if len(ev_in) <= 4 else 560
        calendar_block(d, M, y, cw, ch, now, events, errors, days)
        tasks_block(im, d, M + cw + G, y, W - 2 * M - cw - G, ch, now, tasks, errors)
        quote_block(d, M, qy, W - 2 * M, qh, now)
        status_bar(d, M + 4, sb_y, W - 2 * M - 8, now, tasks, errors)
    else:
        M, G = 24, 16
        y = M
        dw = 452
        date_block(im, d, M, y, dw, 250, now)
        weather_block(im, d, M + dw + G, y, W - 2 * M - dw - G, 250, weather)
        y += 250 + G
        aqi_block(im, d, M, y, W - 2 * M, 158, weather, horizontal=True)
        y += 158 + G
        week_block(im, d, M, y, W - 2 * M, 150, now, weather, events, tasks)
        y += 150 + G
        sb_y = H - M - 18
        qh = 100
        qy = sb_y - 14 - qh
        avail = qy - G - y - G
        groups = len({max(e["start"] if e["all_day"] else e["start"].date(), now.date()) for e in ev_in})
        need = 62 + 36 * groups + 64 * len(ev_in) + 24
        cal_h = max(170, min(int(avail * 0.45), need))
        calendar_block(d, M, y, W - 2 * M, cal_h, now, events, errors, days)
        y += cal_h + G
        tasks_block(im, d, M, y, W - 2 * M, qy - G - y, now, tasks, errors)
        quote_block(d, M, qy, W - 2 * M, qh, now)
        status_bar(d, M + 4, sb_y, W - 2 * M - 8, now, tasks, errors)
    return im
