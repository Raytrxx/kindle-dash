/**
 * Kindle Dashboard – nguồn dữ liệu Google Calendar + Google Tasks.
 *
 * Cài đặt (xem README):
 *   1. Đổi KEY bên dưới thành một chuỗi bí mật (chữ + số, 24–40 ký tự) và dán
 *      cùng chuỗi đó vào secret APPS_SCRIPT_KEY trên GitHub.
 *   2. Thêm dịch vụ "Google Tasks API" (Services → +).
 *   3. Deploy → New deployment → Web app; Execute as: Me; Who has access: Anyone.
 *
 * Script chỉ ĐỌC lịch và task, không sửa gì.
 */
const KEY = 'DOI_CHUOI_NAY';
const TZ = 'Asia/Ho_Chi_Minh';

function doGet(e) {
  const p = (e && e.parameter) || {};
  if (!KEY || KEY === 'DOI_CHUOI_NAY' || p.key !== KEY) {
    return json_({ error: 'unauthorized' });
  }
  const days = Math.min(14, Math.max(1, parseInt(p.days || '3', 10)));
  const out = { events: [], tasks: [], errors: {} };
  try { out.events = getEvents_(days, p.calendars); } catch (err) { out.errors.calendar = String(err); }
  try { out.tasks = getTasks_(); } catch (err) { out.errors.tasks = String(err); }
  return json_(out);
}

function getEvents_(days, calendarIds) {
  const start = new Date(Utilities.formatDate(new Date(), TZ, "yyyy-MM-dd'T'00:00:00XXX"));
  const end = new Date(start.getTime() + days * 86400000);
  const cals = calendarIds
    ? calendarIds.split(',').map(function (id) { return CalendarApp.getCalendarById(id.trim()); })
        .filter(function (c) { return c; })
    : CalendarApp.getAllCalendars().filter(function (c) { return c.isSelected() && !c.isHidden(); });

  const events = [];
  cals.forEach(function (cal) {
    cal.getEvents(start, end).forEach(function (ev) {
      let status = null;
      try { status = ev.getMyStatus(); } catch (x) { /* sự kiện không có khách mời */ }
      if (status === CalendarApp.GuestStatus.NO) return; // đã từ chối
      const allDay = ev.isAllDayEvent();
      events.push({
        title: ev.getTitle(),
        all_day: allDay,
        start: allDay ? day_(ev.getAllDayStartDate()) : ev.getStartTime().toISOString(),
        end: allDay ? day_(ev.getAllDayEndDate()) : ev.getEndTime().toISOString(),
      });
    });
  });
  return events;
}

function getTasks_() {
  const out = [];
  const lists = Tasks.Tasklists.list({ maxResults: 100 }).items || [];
  lists.forEach(function (tl, li) {
    let pageToken;
    do {
      const res = Tasks.Tasks.list(tl.id, {
        showCompleted: false, showHidden: false, maxResults: 100, pageToken: pageToken,
      });
      (res.items || []).forEach(function (t) {
        if (!t.title || t.status === 'completed') return;
        out.push({
          title: t.title,
          due: t.due ? t.due.slice(0, 10) : null,
          list: tl.title,
          list_index: li,
          parent: t.parent || '',
          position: t.position || '',
        });
      });
      pageToken = res.nextPageToken;
    } while (pageToken);
  });
  return out;
}

function day_(d) { return Utilities.formatDate(d, TZ, 'yyyy-MM-dd'); }

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

/** Bấm Run hàm này trong trình soạn thảo để cấp quyền và xem thử dữ liệu (View → Logs). */
function test() {
  const ev = getEvents_(3);
  const tk = getTasks_();
  Logger.log('Sự kiện: ' + ev.length + ', task: ' + tk.length);
  Logger.log(JSON.stringify({ events: ev.slice(0, 5), tasks: tk.slice(0, 5) }, null, 2));
}

/* ---------------------------------------------------------------------------
 * Hẹn giờ: gọi GitHub vẽ lại dashboard mỗi 30 phút (lịch chạy của GitHub hay trễ).
 * Cài đặt một lần:
 *   1. Project Settings → Script Properties → thêm GITHUB_TOKEN = token GitHub
 *      (fine-grained, chỉ repo kindle-dash, quyền Actions: Read and write).
 *   2. Chọn hàm installTrigger rồi bấm Run.
 * ------------------------------------------------------------------------- */
const REPO = 'Raytrxx/kindle-dash';

function dispatchWorkflow() {
  const hour = parseInt(Utilities.formatDate(new Date(), TZ, 'H'), 10);
  if (hour < 5) return; // 00:00–04:59 không vẽ lại, Kindle khỏi phải tải ảnh
  const token = PropertiesService.getScriptProperties().getProperty('GITHUB_TOKEN');
  if (!token) { Logger.log('Chưa có GITHUB_TOKEN trong Script Properties'); return; }
  const res = UrlFetchApp.fetch(
    'https://api.github.com/repos/' + REPO + '/actions/workflows/dashboard.yml/dispatches', {
      method: 'post',
      contentType: 'application/json',
      muteHttpExceptions: true,
      headers: {
        Authorization: 'Bearer ' + token.trim(),
        Accept: 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
      },
      payload: JSON.stringify({ ref: 'main' }),
    });
  Logger.log('GitHub: HTTP ' + res.getResponseCode() + ' ' + res.getContentText().slice(0, 150)); // 204 = đã gửi lệnh chạy
}

/** Bấm Run hàm này một lần để tạo hẹn giờ 30 phút (chạy lại cũng không bị trùng). */
function installTrigger() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'dispatchWorkflow') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('dispatchWorkflow').timeBased().everyMinutes(30).create();
  dispatchWorkflow();
}
