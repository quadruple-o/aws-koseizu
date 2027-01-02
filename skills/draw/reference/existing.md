# Drawing what already exists

For a request that names Terraform state files, a directory or repository with
infrastructure code, or asks for "the current environment". The house style,
the layout and steps 2-7 of SKILL.md are the same; what changes is step 1:
**the architecture is read, not designed.** Nothing is filled in from the
standard picture - no NAT gateway the state does not have, no second zone, no
ECR because "ECS implies it".

## Contents

- Read it with inventory.py, never by opening the state
- From the inventory to the picture
- Edges: only what the evidence says
- Terraform code without a state
- CloudFormation, CDK and everything else: not supported
- When it does not fit on one page
- What the hand-over adds

## Read it with inventory.py, never by opening the state

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py states/network.tfstate states/app.tfstate   # one or several states
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py infra/                                      # a directory: every *.tfstate and *.tf under it
```

Paths in the request are relative to the working directory. A path that does
not exist: answer in one or two lines which one, and stop - do not draw a
standard picture instead.

**Do not `cat`, Read or Grep a `.tfstate`.** It is large, and it holds
database passwords and keys in plain text. The script prints only whitelisted
attributes, environment variables by name, and masks account IDs. Nothing from
a state reaches the diagram or the hand-over except through its output.

Several states are one system: an ID in `app.tfstate` resolves to the subnet
in `network.tfstate`, and each line says which state a resource is from
(`[network] aws_subnet.app`). A `reads another state` line names a state that
was not passed; if the inventory has no subnets because of it, draw what there
is and say in the hand-over which state is missing.

## From the inventory to the picture

| Inventory | Becomes |
| --- | --- |
| `Region`, the zones on the subnet lines | The Region box, and the zones in the labels (`az="1a, 1c"`): on each tier the zones of its subnets, on each icon the zones the inventory gives for it - a service in one zone only is `az="1aのみ"`. Terraform code that takes them from a variable: the number (`az="2AZ"`) |
| `VPC` | One VPC box each. The CIDR goes on the VPC label as usual |
| `subnets ... public / private / isolated`, with `holds:` | The tiers. A public group is the public tier; a private or isolated group that holds compute is the application tier; one that holds databases or caches is the data tier. Two groups with the same role are one tier. A tier is labelled public or private with its zones, not by the Terraform name; CIDRs only when the request asks for them |
| `aws_nat_gateway`, `aws_internet_gateway` | ONE NAT gateway icon in the public tier with the zones it is in; the internet gateway on the VPC border. Only if listed |
| `aws_vpc_endpoint` lines | The ONE 「VPC エンドポイント経由」 box, holding the services that have an endpoint AND an edge or a call from something drawn (`ecr.dkr` + `ecr.api` are one ECR icon; `logs` is CloudWatch Logs). A function outside the VPC does not use the endpoints: its edge goes to the icon in the box, not to the box (W `endpoint-from-outside`). No endpoint lines: the same services sit outside the VPC without that label. Three or more that one thing calls go into ONE `stage()` box labelled 「リージョナルサービス」 ("regional services") with ONE arrow from the caller to the box, and the hand-over lists the evidence per service; one or two have an arrow each |
| A line under `Resources` | One icon with its zones. `x2`, `x4` is still ONE icon; two only where the roles differ (`aws_rds_cluster_instance x2` with `writer=True/False` is the writer and the reader inside the cluster's frame, each with its own zone). Terraform code never says which one is the writer, and an Aurora cluster always has one: `count = 2` is a writer in the first zone and a reader in the second, and the hand-over says that the zone of the writer is assumed |
| `aws_db_instance` with `multi_az=True` | Two icons, *プライマリ* and *スタンバイ*, when the line says the primary's zone (`availability_zone=`); otherwise ONE icon with the sub-label *プライマリ／スタンバイ* and both zones - which one is where is then not in the state |
| `BOX "Audit and security"` (`aws_guardduty_detector`, `aws_securityhub_account`, `aws_inspector2_enabler`, `aws_config_configuration_recorder`, `aws_cloudtrail` ...) | ONE stage box 「監査とセキュリティ」 under the VPC (under the last stage when there is no VPC), the services in one row in the order of the `BOX` line, no edge to the workload; a bucket the line lists is the trail's log bucket, last in the row, with the one arrow CloudTrail → S3 → `layout.md` "Audit and security services". In an overview too: these icons are never dropped |
| `aws_ecs_cluster` + `aws_ecs_service` | The cluster frame, a service frame per `aws_ecs_service` and its task, as `reference/layout.md` → "ECS and EKS" draws them. Two to four services: `ContainerGrid` ("ECS and EKS in detail") with ONE row, `grid.zone("1a, 1c")` or, on the EC2 launch type, `grid.node("EC2 instance", "1a, 1c")`, and a column per service. Task and node counts are drawn only when the request asks for them. Edges listed from or to the `aws_ecs_service` attach to its service frame |
| `aws_eks_cluster` + `aws_eks_node_group` | The cluster is the "Amazon EKS cluster" frame (`frame(gricon="eks")`) in the tier its subnets are, the node group is the node box in it and the Pod stands in that, as `reference/layout.md` → "ECS and EKS" draws them; no control plane icon unless the request is about it. **An edge listed from the `aws_eks_cluster` (a security group rule, an `IRSA role` or `Pod Identity role`) is what its Pods do: it leaves the cluster frame.** What Kubernetes itself creates - the load balancer of an Ingress, DNS records - is not in a state: do not draw one, and say so in the hand-over |
| `aws_cloudwatch_log_group` (any number) | One CloudWatch Logs icon |
| `aws_acm_certificate`, `aws_secretsmanager_secret` with an edge | An icon (`arrows="none"` for a certificate on a load balancer). In an overview always, like every line of `== Edges`: without an endpoint it stands outside the VPC, under the endpoint box, and the canvas grows for it. Only in a detailed diagram that has no room left: step text, and the hand-over says it was left out |
| `not AWS` types | Outside the AWS Cloud box, if drawn at all |
| `Entry` | The 「利用者」 actor outside the AWS Cloud, with an edge to what the internet reaches first: the Route 53 record or CloudFront distribution wired in front, else the load balancer or API itself |

The main label of an icon is the AWS name, as always. The italic sub-label may
carry the resource's own name from the state (*booking-app*): that is how a
reader finds it in the console. No ARN, account ID, IP address or resource ID
(`vpc-0abc...`) goes on the page unless the request asks for it; the inventory
masks account IDs, so an account ID is drawn only as the request itself writes it.

## Edges: only what the evidence says

A state records configuration, not traffic. `inventory.py` lists an edge only
where the configuration connects two resources, and says how:

| Grade | Read from | Example |
| --- | --- | --- |
| `wired` | AWS itself connects the two | listener → target group → ECS service, event source mapping, S3 notification, SNS subscription, EventBridge target, API integration, CloudFront origin, Route 53 alias, replication |
| `allowed` | A security group rule (source group → destination group, with the port), or an IAM policy of the caller's role that names the other resource | ECS service → Aurora on tcp/5432; Lambda → DynamoDB table |
| `referenced` | The caller's configuration names it | an environment variable with the endpoint, the container image, the log group |

- **Draw every listed edge between two things you draw, and no other.** All
  three grades are drawn the same way; the grade goes into the hand-over, not
  into the line style. Terraform's `dependencies` are creation order and are
  not in the list for that reason.
- `->` is an arrow in that direction, `--` an association (`arrows="none"`).
- Solid and dashed follow SKILL.md → "Defaults": `log configuration`,
  `container image`, `replication` and `log subscription` are dashed, the rest
  solid.
- **A line under `Edges` is not optional.** Count them, and count the edges
  in the generator: the numbers match (several log groups merged into one
  icon merge their edges too). One that does not fit is a layout to redo -
  move the icon, free a face (`reference/layout.md` → "When a node's faces are
  full") - not a judgement call to report. Four functions that each name one
  table are four edges into it.
- `Permitted, not edges` is what a role shared by several resources allows
  and nothing else supports: four functions with one role are all *allowed*
  to send to the queue, and the state does not say which one does. The script
  has already taken these out of `Edges`. Draw none of them; list them in the
  hand-over. A service that appears only there is still an icon when the
  states hold a resource of it (an SES identity) - unwired.
- `Calls a role allows ...` lists services that have no resource in the
  states (Bedrock: `InvokeModel` on `*`). Draw the service and the edge when
  it is something an application calls - a model, mail, a queue, a table - and
  say in the hand-over that the policy names no resource. A `managed policy`
  line is not an edge.
- The way in is drawn as the house grid draws it: 利用者 → Route 53 → internet
  gateway → load balancer. The alias record is the evidence for Route 53 →
  load balancer; the internet gateway on that path is where the public tier's
  route says the traffic enters, not an invented hop.
- `Unwired` resources stay without an edge. Do not invent one to satisfy
  "every icon is wired": that rule is about what a request relates, and here
  the state is the request. Lint reports them as `icon-unwired` I lines, which
  is right.

## Terraform code without a state

For `*.tf` files the script prints one line per block with its file and line,
`count` / `for_each`, and the resources the block refers to. That is the
resource list; the evidence is in the blocks. Read the ones that carry it:

- `aws_lb_listener` / `aws_lb_target_group` / the `load_balancer` block of an
  ECS service: load balancer → compute
- `ingress` blocks and security group rule resources: who may reach whom
- IAM policies (`aws_iam_role_policy`, `aws_iam_policy_document`): what a role calls
- `environment` in task definitions and Lambda functions; event source
  mappings, notifications, subscriptions, integrations, origins

The same rules apply: an edge needs one of these, a bare `refers to` (a
subnet, a VPC) is placement, not communication. `count = 2` over a list of
zones is two zones; on `aws_rds_cluster_instance` it is a writer and a reader. A `module` whose source is a directory in the repository
is scanned with the rest; a registry module (`terraform-aws-modules/vpc/aws`)
is not expanded - draw what its inputs say (`azs`, `private_subnets`,
`enable_nat_gateway`) and say so. The code is what is declared, not what is
deployed: the title or subtitle says 「Terraform コードから」.

## CloudFormation, CDK and everything else

Not supported: this skill reads Terraform (states and `*.tf`) and nothing
else. When `inventory.py` finds no `*.tfstate` and no `*.tf` under the path -
a CloudFormation template, a CDK app, a repository with application code
only - do not read those files and do not present a guess as what exists.
Answer in two or three lines what was found there and that existing
environments are drawn from Terraform only, and close by asking how to go on:
with the Terraform state or code, or with the requirements in words (SKILL.md →
"Nothing to draw from?"). Then stop: no generator, no diagram.

## When it does not fit on one page

More than about twenty icons do not make a readable page. `inventory.py`
counts for you: above thirty resources that could each be an icon it prints
`== LARGE ENVIRONMENT` and an OVERVIEW in place of the full lists.

- **A `GROUP <type> xN` line is ONE icon.** Its main label is the service
  name, its italic sub-label the count: `"AWS Lambda<div><i>関数 ×8</i></div>"`,
  `"Amazon SQS<div><i>キュー ×5</i></div>"`. ECS services are an `icon()`,
  `"Amazon ECS service<div><i>×6</i></div>"`, inside the cluster frame, and the
  edges attach to that frame.
  Never one icon per member.
- **No resource names on the page of an overview**, not those of a group's members
  and not that of a single secret, bucket or table. The sub-label of a single
  resource says what it is for (*DB の認証情報*) or stays out. The names go into the
  hand-over.
- One type in two places is two groups (`GROUP aws_lambda_function x4 (in
  aws_subnet.app)` and `... x8 (outside the VPC)`): two icons, each where its
  line says.
- **Every line of the overview's `Edges` section is one edge, and there is no
  other.** The inventory has already left out what fewer than half of a group
  does (`not in the overview`, `edge not drawn -`): those are for the
  hand-over, not the page.
  - `A -> BOX "VPC endpoints"` is the ONE arrow from A to the border of the
    「VPC エンドポイント経由」 box; the `BOX ... holds:` line says which icons
    stand in that box. An edge whose line names an icon in the box
    (`aws_sns_topic -> aws_sqs_queue`) ends on that icon.
  - `A <-> B` is one edge with `arrows="both"`.
  - `only 3 of the 6 ...` under an edge is for the hand-over.
- **Copy `examples/existing_overview.py`**: it is this picture - the VPC grid
  with one group icon per tier, a second icon row in the data tier, the
  endpoint box, and the event-driven groups in a stage box outside the VPC.
- `left out:` lines (dead-letter queues, monitoring) are not drawn, except at
  most one Amazon CloudWatch icon outside the VPC with no edge.
- The request names one system or flow (「注文まわりだけ」)? Then draw that part
  in detail instead: only the members it names and what their edges reach.

- **Every line of the overview's `Resources` section is drawn.** A line that
  is not a `GROUP` is one resource of its own (the load balancer, the
  database, a cache, a search domain): give the data tier a second icon row
  for a cache and a search domain under the Aurora frame; do not drop them
  for want of room. A `GROUP` icon's sub-label always carries the count.

The hand-over of an overview carries what the page hides. So that it is not
lost in the hour between reading the inventory and writing the hand-over,
**copy the lines of `== For the hand-over` into the generator as soon as you
write it**, as a comment block:

```python
# HAND-OVER: aws_ecs_service x6: market-prod-catalog, market-prod-cart, ...
# aws_sqs_queue x5: market-prod-orders, ...
# not drawn - dead-letter queues x5: ...
```

`build.py` prints that block back at the end of every build. Every line
of it goes into the hand-over, which is your final answer (the names unchanged, the rest in the language
of the request), with the edges you left out and the sentence that a part
can be drawn in detail on request
(「注文の流れだけ、のように範囲を指定すると、その部分を 1 つずつのアイコンで描けます」).

## What the hand-over adds

Besides what step 7 of SKILL.md asks for:

- which files were read, and how many resources each held
- the edges by grade, each with its evidence in a few words (「ECS → Aurora:
  セキュリティグループ tcp/5432 と環境変数 DB_HOST」)
- what was left out or merged, what stayed unwired, and which state was missing
- the engine of each database (「Aurora PostgreSQL 16.4」): the page says "Amazon
  Aurora", and without a step panel nothing else on it names the engine
- the services in the 「監査とセキュリティ」 box, each by name, and that they are
  drawn without a line to the workload
- **always, as a line of its own:** 「この図は設定から読んだもので、通信の実績ではありません」
  (in the language of the request) - calls an application makes without an
  IAM resource, a security group rule or an environment variable naming the
  target are not in a state. The inventory's own first lines say the same;
  the reader of the hand-over has not seen them
