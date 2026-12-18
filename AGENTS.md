# RankMemory navigation

For Sprint 1 and later work, query the existing local Graphify graph before broad repository searches. From the repository root in PowerShell:

```powershell
$graphify = "$HOME\.local\bin\graphify.exe"
& $graphify query "Application ingest MemoryScope" --budget 1500
```

Use task-specific symbols and keep queries within 1,500 tokens where practical. Read only relevant source files, verify graph findings against actual code and reuse existing implementations. Avoid redundant exploration, verbose reports and unnecessary model calls. The graph excludes documentation and JSON. Check relevant contracts directly. If Graphify is unavailable or incomplete, continue with targeted source searches.

After implementation and at sprint end, refresh from the root with `& $graphify extract . --code-only --no-dedup`. Reassign the executable path in a fresh shell. Preserve .graphifyignore exclusions for credentials, environments and generated dependencies. Keep graphify-out local. Do not enable semantic extraction, MCP or hooks.
