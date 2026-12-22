// Keep bridge calls on the caller's connection. Only local files and the
// named robot registry need an installed Python kit.
import { RobotError, ServiceError, Timeout } from "./errors.js";

async function runLocal(command, args) {
  if (!globalThis.process?.versions?.node) throw new RobotError("This operation requires Node and the Python SDK.");
  const { execFile } = await import("node:child_process");
  const { promisify } = await import("node:util");
  try {
    const { stdout } = await promisify(execFile)(command, args, { maxBuffer: 10 * 1024 * 1024 });
    return JSON.parse(stdout);
  } catch (cause) {
    let message;
    try { message = JSON.parse(cause.stdout).error; } catch { /* no CLI output */ }
    throw new RobotError(message || cause.stderr?.trim() || `Cannot run ${command}. Install the Python SDK and check PAI_PYTHON.`, { cause });
  }
}

function registry(action, ...names) {
  for (const name of names) {
    if (typeof name !== "string" || !/^[a-z0-9][a-z0-9-]{0,62}$/i.test(name)) {
      throw new TypeError("Use a robot name or model.");
    }
  }
  const python = globalThis.process?.env?.PAI_PYTHON;
  return runLocal(python || "pai", [...(python ? ["-m", "pai"] : []), "robot", action, ...names, "--json"]);
}

export const robot = {
  ls: () => registry("ls"),
  new: (model, name) => registry("new", model, ...(name === undefined ? [] : [name])),
  use: (name) => registry("use", name),
  info: (name) => registry("info", ...(name === undefined ? [] : [name])),
};

// Reuse the kit's file selection, size limits and symlink checks. Pass user
// paths as arguments only. -I keeps a folder's pai.py out of the import path.
const packer = `
import sys, json
from pai import client, skills
kind, path, entry = sys.argv[1:]
if kind == "skill":
    name, files, _ = skills.skill_files(path)
    print(json.dumps(dict(name=name, files=files)))
else:
    files, entry, _ = client.app_files(path, entry or None)
    print(json.dumps(dict(name=client.app_name(path), entry=entry, files=files)))
`;
function pack(kind, path, entry = "") {
  if (typeof path !== "string" || !path) throw new TypeError("Provide a path.");
  const proc = globalThis.process;
  return runLocal(proc?.env?.PAI_PYTHON || (proc?.platform === "win32" ? "python" : "python3"),
    ["-I", "-c", packer, kind, path, entry]);
}

export function programs(connection) {
  return {
    async deploy(path, { name, entry, always = false, timeout = 60 } = {}) {
      const link = connection();
      const request = await pack("program", path, entry);
      if (name !== undefined) request.name = name.replaceAll("_", "-");
      if (!/^[a-z0-9-]{1,32}$/.test(request.name)) throw new TypeError("Invalid program name");
      if (always) request.restart = "always";
      const deployed = await link.call("apps/deploy", request, { timeout });
      const started = deployed.started != null || ["starting", "running", "stopping", "restarting", "finished"].includes(deployed.state)
        ? deployed : await link.call("apps/start", { name: request.name }, { timeout });
      return { name: request.name, entry: request.entry, deployed, started };
    },
    ls: () => connection().call("apps/list"),
    start: (name) => connection().call("apps/start", { name }),
    stop: (name) => connection().call("apps/stop", { name }),
    rm: (name) => connection().call("apps/remove", { name }),
    async *logs(name, { follow = false, timeout } = {}) {
      const link = connection();
      const stream = follow ? link.listen(`apps/${name}/log`, { timeout }) : null;
      try {
        const { lines } = await link.call("apps/logs", { name });
        for (const line of lines) yield line;
        if (stream) yield* stream;
      } finally { stream?.close(); }
    },
  };
}

export function skills(connection) {
  async function request(op, body, key) {
    const requestBody = await body;
    const link = connection();
    const response = await link.call("skills/" + op, requestBody, { timeout: 60 });
    if (!key) return response;
    if (!response.ok) throw new ServiceError(response.error || "Skill request failed");
    return response[key];
  }
  return {
    check: (path) => request("check", pack("skill", path)),
    deploy: (path) => request("push", pack("skill", path), "skill"),
    ls: () => request("list", {}, "skills"),
    rm: (name) => request("remove", { name }, "said"),
  };
}

export async function motion(link, request, { source, priority, wait = true, timeout = 30 } = {}) {
  const name = request.gesture ?? request.move.name;
  const stream = wait ? link.listen("body/gesture", { seconds: timeout }) : null;
  try {
    const result = await link.call("body/mood", { ...request, source, priority }, { timeout });
    if (!wait) return result;
    let began = false;
    for await (const event of stream) {
      if (event.name !== name || (source && event.source && source !== event.source)) continue;
      if (event.state === "dropped") throw new ServiceError(event.why || `The robot dropped ${name}`);
      if (event.state === "began") began = true;
      if (began && event.state === "over") return event;
    }
    throw new Timeout(`No completion for ${name} within ${timeout} seconds`);
  } finally { stream?.close(); }
}

export function move(link, frames, { name = "program", stepMs = 600, ...options } = {}) {
  if (!Array.isArray(frames) || !Number.isInteger(stepMs) || stepMs < 40 || stepMs > 1000 ||
      (frames.length - 1) * stepMs < 1500 || (frames.length - 1) * stepMs > 10000) {
    throw new TypeError("Use 40–1000 ms steps and a total duration of 1.5–10 seconds.");
  }
  const counts = frames.map((row, i) => {
    if (!Array.isArray(row) || row.length !== 5 || !row.every(Number.isFinite)) throw new TypeError("Use five joint angles in degrees per frame.");
    if ((i === 0 || i === frames.length - 1) && row.some(x => x !== 0)) throw new TypeError("Start and end standing.");
    return row.map((x, j) => Math.round(x * (j === 0 ? -1 : 1) * 4096 / 360));
  });
  return motion(link, { move: { name, step_ms: stepMs, frames: counts } }, options);
}
