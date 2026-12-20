# Pseudonymiser avant Amazon Bedrock, dans votre propre compte AWS

Résumé d'une page pour l'équipe éditoriale d'AWS France (proposition d'article invité). Version anglaise plus bas.

> **Pseudonymise inside your perimeter before Amazon Bedrock, on the workstation or in your AWS account; the re-identification vault never leaves you.**

## Résumé

Les professions réglementées veulent utiliser l'IA générative sur leurs dossiers, mais les noms, adresses et numéros
de leurs clients ne doivent pas quitter leur périmètre. RAGbase Shield, outil open source (Apache-2.0), applique une
pseudonymisation locale et réversible : il remplace les noms et les identifiants par des codes (PERSONNE_A,
SOCIETE_B, IBAN_1) avant que le texte n'atteigne le modèle, puis remet les vrais noms dans la réponse, au même
endroit.

Le même moteur fonctionne sur le poste de travail (Claude, ChatGPT, Copilot, via un serveur MCP local) et, depuis
l'offre AWS Marketplace, dans le compte AWS du client : une tâche Amazon ECS sur AWS Fargate lit les documents d'un
bucket S3 privé, écrit le texte pseudonymisé dans un deuxième bucket, celui que lit le pipeline Amazon Bedrock, et
range le coffre de ré-identification dans un troisième bucket, chiffré avec une clé KMS distincte gérée par le
client.

L'article montre l'architecture, les garde-fous (sous-réseaux privés sans route vers Internet, points de
terminaison VPC, clés KMS du client, rôles IAM au moindre privilège, aucune télémétrie), le principe « fail
closed » (au moindre doute, rien n'est écrit) et la restauration des noms sur un poste autorisé.

## Architecture

```mermaid
flowchart LR
  docs[("S3 entrée : documents")] --> task["ECS Fargate : ragbase-shield batch (sous-réseaux privés)"]
  task --> out[("S3 sortie : texte pseudonymisé")]
  task --> vault[("S3 coffre : chiffré, clé KMS distincte")]
  out --> bedrock["Amazon Bedrock"]
  vault --> poste["Poste autorisé : restauration des noms"]
```

```text
 Compte AWS du client
   S3 entrée --> Fargate (VPC privé, points de terminaison) --> S3 sortie (codes) --> Amazon Bedrock
                                        |
                                        +--> S3 coffre (clé KMS distincte) --> poste autorisé (vrais noms)
```

## Points clés

- Pseudonymisation locale et réversible, pas anonymisation : le RGPD continue de s'appliquer pour le client, qui
  détient le coffre (article 4(5) du RGPD, lignes directrices 01/2025 du CEPD).
- Aucune donnée ne part chez RAGbase : pas de télémétrie, pas de route vers Internet depuis la tâche.
- Fail closed : licence absente, erreur du moteur, valeur restée en clair dans un texte masqué, coffre qui ne se
  restaure pas : la tâche s'arrête et n'écrit rien.
- Achat dans AWS Marketplace : contrat annuel, licence suivie dans AWS License Manager, contrat standard SCMP, offres
  privées pour les essais.
- Limites dites clairement : la détection n'est jamais complète, les faits ne sont pas masqués, pas d'OCR pour les
  PDF scannés.

## English version

Regulated professions want generative AI on their files, but their clients' names, addresses and numbers must stay
inside their perimeter. RAGbase Shield, an open-source tool (Apache-2.0), applies local, reversible
pseudonymisation: it replaces names and identifiers with codes before the text reaches the model, and puts the real
names back into the answer in the same place. The same engine runs on the workstation (local MCP server) and, with
the AWS Marketplace listing, in the customer's own AWS account: an Amazon ECS task on AWS Fargate reads documents
from a private S3 bucket, writes the pseudonymised text to the bucket that the Amazon Bedrock pipeline reads, and
keeps the re-identification vault in a third bucket, under a separate customer managed KMS key. Private subnets with
no internet route, VPC endpoints, least-privilege IAM, no telemetry; when in doubt, the job stops and writes
nothing.

Liens : [dépôt du projet](https://github.com/ragbase/ragbase-shield),
[dossier de preuves du déploiement](CUSTOMER_DEPLOYED_FTR_PACK.md).
