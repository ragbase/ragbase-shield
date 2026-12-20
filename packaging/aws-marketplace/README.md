# RAGbase Shield for AWS Marketplace (customer-deployed)

The paid AWS Marketplace listing of RAGbase Shield: one container image, the `aws-marketplace` target of the
repository [Dockerfile](../../Dockerfile). It holds the same engine and MCP server as the open-source image
(`CMD ["mcp"]`, unchanged) plus `batch`, a job that pseudonymises the documents of an S3 prefix inside the
customer's own AWS account. Local, reversible pseudonymisation: nothing goes to RAGbase.

| File | What it is |
|---|---|
| [`shield_batch.py`](shield_batch.py) | The S3 batch job (`ragbase-shield batch`): fail closed, JSON logs without personal data |
| [`entitlement.py`](entitlement.py) | The licence check with AWS License Manager (checkout before the first S3 request) |
| [`entrypoint.py`](entrypoint.py), [`bin/ragbase-shield`](bin/ragbase-shield) | `ragbase-shield` of the image (a launcher of `entrypoint.py` in isolated mode): `batch`, or the unchanged command line |
| [`requirements-aws.lock`](requirements-aws.lock) | The AWS SDK of the image, pinned with hashes ([`requirements-aws.in`](requirements-aws.in)) |
| [`cloudformation/shield-batch-fargate.yaml`](cloudformation/shield-batch-fargate.yaml) | The stack the customer deploys: ECS Fargate in private subnets, VPC endpoints, three SSE-KMS buckets, two KMS keys, least-privilege roles, Step Functions job runner |
| [`docs/CUSTOMER_DEPLOYED_FTR_PACK.md`](docs/CUSTOMER_DEPLOYED_FTR_PACK.md) | Evidence pack: deployment guide, IAM, KMS, network, SBOM and scanning, fail-closed matrix |
| [`docs/PAID_SKU_AND_SCMP_SPEC.md`](docs/PAID_SKU_AND_SCMP_SPEC.md) | Paid SKU (annual contract, AWS License Manager), SCMP EULA, private offers for trials |
| [`docs/AWS_FRANCE_BLOG_ABSTRACT.md`](docs/AWS_FRANCE_BLOG_ABSTRACT.md) | One-page abstract for the AWS France blog |
| [`docs/PUBLIC_REPO_LEAK_AUDIT.md`](docs/PUBLIC_REPO_LEAK_AUDIT.md) | Audit of the public repository (client names, headcounts, stories, host context) |
| [`docs/V047_RELEASE_CHECKLIST.md`](docs/V047_RELEASE_CHECKLIST.md) | 0.4.6 publication chain and the 0.4.7 bump (Beta) |

## Build and test

```sh
docker build --target aws-marketplace --tag ragbase-shield-aws .
```

```sh
.venv/bin/python -m pytest -q tests/test_fail_closed_and_aws_batch.py
```

The tests use stand-ins for S3, KMS and AWS License Manager (no network, no AWS SDK needed) and the real engine.

## Settings of `batch` (environment of the ECS task)

| Variable | Required | Meaning |
|---|---|---|
| `AWS_REGION` | set by Fargate | Region of the job; KMS keys must be in it |
| `SHIELD_EXPECTED_BUCKET_OWNER` | yes | Account ID that must own the three buckets (checked on every S3 request) |
| `SHIELD_INPUT_BUCKET`, `SHIELD_INPUT_PREFIX` | yes | Documents of the job (the prefix ends with `/`) |
| `SHIELD_OUTPUT_BUCKET`, `SHIELD_OUTPUT_PREFIX` | bucket yes, prefix `pseudonymised/` | Masked text: `<prefix><job id>/DOC_n.txt`, then `manifest.json` |
| `SHIELD_VAULT_BUCKET`, `SHIELD_VAULT_PREFIX` | bucket yes, prefix `vaults/` | Re-identification vault; a bucket of its own (the three buckets must differ) |
| `SHIELD_OUTPUT_KMS_KEY_ARN`, `SHIELD_VAULT_KMS_KEY_ARN` | yes | Customer managed key ARNs (no alias, no AWS managed key), same Region and account |
| `SHIELD_LICENSE_PRODUCT_SKU`, `SHIELD_LICENSE_ENTITLEMENT` | yes | Product ID of the licence and the contract dimension |
| `SHIELD_LICENSE_UNIT` | `Count` | `Count` (one unit per running task) or `None` |
| `SHIELD_LICENSE_REGION` | Region of the job | License Manager Region |
| `SHIELD_JOB_ID` | generated | Opaque id, lower case letters, digits and hyphens |
| `SHIELD_LOCALE` | `fr` | Code labels: `fr` (PERSONNE_A) or `en` (PERSON_A) |
| `SHIELD_MAX_DOCUMENTS`, `SHIELD_MAX_OBJECT_MB` | 5000, 50 | Limits of one job |
| `SHIELD_SKIP_UNPROCESSABLE` | `false` | `true`: a document the engine cannot read is skipped and listed, instead of stopping the job |

Exit codes: 0 succeeded, 1 job failed (nothing written, or outputs without a manifest), 2 setting missing or invalid,
3 licence check failed. `ragbase-shield batch --check-config` checks the settings without any AWS request.
