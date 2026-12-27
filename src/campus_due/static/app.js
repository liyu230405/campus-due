"use strict";
const $ = (id) => document.getElementById(id);
const sources = $("source");
const DAY = 86400000,
  HOUR = 3600000;
let tasks = [],
  mode = "open",
  selected = "",
  editing = null,
  timer;
let now = Date.now();
const dateKey = (ms) => new Date(ms + 8 * HOUR).toISOString().slice(0, 10);
const timestamp = (t) => Date.parse(t.due + ":00+08:00");
const shortDate = (d) => d.slice(5, 10).replace("-", "/");
const byId = (id) => "/api/tasks/" + id;
function node(tag, text = "", css = "") {
  const n = document.createElement(tag);
  n.textContent = text;
  if (css) n.className = css;
  return n;
}
function say(text) {
  clearTimeout(timer);
  $("toast").textContent = text;
  $("toast").hidden = false;
  timer = setTimeout(() => {
    $("toast").hidden = true;
  }, 5000);
}
async function api(path, body, method = "POST") {
  const options = body
    ? {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    : {};
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("无法连接课期，请确认本地服务正在运行");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data)
    throw new Error(data?.error || "请求失败，请检查输入并刷新页面");
  return data;
}
async function refresh() {
  const data = await api("/api/tasks");
  tasks = data.tasks;
  now = Date.parse(data.now);
  render();
  reminders();
}
function remaining(t) {
  if (t.done) return "已交";
  if (!t.due) return "待定";
  if (t.review) return "建议核对时间";
  const diff = timestamp(t) - now;
  if (diff <= 0) return "已过期";
  if (diff < HOUR) return "剩 " + Math.ceil(diff / 60000) + " 分钟";
  if (diff < DAY) return "剩 " + Math.floor(diff / HOUR) + " 小时";
  return "剩 " + Math.floor(diff / DAY) + " 天";
}
function renderWeek(open) {
  const date = dateKey(now);
  $("today").textContent =
    date.slice(0, 4) +
    " 年 " +
    Number(date.slice(5, 7)) +
    " 月 " +
    Number(date.slice(8)) +
    " 日 · 北京时间";
  const near = open.filter(
    (t) =>
      t.due && timestamp(t) > now && timestamp(t) - now <= DAY && !t.review,
  );
  const late = open.filter((t) => !t.review && t.due && timestamp(t) <= now);
  const next = open.find((t) => t.due && timestamp(t) > now);
  $("headline").textContent = near.length
    ? "24 小时内有 " + near.length + " 份要交"
    : open.length
      ? "还有 " + open.length + " 份待处理"
      : tasks.length
        ? "作业都交齐了"
        : "我的作业周历";
  const hint = next
    ? (next.review ? "建议核对 " : "下次截止 ") +
      shortDate(next.due) +
      " " +
      next.due.slice(11) +
      " · " +
      next.title
    : open.some((t) => !t.due)
      ? "记得确认待定作业的截止时间"
      : late.length
        ? "请到平台核对补交安排"
        : "未来七天暂无待交作业";
  $("next").textContent =
    (late.length ? late.length + " 份逾期 · " : "") + hint;
  $("next").title = $("next").textContent;
  $("days").replaceChildren();
  for (let i = 0; i < 7; i++) {
    const day = dateKey(now + i * DAY);
    const count = open.filter((t) => t.due?.startsWith(day)).length;
    const btn = node("button");
    const weekday = "日一二三四五六"[new Date(day + "T00:00:00Z").getUTCDay()];
    btn.append(
      node("span", i ? "周" + weekday : "今天"),
      node("b", day.slice(8)),
      node("small", count ? count + " 份" : "—", count ? "busy" : ""),
    );
    btn.setAttribute("aria-label", day + " 待交 " + count + " 份");
    btn.setAttribute("aria-pressed", String(day === selected));
    btn.onclick = () => {
      selected = selected === day ? "" : day;
      mode = "open";
      sources.value = "";
      render();
    };
    $("days").append(btn);
  }
}
function taskRow(t) {
  const row = node("article", "", "task");
  const check = node("input");
  check.type = "checkbox";
  check.checked = !!t.done;
  check.setAttribute(
    "aria-label",
    (t.done ? "恢复待交 " : "标记已交 ") + t.title,
  );
  check.onchange = async () => {
    check.disabled = true;
    try {
      await api(byId(t.id), { ...t, done: check.checked }, "PUT");
      say(t.done ? "已恢复为待交" : "已在本机标记为已交");
    } catch (e) {
      check.checked = !!t.done;
      check.disabled = false;
      say(e.message);
    }
    await refresh().catch((e) => say(e.message));
  };
  const details = node("div", "", "details"),
    meta = node("div", "", "meta");
  const platform = node("span", t.source);
  platform.dataset.source = t.source;
  meta.append(platform, document.createTextNode(t.course));
  if (t.review && !t.done) meta.append(node("span", "待核实", "reviewNote"));
  details.append(node("strong", t.title), meta);
  const urgent = !t.done && t.due && timestamp(t) - now <= DAY;
  const due = node(
    "div",
    t.due
      ? (t.due.slice(0, 4) === dateKey(now).slice(0, 4)
          ? shortDate(t.due)
          : t.due.slice(0, 10)) +
          " " +
          t.due.slice(11)
      : "时间待定",
    urgent ? "deadline urgent" : "deadline",
  );
  if (t.due || t.done) due.append(node("small", remaining(t)));
  const edit = node("button", "编辑", "simple");
  edit.setAttribute("aria-label", "编辑 " + t.title);
  edit.onclick = () => editor(t);
  row.append(check, details, due, edit);
  return row;
}
function render() {
  const open = tasks.filter((t) => !t.done);
  renderWeek(open);
  for (const btn of $("tabs").children) {
    const pending = btn.dataset.mode === "open";
    btn.textContent = pending
      ? "待处理 " + open.length
      : "已交 " + (tasks.length - open.length);
    btn.setAttribute("aria-pressed", String(btn.dataset.mode === mode));
  }
  const visible = tasks.filter(
    (t) =>
      Boolean(t.done) === (mode === "done") &&
      (!sources.value || sources.value === t.source) &&
      (!selected || t.due?.startsWith(selected)),
  );
  $("clear").hidden = !selected;
  $("clear").textContent = shortDate(selected) + " ×";
  $("rows").replaceChildren(...visible.map(taskRow));
  if (!visible.length) {
    const empty = node("div", "", "empty");
    const intro =
      !tasks.length && mode === "open" && !selected && !sources.value;
    empty.append(
      node("strong", intro ? "添加第一份作业" : "这里还没有作业"),
      node(
        "p",
        intro
          ? "从学习通、雨课堂或云班课复制通知，核对后保存。"
          : "切换日期、平台或提交状态查看其他作业。",
      ),
    );
    const button = node("button", intro ? "粘贴作业通知" : "查看全部待交");
    button.onclick = () => {
      if (intro) openImport();
      else resetView();
    };
    empty.append(button);
    $("rows").append(empty);
  }
}
function resetView() {
  mode = "open";
  sources.value = "";
  selected = "";
  render();
}
for (const tab of $("tabs").children)
  tab.onclick = () => {
    mode = tab.dataset.mode;
    selected = "";
    render();
  };
sources.onchange = render;
$("clear").onclick = () => {
  selected = "";
  render();
};

function fields(container, item) {
  container.replaceChildren($("inputs").content.cloneNode(true));
  for (const input of container.querySelectorAll("[name]"))
    input.value = item[input.name] || "";
  if (item.review) {
    const label = node("label", "", "pick");
    const check = node("input");
    check.type = "checkbox";
    check.name = "review";
    check.checked = true;
    label.append(
      check,
      document.createTextNode(
        "待核实，时间仅供提前提醒。确认正式截止时间后取消勾选。",
      ),
    );
    container.append(label);
    container.querySelector("[name=due]").parentElement.firstChild.textContent =
      "建议核对时间（北京时间）";
    check.onchange = () => {
      container.querySelector(
        "[name=due]",
      ).parentElement.firstChild.textContent = check.checked
        ? "建议核对时间（北京时间）"
        : "截止时间（北京时间）";
    };
  }
}
function read(scope) {
  return Object.fromEntries(
    Array.from(scope.querySelectorAll("[name]"), (el) => [
      el.name,
      el.type === "checkbox" ? el.checked : el.value.trim(),
    ]),
  );
}
function message(dialog, text = "") {
  const box = dialog.querySelector("[role=alert]");
  box.textContent = text;
  if (text) box.scrollIntoView({ block: "nearest" });
}
function editor(t = null) {
  editing = t;
  message($("entry"));
  $("editTitle").textContent = t ? "编辑作业" : "添加作业";
  $("remove").hidden = !t;
  fields(
    $("fields"),
    t || {
      source: sources.value || "其他",
      due: selected ? selected + "T23:59" : "",
    },
  );
  $("entry").showModal();
}
$("add").onclick = () => editor();
document
  .querySelectorAll(".close")
  .forEach((b) => (b.onclick = () => b.closest("dialog").close()));
function summary(data) {
  return (
    "新增 " +
    data.created +
    " 份，改期 " +
    data.changed +
    " 份，未变 " +
    data.unchanged +
    " 份"
  );
}
async function save(dialog, submit, action) {
  submit.disabled = true;
  try {
    const result = await action();
    dialog.close();
    await refresh();
    if (!editing || dialog === $("import")) resetView();
    say(result);
  } catch (e) {
    if (dialog.open) message(dialog, e.message);
    else say(e.message);
  } finally {
    submit.disabled = false;
  }
}
$("editor").onsubmit = (e) => {
  e.preventDefault();
  save($("entry"), $("save"), async () => {
    const item = read($("fields"));
    if (!editing) return summary(await api("/api/tasks", { items: [item] }));
    await api(
      byId(editing.id),
      { ...item, done: !!editing.done, revision: editing.revision },
      "PUT",
    );
    return "作业已更新";
  });
};
$("remove").onclick = () => {
  if (!editing || !confirm("确认从本机删除「" + editing.title + "」？")) return;
  save($("entry"), $("remove"), async () => {
    await api(byId(editing.id), { revision: editing.revision }, "DELETE");
    return "已删除";
  });
};

function stage(review) {
  $("parser").hidden = review;
  $("review").hidden = !review;
  $("import").scrollTop = 0;
  message($("import"));
}
function openImport() {
  stage(false);
  $("import").showModal();
}
$("paste").onclick = openImport;
$("back").onclick = () => stage(false);
$("sample").onclick = () => {
  if (!$("text").value || confirm("替换当前文字为示例？"))
    $("text").value =
      "【学习通】《数据结构》作业：最短路径实验\n截止时间：明天 22:00\n\n【雨课堂】《大学物理》试卷：光学练习\n截止：后天 18:30\n\n【云班课】《英语写作》活动：小组互评\n截止：待定";
};
function previewCard(item) {
  const card = node("section", "", "card"),
    pick = node("label", "", "pick"),
    use = node("input");
  use.type = "checkbox";
  use.checked = !item.completed;
  pick.append(
    use,
    document.createTextNode(
      item.completed ? "疑似已交，默认跳过" : "导入这份作业",
    ),
  );
  const details = node("details"),
    form = node("div");
  details.append(
    node("summary", "查看原文"),
    document.createTextNode(item.raw),
  );
  fields(form, item);
  const hint = node("p");
  function update() {
    for (const f of form.querySelectorAll("[name]")) f.disabled = !use.checked;
    const current = read(form);
    const old = tasks.find((t) =>
      ["course", "source", "title"].every((k) => t[k] === current[k]),
    );
    hint.textContent = [
      item.warning,
      old
        ? "已有同名记录（" +
          (old.done ? "已交" : "待交") +
          "），原截止时间 " +
          (old.due?.replace("T", " ") || "待定")
        : "",
    ]
      .filter(Boolean)
      .join("。");
  }
  use.onchange = update;
  form.oninput = update;
  update();
  card.append(pick, details, form, hint);
  return card;
}
$("parser").onsubmit = async (e) => {
  e.preventDefault();
  try {
    const data = await api("/api/preview", {
      text: $("text").value,
      source: $("defaultSource").value,
      course: $("defaultCourse").value,
    });
    $("cards").replaceChildren(...data.items.map(previewCard));
    stage(true);
  } catch (e) {
    message($("import"), e.message);
  }
};
$("review").onsubmit = (e) => {
  e.preventDefault();
  const items = Array.from($("cards").children)
    .filter((c) => c.querySelector("input").checked)
    .map(read);
  save($("import"), e.submitter, async () => {
    const result = await api("/api/tasks", { items });
    $("text").value = "";
    $("cards").replaceChildren();
    if (location.pathname === "/capture") history.replaceState(null, "", "/");
    return summary(result);
  });
};
$("calendar").onclick = (e) => {
  if (!tasks.some((t) => !t.done && t.due && timestamp(t) > Date.now())) {
    e.preventDefault();
    say("暂无未来到期的待交作业");
  }
};

// Record the latest delivery per deadline across page reloads on this browser.
const supported = "Notification" in window;
function notificationsOn() {
  return (
    supported &&
    Notification.permission === "granted" &&
    localStorage.getItem("campus-notify") === "yes"
  );
}
function reminders() {
  const enabled = notificationsOn();
  $("notify").disabled = !supported;
  $("notify").textContent = !supported
    ? "浏览器不支持通知"
    : enabled
      ? "关闭页面通知"
      : "开启页面通知";
  if (!enabled) return;
  for (const task of tasks) {
    if (task.done || !task.due) continue;
    const left = timestamp(task) - now;
    if (left <= 0 || left > DAY) continue;
    const key = "campus-alert-" + task.id;
    const slot = task.due + (left <= 2 * HOUR ? "/2" : "/24");
    if (localStorage.getItem(key) === slot) continue;
    try {
      new Notification("课期 · " + remaining(task), {
        body:
          task.course +
          " · " +
          task.title +
          "\n" +
          task.due.replace("T", " ") +
          (task.review ? " 建议核对，非截止时间" : " 截止"),
        tag: task.id,
      });
      localStorage.setItem(key, slot);
    } catch {
      $("notice").textContent = "浏览器无法显示通知，请下载日历提醒。";
      return;
    }
  }
}
$("notify").onclick = async () => {
  try {
    if (notificationsOn()) localStorage.removeItem("campus-notify");
    else if ((await Notification.requestPermission()) === "granted")
      localStorage.setItem("campus-notify", "yes");
    else say("未获通知权限，请在浏览器设置中允许通知或使用日历");
    reminders();
  } catch {
    say("请允许浏览器的通知和本地存储，或使用日历");
  }
};
if (location.pathname === "/capture" && $("text").value) openImport();
function sync() {
  refresh().catch((e) => say(e.message));
}
sync();
window.addEventListener("focus", sync);
setInterval(sync, 60000);
