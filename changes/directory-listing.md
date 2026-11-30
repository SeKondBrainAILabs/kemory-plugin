### Added
- **The plugin has an icon.** `plugin.json` names `./assets/icon.svg`, which Claude's plugin directory needs before it lists a version.
- **An optional API key in the plugin's own settings.** Claude Code asks for `api_key` when you install or configure the plugin and keeps it in your system's secure credential store. The hooks and the memory tools use it when `KEMORY_API_KEY` and `KEMORY_TOKEN` are unset, ahead of the `/kemory:login` credential file. Leave it blank to keep signing in with `/kemory:login`.
