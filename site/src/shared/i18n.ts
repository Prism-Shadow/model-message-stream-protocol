// The two languages of the site. English pages live at /, Chinese pages at /zh/; a visitor's
// stored preference or system language picks one on load (see Base.astro).

export type Locale = "en" | "zh";

export const LOCALES: Locale[] = ["en", "zh"];

// the same path in the other language
export function localePath(locale: Locale, path: string): string {
  return locale === "zh" ? `/zh${path}` : path;
}

export function localeOf(pathname: string): Locale {
  return pathname === "/zh" || pathname.startsWith("/zh/") ? "zh" : "en";
}

export function stripLocale(pathname: string): string {
  return pathname.replace(/^\/zh(?=\/|$)/, "") || "/";
}

export const STRINGS = {
  en: {
    htmlLang: "en",
    siteTitle: "MMSP: Model Message Stream Protocol",
    description:
      "Integrate every model the same way. MMSP is one message format and one streaming grammar for every model provider, in Python and TypeScript.",
    nav: {
      overview: "Overview",
      docs: "Docs",
      rfc: "RFCs",
      models: "Model Index",
      status: "Model Status",
      changelog: "Changelog",
      github: "GitHub",
    },
    theme: { label: "Theme", light: "Light", dark: "Dark", system: "Follow system" },
    lang: { label: "Language", en: "English", zh: "中文", switch: "Switch to 中文" },
    docs: {
      title: "Documentation",
      onThisPage: "On this page",
      previous: "Previous",
      next: "Next",
      edit: "Edit this page on GitHub",
      copy: "Copy Markdown",
      copied: "Copied",
      copyFailed: "Copy failed",
      markdown: "Open as Markdown",
    },
    search: { label: "Search", placeholder: "Search", noMatch: "No match.", close: "Close", keys: { move: "Move", open: "Open", close: "Close" } },
    changelog: {
      title: "Changelog",
      description:
        "One line per release. Each links to the release's entries in the repository, where every change records what it did and, when it breaks something, how to migrate.",
    },
    models: {
      title: "Model Index",
      description:
        "Every model MMSP supports: who serves it, its price, its latency and throughput today, and the code that calls it.",
      models: "{n} models",
      providers: "{n} providers",
      search: "Search models",
      noMatch: "No model matches.",
      currency: "Currency",
      perMillion: "per 1M tokens",
      json: "The catalog as JSON",
      columns: {
        model: "Model",
        provider: "Provider",
        modalities: "Modalities",
        context: "Context",
        cached: "Cached",
        input: "Input",
        output: "Output",
        latency: "Latency",
        throughput: "Throughput",
      },
      modality: { Text: "Text", Image: "Image", Video: "Video", Audio: "Audio", Embed: "Embedding", Web: "Web", in: "In", out: "Out" },
      // a price set's modalities, as a price's tooltip and the kit list them; a call is priced per call
      price: { text: "text", image: "image", video: "video", audio: "audio", tool: "per call" },
      // the tag before a column's figure where the set has no text price
      priceTag: { image: "img", video: "video", audio: "audio", tool: "call" },
      kit: { show: "Code for {model}", copied: "Copied", copyFailed: "Copy failed", server: "Server", run: "Run it", close: "Close", code: "Code", page: "Open {model} on {provider}", copyCode: "Copy code", copyAgent: "Copy for agent", agentHint: "A prompt an AI agent can follow to wire this model into a project" },
      status: { up: "Up", degraded: "Degraded", down: "Down", nokey: "No key", none: "Not probed", tps: "tok/s" },
    },
    status: {
      title: "Model Status",
      description:
        "A daily probe of the model channels MMSP watches: availability, time to first token, tokens per second, and what the probe costs.",
      // the worst status of the probed channels names the page; a channel without a key is left out
      overall: {
        up: "All systems normal",
        degraded: "Degraded performance",
        down: "Partial outage",
        allDown: "Major outage",
        nokey: "No keys configured",
        none: "No probe has run yet",
      },
      lastProbe: "Last probe",
      // expected, not promised: GitHub may start a scheduled run late
      nextProbe: "Next probe (expected)",
      cost: "Probe cost this month",
      run: "{n} run",
      runs: "{n} runs",
      ttft: "TTFT",
      tps: "TPS",
      tpsUnit: "tokens per second",
      uptime: "Uptime over the days probed",
      uptimeShare: "{share} uptime",
      rangeLabel: "Days shown",
      earlier: "Earlier",
      later: "Later",
      range: { 7: "7d", 30: "30d", 90: "90d" },
      samples: "{ok} of {n} answered",
      trigger: "Run a check now",
      triggerNote: "Opens the workflow on GitHub; only repository members can run it. This page refreshes when the result lands.",
      waiting: "Waiting for the result: checked every minute, for up to 30 minutes.",
      running: "Running on GitHub…",
      updated: "Updated.",
      failed: "The check failed; see the run on GitHub.",
      waitedOut: "No new result in 30 minutes; reload the page later.",
    },
    footer: {
      license: "MMSP is open source under the Apache License 2.0, by Prism Shadow.",
      licenseLink: "License",
    },
    player: {
      label: "Recorded streams",
      pause: "Pause",
      play: "Play",
      input: "Just one codebase",
      events: "Streamed events",
      message: "Parsed message",
      nothing: "Nothing yet.",
      running: "The response is still running.",
      streaming: "still streaming",
      finish: "finish_reason",
      usage: "usage_metadata",
      tokens: "tokens",
      cached: "cached",
      prompt: "prompt",
      thoughts: "thoughts",
      response: "response",
    },
  },
  zh: {
    htmlLang: "zh-CN",
    siteTitle: "MMSP：Model Message Stream Protocol",
    description: "用同一种方式接入所有模型，减轻开发者接入不同模型的心智负担。MMSP 为所有模型服务商提供统一的消息格式和流式语法，支持 Python 与 TypeScript。",
    nav: {
      overview: "概览",
      docs: "文档",
      rfc: "RFCs",
      models: "模型索引",
      status: "模型监测",
      changelog: "更新日志",
      github: "GitHub",
    },
    theme: { label: "主题", light: "亮色", dark: "暗色", system: "跟随系统" },
    lang: { label: "语言", en: "English", zh: "中文", switch: "切换到 English" },
    docs: {
      title: "文档",
      onThisPage: "本页目录",
      previous: "上一页",
      next: "下一页",
      edit: "在 GitHub 上编辑本页",
      copy: "复制 Markdown",
      copied: "已复制",
      copyFailed: "复制失败",
      markdown: "以 Markdown 打开",
    },
    search: { label: "搜索", placeholder: "搜索", noMatch: "没有匹配的内容。", close: "关闭", keys: { move: "移动", open: "打开", close: "关闭" } },
    changelog: {
      title: "更新日志",
      description: "每个版本一行，链接到仓库中该版本的变更条目。每条变更都记录具体改动，如果是破坏性变更，还会说明迁移方法。",
    },
    models: {
      title: "模型索引",
      description: "MMSP 支持的所有模型：由谁提供、价格多少、此刻的延迟与吞吐，以及调用它的代码。",
      models: "{n} 个模型",
      providers: "{n} 个服务商",
      search: "搜索模型",
      noMatch: "没有匹配的模型。",
      currency: "货币",
      perMillion: "每百万 tokens",
      json: "JSON 格式的模型目录",
      columns: {
        model: "模型",
        provider: "服务商",
        modalities: "模态",
        context: "上下文",
        cached: "缓存",
        input: "输入",
        output: "输出",
        latency: "延迟",
        throughput: "吞吐",
      },
      modality: { Text: "文本", Image: "图像", Video: "视频", Audio: "音频", Embed: "向量", Web: "网页", in: "输入", out: "输出" },
      price: { text: "文本", image: "图像", video: "视频", audio: "音频", tool: "每次调用" },
      priceTag: { image: "图", video: "视频", audio: "音频", tool: "次" },
      kit: { show: "{model} 的调用代码", copied: "已复制", copyFailed: "复制失败", server: "服务端", run: "运行", close: "关闭", code: "代码", page: "在 {provider} 打开 {model}", copyCode: "复制代码", copyAgent: "复制给 Agent", agentHint: "可直接发给 AI Agent 的提示词，让它把这个模型接入项目" },
      status: { up: "正常", degraded: "降级", down: "故障", nokey: "无密钥", none: "未探测", tps: "tok/s" },
    },
    status: {
      title: "模型监测",
      description: "每天探测 MMSP 关注的模型渠道：是否可用、首 token 延迟、每秒 token 数，以及探测本身的花费。",
      overall: {
        up: "全部正常",
        degraded: "性能降级",
        down: "部分故障",
        allDown: "全面故障",
        nokey: "未配置密钥",
        none: "尚未运行过探测",
      },
      lastProbe: "上次探测",
      nextProbe: "下次探测（预计）",
      cost: "本月探测费用",
      run: "{n} 次",
      runs: "{n} 次",
      ttft: "TTFT",
      tps: "TPS",
      tpsUnit: "每秒 token 数",
      uptime: "已探测天数中的可用比例",
      uptimeShare: "可用率 {share}",
      rangeLabel: "显示天数",
      earlier: "更早",
      later: "更晚",
      range: { 7: "7 天", 30: "30 天", 90: "90 天" },
      samples: "{n} 次采样中 {ok} 次应答",
      trigger: "立即检测一次",
      triggerNote: "在 GitHub 上打开该工作流，仅仓库成员可运行；结果提交后本页自动刷新。",
      waiting: "等待检测结果：每分钟查看一次，最多 30 分钟。",
      running: "检测正在 GitHub 上运行…",
      updated: "已更新。",
      failed: "检测失败，请到 GitHub 查看这次运行。",
      waitedOut: "30 分钟内没有新结果，请稍后刷新页面。",
    },
    footer: {
      license: "MMSP 由 Prism Shadow 开源，采用 Apache License 2.0 许可证。",
      licenseLink: "许可证",
    },
    player: {
      label: "录制的流",
      pause: "暂停",
      play: "播放",
      input: "只需要一份代码",
      events: "流式事件传输",
      message: "消息解析结果",
      nothing: "暂无内容。",
      running: "响应仍在生成中。",
      streaming: "流式输出中",
      finish: "finish_reason",
      usage: "usage_metadata",
      tokens: "tokens",
      cached: "缓存",
      prompt: "提示词",
      thoughts: "思考",
      response: "回复",
    },
  },
} as const;

export type Strings = (typeof STRINGS)[Locale];
