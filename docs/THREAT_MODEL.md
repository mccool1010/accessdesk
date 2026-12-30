# Threat Model

This is a first draft. It is updated as features are built.

It answers three questions: what are we protecting, who could attack it and how, and how do we stop them?

## What we are protecting

| Asset | Why an attacker wants it |
|---|---|
| OAuth tokens for Google and GitHub | Reach the company's real accounts without a password |
| Login details, especially an admin's | Control all of AccessDesk |
| Employee details | Ransom, scams, and phishing |
| Access records (who can open what) | A map of who is worth attacking |
| Audit log | Change or delete it to hide an attack |

OAuth tokens are the most valuable asset, because one stolen token can expose data outside AccessDesk.

## Threats and defences

| # | Who | Attack | Defence | Status |
|---|---|---|---|---|
| T1 | Former employee | Logs in with access nobody removed | Disable the account and revoke access the moment they leave; keep their records | Planned |
| T2 | Employee | Changes an ID in the address to see other people's data | Check permission on every object, not only at login | Partly done: pages and API show only your own organization |
| T3 | Employee | Makes themselves an admin | Only admins can change roles; every change is logged | Partly done: only superusers create organizations and edit memberships; logging comes with the audit log |
| T4 | Outsider | Steals or guesses an admin's password | MFA and login rate limits; reset the password and end all sessions if it is stolen | Planned |
| T5 | Outsider | Opens a page or API that needs no login | Require login by default on all pages and APIs | In place |
| T6 | Anyone who gets in | Steals OAuth tokens from the database | Encrypt tokens, keep the key outside the database, request read-only access by default | Planned |
| T7 | Malicious admin | Deletes the audit log to hide their actions | Tamper-evident log, so changes and deletions can be detected | Partly done: hash-chained audit log; still needs an outside anchor and a scheduled check |

## Principles

- **Zero trust:** being logged in is not enough. Every request is checked.
- **Least privilege:** people, apps, and the server itself get only the access they need.
- **Secure by default:** new pages and endpoints are locked unless opened on purpose.
