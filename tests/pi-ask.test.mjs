// Requires Node, tmux and Pi with fullscreen support. No session or account used.
// PI_ASK_EXTENSION can point at the upstream entry point to reproduce the red test.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { setTimeout as delay } from "node:timers/promises";
import { test } from "node:test";

const local = (path) => fileURLToPath(new URL(path, import.meta.url));
const extension = process.env.PI_ASK_EXTENSION
  ? resolve(process.env.PI_ASK_EXTENSION)
  : local("../pi/extensions/pi-ask/index.ts");
const receiver = /Ask form active/;

function start(t, mode = "fullscreen") {
  const dir = mkdtempSync(join(tmpdir(), "pi-ask-"));
  const tmux = (...args) =>
    execFileSync(
      "tmux",
      ["-S", join(dir, "tmux"), "-f", "/dev/null", ...args],
      { encoding: "utf8" },
    );
  t.after(() => {
    try {
      tmux("kill-server");
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
  tmux(
    "new-session",
    "-d",
    "-x",
    "90",
    "-y",
    "16",
    "-c",
    dir,
    "env",
    "-i",
    `PATH=${process.env.PATH}`,
    `HOME=${dir}`,
    "TERM=tmux-256color",
    "LANG=C.UTF-8",
    `PI_CODING_AGENT_DIR=${join(dir, "agent")}`,
    "PI_SKIP_VERSION_CHECK=1",
    "PI_TELEMETRY=0",
    "pi",
    "--tui-mode",
    mode,
    "--no-session",
    "--no-approve",
    "--no-context-files",
    "--no-extensions",
    "--no-mcp",
    "--no-skills",
    "--no-builtin-tools",
    "--provider",
    "pi-ask-fixture",
    "--model",
    "local",
    "--thinking",
    "off",
    "-e",
    extension,
    "-e",
    local("./pi-ask-fixture.ts"),
  );
  const screen = () => tmux("capture-pane", "-p");
  const keys = (...args) => tmux("send-keys", ...args);
  const text = (value) => keys("-l", value);
  const wheel = (direction, count) => {
    const seq = Buffer.from(`\x1b[<${direction === "up" ? 64 : 65};18;4M`);
    keys(
      "-H",
      ...Array.from({ length: count }, () =>
        Array.from(seq, (byte) => byte.toString(16)),
      ).flat(),
    );
  };
  const wait = async (pattern, description) => {
    for (let i = 0; i < 100; i++) {
      const value = screen();
      if (pattern.test(value)) return value;
      await delay(30);
    }
    assert.match(
      screen(),
      pattern,
      description ?? "Expected terminal content did not appear",
    );
  };
  const open = async () => {
    await wait(/0\.0%\/32k .*\blocal$/m);
    text("open test form");
    keys("Enter");
    await wait(/Other — add your own answer/);
  };
  const result = () =>
    JSON.parse(readFileSync(join(dir, "ask-result.jsonl"), "utf8").trim());
  const checkPrompt = async () => {
    assert.doesNotMatch(screen(), receiver);
    text("editor focus restored");
    await wait(/^editor focus restored$/m);
  };
  return { screen, keys, text, wheel, wait, open, result, checkPrompt };
}

for (const via of ["PageUp", "wheel"]) {
  test(`fullscreen ${via} scrolls the whole form and preserves the pending answer`, async (t) => {
    const pi = start(t);
    await pi.open();
    const scroll = (up, count) =>
      via === "wheel"
        ? pi.wheel(up ? "up" : "down", count)
        : pi.keys(...Array(count).fill(up ? "PageUp" : "PageDown"));
    const top = /Pi can explain its own features/;
    scroll(true, 80);
    const beforeInput = await pi.wait(
      top,
      `${via} should reveal earlier transcript while the form is pending`,
    );
    assert.doesNotMatch(
      beforeInput,
      /First question marker|add your own answer|ask 2 questions/,
      `${via} should move the entire form, not leave it in the dock`,
    );
    scroll(false, 80);
    await pi.wait(/First question marker\?/);
    pi.keys("Enter"); // Confirm first question and advance to the second tab.
    await pi.wait(/Second question marker\?/);
    pi.keys("Space", "Down", "Down", "Enter"); // Keep Alpha and enter Other on the multi-select tab.
    pi.text("unconfirmed draft");
    await pi.wait(/unconfirmed draft/);

    scroll(true, 80);
    const older = await pi.wait(
      top,
      `${via} should scroll the entire form away into earlier transcript`,
    );
    assert.doesNotMatch(
      older,
      /Second form context|Second question marker|unconfirmed draft|add your own answer|ask 2 questions/,
    );
    assert.equal(
      older.split("\n").filter((line) => receiver.test(line)).length,
      1,
    );

    pi.text(" kept"); // A redraw while scrolled back must not jump to the draft.
    await delay(150);
    assert.equal(
      pi.screen(),
      older,
      "Editing off-screen must not snap the transcript to the form",
    );
    scroll(false, 80);
    const returned = await pi.wait(
      /unconfirmed draft kept/,
      `${via} should return to the same Other editor and draft`,
    );
    assert.match(returned, /Your answer:/);
    pi.keys("Enter");
    const review = await pi.wait(/Press Enter to submit/);
    assert.match(review, /Alpha choice; unconfirmed draft kept/);
    pi.keys("Enter");
    const settled = await pi.wait(/Fixture turn complete/);
    assert.match(settled, /Alpha choice; \(wrote\) unconfirmed draft kept/);
    assert.doesNotMatch(settled, /Your answer:|Review your answers/);
    assert.deepEqual(pi.result(), {
      content: [
        {
          type: "text",
          text: 'first: alpha ("Alpha choice")\nsecond: alpha ("Alpha choice"); (wrote) unconfirmed draft kept',
        },
      ],
      details: {
        version: 1,
        status: "submitted",
        answers: [
          { questionId: "first", selectedValues: ["alpha"] },
          {
            questionId: "second",
            selectedValues: ["alpha"],
            customText: "unconfirmed draft kept",
          },
        ],
      },
    });
    await pi.checkPrompt();
  });
}

for (const [key, status, label, content] of [
  ["Escape", "dismissed", "Dismissed", "Cancelled by user."],
  ["C-\\", "aborted", "Aborted", "Cancelled by abort signal."],
]) {
  test(`fullscreen ${status} removes the form and restores the prompt`, async (t) => {
    const pi = start(t);
    await pi.open();
    pi.keys(key);
    const settled = await pi.wait(new RegExp(`^\\s*${label}\\s*$`, "m"));
    assert.doesNotMatch(settled, /Other — add your own answer/);
    assert.deepEqual(pi.result(), {
      content: [{ type: "text", text: content }],
      details: { version: 1, status, answers: [] },
    });
    await pi.checkPrompt();
  });
}

test("regular mode still shows the form in the editor", async (t) => {
  const pi = start(t, "regular");
  await pi.open();
  assert.doesNotMatch(pi.screen(), receiver);
  pi.keys("Escape");
  await pi.wait(/Dismissed/);
  await pi.checkPrompt();
});
