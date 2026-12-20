# RAGbase Shield on Product Hunt

## Tagline

Local, reversible pseudonymisation for Claude

## Short description

Mask names and identifiers in French and English files with the Claude plugin. RAGbase Shield keeps the encrypted vault on your computer so you can restore names in the final draft. Review the masked text before sharing.

## Founder first comment

Hi Product Hunt! I'm a founder at RAGbase. When a name appears in several
documents, how do you help Claude follow the same person through a draft
without giving it the name?

Shield is an open-source Apache-2.0 engine for local, reversible pseudonymisation.
The Claude plugin bundles the engine for Mac and Windows. With a paid Claude
plan, ask the desktop app to “Protect a folder with Shield” and choose a folder
in the Shield window. Use invented files for a first try. A name gets a code
that you can follow across documents in the folder. Ask Claude to “Save the
final document with Shield” and Shield restores the names on your computer.

If you're building your own application, you can also run the engine upstream
of a model request.

> Pseudonymise inside your perimeter before Amazon Bedrock, on the workstation or in your AWS account; the re-identification vault never leaves you.

In that setup you keep the vault and its key under your control. Your
application sends the reviewed, masked text to Bedrock. The Claude plugin
works separately.

The plugin covers files selected through Shield. Direct chat text and attachments
bypass it. Shield can miss names, and a date or amount can still identify someone.
Check the masked text before sending and review the restored draft locally.

What would you want to check before sharing a masked document? If you have an
example, please invent the text.

## Gallery slide briefs

Use a fresh demo profile and invented files throughout. Keep paths, account
details, browser tokens and notifications out of frame.

| Slide | On-screen copy | Visual direction |
|---|---|---|
| 1 | Choose the folder in Shield | Show the Claude prompt and the Shield folder picker side by side. Point to the picker. Add “Direct attachments bypass Shield.” |
| 2 | Follow the same code across files | Crop two masked passages from the demo folder. Highlight `PERSONNE_A` in both and underline a citation that stayed readable. |
| 3 | Check what the model will see | In a separate Shield Desk demo, pair the detected items with the masked preview. Highlight a date or amount for review. Explain that facts can still identify someone. |
| 4 | Restore names on your computer | Pair a coded draft with the locally restored document in “Shield - sorties”. Trace a single code to its invented name. Keep the restored draft out of chat. |
| 5 | Mask before Amazon Bedrock | Draw a boundary around a workstation or a workload in your AWS account. Put Shield, the vault and the key inside. Draw only the reviewed text going to Bedrock. Label the request “Your application”. |

## Suggested topic tags

Privacy, Open Source, Developer Tools, Artificial Intelligence

## Launch-day checklist

- [ ] Preview the tagline, short description and gallery on desktop and mobile.
      Add alt text describing each visible action and its limit.
- [ ] Open the [product page](https://shield.ragbase.ai/en/),
      [installation page](https://shield.ragbase.ai/en/install/) and
      [source repository](https://github.com/ragbase/ragbase-shield) from the preview.
- [ ] Repeat the [Claude plugin walkthrough](../INSTALL.md#the-claude-plugin-claude-app-mac-and-windows)
      with invented documents. Verify the saved file and the plugin's folder scope.
- [ ] Check the gallery against the [privacy model](../PRIVACY_MODEL.md).
      Keep the Bedrock diagram labelled as an application workflow.
- [ ] Post the founder comment. Answer measurement questions with the
      [benchmark guide](BENCHMARK_LAUNCH_KIT.md#run-the-benchmark) and its limits.
      Direct security reports to the [private reporting instructions](../../SECURITY.md).
