import type { MessageKey } from "../../messages";
import { jaAccess } from "./access";
import { jaAccount } from "./account";
import { jaContent } from "./content";
import { jaMeasure } from "./measure";
import { jaPlatform } from "./platform";
import { jaSettings } from "./settings";
import { jaShell } from "./shell";

export const ja = {
  ...jaAccess,
  ...jaShell,
  ...jaSettings,
  ...jaAccount,
  ...jaContent,
  ...jaMeasure,
  ...jaPlatform,
} satisfies Record<MessageKey, string>;
