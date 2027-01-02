# Builder API — `scripts/awsdiagram.py`

Import it from a generator script; it has no command line. Every number is an
absolute canvas coordinate and no cell is nested (see `reference/layout.md`).

## Contents

- Diagram and the canvas
- Boundaries: `group()`, `subnet()`, `frame()`, `stage()`, `callout()`, `az()`, `multi_az()`
- Icons: `service()`, `icon()`
- Edges: `edge()`
- Step badges: `badge()`, `badge_near()`
- Title, step panel, note, footer — and their text budgets
- Colour constants
- What the request wants drawn differently: `asked()`
- Warnings and errors the builder raises
- The other scripts

## Diagram and the canvas

```python
d = Diagram(width=2740, height=1230, panel_x=2140, panel_w=600, name="Page-1", jumps=True, plain=True)
```

- `plain=True` is the default form of a diagram (SKILL.md step 2): the picture
  alone. `title()`, `steps()`, `note()`, `badge()` and `badge_near()` draw
  nothing, the panel is not drawn, and `save()` moves the drawing to the
  page's corner and sizes the page to it, 30 px all round - whatever `width`,
  `height` and `panel_x` say. Keep those calls and numbers in the generator as
  the examples have them: `plain=False` (the request asks for the title and
  the explanation) draws all of it on the canvas as written. lint allows a
  boundary 40 px more slack when the page has no badge at all, the room a
  badge had.

- `panel_x` switches on the grey step panel down the right; leave it `None`
  for a diagram without one (`steps()` then raises). The official panel is
  21–27 % of the page width, so 600 on a 2700 canvas.
- `jumps=False` removes the arcs where edges cross. The official PDFs have
  none; the arcs are kept by default because a crossing without one reads as a
  junction.
- Size the canvas to the drawing, last: `height` is the lowest box's bottom
  + 30, `panel_x` the outermost box's right border + 20, `width` is
  `panel_x + panel_w` (`reference/layout.md` → "Margins"). `lint.py` reports
  `page-margin` for more empty page than that and `loose-box` for a boundary
  more than 60 px (top border: 100 px) from what it holds.
- `d.geometry(cid)` returns `(x, y, w, h)` of anything placed so far — use it
  to derive lanes and badge positions from an icon instead of retyping numbers.
- `d.save()` is the generator's last line. It validates every stencil name
  against `reference/aws4-shapes.json` (exits listing the unknown ones), writes
  to the temporary path `build.py` passes and prints one ASCII line; run
  without `build.py` it writes nothing and prints the `build.py` command. Reusing a cell id raises at the second call;
  draw.io would otherwise drop the edges attached to it without a word.

Sizes are module constants, all derived from the icon in the proportions of the
official PDFs (`reference/style.md`):

| Constant | Value | Used for |
| --- | --- | --- |
| `ICON` | 48 | glyph side; `service()` / `icon()` default `size` |
| `LABEL_FS` | 16 | icon labels, VPC / subnet / frame labels, panel text, note, footer |
| `BIG_LABEL_FS` | 20 | AWS Cloud and Region labels, subtitle |
| `TITLE_FS` | 40 | title |
| `BADGE_D`, `BADGE_FS` | 36, 18 | step badges, in the diagram and in the panel alike |
| `GRICON_SIZE` | 40 | the group icon in a boundary's corner |
| `GROUP_STROKE`, `EDGE_STROKE`, `RULE_STROKE` | 2.25, 1.75, 3 | boundary borders, edges, the title rule |

## Boundaries

```python
d.group(cid, label, x, y, w, h, stroke, gricon=None, dashed=0, fs=None, sl=None,
        fill=None, dash="3 3", align="left", sr=0, az=None)
d.subnet(cid, x, y, w, h, tier, label=None, az=None)   # tier: public | app | data | private
d.frame(cid, label, x, y, w, h, stroke, gricon, dash="3 3", az=None)   # a resource that holds others
d.callout(cid, value, x, y, w, h=None)       # general annotation box: what the arrows cannot say
                                           # (not the way to say "via VPC endpoints": that is a stage() box)
d.stage(cid, label, x, y, w, h)       # functional grouping, not an AWS boundary; also the one box
                                      # around the services reached over VPC endpoints
d.az(cid, label, x, y, w, h, label_dx=0, label_bottom=False)   # only when the request asks for AZ frames
d.multi_az(cid, x, y, w, h, label="マルチ AZ 冗長化", label_bottom=False, label_dx=0)   # likewise
d.tile(cid, label, x, y, w, h, fill="light-dark(#F0F0F0,#3A3F44)")   # pale filled box; kept for older generators
```

`az="1a, 1c"` writes the Availability Zones into the label, on `subnet()`,
`group()`, `frame()`, `service()` and `icon()` alike: a subnet names them, `Private
subnet (1a, 1c)`, everything else says how many, `ALB (2AZ)`, and one zone is
named, `(1a)` or `(1aのみ)` (`reference/layout.md` → "Zone labels"). Pass the names;
the builder counts and puts the brackets where they belong. A private
tier (`app`, `data`) with neither `az=` nor `label=` is a call of version 1 and keeps
the name it had then, `Private subnet / application` or `/ data`; the build prints a
`NOTE:`. In a revision of such a diagram that is right. In a new diagram that has no
zones in its labels, or zone frames, write `label="Private subnet"`.

The standard boundaries, in the form the official deck draws them:

| Boundary | Call |
| --- | --- |
| AWS Cloud | `group(.., C.LINE, gricon="group_aws_cloud")` (`group_aws_cloud_alt` is the logo variant) |
| Region | `group(.., C.REGION, gricon="group_region", dashed=1, dash="3 1")` |
| VPC | `group(.., C.VPC, gricon="group_vpc2")` |
| Public / private subnet | `subnet(cid, x, y, w, h, tier, az="1a, 1c")` — `tier` is `public`, `app`, `data` or `private` and picks the stroke, the fill and the label (`Public subnet (1a, 1c)`, `Private subnet (1a, 1c)`; both private tiers have the same one). ONE box per tier for the whole VPC. Pass `label=` for CIDRs the request asks for. Subnets are the one filled boundary. The padlock (`group_security_group`) is the official subnet glyph despite the name |
| Application / Network Load Balancer | `service("elastic_load_balancing", .., az="1a, 1c")` on the spine of the tier its nodes live in, labelled `ALB` / `NLB`. `label_pos="right"` when its flow drops straight to the box below (one vertical edge, `(0.5, 1)` to `(0.5, 0)`), under the glyph otherwise; no frame, no "load balancer node" |
| Regional services reached over VPC endpoints (S3, ECR, Bedrock ...) | ordinary `service()` icons in a column inside ONE `stage(.., "VPC エンドポイント経由", ..)` box right of the VPC, centred vertically on the calling icon's row; ONE edge `(1, 0.5)` to `(0, 0.5)` from the caller to the box. No arrow per service, no endpoints glyph, no `callout()`; the step badge on the box's `nw` corner |
| GuardDuty, Security Hub, Inspector, Config, CloudTrail ... | ordinary `service()` icons in ONE row inside `stage(.., "監査とセキュリティ", ..)` under the VPC; no edge to the workload |
| Availability Zone, only when the request asks for the frames | `az(..)` — teal dashed 4:3, no group icon, label centred at the top; `label_dx` slides it along the border, `label_bottom=True` moves it to the bottom one (`reference/layout.md` → "Availability Zone frames, when the request asks for them") |
| Corporate data center | `group(.., C.ONPREM, gricon="group_corporate_data_center")` (`group_on_premise` shows a server) |
| Auto Scaling group | `frame(.., C.ASG, gricon="group_auto_scaling_group")` — inside the application tier, around one instance glyph |
| ECS cluster, ECS service | `frame(.., C.COMPUTE, gricon="ecs")` around `frame(.., C.COMPUTE, gricon="ecs_service")` around `icon("ecs_task", ..)`; edges attach to the service frame (`reference/layout.md` → "ECS and EKS") |
| Nodes, Deployments, services, Pods and tasks one by one | `ContainerGrid` — "Container grid" below |
| Aurora DB cluster | `frame(.., C.DATABASE, gricon="aurora")` — 30 px inside the data tier at the sides and bottom, 60 px under its top, the writer and the reader side by side, each with its own `az=` |
| AWS account | `group(.., C.ACCOUNT, gricon="group_account")` |
| Security group | `group(.., C.SECURITY, gricon="group_security_group")` |
| EKS cluster | `frame(.., "Amazon EKS<div>cluster</div>", .., C.COMPUTE, gricon="eks")` around the node and its Pod; edges attach to it. No `eks` service icon unless the request is about the control plane |
| EC2 instance (EKS node, ECS on EC2) | `group(.., C.COMPUTE, gricon="group_ec2_instance_contents", az="1a, 1c")` — solid |
| Stage box | `stage(..)` — dashed grey, label centred; label in Japanese |

- With a group icon the label sits right of it (`sl` defaults to
  `GRICON_SIZE + 12`) at `BIG_LABEL_FS` for AWS Cloud / Region and `LABEL_FS`
  otherwise; pass `fs` / `sl` to override. `align="center"` centres the label.
- `az()` and `multi_az()` (a grey, glyph-less box, pattern "6 3", labelled マルチ
  AZ 冗長化) draw the Availability Zone frames and redundancy boxes that the house
  style leaves out. They are for a request that asks for them and for a diagram
  that already has them; lint reports `az-frame` until `d.asked("az-frame", ..)`
  says so.
- `frame()` is `group()` with `dashed=1` in the service's colour, for a real
  resource that holds others: an ECS cluster and its service, an EKS cluster, an
  Aurora DB cluster, an Auto Scaling group. Its `gricon` may be a group icon or
  any service / resource stencil, which the group shape draws as line art in the
  stroke colour. Never a frame that only repeats the name of the one icon in it.
  Where it goes and the numbers: `reference/layout.md` → "Frames: a resource that
  holds others".
- Draw a box before the things inside it: a `fill` paints over cells emitted
  earlier, and draw order is z-order for everything.
- Labels wrap inside the box width; `"VPC<div>10.0.0.0/16</div>"` forces the
  line break the AWS PDFs use.

## Icons

```python
d.service(cid, shape, label, x, y, color, size=ICON, fs=LABEL_FS, label_above=False, label_pos=None, az=None)
d.icon(cid, shape, label, x, y, color, size=ICON, fs=LABEL_FS, label_above=False, label_pos=None, az=None)
```

- `shape` is the stencil name without the `mxgraph.aws4.` prefix. `service()`
  puts the glyph on a filled square (the default for every AWS service);
  `icon()` is line art for the few things that have no service icon
  (`reference/icons.md`). Probe a name you have not used: `scripts/probe.py`.
- `x, y` is the glyph's top-left. Face centres are `(x + 24, y)`,
  `(x + 48, y + 24)`, `(x + 24, y + 48)`, `(x, y + 24)` at the default size.
- `label` is HTML: the AWS name, then `<div><i>role</i></div>` for the italic
  sub-label, `<div>` for a forced break. A label is wider than the glyph —
  about 0.55 em per Latin character and 1.0 em per CJK character at 16 px, so
  `"Amazon ECS"` is ~90 px and `"バックアップ用バケット"` ~180 px — and it
  blocks the face it sits on.
- `color` is the constant of the service in `reference/icons.md` → "Colour per
  service", whatever colour its neighbours have.
- `az="1a, 1c"` adds the zones in brackets, after a short name or as the last line;
  every icon in a tier has it, unless the box around it says them. An icon on the VPC
  border or outside the VPC (internet gateway, S3) has none.
- `label_pos` is `"bottom"` (default), `"top"` or `"right"`; `label_above=True`
  means `"top"`. A service name belongs UNDER its glyph. Moving it frees the
  bottom face (`"top"` at the cost of the top face, `"right"` at the cost of
  the right one) and is an EXCEPTION, to be explained in a comment:
  `"right"` for an icon on the spine whose flow drops straight to
  the box below and whose right face is free (the load balancer: one vertical
  edge, no waypoints), `"top"` for one of the three reasons in
  `reference/layout.md` → "Where the label goes". Shorten a name that does not
  fit (the load balancer is labelled `ALB`) rather than moving it. Where a row
  does move its labels up, keep the whole row consistent.

## Container grid

EKS or ECS in detail: nodes as rows, Deployments or services as columns, the Pods or
tasks where they cross. When to use it and how to read a request into it:
`reference/layout.md` → "ECS and EKS in detail".

```python
grid = ContainerGrid(kind, x, y, label=None, prefix="")   # "eks" | "ecs"; the cluster frame's top-left corner
grid.node_group(name="", label=None)             # frame around the rows and columns declared after it
grid.node(name, az, note=None)                   # one row: a machine (note = instance type)
grid.zone(az)                                    # one row on Fargate, instead of node()
grid.column(name="", each=1, kind=None, containers=None)   # one column; each = Pods per row, or a list per row
grid.draw(d)                                     # after the subnet it stands in
```

- Declare everything, then read `grid.right` and `grid.bottom` (the cluster frame's
  borders) to size the tier, the page and what stands right of it, then `draw()`.
- A column without a name, for a service the request does not name, says `Amazon ECS
  service`. With one column `cx()`, `cy()`, `above()`, `drop(x)` and `below(w=440)` need
  no name.
- `grid.cx(name)`, `grid.cy(name)`: the centre of a column, for what lines up with it.
- Waypoints for `d.edge(points=..)`: `grid.above(*names)` is the x of a load
  balancer over the columns it sends to, `grid.drop(x, name)` leads from there into a
  column; `grid.below(name, w)` is the centre x of something `w` wide under a column
  (the DB cluster frame), `grid.down(name, x, y)` leads from the column down to it;
  `grid.over(name, to, y=None, leave=0.5)` leads from a column's top over its
  neighbours to another column (`to` = its name) or to a lane (`to` = its x) and down
  to `y`; `grid.side(y)` is the `exit_at` on the cluster frame's right border.
- Ids: `cluster`; `node-group` or `node-group-<name>`; `node-1`, `node-2` ... in the
  order declared; `dep-<name>` (EKS) or `svc-<name>` (ECS), without a name `dep`
  or `svc`. Edges attach to the columns, pulls and logs to `cluster`.
- A name that stands in several node groups (a DaemonSet) is said with its group:
  `grid.cx("gpu/log")`, and `dep-gpu-log` for an edge. `cx("log")` is refused.
- A second grid on the page needs a prefix: `ContainerGrid("ecs", x, y,
  prefix="osaka")` has the ids `osaka-cluster`, `osaka-svc-web`.
- Every column of a grid ends at one height, so `(1, 0.5)` -> `(0, 0.5)` is a straight
  line between any two neighbours, node groups with different numbers of nodes too.
- More than 3 in one row become one icon with ×N.

## Edges

```python
d.edge(cid, src, tgt, exit_at, entry_at, points=None, dashed=0,
       label=None, label_along=0.0, label_dx=0, label_dy=-14, arrows="end")
```

- `exit_at` / `entry_at` are `(x, y)` fractions of the source and target
  shape. Aim for a face centre — `(0.5, 0)`, `(1, 0.5)`, `(0.5, 1)`,
  `(0, 0.5)` — at least for the arrowhead end (`reference/layout.md`).
- `points` are absolute waypoints the orthogonal router passes through; give
  the turn points of the lane you planned. Both endpoints must already be
  placed (a `KeyError` names the missing one).
- `arrows`: `"end"` (default), `"both"`, or `"none"` for an association such
  as a WAF web ACL attached to CloudFront.
- `dashed=1` for the secondary flows (logs, pulls, replication, control-plane
  hops); which edges those are, and which icons need an edge at all, is in
  SKILL.md → "Defaults". Emit a dashed edge before a solid one that shares
  its first segment, or the shared segment renders dashed.
- `label` sits on the path at `label_along`: `0` is the midpoint of the whole
  polyline, `-1` the source end, `1` the target end; `label_dx` / `label_dy`
  then shift it in px. On a route with waypoints the midpoint is usually on a
  vertical run, so move the label with `label_along` first, then nudge. To
  park it at a known spot, sum the segment lengths to locate the midpoint and
  set `label_dx = target_centre_x − midpoint_x` (same for y).

## Step badges

```python
d.badge(cid, n, x, y, d=BADGE_D, fs=BADGE_FS)
d.badge_near(cid, n, ref, corner="nw", dx=0, dy=0)
```

`badge_near()` places the badge against a corner (`nw ne sw se`) or a face
centre (`n s w e`) of the vertex `ref`, pushed outward so it clears the glyph,
and follows the icon when the grid moves. `nw` and `ne` are the usual spots;
an icon whose label is above takes `w` or `sw`, since `n`, `nw` and `ne` land
on that label (`reference/layout.md` → "Step badges").

## Title, step panel, note, footer — and their text budgets

```python
rule_y = d.title(title, subtitle="", x=40, y=30, rule_w=None, rule_y=160)
end = d.steps(texts, y0=36, spacing=None, fs=LABEL_FS)
d.note(value, y, fs=LABEL_FS)
d.footer(value, x=40, y=None, fs=LABEL_FS)
d.text(cid, value, x, y, w, h, fs=14, style=0, color=None, align="left", va="top")
```

| Call | Budget | Overflow |
| --- | --- | --- |
| `title()` subtitle | box `rule_w − 160` wide, two lines of 20 px; about `(rule_w − 160) / 20` CJK characters per line, and a Latin character costs 11 px, so five full service names fill a line on their own | warning; a third line lands on the rule. Break with `<br>`, shorten (drop "Amazon" from repeated names), or raise `rule_y` |
| `title()` rule | `rule_w` defaults to `panel_x − 140` (no panel: `width − 2·x`) | put the first boundary at `rule_y + 30` |
| `steps()` | each step `spacing` px; text box `(spacing − 10) × (panel_w − 100)`; at 16 px on a 600 px panel about 31 CJK characters per line and 21 px per line, so `spacing=120` holds five lines | warning per step and when the list ends within 50 px of the bottom |
| `steps()` default spacing | `min(150, max(96, (height − y0 − 120) / N))` | pass `spacing` on a tall canvas, otherwise the panel ends with a gap |
| `note()` | grows with its text; place it at `end + 4` | — |
| `footer()` | optional; one grey italic line at `height − 60` | the shipped diagrams draw none: the page ends 30 px under the lowest box, and no disclaimer (「AWS の公式発行物ではない」) goes there. Only for a line the reader needs, with 60 px added to the canvas |

Bold the service names inside step text (`<b>Amazon ECS</b>`); do not give
steps headings. Estimates come from `est_lines()`, accurate to about one line —
treat 90 % of any budget as full rather than betting on the last few px.

## Colour constants

| Group | Constants |
| --- | --- |
| Text and lines | `C.DARK` (labels), `C.LINE` (edges, AWS Cloud border), `C.RULE` (title rule), `C.GRAY` (footnotes), `C.STAGE` (stage boxes) |
| Panel and badges | `C.PANEL`, `C.BADGE_F`, `C.BADGE_T` |
| Boundaries | `C.REGION`, `C.VPC`, `C.PUBLIC_SUBNET`, `C.PRIVATE_SUBNET`, `C.AZ`, `C.ONPREM`, `C.ASG`, `C.ACCOUNT` |
| Subnet fills | `C.PUBLIC_SUBNET_FILL`, `C.PRIVATE_SUBNET_FILL` — applied by `subnet()`; no other boundary is filled |
| Icon categories | `C.NETWORK` (also Analytics), `C.COMPUTE` (also Containers), `C.DATABASE`, `C.STORAGE`, `C.AIML`, `C.SECURITY`, `C.APP_INT` (also Management), `C.DEV_TOOLS`, `C.IOT` |

Which service takes which category is tabulated in `reference/icons.md`; the
values come from the official icon package (`reference/style.md`).

## What the request wants drawn differently

```python
d.asked(check, words)      # d.asked("subnet-cidr", "サブネットに CIDR も書いてください")
```

Declares a lint check that the request itself goes against, with the user's words;
its W becomes an I. One call per check, before `d.save()`. Only checks that are a
question of style are accepted (`ASKABLE` in `scripts/lint.py`); the file keeps the
names of the checks, the words stay in the generator. The build prints a `NOTE:` for a
declared check that matches nothing in the drawing: delete that line. When to use it:
SKILL.md → "The request wins".

## Warnings and errors the builder raises

| Message | Cause | Do |
| --- | --- | --- |
| `Unknown aws4 stencils (they would render blank)` on `save()` | a stencil name is not in the registry | `scripts/probe.py --grep <word>` for the real name |
| `duplicate cell id` | an id reused | rename; ids must be unique across every call |
| `asked: ... ` | the check is not a question of style (an E, things that touch, overlap or do not fit their place, or text that passes the page off as an AWS publication), or the user's words are missing | fix the drawing, or quote the request |
| `subnet <id>: tier must be one of ...` | unknown tier | `public`, `app`, `data` or `private` |
| `edge <id>: no vertex <ref> placed yet` | typo, or the vertex is emitted after the edge | fix the id or the order |
| `WARNING: <id> ... is outside the <w>x<h> canvas` | a cell leaves the page; the render would shrink | enlarge the canvas or move the cell |
| `WARNING: subtitle needs about N lines` | subtitle longer than two lines | shorten or `<br>` |
| `WARNING: step N needs about X px but has Y` | step text longer than its box | shorten the step or raise `spacing` |
| `WARNING: steps end at y=...` | list runs to the bottom | lower `spacing`, fewer steps, or a taller canvas |
| `stencil registry missing` | `reference/aws4-shapes.json` not found | the skill directory is incomplete; restore it |

## The other scripts

| Script | Run | Does |
| --- | --- | --- |
| `probe.py` | `probe.py --grep gateway` / `probe.py name1 name2 -o sheet.png` | lists matching stencil names, and says which are earlier artwork or have no picture; renders each name as line art, filled square and group icon so the choice is made by looking |
| `build.py` | `build.py <name>.py [-o out.drawio.png] [--lint-only]` | the whole pipeline: run the generator into a temporary `.drawio`, lint it, render it and pack the XML into `<name>.drawio.png`. The generator runs with this skill's builder already imported, so it needs no `sys.path` line; a `NOTE:` names one that points elsewhere, or a `d.asked(..)` that matches nothing. An E stops it before Chrome runs. Then come the reminders for the hand-over, and with a W left over, last of all, `NOT CLEAN` followed by the `d.asked(..)` lines to add if the request asked for it. This is the only command a normal diagram needs |
| `lint.py` | `lint.py diagram.drawio.png` | E: document structure, duplicate ids, dangling edges, unknown stencils, cells or waypoints off the page. W: an arrowhead off a face centre, overlapping labels/icons/badges, edges through labels or icons or through the face a label sits on, badges within 10 px of a line or of a label, text past its box, labels across a border, a non-panel cell in the panel, fonts under 10 px, a subnet without a fill, a CIDR in its label, one tier drawn as two boxes, an Availability Zone frame, an icon in a tier that does not say its zones, one outside the VPC that does, the same icon twice for two zones, a service square in another colour than the official icon, a stencil name without a picture, two labels so close one above the other that they read as one, ECS or EKS without its levels, a frame that only restates the one icon in it, a load balancer outside the subnets, more than 60 px of empty page beyond the drawing, a boundary more than 60 px (top: 100 px) from what it holds, two unrelated edges drawn on top of each other, two edges side by side under 8 px apart. I: two edges under 20 px apart over a long run, exits off a face centre, edges within 20 px of a parallel border, twin icons outside a VPC, a W the generator declares with `asked()`, two edges leaving one point, a label crossing the border its node straddles, empty page under the drawing that the panel needs. The docstring of `lint.py` lists every check. Widths are estimates; confirm on the render |
| `render.py` | `render.py diagram.drawio.png -o out.png [--crop x0,y0,x1,y1 --zoom 3] [--quantize] [--no-cache] [--time-budget ms]` | headless-Chrome PNG of exactly the canvas at 2x; `--zoom` multiplies on top of that 2x (an integer); `--quantize` (256 colours) needs Pillow; caches the viewer in `~/.cache/awsdiagram` on first use |
| `drawio_png.py` | `drawio_png.py --verify out.drawio.png` / `--extract out.drawio.png [diagram.drawio]` / `drawio_png.py diagram.drawio render.png out.drawio.png` | `--verify` reads the embedded diagram back, `--extract` writes its XML (to stdout without a second argument), the three-argument form embeds a diagram in a PNG made some other way. `build.py` does the embedding itself |
| `preview.py` | `preview.py diagram.drawio.png --port 8770` (background) | serves a viewer page for a real browser; see `reference/known-issues.md` |
