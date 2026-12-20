# RAGbase Shield on AWS: customer-deployed evidence pack

Evidence for the paid AWS Marketplace container listing of RAGbase Shield: the batch job that the customer deploys
in its own AWS account (Amazon ECS on AWS Fargate). Engine: RAGbase Shield 0.4.6 (Apache-2.0). Prepared on
20 December 2026 from the files of this folder.

> **Pseudonymise inside your perimeter before Amazon Bedrock, on the workstation or in your AWS account; the re-identification vault never leaves you.**

What the product does, in one paragraph: the batch job reads client documents from a private S3 bucket of the
customer, replaces names and identifiers with codes (PERSONNE_A, SOCIETE_B, IBAN_1...) with the same engine as the
open-source desktop product, writes the masked text to a second private bucket (the only one a Bedrock pipeline
reads), and writes the re-identification vault (codes and real values) to a third private bucket, encrypted with a
separate customer managed KMS key. It is local, reversible pseudonymisation, not anonymisation: the customer, who
holds the vault, can restore the names, and GDPR still applies to the masked text for the customer.

Files of the pack:

| File | What it is |
|---|---|
| [`../cloudformation/shield-batch-fargate.yaml`](../cloudformation/shield-batch-fargate.yaml) | The stack the customer deploys (network, buckets, KMS keys, IAM roles, ECS task, job runner) |
| [`../shield_batch.py`](../shield_batch.py) | The batch job (`ragbase-shield batch`) |
| [`../entitlement.py`](../entitlement.py) | The licence check with AWS License Manager |
| [`../entrypoint.py`](../entrypoint.py), [`../bin/ragbase-shield`](../bin/ragbase-shield) | `ragbase-shield` of the AWS image: `batch`, or the unchanged command line |
| [`../../../Dockerfile`](../../../Dockerfile) | One recipe; target `aws-marketplace` is the AWS image |
| [`../../../tests/test_fail_closed_and_aws_batch.py`](../../../tests/test_fail_closed_and_aws_batch.py) | The tests behind every claim of this pack |
| [`PAID_SKU_AND_SCMP_SPEC.md`](PAID_SKU_AND_SCMP_SPEC.md) | Pricing, licence entitlement, EULA |

## 0. Status of the Foundational Technical Review (checked on 20 December 2026)

The AWS Partner validation checklist change log (`apn-checklists.s3.amazonaws.com/changelog/Validation_Checklist_Change_Log.pdf`)
changes what this pack is for:

- Entry of 20 August 2026: "Software & Service FTR checklists deprecated: The previous FTR Software/Service
  checklists are no longer required. Software FTR has resumed in Partner Central. Partners must now submit either
  of the following to satisfy Software FTR requirements": a SOC 2 Type II report "covering the trust services
  criteria for the AWS-hosted workload", or an AWS Well-Architected Framework Review (WAFR) report "assessing the
  workload against all six pillars".
- Same entry: "As of June 16, 2026, Partner Revenue Measurement (PRM) compliance is required for FTR approval."
- An earlier banner in the same log: "FTR is not required to list or sell your product or solution on AWS
  Marketplace."

So the listing does not wait for an FTR, and there is no separate customer-deployed FTR checklist to fill in any
more. This pack is the evidence base for three uses: the review of the container listing, the security
questionnaires of buyers, and, if an FTR is requested later, a WAFR of the reference deployment (this stack, in a
RAGbase test account). We do not claim a completed FTR.

### Partner Central check, once the seller account verification (KYC) is complete

1. Open the FTR page of Partner Central and read the current requirements; compare them with the entry above.
2. If an FTR is wanted: choose the route (SOC 2 Type II, or a WAFR of the reference deployment), check the PRM
   prerequisite, and link the AWS Marketplace container product.
3. Attach the architecture diagram of section 1 and this pack; keep the dated test results of section 10.
4. Record the decision and its date in this file.

## 1. Architecture

```mermaid
flowchart LR
  subgraph acct["Customer AWS account, one Region"]
    sfn["Step Functions: one execution is one job"]
    subgraph vpc["Dedicated VPC: private subnets, no internet gateway, no NAT"]
      task["ECS Fargate task: ragbase-shield batch, user 10001, read-only root"]
      ep["VPC endpoints: S3 gateway; ECR, CloudWatch Logs, KMS, STS, License Manager"]
    end
    inb[("S3 input: client documents")]
    outb[("S3 output: masked text DOC_n.txt and manifest")]
    vb[("S3 vault: encrypted export and wrapped passphrase")]
    kd["KMS key: documents, logs, task storage"]
    kv["KMS key: vault"]
    lm["AWS License Manager: annual contract"]
    cw["CloudWatch Logs: codes and counts only"]
  end
  br["Amazon Bedrock: masked text only"]
  ws["Workstation of an authorised person: ragbase-shield import and restore"]
  sfn --> task
  task --> ep
  ep --> inb
  ep --> outb
  ep --> vb
  ep --> lm
  ep --> cw
  kd -.-> inb
  kd -.-> outb
  kv -.-> vb
  outb --> br
  vb --> ws
```

```text
 Customer AWS account (one Region)
 +---------------------------------------------------------------------------------------+
 |  Step Functions (one execution = one job, AssignPublicIp DISABLED)                     |
 |        |                                                                              |
 |        v              Dedicated VPC: 2 private subnets, no IGW, no NAT, no default route|
 |  +-------------------------------+     +----------------------------------------------+|
 |  | ECS Fargate task              |---->| VPC endpoints (HTTPS only, account-scoped)    ||
 |  | ragbase-shield batch          |     |  S3 gateway . ECR api . ECR dkr . Logs . KMS  ||
 |  | user 10001, read-only root,   |     |  STS . License Manager                        ||
 |  | all capabilities dropped      |     +----------------------------------------------+|
 |  +-------------------------------+          |          |          |          |          |
 |                                             v          v          v          v          |
 |   S3 input (KMS documents key) ---> masked ---> S3 output (KMS documents key) --> Bedrock |
 |                                     |                                                  |
 |                                     +--------> S3 vault (KMS vault key) --> authorised    |
 |                                                                             workstation  |
 |   AWS License Manager: checkout before the first S3 request, check-in at the end       |
 |   CloudWatch Logs (KMS documents key): job id, DOC ids, counts, durations, error codes  |
 +---------------------------------------------------------------------------------------+
 Nothing goes to RAGbase: no telemetry, no support access, no call outside the account.
```

## 2. Deployment guide

The commands run in a terminal with the AWS CLI v2, signed in to the customer account. Replace the values of the
variables first.

### 2.1 Subscribe

Accept the public offer (annual contract) or the private offer of RAGbase in AWS Marketplace. AWS License Manager
then shows the licence of the account. Find its product ID (a GUID) for the parameter `LicenseProductSku`:

```sh
aws license-manager list-received-licenses --region "$AWS_REGION" --query "Licenses[].ProductSKU"
```

In an AWS Organizations setup, distribute the licence grant to the member account that runs the stack (License
Manager console, Granted licenses).

### 2.2 Copy the image into a private ECR repository of the Region

AWS Marketplace stores container images in US East (N. Virginia). A task in private subnets with no internet route
pulls only through the ECR endpoints of its own Region, so copy the subscribed image (both architectures, same
digest) into a private repository of the account and Region of the stack:

```sh
aws ecr create-repository --repository-name ragbase-shield-aws --image-tag-mutability IMMUTABLE --image-scanning-configuration scanOnPush=true --encryption-configuration encryptionType=KMS --region "$AWS_REGION"
```

```sh
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin "$MARKETPLACE_REGISTRY"
```

```sh
aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$PRIVATE_REGISTRY"
```

```sh
docker buildx imagetools create --tag "$PRIVATE_REGISTRY/ragbase-shield-aws:0.4.6" "$MARKETPLACE_IMAGE"
```

```sh
aws ecr describe-images --repository-name ragbase-shield-aws --image-ids imageTag=0.4.6 --query "imageDetails[0].imageDigest" --output text --region "$AWS_REGION"
```

The stack takes the image pinned by this digest: `ImageUri=<registry>/ragbase-shield-aws@sha256:<digest>`.

### 2.3 Find the S3 prefix list of the Region

```sh
aws ec2 describe-managed-prefix-lists --filters "Name=prefix-list-name,Values=com.amazonaws.$AWS_REGION.s3" --query "PrefixLists[0].PrefixListId" --output text --region "$AWS_REGION"
```

### 2.4 Deploy the stack

```sh
aws cloudformation deploy --stack-name shield-batch --region "$AWS_REGION" --template-file packaging/aws-marketplace/cloudformation/shield-batch-fargate.yaml --capabilities CAPABILITY_IAM --parameter-overrides "ImageUri=$IMAGE_URI" "LicenseProductSku=$PRODUCT_ID" "S3PrefixListId=$S3_PREFIX_LIST"
```

Main parameters: `Locale` (fr gives PERSONNE_A, en gives PERSON_A), `InputPrefix` (default `incoming/`),
`SkipUnprocessable` (default false), `CpuArchitecture`, `TaskCpu`, `TaskMemory`, `EphemeralStorageGiB`,
`LogRetentionInDays`, `ContainerInsights`. The outputs give the three bucket names, the two key ARNs and the state
machine ARN.

### 2.5 Run a job

Put the documents of one job under one folder of the input prefix. Use opaque folder names, never client names:
the folder name travels in the Step Functions execution input.

```sh
aws s3 cp ./documents "s3://$INPUT_BUCKET/incoming/job-2026-12-20-a/" --recursive --sse aws:kms --sse-kms-key-id "$DOCUMENTS_KEY_ARN"
```

```sh
aws stepfunctions start-execution --state-machine-arn "$STATE_MACHINE_ARN" --name job-2026-12-20-a --input '{"input_prefix": "incoming/job-2026-12-20-a/"}'
```

The execution name becomes the job id (lower-case letters, digits and hyphens; leave the name out and Step
Functions makes one). The execution fails when the container exits with a code other than 0 (section 7).

### 2.6 Read the result

The job writes `pseudonymised/<job id>/DOC_1.txt`, `DOC_2.txt`... and then `manifest.json`, last. The manifest is
the commit marker: a pipeline (for example an Amazon Bedrock Knowledge Base data source on the output bucket) takes
a job only once its manifest exists. Output object names are opaque (`DOC_n`); the vault maps each DOC id to the
source object.

### 2.7 Restore the names (re-identification), on an authorised workstation

The vault of a job is a standard RAGbase Shield export file, protected by a random passphrase; the passphrase is
encrypted with the vault key and the job id as encryption context. Only a principal allowed to call `kms:Decrypt`
on the vault key can restore the names:

```sh
aws s3 cp "s3://$VAULT_BUCKET/vaults/$JOB_ID/vault.shield-export" .
```

```sh
aws s3 cp "s3://$VAULT_BUCKET/vaults/$JOB_ID/vault-passphrase.kms" .
```

```sh
aws kms decrypt --key-id "$VAULT_KEY_ARN" --ciphertext-blob fileb://vault-passphrase.kms --encryption-context "ragbase-shield-job=$JOB_ID,ragbase-shield-purpose=vault-passphrase" --query Plaintext --output text | base64 --decode
```

```sh
ragbase-shield import vault.shield-export
```

`import` asks for the passphrase and prints the new dossier code. Then restore a masked answer (for example a Bedrock
answer saved as `answer.txt`) with Shield Desk, or:

```sh
ragbase-shield restore --dossier DOSSIER_1 answer.txt
```

The commands `import` and `restore` refuse to run in an AI agent's shell. Delete the two downloaded files after the
import.

### 2.8 Update and delete

A new image version: copy it as in 2.2, then deploy the stack again with the new `ImageUri`. Deleting the stack keeps
the three buckets, the two KMS keys and the log group (`DeletionPolicy: Retain`): delete them yourself when your
retention rules allow it.

## 3. Least privilege (IAM)

| Role | Trusted by | What it may do |
|---|---|---|
| `TaskRole` (the job) | `ecs-tasks.amazonaws.com`, with `aws:SourceAccount` and `aws:SourceArn` | `s3:ListBucket` on the input bucket for the input prefix only; `s3:GetObject` on `<input bucket>/<InputPrefix>*`; `s3:PutObject` on `<output bucket>/<OutputPrefix>*` and `<vault bucket>/<VaultPrefix>*`; `kms:Decrypt` (documents key) and `kms:GenerateDataKey` (both keys) through S3 only (`kms:ViaService`); `kms:Encrypt` on the vault key only with the encryption context `ragbase-shield-purpose=vault-passphrase` and a job id; `license-manager:CheckoutLicense`, `ExtendLicenseConsumption`, `CheckInLicense` |
| `TaskExecutionRole` (ECS agent) | same | pull the image from ECR, write to the batch log group only |
| `StateMachineRole` (job runner) | `states.amazonaws.com`, with `aws:SourceAccount` and `aws:SourceArn` | `ecs:RunTask` of this task definition in this cluster only; describe and stop the tasks of this cluster; the Step Functions event rule of the sync integration; pass the two task roles to ECS only |

What the job can never do: delete or overwrite an object (no `s3:DeleteObject`; every write is conditional), read
the output or vault buckets, decrypt a vault passphrase, use the vault key for anything but wrapping a passphrase,
reach a bucket of another account (`ExpectedBucketOwner` on every S3 request), open a shell (ECS Exec is off).

`Resource: "*"` remains only where the AWS service has no resource-level permission: `ecr:GetAuthorizationToken`
and the three License Manager actions. There is no wildcard S3 action and no S3 action on `*`; a test enforces it
(`test_template_iam_is_least_privilege`).

Operators who start jobs need `states:StartExecution` on the state machine only, not `ecs:RunTask` or
`iam:PassRole`. The re-identification principal needs `s3:GetObject` on the vault prefix and `kms:Decrypt` on the
vault key with the condition `kms:EncryptionContext:ragbase-shield-purpose = vault-passphrase`. Give it to as few
people as possible.

## 4. Encryption

| Data | Where | Encryption |
|---|---|---|
| Client documents | input bucket | SSE-KMS, documents key (customer managed, yearly rotation), bucket key |
| Masked text, manifest | output bucket | SSE-KMS, documents key; the bucket policy refuses a write with another key |
| Re-identification vault | vault bucket | the export file is encrypted by Shield (scrypt n=2^15, Fernet) with a random per-job passphrase; the passphrase is encrypted with the vault key (`kms:Encrypt`, encryption context `ragbase-shield-job`, `ragbase-shield-purpose`); both objects are stored with SSE-KMS, vault key; the bucket policy refuses a write with another key |
| Documents during the job | task storage (`/tmp`) | Fargate ephemeral storage encrypted with the documents key (cluster `ManagedStorageConfiguration`); files 0600 in a 0700 folder, deleted at the end of the job |
| Logs | CloudWatch Logs | documents key (the key policy allows the batch log group only) |
| In transit | everywhere | TLS; the bucket policies deny requests without TLS and below TLS 1.2 |

The two keys are separate on purpose: the principal that feeds Bedrock reads the output bucket and needs the
documents key, never the vault key.

## 5. Network isolation (zero outbound internet traffic)

- The stack creates its own VPC with two private subnets. There is no internet gateway, no NAT gateway, no
  egress-only gateway, no peering, no transit gateway and no route to `0.0.0.0/0` or `::/0` (checked by
  `test_template_network_has_no_way_out_of_the_vpc`).
- `MapPublicIpOnLaunch` is false; the job runner starts the task with `AssignPublicIp: DISABLED`.
- The task reaches AWS services through VPC endpoints only: S3 (gateway) and ECR API, ECR Docker, CloudWatch Logs,
  KMS, STS and License Manager (interface, private DNS). Each endpoint has a policy limited to this account
  (`aws:PrincipalAccount`) and to the actions and resources of the job: for example the S3 endpoint allows the
  three buckets of the stack and the ECR image layers only, so a compromised task cannot copy data to a bucket of
  another account.
- The task security group has no inbound rule and allows HTTPS to the endpoints and to the S3 prefix list only.

## 6. Image hardening, scanning, SBOM and provenance

- One Dockerfile, two targets: `docker build .` gives the MCP server image (the GHCR image, unchanged);
  `docker build --target aws-marketplace .` gives the same image plus the batch job. Both run as `10001:10001` and
  default to `mcp`; the licence check applies to `batch` only.
- The AWS SDK (`boto3` and its dependencies, pure Python) is installed from
  [`../requirements-aws.lock`](../requirements-aws.lock) with `--require-hashes --no-deps --only-binary=:all:`.
  It is never a dependency of the `ragbase-shield` package.
- The AWS modules are copied to `/opt/ragbase-shield-aws`, owned by root and read-only. In this image
  `ragbase-shield` is a launcher ([`../bin/ragbase-shield`](../bin/ragbase-shield)) that runs `entrypoint.py` with
  Python in isolated mode (`-I`): `ragbase-shield batch` is the job, every other command is the unchanged command
  line, and the entrypoint (`ragbase-shield`) and default command (`mcp`) are those of the default image. The task
  runs with a read-only root file system, all Linux capabilities dropped, no privileged mode, and an init process.

Build and scan the image (from the repository root):

```sh
docker buildx build --platform linux/amd64,linux/arm64 --target aws-marketplace --provenance=false --sbom=false --tag "$IMAGE" --push .
```

```sh
syft "$IMAGE" --output spdx-json=ragbase-shield-aws.spdx.json
```

```sh
trivy image --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 "$IMAGE"
```

```sh
trivy image --format cyclonedx --output ragbase-shield-aws.cdx.json "$IMAGE"
```

The workflow [`publish-aws-marketplace.yml`](../../../.github/workflows/publish-aws-marketplace.yml) (run by hand)
does the same: build, smoke tests (non-root, MCP default, `batch` refuses to run without settings), SBOM with Syft,
scan with Trivy (fixable HIGH and CRITICAL findings fail the run), then, when asked, push with an OIDC role and
GitHub artifact attestations of the build provenance and of the SBOM of the pushed digest
(`actions/attest-build-provenance`, `actions/attest-sbom`). The image pushed to the AWS Marketplace registry carries
no BuildKit attestation manifest; the attestations live on GitHub. Check one with:

```sh
gh attestation verify "oci://$IMAGE" --repo ragbase/ragbase-shield
```

The private ECR repository of section 2.2 scans each pushed image (`scanOnPush=true`).

## 7. Fail-closed matrix

| Event | Behaviour | Exit code | What is written | Test |
|---|---|---|---|---|
| A setting is missing or invalid (bucket, prefix, KMS key ARN of another Region or account, AWS managed key, job id, buckets not distinct) | stop at once | 2 | nothing, no AWS request | `test_batch_config_*`, `test_missing_setting_stops_before_any_aws_request` |
| Licence setting missing, AWS SDK missing | stop at once | 2 or 3 | nothing, no AWS request | `test_license_config_*`, `test_no_injected_client_and_no_aws_sdk_fails_closed` |
| Licence denied, expired, not found, wrong Region, any License Manager error, malformed answer | stop before the first S3 request | 3 | nothing | `test_checkout_*`, `test_entitlement_failure_stops_before_any_s3_request` |
| Licence lost or not extended during the job | stop | 3 | nothing if before the writes | `test_lost_licence_during_the_job_writes_nothing` |
| Bucket owned by another account | stop | 1 | nothing | `test_bucket_of_another_owner_is_refused` |
| Object key that cannot be held safely (`..`, empty part, control character), or two keys that need the same local name (a name that is both a file and a folder, NFC and NFD forms of one name) | stop before reading it | 1 | nothing | `test_unsafe_key_is_refused_before_any_download`, `test_keys_that_need_the_same_place_are_refused` |
| Object changed between list and read, too large, too many objects | stop | 1 | nothing | `test_input_changed_between_list_and_read`, `test_object_too_large`, `test_listed_size_is_not_trusted`, `test_too_many_documents` |
| Scanned PDF without text, damaged file | stop; with `SkipUnprocessable=true`, go on without it and list it in the manifest | 1 or 0 | nothing for that document | `test_unprocessable_document` |
| The engine raises an exception | stop | 1 | nothing | `test_pseudonymisation_or_canary_failure_writes_nothing` |
| The last check finds a registered value, or a checksummed IBAN, NIR, card number or e-mail address, in a masked text | stop | 1 | nothing | same test |
| Malformed output (not UTF-8, NUL character, a code the vault cannot restore) | stop | 1 | nothing | same test |
| The canary itself cannot run | stop | 1 | nothing | `test_canary_that_cannot_run_fails_closed` |
| The exported vault does not restore every code of every output (restore drill) | stop | 1 | nothing | `test_vault_verify_failure_writes_nothing` |
| KMS refuses to wrap the passphrase, or answers with another key | stop | 1 | nothing | `test_kms_failure_writes_nothing`, `test_kms_answer_from_another_key_writes_nothing` |
| An object of the job already exists | stop, never overwrite | 1 | nothing more | `test_existing_vault_is_never_overwritten` |
| A write fails half way | stop | 1 | the vault, and some masked outputs, but no manifest | `test_output_write_failure_leaves_no_manifest_and_no_plaintext` |
| SIGTERM (StopTask) | stop cleanly, delete the temporary folder | 1 | nothing if before the writes | `test_sigterm_stops_the_job_cleanly` |
| Unexpected error | stop with `internal_error`, no message, no traceback | 1 | nothing | `test_unexpected_crash_is_an_internal_error_without_message` |

The order of a job makes this possible: everything is read, masked and checked, and the vault is exported and
restored in a drill, before the first write. Writes go vault first, then outputs, then the manifest.

The same rule holds on the other surfaces of the engine, tested in the same file: an MCP tool returns a code-only
error and no text when the service, the engine or a vault fails; the service canary fails when one vault cannot be
opened; the CLI prints no masked or raw text when masking or restoring fails.

## 8. Logs without personal data

The job writes one JSON object per line on stdout (CloudWatch Logs through the `awslogs` driver), through a logger
that accepts a fixed list of fields and checks every value:

```text
{"ts":"2026-12-20T17:55:05.881Z","level":"INFO","logger":"ragbase-shield-batch","event":"document_done","job_id":"job-2026-12-20-a","doc_id":"DOC_1","sha256_key_prefix":"b18aa4ab7a1b","entity_counts_by_kind":{"PERSON":4,"ORG":2,"IBAN":1},"duration_ms":24,"status":"ok"}
```

- Fields: `job_id`, `doc_id`, `sha256_key_prefix`, `file_count`, `ignored_count`, `documents_written`,
  `documents_skipped`, `entity_counts_by_kind`, `duration_ms`, `exit_code`, `extensions`, `status`, `error_code`,
  `env_var` (a variable name, never its value), `engine_version`, `locale`.
- `sha256_key_prefix` is an HMAC-SHA256 of the object key, keyed with the vault passphrase of the job: a log
  reader cannot confirm a guessed file name; the holder of the vault can.
- Never written: object keys, bucket names, document text, names, identifiers, exception messages, tracebacks,
  licence tokens. Library logs and Python warnings are turned off in the container process; an uncaught error
  writes `internal_error` only.
- Tests: `test_logs_hold_safe_metadata_only`, `test_safe_log_drops_unknown_fields_and_bad_values`,
  `test_crash_hook_writes_no_traceback_and_no_value`, and every failure test checks the logs.

Outside the job: S3 server access logs and CloudTrail data events record object keys, which can hold client names.
The stack does not turn them on. A customer that needs per-object audit turns on CloudTrail data events for the
input bucket in its own trail, with its own retention. The Step Functions execution history holds the input prefix:
use opaque job folder names.

## 9. Data lifecycle

- Input and output buckets: versioning on; old versions removed after 30 days; unfinished uploads after 7 days.
- Vault bucket: versioning on, no expiry (a lost vault cannot be rebuilt); unfinished uploads removed after 7 days.
- Task storage: deleted at the end of every job (success or failure) and when the task stops.
- Logs: `LogRetentionInDays` (default 365).

## 10. Tests and static checks run for this pack (20 December 2026)

| Check | Command | Result |
|---|---|---|
| Full test suite, existing and new | `.venv/bin/python -m pytest -q` | FULL_SUITE_RESULT |
| New tests, without the AWS SDK | `.venv/bin/python -m pytest -q tests/test_fail_closed_and_aws_batch.py` | NEW_TESTS_RESULT |
| New tests, with the AWS SDK of the image | the same, in a Python 3.12 environment with `requirements-aws.lock` installed | NEW_TESTS_SDK_RESULT |
| AWS SDK lock | `pip install --no-deps --require-hashes --only-binary=:all: -r packaging/aws-marketplace/requirements-aws.lock` | 7 packages installed, every hash checked (boto3 1.45.5, botocore 1.45.5) |
| AWS request shapes | `test_real_boto3_requests_match_the_aws_api_models` | every S3, KMS and License Manager request of a whole job is valid against the botocore 1.45.5 models |
| CloudFormation lint | `cfn-lint --include-checks I -- packaging/aws-marketplace/cloudformation/shield-batch-fargate.yaml` | 0 errors, 0 warnings, 0 informational (cfn-lint 1.64.0) |
| CloudFormation security scan | `checkov -f packaging/aws-marketplace/cloudformation/shield-batch-fargate.yaml --framework cloudformation` | 71 passed, 4 failed, explained below (checkov 3.4.15) |
| Dockerfile lint | `hadolint Dockerfile` | no finding (hadolint 2.12.0) |
| Dockerfile security scan | `checkov -f Dockerfile --framework dockerfile` | 81 passed, 1 failed, explained below |
| Workflow lint | `actionlint .github/workflows/*.yml` | no finding (actionlint 1.7.7) |
| Image build | `docker build --target aws-marketplace .` | not run where this pack was written (no container runtime there); the workflow of section 6 builds and smoke-tests it. The steps of the image were reproduced in a Python 3.12 environment: install, hashed lock, build-time import check, and the entrypoint in isolated mode (`--help`, `mask -`, `batch --check-config` exits 2 without settings, the MCP server answers with its six tools) |

The checkov findings are deliberate:

- `CKV_AWS_18` (S3 access logging), on the three buckets: access logs would record raw object keys, which can hold
  client names. Section 8 explains the alternative (CloudTrail data events, chosen by the customer).
- `CKV_AWS_65` (Container Insights): off by default, as a parameter (`ContainerInsights=enabled` turns it on). It
  holds task metrics only.
- `CKV_DOCKER_2` (no `HEALTHCHECK`): the image runs a stdio MCP server or a job that ends on its own; neither has an
  endpoint to probe. ECS reads the exit code of the job.

## 11. Honest limits

- Pseudonymisation, not anonymisation. For the customer, who holds the vault, the masked text stays personal data
  (GDPR article 4(5); EDPB guidelines 01/2025 on pseudonymisation).
- Detection is never complete. Facts, dates and amounts are not masked and can identify a person. Registered values
  are the best protected; review the masked text of sensitive matters.
- No OCR: a scanned PDF without a text layer is not read (it stops the job, or is skipped and listed).
- The image runs the rules engine (fast mode); the optional NER models of the desktop product are not in it.
- The licence check meters the Marketplace image; it is not a copy protection: the engine is open source.
- AWS-side facts of this pack (Marketplace image Region, License Manager product ID format, FTR status) were checked
  against AWS documentation on 20 December 2026; check them again before a submission.
