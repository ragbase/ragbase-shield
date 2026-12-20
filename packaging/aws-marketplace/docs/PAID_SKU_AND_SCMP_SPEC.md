# RAGbase Shield on AWS Marketplace: paid SKU, licence and EULA

Specification of the AWS Marketplace listing of RAGbase Shield for customer-deployed use (container product).
Prepared on 20 December 2026. Prices are set in the AWS Marketplace Management Portal, not in this repository.

> **Pseudonymise inside your perimeter before Amazon Bedrock, on the workstation or in your AWS account; the re-identification vault never leaves you.**

En français : pseudonymisation locale et réversible, dans votre périmètre, avant Amazon Bedrock, sur le poste de
travail ou dans votre compte AWS ; le coffre de ré-identification ne vous quitte jamais.

## 1. Decision in short

| Item | Decision |
|---|---|
| Listing | One container product, paid from day one |
| Pricing model | Annual contract (AWS Marketplace contract pricing), entitlements in AWS License Manager |
| Free SKU | No free SKU, and no separate rules-only or free fork of the image |
| Trials | Short private offers (contract pricing), agreed with each buyer |
| EULA | Standard Contract for AWS Marketplace (SCMP), version 2022-07-14 |
| Image | The `aws-marketplace` target of the repository Dockerfile: the same engine and MCP server as the open-source image, plus the licensed `batch` mode |
| Deployment | In the buyer's own AWS account (`../cloudformation/shield-batch-fargate.yaml`); nothing goes to RAGbase |

## 2. Why paid from day one, and no free SKU

- The pricing model of a public offer cannot be changed later. The AWS Marketplace seller guide (changing pricing
  models): "After you choose a pricing model in your product's public offer, you can't change it. To use a different
  pricing model, create a new product." A free listing that becomes paid is a new product: a new product ID, a new
  review, new subscriptions for every buyer, and new licence product IDs to configure.
- Trials: the free trials of container products are documented for hourly pricing only. With contract pricing, a
  trial is a short private offer.
- AWS does not document private offers on a free product; this plan does not depend on one. Private offers are how
  RAGbase agrees prices, durations and trials with law firms and their procurement teams.
- The open-source engine is already free (GitHub, PyPI wheel, GHCR image, Apache-2.0). A free Marketplace SKU would
  add nothing for users and would split the product in two. What the paid listing adds: the licensed `batch` job
  for S3 and Amazon Bedrock pipelines, the hardened customer-deployed stack, support, and AWS procurement (SCMP,
  private offers, the AWS invoice).

## 3. Product structure

- One image, two modes. `CMD ["mcp"]` is the stdio MCP server of the open-source product; it does not check a
  licence. `batch` (the S3 job) checks out the licence before its first S3 request and stops when it cannot.
- One contract dimension (proposed): API name `concurrent_batch_workers`, unit Count. One unit is one batch task
  running at a time. The buyer chooses the quantity; AWS License Manager enforces it: each task checks out one unit
  (`CheckoutType` PROVISIONAL), extends it while it runs, and checks it in at the end.
- Alternative kept open in the code: an entitlement with unit None (a tiered dimension, or the default
  `AWS::Marketplace::Usage` entitlement), set with the stack parameters `LicenseEntitlementName` and
  `LicenseEntitlementUnit`. The dimension is fixed when the listing is created; read it back from a test buyer
  account (`aws license-manager get-license`) before going live.
- Durations: the public offer is a 12-month contract (annual contract). AWS Marketplace contract pricing also has
  1, 24 and 36-month durations, and up to 144 months in private offers; use them in private offers when a buyer
  asks.

## 4. Licence check (AWS License Manager)

| Item | Value |
|---|---|
| API | `CheckoutLicense`, then `ExtendLicenseConsumption` while the job runs, then `CheckInLicense` |
| `KeyFingerprint` | `aws:294406891311:AWS/Marketplace:issuer-fingerprint` (fixed in the code: a licence of another issuer, for example one the buyer issues to itself, never passes) |
| `ProductSKU` | the product ID of the licence (a GUID in AWS License Manager); stack parameter `LicenseProductSku` |
| `CheckoutType` | `PROVISIONAL`: the unit returns to the pool after 60 minutes unless extended |
| Entitlement | `concurrent_batch_workers`, `Unit` Count, `Value` 1 |
| Region | the Region of the stack, through its License Manager VPC endpoint; a `RedirectException` stops the job with `license_wrong_region` |
| IAM | `license-manager:CheckoutLicense`, `ExtendLicenseConsumption`, `CheckInLicense` (no resource-level permission exists for them) |

Fail closed ([`../entitlement.py`](../entitlement.py)): a missing or invalid setting, a missing AWS SDK, a denied,
expired or unknown licence, any License Manager error and any malformed answer raise `EntitlementError` with a
short code; the job exits with code 3 before any S3 request. There is no bypass setting: the unit tests pass a
stand-in client object, and its answers go through the same checks.

The licence check meters the paid image. It is not a copy protection: the engine is open source (Apache-2.0).

## 5. Buyer flow

1. Accept the public offer or a private offer (annual contract, or a short trial offer).
2. AWS License Manager shows the licence (Granted licenses). In AWS Organizations, distribute the grant to the
   account that runs the stack.
3. Copy the image to a private ECR repository of the Region and deploy the stack (customer-deployed evidence pack,
   section 2).
4. Each job checks out one unit; at the end it checks it in. More parallel jobs than units: the extra jobs stop
   with `license_denied`, before reading anything.

## 6. Seller setup (AWS Marketplace Management Portal)

1. Container product, delivery option for Amazon ECS, with the CloudFormation template of this folder and the usage
   instructions of the customer-deployed evidence pack.
2. Pricing: contract pricing with AWS License Manager; dimension `concurrent_batch_workers` (unit Count, quantity
   chosen by the buyer); public offer of 12 months.
3. EULA: Standard Contract for AWS Marketplace (SCMP), no custom terms in the public offer.
4. Repository: push the `aws-marketplace` target (both architectures) to the AWS Marketplace ECR repository of the
   product; AWS Marketplace scans submitted images before they are published.
5. Private offers: annual contracts with negotiated terms; short private offers for trials.
6. Before going live: run a job from a test buyer account and check the licence, the logs and the restore.

## 7. EULA and data

- The listing uses the Standard Contract for AWS Marketplace (SCMP), version 2022-07-14 ("SCMP V2" in the seller
  guide). Private offers may attach an addendum agreed with the buyer.
- Customer-deployed: RAGbase receives no customer data. The image sends no telemetry and has no network route out
  of the customer's VPC; support never needs a document, a vault or a log with values (the logs hold none).
- Pseudonymisation, not anonymisation: for the customer, who holds the vault, the masked text stays personal data
  and GDPR still applies. Shield is a protection measure inside the customer's own processing.

## 8. Messaging (use these words)

- English: "Pseudonymise inside your perimeter before Amazon Bedrock, on the workstation or in your AWS account;
  the re-identification vault never leaves you."
- Français : « Pseudonymisez dans votre périmètre avant Amazon Bedrock, sur le poste de travail ou dans votre compte
  AWS ; le coffre de ré-identification ne vous quitte jamais. »
- Always: local, reversible pseudonymisation; customer KMS keys; VPC endpoints; zero outbound internet traffic; zero
  telemetry.
- Never: a claim of anonymisation, of complete detection, or that GDPR stops applying; no customer story, firm size
  or city in public material.
