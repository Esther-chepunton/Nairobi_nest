#!/usr/bin/env node
// Local entry point: run the server over stdio (Claude Desktop, Claude Code).
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { createServer } from "./server.js";

await createServer().connect(new StdioServerTransport());
