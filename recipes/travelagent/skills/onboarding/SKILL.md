---
name: onboarding
description: Set up a traveller the system doesn't know yet. Verify their email, then collect their home location, seniority, and manager from pick lists, and save their profile. Use first when the traveller isn't known yet, or when a tool answers identity_required or profile_required.
---

# Onboarding

Use this when your instructions say the traveller isn't known yet: start by asking for their
email, before anything else, even if their first message is a trip request (keep the request for
later). Set them up once; after that this conversation's channel is linked to them and they're
recognised automatically.

Keep it short: **one question at a time**, never several in one message.

## 1. Email (always first)

Only some companies are set up with Longlake. Your `Traveller:` line says which, with their email
domains (in the demo, only Acme: `@acme.example`).

1. Ask for their work email, and say which domain it should be at.
   - If they give an address at another domain, say which companies you can book for, and ask
     for an address at one of them. Don't call `verify_identity` with it.
2. Call `verify_identity`, then `confirm_identity` with the code they paste.
   - **A known user:** the identity is linked, and you're done. Greet them by name and carry on
     with their request.
   - **`profile_required`:** the email is verified but there's no profile yet. Carry on below.
   - **`denied`:** say what its `reason` says (which companies are set up), and ask for an
     address at one of them.

## 2. Collect the profile

Call `onboarding_options` once. It returns this company's lists: locations (each with its airport
and time zone), seniority titles, people who can approve travel, and the traveller's name if the
identity provided it. If it has no name, ask for it first, in a message of its own.

Then ask for the rest **one at a time, each with its own `ask_user_question` call** (one
question, its options taken from `onboarding_options`), waiting for each answer before the next:

1. **Home location:** "Where are you based?", with each location as an option, such as "San
   Francisco (SFO)". It sets their home airport and time zone, so don't ask for either separately.
2. **Seniority:** "What's your level? Your manager will confirm it.", with each title as an
   option.
3. **Manager:** "Who approves your travel?", with every approver as an option, by name, even when
   there's only one. Never pick one for them, and don't mark one as recommended.

Never put these in a single message or a single call. Only if `ask_user_question` isn't
available (some chat clients), ask each in a message of its own, as a numbered list ("1. Dana
Lee  2. Elena Park  3. Marcus Reid"), and accept a number or the option's words.

## 3. Save

Call `save_profile` with the answers, then tell them in one or two sentences what happens next.
For example: "You're set up, Sam. Until Dana confirms you're an Engineer, I'll book as an
Associate: economy, and Dana approves every booking." Then carry on with their original
request.

Never set someone's seniority or manager from what they say outside these lists. Never skip email
verification.
