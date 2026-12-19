# Spriterrific bridge — System Reactor

This branch adds a safe GitHub Actions bridge to Spriterrific's hosted HTTP API. It does not connect this ChatGPT chat directly to Spriterrific; you start each workflow manually in GitHub.

## One-time setup

1. Create an API key at https://app.spriterrific.com/ (API Keys in the top navigation).
2. In this repository, open Settings → Secrets and variables → Actions → New repository secret.
   - Name: SPRITERRIFIC_API_KEY
   - Secret: paste your Spriterrific key. Never post the key in ChatGPT or in an issue.
3. After this branch is merged into the default branch, open Actions → Spriterrific bridge — character walk → Run workflow.

Secret settings:
https://github.com/laydelsone-ai/System-Reactor/settings/secrets/actions/new

## Safe workflow

Use these operations in order:

| Operation | What it does | Spriterrific generation debit |
| --- | --- | ---: |
| balance | Reads available credits only | 0 |
| create_anchor | Uploads the approved right-facing reference and creates the preserved anchor | 30 |
| walk | Generates one right-facing walk from the approved anchor | 100 |

The workflow checks the balance before each paid operation and stops without creating a job if the available balance is too low. Nothing is generated automatically on push.

### First run

1. Choose balance. This is free and confirms the API key works.
2. Choose create_anchor. It uses the approved right-facing pose and the preserve-reference preset. Inspect the anchor in the Spriterrific job page before paying for animation.
3. Copy the anchor Job ID from the GitHub Actions summary.
4. Choose walk and paste that Job ID into reference_job_id.

The walk job inherits the right-facing anchor. It requests a slow walk with alternating lead feet and clearly separated near/far legs. This is guidance, not a guarantee: inspect the feet and legs before accepting the result.

## Downloading results

When a job completes, GitHub Actions stores its preview GIF, spritesheet, manifest, contact sheet (when the API provides them), and job metadata as a downloadable workflow artifact. The Actions summary includes the live job link:
https://app.spriterrific.com/jobs/JOB_ID

## Cost and privacy

- Spriterrific charges the account that owns the API key. Expected generation cost: 30 credits for the preserved anchor and 100 credits for one walk action.
- The balance check and uploading the reference image cost 0 credits.
- The API key is read only from the SPRITERRIFIC_API_KEY GitHub secret and is never printed in logs.
- This repository is public. The approved character reference is stored here as a base64 text asset and reconstructed only inside the runner. Do not add private or confidential images.
- Failed or skipped generation steps may be refunded automatically by Spriterrific; verify the actual debit in each job.
- GitHub Actions usage is subject to GitHub plan limits.
