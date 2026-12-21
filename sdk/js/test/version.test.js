// This check can run without a simulator or an installed Python kit.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

test("the package is the wheel's version", () => {
  const pkg = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8"));
  const wheel = readFileSync(new URL("../../python/src/pai/_version.py", import.meta.url), "utf8").match(/^__version__ = "([^"]+)"$/m)[1];
  const readme = readFileSync(new URL("../README.md", import.meta.url), "utf8");
  // The install pages stay on the published builds during candidate testing. PyPI and npm publish
  // separately: npm's page names its own newest version, never one newer than PyPI's.
  const guide = readFileSync(new URL("../../README.md", import.meta.url), "utf8");
  const published = guide.match(/physical-ai-sdk==(0\.1\.\d+(?:rc\d+)?)/)[1];
  const lines = readme.split("\n");
  const start = `npm install ${pkg.name}@`;
  const version = lines.find((line) => line.startsWith(start))?.slice(start.length);
  const order = (text) => {
    const [, patch, rc] = /^0\.1\.(\d+)(?:-?rc\.?(\d+))?$/.exec(text);
    return Number(patch) * 1000 + Number(rc ?? 999);
  };
  assert.ok(order(version) <= order(published), `npm ${version} is newer than PyPI's ${published}`);
  const tarball = pkg.name.slice(1).replace("/", "-") + "-" + version + ".tgz";
  assert.ok(lines.includes(`npm install ./${tarball}`));
  if (published !== wheel) {
    const log = readFileSync(new URL("../../CHANGELOG.md", import.meta.url), "utf8");
    assert.ok(log.includes(`## ${wheel} · not released`));
  }
  // PEP 440 spells a release candidate 1.2.3rc1, npm spells it 1.2.3-rc.1; a development build
  // 1.2.3rc2.dev0 is 1.2.3-rc.2.dev.0 (1.2.4.dev0 is 1.2.4-dev.0).
  const [, base, rc, dev] = /^(\d+\.\d+\.\d+)(?:rc(\d+))?(?:\.dev(\d+))?$/.exec(wheel);
  const tags = [...(rc === undefined ? [] : [`rc.${rc}`]), ...(dev === undefined ? [] : [`dev.${dev}`])];
  assert.equal(pkg.version, base + (tags.length ? "-" + tags.join(".") : ""));
});
