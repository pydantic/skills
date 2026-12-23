# ai

Build production-grade AI agents with [Pydantic AI](https://ai.pydantic.dev/).

## Features

- SKILL.md with core Pydantic AI patterns (agents, tools, capabilities, structured output, testing, multi-agent systems)
- Reference docs for common tasks (hooks, specs, streaming, fallback models, delegation)
- Repository advisor skill (`advising-pydantic-ai-repos`) that audits an existing Pydantic AI repo for hand-rolled workarounds, applicable upgrades, and risk sweeps
- Migration skills for porting an existing application from another framework, one per source framework: LangChain and LangGraph, the OpenAI Agents SDK, Google ADK, Mastra, Agno, Pi, the Claude Agent SDK, and the Vercel AI SDK and Eve

## Install

```bash
claude plugin marketplace add pydantic/skills
claude plugin install ai@pydantic-skills
```

## Codex

`ai` is not currently listed as a Codex plugin in the Pydantic marketplace. Codex users can still use the
standalone cross-agent skills under `skills/` (including `skills/building-pydantic-ai-agents/`,
`skills/advising-pydantic-ai-repos/`, and the `skills/migrating-*-to-pydantic-ai/` skills).
