// Chrome serializes this function for the active tab. Keep it self-contained.
function collectNotices() {
  const profiles = [
    [
      "chaoxing.com",
      "学习通",
      ".workList li, .work-list li, .work-item, .workItem, .work-list-item",
    ],
    [
      "yuketang.cn",
      "雨课堂",
      ".homework-item, .exam-item, .activity-item, .lesson-list-item, .el-table__row",
    ],
    [
      "mosoteach.cn",
      "云班课",
      ".interaction-item, .activity-item, .interaction-row, .homework-item",
    ],
  ];
  const profile = profiles.find(
    ([domain]) =>
      location.hostname === domain || location.hostname.endsWith("." + domain),
  );
  if (!profile) return null;
  const [, source, selectors] = profile;
  const clean = (text) =>
    text
      .trim()
      .replace(/\n\s*\n/g, "\n")
      .replace(/https?:\/\/\S+/gi, "[链接已省略]");
  const selection = window.getSelection();
  if (selection && !selection.isCollapsed && selection.toString().trim()) {
    return {
      source,
      selected: true,
      text: selection
        .toString()
        .trim()
        .replace(/https?:\/\/\S+/gi, "[链接已省略]"),
    };
  }
  if (source === "云班课") {
    const cards = [
      ...document.querySelectorAll(".v-list-item__content"),
    ].filter((el) => el.getClientRects().length && /进行中/.test(el.innerText));
    if (cards.length) {
      const lines = document.body.innerText.split("\n").map((v) => v.trim());
      const i = lines.findIndex((line) =>
        /^(?:\d{4}-\d{4}-\d\s*)?学期$/.test(line),
      );
      const course =
        i > 0 && lines[i - 1].endsWith("，") ? lines[i - 1].slice(0, -1) : "";
      const entries = cards
        .map((el) => clean(el.innerText))
        .filter(
          (s) => /作业|小组任务/.test(s) && !/签到|已参与|已提交/.test(s),
        );
      return {
        source,
        course,
        selected: false,
        text: [...new Set(entries)].join("\n\n"),
      };
    }
  }
  const matches = [];
  const deadline = /截止|截至|结束时间|答题时间|提交时间|剩余时间/;
  const date = /\d{1,2}[-./月]\d{1,2}日?.{0,12}\d{1,2}[:：]\d{2}/;
  const nodes = document.querySelectorAll(
    selectors +
      ", li, tr, article, [role=listitem], [class*=card], [class*=item]",
  );
  for (const el of nodes) {
    if (
      el.closest("nav,header,footer,[hidden],form,[contenteditable=true]") ||
      !el.getClientRects().length
    )
      continue;
    const text = clean(el.innerText || "");
    if (
      /未签到|签到记录|已签到/.test(text) ||
      el.closest(".unfinished-study__item")?.innerText.includes("未签到")
    )
      continue;
    if (
      text.length < 4 ||
      text.length > 800 ||
      !/[\u4e00-\u9fa5a-zA-Z]/.test(text)
    )
      continue;
    if (!(
      deadline.test(text) ||
      (date.test(text) &&
        (el.matches(selectors) ||
          /作业|未交|待提交|考试|小组任务|测验/.test(text)))
    ))
      continue;
    matches.push({ el, text });
  }
  const leaves = matches.filter(
    ({ el }) => !matches.some((m) => el !== m.el && el.contains(m.el)),
  );
  return {
    source,
    selected: false,
    text: [...new Set(leaves.map((m) => m.text))].join("\n\n"),
  };
}
