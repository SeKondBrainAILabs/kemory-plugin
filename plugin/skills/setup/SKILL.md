---
name: kemory-setup
description: Get Kemory connected after installing the plugin, or diagnose it when the kemory_* tools are missing or the Kemory MCP server asks for authentication. Load when the user installs this plugin, asks how to set Kemory up, or reports that Kemory is not working.
---

# Connecting Kemory

This plugin connects Claude to the hosted Kemory MCP server at
`https://api.sekondbrain.ai/mcp/v1`. There is nothing to install and no key to
paste: the user signs in with their SeKondBrain account over OAuth.

## Sign in

Ask the user to open `/mcp`, select the `kemory` server and choose
Authenticate. Claude opens a SeKondBrain sign-in page in the browser. After
they approve it, the `kemory_*` tools appear in the session.

In the Claude apps (web, desktop, mobile), the same sign-in starts from the
connector settings when the plugin is first used.

## When the tools are missing

- **`/mcp` shows kemory as needing authentication**: the sign-in was not
  finished or has expired. Have the user authenticate again from `/mcp`.
- **`/mcp` shows kemory as failed**: the server could not be reached. Ask the
  user to check their network, then retry from `/mcp`.
- **Two Kemory servers in `/mcp`**: the user also added the Kemory connector or
  a hand-written Kemory MCP entry. Every tool then appears twice. Have them
  keep one and disable the other.

## What this edition does not do

This edition holds the MCP server and two skills. It does not inject context
at session start, recall on every prompt, or capture sessions on its own. The
full plugin with those hooks installs from the GitHub marketplace, described
in the repository README at
https://github.com/SeKondBrainAILabs/kemory-plugin.

Without the hooks, follow the `kemory` skill: recall at the start of a task,
rate what you use, store durable facts as they happen, and call
`kemory_consolidate_session` when work concludes.
