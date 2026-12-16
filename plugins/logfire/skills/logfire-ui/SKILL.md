---
name: logfire-ui
description: Open or return Logfire project pages, live views, trace links, and Explore pages without querying telemetry first. Use this skill when the user asks to "open in Logfire", "show in the live view", "open Explore", "open the UI", "show in Codex", "use the browser", "give me a link", or asks for a Logfire GUI/browser/live-view presentation of a project, time range, service, span, trace, log, or filter. If "show" or "view" wording is ambiguous, ask whether the user wants a UI view or query analysis.
---

# Open Logfire UI

Use this skill for direct Logfire UI, browser, live-view, link, and Explore-page requests.

## User-Facing Progress

Keep progress updates quiet. Do not narrate why this skill was selected, restate routing rules, quote local instructions, explain token scope, or announce routine helper calls. If an update is needed, use one short sentence focused on the action, such as "Opening Logfire with the error filter."

After opening Logfire, do not run or narrate an extra page-state check unless the browser appears stuck, asks for login, or the user explicitly asked you to verify the page.

If the wizard supplied an executable and target, use the [CLI workflow](#get-a-durable-link)
below. The following browser and MCP workflow is for plugins with an existing
connection. Neither route needs a new SDK write token.

## Core Rule

For project-level or aggregate UI requests, open or return Logfire directly by URL.

Do not query telemetry first:
- Do not call `query_run`.
- Do not say you will query Logfire or fetch spans first.

Only query first when the user asks to open a specific unknown item that must be found first, such as "open the slowest trace" or "open the latest error trace".

If the request is ambiguous, such as "show recent errors" or "view logs", ask whether the user wants Logfire opened in the UI or a query analysis in chat. Do not do both unless the user explicitly asks for both.

## Project Discovery

For UI requests without an explicit organization/project, first try to resolve the canonical project URL through Logfire MCP auth/current-project metadata. Use a project-link or current-project helper if the available MCP server exposes one. This is project discovery, not telemetry querying.

If the MCP can resolve exactly one current project, use that project URL. If it cannot resolve a project, resolves multiple candidates, or returns an auth/error state, ask the user for the organization/project or full Logfire project URL.

Do not infer the project URL from `LOGFIRE_BASE_URL`, `LOGFIRE_URL`, exporter config, repository names, or localhost reachability. Env/config values can identify the Logfire platform/API base, but they do not by themselves identify the target organization/project.

## Get a link with MCP

Use the existing MCP connection. If you already have the requested Logfire URL, use it directly.

- For a project or filtered Live View, call `project_logfire_ui_link`. Pass the project name as `project` and the filter as `query`.
  Use `last` for a rolling window or `since` and `until` for fixed bounds.
- For a known trace, call `project_logfire_link` with `project` and `trace_id`.
- For “find the slowest trace and open it”, use the query workflow to find the trace ID first.

For example, to show errors from the last hour, call
`project_logfire_ui_link(project="my-app", query="level='error'", last="1h")`.

Return the link unless the user asks to open it. If they do, use the requested browser.
If you cannot open the page, return the link. Let the user sign in if prompted.

## Get a durable link

Use the trusted CLI (the exact executable that the wizard supplied) and the user's confirmed target,
real organization, and project. The examples use synthetic names:

```bash
logfire --region us --org acme --no-input --output json mcp projects
logfire --region us --org acme --no-input --output json mcp link project --project my-app --query "level='error'"
logfire --region us --org acme --no-input --output json mcp link trace 019c337145729a1f848bfb66cb1c5ad3 --project my-app
```

These guided commands use hosted public MCP and return clean, shareable links.
Parse the JSON result; never infer an organization/project from a repository name,
an exporter endpoint, or `LOGFIRE_BASE_URL`. If discovery leaves several plausible
projects, ask for the intended one. An existing `project current` report can supply
a verified local project's identity and URL without telemetry queries.

Pass supported filters and time bounds through `mcp link project`; consult its
`--help`. For a more specific public tool capability, inspect `mcp tools info`
and `mcp tools schema` first. Do not invent a private link/session endpoint.

Use `--open` only when the user requests the system browser.

## Save images returned by a public tool

When the user requests a screenshot or another image supported by a discovered
tool, inspect its public schema and use `mcp call --save-images DIR` with a new
directory under an existing parent. This flag saves actual MCP image blocks;
it does not capture the browser or add tools absent from the server. Inspect the
returned local paths with the agent's image-reading tool instead of printing
base64. Without the flag, JSON retains the original image data.

Use the same explicit target and machine flags as above. Do not combine saving
with `--raw` or `--dry-run`. A filesystem failure can happen after the tool
completed; never repeat a mutating call just to retry saving its images.

## Authentication boundary

OAuth, API, read and write tokens never belong in URLs, browser instructions, or
logs. The browser uses its own Logfire session. Do not inject CLI credentials into the browser.
