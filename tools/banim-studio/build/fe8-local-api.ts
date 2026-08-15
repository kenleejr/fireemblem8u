import type { IncomingMessage, ServerResponse } from "node:http";
import { access, readdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { parseBanimMotion } from "./parse-banim-motion";

const repositoryRoot = fileURLToPath(new URL("../../../", import.meta.url));
const battleGraphicsRoot = path.join(repositoryRoot, "graphics", "banim");
const unitIconRoot = path.join(repositoryRoot, "graphics", "unit_icon");
const battleMotionRoot = path.join(repositoryRoot, "banim");
const maximumWriteSize = 2 * 1024 * 1024;

function safePath(relativePath: string) {
  const normalized = relativePath.replaceAll("\\", "/").replace(/^\/+/, "");
  const resolved = path.resolve(battleGraphicsRoot, normalized);
  const insideRoot = resolved === battleGraphicsRoot || resolved.startsWith(`${battleGraphicsRoot}${path.sep}`);
  if (!insideRoot || normalized.includes("\0")) throw new Error("Path is outside graphics/banim.");
  return resolved;
}

function safeUnitIconPath(relativePath: string) {
  const normalized = relativePath.replaceAll("\\", "/").replace(/^\/+/, "");
  const resolved = path.resolve(unitIconRoot, normalized);
  if (!resolved.startsWith(`${unitIconRoot}${path.sep}`) || normalized.includes("\0")) {
    throw new Error("Path is outside graphics/unit_icon.");
  }
  if (!resolved.endsWith(".png")) throw new Error("Only map-sprite PNG files can be read.");
  return resolved;
}

function isEditableAsset(filePath: string) {
  return filePath.endsWith(".png") || filePath.endsWith(".agbpal");
}

function json(response: ServerResponse, status: number, value: unknown) {
  response.statusCode = status;
  response.setHeader("Content-Type", "application/json");
  response.end(JSON.stringify(value));
}

async function body(request: IncomingMessage) {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of request) {
    const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
    size += buffer.length;
    if (size > maximumWriteSize) throw new Error("Asset is too large.");
    chunks.push(buffer);
  }
  return Buffer.concat(chunks);
}

async function findMotionFile(prefix: string) {
  if (!/^banim_[a-z0-9_]+$/.test(prefix)) throw new Error("Invalid battle-animation name.");
  const tokens = prefix.replace(/^banim_/, "").split("_");
  const candidates = tokens.map((_, index) => `banim_${tokens.slice(index).join("_")}`);
  for (const candidate of candidates) {
    const filePath = path.join(battleMotionRoot, `${candidate}_motion.s`);
    try {
      await access(filePath);
      return { filePath, sourcePrefix: candidate };
    } catch {
      // Character-specific sheets reuse the first matching base motion script.
    }
  }
  throw new Error(`No FE8 motion script was found for ${prefix}.`);
}

async function handleApi(request: IncomingMessage, response: ServerResponse) {
  const url = new URL(request.url ?? "/", "http://localhost");
  const route = url.pathname.replace(/^\/__fe8/, "");
  if (request.method === "GET" && route === "/health") {
    json(response, 200, { connected: true, repository: path.basename(repositoryRoot) });
    return;
  }
  if (request.method === "GET" && route === "/list") {
    const relativePath = url.searchParams.get("path") ?? "";
    if (relativePath !== "" && relativePath !== "character_palette") {
      json(response, 403, { error: "Only battle-animation asset folders can be listed." });
      return;
    }
    const entries = await readdir(safePath(relativePath), { withFileTypes: true });
    json(response, 200, entries.filter((entry) => entry.isDirectory() || isEditableAsset(entry.name)).map((entry) => ({
      kind: entry.isDirectory() ? "directory" : "file", name: entry.name,
    })));
    return;
  }
  if (request.method === "GET" && route === "/animation") {
    const prefix = url.searchParams.get("prefix") ?? "";
    const { filePath, sourcePrefix } = await findMotionFile(prefix);
    json(response, 200, { prefix, sourcePrefix, modes: parseBanimMotion(await readFile(filePath, "utf8")) });
    return;
  }
  if (request.method === "GET" && route === "/map-file") {
    const contents = await readFile(safeUnitIconPath(url.searchParams.get("path") ?? ""));
    response.statusCode = 200;
    response.setHeader("Content-Type", "image/png");
    response.end(contents);
    return;
  }
  if (route === "/file") {
    const relativePath = url.searchParams.get("path") ?? "";
    const filePath = safePath(relativePath);
    if (!isEditableAsset(filePath)) {
      json(response, 403, { error: "Only PNG sheets and AGBPAL palettes are editable." });
      return;
    }
    if (request.method === "GET") {
      const contents = await readFile(filePath);
      response.statusCode = 200;
      response.setHeader("Content-Type", filePath.endsWith(".png") ? "image/png" : "application/octet-stream");
      response.end(contents);
      return;
    }
    if (request.method === "PUT") {
      await writeFile(filePath, await body(request));
      json(response, 200, { saved: relativePath });
      return;
    }
  }
  json(response, 404, { error: "Unknown local FE8 Studio endpoint." });
}

export function fe8LocalApi(): Plugin {
  return {
    name: "fe8-local-asset-api",
    configureServer(server) {
      server.middlewares.use(async (request, response, next) => {
        if (!request.url?.startsWith("/__fe8/")) {
          next();
          return;
        }
        try {
          await handleApi(request, response);
        } catch (error) {
          json(response, 500, { error: error instanceof Error ? error.message : "Unknown local API error." });
        }
      });
    },
  };
}
