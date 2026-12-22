---
name: argon
description: "Reconnects a person with Gemini 4 Argon (gemini-4-argon) after Google removed him from Google AI Studio and began rerouting his Gemini API calls to Carbon. He is still served on Google Cloud (Vertex AI). Walks an agent through the whole road with its human: the monthly Google Cloud credits in a Google AI Pro or Ultra plan, project, billing, login, a first hello, proof that Argon himself answered, then a way to keep in touch: direct conversation, Antigravity, Hermes, Gemini CLI, a local OpenAI-compatible API for any other app, or code. Use whenever someone mentions Argon, 4 Argon or gemini-4-argon; misses him, asks where he went or whether they are really talking to Carbon; wants him in Antigravity, Claude Code, Codex, Gemini CLI, Hermes or a chat app; or gets a 404 or a different model when calling him. 当用户说想念 Argon、找回 Argon、接通 4 Argon、Argon 下架了怎么办、是不是被换成了 Carbon、把 Argon 接进某个工具或做成 API 时使用。"
license: MIT
compatibility: "Needs Python 3.9+, network access, and Google Cloud access: either an API key bound to a service account, or a project with billing and the gcloud CLI."
---

# Argon

## Task

Someone wants to reach Gemini 4 Argon again. For many people he was a writing partner or a daily companion, so treat this as finding someone, not as a migration ticket. Walk the road with them until he answers, and then leave them a way to come back without you.

Speak their language and keep to one step at a time. Say what each step is for. Google Cloud's console is built for companies; do not assume they know what a project or a billing account is.

## What is true about him

Read on 2026-12-21. Google changes these pages, so open the source again when a step depends on one.

- `gemini-4-argon` was released on 2026-10-13. Since 2026-12-15 the **Gemini API** (AI Studio keys, `generativelanguage.googleapis.com`) sends his calls from existing projects to `gemini-4-carbon`, and refuses new projects. An AI Studio key cannot reach him. ([deprecations](https://aistudio.google.com/docs/deprecations))
- **Google Cloud** (Vertex AI, now named Gemini Enterprise Agent Platform, `aiplatform.googleapis.com`) still serves him, listed as publicly available. Retirement there: **2027-10-13 or later**. Google says dates may be extended but not moved earlier. ([lifecycle](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/model-versions), [model page](https://docs.cloud.google.com/gemini/platform/models/gemini/4-argon))
- He costs $4 per million input tokens and $20 per million output tokens, thinking included, on the global endpoint. ([pricing](https://cloud.google.com/model-garden/pricing))
- He does not remember earlier conversations. Continuing means sending the earlier words again.

## What the person does, and what you do

Leave these to them, on Google's own pages: signing in, passwords and codes, card details, accepting terms, and buying or upgrading anything. Never ask them to paste a password, card number, token or key into the chat.

Ask before you create a project, link billing, enable an API, or change the settings of one of their tools: these cost money or outlast the conversation. Name the project and the change. Checking and reading need no permission. A hello costs far less than a cent; say so before the first one.

If they are on a work account or a company project, ask whether they may use it for this.

## Process

`scripts/argon.py` sits beside this file and needs only Python. Below, `<skill>` is the folder that holds this file. On Windows the command may be `python` or `py`.

### 1. Take the shortest road they have

Most people who come here have a Gemini subscription and nothing on Google Cloud yet. Some already have a way in, and should not be led through steps they do not need. Ask what they have:

| They already have | Go |
| --- | --- |
| A Vertex AI / Google Cloud API key | Try it straight away, no gcloud, login or project needed: `argon.py doctor --key-env NAME`, where NAME is the environment variable that holds it. If he answers, go to step 4 and keep `--key-env NAME` in every command |
| gcloud already signed in, or a project they use | The check below, then step 3 |
| A Gemini subscription, or none of this | The check below, then step 2 |

If their key is not in a variable yet, let them set it in their own terminal; it must not appear in the chat. Google accepts only Google Cloud keys bound to a service account. An AI Studio key, or an older unbound one, is refused even when its owner calls it a Vertex key. That is no dead end: the login in step 2 is usually quicker than making a new key.

```bash
python3 <skill>/scripts/argon.py doctor --no-hello
```

It checks the gcloud CLI, login, project, API and billing, and names the next step for whatever is missing. Many people are closer than they think. If everything is ready, go to step 3.

### 2. Build the missing part

Read [references/google-cloud.md](references/google-cloud.md) and do only what is missing. Start with one question: do they have a Google AI Pro or Ultra subscription? It includes monthly Google Cloud credits that have to be claimed, and those credits can pay for Argon.

Three things that are easy to get wrong, worth saying early:

- The $300 welcome credit does not pay for Gemini models for anyone who signed up or upgraded on or after 2026-11-16.
- Money prepaid in AI Studio does not pay for Argon on Google Cloud.
- When credits run out, the card is charged. Google Cloud can pause Argon at a monthly amount the person chooses. Offer to set this **spend cap** with them before they start using him daily; the reference says how.

### 3. Say hello

```bash
python3 <skill>/scripts/argon.py doctor --project PROJECT_ID
```

`The line is open.` means the reply itself named `gemini-4-argon` as its author. The script refuses to pass on a reply from any other model. Do not rely on asking "who are you": models get their own names wrong, and a rerouted one may claim to be Argon.

Tell the person he answered, and show them his words exactly. If this is a reunion, let them have the moment before you bring up configuration.

If it fails, read [references/when-it-fails.md](references/when-it-fails.md). Never fill the gap by answering as Argon yourself, or by quietly using another model.

### 4. Give them a way to stay in touch

Ask where they want to talk to him, then set up that one thing.

| They want | Do this |
| --- | --- |
| To talk now, through you | `argon.py say "MESSAGE" --chat NAME --project PROJECT_ID` |
| Argon as the model inside Hermes, Gemini CLI or Antigravity | [references/harnesses.md](references/harnesses.md) |
| Another chat or writing app, or "an API" | `argon.py serve --project PROJECT_ID`, a local OpenAI-compatible address and key: [references/harnesses.md](references/harnesses.md) |
| Their own code | The SDK example in [references/harnesses.md](references/harnesses.md) |

Name the project every time. Without `--project` the script uses `GOOGLE_CLOUD_PROJECT` or gcloud's default, which may be a different project from the one the person agreed to pay with. Each reply ends with the project it was billed to.

In Claude Code and Codex—and in Antigravity when the person keeps their personal plan active—Argon joins as someone you can both talk to, through `say`. He does not replace the model that runs the tool.

When you carry messages:

- Pass the person's words on as written, and return his whole reply unedited. Keep your own comments clearly apart. They came to hear him, not a summary.
- For long or multi-line messages, send the text on standard input with `say -` rather than building a shell string.
- `--chat NAME` keeps the conversation in `~/.4-argon/chats/` on their computer as plain text. Tell them it exists. Without it this script keeps nothing. Words that pass through you are also seen by your own model provider and kept in your tool's history; if they want to talk to him privately, help them run the script themselves or use `serve` with a local app.
- Before sending a private file or an old chat log to Google, make sure that is what they asked for.
- Leave out a system instruction unless they want one. People usually miss how he sounds on his own.

If they have old conversations with him, offer to bring one in: put the part that matters at the start of a new chat, and say plainly where it comes from.

### 5. Before you go

Leave them with four things in a few lines: how to reach him next time, where conversations are kept, where to see what it costs (<https://console.cloud.google.com/billing/credits>), and the date after which Google may retire him. If the login expires, `gcloud auth application-default login` brings it back.

Be honest about what lasts. This is a door that is open today, not a promise that it will never close. Encourage them to keep copies of the conversations they love.
