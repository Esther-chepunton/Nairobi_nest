// End-to-end check: connect a real MCP client and call every tool.
// With no argument it runs the server in-process; pass a URL (e.g. http://localhost:3333/mcp) to test over HTTP.
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";
import { createServer } from "../src/server.js";

const url = process.argv[2];
const client = new Client({ name: "kijiji-smoke", version: "1.0.0" });

if (url) {
  await client.connect(new StreamableHTTPClientTransport(new URL(url)));
} else {
  const [a, b] = InMemoryTransport.createLinkedPair();
  await createServer().connect(a);
  await client.connect(b);
}

const { tools } = await client.listTools();
console.log("tools:", tools.map((t) => t.name).join(", "));

let failed = 0;
async function call(name: string, args: Record<string, unknown>) {
  const res = await client.callTool({ name, arguments: args });
  const text = (res.content as { type: string; text: string }[])[0]?.text ?? "";
  console.log(`\n== ${name} ${JSON.stringify(args)} ${res.isError ? "ERROR" : "ok"}\n${text.slice(0, 700)}`);
  if (res.isError) failed++;
  return text;
}

const search = JSON.parse(await call("search_places", { query: "quiet cafés in Westlands", limit: 3 }));
await call("get_place", { ref: search.places[0].ref });
await call("list_featured_places", { kind: "hidden_gem", limit: 3 });
await call("list_guides", { specialty: "Hiking" });
await call("get_weather", {});
await call("get_place", { ref: "does-not-exist" }).then(() => failed--); // expected to be an error

await client.close();
console.log(failed ? `\n${failed} unexpected failure(s)` : "\nall tools ok");
process.exit(failed ? 1 : 0);
