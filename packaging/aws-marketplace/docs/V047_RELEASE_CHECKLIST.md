# Release checklist: 0.4.6 publication chain, then 0.4.7 (Beta)

Two parts. Part 1 publishes 0.4.6 everywhere: PyPI with Trusted Publishing, then `server.json`, then the official
MCP Registry, then the container images. Part 2 is the 0.4.7 bump, after 4 January 2027, which also moves the
package from Alpha to Beta. Prepared on 20 December 2026.

Rule for both parts: each step starts only when the step before it is verified. Run the full test suite before a
tag (`.venv/bin/python -m pytest -q`), from a clean checkout.

## Part 1. 0.4.6: PyPI, then server.json, then the MCP Registry

### 1.1 The GitHub release

- [ ] Release `v0.4.6` exists with `ragbase_shield-0.4.6-py3-none-any.whl`, the sdist and `SHA256SUMS`.
- [ ] `SHA256SUMS` checks against the two files (the PyPI workflow checks it again).

### 1.2 PyPI with Trusted Publishing (OIDC, no token)

- [ ] On PyPI, project `ragbase-shield`, Publishing settings: a trusted publisher for the GitHub repository of the
      project, workflow `publish-pypi.yml`, environment `pypi`.
- [ ] On GitHub, the environment `pypi` exists (protection rules: required reviewer).
- [ ] Actions > "Publish to PyPI (Trusted Publisher OIDC)" > Run workflow, `release_tag` = `v0.4.6`.
- [ ] The workflow downloads the release files, checks `SHA256SUMS`, publishes with `pypa/gh-action-pypi-publish`.
- [ ] Check: https://pypi.org/project/ragbase-shield/0.4.6/ exists; its description (README.md) holds the line
      `<!-- mcp-name: io.github.ragbase/ragbase-shield -->` (the MCP Registry reads it).

### 1.3 server.json

`server.json` still names 0.4.0. Change it only after 1.2 is verified (the registry checks that the version is on
PyPI):

- [ ] `"version": "0.4.6"` (top level).
- [ ] `"packages"[0]."version": "0.4.6"`.
- [ ] The icon address at the tag: `.../v0.4.6/integrations/assets/icon-512.png`.
- [ ] Commit, then run `mcp-publisher validate server.json` locally or let the workflow do it.

### 1.4 The official MCP Registry

- [ ] Actions > "Publish to MCP Registry" > Run workflow (`publish-mcp.yml`: GitHub OIDC login, cosign-verified
      `mcp-publisher`, validate, PyPI version check, publish).
- [ ] Check the server page of `io.github.ragbase/ragbase-shield` in the registry: version 0.4.6.

### 1.5 Container images

- [ ] GHCR: the release event (or Actions > "Publish Container Image (GHCR)") builds the default target, the MCP
      server image, for linux/amd64 and linux/arm64, with provenance and SBOM.
- [ ] AWS Marketplace: build the `aws-marketplace` target, scan it, make its SBOM and push it to the AWS Marketplace
      ECR repository of the product (customer-deployed evidence pack, section 6); add the version in the AWS
      Marketplace Management Portal with the release notes and the CloudFormation template.
- [ ] Before the AWS version goes public: one job from a test buyer account (licence checkout and check-in, logs,
      restore of the names on a workstation).

## Part 2. 0.4.7, after 4 January 2027

### 2.1 Version and classifier

- [ ] `pyproject.toml`: `version = "0.4.7"`.
- [ ] `pyproject.toml`: replace the classifier `"Development Status :: 3 - Alpha"` with
      `"Development Status :: 4 - Beta"`.
- [ ] `src/ragbase_shield/__init__.py`: `__version__ = "0.4.7"`.
- [ ] The files that carry the version as a value (a test keeps the integration manifests in step with
      `pyproject.toml`): `integrations/claude-desktop/manifest.json`, `integrations/claude-code/plugin/.claude-plugin/plugin.json`,
      `integrations/openai-plugin/plugin.json`, `integrations/browser-extension/manifest.json` and its two
      `_locales/*/messages.json` examples, `packaging/claude_plugin/shield_boot.py`, the issue templates under
      `.github/ISSUE_TEMPLATE/`, the default `release_tag` of `publish-pypi.yml`.
- [ ] The release wheel address in every user doc and config (README.md, README.fr.md, SECURITY.md, llms-install.md,
      docs/, integrations/): `tests/test_docs.py` builds the expected wheel address from `pyproject.toml`, so a
      missed one fails the tests.
- [ ] The Claude Code plugin ships the new wheel: `integrations/claude-code/plugin/vendor/ragbase_shield-0.4.7-py3-none-any.whl`
      (and its `.mcp.json` and `hooks/hooks.json` name it).
- [ ] Status lines: `ARCHITECTURE.md` (line 3 and the version section) and `docs/PRIVACY_MODEL.md` (line 3).
- [ ] Do not change the history notes in the engine code ("v0.4.6 (robust)", "0.4.6: ...") or the 0.4.6 entry of
      `CHANGELOG.md`: they say when a rule came in.
- [ ] `CHANGELOG.md`: a 0.4.7 entry, with the move to Beta and the AWS Marketplace container (customer-deployed
      batch job, annual contract).

### 2.2 Checks before the tag

- [ ] `git grep -n -F "0.4.6"` lists only history notes, the CHANGELOG entry and the tests that pin old behaviour.
- [ ] `.venv/bin/python -m pytest -q`: every test passes (existing and `tests/test_fail_closed_and_aws_batch.py`).
- [ ] `cfn-lint` and `checkov` on `packaging/aws-marketplace/cloudformation/shield-batch-fargate.yaml`, `hadolint`
      on `Dockerfile`: same results as in the evidence pack, or explained.
- [ ] `ragbase-shield verify` prints CLEAN with the built wheel.

### 2.3 Publication, in the same order as Part 1

- [ ] Tag `v0.4.7`, GitHub release with the wheel, the sdist and `SHA256SUMS`.
- [ ] PyPI with Trusted Publishing (`release_tag` = `v0.4.7`), then check the PyPI page (classifier "4 - Beta").
- [ ] `server.json`: 0.4.7 (two version fields and the icon tag), then the MCP Registry workflow.
- [ ] GHCR image, then the AWS Marketplace image and its new version in the Management Portal.
