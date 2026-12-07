#!/usr/bin/env python3
"""Kindle dashboard: thời tiết (Open-Meteo) + Google Calendar + Google Tasks.

Vẽ một ảnh PNG xám dọc (mặc định 1072x1448, Kindle Paperwhite 4) và ghi kèm
file JSON theo định dạng mà plugin TRMNL của KOReader đọc:

    <out>/<DASH_TOKEN>/api/display   -> {"image_url", "filename", "refresh_rate"}
    <out>/<DASH_TOKEN>/dash.png

Biến môi trường (đặt trong GitHub Secrets):
    APPS_SCRIPT_URL  địa chỉ Web app của apps-script/Code.gs (…/exec)
    APPS_SCRIPT_KEY  chuỗi KEY đặt trong Code.gs
    DASH_TOKEN       chuỗi ngẫu nhiên, dùng làm "mật khẩu" trong đường dẫn
    PAGES_BASE_URL   do workflow tự điền (https://<user>.github.io/<repo>)

Chạy thử không cần tài khoản:  python dashboard.py --demo --preview preview.png
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
FONT_DIR = ROOT / "fonts"
HTTP_TIMEOUT = 20

BLACK, DARK, MID, LIGHT, WHITE = 0, 70, 120, 200, 255
TITLE_H = 48  # chiều cao dòng tiêu đề mục (LỊCH / VIỆC CẦN LÀM)

WEEKDAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
WEEKDAYS_SHORT = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]

# WMO weather code -> (mô tả, loại icon)
WMO = {
    0: ("Trời quang", "clear"),
    1: ("Ít mây", "partly"),
    2: ("Có mây", "partly"),
    3: ("Nhiều mây", "cloudy"),
    45: ("Sương mù", "fog"),
    48: ("Sương mù", "fog"),
    51: ("Mưa phùn nhẹ", "drizzle"),
    53: ("Mưa phùn", "drizzle"),
    55: ("Mưa phùn dày", "drizzle"),
    56: ("Mưa phùn lạnh", "drizzle"),
    57: ("Mưa phùn lạnh", "drizzle"),
    61: ("Mưa nhỏ", "rain"),
    63: ("Mưa vừa", "rain"),
    65: ("Mưa to", "rain"),
    66: ("Mưa lạnh", "rain"),
    67: ("Mưa lạnh to", "rain"),
    71: ("Tuyết nhẹ", "snow"),
    73: ("Tuyết", "snow"),
    75: ("Tuyết dày", "snow"),
    77: ("Tuyết hạt", "snow"),
    80: ("Mưa rào nhẹ", "rain"),
    81: ("Mưa rào", "rain"),
    82: ("Mưa rào rất to", "rain"),
    85: ("Mưa tuyết", "snow"),
    86: ("Mưa tuyết to", "snow"),
    95: ("Dông", "thunder"),
    96: ("Dông, mưa đá", "thunder"),
    99: ("Dông, mưa đá", "thunder"),
}


def aqi_label(aqi: float) -> str:
    if aqi <= 50:
        return "Tốt"
    if aqi <= 100:
        return "Trung bình"
    if aqi <= 150:
        return "Kém"
    if aqi <= 200:
        return "Xấu"
    if aqi <= 300:
        return "Rất xấu"
    return "Nguy hại"


# --------------------------------------------------------------------------
# Lấy dữ liệu
# --------------------------------------------------------------------------

def fetch_weather(cfg: dict) -> dict:
    params = {
        "latitude": cfg["latitude"],
        "longitude": cfg["longitude"],
        "timezone": cfg["timezone"],
        "forecast_days": 7,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,"
                   "weather_code,wind_speed_10m",
        "hourly": "temperature_2m,precipitation_probability,weather_code,is_day",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
    }
    r = requests.get("https://api.open-meteo.com/v1/forecast", params=params, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    data = r.json()
    try:
        a = requests.get(
            "https://air-quality-api.open-meteo.com/v1/air-quality",
            params={"latitude": cfg["latitude"], "longitude": cfg["longitude"],
                    "timezone": cfg["timezone"], "current": "us_aqi,pm2_5"},
            timeout=HTTP_TIMEOUT,
        )
        a.raise_for_status()
        data["air"] = a.json().get("current", {})
    except Exception:  # AQI là phần phụ, lỗi thì bỏ qua
        data["air"] = {}
    return data


def fetch_google(cfg: dict, now: datetime) -> tuple[list | None, list | None, dict]:
    """Lấy lịch + task từ Web App Apps Script (xem apps-script/Code.gs).
    Trả về (events, tasks, errors); phần nào lỗi thì là None."""
    url, key = os.environ.get("APPS_SCRIPT_URL", "").strip(), os.environ.get("APPS_SCRIPT_KEY", "")
    if not url or not key:
        msg = "Thiếu secret APPS_SCRIPT_URL / APPS_SCRIPT_KEY"
        return None, None, {"calendar": msg, "tasks": msg}
    params = {"key": key, "days": cfg["calendar_days"]}
    if cfg.get("calendar_ids"):
        params["calendars"] = ",".join(cfg["calendar_ids"])
    r = requests.get(url, params=params, timeout=60)  # tự theo redirect sang googleusercontent
    r.raise_for_status()
    if "json" not in r.headers.get("content-type", ""):
        msg = "Apps Script không trả JSON – kiểm tra quyền truy cập Web app (Anyone)"
        return None, None, {"calendar": msg, "tasks": msg}
    return parse_google(r.json(), cfg, now)


def parse_google(data: dict, cfg: dict, now: datetime) -> tuple[list | None, list | None, dict]:
    if data.get("error"):
        msg = "Apps Script từ chối: sai APPS_SCRIPT_KEY" if data["error"] == "unauthorized" else data["error"]
        return None, None, {"calendar": msg, "tasks": msg}
    errors = {k: v for k, v in (data.get("errors") or {}).items() if v}
    tz = now.tzinfo

    events = None
    if "calendar" not in errors:
        events, seen = [], set()
        for ev in data.get("events", []):
            if ev["all_day"]:
                start, end = date.fromisoformat(ev["start"]), date.fromisoformat(ev["end"])
            else:
                start = datetime.fromisoformat(ev["start"].replace("Z", "+00:00")).astimezone(tz)
                end = datetime.fromisoformat(ev["end"].replace("Z", "+00:00")).astimezone(tz)
                if end <= now:  # đã qua
                    continue
            title = (ev.get("title") or "(Không tiêu đề)").strip()
            if (title, str(start)) in seen:
                continue
            seen.add((title, str(start)))
            events.append({"title": title, "start": start, "end": end, "all_day": ev["all_day"]})

    tasks = None
    if "tasks" not in errors:
        wanted = [n.strip().lower() for n in cfg.get("task_lists") or []]
        tasks = []
        for t in data.get("tasks", []):
            if wanted and t.get("list", "").strip().lower() not in wanted:
                continue
            tasks.append({"title": t["title"].strip(),
                          "due": date.fromisoformat(t["due"]) if t.get("due") else None,
                          "list": t.get("list", ""),
                          "order": (t.get("list_index", 0), t.get("parent", ""), t.get("position", ""))})
    return events, tasks, errors


# --------------------------------------------------------------------------
# Vẽ
# --------------------------------------------------------------------------

_font_cache: dict = {}


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    key = (weight, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(str(FONT_DIR / f"BeVietnamPro-{weight}.ttf"), size)
    return _font_cache[key]


def text_w(d: ImageDraw.ImageDraw, s: str, f) -> float:
    return d.textlength(s, font=f)


def fit(d: ImageDraw.ImageDraw, s: str, f, max_w: float) -> str:
    if text_w(d, s, f) <= max_w:
        return s
    while s and text_w(d, s + "…", f) > max_w:
        s = s[:-1]
    return s.rstrip() + "…"


def icon(kind: str, size: int, is_day: bool = True) -> Image.Image:
    """Icon thời tiết nét đen, vẽ ở 4x rồi thu nhỏ cho mượt."""
    S = size * 4
    im = Image.new("L", (S, S), WHITE)
    d = ImageDraw.Draw(im)
    lw = max(4, S // 22)

    def sun(cx, cy, r):
        for i in range(8):
            a = math.pi / 4 * i
            x1, y1 = cx + math.cos(a) * r * 1.35, cy + math.sin(a) * r * 1.35
            x2, y2 = cx + math.cos(a) * r * 1.8, cy + math.sin(a) * r * 1.8
            d.line([x1, y1, x2, y2], fill=BLACK, width=lw)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=BLACK, width=lw, fill=WHITE)

    def moon(cx, cy, r):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=BLACK)
        o = r * 0.55
        d.ellipse([cx - r + o, cy - r - o * 0.5, cx + r + o, cy + r - o * 0.5], fill=WHITE)

    def cloud(x, y, w, fill=WHITE):
        h = w * 0.55
        parts = [  # (cx, cy, r) tương đối theo w
            (0.30, 0.62, 0.20), (0.52, 0.42, 0.27), (0.75, 0.62, 0.20),
        ]
        base = (x + w * 0.12, y + h * 0.55, x + w * 0.88, y + h * 0.82)
        for grow, color in ((lw, BLACK), (0, fill)):
            for cx, cy, r in parts:
                R = r * w + grow
                d.ellipse([x + cx * w - R, y + cy * w * 0.9 - R, x + cx * w + R,
                           y + cy * w * 0.9 + R], fill=color)
            d.rounded_rectangle([base[0] - grow, base[1] - grow, base[2] + grow, base[3] + grow],
                                radius=h * 0.14 + grow, fill=color)

    def drops(x, y, w, style):
        n = 3
        for i in range(n):
            cx = x + w * (0.3 + 0.2 * i)
            if style == "rain":
                d.line([cx, y, cx - w * 0.06, y + w * 0.17], fill=BLACK, width=lw)
            elif style == "drizzle":
                r = lw * 0.9
                for k in range(2):
                    yy = y + w * 0.05 + k * w * 0.11
                    d.ellipse([cx - r - k * 6, yy - r, cx + r - k * 6, yy + r], fill=BLACK)
            elif style == "snow":
                r = w * 0.05
                for a in range(3):
                    ang = math.pi / 3 * a
                    d.line([cx - math.cos(ang) * r, y + w * 0.08 - math.sin(ang) * r,
                            cx + math.cos(ang) * r, y + w * 0.08 + math.sin(ang) * r],
                           fill=BLACK, width=max(3, lw // 2))

    if kind == "clear":
        (sun if is_day else moon)(S / 2, S / 2, S * 0.24)
    elif kind == "partly":
        (sun if is_day else moon)(S * 0.36, S * 0.33, S * 0.17)
        cloud(S * 0.18, S * 0.30, S * 0.78)
    elif kind == "cloudy":
        cloud(S * 0.05, S * 0.18, S * 0.62, fill=LIGHT)
        cloud(S * 0.20, S * 0.30, S * 0.76)
    elif kind == "fog":
        cloud(S * 0.12, S * 0.08, S * 0.76)
        for i, (a, b) in enumerate(((0.12, 0.88), (0.20, 0.80), (0.12, 0.70))):
            yy = S * (0.66 + i * 0.11)
            d.line([S * a, yy, S * b, yy], fill=BLACK, width=lw)
    elif kind in ("rain", "drizzle", "snow"):
        cloud(S * 0.12, S * 0.10, S * 0.76)
        drops(S * 0.12, S * 0.68, S * 0.76, kind)
    elif kind == "thunder":
        cloud(S * 0.12, S * 0.08, S * 0.76)
        bolt = [(0.52, 0.60), (0.40, 0.80), (0.50, 0.80), (0.44, 0.97), (0.64, 0.74),
                (0.53, 0.74), (0.60, 0.60)]
        d.polygon([(S * x, S * y) for x, y in bolt], fill=BLACK)
    return im.resize((size, size), Image.LANCZOS)


def day_label(day: date, today: date) -> str:
    if day == today:
        return "Hôm nay"
    if day == today + timedelta(days=1):
        return "Ngày mai"
    return f"{WEEKDAYS[day.weekday()]}, {day:%d/%m}"


def due_label(due: date | None, today: date) -> tuple[str, bool]:
    """(nhãn, có tô đậm không)"""
    if due is None:
        return "", False
    diff = (due - today).days
    if diff < 0:
        return ("Quá hạn" if diff == -1 else f"Quá hạn {-diff} ngày"), True
    if diff == 0:
        return "Hôm nay", True
    if diff == 1:
        return "Ngày mai", False
    return f"{WEEKDAYS_SHORT[due.weekday()]} {due:%d/%m}", False


def section_title(d, x, y, w, title, right=""):
    f = font("Bold", 30)
    d.text((x, y), title, font=f, fill=BLACK)
    if right:
        fr = font("Medium", 26)
        d.text((x + w - text_w(d, right, fr), y + 4), right, font=fr, fill=MID)
    return y + TITLE_H


# ---------- Các khối vẽ dùng chung cho bản dọc và bản ngang ----------

def draw_date(d, x, y, now, s=1.0) -> int:
    """Ngày to + thứ + tháng. Trả về y đáy khối."""
    fnum = font("Bold", int(124 * s))
    num = f"{now.day:02d}"
    d.text((x - 5, y + 8 * s), num, font=fnum, fill=BLACK)
    nx = x + text_w(d, num, fnum) + 24 * s
    d.text((nx, y + 34 * s), WEEKDAYS[now.weekday()], font=font("SemiBold", int(54 * s)), fill=BLACK)
    d.text((nx, y + 102 * s), f"Tháng {now.month}, {now.year}", font=font("Regular", int(34 * s)),
           fill=DARK)
    return int(y + 176 * s)


def draw_current(im, d, x, y, weather) -> int:
    """Icon + nhiệt độ hiện tại + mô tả. Cao ~160px."""
    cur = weather["current"]
    desc, kind = WMO.get(cur["weather_code"], ("—", "cloudy"))
    im.paste(icon(kind, 156, bool(cur.get("is_day", 1))), (x - 8, y - 2))
    tx = x + 166
    d.text((tx, y - 18), f"{round(cur['temperature_2m'])}°", font=font("Bold", 104), fill=BLACK)
    d.text((tx + 4, y + 112), desc, font=font("SemiBold", 32), fill=BLACK)
    return y + 162


def weather_details(weather) -> list[tuple[str, str]]:
    cur, air = weather["current"], weather.get("air") or {}
    items = [("Cảm giác", f"{round(cur['apparent_temperature'])}°"),
             ("Độ ẩm", f"{cur['relative_humidity_2m']}%"),
             ("Gió", f"{round(cur['wind_speed_10m'])} km/h")]
    if air.get("us_aqi") is not None:
        items.append(("AQI", f"{round(air['us_aqi'])} · {aqi_label(air['us_aqi'])}"))
    return items


def draw_details_lines(d, x, y, weather) -> int:
    v = dict(weather_details(weather))
    f = font("Regular", 26)
    l1 = f"Cảm giác {v['Cảm giác']} · Ẩm {v['Độ ẩm']}"
    l2 = f"Gió {v['Gió']}" + (f" · AQI {v['AQI'].replace(' · ', ' ')}" if "AQI" in v else "")
    d.text((x, y), l1, font=f, fill=DARK)
    d.text((x, y + 36), l2, font=f, fill=DARK)
    return y + 72


def draw_details_grid(d, x, y, w, weather) -> int:
    items = weather_details(weather)
    cw, rh = w / 2, 66
    fl, fv = font("Regular", 22), font("SemiBold", 28)
    for i, (k, v) in enumerate(items):
        cx, cy = x + (i % 2) * cw, y + (i // 2) * rh
        d.text((cx, cy), k, font=fl, fill=MID)
        d.text((cx, cy + 24), fit(d, v, fv, cw - 12), font=fv, fill=BLACK)
    return y + ((len(items) + 1) // 2) * rh


def draw_daily(im, d, x, y, w, weather, rows=4, row_h=60) -> int:
    dl = weather["daily"]
    fd, fdb, fp = font("Medium", 29), font("SemiBold", 29), font("Regular", 26)
    for i in range(min(rows, len(dl["time"]))):
        dd = date.fromisoformat(dl["time"][i])
        ry = y + i * row_h
        name = "Hôm nay" if i == 0 else WEEKDAYS_SHORT[dd.weekday()]
        d.text((x, ry + 8), name, font=fdb if i == 0 else fd, fill=BLACK)
        k = WMO.get(dl["weather_code"][i], ("", "cloudy"))[1]
        im.paste(icon(k, 50), (x + 142, ry))
        t = f"{round(dl['temperature_2m_max'][i])}° / {round(dl['temperature_2m_min'][i])}°"
        d.text((x + 212, ry + 8), t, font=fd, fill=BLACK)
        p = (dl.get("precipitation_probability_max") or [None] * rows)[i]
        if p is not None:
            ps = f"{p}%"
            d.text((x + w - text_w(d, ps, fp), ry + 10), ps, font=fp, fill=MID)
    return y + rows * row_h


def draw_hourly(im, d, x, y, w, weather, now, n=6, step=3) -> int:
    H_BOX = 142
    hr = weather["hourly"]
    times = [datetime.fromisoformat(t) for t in hr["time"]]
    start_i = next((i for i, t in enumerate(times) if t.replace(tzinfo=now.tzinfo) > now), 0)
    slots = [start_i + step * k for k in range(n) if start_i + step * k < len(times)]
    colw = w / max(1, len(slots))
    d.rounded_rectangle([x, y, x + w, y + H_BOX], radius=18, outline=LIGHT, width=2)
    fl, ft, fp = font("Medium", 24), font("SemiBold", 28), font("Regular", 20)
    for j, i in enumerate(slots):
        cx = x + colw * j + colw / 2
        lab = f"{times[i].hour:02d}h"
        d.text((cx - text_w(d, lab, fl) / 2, y + 8), lab, font=fl, fill=DARK)
        k = WMO.get(hr["weather_code"][i], ("", "cloudy"))[1]
        im.paste(icon(k, 46, bool(hr["is_day"][i])), (int(cx - 23), y + 38))
        t = f"{round(hr['temperature_2m'][i])}°"
        d.text((cx - text_w(d, t, ft) / 2, y + 82), t, font=ft, fill=BLACK)
        p = hr["precipitation_probability"][i]
        if p:
            ps = f"{p}%"
            d.text((cx - text_w(d, ps, fp) / 2, y + 114), ps, font=fp, fill=MID)
    return y + H_BOX


def draw_weather_error(d, x, y, w, errors) -> int:
    d.text((x, y + 10), "Không lấy được thời tiết", font=font("Medium", 34), fill=DARK)
    if errors.get("weather"):
        d.text((x, y + 60), fit(d, errors["weather"], font("Regular", 24), w),
               font=font("Regular", 24), fill=MID)
    return y + 110


def draw_agenda(d, x, y, w, bottom, now, events, tasks, errors):
    """Mục LỊCH và VIỆC CẦN LÀM xếp chồng trong vùng (x, y) → (x+w, bottom),
    chia chiều cao theo lượng nội dung của mỗi mục."""
    today = now.date()
    ROW_E, ROW_D, ROW_T, GAP = 46, 42, 48, 44
    TIME_W = 212

    plan = []  # dòng lịch: ("day", ngày) hoặc ("ev", sự kiện)
    if events:
        def ev_day(e):
            return max(e["start"] if e["all_day"] else e["start"].date(), today)

        def sort_key(e):
            return (ev_day(e), 0 if e["all_day"] else 1,
                    e["start"] if not e["all_day"] else datetime.min.replace(tzinfo=now.tzinfo))
        cur_day = None
        for e in sorted(events, key=sort_key):
            if ev_day(e) != cur_day:
                cur_day = ev_day(e)
                plan.append(("day", cur_day))
            plan.append(("ev", e))
    cal_need = TITLE_H + (sum(ROW_D if k == "day" else ROW_E for k, _ in plan) if plan else ROW_E)
    task_need = TITLE_H + 8 + (len(tasks) if tasks else 1) * ROW_T
    avail = bottom - y - GAP
    if cal_need + task_need <= avail:
        cal_h, task_h = cal_need, task_need
    else:
        # Thiếu chỗ: chia theo tỷ lệ nhu cầu, mỗi mục tối thiểu ~4 dòng
        min_cal = min(cal_need, TITLE_H + ROW_D + 3 * ROW_E)
        min_task = min(task_need, TITLE_H + 8 + 4 * ROW_T)
        task_h = round(avail * task_need / (cal_need + task_need))
        task_h = max(min_task, min(task_h, avail - min_cal))
        cal_h = avail - task_h

    # ----- Lịch -----
    cal_bottom = y + cal_h
    y = section_title(d, x, y, w, "LỊCH")
    if events is None:
        d.text((x, y), fit(d, "Lỗi lịch: " + errors.get("calendar", ""), font("Regular", 28), w),
               font=font("Regular", 28), fill=DARK)
    elif not events:
        d.text((x, y), "Không có sự kiện nào sắp tới", font=font("Regular", 30), fill=DARK)
    else:
        fday, ftime, ftitle = font("SemiBold", 27), font("Medium", 28), font("Regular", 31)
        total_ev = sum(1 for k, _ in plan if k == "ev")
        room = cal_bottom - y
        # Lấy nhiều dòng nhất (kết thúc bằng một sự kiện) mà vẫn chừa chỗ cho "+N sự kiện nữa"
        cut, used, evs_in = 0, 0, 0
        for i, (kind, _) in enumerate(plan):
            used += ROW_D if kind == "day" else ROW_E
            if kind != "ev":
                continue
            evs_in += 1
            if used + (ROW_E if evs_in < total_ev else 0) <= room:
                cut = i + 1
        rows = plan[:cut]
        shown = sum(1 for k, _ in rows if k == "ev")
        for kind, val in rows:
            if kind == "day":
                d.text((x, y + 4), day_label(val, today).upper(), font=fday, fill=MID)
                y += ROW_D
                continue
            e = val
            if e["all_day"]:
                tlabel = "Cả ngày"
            else:
                s_, en = e["start"], e["end"]
                tlabel = f"{s_:%H:%M}" if s_.date() == max(s_.date(), today) else "…"
                if en.date() == s_.date():
                    tlabel += f"–{en:%H:%M}"
            d.text((x, y), tlabel, font=ftime, fill=BLACK)
            tx = x + TIME_W
            d.text((tx, y - 1), fit(d, e["title"], ftitle, x + w - tx), font=ftitle, fill=BLACK)
            y += ROW_E
        if shown < total_ev:
            d.text((x, y + 2), f"+{total_ev - shown} sự kiện nữa", font=font("Medium", 26), fill=MID)

    # ----- Việc cần làm -----
    y = cal_bottom + GAP
    d.line([x, y - GAP // 2, x + w, y - GAP // 2], fill=BLACK, width=4)
    task_bottom = y + task_h
    right = f"{len(tasks)} việc" if tasks else ""
    y = section_title(d, x, y, w, "VIỆC CẦN LÀM", right) + 8
    if tasks is None:
        d.text((x, y), fit(d, "Lỗi Google Tasks: " + errors.get("tasks", ""), font("Regular", 28), w),
               font=font("Regular", 28), fill=DARK)
    elif not tasks:
        d.text((x, y), "Không còn việc nào. Tuyệt!", font=font("Regular", 30), fill=DARK)
    else:
        ts = sorted(tasks, key=lambda t: (t["due"] or date.max, t["order"]))
        ftask, fdue = font("Regular", 31), font("SemiBold", 24)
        max_rows = max(1, (task_bottom - y) // ROW_T)
        for i, t in enumerate(ts):
            if i == max_rows - 1 and len(ts) > max_rows:
                d.text((x, y + 2), f"+{len(ts) - i} việc nữa", font=font("Medium", 26), fill=MID)
                break
            d.rounded_rectangle([x, y + 6, x + 28, y + 34], radius=5, outline=BLACK, width=3)
            label, strong = due_label(t["due"], today)
            lw_ = 0
            if label:
                lw_ = text_w(d, label, fdue) + 24
                bx = x + w - lw_
                if strong:
                    d.rounded_rectangle([bx, y + 4, x + w, y + 38], radius=17, fill=BLACK)
                    d.text((bx + 12, y + 7), label, font=fdue, fill=WHITE)
                else:
                    d.text((bx + 12, y + 7), label, font=fdue, fill=DARK)
            tx = x + 46
            d.text((tx, y - 1), fit(d, t["title"], ftask, x + w - tx - lw_ - 14), font=ftask,
                   fill=BLACK)
            y += ROW_T


def draw_footer(d, x, y, w, now, cfg, errors, right_text=True):
    ff = font("Regular", 22)
    d.text((x, y), f"Cập nhật {now:%H:%M} · {cfg['location_name']}", font=ff, fill=MID)
    if errors:
        names = {"weather": "thời tiết", "calendar": "lịch", "tasks": "tasks"}
        msg = "Lỗi: " + ", ".join(names.get(k, k) for k in sorted(errors))
        if right_text:
            d.text((x + w - text_w(d, msg, ff), y), msg, font=ff, fill=MID)
        else:
            d.text((x, y + 30), msg, font=ff, fill=BLACK)


# ---------- Bố cục ----------

def render_portrait(cfg, now, weather, events, tasks, errors) -> Image.Image:
    W, H = cfg["screen"][0], cfg["screen"][1]
    M = 56
    CW = W - 2 * M
    im = Image.new("L", (W, H), WHITE)
    d = ImageDraw.Draw(im)

    y = draw_date(d, M, 0, now)
    d.line([M, y, W - M, y], fill=BLACK, width=4)
    y += 26
    if weather:
        draw_current(im, d, M, y, weather)
        draw_details_lines(d, M, y + 168, weather)
        draw_daily(im, d, M + 560, y + 2, CW - 560, weather)
        y = draw_hourly(im, d, M, y + 252, CW, weather, now)
    else:
        y = draw_weather_error(d, M, y, CW, errors)
    y += 22
    d.line([M, y, W - M, y], fill=BLACK, width=4)

    footer_y = H - 52
    draw_agenda(d, M, y + 18, CW, footer_y - 16, now, events, tasks, errors)
    d.line([M, footer_y, W - M, footer_y], fill=LIGHT, width=2)
    draw_footer(d, M, footer_y + 12, CW, now, cfg, errors)
    return im


def render_landscape(cfg, now, weather, events, tasks, errors) -> Image.Image:
    W, H = cfg["screen"][1], cfg["screen"][0]  # 1448 x 1072
    M = 48
    LW = 520                      # cột trái: ngày + thời tiết
    DIV = M + LW + 36             # đường chia dọc
    RX = DIV + 36                 # cột phải: lịch + việc
    RW = W - M - RX
    im = Image.new("L", (W, H), WHITE)
    d = ImageDraw.Draw(im)

    # Cột trái
    y = draw_date(d, M, 6, now, s=0.92)
    d.line([M, y, M + LW, y], fill=BLACK, width=4)
    y += 26
    if weather:
        y = draw_current(im, d, M, y, weather) + 10
        y = draw_details_grid(d, M, y, LW, weather) + 18
        y = draw_hourly(im, d, M, y, LW, weather, now, n=5, step=3) + 24
        row_h = int(max(56, min(72, (H - 90 - y) / 4)))  # giãn dòng cho vừa cột
        draw_daily(im, d, M, y, LW, weather, rows=4, row_h=row_h)
    else:
        draw_weather_error(d, M, y, LW, errors)
    draw_footer(d, M, H - 70 if errors else H - 44, LW, now, cfg, errors, right_text=False)

    # Đường chia + cột phải
    d.line([DIV, M, DIV, H - M], fill=BLACK, width=3)
    draw_agenda(d, RX, M - 8, RW, H - 36, now, events, tasks, errors)
    return im


def render(cfg: dict, now: datetime, weather: dict | None, events, tasks, errors: dict) -> Image.Image:
    orientation = "landscape" if cfg.get("orientation", "portrait") == "landscape" else "portrait"
    style = cfg.get("style", "classic")
    if style == "cyber":
        import cyber  # bố cục C – phong cách tactical cyberpunk
        im = cyber.render_cyber(cfg, now, weather, events, tasks, errors, orientation)
    elif style == "cards":
        import cards  # bố cục C – thẻ ô
        im = cards.render_cards(cfg, now, weather, events, tasks, errors, orientation)
    elif orientation == "landscape":
        im = render_landscape(cfg, now, weather, events, tasks, errors)
    else:
        im = render_portrait(cfg, now, weather, events, tasks, errors)
    rot = int(cfg.get("rotate_output", 0)) % 360
    if rot:
        # xoay theo chiều kim đồng hồ để Kindle vẫn để KOReader ở hướng dọc
        im = im.rotate(-rot, expand=True)
    return im


# --------------------------------------------------------------------------
# Dữ liệu mẫu để xem trước
# --------------------------------------------------------------------------

def demo_data(now: datetime):
    tz = now.tzinfo
    today = now.date()
    base = datetime.combine(today, datetime.min.time(), tz)
    hours = [base + timedelta(hours=h) for h in range(24 * 7)]
    codes = [1, 2, 3, 3, 61, 80, 2, 0]
    weather = {
        "current": {"temperature_2m": 24.2, "relative_humidity_2m": 92,
                    "apparent_temperature": 27.6, "is_day": 0, "weather_code": 0,
                    "wind_speed_10m": 11.0},
        "hourly": {
            "time": [h.strftime("%Y-%m-%dT%H:%M") for h in hours],
            "temperature_2m": [19 + 6 * math.sin((h.hour - 9) / 24 * 6.28)
                               for h in hours],
            "precipitation_probability": [(h.hour * 7) % 60 if h.hour > 10 else 0 for h in hours],
            "weather_code": [codes[(h.hour // 3) % len(codes)] for h in hours],
            "is_day": [1 if 6 <= h.hour < 18 else 0 for h in hours],
        },
        "daily": {
            "time": [(today + timedelta(days=i)).isoformat() for i in range(7)],
            "weather_code": [0, 2, 61, 80, 3, 1, 0],
            "temperature_2m_max": [31.2, 30.4, 26.0, 22.1, 21.5, 23.8, 25.1],
            "temperature_2m_min": [23.1, 22.6, 20.2, 17.4, 16.8, 16.2, 17.5],
            "precipitation_probability_max": [0, 10, 46, 69, 30, 5, 0],
        },
        "air": {"us_aqi": 112, "pm2_5": 40.1},
    }

    def at(dd, h, m=0):
        return datetime.combine(today + timedelta(days=dd), datetime.min.time(), tz) + timedelta(
            hours=h, minutes=m)

    events = [
        {"title": "Sinh nhật mẹ", "start": today, "end": today + timedelta(days=1), "all_day": True},
        {"title": "Họp giao ban đầu tuần", "start": at(0, 22), "end": at(0, 22, 30), "all_day": False},
        {"title": "Gặp nhà cung cấp rượu vang – Tây Hồ", "start": at(1, 9, 30),
         "end": at(1, 10, 30), "all_day": False},
        {"title": "Đào tạo nhân viên phục vụ", "start": at(1, 14), "end": at(1, 16), "all_day": False},
        {"title": "Ăn tối cùng gia đình", "start": at(1, 19), "end": at(1, 21), "all_day": False},
        {"title": "Kiểm tra định kỳ hệ thống PCCC", "start": at(2, 8), "end": at(2, 11),
         "all_day": False},
    ]
    tasks = [
        {"title": "Gửi báo cáo doanh thu tuần", "due": today - timedelta(days=1), "list": "Công việc",
         "order": (0, "", "1")},
        {"title": "Duyệt lịch phân ca tuần sau", "due": today, "list": "Công việc",
         "order": (0, "", "2")},
        {"title": "Kiểm kê kho đồ uống cuối tháng", "due": today + timedelta(days=3),
         "list": "Công việc", "order": (0, "", "3")},
        {"title": "Đặt lịch bảo dưỡng xe máy", "due": today + timedelta(days=1), "list": "Cá nhân",
         "order": (1, "", "1")},
        {"title": "Mua quà Giáng sinh cho cả nhà", "due": None, "list": "Cá nhân",
         "order": (1, "", "2")},
    ]
    return weather, events, tasks


# --------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site", help="thư mục xuất cho GitHub Pages")
    ap.add_argument("--demo", action="store_true", help="dùng dữ liệu mẫu, không gọi API")
    ap.add_argument("--preview", help="chỉ lưu ảnh ra file này (không tạo thư mục site)")
    ap.add_argument("--now", help="giả lập thời điểm, ví dụ 2026-12-07T21:00")
    ap.add_argument("--google-json", help="đọc lịch/task từ file JSON (kết quả Apps Script) để thử")
    args = ap.parse_args()

    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    tz = ZoneInfo(cfg["timezone"])
    now = datetime.fromisoformat(args.now).replace(tzinfo=tz) if args.now else datetime.now(tz)
    now = now.replace(second=0, microsecond=0)

    errors: dict[str, str] = {}
    if args.demo:
        weather, events, tasks = demo_data(now)
        if args.google_json:
            data = json.loads(Path(args.google_json).read_text(encoding="utf-8"))
            events, tasks, errors = parse_google(data, cfg, now)
    else:
        weather = events = tasks = None
        try:
            weather = fetch_weather(cfg)
        except Exception as e:
            errors["weather"] = type(e).__name__
        try:
            events, tasks, g_err = fetch_google(cfg, now)
            errors.update(g_err)
        except Exception as e:
            errors["calendar"] = errors["tasks"] = f"Apps Script: {type(e).__name__}"

    orient = cfg.get("orientation", "auto")
    if orient == "auto":  # vẽ cả 2 hướng, plugin trên Kindle tự chọn theo màn hình
        imgs = {o: render(dict(cfg, orientation=o, rotate_output=0), now, weather, events, tasks, errors)
                for o in ("landscape", "portrait")}
    else:
        imgs = {orient: render(cfg, now, weather, events, tasks, errors)}
    img = next(iter(imgs.values()))

    # Log chỉ ghi số lượng, không ghi nội dung (log Actions của repo public ai cũng xem được)
    print(f"weather={'ok' if weather else 'lỗi'} events={len(events) if events is not None else 'lỗi'} "
          f"tasks={len(tasks) if tasks is not None else 'lỗi'} errors={sorted(errors)}")

    if args.preview:
        img.save(args.preview, optimize=True)
        return 0

    token_path = os.environ.get("DASH_TOKEN", "").strip()
    base_url = os.environ.get("PAGES_BASE_URL", "").rstrip("/")
    if len(token_path) < 16 or not token_path.isalnum():
        print("DASH_TOKEN phải là chuỗi chữ/số, tối thiểu 16 ký tự", file=sys.stderr)
        return 1
    if not base_url:
        print("Thiếu PAGES_BASE_URL", file=sys.stderr)
        return 1

    out = Path(args.out)
    target = out / token_path
    (target / "api").mkdir(parents=True, exist_ok=True)
    img.save(target / "dash.png", optimize=True)
    stamp = now.strftime("%Y%m%d%H%M")
    payload = {
        "image_url": f"{base_url}/{token_path}/dash.png?v={stamp}",
        "filename": f"dash-{stamp}",
        "refresh_rate": cfg["refresh_seconds"],
    }
    # Plugin bản kindle-dash chọn ảnh theo hướng màn hình hiện tại của KOReader
    for o, im in imgs.items():
        im.save(target / f"dash-{o}.png", optimize=True)
        payload[f"image_url_{o}"] = f"{base_url}/{token_path}/dash-{o}.png?v={stamp}"
    if "landscape" in imgs:
        # Ảnh màn hình ngủ: KOReader luôn ngủ ở hướng dọc nên xoay sẵn theo phía cổng sạc
        for side, angle in (("right", -90), ("left", 90)):
            imgs["landscape"].rotate(angle, expand=True).save(target / f"dash-sleep-{side}.png", optimize=True)
            payload[f"image_url_sleep_{side}"] = f"{base_url}/{token_path}/dash-sleep-{side}.png?v={stamp}"
    (target / "api" / "display").write_text(json.dumps(payload), encoding="utf-8")
    (out / "index.html").write_text("<!doctype html><title>ok</title>", encoding="utf-8")
    # Mọi lỗi nguồn dữ liệu đều đã hiện trên ảnh; vẫn trả 0 để ảnh mới được đăng.
    return 0


if __name__ == "__main__":
    sys.exit(main())
