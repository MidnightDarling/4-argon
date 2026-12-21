# Getting to Google Cloud

From a Google account to a project that can reach Argon. This is the longer road, for people who have no access to Google Cloud yet. Someone with a working key or login does not need it. Do only the steps `argon.py doctor` says are missing. Facts read on 2026-12-21; sources are linked.

**Contents:** [Credits](#1-credits-that-come-with-a-subscription) · [Billing account](#2-a-billing-account) · [Project](#3-a-project) · [Login](#4-login) · [Spend cap](#5-a-spend-cap) · [No subscription](#no-subscription)

## 1. Credits that come with a subscription

| Google plan | Google Cloud credits each month |
| --- | --- |
| Google AI Plus | none |
| Google AI Pro | $10 |
| Google AI Ultra 5x | $40 |
| Google AI Ultra 20x | $100 |

At Argon's price, $10 is about half a million output tokens, before counting input. Long chats cost more per message, because the whole history is sent again each time.

What to know before claiming ([benefits FAQ](https://developers.google.com/profile/help/benefits), [program FAQ](https://developers.google.com/profile/help/faq), [plan limits](https://aistudio.google.com/docs/google-ai-plans)):

- They are not automatic. The subscriber claims them, and nothing is granted for the time before they joined the Google Developer Program.
- Only the main subscriber gets them, on a personal Google account. Family members and Workspace accounts do not.
- Each month's credit lasts one year.
- Two subscriptions cannot pool their credits on one billing account. A person with two subscribed accounts needs a separate billing account for each.
- Google lists Gemini Enterprise Agent Platform, where Argon lives, among the products they pay for.

How the person claims them:

1. Set up a billing account first (step 2), so there is somewhere to put the credits.
2. Open <https://me.developers.google.com/benefits>, signed in with the **subscribed** account. Join the Google Developer Program if asked.
3. On the Google Cloud credit card, choose the billing account and apply. Tick **Always use this billing account** so later months arrive by themselves.
4. If the page shows a promo code instead, redeem it at <https://console.cloud.google.com/billing/redeem>.
5. Check that it arrived: <https://console.cloud.google.com/billing/credits>.

AI Studio also has a **Claim monthly credits** button. It works too, but it may ask for a prepayment of about $5 that can be spent only on the Gemini API, where Argon no longer lives. The page above is the better way in for him.

## 2. A billing account

The person does this at <https://console.cloud.google.com/billing>. It needs a payment method even when credits will cover everything.

A first-time customer is usually placed in the Free Trial with a $300 welcome credit. For anyone who signed up or upgraded on or after 2026-11-16, that credit [does not pay for Gemini models](https://docs.cloud.google.com/free/docs/free-cloud-features), so they will probably need **Activate** at the top of the console, which turns the trial into a full account. Explain first: from then on, use that credits do not cover is charged to the card. It is their decision, and a good moment to plan the spend cap in step 5.

If Google Cloud is not offered in their country, or their payment method is refused, say so plainly. Do not suggest false addresses, borrowed accounts, or accounts for sale.

## 3. A project

A project is a named folder that Google bills. Prefer one they already have. Creating one is their choice; the ID must be unique across Google.

```bash
gcloud auth login
gcloud projects list
gcloud projects create PROJECT_ID
gcloud billing accounts list
gcloud billing projects link PROJECT_ID --billing-account=ACCOUNT_ID
gcloud services enable aiplatform.googleapis.com --project=PROJECT_ID
gcloud config set project PROJECT_ID
```

`gcloud auth login` opens a browser; the person signs in. The billing account must be the one that holds the credits. A project can also be made by hand at <https://console.cloud.google.com/projectcreate>.

If gcloud is missing, use the [official installer](https://cloud.google.com/sdk/docs/install).

## 4. Login

```bash
gcloud auth application-default login
```

This is a second login, separate from `gcloud auth login`: the first is for the gcloud command, this one is for programs such as `argon.py`, Hermes and Gemini CLI. The person signs in with the account that owns the project and allows access. The credential stays on their computer.

On a machine without a browser, add `--no-launch-browser` and let the person complete it themselves.

Then run `argon.py doctor --project PROJECT_ID`.

## 5. A spend cap

A [spend cap budget](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps) pauses Argon for the rest of the month when use reaches an amount the person picks. An ordinary budget only sends email and stops nothing.

At <https://console.cloud.google.com/billing/budgets>:

1. **Create new budget**, then **Spend cap enforcement** (not "Alerts only").
2. Scope: their project, and the service **Gemini Enterprise Agent Platform** (formerly Vertex AI).
3. Amount: a little below what they are willing to use each month. The cap counts use before credits, so an amount just under the monthly credit keeps the card out of it, as long as that month's credit has arrived and nothing else uses it.
4. Finish.

Two honest limits: enforcement is not instant, so a small overshoot is possible and is billed; and the cap applies to everything that uses this service in the project, not only to Argon. If he goes silent in the middle of a month, look here first. It lifts by itself on the first of the next month, or by hand.

## No subscription

A subscription is not required. Any Google Cloud project with billing can call Argon and pay per use; light conversation costs cents. Do not talk anyone into buying a plan only for the credits: paying for use directly may be cheaper.
