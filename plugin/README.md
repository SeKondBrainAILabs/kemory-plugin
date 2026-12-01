# Kemory plugin (directory edition)

Persistent, cross-session memory for Claude through Kemory.

This is the edition listed in Claude's plugin directory. It contains:

- the hosted **Kemory MCP server** at `https://api.sekondbrain.ai/mcp/v1`,
  which you sign in to with your SeKondBrain account over OAuth from `/mcp`
- a **`kemory` skill** on how to recall, rate, store and phrase memories so
  semantic search can find them again
- a **`kemory-setup` skill** for connecting and troubleshooting

It runs nothing on your machine: no hooks, no scripts and no local server.

## The full plugin

The full plugin adds hooks that load your memory context at session start,
recall on each prompt, remind Claude to rate what it used, and capture
sessions. It installs from the GitHub marketplace:

```
/plugin install kemory --marketplace SeKondBrainAILabs/kemory-plugin
```

See https://github.com/SeKondBrainAILabs/kemory-plugin for the other hosts.
Do not install both: you would get every Kemory tool twice.

## Privacy

The MCP server reads and writes your SeKondBrain account only, through the
tools Claude calls. See the privacy policy at
<https://docs.sekondbrain.ai/legal/privacy/>.

## License

Apache-2.0
