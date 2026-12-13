import type { MessageKey } from "../../messages";

export const jaSettings = {
  "common.confirmDeleteBtn": "削除",
  "settings.title": "設定",
  "settings.subtitle": "アカウント、アクティブなワークスペース、API キー、プラットフォームメンバーを管理します。",
  "settings.save": "変更を保存",
  "settings.saving": "保存中...",
  "settings.tabUsers": "ユーザー",
  "settings.loadErrorTitle": "システム設定の読み込みに失敗しました",
  "settings.tabProfile": "プロフィール",
  "settings.tabWorkspace": "ワークスペース",
  "settings.tabAbout": "この製品について",
  "settings.tabApi": "API",
  "settings.tabIdentity": "ID",
} satisfies Partial<Record<MessageKey, string>>;
