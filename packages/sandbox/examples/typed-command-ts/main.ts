import { Command, Sandbox } from "best-sandbox";
import { z } from "zod";

const quote = new Command("quote", {
  input: z.strictObject({ quantity: z.number().int().min(1).max(10) }),
  output: z.strictObject({ total: z.number().int().nonnegative() }),
  async handler(scope, order) {
    return { total: order.quantity * 21 };
  },
});

const box = Sandbox.create({ commands: [quote] });
try {
  const session = await box.spawn();
  try {
    const result = await session.bash(`quote --quantity 2`);
    if (result.exitCode) throw Error(result.stderr);
    console.log(JSON.parse(result.stdout).total);
    const invalid = await session.bash(`quote --quantity 0`);
    console.log(invalid.exitCode);
  } finally {
    await session.close();
  }
} finally {
  await box.close();
}
