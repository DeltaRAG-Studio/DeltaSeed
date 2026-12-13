import { isZhLocale, type Locale } from "@/i18n";

interface ApiPromptExample {
  scope: string;
  method: string;
  path: string;
  curl: string;
}

const callRules = {
  zh: [
    "你正在为用户调用 StackSprout HTTP API。使用下列真实路径、请求体和作用域，按用户的目标选择所需的最少权限。",
    "把工作区 API Key 放在运行环境的 STACKSPROUT_API_KEY 中，用 Authorization: Bearer 发送。示例只含环境变量占位符。不要把密钥写入聊天回复、代码或日志，也不要把它发给其他服务。",
    "一个密钥只属于一个工作区，且每个作用域都必须显式授予。密钥只能读取该工作区拥有的数据；chat:use 还需要部署方挂载了可选的 AI 模块，否则该路径返回 404。",
    "参数与响应契约以实例的 OpenAPI 为准。JSON 用 application/json；查询字符串参数应 URL 编码。",
    "用量汇总读取 by_source、by_model、by_user 和 by_day；scope=workspace 需要管理员，成员固定为 scope=me。",
    "401 检查认证，403 检查密钥作用域和工作区归属，404 检查路径或资源（也可能是模块未挂载），422 检查参数。解析响应中的 detail。执行写入或删除前确认用户已授权，重复提交前核对上一次是否成功。",
    "如果使用者在另一台机器上，请先确认下面的实例地址可从其运行环境访问，再发起调用。",
  ],
  en: [
    "You are calling the StackSprout HTTP API for the user. Use the actual routes, bodies, and scopes below and choose the least privilege needed for the task.",
    "Store the workspace key in the STACKSPROUT_API_KEY environment variable and send it as Authorization: Bearer. The examples use a placeholder. Keep the key out of replies, source code, logs, and requests to other services.",
    "A key belongs to exactly one workspace and every scope must be granted explicitly. It can only read what that workspace owns; chat:use additionally requires the optional AI module to be mounted, otherwise those routes answer 404.",
    "Use the instance's OpenAPI schema for parameter and response contracts. Use application/json for JSON and URL-encode query parameters.",
    "Usage summaries expose by_source, by_model, by_user and by_day; scope=workspace needs an administrator, members are pinned to scope=me.",
    "For 401 check authentication, for 403 check key scope and workspace ownership, for 404 check the route or resource (it may also mean a module is not mounted), and for 422 check request validation. Read the response detail. Confirm user authorization before writes or deletes, and check whether the last request succeeded before retrying a mutation.",
    "If running on a different machine, verify that the instance address below is reachable from that environment before calling it.",
  ],
} satisfies Record<"zh" | "en", string[]>;

export function buildApiUsagePrompt(locale: Locale, origin: string, examples: ApiPromptExample[]) {
  const bucket = isZhLocale(locale) ? "zh" : "en";
  const intro = bucket === "zh"
    ? ["# StackSprout API 调用说明", "实例地址", "接口规范", "调用示例（请按任务替换示例参数）"]
    : ["# StackSprout API calling guide", "Base URL", "OpenAPI schema", "Examples (substitute task-specific values)"];
  const [heading, baseLabel, schemaLabel, examplesLabel] = intro;
  return [
    heading,
    ...callRules[bucket],
    baseLabel + " " + origin + "\n" + schemaLabel + " " + origin + "/openapi.json",
    "## " + examplesLabel,
    ...examples.map(({ method, path, scope, curl }) => [
      "### " + method + " " + path + (scope ? " (" + scope + ")" : ""),
      "```bash",
      curl,
      "```",
    ].join("\n")),
  ].join("\n\n");
}
