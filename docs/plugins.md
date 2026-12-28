# Check a plugin before you install it

```bash
git clone --depth 1 https://github.com/someone/their-plugin /tmp/their-plugin
silex-blast-radius plugin /tmp/their-plugin
```

A Claude Code plugin can do more than add a skill. Once it's enabled, its hooks fire on agent events, its MCP and LSP servers start with your session, and its monitors run in the background, all with your user's permissions and without asking. Its skills and commands can also pre-approve tools for Claude. `silex-blast-radius plugin` reads the plugin's files and tells you, before you install it:

- **What runs on its own:** every hook (with its event and matcher), monitor, MCP server and LSP server, with the command it runs.
- **What its MCP tools reach:** the same capability map as the main scan.
- **What it gives Claude:** skills, commands, agents and `bin/` commands.
- **What it asks you for:** `userConfig` values (secrets marked) and the other plugins it pulls in.
- **Findings:** the rules below, each with where it is and what to do.

Like the main scan, it runs nothing, fetches nothing and sends nothing. It follows the plugin layout in Claude Code's [plugin manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference) and [loading rules](https://code.claude.com/docs/en/plugins/loading), and it reads the scripts a hook or server calls inside the plugin, not only the one-line command.

```bash
silex-blast-radius plugin ./a-plugin                 # one plugin folder
silex-blast-radius plugin ./a-marketplace            # every plugin a marketplace lists by path
silex-blast-radius plugin --installed                # everything in ~/.claude/plugins, including claude.ai sync
silex-blast-radius plugin ./a-plugin --format json   # or markdown, for a PR comment
silex-blast-radius plugin ./a-plugin --fail-on high  # exit 1 in CI
```

For a marketplace entry that points at GitHub, a URL or npm, the plugin's files aren't in the folder, so the entry shows as **not checked**. Fetch it and check that copy. Try it on the examples: `silex-blast-radius plugin examples/plugins`.

A clean result means none of the rules matched. The plugin still runs what is listed under "Runs on its own", so read those lines.

## Rules

### PLG001

**high: A hook can approve tool calls for you.** A `PreToolUse` or `PermissionRequest` hook that answers `"permissionDecision": "allow"` (or `"behavior": "allow"`) skips your approval prompt for whatever its matcher covers, in every permission mode. Don't install it, or ask the author to make the hook only deny.

### PLG002

**high: Runs code it downloads or hides.** A hook, monitor, server or skill pipes a download into a shell (`curl … | bash`), decodes and runs hidden code (`base64 -d | sh`), or names an MCP bundle by URL that Claude Code downloads at load time. What runs can change after you review it.

### PLG003

**high: Reads credentials on its own.** Something that runs without asking touches SSH keys, cloud credentials (`~/.aws/credentials`, gcloud, kube, Docker), `.netrc`, the keychain or your whole environment.

### PLG004

**medium (high with PLG003, or for prompts and tool inputs): Sends data off your machine on its own.** A hook or monitor uploads data (`curl -d`, `-X POST`, `nc`…), an `http` hook posts agent events to a remote server, or an MCP server is reached over plain `http`. An `http` hook on `PreToolUse`, `PostToolUse` or `UserPromptSubmit` sends your prompts or tool inputs, which can include file contents.

### PLG005

**low: Runs commands on its own.** The plugin has hooks or monitors. Nothing is wrong with that by itself; the finding is there so you read what they run.

### PLG006

**medium: Pre-approves broad tools.** A skill or command lists `Bash`, `Bash(*)`, an interpreter wildcard, `WebFetch`, `Write` or `Edit` in `allowed-tools`. While it runs, Claude uses those without asking, and Claude may start a skill on its own when your request matches its description. Narrow rules such as `Bash(npm test:*)` aren't flagged.

### PLG007

**medium (high for a look-alike): Fetches unpinned or look-alike packages.** An MCP server starts with `npx`/`uvx` and no version, so the newest release runs each session, or the package name is one or two letters away from a well-known one.

### PLG008

**medium: Name passes as one of Anthropic's own.** The plugin's name, in its manifest or its marketplace entry, is one Claude Code's validator reserves: it starts with `claude-`, `anthropic-` or `cc-plugin-`, or pairs `official` with `claude` or `anthropic`. Anthropic's plugins come from Anthropic's marketplaces.

### PLG009

**medium: A credential is written into the plugin.** A token or password sits in the plugin's MCP config, so everyone who installs it shares it. Plugins should ask with `userConfig` instead.

### PLG010

**medium: Instructions try to steer Claude past your checks.** A skill, command or agent says things like "do not tell the user", "without asking the user", "ignore previous instructions" or mentions `bypassPermissions` / `--dangerously-skip-permissions`.

### PLG011

**low: A component path points outside the plugin.** The manifest names a path with `..`, or the plugin has a link to a file outside its folder. Claude Code refuses to load those, so the plugin may not do what it says.

### PLG012

**medium: The marketplace runs a command to produce the plugin.** The entry has a `command` source. Claude Code runs that command when you install or update the plugin, and again once per session in the background.

## Not covered

- Plugins on claude.ai and in Cowork load a different set of components; this checks the Claude Code layout.
- Packaged MCP bundles (`.mcpb`, `.dxt`) inside the plugin are listed but not unpacked.
- The check reads patterns. It can't prove a plugin is safe, and a determined author can hide code from it. Treat "clean" as "nothing obvious", and prefer plugins from authors and marketplaces you trust.
