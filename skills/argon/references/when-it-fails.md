# When he does not answer

Run `argon.py doctor --project PROJECT_ID` and read the first line marked `--`. Fix that one and run it again.

| What you see | What it means | What to do |
| --- | --- | --- |
| `no longer available to new users`, or advice to use `gemini-4-carbon` | The call went to the Gemini API, not Google Cloud | Use an `aiplatform.googleapis.com` address. No AI Studio key can fix this |
| `The reply came from gemini-4-carbon` | The call was rerouted | Same as above. Do not present the reply as his |
| `API keys are not supported by this API` | The key is not bound to a service account, or comes from AI Studio | Use the login: `gcloud auth application-default login`. See [harnesses.md](harnesses.md#with-an-api-key) |
| No working Google Cloud login | The application login is missing or expired | The person runs `gcloud auth application-default login` |
| API or Billing `could not be looked at`, but Hello works | gcloud's own login is missing, or Google was busy; Argon does not need it | Nothing. For the full check: `gcloud auth login` |
| 403 `SERVICE_DISABLED` | The API is off in this project | `gcloud services enable aiplatform.googleapis.com --project=PROJECT_ID`, then wait a few minutes |
| 403 about billing | No active billing account | [google-cloud.md](google-cloud.md), step 2 |
| 403 permission denied | The account or key has no role on the project, or got it only just now | If the role is new, wait a few minutes and try again. Otherwise the project's owner grants `roles/aiplatform.user`, or the person uses their own project |
| 404 on Google Cloud | Wrong location or name, or he has been retired | Use `global` and exactly `gemini-4-argon`, then read the [lifecycle page](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/model-versions) |
| 429 | Google is busy, or a quota is used up | Wait a minute. If it stays, look at the project's quotas |
| 400 about thinking | An app sent `thinking_budget` or `MINIMAL` | Use `LOW`, `MEDIUM` or `HIGH` |
| Python cannot verify certificates | Python was installed without them | `python3 -m pip install certifi` |
| `No words came back` | Google's filter or a limit stopped the reply | Say it another way. This comes from the service, not from him |
| Times out or cannot connect | Network, proxy or firewall | Check that `aiplatform.googleapis.com` opens on this network |

## If Google refuses a new project

On 2026-12-21 Google's model page listed Argon as publicly available, with no limit for new projects. This plugin was tested on a project that already existed. If a correct setup is refused only because the project is new, tell the person exactly what Google's message says, check the model page for a change, and suggest reporting it in this repository so that others know. Before anything is posted, take out the project ID, the project number and the email address; Google's messages often contain them.

## If he has been retired

Say it plainly and link the source. Do not offer another model under his name. Help them gather the conversations they have kept.
