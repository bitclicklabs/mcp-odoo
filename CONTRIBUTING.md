# Contributing

Thanks for helping make Odoo MCP better. The best contributions are small, tested, and clear about the Odoo version and transport they affect.

Adding or changing an MCP tool? Read [docs/adding-a-tool.md](docs/adding-a-tool.md) first — it walks through the layering contracts, the registration ritual, and the test conventions. Looking for a starter task? See the good first issue label.

## Where to contribute

This repository, `bitclicklabs/mcp-odoo`, is a maintained fork of [erpipe-org/mcp-odoo](https://github.com/erpipe-org/mcp-odoo). While the original repository is inactive, open issues and pull requests here. If the original maintainers become active again, we're happy to send the work upstream.

- Bugs, feature requests, and work to port: open an [issue](https://github.com/bitclicklabs/mcp-odoo/issues/new/choose) with a template.
- Questions and ideas: use [Discussions](https://github.com/bitclicklabs/mcp-odoo/discussions).
- Vulnerabilities: report them privately, as described in [SECURITY.md](SECURITY.md).

## Development setup

```bash
cd mcp-odoo
uv sync --extra dev
```

## Before you change code

Open an issue or draft PR for large behavior changes, new transports, security-sensitive changes, or changes that alter write execution behavior.

For small fixes, a focused pull request is enough.

## Quality gates

Run:

```bash
uv run python -m ruff check .
uv run python -m mypy src
uv run python -m pytest
```

For compatibility work, also run real Odoo smoke tests:

```bash
uv run --python 3.12 --with-editable . scripts/odoo_compose_smoke.py \
  --versions 16.0 17.0 18.0 19.0 \
  --timeout 360 \
  --inspector-smoke
```

Package checks before release-oriented changes:

```bash
rm -rf dist
uv run python -m build
uv run python -m twine check dist/*
```

## Pull request checklist

- Describe the user-facing behavior change.
- Name the Odoo versions tested.
- Name the transport tested: XML-RPC, JSON-2, stdio, Streamable HTTP, or SSE.
- Include the exact test commands you ran.
- Update `README.md`, `docs/`, and `CHANGELOG.md` when behavior changes.
- Keep credentials, private database names, and Odoo debug traces out of issues and pull requests.

## Port work from another fork

Many fixes for `mcp-odoo` live in other forks or in open pull requests on the original repository. You're welcome to bring them here. Credit the original author, and keep the license notices.

1. Search the issues and pull requests here for the original link, so that two people don't port the same work. To track the work, open an issue with the **Port from another fork** template.
2. Check the license of the source. Port only code that is available under the MIT License, like this project. If the fork changed its license, or the code has no license, ask the author before you port it.
3. Keep the original author:
   - If you apply the original commits unchanged, cherry-pick them with `git cherry-pick -x <commit>`. Git keeps the original author and records the original commit hash in the message.
   - If you change, combine, or rewrite the work, add a `Co-authored-by` trailer for each original author at the end of the commit message:

     ```text
     fix(chatter_post): keep line breaks in plain-text bodies

     Ported from erpipe-org/mcp-odoo#74.

     Co-authored-by: Original Author <original-author@example.com>
     ```

     Use the name and email of the original commit, as `git log --format='%an <%ae>' -1 <commit>` shows them. If the author keeps their email private, use their GitHub no-reply address, `ID+USERNAME@users.noreply.github.com`.
4. Link the original pull request, issue, or commit in the commit message and in the pull request description.
5. Keep the MIT License notices. Don't remove or change copyright lines in `LICENSE` or in file headers. If the source fork added its own copyright line to its `LICENSE`, add that line to ours in the same pull request.
6. Ask a maintainer to add the `ported` label to the pull request.

## Labels

- `upstream`: tracks an issue or pull request from the original repository or from another fork.
- `ported`: the pull request brings work from the original repository or from another fork.

## Releases

Bitclick maintainers create releases. A published release publishes the package to PyPI as `bitclick-odoo-mcp`, the Docker image to GHCR, and the `.mcpb` bundle. The PyPI and GHCR jobs each wait for a maintainer's approval in a GitHub environment (`pypi` and `ghcr`).

## Safety rules

Write execution is intentionally gated. Do not loosen these gates without a dedicated security discussion:

- direct `create`, `write`, and `unlink` remain blocked in `execute_method`,
- standard writes go through `preview_write`, `validate_write`, and `execute_approved_write`,
- executable approval requires trusted live metadata,
- `ODOO_MCP_ENABLE_WRITES=1` is required for execution.

## Style

Prefer clear, boring code. Keep helpers pure when possible, bound network calls, return structured errors, and document runtime gates.
