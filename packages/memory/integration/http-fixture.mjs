import { once } from "node:events";
import { AccessContext, BestMemory, SpaceRef } from "best-memory";
import { createMemoryServer } from "best-memory/server";

const app = await new BestMemory().start();
const server = createMemoryServer(app, {
  async resolveAccess(token) {
    if (!["alice", "bob"].includes(token)) return;
    const space = new SpaceRef(token, "inbox");
    return new AccessContext(token, "agent", [space], [space]);
  },
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
console.log(server.address().port);
process.stdin.resume();
await once(process.stdin, "end");
await new Promise((resolve) => server.close(resolve));
await app.close();
