"use strict";
async function capture() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const frames = await chrome.scripting.executeScript({
    target: { tabId: tab.id, allFrames: true },
    func: collectNotices,
  });
  const root = frames.find((f) => f.frameId === 0)?.result;
  if (!root) throw Error("请在学习通、雨课堂或云班课的作业列表打开扩展。");
  const results = frames
    .map((f) => f.result)
    .filter((r) => r && r.source === root.source);
  const picked = results.find((r) => r.selected);
  const text =
    picked?.text ||
    [...new Set(results.map((r) => r.text).filter(Boolean))].join("\n\n");
  const form = document.querySelector("form");
  document.querySelector("#platform").textContent = root.source;
  form.elements.source.value = root.source;
  if (text.length > 30000)
    throw Error("一次最多 30000 字，请选中部分作业后再打开扩展。");
  form.elements.text.value = text;
  document.querySelector("#status").textContent = picked
    ? "已读取选区。多份作业之间请留空行。"
    : text
      ? "已读取页面候选项。请核对有无遗漏、无关文字或重复项。"
      : "没有识别到作业。请选中文字再点扩展，或直接粘贴。";
  form.querySelector("button").disabled = false;
}
capture().catch((err) => {
  document.querySelector("#status").textContent =
    err.message.startsWith("请") || err.message.startsWith("一次")
      ? err.message
      : "无法读取当前页，请在平台作业页选中文字或复制到本机看板。";
});
