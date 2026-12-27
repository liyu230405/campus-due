// Executed in the isolated world of the user-selected tab. No server or session storage.
function attendance(command, course = "") {
  const supported = ["chaoxing.com", "yuketang.cn", "mosoteach.cn"].some(
    (d) => location.hostname === d || location.hostname.endsWith("." + d),
  );
  if (!supported || window !== window.top || location.protocol !== "https:")
    return "仅支持三个平台的 HTTPS 课程页";
  const current = globalThis.campusDueSession;
  if (command === "status") return current?.status || "未开启";
  if (command === "stop") {
    current?.stop("已停止");
    return "已停止";
  }
  if (command !== "start") return "无效操作";
  if (current?.active) return current.status;
  const compact = (s) => s.replace(/\s+/g, "");
  course = compact(course);
  // Anchor to an existing course label, never to the injected status panel.
  const nameOf = (el) => compact(el.innerText || "").replace(/[，,]$/, "");
  const courseLabel = [
    ...document.querySelectorAll("h1,h2,h3,h4,span,strong,p,div"),
  ].find(
    (el) =>
      el.childElementCount < 3 &&
      el.getClientRects().length &&
      !el.closest("nav,footer,textarea,[contenteditable=true]") &&
      nameOf(el) === course,
  );
  const matchesCourse = () =>
    course.length >= 2 &&
    courseLabel?.isConnected &&
    nameOf(courseLabel) === course &&
    courseLabel.checkVisibility({
      opacityProperty: true,
      visibilityProperty: true,
    });
  if (!matchesCourse()) return "请在课程详情页填写完整课程名（至少两个字）";
  if (
    /我教的课.*我听的课|我学的课.*我教的课|我创建的.*我加入的/.test(
      compact(document.body.innerText),
    )
  )
    return "请进入单门课程再开启";
  const url = location.href;
  const expires = Date.now() + 30 * 60 * 1000;
  const session = { active: true, status: "等待本节普通签到" };
  globalThis.campusDueSession = session;
  const host = document.createElement("div");
  host.style.cssText =
    "position:fixed;bottom:14px;right:14px;z-index:2147483647";
  const root = host.attachShadow({ mode: "closed" });
  const panel = document.createElement("div");
  panel.style.cssText =
    "max-width:320px;padding:12px 15px;border-radius:12px;background:#153f39;color:#fff;font:14px/1.6 system-ui;box-shadow:0 4px 20px #0002";
  const caption = document.createElement("div");
  const cancel = document.createElement("button");
  cancel.style.cssText =
    "color:#053c30;background:#e0f7ea;border:0;border-radius:6px;padding:4px 10px;margin-top:7px;cursor:pointer";
  cancel.type = "button";
  cancel.textContent = "停止等待";
  caption.setAttribute("role", "status");
  panel.append(caption, cancel);
  root.append(panel);
  current?.remove?.();
  document.body.append(host);
  session.remove = () => host.remove();
  let tick, feedback;
  function stop(text) {
    clearInterval(tick);
    clearInterval(feedback);
    session.active = false;
    session.status = text;
    caption.textContent = "课期 · " + text;
    cancel.textContent = "关闭";
    window.removeEventListener("pagehide", leave);
  }
  function leave() {
    stop("离开课程页，已停止");
    host.remove();
  }
  session.stop = stop;
  cancel.onclick = () => {
    if (session.active) stop("已停止");
    else {
      clearInterval(feedback);
      host.remove();
    }
  };
  window.addEventListener("pagehide", leave);
  const isVisible = (el) => {
    if (
      !el.isConnected ||
      el.closest(
        "[hidden],[aria-hidden=true],[inert],[disabled],[aria-disabled=true]",
      )
    )
      return false;
    const r = el.getBoundingClientRect();
    if (
      r.width <= 0 ||
      r.height <= 0 ||
      !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })
    )
      return false;
    const point = document.elementFromPoint(
      r.x + r.width / 2,
      r.y + r.height / 2,
    );
    return !!point && el.contains(point);
  };
  const special =
    /二维码|扫码|人脸|识别码|位置签到|定位|地理位置|口令|密码|验证码|手势|拍照|指纹|蓝牙|声波|Wi-?Fi|签退|补签|代签|签名|签到码/i;
  const finished =
    /已签到|签到成功|已结束|停止签到|已过期|已截止|已关闭|未开始|已签过/;
  function scan() {
    if (
      Date.now() >= expires ||
      location.href !== url ||
      !host.isConnected ||
      !matchesCourse()
    )
      return stop("已到时或课程页发生变化，已停止");
    const active =
      document.visibilityState === "visible" && document.hasFocus();
    const mins = Math.ceil((expires - Date.now()) / 60000);
    const status =
      (active ? "等待普通签到" : "页面不在前台，暂停中") +
      " · " +
      mins +
      " 分钟";
    if (session.status !== status) {
      session.status = status;
      caption.textContent = "课期 · " + course + " · " + status;
    }
    if (!active) return;
    const candidates = [];
    for (const el of document.querySelectorAll("button,[role=button],a")) {
      const name = compact(el.innerText || "");
      if (
        !/^(立即签到|一键签到|签到|普通签到|点击签到|签到打卡|扫码签到|位置签到|口令签到|手势签到|人脸签到)$/.test(
          name,
        ) ||
        !isVisible(el)
      )
        continue;
      const region =
        el.closest(
          "dialog,[role=dialog],article,li,section,.v-card,.el-dialog,.sign-card,.attendance-card,.sign-in",
        ) || el.parentElement;
      if (!region || region === document.body) continue;
      const context = compact(region.innerText);
      if (context.length > 420 || finished.test(context)) continue;
      if (
        special.test(context) ||
        region.querySelector(
          "input,textarea,video,canvas,[contenteditable=true]",
        )
      )
        return stop("需要手动验证，请在平台完成");
      if (
        !/普通签到|一键签到|签到进行中|正在签到|签到已开始|签到中|进行中.*签到/.test(
          context,
        )
      )
        continue;
      if (
        el.closest("form,nav,footer,header,[contenteditable=true]") ||
        el.hasAttribute("download")
      )
        continue;
      if (
        el.tagName === "A" &&
        ![
          "",
          "#",
          "javascript:;",
          "javascript:void(0)",
          "javascript:void(0);",
        ].includes(el.getAttribute("href") || "")
      )
        continue;
      candidates.push(el);
    }
    if (candidates.length > 1) return stop("发现多个签到按钮，请自行选择");
    if (candidates.length !== 1) return;
    const button = candidates[0];
    const before = new Set(
      [
        ...document.querySelectorAll(
          "[role=status], [role=alert], .el-message, .v-snack, button, [role=button]",
        ),
      ].filter((el) => /签到成功|已签到/.test(el.innerText)),
    );
    stop("已点击一次，请核对平台结果");
    button.click();
    const end = Date.now() + 8000;
    feedback = setInterval(() => {
      if (Date.now() >= end || location.href !== url) {
        clearInterval(feedback);
        return;
      }
      for (const el of document.querySelectorAll(
        "[role=status], [role=alert], .el-message, .v-snack, button, [role=button]",
      )) {
        if (
          !before.has(el) &&
          isVisible(el) &&
          /^(签到成功|已签到)[！!。]?$/.test(el.innerText.trim())
        )
          return stop("页面已显示签到成功");
      }
    }, 400);
  }
  tick = setInterval(scan, 1000);
  return session.status;
}
