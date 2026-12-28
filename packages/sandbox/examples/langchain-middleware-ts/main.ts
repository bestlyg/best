import assert from "node:assert/strict";
import {
  createAgent,
  createMiddleware,
  AIMessage,
  ToolMessage,
} from "langchain";
import type { BaseMessage } from "@langchain/core/messages";
import { tool } from "@langchain/core/tools";
import { z } from "zod";
import {
  BaseChatModel,
  type BindToolsInput,
} from "@langchain/core/language_models/chat_models";
import { Sandbox } from "best-sandbox";
import { MemoryVolume, VolumeCapabilities } from "best-vfs";

const prompt = "Preserve this instruction";
const schema = z.strictObject({ command: z.string().min(1) });

class OfflineModel extends BaseChatModel {
  _llmType() {
    return "offline";
  }
  bindTools(tools: BindToolsInput[]) {
    assert.deepEqual(
      tools.map((t) => ("name" in t ? t.name : undefined)),
      ["bash"],
    );
    assert.ok("schema" in tools[0] && tools[0].schema === schema);
    return this;
  }
  async _generate(messages: BaseMessage[]) {
    assert.equal(messages[0].text, prompt);
    const commands = [
      "echo 21 > workspace/value",
      "echo $((2 * $(cat workspace/value)))",
    ];
    const index = messages.filter((m) => ToolMessage.isInstance(m)).length;
    const message =
      index < commands.length
        ? new AIMessage({
            content: "",
            tool_calls: [
              {
                type: "tool_call",
                id: "step-" + index,
                name: "bash",
                args: { command: commands[index] },
              },
            ],
          })
        : new AIMessage("Done");
    return { generations: [{ text: message.text, message }] };
  }
}

const seen: string[] = [];
const audit = createMiddleware({
  name: "Audit",
  async wrapToolCall(request, handler) {
    seen.push(request.toolCall.name);
    return handler(request);
  },
});
const box = Sandbox.create();
const session = await box.spawn({
  mounts: {
    "/workspace": new MemoryVolume(
      {},
      { capabilities: VolumeCapabilities.readWrite() },
    ),
  },
});
try {
  const execute = session.bindRuntime("bash", { timeout: 10 });
  const bash = tool(
    async ({ command }, config) => {
      const result = await execute(command, { signal: config.signal });
      if (result.exitCode)
        throw Error(result.stderr || "Exit " + result.exitCode);
      return result.stdout;
    },
    {
      name: "bash",
      description: "Run a shell command and return its output.",
      schema,
    },
  );
  const agent = createAgent({
    model: new OfflineModel({}),
    tools: [bash],
    systemPrompt: prompt,
    middleware: [audit],
  });
  const result = await agent.invoke({
    messages: [{ role: "user", content: "Double 21" }],
  });
  const outputs = result.messages
    .filter((m) => ToolMessage.isInstance(m))
    .map((m) => m.text);
  assert.deepEqual(seen, ["bash", "bash"]);
  assert.deepEqual(outputs, ["", "42\n"]);
  assert.equal(await session.vfs.readFile("/workspace/value"), "21\n");
  console.log("LangChain middleware", outputs[1].trim());
} finally {
  await session.close();
  await box.close();
}
