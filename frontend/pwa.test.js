import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { VALID_SETTINGS_TABS } from "./src/components/settings/settingsAccess";

const read = (file) => readFileSync(new URL(file, import.meta.url), "utf8");
const manifest = JSON.parse(read("./public/manifest.webmanifest"));

describe("installed app", () => {
  it("ships every local icon and precached file", () => {
    const precache = read("./public/sw.js").match(/const PRECACHE_URLS = \[([\s\S]*?)\];/)[1];
    const files = [
      ...manifest.icons,
      ...manifest.shortcuts.flatMap((shortcut) => shortcut.icons),
    ].map((icon) => icon.src);
    for (const match of precache.matchAll(/"(\/[^"]*)"/g)) files.push(match[1]);
    for (const html of [read("./index.html"), read("./public/offline.html")]) {
      for (const match of html.matchAll(/(?:src|href)="(\/[^"]+\.(?:png|svg|webmanifest))"/g)) {
        files.push(match[1]);
      }
    }
    for (const path of new Set(files)) {
      if (path === "/" || path === "/index.html") continue;
      expect(existsSync(new URL("./public" + path, import.meta.url)), path).toBe(true);
    }
  });

  it("launches only pages that the router and settings gate recognize", () => {
    const routes = new Set([...read("./src/App.tsx").matchAll(/<Route path="([^"]+)"/g)].map((m) => m[1]));
    if (routes.has("/settings/:tab")) {
      for (const tab of VALID_SETTINGS_TABS) routes.add("/settings/" + tab);
    }
    for (const path of [manifest.start_url, ...manifest.shortcuts.map((shortcut) => shortcut.url)]) {
      expect(routes.has(path), path).toBe(true);
    }
  });
});
