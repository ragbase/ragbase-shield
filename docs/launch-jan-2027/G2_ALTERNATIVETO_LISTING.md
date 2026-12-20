# RAGbase Shield directory listings

## Shared listing fields

| Field | Copy |
|---|---|
| Product | RAGbase Shield |
| Publisher | RAGbase |
| Website | https://shield.ragbase.ai/en/ |
| Source | https://github.com/ragbase/ragbase-shield |
| Licence | Apache-2.0 |
| Pricing | Free open source, Pro €29/mo or €249/yr HT, 3-month Pilot Pack €490 HT up to 10 seats |
| Tax | HT means excluding tax. |

## G2

### Summary

RAGbase Shield provides local, reversible pseudonymisation for French and
English documents. It replaces detected identifiers with codes before you
share text with an AI assistant.

### Product description

Use the Claude plugin with a paid Claude plan, or work in Shield Desk on your
computer. Shield assigns consistent codes within each folder. You can follow
the same person across documents and restore the names in a saved draft using
the folder's encrypted vault. Developers can use the command line or run a
local MCP server.

Fast mode uses rules and dictionaries. Precise mode adds an optional model
that runs locally after download. Review the masked text for missed names and
identifying facts. Shield has no OCR for image-only scans. Text typed into
Claude and files attached directly to chat bypass the plugin.

## AlternativeTo

### Short description

An open-source tool for local, reversible pseudonymisation. Mask French or
English text, work with stable codes in a draft and restore names locally.

### Alternatives to Microsoft Presidio, Scrubadub and cloud redaction APIs

If you are evaluating Microsoft Presidio or Scrubadub, try RAGbase Shield
when you need a folder-based workflow with an encrypted mapping and local
restoration. If you are evaluating cloud redaction APIs, you can run Shield
on your own machine and inspect the masked text before any model request.
Detection can miss an identifier, and context can still reveal identity.

### Suggested tags

Open source, privacy, PII detection, pseudonymisation, command line, MCP, Claude

## Capterra

### What is RAGbase Shield?

RAGbase Shield helps people prepare French and English documents for AI-assisted
drafting. It uses local, reversible pseudonymisation to replace detected names,
addresses and identifiers with codes. Review the result in Shield Desk, work
with the coded text and restore names in the final draft on your computer.

### Who uses it?

People who review and draft documents with Claude, and developers who want to
mask text in their own applications. The desktop plugin requires a paid Claude
plan on Mac or Windows. It processes the folder chosen in Shield. Direct chat
attachments bypass it. Review is still needed for missed names and identifying
details.

## Feature matrix

Use these fields for all three listings. The [product guide](../../README.md),
[installation guide](../INSTALL.md) and [privacy model](../PRIVACY_MODEL.md)
describe the scope of the open-source engine.

| Feature | What Shield does | Limit to disclose |
|---|---|---|
| Detection | Fast uses rules, dictionaries and check digits in French and English. Precise adds local name recognition. | The optional model needs a download. Unusual names and typos can escape detection. |
| Document review | Shield Desk lets you inspect detected items and add missing names. | Image-only scans need OCR elsewhere. Facts, dates and amounts can identify someone. |
| Reversible codes | A separate encrypted vault per folder maps codes back to values. | Restoration needs the matching folder and may change spelling or capitalisation. |
| Claude plugin | The Mac and Windows plugins bundle the engine and read files chosen through Shield. | A paid Claude plan is required. Direct chat input and attachments bypass the plugin. |
| Other apps | Local MCP works with compatible desktop tools. Shield Desk supports manual copy and restore. | ChatGPT web has no native integration. Review what you paste into any app. |
| Data handling | The engine masks and restores locally without usage telemetry. | The AI provider sees submitted text, including any remaining identifying details. |

## Awesome-list follow-ups

### Entry for a privacy list

- [RAGbase Shield](https://github.com/ragbase/ragbase-shield) - Local, reversible pseudonymisation of French and English documents with an encrypted vault per folder. Apache-2.0.

### Entry for an MCP list

- [RAGbase Shield](https://github.com/ragbase/ragbase-shield) - Local MCP server that gives compatible assistants coded document text and restores names in locally saved drafts. Apache-2.0.

### Follow-up on a submission

Thanks for reviewing our RAGbase Shield entry. I work on the project. The
[privacy model](https://github.com/ragbase/ragbase-shield/blob/main/docs/PRIVACY_MODEL.md)
explains which text reaches the assistant and how restoration works. Would the
entry fit your privacy section, or would the local MCP tools section be a better fit?

### Reply to a request for evidence

You can run the [French document tests](https://github.com/ragbase/ragbase-shield/tree/main/evaluation/datasets)
and [English regression tests](https://github.com/ragbase/ragbase-shield/tree/main/evaluation/holdout-en)
with the included answer keys. The French tests count changed legal terms as
well as word F1. The English tests report recall across invented exports.
Both can reveal missed identifiers.

## Before submitting

- [ ] Confirm the shared pricing field against the current public offer. The
      [repository](../../README.md) documents the free engine. The paid terms
      come from the launch brief. Keep the tax basis and seat limit with the prices.
- [ ] Copy the shared fields and the description for the target directory.
      Keep the separate Claude subscription requirement visible.
- [ ] Check each list's contribution guide and existing entries. Use the
      relevant entry and follow up in the original submission thread.
