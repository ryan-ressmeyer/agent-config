// In-process model for the Pi PTY regression. No requests or credentials.
import { appendFileSync } from "node:fs";
import {
  createAssistantMessageEventStream,
  type AssistantMessage,
  type ToolCall,
} from "@earendil-works/pi-ai";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const options = [
  { value: "alpha", label: "Alpha choice" },
  { value: "beta", label: "Beta choice" },
];
const askArguments: ToolCall["arguments"] = {
  questions: [
    {
      id: "first",
      header: "First",
      question: "First question marker?",
      options,
    },
    {
      id: "second",
      header: "Second",
      question: "Second question marker?",
      context: Array.from(
        { length: 20 },
        (_, i) => `Second form context line ${i + 1}`,
      ).join("\n"),
      multiSelect: true,
      options,
    },
  ],
};
const cost = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 };

export default function fixture(pi: ExtensionAPI) {
  pi.registerProvider("pi-ask-fixture", {
    api: "pi-ask-fixture",
    baseUrl: "http://127.0.0.1:1",
    apiKey: "local-fixture",
    models: [
      {
        id: "local",
        name: "Local fixture",
        reasoning: false,
        input: ["text"],
        cost,
        contextWindow: 32000,
        maxTokens: 4096,
      },
    ],
    streamSimple(model, context) {
      const stream = createAssistantMessageEventStream();
      const last = context.messages.at(-1);
      const ask =
        last?.role === "user" &&
        (typeof last.content === "string"
          ? last.content === "open test form"
          : last.content.some(
              (block) =>
                block.type === "text" && block.text === "open test form",
            ));
      const text = ask
        ? `Earlier transcript marker\n${Array.from({ length: 25 }, (_, i) => `Earlier line ${i + 1}`).join("\n")}`
        : "Fixture turn complete";
      const message: AssistantMessage = {
        role: "assistant",
        api: model.api,
        provider: model.provider,
        model: model.id,
        timestamp: Date.now(),
        usage: { ...cost, totalTokens: 0, cost: { ...cost, total: 0 } },
        content: [],
        stopReason: ask ? "toolUse" : "stop",
      };
      stream.push({ type: "start", partial: message });
      message.content.push({ type: "text", text });
      stream.push({ type: "text_start", contentIndex: 0, partial: message });
      stream.push({
        type: "text_delta",
        contentIndex: 0,
        delta: text,
        partial: message,
      });
      stream.push({
        type: "text_end",
        contentIndex: 0,
        content: text,
        partial: message,
      });
      if (ask) {
        const toolCall: ToolCall = {
          type: "toolCall",
          id: "ask_fixture_call",
          name: "ask_user_question",
          arguments: askArguments,
        };
        message.content.push(toolCall);
        stream.push({
          type: "toolcall_start",
          contentIndex: 1,
          partial: message,
        });
        stream.push({
          type: "toolcall_end",
          contentIndex: 1,
          toolCall,
          partial: message,
        });
      }
      stream.push({ type: "done", reason: ask ? "toolUse" : "stop", message });
      stream.end();
      return stream;
    },
  });

  pi.on("tool_result", (event, ctx) => {
    if (event.toolName === "ask_user_question") {
      appendFileSync(
        `${ctx.cwd}/ask-result.jsonl`,
        JSON.stringify({ content: event.content, details: event.details }) +
          "\n",
      );
    }
  });

  // Trigger the real agent abort signal without sending Esc to the form.
  pi.on("session_start", (_event, ctx) => {
    ctx.ui.onTerminalInput((data) => {
      if (data !== "\x1c") return;
      ctx.abort();
      return { consume: true };
    });
  });
}
