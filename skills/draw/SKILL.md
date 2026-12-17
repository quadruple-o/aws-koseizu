---
name: draw
description: "Draws AWS architecture diagrams in the AWS Reference Architecture house style as a .drawio.png - an image that draw.io reopens as an editable diagram - with official AWS icons, lint-checked and rendered before hand-over. Use for any request for an AWS architecture diagram: a VPC/subnet or multi-AZ layout, multi-Region or multi-account designs, a serverless, event-driven, analytics, hybrid or Bedrock AgentCore design, or a revision of an existing diagram (every later change to a diagram this skill drew goes through this skill again: pass the .drawio.png path and the change wanted, and do not edit the generator or the diagram yourself; when the user has not said which diagram, ask them for its path - do not search their disk for one). This skill runs in its own subagent, which sees only the arguments: pass the user's request VERBATIM as the arguments (their own sentences, unchanged, plus the paths of any files they named) and never rewrite it into a design - add no services, zone counts, CIDRs or routing of your own, because the skill decides what the requirements imply and reports each choice — including Japanese requests such as AWS 構成図, アーキテクチャ図, VPC 図, マルチ AZ 構成図, マルチリージョン構成図, サーバーレス構成図, tfstate から構成図. Also draws what already exists, from Terraform state files (one or several .tfstate) or a repository's Terraform code (not CloudFormation or CDK): pass the paths as written and do not open those files yourself (a state holds secrets; the skill has its own reader)."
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

- **The arguments may have been rewritten on the way in.** The conversation that called you is asked to pass the
  user's words unchanged, but a model sometimes turns them into a design ("ALB in two AZs, CloudFront in front of
  S3, ACM ..."). Draw what the requirements imply by step 1 of this skill, not every service such a paraphrase
  lists: a service the standard picture does not include and no requirement asks for stays out, and the hand-over
  says so.
- **You see none of the conversation.** The request is the arguments at the
  end of this text, and nothing else. For a revision they must name the
  `.drawio.png` (its generator is beside it) and say what to change; for an
  existing environment they must name the state files or the directory. If
  they do not say what to draw or which file to read or revise, do not guess:
  answer in one or two lines what is missing, and stop.
- **Write into the current working directory.** The generator and the `.drawio.png` go there (for a
  revision: beside the diagram being revised), unless the arguments name another place. Not a temp
  directory, not a folder you make up: the user looks for the files where they are working.
- **You cannot ask the user anything.** Decide as step 1 says, and report each
  decision in the hand-over so that it can be overruled.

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
- [ ] 1 Architecture settled (services, AZ count, what sits inside the VPC)
      (revision: generator found, regenerated + diffed, baseline rendered)
      (existing environment: scripts/inventory.py run, reference/existing.md read)
- [ ] 2 Language settled: Japanese prose, AWS names verbatim (English if asked);
      form settled: the picture alone (plain=True), or with title and steps if asked
- [ ] 3 Layout planned: boundaries, lanes, one face per edge
- [ ] 4 Generator written; unfamiliar stencil names probed first (scripts/probe.py)
- [ ] 5 scripts/build.py run: lint clean of E and W, .drawio.png written
- [ ] 6 The .drawio.png Read, every inspection item passes — else fix the
      generator and go back to 5
- [ ] 7 Shipped: the .drawio.png and the .py, judgement calls reported
```

### 1. Settle the architecture

Ask only what changes the picture: which services, how many AZs, what has to be
inside the VPC. Do not ask about styling — this skill fixes it.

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

**A brief that gives only the application's requirements is enough.**
「コンテナで動く Web アプリの本番環境。AZ 障害でも止まらないこと、DB は
PostgreSQL 互換、静的ファイルは S3」 names no load balancer, no subnet and no
gateway. Do not send it back with questions: fill in the standard picture —
**two** Availability Zones in the Region the user names (ap-northeast-1 otherwise),
an internet-facing ALB in the public tier, one ECS service on Fargate in the
application tier, an Aurora PostgreSQL writer and reader in the data tier, a
NAT gateway per zone, ECR (the container images) over a VPC endpoint,
Route 53 when the app has a domain — and list every choice you made in the
hand-over (step 7) so the user can overrule it. Fill in only what the
requirements imply: S3 goes in when the app stores files (static assets,
uploads), Bedrock, a cache or a queue when the brief asks for generative AI,
caching or asynchronous work — never as part of the standard picture.
**ECR comes with every ECS service, also when the request lists its services
and ECR is not among them** (「S3 と Bedrock は VPC エンドポイント経由」 still
gets ECR in that endpoint group): a container has to pull its image from
somewhere, so ECR is part of what "ECS" means, not an extra. The S3
gateway endpoint that ECR needs for its image layers is step text, not an
S3 icon. "Survives an AZ failure" / 「AZ 障害でも止まらない」 means TWO zones:
draw a third only when the brief gives the number three - the grid, the
corridor and the redundancy boxes in `reference/layout.md` are for two. And
say in words what a requirement chose: 「PostgreSQL 互換」 becomes *Aurora
PostgreSQL* in the step text (or the italic sub-label), not a bare "Amazon
Aurora" that leaves the reader to guess the engine. Ask only when two readings give different
pictures: a serverless rather than a container platform, an existing VPC to
draw into, a second Region.

Sanity-check the architecture and say so if it is wrong (an ECS service inside a VPC is ONE
filled `ecs` square on the corridor labelled *サービス*, in a `multi_az()`
redundancy box — never one square per AZ, which reads as two services, and
never a cluster frame around a service frame around a task, which is three
names for one thing; a load balancer is the same picture, one
`elastic_load_balancing` square in a redundancy box, inside the public tier
when it is internet-facing; the NAT gateways sit in the public tier too, one
per zone; regional services like S3, ECR and Bedrock are reached over VPC
endpoints rather than the NAT gateway — drawn as ONE group (a `stage()` box
labelled 「VPC エンドポイント経由」) reached by ONE arrow from the calling icon,
with no endpoints glyph and no callout; Route 53, CloudFront and
WAF are global and sit outside the Region box, and so does IAM: a role belongs
to its ACCOUNT box, never to the Region box inside it; something the request
does not place on AWS - an in-house API, an on-premises system, a SaaS - sits
outside the AWS Cloud box altogether).

A VPC is split into **tiers, not CIDRs**: a public tier, a private application
tier and a private data tier, ONE filled `subnet()` box per tier — not one per
Availability Zone — stacked as rows, each crossing the corridor between the two
AZ columns.
Settle which tier every resource lives in, and which resources are one thing
spanning the zones (one icon on the corridor) rather than one per zone: that,
not the address plan, is what the diagram has to show.

**Revising an existing diagram?** Its generator is `<same name>.py` beside the
`.drawio.png`. Rebuild it into the scratchpad and `diff` against the shipped
diagram first (`drawio_png.py --extract <shipped> a.drawio` and compare), so
you know the generator really is the source of what shipped. Read the shipped
PNG as a baseline, then edit the generator and rebuild; never patch the XML.
An older generator may put a versioned plugin path on `sys.path`
(`.../plugins/cache/aws-koseizu/aws-koseizu/<version>/skills/draw/scripts`);
`build.py` builds with its own builder anyway and prints a NOTE naming that
line. Delete the line, and say in the hand-over what the current house style
changed in the picture.
No generator? Rebuild one from the extracted XML (every cell is a direct child
of the layer with absolute geometry, so it maps one-to-one onto builder
calls), confirm the render matches, then make the change.

### 2. Language

Prose is Japanese by default; AWS names stay English, verbatim:

| Part | Language |
| --- | --- |
| Title, subtitle, step panel, note | 日本語 |
| Italic role sub-label under an icon (*ライターインスタンス*, *サービス（AWS Fargate）*) | 日本語 |
| Stage boxes that are not AWS boundaries (取り込み, 可視化), generic actors (利用者, オンプレミス) | 日本語 |
| **An icon's main label** — the AWS service or resource name | **English, verbatim**, under the glyph (to the right of a corridor icon whose flow drops straight down). One exception: a load balancer is labelled `ALB` / `NLB` |
| The stage box around the services reached over VPC endpoints | 日本語 「VPC エンドポイント経由」 (English diagram: "via VPC endpoints") |
| Boundary labels (AWS Cloud, VPC 10.0.0.0/16, Public subnet, Private subnet / application, Availability Zone ap-northeast-1a, Shared services VPC, Production account) | English |

Never translate an AWS name or bolt a Japanese word onto it; the role goes in
the italic sub-label:

```
✗  "Amazon ECS サービス"    ✗  "Amazon Aurora ライターインスタンス"    ✗  "インターネットゲートウェイ"
✓  "Amazon ECS<div><i>サービス（AWS Fargate）</i></div>"                ✓  "internet gateway"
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

- **VPC diagram** → layout.md "The grid": AZs on COLUMNS, tiers on ROWS that
  cross them, a 180 px corridor column between the AZ boxes. One `subnet()` per
  tier for the whole VPC, stacked, labelled by the tier → "Subnet tiers"; the
  public tier holds the load balancer on its first icon row and a NAT
  gateway in each zone half on a second → "Load balancers". A NAT gateway is
  drawn and left unwired → "NAT gateways". Stacking the tiers leaves the right
  of the page for the services reached over VPC endpoints, grouped in one box
  and reached by one arrow → "Regional services reached over VPC endpoints".
  The application → database path goes DOWN the corridor from the ECS service
  and forks inside the data tier, just above the database icons → "The
  application -> database path". Everything that spans the AZs is ONE icon
  centred on the corridor → "One icon per logical resource", wrapped in a grey
  dashed `multi_az()` box that says it runs in every zone → "Redundancy boxes";
  a `frame()` in the service's colour is only for a resource that holds several
  DIFFERENT icons, such as an Aurora DB cluster → "Frames: a resource that
  holds several icons". Two VPCs or a hub such as Transit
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
grid numbers:

| Example | Covers |
| --- | --- |
| `multi_az_alb_ecs_aurora.py` | multi-AZ VPC, three tiers spanning both zones: one load balancer icon and one ECS service icon on the corridor, each in a redundancy box → one drop down the corridor from the ECS box that forks above the Aurora DB cluster frame's writer and reader in their zone halves, a NAT gateway per zone in the public tier, the load balancer's label to the right of its glyph so the drop to ECS is one straight line, S3 / ECR / Bedrock in one "via VPC endpoints" box reached by one arrow, Route 53 outside the Region |
| `serverless_api.py` | no VPC: CloudFront → API Gateway → Lambda → DynamoDB, stage boxes |
| `hybrid_dx_vpn_tgw.py` | Direct Connect / VPN → Transit Gateway → two VPCs, on-premises box |
| `multi_region_dr.py` | two Regions side by side, Route 53 failover, Aurora Global Database, S3 replication |
| `multi_account_cicd.py` | three accounts: tooling → dev / prod, cross-account IAM roles in the account's band OUTSIDE the Region box, shared ECR |
| `agentcore_agent.py` | Bedrock AgentCore: Runtime / Gateway / Memory / Identity as plain icons, Cognito, Knowledge Bases, an in-house API in a Corporate data center box outside the AWS Cloud |
| `eks_managed_nodes.py` | Amazon EKS: ALB → Pods → Aurora in a multi-AZ VPC; ONE "Amazon EKS cluster" frame (`gricon="eks"`) in the private application tier crossing both zones, with a managed node (`group_ec2_instance_contents`) and its Pod in each zone half, and no control plane (drawn only when the request is about it); the ALB, the database path and the endpoint arrow all on the cluster frame |
| `existing_overview.py` | overview of a LARGE existing environment (`inventory.py` prints `== LARGE ENVIRONMENT`): one icon per `GROUP` line with the count in the sub-label (*サービス ×6*), a second icon row in the data tier, the endpoint box that takes ONE arrow per source, the event-driven groups in a stage box outside the VPC, the `# HAND-OVER:` block |

`reference/builder-api.md` lists every builder call, its arguments, the colour
constant per service, and the text budgets (subtitle, step text, note) — the
builder warns when text overflows them.

- Default to `service()`, the filled square. Use line-art `icon()` only where
  the official package has no service icon: internet / NAT / customer gateways,
  Transit Gateway attachments, EC2 instances (`instance2`), the RDS M / S / R
  cylinders, generic actors. The ECS service is a filled `ecs` square, not
  `ecs_task`, and a VPC endpoint is not drawn as a glyph at all.
  `reference/icons.md` has the table and the names that render as something
  else.
- The registry keeps the older name of a redrawn icon, and `save()` accepts it;
  `lint.py` reports it as a W (`stencil-superseded`). Use the current one:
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
`lint.py` is the second, and it is where the house style is checked: the
document structure draw.io needs, the stencil choice, where things may sit
(subnet tiers, load balancers, global services, what is not on AWS), how the
edges run (arrowheads on face centres, the database path, one arrow to the
endpoint group, no line through a label or on top of another), text past its
box, slack around the drawing, and branding or account IDs on the page. Each
finding names the cell, the rule and where to read the right picture. An E
stops the build before Chrome runs; fix
every E and W, the I lines are for review (an `icon-unwired` I is a question:
should this icon have an edge? - see Hard rules). **A build that leaves a W
ends with a `NOT CLEAN` line, and a diagram that is NOT CLEAN is not handed
over**: change the generator and rebuild until no W is left. A W is never a
judgement call to report in the hand-over; if one survives three rebuilds,
stop and tell the user which one and why, instead of shipping the diagram. A
`NOTE:` line names a `sys.path` line in the generator to delete.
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

Check every item; if any fails, fix the generator and return to step 5. Two or
three rounds is normal.

- every arrowhead on the centre of a face; no edge crossing a label; crossings show arcs
- the application → database path is one drop down the corridor with a short
  fork above the database icons - no lane beside the tiers; nothing the
  request does not place on AWS (an in-house API, an on-premises system) inside
  the AWS Cloud box; no IAM role, Route 53 or CloudFront inside a Region box
- no two lines that read as one: each `edge-parallel-close` I line is a pair
  under 20 px apart over a long run - right for the short fan out of one face,
  otherwise give each its own lane
- subnets: one box per tier for the VPC, stacked, filled, crossing the
  corridor, labelled by the tier and not by a CIDR; the load balancer and the
  NAT gateways inside the public tier
- one icon per logical resource, centred on the corridor, inside a grey
  `multi_az()` box that crosses both AZ borders; two icons only where the zones
  really differ (NAT gateway, Aurora writer / reader)
- a corridor icon whose flow drops straight to the tier below has its label to
  the RIGHT and the drop is one vertical line with no bend; the label of an
  icon whose right face carries an edge stays under the glyph
- the services reached over VPC endpoints are ONE `stage()` box labelled 「VPC
  エンドポイント経由」, centred on the caller's row, with ONE straight arrow from
  the caller's right-face centre to the box's left-border centre: no arrow per
  service, no endpoints glyph, no callout; the opposite (left) face's edge
  leaves off-centre so the two do not read as one line through the icon
- no two labels touching; step badges clear of lines and of group labels
- no text overflowing its box: subtitle, step panel, note, boundary labels
- Japanese: no tofu (□), bold renders in both scripts, no line starts with ー or a small kana
- every icon's main label is the AWS name verbatim, nothing appended
- every icon has an edge, NAT gateways excepted; dashed only on logs, pulls,
  replication and control-plane hops
- no slack: the page ends 30 px under the lowest box and 20 px before the
  panel; every boundary hugs what it holds with the numbers "The grid" and
  "Margins" give (30 px box-in-box, 40 px past a label, 60 px for the AZ box
  around a tier); no empty band between nested borders; nothing under the
  drawing — no footer, no disclaimer line

To poke at the viewer in a real browser instead, see
`reference/known-issues.md` → "Interactive preview (Playwright)".

### 7. Ship

Only a build that ended without `NOT CLEAN` and a render you have read are
handed over. Hand over `<name>.drawio.png` and the generator `<name>.py`, and nothing else.
The PNG opens in any viewer and reopens in draw.io as an editable diagram;
`drawio_png.py --verify` says the document is in there, and
`drawio_png.py --extract` gets it out. Say which judgement calls you made: how
the load balancer was depicted, why a service sits where it does, what you
simplified.

For a plain diagram (`plain=True`, the default) the hand-over also carries
what the page does not: the flow, as the numbered sentences you wrote for
`d.steps([...])`, and one line saying that the title and a numbered
explanation panel can be added to the picture on request
(「タイトルと番号付きの説明パネルを図に入れることもできます」).

**Write the whole hand-over in the language of the request** - a Japanese
request gets a Japanese hand-over from its first line to its last, whatever
language the tool output, this skill and your own notes are in. A Japanese
hand-over begins 「図を描きました。」 (a revision: 「図を直しました。」) - `build.py`
prints that sentence and the closing line at the end of a clean build; write
the rest between them. This holds for the smallest revision too. Before you
send it, read its first sentence: if the request was Japanese and that
sentence is English, rewrite the hand-over. Give both files as
absolute paths, and end the hand-over with this line, in
the language of the request (the conversation that called you has not read
this skill, and would otherwise patch the generator by hand, without the
rules above): 「この図を直すときは、aws-koseizu:draw スキルをもう一度呼び、
この `.drawio.png` のパスと直したい点を渡してください（生成スクリプトを直接編集しない）。」

## Hard rules

Most of the house style is not yours to remember: the builder draws it and
`lint.py` checks it. An E or a W names the cell, the rule it breaks and the
`reference/layout.md` section that draws it right, and a diagram that still
has one is not handed over (step 5). Four rules are left, because no script
can judge them:

- **Every icon is wired to what the request relates it to.** A service the
  request says another one calls, reads, writes, caches for, logs to or
  protects gets an edge to or from that icon (`arrows="none"` for a pure
  association: a WAF on CloudFront). A cache or database put into the
  application tier is there for the application, so the edge from the compute
  icon (or its redundancy box) is part of adding it, in the same edit. Two
  kinds of icon go without a line, and no other inherits the exception: a NAT
  gateway (one in each zone's half of the public tier; the step panel carries
  the egress story) and a monitoring or audit service that everything in the
  diagram reports to (an audit or security service stands in the
  「監査とセキュリティ」 box). "The step panel describes it" is not a reason, and neither is a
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
  drawing.** Label accounts and roles by what they are for (Production
  account), and leave personal names out. Lint finds a 12-digit ID or an ARN
  (W `account-id`) and AWS branding or a disclaimer in its place (W
  `branding`); it cannot find a name. The drawing is the last thing on the
  page: no footer line.

## Files

| Path | Use | Contents |
| --- | --- | --- |
| `scripts/awsdiagram.py` | import | The builder: `Diagram` (`group`, `subnet`, `az`, `multi_az`, `frame`, `stage`, `callout`, `service`, `icon`, `edge`, badges, panel), colour constants `C`, stencil check in `save()`, overflow warnings |
| `scripts/build.py` | run | Generator → `.drawio.png` in one step: generate, lint, render, embed. The only command a normal diagram needs |
| `scripts/probe.py` | run | Look up stencil names; render a sheet of what they draw as |
| `scripts/inventory.py` | run | An existing environment as an inventory: one or several `.tfstate` files (network, resources, edges with their evidence, secrets left out), or the blocks of `*.tf` files |
| `scripts/lint.py` | run | Structure, geometry and house-style checks on a `.drawio.png` or `.drawio`; its docstring lists every check |
| `scripts/render.py` | run | Headless-Chrome render to PNG, exactly the canvas; `--crop` for the close-ups; caches the viewer |
| `scripts/drawio_png.py` | run | The `.drawio.png` container: `--verify`, `--extract` |
| `scripts/preview.py` | run | Local viewer page for interactive checks |
| `scripts/requirements.txt` | read | Python dependencies |
| `reference/builder-api.md` | read | Every builder call, arguments, text budgets, colour per service |
| `reference/layout.md` | read | Grid recipe, subnet tiers, redundancy boxes, load balancers, regional services over VPC endpoints, one edge per face, lanes, frames, hubs, several Regions, several accounts, services outside the VPC, non-VPC diagrams |
| `reference/icons.md` | read | Service vs resource icons, names that lie, actors, group icons, colour per service |
| `reference/style.md` | read | Exact colours, sizes as ratios of the icon; which official look this is |
| `reference/existing.md` | read | Drawing what already exists: from the inventory to the picture, which edges the evidence allows, Terraform code without a state, what is not supported (CloudFormation, CDK), too much for one page, what the hand-over adds |
| `reference/known-issues.md` | read | Rendering cache, Playwright preview, shared-environment traps |
| `reference/aws4-shapes.json` | data | The stencil registry `save()`, `lint.py` and `probe.py` check names against |
| `examples/*.py` | copy | Worked generators with grid numbers in their docstrings |
| `evals/evals.json` | read | Test scenarios for this skill (see the plugin's `tests/README.md`) |
