// Runs the Vercel handler on a plain Node server, so the HTTP endpoint can be tested locally.
import { createServer } from "node:http";
import handler from "../api/mcp.js";

const port = Number(process.env.PORT) || 3333;

createServer(async (req, res) => {
  if (req.url !== "/mcp" && req.url !== "/api/mcp") {
    res.writeHead(404).end();
    return;
  }
  let raw = "";
  for await (const chunk of req) raw += chunk;
  await handler(Object.assign(req, { body: raw ? JSON.parse(raw) : undefined }), res);
}).listen(port, () => console.log(`Kijiji MCP on http://localhost:${port}/mcp`));
