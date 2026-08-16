import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

async function render() {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  const { default: worker } = await import(workerUrl.href);

  return worker.fetch(
    new Request("http://localhost/", {
      headers: { accept: "text/html" },
    }),
    {
      ASSETS: {
        fetch: async () => new Response("Not found", { status: 404 }),
      },
    },
    {
      waitUntil() {},
      passThroughOnException() {},
    },
  );
}

test("server-renders the FE8 sprite studio shell", async () => {
  const response = await render();
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);

  const html = await response.text();
  assert.match(html, /<title>FE8 Battle Sprite Studio<\/title>/i);
  assert.match(html, /Battle Sprite Studio/);
  assert.match(html, /Reload FE8 files/);
  assert.match(html, /Close combat/);
  assert.match(html, /Ranged distance/);
  assert.doesNotMatch(html, /codex-preview|Your site is taking shape/i);
});

test("keeps the simulator-first palette workflow and FE8-safe local connection", async () => {
  const [page, banim, png, simulator, motionParser, localApi, packageJson] = await Promise.all([
    readFile(new URL("../app/page.tsx", import.meta.url), "utf8"),
    readFile(new URL("../app/banim.ts", import.meta.url), "utf8"),
    readFile(new URL("../app/png.ts", import.meta.url), "utf8"),
    readFile(new URL("../app/simulator.ts", import.meta.url), "utf8"),
    readFile(new URL("../build/parse-banim-motion.ts", import.meta.url), "utf8"),
    readFile(new URL("../build/fe8-local-api.ts", import.meta.url), "utf8"),
    readFile(new URL("../package.json", import.meta.url), "utf8"),
  ]);

  assert.match(page, /\/__fe8\/health/);
  assert.match(page, /Full battle animation simulation/);
  assert.match(page, /Enemy Soldier/);
  assert.match(page, /Close combat/);
  assert.match(page, /Ranged distance/);
  assert.match(page, /White inspection background/);
  assert.match(page, /Previous animation frame/);
  assert.match(page, /Next animation frame/);
  assert.match(page, /ArrowLeft/);
  assert.match(page, /ArrowRight/);
  assert.match(page, /Mute sound effects/);
  assert.match(page, /fe8-studio-muted/);
  assert.match(page, /SFX ·/);
  assert.match(page, /One-tile movement preview/);
  assert.match(page, /Animated Ashen Knight map sprite on one grid tile/);
  assert.match(page, /drawMapSpritePreview/);
  assert.match(page, /Mute sound effects/);
  assert.match(page, /fe8-studio-muted/);
  assert.match(page, /SFX ·/);
  assert.match(page, /Live character palette/);
  assert.match(page, /Save palette/);
  assert.match(page, /filteredPalettes/);
  assert.match(page, /character_palette/);
  assert.match(page, /paletteDirty/);
  assert.doesNotMatch(page, /Paint this pose/);
  assert.doesNotMatch(page, /Advanced packed sheet/);
  assert.match(localApi, /graphics\/banim/);
  assert.match(localApi, /Only PNG sheets and AGBPAL palettes are editable/);
  assert.match(localApi, /Path is outside graphics\/banim/);
  assert.match(localApi, /\/animation/);
  assert.match(localApi, /\/map-file/);
  assert.match(localApi, /graphics\/unit_icon/);
  assert.match(localApi, /Only map-sprite PNG files can be read/);
  assert.match(motionParser, /banim_code_frame/);
  assert.match(motionParser, /banim_code_sound_armor_leap/);
  assert.match(motionParser, /greatsword-impact\.wav/);
  assert.match(motionParser, /banim_code_sound_armor_leap/);
  assert.match(motionParser, /greatsword-impact\.wav/);
  assert.match(motionParser, /banim_code_sound_earth_impact/);
  assert.match(motionParser, /Stone shatter/);
  assert.match(motionParser, /attack_close_critical/);
  assert.match(banim, /Earth Bender/);
  assert.match(banim, /Earth Bender · Stomp & Spin Rock Kick/);
  assert.match(banim, /Air Bender/);
  assert.match(banim, /Air Bender · Air Spiral/);
  assert.match(simulator, /drawSimulationFrame/);
  assert.match(simulator, /drawBattleSimulation/);
  assert.match(simulator, /FE8_BATTLE_ANCHORS/);
  assert.match(simulator, /OBJECT_SIZES/);
  assert.match(simulator, /enemyX/);
  assert.doesNotMatch(simulator, /#ff8a2b/);
  assert.doesNotMatch(simulator, /Math\.PI \* 2 \* ray/);
  assert.match(png, /colorType !== 3/);
  assert.match(png, /encodeIndexedPng/);
  assert.match(png, /writeGbaColor/);
  assert.doesNotMatch(packageJson, /react-loading-skeleton/);
});
