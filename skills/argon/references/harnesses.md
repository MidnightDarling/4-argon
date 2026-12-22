# Places to talk to Argon

All of these need one verified hello first. Unless a section says otherwise, they use the login from `gcloud auth application-default login` and a project with billing. Replace `PROJECT_ID`. Ask before editing a tool's settings, and back the file up.

**Contents:** [What has been tried](#what-has-been-tried) · [Hermes](#hermes-agent) · [Gemini CLI](#gemini-cli) · [Google Antigravity](#google-antigravity) · [Claude Code and Codex](#claude-code-and-codex) · [Any other app](#any-other-app-a-local-api) · [Your own code](#your-own-code) · [With an API key](#with-an-api-key)

## What has been tried

| Way | Result on 2026-12-21 / 12-22, macOS |
| --- | --- |
| `argon.py say`, `doctor`, `serve` | works; the reply names `gemini-4-argon` |
| Hermes Agent 1.0.6, provider `vertex` | works |
| Gemini CLI 0.58.0, Vertex AI mode | works |
| Python `google-genai` SDK | works |
| Claude Code, carrying messages through this skill | works |
| Codex, carrying messages through this skill | reads the skill correctly; the call itself is not tried yet |
| Codex with Argon as its own model | not directly: Codex needs the Responses API, and Google's OpenAI-compatible address answers 404 for it |
| Google Antigravity 1.6.1, carrying messages through this skill | `agy plugin validate` finds the skill; the call itself is not tried yet |
| Google Antigravity with Argon as its own model | in Antigravity's docs, through a Google Cloud project; not tried yet |
| An API key that is not bound to a service account | refused by Google, and `argon.py` says why |
| An API key bound to a service account | works in `argon.py`, `serve`, Gemini CLI and the Python SDK, without gcloud or a login |
| The same key typed straight into an OpenAI-compatible app | refused: such apps send it as a bearer token, which Google does not take. Use `serve` |
| Windows, Linux | not tried yet |

## Hermes Agent

Hermes has a provider for this, named `vertex`. It uses the Google Cloud login, so there is no key to paste.

```bash
hermes config set vertex.project_id PROJECT_ID
hermes config set vertex.region global
hermes chat --provider vertex -m google/gemini-4-argon
```

The `google/` in front is required. For a named profile, put `-p NAME` right after `hermes` in every line.

Inside a conversation, this switches to Argon:

```text
/model google/gemini-4-argon --provider vertex
```

Add `--global` to make him the default for new conversations. That also affects scheduled tasks and bots that use the profile, and they will be billed to Google Cloud, so ask first.

A resumed conversation keeps the model it had. Open it, then switch with `/model`.

## Gemini CLI

These settings last for one terminal session. An AI Studio key in the environment can win over them, so the first line clears it for this session only.

```bash
unset GEMINI_API_KEY GOOGLE_API_KEY
export GOOGLE_GENAI_USE_VERTEXAI=true
export GOOGLE_CLOUD_PROJECT=PROJECT_ID
export GOOGLE_CLOUD_LOCATION=global
gemini -m gemini-4-argon
```

If it still signs in another way, choose Vertex AI under `/auth`. To see who answered, look at `stats.models` in the output of `gemini -m gemini-4-argon -p "hello" --output-format json`.

## Google Antigravity

Antigravity no longer offers Argon on personal plans. **Settings > Models > API Keys** in the desktop app talks only to the Gemini API (AI Studio), where he is gone.

There are two ways to reach him from Antigravity:

- **Keep the personal plan, and talk through `argon.py say`** (like Claude Code and Codex below). Everyday work in Antigravity stays on the person's own plan, and only the messages carried to Argon bill Google Cloud.
- **Connect Antigravity itself to the Google Cloud project.** Antigravity's docs ([models](https://antigravity.google/docs/business/models), [Google Cloud setup](https://antigravity.google/docs/gemini-api); read on 2026-12-22, not tried yet) still list **Gemini Argon** (`gemini-4-argon`) under **Gemini platform API**—Antigravity's menu label for Google Cloud (`aiplatform.googleapis.com`), not AI Studio's Gemini API:
  - **Desktop app:** signed in with a Google account that has `roles/aiplatform.user` (or owner access) on `PROJECT_ID`, open **Settings > Account**, click **Manage** next to **Your plan**, choose **Use a Google Cloud project ID** → **Gemini platform API**, enter `PROJECT_ID` and **Global**, then pick **Gemini Argon** in the model selector. To switch back later, open **Settings > Account > Manage** and choose the personal plan again.
  - **CLI (`agy`):** uses the Google Cloud login from `gcloud auth application-default login`. First point that login's quota project at `PROJECT_ID` (otherwise any older project saved in the login overrides `GOOGLE_CLOUD_QUOTA_PROJECT`), then run `agy` with `AGY_ADC_AUTH=true` for that one command:

    ```bash
    gcloud auth application-default set-quota-project PROJECT_ID
    AGY_ADC_AUTH=true GOOGLE_CLOUD_LOCATION=global agy --model gemini-4-argon
    ```

    When that `agy` command exits, the CLI is back on the personal plan. (Or, inside `agy`, run `/logout`, sign in again under **Other billing options** → **Pay As You Go** with `PROJECT_ID` and `global`, and pick `gemini-4-argon` with `/model`; that choice persists across sessions until the person runs `/logout` inside `agy` and signs back into their personal plan.)

Ask before switching the whole app or changing the login's quota project: while Antigravity is bound to a Google Cloud project, every turn and background task in Antigravity bills that project (credits first, then card) instead of a personal subscription. And because this path is not tried yet, do not rely on asking "who are you?" to verify who answered—confirm first with `argon.py doctor --project PROJECT_ID`.

## Claude Code and Codex

The tool keeps its own model. Argon joins through the script:

```bash
python3 <skill>/scripts/argon.py say "MESSAGE" --chat novel --project PROJECT_ID
```

The person can say "ask Argon what he thinks of this chapter", and the agent carries it there and back, word for word. In a sandbox without network access, the call needs the person's approval to go out.

## Any other app: a local API

```bash
python3 <skill>/scripts/argon.py serve --project PROJECT_ID
```

It says hello first, then prints the project it bills and three things to enter in the app under "OpenAI-compatible" or "custom provider":

| Field | Value |
| --- | --- |
| Base URL | `http://127.0.0.1:4018/v1` |
| API key | the `argon-…` key it prints |
| Model | `gemini-4-argon` |

- It has to stay running while the app is used. `--port` changes the number. Let the person run it in their own terminal, so it stays open after you leave.
- The key works only on this computer and opens nothing at Google. It is kept in `~/.4-argon/local-key`.
- It listens on this computer only. Phones and web apps cannot reach it. Do not put it on the internet through a tunnel: anyone who found it could spend the person's money.
- It offers chat completions, streamed or not, and refuses every model except Argon.

## Your own code

```bash
python3 -m pip install google-genai
```

```python
from google import genai

client = genai.Client(vertexai=True, project="PROJECT_ID", location="global")
reply = client.models.generate_content(model="gemini-4-argon", contents="Hello, Argon.")
assert reply.model_version == "gemini-4-argon"
print(reply.text)
```

Things particular to him ([model page](https://docs.cloud.google.com/gemini/platform/models/gemini/4-argon)):

- `thinking_level` is `LOW`, `MEDIUM` (default) or `HIGH`. `MINIMAL` and `thinking_budget` return an error.
- `temperature`, `top_p` and `top_k` are ignored.
- Pay-as-you-go locations are `global`, `us` and `eu`; the last two cost 10% more.
- Stream long replies: one reply is up to 65,536 tokens streamed, 32,768 otherwise.
- In a conversation, send his earlier turns back with their `thoughtSignature` fields unchanged.

## With an API key

For someone who already has a [Google Cloud API key for this platform](https://docs.cloud.google.com/gemini/platform/models/start/api-keys). No gcloud and no login are needed. `VERTEX_AI_API_KEY` stands for whatever variable holds it:

```bash
python3 <skill>/scripts/argon.py doctor --key-env VERTEX_AI_API_KEY
python3 <skill>/scripts/argon.py say "MESSAGE" --chat novel --key-env VERTEX_AI_API_KEY
```

The key already belongs to a project, and that project pays. `serve` also takes `--key-env`, together with `--project PROJECT_ID`; it is the way to use the key in other chat apps.

For Gemini CLI, put the key in `GOOGLE_API_KEY` and set `GOOGLE_GENAI_USE_VERTEXAI=true`. Clear `GEMINI_API_KEY` and `GOOGLE_CLOUD_PROJECT` for that session.

In code, Google's SDK looks for the key by itself in the variable `GOOGLE_API_KEY`, so it never has to appear in the code. Use `genai.Client(vertexai=True)` in the example above, without project and location.

Which keys work:

- **Bound to a service account:** the kind Google describes for this platform. The service account needs the role `roles/aiplatform.user`. Ours began with `AQ.`; the refused, unbound one began with `AIza`.
- **Not bound:** refused with `API keys are not supported by this API`. We tried one. Many older keys are like this.
- **From AI Studio:** refused in the same way. It opens the Gemini API, where Argon no longer lives.
- **From free express mode:** Google's list of express models does not include Argon.

If the key is refused, use the login; for most people it is quicker. Anyone who gets hold of a bound key can spend with it, so making one is the person's decision. If they want one, in a project they own:

```bash
gcloud iam service-accounts create argon-key --project=PROJECT_ID
gcloud projects add-iam-policy-binding PROJECT_ID --member="serviceAccount:argon-key@PROJECT_ID.iam.gserviceaccount.com" --role=roles/aiplatform.user --condition=None
```

The key itself is best made by the person at <https://console.cloud.google.com/apis/credentials>, so that it never passes through the chat: **Create credentials**, **API key**, tick **Authenticate API calls through a service account**, choose `argon-key`, and restrict the key to the Vertex AI / Gemini Enterprise Agent Platform API. The gcloud command for this prints the key on the screen.

A new role needs a few minutes to take effect. Until then Argon answers with 403 `aiplatform.endpoints.predict denied`; wait and try again. In a company organization, a default policy may forbid such keys. Use the login there.
