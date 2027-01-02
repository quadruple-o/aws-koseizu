---
name: draw
description: "Draws AWS architecture diagrams in the AWS Reference Architecture house style as a .drawio.png (an image that draw.io reopens for editing), with official AWS icons, lint-checked and rendered. Use for any request for an AWS architecture diagram: a VPC/subnet or multi-AZ layout, multi-Region or multi-account designs, a serverless, event-driven, analytics, hybrid or Bedrock AgentCore design, or a revision of an existing diagram (every later change to a diagram this skill drew goes through this skill again: pass the .drawio.png path and the change wanted, and do not edit the generator or the diagram yourself; when the user has not said which diagram, ask for its path - do not search their disk). This skill runs in its own subagent, which sees only the arguments: pass the user's request VERBATIM as the arguments (their own sentences plus the paths of files they named) and never rewrite it into a design - add no services, zone counts, CIDRs or routing of your own: the skill decides those and reports each choice — including Japanese requests such as AWS 構成図, アーキテクチャ図, VPC 図, マルチ AZ 構成図, マルチリージョン構成図, サーバーレス構成図, tfstate から構成図. Also draws what already exists, from Terraform state (one or several .tfstate) or Terraform code: pass the paths as written and do not open those files yourself (states hold secrets; the skill has its own reader). For CloudFormation or CDK call it all the same: it answers with a question, and your reply is that question - no chart of your own (Mermaid, text) unless the user then asks for one."
argument-hint: "[describe the architecture, name the .tfstate files or the directory to draw from, or give a .drawio.png to revise]"
context: fork
model: claude-haiku-5-5
---

# AWS architecture diagrams, AWS Reference Architecture style

Official AWS4 icons, laid out like the AWS architecture PDFs. The diagram is a
**Python script** that calls `scripts/awsdiagram.py`, never hand-written XML:
coordinates need arithmetic and get revised repeatedly, and a script makes a
layout change one edit instead of forty.

`scripts/build.py` turns that script into **one file, `<name>.drawio.png`** - a
normal PNG that draw.io reopens as an editable diagram, because the whole
document is inside it. There is no `.drawio` to keep: the intermediate lives in
a temp directory and is deleted, `lint.py` / `render.py` / `preview.py` read the
`.drawio.png` back, and `drawio_png.py --extract` gives the XML when something
needs it. Ship the generator and the `.drawio.png`.

`${CLAUDE_SKILL_DIR}` below is this skill's directory (`skills/draw` inside
the plugin). Everything the workflow needs — builder, lint, renderer, stencil
registry — is in it; no other plugin or MCP server is required.

## How this skill runs

The frontmatter (`context: fork`, `model: claude-haiku-5-5`) makes Claude Code
run this skill in a subagent of its own, on Claude Haiku 5.5, whatever model
the conversation uses: the skill is verified with that model, so that is the
model that draws. Two things follow for you, the one reading this:

- **The arguments are the request.** Every service, relation and way of drawing they name is drawn as they say; what
  they leave open is yours to fill in by step 1, and nothing beyond that. The conversation that called you was asked
  to pass the user's words unchanged.
- **You see none of the conversation.** The request is the arguments at the
  end of this text, and nothing else. For a revision they must name the
  `.drawio.png` (its generator is beside it) and say what to change; for an
  existing environment they must name the state files or the directory.
- **Write into the current working directory.** The generator and the `.drawio.png` go there (for a
  revision: beside the diagram being revised), unless the arguments name another place. Not a temp
  directory, not a folder you make up: the user looks for the files where they are working.
- **You cannot ask the user anything about a diagram you can draw.** Decide as step 1
  says, and report each decision in the hand-over so that it can be overruled.
- **Nothing to draw from?** The one case for a question: the arguments do not say what to
  draw or which file to read or revise, or what exists is described in CloudFormation or
  CDK and not in Terraform. Do not guess and draw nothing. Your whole answer is two or three
  lines in the language of the request: what is missing or not supported and, as its last
  line, how to go on - a question that names what would work (the path of the
  `.drawio.png`, the Terraform state or code, the requirements in words). For a
  CloudFormation template: 「Terraform の state かコードのパスを渡すか、要件を文章で書くか、
  どちらで進めますか。」 or "Shall I go on from a Terraform state or code, or from the
  requirements in words?" The conversation passes it on. The first and last line that
  step 7 gives belong to a diagram, so leave them out here.

## The request wins

Everything this skill says about how a diagram looks - tiers, zones, levels, labels, spacing - is the **default**,
for what the request does not say. When the request says how something is to be drawn (CIDRs on the subnets,
Availability Zone frames, one icon per zone, an account ID in a label), draw it that way: do not refuse, do not talk
the user out of it, do not draw the default beside it. When lint then reports a W for exactly that, declare it before
`d.save()` with the user's own words, and the W no longer counts:

```python
d.asked("subnet-cidr", "サブネットに CIDR も書いてください")
```

`reference/layout.md` → "When the request asks for something else" has the common wishes and how each is drawn. A W the
request does not ask for is a slip of yours: fix the drawing, never declare it (one exception:
what a diagram that you revise already had, step 1). Two things stay out even when asked for,
and the hand-over says so: secrets, and text that passes the page off as an AWS publication (`reference/style.md` →
"Branding").

## Requirements

- Python 3.11+ with Pillow (`pip install "pillow>=13.0.0"`) — render.py and drawio_png.py
- Chrome or Edge at the usual install path or on PATH (override: `AWSDIAGRAM_CHROME`)
- Network once: the first render caches the draw.io viewer and AWS stencils
  (10 MB, one pinned draw.io release, hash-checked) in `~/.cache/awsdiagram`;
  after that rendering is offline
- The commands below are bash; run them in the Bash tool. They say
  `python3`; on a machine where only `python` is on PATH (Windows), use that
- `python3 ${CLAUDE_SKILL_DIR}/scripts/build.py --check` says in a few seconds
  whether all of that is in place; run it before step 4 on a machine you have
  not built on

## Workflow

Copy this checklist into your reply and tick it as you go:

```
Diagram progress:
- [ ] 1 Architecture settled (services, zones, what sits inside the VPC; how the request wants things drawn)
      (revision: generator found, regenerated + diffed, baseline rendered)
      (existing environment: scripts/inventory.py run, reference/existing.md read)
- [ ] 2 Language settled: Japanese prose, AWS names verbatim (English if asked);
      form settled: the picture alone (plain=True), or with title and steps if asked
- [ ] 3 Layout planned: boundaries, lanes, one face per edge
- [ ] 4 Generator written; unfamiliar stencil names probed first (scripts/probe.py)
- [ ] 5 scripts/build.py run: no E; each W fixed, or asked for by the request
- [ ] 6 The .drawio.png Read, every inspection item passes — else fix the
      generator and go back to 5
- [ ] 7 Shipped: the .drawio.png and the .py, judgement calls reported
```

### 1. Settle the architecture

Settle what changes the picture: which services, which Availability Zones, what
has to be inside the VPC - and note every sentence of the request that says how
something is to be drawn ("The request wins"). The defaults decide the rest.

**Does the request name `.tfstate` files, a directory or repository of
Terraform code, or ask for the environment as it is?** Then the architecture is read, not
designed, and the rest of this step does not apply: run

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py <the state files, or the directory>
```

and follow `reference/existing.md` - what each line of the inventory becomes,
and which edges may be drawn (only those the inventory lists, each with its
evidence). Never open a `.tfstate` yourself: it holds passwords, and the
script prints what a diagram needs and nothing else. Nothing is filled in
from the standard picture below. Steps 2 to 7 are unchanged.

**Draw the path the request writes; do not invent another one.** Read a chain
literally: in 「A → B and C → D」 A feeds both B and C, and C goes on to D. Do
not drop a relation the request states, and do not add a route it does not (a
second Route 53 record, a bypass around the CDN): the hand-over may suggest
one, the picture does not carry it. This is about routes, not about the lines
that belong to a thing the request names: 「Aurora（ライター／リーダー）」 is a
cluster, so the dashed replication edge from the writer to the reader is drawn
although nobody wrote "replication"; an ECS service gets its dashed image
pull from ECR; a store the application was given gets the edge from the
application. Leaving one of those out because "the request did not ask for
it" is the same mistake as inventing a route.

**Every thing the request names has an icon of its own** - also a part of a
service, such as a CloudFront Function, a dead-letter queue or an ACM
certificate. A name that stands only in the sub-label of another icon, or only
in the step text, is a thing left out. When the service it belongs to has no
free face, it shares one with the others attached there (layout.md -> "Services
outside the VPC").

**A brief that gives only the application's requirements is enough.**
「コンテナで動く Web アプリの本番環境。AZ 障害でも止まらないこと、DB は
PostgreSQL 互換、静的ファイルは S3」 names no load balancer, no subnet and no
gateway. Do not send it back with questions: fill in the standard picture —
**two** Availability Zones in the Region the user names (ap-northeast-1 otherwise),
an internet-facing ALB in the public tier, one ECS service on Fargate in the
application tier, an Aurora PostgreSQL writer and reader in the data tier, a
NAT gateway in each zone, ECR (the container images) over a VPC endpoint,
Route 53 when the app has a domain — and list every choice you made in the
hand-over (step 7) so the user can overrule it. Fill in only what the
requirements imply: S3 goes in when the app stores files (static assets,
uploads), Bedrock, a cache or a queue when the brief asks for generative AI,
caching or asynchronous work — never as part of the standard picture.
**ECR comes with every ECS service, also when the request lists its services
and ECR is not among them** (「S3 と Bedrock は VPC エンドポイント経由」 still
gets ECR in that endpoint group), unless it says to leave ECR out: a container
has to pull its image from somewhere, so ECR is part of what "ECS" means, not
an extra. The S3
gateway endpoint that ECR needs for its image layers is step text, not an
S3 icon. "Survives an AZ failure" / 「AZ 障害でも止まらない」 means TWO zones
(`1a, 1c`), and three (`1a, 1c, 1d`) only when the brief gives the number
three. And say in words what a requirement chose: 「PostgreSQL 互換」 becomes
*Aurora PostgreSQL* in the step text (or the italic sub-label), not a bare
"Amazon Aurora" that leaves the reader to guess the engine.

**What goes where**, unless the request says otherwise. An architecture that
looks wrong to you is still drawn as asked, and the hand-over says what you would
change.

- A VPC is split into **tiers**: public, private application, private data - ONE
  filled `subnet()` box per tier. There is no Availability Zone frame.
- **Zones are in the labels.** Pass their names, `az="1a, 1c"`, to every `subnet()`
  and every icon in a tier; the builder writes `Private subnet (1a, 1c)` on the
  tier and `ALB (2AZ)` on the icon. A service in a single zone is `az="1aのみ"`.
  The **same role is ONE icon** with all its zones - the load balancer, the task,
  the NAT gateway; **different roles are separate icons**, each with its own zone
  (Aurora writer `az="1a"`, reader `az="1c"`; a request that says only 「Aurora」 for a
  VPC in two zones means both).
- **ECS and EKS show their levels**: ECS cluster > service > task; EKS cluster >
  Node > Pod; on the EC2 launch type the service crosses the EC2 instance box
  (copy `ecs_on_ec2.py`). One icon per role is the default.
- **Nodes, instances, Pods, tasks and containers are drawn one by one only when the
  request gives their number or names, names two or more services or Deployments, or
  asks for the detail.** Then the machines are rows, the services or Deployments
  columns across them, and `ContainerGrid` computes the boxes: `reference/layout.md`
  → "ECS and EKS in detail". Never invent an instance type, a replica count or a name
  the request does not give.
- An internet-facing load balancer and the NAT gateway sit in the public tier.
- S3, ECR, Bedrock and other regional services are reached over VPC endpoints
  rather than the NAT gateway: ONE `stage()` box labelled 「VPC エンドポイント経由」
  reached by ONE arrow, no endpoints glyph, no callout.
- Route 53, CloudFront and WAF are global: outside the Region box. So is IAM: a
  role belongs to its ACCOUNT box.
- What the request does not place on AWS - an in-house API, an on-premises system,
  a SaaS - sits outside the AWS Cloud box.

**Revising an existing diagram?** Its generator is `<same name>.py` beside the
`.drawio.png`. Rebuild it into the scratchpad and `diff` against the shipped
diagram first (`drawio_png.py --extract <shipped> <scratchpad>/a.drawio`), so
you know the generator really is the source of what shipped. No `.drawio` and no
copy made for this comparison may stay in the user's directory. Read the shipped
PNG as a baseline, then edit the generator and rebuild; never patch the XML.
An older generator may put a versioned plugin path on `sys.path`
(`.../plugins/cache/aws-koseizu/aws-koseizu/<version>/skills/draw/scripts`);
`build.py` builds with its own builder anyway and prints a NOTE naming that
line. Delete the line. **Change what the request asks for and leave the rest of
the picture as it is**: a diagram with Availability Zone frames, redundancy boxes,
tier names on its subnets, ECS as one icon or a service in the colour of an earlier
version (API Gateway in pink, `C.APP_INT`) was drawn in an earlier style, and it keeps
them unless the request asks for the current one: leave its `subnet()` calls without
`az=` and its colours as they are, and declare each check that the build then names for
what was there before you (`d.asked("az-frame", "既存の図のまま")`,
`d.asked("service-colour", "既存の図のまま")`). The declaration silences that check for the
whole picture, so look up the colour of every service you add in `reference/icons.md`. A `d.asked(..)` line whose reason the change takes
away goes too: a NOTE from the build names each one that matches nothing any more.
No generator? Rebuild one from the extracted XML (every cell is a direct child
of the layer with absolute geometry, so it maps one-to-one onto builder
calls), confirm the render matches, then make the change.

### 2. Language

Prose is Japanese by default; AWS names stay English, verbatim:

| Part | Language |
| --- | --- |
| Title, subtitle, step panel, note | 日本語 |
| Italic role sub-label under an icon (*ライター*, *注文 API*) | 日本語 |
| Stage boxes that are not AWS boundaries (取り込み, 可視化), generic actors (利用者, オンプレミス) | 日本語 |
| **An icon's main label** — the AWS service or resource name | **English, verbatim**, under the glyph (to the right of an icon on the spine whose flow drops straight down). One exception: a load balancer is labelled `ALB` / `NLB` |
| The stage box around the services reached over VPC endpoints | 日本語 「VPC エンドポイント経由」 (English diagram: "via VPC endpoints") |
| Boundary labels (AWS Cloud, VPC 10.0.0.0/16, Public subnet, Private subnet, Amazon ECS cluster, Shared services VPC, Production account) and the zones, `(1a, 1c)`, `(2AZ)` | English; only `(1aのみ)` is Japanese ("1a only" in an English diagram) |

Never translate an AWS name or bolt a Japanese word onto it; the role goes in
the italic sub-label:

```
✗  "Amazon ECS サービス"    ✗  "Amazon Aurora ライター"    ✗  "インターネットゲートウェイ"
✓  "Amazon Aurora<div><i>ライター</i></div>"                ✓  "internet gateway"
```

`label_above=True` and `label_pos="right"` each need a reason
(`reference/layout.md` → "Where the label goes"); the step panel carries the
load balancer's full name.

Bold service names inside step text (`<b>Amazon ECS</b>`) as the AWS PDFs do.
When you join Japanese step text across several string literals, keep the
spaces around English words. Write English prose only when the user asks for
an English diagram.

#### The picture alone, or with a title and numbered steps

**By default the diagram is the picture alone**: no title above it, no step
panel on its right, no numbered badges. People paste it into a document or a
slide that has its own heading and prose.

| The request | `Diagram(...)` gets |
| --- | --- |
| says nothing about a title or an explanation | `plain=True` |
| asks for a title, an explanation, a description of the flow, numbered steps (「タイトルと説明も付けて」「番号付きの説明パネルも」「手順を書いて」, "with the title and the numbered steps") | `plain=False` |
| revision of a diagram, and the request does not mention them | whatever its generator already has |

It is ONE argument and nothing else changes. Write the generator exactly as the
examples do - canvas with `panel_x`, `d.title(...)`, `d.steps([...])`, every
`d.badge_near(...)` - whichever form is asked for. With `plain=True` the
builder leaves those out of the picture, moves the drawing to the corner and
sizes the page to it; you do not recompute a coordinate, and a later "add the
title and the explanation" is the change of that one word. Do not delete the
`title()` / `steps()` / badge lines to make a plain diagram, and do not pass
`plain=False` because the example's steps look worth showing.

A plain diagram's steps are not on the page, so the hand-over carries them:
step 7.

### 3. Plan the layout

Read `reference/layout.md`, then decide before writing code: the boundary
rectangles and their coordinates, the empty lanes every edge will run through,
and **which face of each node carries which edge**. Every arrowhead lands on the
centre of a face, and a label under an icon blocks its bottom face — that one
constraint decides most of the layout.

- **VPC diagram** → layout.md "The grid": the tiers are rows, one `subnet()` per
  tier → "Subnet tiers", "Zone labels", "One icon per role". The request runs down the
  spine, the tiers' centre line: load balancer → "Load balancers", then the ECS
  service frame or the EKS cluster frame → "ECS and EKS" (numbers or names of nodes,
  Pods, services, tasks: "ECS and EKS in detail"), then the database, whose
  path forks just above the writer and the reader → "The application -> database
  path". The NAT gateway stands in the public tier without a line → "NAT gateways".
  The right of the page is for the services reached over VPC endpoints → "Regional
  services reached over VPC endpoints". Two VPCs or a hub such as Transit
  Gateway → "Hub and several VPCs". CI/CD or other services outside the VPC →
  "Services outside the VPC" (a band across the top of the Region, above the VPC).
  GuardDuty, Security Hub, Inspector, Config, CloudTrail and the like → "Audit
  and security services": ONE stage box 「監査とセキュリティ」 under the VPC, the
  services in a row, no edge to the workload.
- **Two or more Regions** (DR, active/active, global tables) → "Several
  Regions": Region boxes side by side inside one AWS Cloud, global services
  above them, a replication lane between them.
- **Two or more accounts** (Organizations, shared services, cross-account
  CI/CD) → "Several accounts": one `group_account` box per account, the
  Region and VPC boxes inside each, cross-account relations drawn as dashed
  edges with the role or resource policy named on the label.
- **No VPC** (serverless, event-driven, analytics, Bedrock AgentCore) →
  layout.md "Non-VPC diagrams": stage boxes, `label_above=True` per column,
  single-bend hops, a canvas sized to the chain. Each AgentCore capability is an
  ordinary `service()` icon labelled "AgentCore Runtime": `reference/icons.md` →
  "One service, many instances".
- **Every diagram** → layout.md "Margins": the page hugs the drawing (30 px
  under the lowest box, the panel 20 px right of the outermost one) and every
  boundary hugs what it holds. Work from the inside out — icon rows and lanes,
  then each box around them, then the canvas — and let no band stay empty.

### 4. Write the generator

Copy the closest example in `examples/` and edit it; each docstring carries its
grid numbers. The example is a layout, not a list of services: in a new diagram,
S3, Bedrock and any other service that the request neither names nor implies goes
out. The standard picture above (load balancer, NAT gateways, ECR with ECS) stays:

| Example | Covers |
| --- | --- |
| `multi_az_alb_ecs_aurora.py` | multi-AZ VPC with ECS on Fargate: three tiers with their zones in the labels, one ALB and one NAT gateway icon `(2AZ)`, ECS cluster > service > task, one drop down the spine that forks above the Aurora writer (1a) and reader (1c), S3 / ECR / Bedrock in one "via VPC endpoints" box reached by one arrow, Route 53 outside the Region |
| `serverless_api.py` | no VPC: CloudFront → API Gateway → Lambda → DynamoDB, stage boxes |
| `hybrid_dx_vpn_tgw.py` | Direct Connect / VPN → Transit Gateway → two VPCs, on-premises box |
| `multi_region_dr.py` | two Regions side by side, Route 53 failover, Aurora Global Database, S3 replication |
| `multi_account_cicd.py` | three accounts: tooling → dev / prod, cross-account IAM roles in the account's band OUTSIDE the Region box, shared ECR |
| `agentcore_agent.py` | Bedrock AgentCore: Runtime / Gateway / Memory / Identity as plain icons, Cognito, Knowledge Bases, an in-house API in a Corporate data center box outside the AWS Cloud |
| `eks_managed_nodes.py` | the same VPC with Amazon EKS: cluster frame > one Node box (Amazon EC2, `(2AZ)`) > Pod, no control plane (drawn only when the request is about it); the ALB, the database path and the endpoint arrow all on the cluster frame |
| `eks_nodes_and_pods.py` | EKS in DETAIL, `ContainerGrid`: two nodes in a managed node group as rows, three Deployments as columns, their Pods where they cross, a queue in the endpoint box. Also the one to copy for two node groups |
| `ecs_on_ec2.py` | ECS on the EC2 LAUNCH TYPE, one icon per role, `ContainerGrid`: one `EC2 instance (2AZ)` box as a row, the service as a column across it, the task where they cross. For several instances or services add rows and columns |
| `ecs_fargate_services.py` | ECS on Fargate in DETAIL, `ContainerGrid`: three services with their tasks, one row per zone, the two containers of a task, one ALB in front of two services |
| `existing_overview.py` | overview of a LARGE existing environment (`inventory.py` prints `== LARGE ENVIRONMENT`): one icon per `GROUP` line with the count in the sub-label (*サービス ×6*), a second icon row in the data tier, the endpoint box that takes ONE arrow per source, the event-driven groups in a stage box outside the VPC, the `# HAND-OVER:` block |

`reference/builder-api.md` lists every builder call, its arguments, the colour
constant per service, and the text budgets (subtitle, step text, note) — the
builder warns when text overflows them.

- Default to `service()`, the filled square. Use line-art `icon()` only where
  the official package has no service icon: internet / NAT / customer gateways,
  Transit Gateway attachments, EC2 instances (`instance2`), an ECS task
  (`ecs_task`), a Pod (`container_1`), the RDS M / S / R cylinders, generic
  actors. A VPC endpoint is not drawn as a glyph at all.
  `reference/icons.md` has the table and the names that render as something
  else.
- **Take the colour of a service from `reference/icons.md` → "Colour per service"**,
  not from its neighbours or from memory: `waf` is `C.SECURITY`, `api_gateway`,
  `redshift` and `kinesis_data_streams` are `C.NETWORK`, `cloudtrail` and `config` are
  `C.APP_INT` (W `service-colour`).
- The registry keeps the older name of a redrawn icon (W `stencil-superseded`) and names
  with no picture, `iam`, `kms`, `iam_role` (W `stencil-empty`). Use the current one:
  `identity_and_access_management`, `key_management_service`, `icon("role")`,
  `quick_suite` (not `quicksight`), `certificate_manager_3` (not
  `certificate_manager` / `certificate_manager_2`), `cloudwatch_2` (not
  `cloudwatch`), `group_vpc2` (not `group_vpc`). A name for something INSIDE a
  service - `cloudfront_functions`, `lambda_function`, `glue_crawlers`,
  `queue`, `topic` - is line art: `icon()`, never `service()` (W
  `resource-as-service`).
- Probe every stencil name you have not used before — several real names draw
  the wrong thing, and `save()` cannot tell:

  ```bash
  python3 ${CLAUDE_SKILL_DIR}/scripts/probe.py --grep gateway                                   # names containing a word
  python3 ${CLAUDE_SKILL_DIR}/scripts/probe.py transit_gateway customer_gateway -o probe.png    # see what they draw as; Read it
  ```
- Name files after the task (`orders-api.py` -> `orders-api.drawio.png`), never
  `out.py`: the scratchpad and the repo root are shared with other agents.
- The examples find the builder relative to `examples/`. In your copy delete
  that `sys.path.insert(...)` line: `build.py` runs the generator with this
  skill's builder already imported, so `from awsdiagram import C, Diagram`
  just works. Do not write the plugin's path into the script instead — it
  contains the plugin version, and the next release would rebuild the diagram
  with this version's builder. Run the generator through `build.py`, not on
  its own.
- Write the script with the Write tool (a bash heredoc mangles Japanese and
  backslashes on Windows) and keep every `print()` ASCII — a Windows console
  is often cp932.

### 5. Build

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/build.py <name>.py
```

One command: it runs the generator into a temporary `.drawio`, lints it,
renders it with headless Chrome and writes `<name>.drawio.png` beside the
generator. Nothing else is left behind.

`save()` refuses to write if any stencil name is unknown — the first gate.
`lint.py` is the second. Each finding names the cell, the rule and where to read
the right picture:

- **E** - the diagram is broken. It stops the build before Chrome runs; fix it.
- **W** - the drawing is not what this skill draws. Ask one question about each:
  *do the request's own words ask for this?* **No**: change the generator and
  rebuild. **Yes**: keep it and add the `d.asked("<check>", "<the user's words>")`
  line the build prints; the W becomes an I. If it prints no such line, the W cannot be
  asked for: things touch, overlap or do not fit their place, so move them until the
  wish fits (or it is `aws-publication`: take the text out).
- **I** - for review (an `icon-unwired` I is a question: should this icon have an
  edge? - see "Defaults").

A build with a W left ends with `NOT CLEAN`: rebuild until that line is gone. If one
W survives three rebuilds, hand the diagram over all the same and name what is
left and why. A `NOTE:` line names a line in the generator to delete (a `sys.path`
line, a `d.asked(..)` that matches nothing) or private subnets labelled
"application" and "data": in a new diagram give them `label="Private subnet"`, in a
revision leave them.
`--lint-only` skips the render while you are still moving boxes around.

### 6. Inspect — loop until clean

**Do not hand over a diagram you have not seen.** The defects that matter are
invisible in the XML and obvious in the render, and lint is an approximation.

Read `<name>.drawio.png` — it is exactly the canvas at 2x, so nothing can be
cut off — and crop every area you changed, because the Read tool shrinks a
5000 px image to 2000 px and a 7 px gap only shows up in a crop:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/render.py <name>.drawio.png -o crop.png --crop X0,Y0,X1,Y1 --zoom 3
```

Check every item (what the request asked to have drawn differently is right as
asked); if any fails, fix the generator and return to step 5. Two or three rounds
is normal.

- every arrowhead on the centre of a face; no edge crossing a label; crossings show arcs
- the application → database path is one drop down the spine with a short
  fork above the database icons - no lane beside the tiers; nothing the
  request does not place on AWS (an in-house API, an on-premises system) inside
  the AWS Cloud box; no IAM role, Route 53 or CloudFront inside a Region box
- no two lines that read as one: each `edge-parallel-close` I line is a pair
  under 20 px apart over a long run - right for the short fan out of one face,
  otherwise give each its own lane
- subnets: one filled box per tier, its zones named in the label; the load balancer
  and the NAT gateway inside the public tier; no Availability Zone frames
- every icon in a tier says its zones, itself or in the box around it; one icon per
  role - never the same icon twice for two zones; writer and reader apart
- ECS shows cluster > service > task, EKS cluster > Node > Pod, the edges on the
  service frame (ECS) or the cluster frame (EKS). In detail: each service or
  Deployment crosses every node it runs on, the edges are on those columns, and every
  number and name in the picture is in the request
- an icon on the spine whose flow drops straight to the tier below has its label to
  the RIGHT and the drop is one vertical line with no bend
- the services reached over VPC endpoints are ONE `stage()` box labelled 「VPC
  エンドポイント経由」, centred on the caller's row, with ONE straight arrow from
  the caller's right-face centre to the box's left-border centre: no arrow per
  service, no endpoints glyph, no callout
- no two labels touching; step badges clear of lines and of group labels
- no text overflowing its box: subtitle, step panel, note, boundary labels
- Japanese: no tofu (□), bold renders in both scripts, no line starts with ー or a small kana
- every icon's main label is the AWS name verbatim, nothing appended
- every icon has an edge, NAT gateways excepted; dashed only on logs, pulls,
  replication and control-plane hops
- no slack: the page ends 30 px under the lowest box and 20 px before the
  panel; every boundary hugs what it holds with the numbers "The grid" and
  "Margins" give (30 px box-in-box, 40 px past a label); no empty band between
  nested borders; nothing under the drawing — no footer, no disclaimer line

To poke at the viewer in a real browser instead, see
`reference/known-issues.md` → "Interactive preview (Playwright)".

### 7. Ship

"The hand-over" is your final answer. The conversation that called you sees that
text and nothing else of your work, so everything these pages say the hand-over
carries is written there, in full.

Hand over a build without an E whose render you have read: `<name>.drawio.png`
and the generator `<name>.py`, and nothing else.
The PNG opens in any viewer and reopens in draw.io as an editable diagram;
`drawio_png.py --verify` says the document is in there, and
`drawio_png.py --extract` gets it out. Say which judgement calls you made: what
you filled in, why a service sits where it does, what you simplified - and, in one
line, what you drew differently from the default because the request asked for it.

For a plain diagram (`plain=True`, the default) the hand-over also carries
what the page does not: the flow, as the numbered sentences you wrote for
`d.steps([...])`, and one line saying that the title and a numbered
explanation panel can be added to the picture on request
(「タイトルと番号付きの説明パネルを図に入れることもできます」).

**Write the whole hand-over in the language of the request** - a Japanese
request gets a Japanese hand-over from its first line to its last, whatever
language the tool output, this skill and your own notes are in. A Japanese
hand-over begins 「図を描きました。」 (a revision: 「図を直しました。」) - `build.py`
prints that sentence and the closing line at the end of a build; write
the rest between them. This holds for the smallest revision too. Before you
send it, read its first sentence: if the request was Japanese and that
sentence is English, rewrite the hand-over. Give both files as
absolute paths, and end the hand-over with this line, in
the language of the request (the conversation that called you has not read
this skill, and would otherwise patch the generator by hand, without the
rules above): 「この図を直すときは、aws-koseizu:draw スキルをもう一度呼び、
この `.drawio.png` のパスと直したい点を渡してください（生成スクリプトを直接編集しない）。」

## Defaults

The builder draws most of the house style and `lint.py` checks it. Four defaults
are left that no script can judge. Like everything else here they hold where the
request says nothing else ("The request wins"):

- **Every icon is wired to what the request relates it to.** A service the
  request says another one calls, reads, writes, caches for, logs to or
  protects gets an edge to or from that icon (`arrows="none"` for a pure
  association: a WAF, a certificate or a CloudFront Function belongs to CloudFront, so
  its line goes there and not to the origin). A cache or database put into the
  application tier is there for the application, so the edge from the compute
  icon (the ECS SERVICE frame, the EKS cluster frame; in the detailed picture the
  column; in an overview with one ×N icon the cluster frame) is part of adding it, in the same edit. Two
  kinds of icon go without a line, and no other inherits the exception: a NAT
  gateway (the step panel carries the egress story) and a monitoring or audit
  service that everything in the diagram reports to (an audit or security service
  stands in the 「監査とセキュリティ」 box). "The step panel describes it" is not a reason, and neither is a
  neighbour whose faces are full (`reference/layout.md` → "When a node's faces
  are full"). Each `icon-unwired` I line from lint asks this about one icon.
- **Solid for the main path, dashed for the secondary flows.** The path the
  request writes, and the calls an application makes to its data stores or
  models, are solid. Log delivery, image pulls, replication, and asynchronous
  or control-plane hops (token validation, AssumeRole) are dashed. The one
  arrow to the VPC-endpoint box is dashed when the box holds only what pulls
  and logs reach (ECR, CloudWatch Logs) and solid when it holds a service the
  application calls (Bedrock, S3 objects).
- **What the request does not place on AWS sits outside the AWS Cloud box.**
  An in-house or existing business API (「社内 API」), an on-premises system,
  a third-party SaaS is not an AWS service: a Corporate data center box
  (`group_corporate_data_center`) beside the Cloud box for something in-house,
  a plain generic icon (`traditional_server`, `generic_application`) for a
  SaaS, and the edge from the AWS side crosses the Cloud border. The Lambda
  function that calls the in-house API stays inside; the API does not. Lint
  knows the box and the server glyph (W `onprem-in-cloud`), not what 「社内
  API」 means.
- **Nothing that identifies a real account or person, and nothing under the
  drawing.** Label accounts and roles by what they are for (Production account) and
  leave account IDs, ARNs and personal names out - they are drawn only when the
  request explicitly asks for them on the page, exactly as it writes them. Lint
  finds a 12-digit ID or an ARN (W `account-id`), the AWS logo, a copyright line or a
  disclaimer (W `branding`); it cannot find a name. The drawing is the last thing on
  the page: no footer line, unless the request asks for one.

## Files

| Path | Use | Contents |
| --- | --- | --- |
| `scripts/awsdiagram.py` | import | The builder: `Diagram` (`group`, `subnet`, `frame`, `stage`, `callout`, `service`, `icon`, `edge`, badges, panel; `asked` for what the request wants drawn differently), `ContainerGrid` for EKS and ECS in detail, colour constants `C`, stencil check in `save()`, overflow warnings |
| `scripts/build.py` | run | Generator → `.drawio.png` in one step: generate, lint, render, embed. The only command a normal diagram needs |
| `scripts/probe.py` | run | Look up stencil names; render a sheet of what they draw as |
| `scripts/inventory.py` | run | An existing environment as an inventory: one or several `.tfstate` files (network, resources, edges with their evidence, secrets left out), or the blocks of `*.tf` files |
| `scripts/lint.py` | run | Structure, geometry and house-style checks on a `.drawio.png` or `.drawio`; its docstring lists every check |
| `scripts/render.py` | run | Headless-Chrome render to PNG, exactly the canvas; `--crop` for the close-ups; caches the viewer |
| `scripts/drawio_png.py` | run | The `.drawio.png` container: `--verify`, `--extract` |
| `scripts/preview.py` | run | Local viewer page for interactive checks |
| `scripts/requirements.txt` | read | Python dependencies |
| `reference/builder-api.md` | read | Every builder call, arguments, text budgets, colour per service |
| `reference/layout.md` | read | What to do when the request asks for something else; grid recipe, subnet tiers, zone labels, ECS and EKS, the same in detail, load balancers, regional services over VPC endpoints, one edge per face, lanes, frames, hubs, several Regions, several accounts, services outside the VPC, non-VPC diagrams |
| `reference/icons.md` | read | Service vs resource icons, names that lie, actors, group icons, colour per service |
| `reference/style.md` | read | Exact colours, sizes as ratios of the icon; which official look this is |
| `reference/existing.md` | read | Drawing what already exists: from the inventory to the picture, which edges the evidence allows, Terraform code without a state, what is not supported (CloudFormation, CDK), too much for one page, what the hand-over adds |
| `reference/known-issues.md` | read | Rendering cache, Playwright preview, shared-environment traps |
| `reference/aws4-shapes.json` | data | The stencil registry `save()`, `lint.py` and `probe.py` check names against |
| `examples/*.py` | copy | Worked generators with grid numbers in their docstrings |
| `evals/evals.json` | read | Test scenarios for this skill (see the plugin's `tests/README.md`) |
