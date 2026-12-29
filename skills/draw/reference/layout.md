# Layout and edge routing

How to place boundaries, nodes and edges so the render reads like an AWS
architecture PDF. This is the DEFAULT, for what the request leaves open: where
the request says how something is to be drawn, draw that ("When the request asks
for something else"). Numbers assume the builder's sizes — 48 px icons, 16 px
labels (20 px on AWS Cloud and Region), 36 px step badges, 40 px group icons,
13 px edge labels — and label widths of 0.55 em per Latin and 1.0 em per CJK
character (what `est_lines` in `scripts/awsdiagram.py` uses): at 16 px, 9 px
per Latin and 16 px per Japanese character and 19 px per line, so a glyph
with a two-line label under it is an 88 px block, with a three-line one 107 px.

Terms: **boundary** — an AWS box (Cloud, Region, VPC, subnet) with a
**group icon** in its corner; **tier** — a subnet box; **zones** — the
Availability Zones, said in labels: `1a, 1c`; **frame** — the dashed box from
`frame()` for a resource that holds others (an ECS cluster and its service, an
EKS cluster, an Aurora DB cluster, an Auto Scaling group); **stage box** — the
dashed grey group from `stage()`; **edge** — a connection line; **face** — one
side of a node or a box; **spine** — the vertical centre line of the tiers, down
which the request runs; **lane** — an empty strip edges run through;
**step badge** — the numbered black circle.

## Contents

- Nesting
- When the request asks for something else
- Margins: the page hugs the drawing
- The grid
- Subnet tiers and zones
- One icon per role
- ECS and EKS
- Where the label goes
- Load balancers
- Regional services reached over VPC endpoints
- The application -> database path
- NAT gateways
- Hub and several VPCs
- Several Regions
- Several accounts
- Several tenants
- Services outside the VPC
- Audit and security services
- Auto Scaling group frame
- The EKS control plane
- Adding a node to a tier
- When a node's faces are full
- Frames: a resource that holds others
- Availability Zone frames, when the request asks for them
- Line jumps
- Step badges
- Edge labels
- Things that will bite
- Non-VPC diagrams

## Nesting

Every cell is a direct child of the default layer with absolute coordinates,
and every boundary uses `container=0`; boxes look nested only because their
rectangles contain each other. Genuinely nested cells make the orthogonal
router detour and put coordinates relative to a parent you then have to track.
The cost — dragging a VPC in draw.io does not move its contents — is fine here.

## When the request asks for something else

The request wins over every default on this page. Draw what it asks for, and
when lint reports a W for exactly that, declare it before `d.save()` with the
user's own words; the W becomes an I and the build is clean:

    d.asked("subnet-cidr", "サブネットに CIDR も書いてください")

    CIDRs on the subnets      label="Public subnet<div>10.0.0.0/24, 10.0.1.0/24</div>"
                              and az= as usual; asked("subnet-cidr", ..)
    Availability Zone frames  "Availability Zone frames, when the request asks
                              for them"; asked("az-frame", ..)
    one icon per zone         an icon each, its own zone in its label;
                              asked("zone-twins", ..)
    ECS or EKS as one icon    service("ecs", ..) in the tier;
                              asked("container-levels", ..)
    account IDs               in the account box's label, exactly as the
                              request gives them; asked("account-id", ..)
    a step panel, but no      steps() and no badge() in the drawing;
    numbers in the drawing    asked("step-without-badge", ..)
    an arrow each for the     (1, 0.25) -> (0, 0.25) there and, dashed,
    request and the response  (0, 0.75) -> (1, 0.75) back;
                              asked("arrowhead-off-centre", ..)
    the AWS logo on the       gricon="group_aws_cloud_alt" on the AWS Cloud box;
    AWS Cloud box             asked("branding", ..)
    a page or box size, more
    space between things      asked("page-margin", ..), asked("loose-box", ..)

`asked()` takes only checks that are a question of style, and the build prints
the line to add. A W the request does not ask for is a slip in the drawing: fix
it. An E, and a W about things that touch, overlap or do not fit their place, is
fixed whatever the request says - move things until the wish fits. Text that
passes the page off as an AWS publication stays out (`reference/style.md` ->
"Branding").

## Margins: the page hugs the drawing

Size the canvas to the drawing and every boundary to what it holds. Empty
page and empty bands inside boxes make the diagram smaller when it is scaled
to fit a slide or a README, and they say nothing. `lint.py` reports
`page-margin` (more than 60 px of empty page beyond the drawing on a side)
and `loose-box` (a border more than 60 px — the top border 100 px — from the
nearest thing inside it).

    page            title at (40, 30) and the rule at 160 as `title()` draws
                    them; the outermost box 30 px under the rule; the canvas
                    ends 30 px under the lowest box and the panel starts 20 px
                    right of the outermost box (`panel_x` = its right border
                    + 20). Nothing sits under the drawing: no footer line
    box in a box    30 px between an outer border and an inner one on the
                    sides and the bottom, where nothing else sits in the band.
                    On the top, the outer label band plus the clearance under
                    it: 50 px under a one-line label (AWS Cloud, Region),
                    60 px under a two-line one (VPC, a tier, a frame)
    box around icons  20 px under the lowest label in a frame, 40 px in a tier
                    or a stage box; at the sides 20 to 40 px from the outermost
                    label - or badge, when a corner badge reaches further. The
                    icon row starts 80 px under a stage box's top ("Step
                    badges"), 50 px under a tier's, 60 to 80 under a frame's
    a band that holds something  exactly what it holds plus the clearances:
                    a glyph's label + 40 px to the border (the Route 53 band
                    left of the Region), a badge + 10 px when it reaches past
                    the label (the gateway's `2` sets the Region's left
                    border), a lane + 40 px to the border it runs beside, a
                    label's estimated width + 20 px on each side
    what stays wide  a box the spine enters at its top centre: at least twice
                    (its label's right end + 20 px), so that the line passes
                    beside the label - lint allows for it; the gap between two
                    Regions (the replication label, "Several Regions")
    panel           `steps()` spreads the steps over the panel's height, but
                    its default spacing stops at 150 px and starts at 96, so
                    pick it so the note lands at the bottom: `spacing =
                    (height - 36 - room) // N` with `room` the note's height
                    plus 40 - about 90 for a two-line note, 170 for a long
                    one - and on a short page a value by hand (100 in
                    `examples/serverless_api.py`) so the list ends about
                    60 px above the bottom

Tightening a diagram is done from the inside out: set the icon rows and
lanes, wrap each frame and tier around them, then the VPC, Region and Cloud,
then the canvas. `examples/multi_az_alb_ecs_aurora.py` carries every number.

## The grid

For a VPC diagram the tiers are **rows**: the public tier on top, the private
application tier under it, the private data tier at the bottom, each ONE box.
The request runs down the **spine**, the centre line all the tiers share. The
whole right-hand side of the page is free, which is where the group of services
the workload reaches over VPC endpoints goes.
`examples/multi_az_alb_ecs_aurora.py` is the reference grid:

    tier            600 wide, all the same width, 40 px between them; group
                    icon and two-line label (tier, zones) in the top-left. 600 is
                    twice the longest label's right end (277) + 20 px, so the
                    spine passes beside every label. Public 180 tall,
                    application 370 (ECS) or 350 (EKS), data 315: what it holds
                    plus the margins above
    spine           x = the tiers' centre (800): the load balancer, the frames
                    and the task or Pod icon are centred on it; two members of
                    one frame stand 120 px left and right of it
    icon rows       the public tier's at tier top + 50, level with the ingress
                    row; a task or Pod 60 px under the top of the box around it;
                    an Aurora member 80 px under its frame's top (the fork runs
                    above it)
    VPC             30 px outside the tiers on the right and under them, 60 px
                    above; on the left 70 px, for the label of the internet
                    gateway, which is centred on the left border
    Region / Cloud  Region 50 px above the VPC, 30 below; Cloud 50 above the
                    Region, 30 below, and 30 px under the rule `title()`
                    returns. On the left the Region border stands 40 px past
                    the internet gateway's label and the Cloud border 40 px
                    past Route 53's; on the right the Region border stands
                    40 px past the endpoint group's box and the Cloud 30 px
                    past the Region ("Margins")

## Subnet tiers and zones

Split a VPC into tiers: the public tier, the private application tier and the
private data tier. Draw **one `subnet()` box per tier for the whole VPC**,
filled, with its zones on the label's second line:

    d.subnet("sn-pub", 500, 350, 600, 180, "public", az="1a, 1c")   # Public subnet / 1a, 1c
    d.subnet("sn-app", 500, 570, 600, 370, "app", az="1a, 1c")      # Private subnet (application) / 1a, 1c
    d.subnet("sn-db", 500, 980, 600, 315, "data", az="1a, 1c")      # Private subnet (data) / 1a, 1c

There is **no Availability Zone frame** and no box per zone: the labels say the
zones, and every icon in a tier says its own (`az=` on `service()`, `icon()`,
`group()` and `frame()`), so the reader sees which part runs in three zones,
which in two and which in one:

    az="1a, 1c, 1d"     three zones
    az="1a, 1c"         two zones
    az="1a のみ"         one zone only (English diagrams: "1a only")
    az="2 AZ"           the number, where the names are not known (Terraform code
                        that takes them from a variable or a data source)

The names are the Region's, without its prefix: `1a, 1c, 1d` in ap-northeast-1,
`3a, 3b, 3c` in ap-northeast-3, `1a, 1b, 1c` in us-east-1. An icon inside a box
that says the zones (the Pod in its Node) does not repeat them; an icon on the
VPC border or outside the VPC has none.

`lint.py` reports `zone-missing`, `zone-twins`, `az-frame`, `subnet-cidr`,
`subnet-unfilled` and `subnet-tier` (one tier drawn as two boxes).

    CIDRs           the VPC box says its CIDR; a tier does not
    fewer tiers     a VPC with no data tier drops that row; a VPC with one
                    private tier only uses tier="private". Name the tier
                    whenever two private boxes are stacked in one VPC with
                    label="Private subnet (directory)"
                    (`examples/hybrid_dx_vpn_tgw.py`)
    leaving one out a page too small for the public tier may omit it, but then
                    the note has to say so and the load balancer stands in the
                    band between the VPC border and the tiers

## One icon per role

Things with the **same role are ONE icon** that names all its zones: one load
balancer, one NAT gateway (`1a, 1c`, although there is one in each zone), one
task icon, one EC2 instance of an Auto Scaling group, one Transit Gateway
attachment, two Aurora readers that differ in nothing but their zone (`1c, 1d`).

Things with **different roles stay separate**, the role in the italic sub-label
and each with its own zone:

    d.service("ic-db-w", "aurora", "Amazon Aurora<div><i>ライター</i></div>", 656, 1120, C.DATABASE, az="1a")
    d.service("ic-db-r", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", 896, 1120, C.DATABASE, az="1c")

An RDS primary and its standby are the other common pair. `lint.py` reports
`zone-twins` for two icons in one VPC with the same stencil and a label that
differs only in the zones.

One icon per role puts the request path on one straight line: the internet
gateway runs straight into the load balancer and the load balancer straight down
into the application.

## ECS and EKS

A container workload shows its **levels**, one box inside the other. Requests, the
path to the database and the arrow to the endpoint box attach to ONE of the boxes,
never to the task or the Pod:

    ECS on Fargate   Amazon ECS cluster > Amazon ECS service > Task
    ECS on EC2       Amazon ECS cluster > EC2 instance > Amazon ECS service > Task
    EKS              Amazon EKS cluster > Node > Pod

    edges attach to  the ECS SERVICE frame; the EKS CLUSTER frame

The AWS diagrams these follow show a service as a box around its tasks, and a
cluster as a box around the EC2 instances that hold the tasks or Pods. None of
them puts a service box inside an instance box: on EC2 that order is this
skill's, chosen because an instance belongs to the cluster and not to one
service, and because it reads like Node > Pod.

ECS on Fargate, in an application tier of 570..940 with the spine at `SP`
(`examples/multi_az_alb_ecs_aurora.py`):

    d.frame("ecs-cluster", "Amazon ECS<div>cluster</div>", SP - 200, 630, 400, 280, C.COMPUTE, gricon="ecs")
    d.frame("ecs-service", "Amazon ECS<div>service</div>", SP - 160, 690, 320, 190, C.COMPUTE, gricon="ecs_service")
    d.icon("ic-task", "ecs_task", "Task<div><i>AWS Fargate</i></div>", SP - 24, 750, C.COMPUTE, az="1a, 1c")

ECS on EC2: the instance the tasks run on is a solid box between the cluster and
the service, and it carries the zones. The tier grows by 60 px, to 570..1000:

    d.frame("ecs-cluster", "Amazon ECS<div>cluster</div>", SP - 240, 630, 480, 340, C.COMPUTE, gricon="ecs")
    d.group("ecs-ec2", "EC2 instance", SP - 200, 690, 400, 250, C.COMPUTE,
            gricon="group_ec2_instance_contents", az="1a, 1c")
    d.frame("ecs-service", "Amazon ECS<div>service</div>", SP - 160, 750, 320, 160, C.COMPUTE, gricon="ecs_service")
    d.icon("ic-task", "ecs_task", "Task", SP - 24, 810, C.COMPUTE)

One box stands for the instances of every zone, so it can look as if the service
lived in one instance. The step about the service - in the hand-over when the
picture has no panel - therefore says that the service spreads its tasks over the
instances in the zones: 「サービスはタスクを 1a と 1c の EC2 インスタンスに分散して配置する」.

EKS on a node group, in an application tier of 570..920
(`examples/eks_managed_nodes.py`):

    d.frame("cluster", "Amazon EKS<div>cluster</div>", SP - 200, 630, 400, 260, C.COMPUTE, gricon="eks")
    d.group("node", "Managed node (Amazon EC2)", SP - 145, 690, 290, 170, C.COMPUTE,
            gricon="group_ec2_instance_contents", az="1a, 1c")
    d.icon("ic-pod", "container_1", "Pod<div><i>Web アプリ</i></div>", SP - 24, 750, C.COMPUTE)

- EKS on Fargate has no node: the Pod stands in the cluster frame with
  `Pod<div><i>AWS Fargate</i></div>` and its own `az=`.
- Several services in one cluster: one service frame each, side by side, 40 px
  apart, the cluster frame 40 px outside them and the tiers as wide as that
  needs. The service's own name goes in the task's sub-label. The load balancer's
  edges fork 30 px above the frames.
- The node group and the launch type are said in a label or a step, not as one
  more frame. An Auto Scaling group the request names is a frame around the EC2
  instance box.
- The EKS control plane is not drawn: it runs in a VPC that AWS manages ("The EKS
  control plane" has the picture for a request that is about it).
- Many services in one overview: the cluster frame with ONE
  `icon(.., "ecs_service", "Amazon ECS service<div><i>×6</i></div>", .., az="1a, 1c")`
  in it, and the edges attach to the cluster frame (`examples/existing_overview.py`).
- Outside a VPC, where ECS or EKS is only a step in a chain, it is one ordinary
  icon.

`lint.py` reports a missing level as `container-levels`.

## Where the label goes

**Under the glyph.** That is where the AWS PDFs put a service name, it is what
`service()` and `icon()` do by default, and a row where one label sits above
and the rest below reads as a mistake. The name is the label; the role goes in
the italic sub-label under it.

`label_above=True` moves it over the glyph, and it costs the top face what it
frees on the bottom. Reach for it only when one of these is true, and say
which in a comment:

- the bottom face carries an edge that cannot be re-routed for less than the
  label move costs - a chain of icons that each also drop to a row below
  (`examples/serverless_api.py`);
- a neighbour's label would collide with it;
- the rest of that row is already above for one of those reasons, and a single
  label below would look like an accident.

**An icon on the spine that drops straight down is labelled to the RIGHT.** Its
edge goes from its bottom-face centre (0.5, 1) to the top-face centre (0.5, 0)
of the icon or frame below: ONE vertical line with no waypoints. The load
balancer is the normal case (`ALB` to the right of the glyph:
`examples/multi_az_alb_ecs_aurora.py`, `examples/hybrid_dx_vpn_tgw.py`). Its
right face has to be free: an icon whose right face carries an edge keeps its
name under the glyph.

A step badge for such an icon does not go at `ne`, where the label is: take
`sw` (the line runs down the centre, so the corner under the glyph on the
side away from the label is free).

**A name that does not fit is shortened, not moved.** `Application Load
Balancer` is written **ALB** on the glyph (and `NLB` for a Network Load
Balancer) with the full name in the step panel, which is the one place this
skill accepts a short form for an AWS name - it is what the console and the AWS
docs call it. Everything else stays verbatim: never `ECS svc`, never
`RDS(Postgres)`.

## Load balancers

A load balancer has **nodes in a subnet of every Availability Zone it is
enabled in** - public subnets for an internet-facing one, private for an
internal one - so it stands inside that tier, on the spine: **one ordinary
`service("elastic_load_balancing")` icon**, labelled `ALB` and its zones to the
RIGHT of the glyph.

    d.service("ic-alb", "elastic_load_balancing", "ALB", SP - 24, 400, C.NETWORK, label_pos="right", az="1a, 1c")

    edges           the ingress comes straight in on the left face; the bottom
                    face is free for ONE vertical line to the ECS service frame,
                    the EKS cluster frame or the instance below
    badge           `sw`, not `ne`: the label is on the right
    NAT gateway     in the same row, 200 px right of the spine

`network_load_balancer` and `gateway_load_balancer` are the same picture for
the other types.

## Regional services reached over VPC endpoints

The regional services the workload reaches over **VPC endpoints** go beside the
VPC: a column of ordinary service icons in the band between the VPC border and
the Region's, inside **ONE `stage()` box** labelled 「VPC エンドポイント経由」
(English diagrams: "via VPC endpoints") and reached by **ONE arrow**.

Draw **no endpoints glyph**, **no arrow per service** and **no `callout()`**:
one line per service crowds the calling box's faces and the page, and the box's
label already says how they are reached. The services keep their own glyph and
name, so the reader still sees which they are; it is the path that is drawn once.

    box             `stage()`, thin grey dashed, label centred at the top,
                    60 px right of the VPC border. It hugs its contents
                    ("Margins"): 40 px under the lowest label, 30 px each side
                    of its own label (180 px, wider than any icon label in it:
                    240 in the example). A group of one service is still
                    boxed - the label is what says "over a VPC endpoint"
    icons           one column, ~104 px apart, the first 80 px under the box's
                    top, as in any stage box (the `nw` badge sits outside the corner)
    centring        the box is centred VERTICALLY on the ECS service frame (the
                    EKS cluster frame, the calling icon), so the arrow is a
                    straight horizontal line
    arrow           ONE edge from that frame's or icon's right-face centre
                    (1, 0.5) to the box's left-border centre (0, 0.5). No
                    waypoints. Two different callers each send their own single
                    arrow to the box
    badge           the step's badge sits on the box's `nw` corner; the step
                    text says the services are grouped and reached by one
                    arrow
    Region border   40 px past the box
    attach points   keep exits on one face ~12 px apart. A ROUND glyph
                    (`internet_gateway`) is a circle inscribed in its 48 px box,
                    and a tail further than 12 px from the face centre - outside
                    0.25 .. 0.75 - floats visibly off it

## The application -> database path

The path from the application to the database goes **down the spine and splits
inside the data tier**. It never leaves the tiers: no lane beside them, no run
down the outside of the VPC.

    start           the bottom-face centre (0.5, 1) of the ECS service frame, the
                    EKS cluster frame or the instance's Auto Scaling group frame.
                    An application that is a bare icon starts on the icon's own
                    bottom face, its label to the side
    drop            straight down the spine through the tier borders into the
                    Aurora DB cluster frame: one vertical run, drawn once,
                    because the writer and the reader edge SHARE it (lint lists
                    the shared exit as an I)
    fork            a horizontal run 30 px above the instances' tops
                    (`Y_FORK = Y_DBI - 30`), under the frame's label, from the
                    spine to each instance's centre x
    entry           down into the TOP-face centre of the writer and of the
                    reader, `entry_at=(0.5, 0)`
    waypoints       `points=[(spine_x, Y_FORK), (instance_cx, Y_FORK)]` on both
                    edges
    one instance    on the spine: one straight line, no fork
    badges          the two instances take their OUTER top corner (`nw` on the
                    left one, `ne` on the right one): the fork runs between them
    replication     the writer -> reader dashed edge stays straight between the
                    two instances at the icons' centre height

`lint.py` reports `tier-detour` (W) for an edge between two things inside the
tiers of one VPC whose route has a bend left or right of every tier box. Lanes
outside the tiers are for an edge with one end OUTSIDE them: a pipeline's deploy
edge ("Services outside the VPC"), the ingress from the internet gateway, the
arrow to the VPC-endpoint group.

## NAT gateways

Draw ONE NAT gateway icon in the public tier with the zones it stands in
(`az="1a, 1c"`; a single one: `az="1a のみ"`) and **give it no edges at all**. It
is there so the reader sees that egress exists; the step panel says how many there
are (one in each zone, or one for all) and where the traffic goes. Wiring it
costs two long runs back across the page and a third edge on the internet
gateway, which straddles the VPC border and has only two usable faces.

**This exception is for NAT gateways and nothing else.** Which icons get a
line, and which lines are dashed, is in SKILL.md -> "Defaults"; `lint.py`
lists an icon that no edge touches as `icon-unwired` (I).

## Hub and several VPCs

A Transit Gateway with two or more VPCs puts the hub on the left and stacks the
VPCs on the right; the tier grid applies inside each VPC.
`examples/hybrid_dx_vpn_tgw.py` carries the numbers (canvas 2460 x 1977).

- Stack the VPCs vertically, 50 px apart, with the same width and the same tier
  width (600), so that their borders and spines line up; `lint.py` allows the air
  this leaves in a tier with little in it. A VPC is its tiers, 40 px apart, plus
  60 px above them and 30 below. Name each private tier by what it holds:
  `label="Private subnet (load balancer)"`, `(DNS)`, `(directory)`.
- Put the hub left of the VPCs at the vertical centre of the stack with
  `label_above=True`: its left face takes the Direct Connect link, its bottom
  face the VPN and its right face one bus to every attachment. A corporate
  data center box on the far left sits centred on the hub's row and is sized
  to its content: label band + 80 px to the first glyph, 40 px from its
  lowest and widest labels to the borders (390 x 508 in the example).
- Bus trunk: exit the hub's right face centre, run to 40 px before the VPC
  border, branch up and down along that x, and enter each attachment's left
  face centre: `points=[(trunk_x, hub_cy), (trunk_x, attachment_cy)]`.
- One `transit_gateway_attachment` per VPC, with its zones (`az="1a, 1c"`: it is
  one resource with an ENI in a subnet of each), in the band between the VPC
  border and the tiers, level with the icon row of the first tier; its right face
  runs straight into that tier's icon on the spine. Make the band 200 px with the
  glyph centred 100 px inside the VPC border, label above: the label is ~121 px
  wide and keeps 40 px to each border.
- An internal load balancer has a private tier of its own on top, the Auto Scaling
  group or the ECS service is in the application tier under it, the database in
  the data tier: one straight line down the spine. An RDS primary stands on the
  spine and its standby 200 px to the right.
- An egress or inspection VPC is one more VPC in the stack: the only internet
  gateway, on its right border; AWS Network Firewall and the NAT gateway each in
  its tier.
- The default `steps()` spacing caps at 150 px and leaves the lower panel empty on
  a tall canvas: pass `spacing=(height - 36 - 220) // N`.

## Several Regions

Two Regions go side by side inside one AWS Cloud, each with the tier grid above,
and the standby is the primary **reflected** about the gap, not copied: the S3
column and the writer of both Regions then face the gap, so the Aurora Global
Database and S3 replication edges are straight dashed horizontals that cross only
borders at right angles. The price is that the standby's request flow reads right
to left; the symmetry is worth it. `examples/multi_region_dr.py` carries the
numbers:

    zones           each Region's own names: 1a, 1c in Tokyo, 3a, 3c in Osaka
    VPC             790 wide: the internet gateway on its outer border, a 160 px
                    band for the ALB (label under the glyph), the tiers 600 wide,
                    30 px on the side of the gap. Two tiers, 370 and 305 tall;
                    the public tier is left out to keep the page readable and the
                    note says so
    Region          1100 wide: 80 px outside the VPC for the internet gateway's
                    label, 230 px on the side of the gap for the S3 column (its
                    144 px label 40 px from each border)
    gap             260 px between the Region boxes: the longer replication
                    label (212 px at 13 px) plus 24 px each side
    service row     one y for the internet gateway, the ALB, the ECS service
                    frame's side faces and S3: ALB -> service and service -> S3
                    are straight horizontals
    global service  Route 53 in a band above both Regions, centred on the gap,
                    label below it; users above the Cloud with
                    `label_above=True` so they drop into its top face. The
                    fan-out leaves its left and right faces along one y, drops
                    down a lane 40 px outside each Region (and 40 px inside the
                    Cloud) and enters the internet gateway's outer face; the
                    standby leg is dashed with its label on the horizontal run.
                    Region top = Route 53 glyph top + 120
    database        the primary has its writer (on the side of the gap) and reader
                    in a DB cluster frame; the readers of the standby have ONE
                    role, so they are one icon on the spine with both zones
                    (3a, 3c) and no frame, reached by a straight drop
    replication     one edge per row and nothing else on that row: Aurora on the
                    Aurora icons' row, S3 on the service row
    canvas          3380 x 1425 with a 700 px panel (21 %)

A primary with a public tier and more beside the VPC (an endpoint box, a queue) is
easier to read **shifted** than reflected: the same grid moved right, the
Global Database edge along the Aurora row, the failover edge over the top of the
primary Region. `docs/showcase/global_commerce.py` in the plugin's repository is
drawn that way. In a reflected Region that has a public tier the request enters
the ALB's right face, so its label goes above the glyph, in both Regions.

Keep the two VPC CIDRs distinct (10.0.0.0/16 and 10.1.0.0/16) and label the
Regions with their role in brackets, `ap-northeast-1 (primary)`; the note says
which parts of the base grid were left out (public subnets, NAT gateways, VPC
endpoints) so the reader does not take their absence for a design decision.

**Active/active** is the same picture with both legs solid and no
`(primary)` / `(standby)` in the Region labels. The global entry (Global
Accelerator, or Route 53 with latency routing) takes Route 53's place above
the gap. What replicates between the Regions is often not a subnet resource:
a **DynamoDB global table** is a regional service, so it goes where the
example's S3 sits - in the column between the VPC border and the Region
border, on the side that faces the gap - and **never in a subnet tier**; a
VPC with no database of its own has no data tier at all. One table icon per
Region with the role sub-label 「グローバルテーブルのレプリカ」, alone as the
example's S3 is or, when the service reaches other regional services too, at
the top of the one 「VPC エンドポイント経由」 box ("Regional services reached
over VPC endpoints"). The ECS service frame's gap-side face sends one straight
edge along the service row to it or to its box, and ONE dashed edge joins the two
tables with `arrows="both"`. The example's Aurora rows are simply left out.

## Several accounts

An account boundary is `group(.., C.ACCOUNT, gricon="group_account")`,
labelled by role (Tooling account, Production account); an ID only when the
request asks for it. Nest Cloud > account > Region > VPC and draw the Region in
every account even when it is the same Region everywhere: it is the box a VPC
lives in. Nesting steps are 30 px at the sides and the bottom and 50 px on top
(the one-line label band), more where the band holds something.
`examples/multi_account_cicd.py` carries the numbers (canvas 2410 x 1606).

- Put the shared-services account in a band across the top, as wide as the
  workload accounts under it, and spread its chain at ONE pitch across the
  band: the first label 40 px inside the Region's left border, the last
  40 px inside its right (395 px pitch in the example). `label_above=True`
  along the whole row keeps the bottom faces free for the drops; the two-line
  labels start 50 px under the Region top. Give its Region 70 px under the
  glyphs: a `sw` badge reaches 40 px below the glyph and the border sits 30 px
  under the badge.
- Workload accounts go side by side with identical grids, so the second is
  the first plus one x offset (750 px in the example: 720 px of account, a 30 px
  gap). Their tiers can be narrow, 460 px: with `tier="private"` and no data tier
  the longest label ends 178 px in, and the ECS cluster frame (400) sets the width.
- **The internet gateway stands on the VPC's TOP border**, over the spine, its
  label to the right: gateway -> ALB -> ECS service is one straight line, and
  both sides of the VPC are free for the lanes from the other account.
- **The IAM role stands in the ACCOUNT's band above the Region box, never
  inside the Region**: IAM is a global service, a role belongs to the account,
  and `lint.py` reports `global-in-region` (W) for a role in a Region box. The
  role is an `icon("role")` 60 px under the account top, `label_pos="right"`
  because its top and bottom faces are both used, its badge on the `w` face
  (`sw` and `se` land on the Region border). The AssumeRole drop comes in through
  the account's top border into its top face, `sts:AssumeRole` beside the drop.
- **The role's deploy edge goes to the LEFT face centre of the ECS service
  frame**: solid, labelled 「デプロイ」, out of the role's bottom face, along the
  band 20 px under the glyph, down a lane in the account's left band (40 px from
  the account border and 40 px from the Region's) and in with one turn. It crosses
  the Region, VPC, tier and cluster borders at right angles. Without it the role
  is a dead end.
- **The image pull comes in on the RIGHT face centre**, the mirror image: a lane
  between the VPC and the Region borders (60 px there: 20 px outside the VPC,
  40 px inside the Region), its label at the Region top + 30 on the inner side of
  the lane. The top face is the load balancer's.
- Cross-account edges are dashed **buses**: the branches share their *first*
  segment. A dashed fan-in (shared last segment) puts two dash phases on one
  run and renders as a smear. So draw ECR -> ECS in the data direction, not
  several pulls fanning into ECR. The source glyph sits where the pitch puts
  it, not above a lane: the bus drops from its bottom face into the gap
  under the band and branches there, left and right (the shared segment is the
  drop). The gap is 110 px: the pull run at the band's bottom + 40, the AssumeRole
  run at + 70, the workload accounts 40 px under it. One pull lane crosses the
  AssumeRole run; the jump arc shows it.
- A label right of a lane 40 px from a border crosses the border: put lane labels
  on the inner side.

## Several tenants

A tenant is not an AWS resource, so there is no tenant box. Show the thing
that isolates the tenants, once, and say in a step what it is:

    pool (shared)       the ordinary diagram of the shared stack. The key that
                        separates tenants goes in a role sub-label of the store
                        (「テナント ID がパーティションキー」, 「テナントごとの
                        スキーマ」) and in one step - never one database icon
                        per tenant
    silo (dedicated)    ONE tenant's environment, drawn once and labelled as
                        one tenant's (the VPC's second label line, or the
                        account box's name); the note says every tenant gets
                        the same. Two tenants are drawn only when the request
                        names two
    pool and silo       the pool's serverless chain in a `stage()` box labelled
                        with its plan, above or beside the silo's VPC; the
                        entry (CloudFront) sends one edge to each
    Namespaces on EKS   `examples/eks_managed_nodes.py` with ONE Pod icon per
                        tenant in the ONE Node box, side by side 80 px either
                        side of the spine; the Node box is SP -/+ 160. The Pods'
                        sub-labels name the tenants (「テナント A」 /
                        「テナント B」, or the names the request gives - SHORT, a
                        160 px pitch holds ~140 px). A step says that every
                        tenant's Pods run on the same nodes and that the
                        Namespace is what separates them. A second service in
                        the endpoint box (S3 beside ECR) grows that box by one
                        icon pitch, as in any diagram. No cluster frame, node
                        group or VPC per tenant
    account per tenant  "Several accounts": the shared services account on
                        top, the tenant accounts side by side with the same
                        grid, cross-account relations dashed

The identity provider (Cognito) sits outside the VPC with the entry and is
tied to it by one dashed edge labelled with what it does.

## Services outside the VPC

Global services — Route 53, CloudFront, WAF, and IAM with its roles —
sit inside AWS Cloud (an IAM role: inside its account box) but OUTSIDE every
Region box, on the ingress row, where the example puts Route 53. A global
service never sits inside a Region box: `lint.py` reports `global-in-region`
(W) for an IAM, role, Route 53, CloudFront or Global Accelerator icon inside
one (WAF is left out - a web ACL can be regional). ACM goes with what uses the
certificate: beside CloudFront outside the Region, or, for a load balancer's
certificate, which is regional, in the Region's top band above the VPC.

**What the request does not place on AWS sits OUTSIDE the AWS Cloud box.** An
in-house or existing business API, an on-premises system, a database in the
company's data center, a third-party SaaS: none of these is an AWS service, so
none is drawn inside the Cloud box, however many AWS services call it. An
in-house system goes in a Corporate data center box (`d.group(.., C.ONPREM,
gricon="group_corporate_data_center")`) beside the Cloud box, a third-party SaaS
is a plain generic icon (`traditional_server`, `generic_application`,
`office_building`) with no box, and the edge from the AWS side CROSSES the AWS
Cloud border at a right angle. Size the box like any other: label band +
80 px to the first glyph, 40 px from the widest label to the borders.
`examples/agentcore_agent.py` draws its 社内 API this way (Corporate data
center 60 px right of the Cloud, the Gateway's edge running along a row under
the tools stage). Making room for it costs a wider page, not a place inside
the Cloud.
Regional services the VPC reaches privately (S3, Bedrock, ECR) go in the
box right of the VPC, one arrow from the icon that calls them - no endpoints
glyph, no arrow per service, see "Regional services reached over VPC
endpoints". A service that is ALSO a member of a chain outside the VPC - ECR,
which a pipeline pushes to and the ECS service pulls from - is still drawn
once, in that box: the chain's arrow ends on its icon (CodeBuild -> ECR), and
the one arrow from the VPC to the box covers the pull.

A pipeline or other chain outside the VPC (CodePipeline, CodeBuild) goes in a
band across the top of the Region, above the VPC, with an empty lane on either
side. (The EKS control plane is one icon, not a chain, and it is drawn only
when the request is about it: "The EKS control plane", not here.)

    band icon row   Region top + 130
    bridge lane     60 px above the band icons: an edge that has to hop over a
                    neighbour leaves the top face, runs along the lane and
                    drops into the target's left face
    run lane        110 px below the band icons (20 px under a two-line
                    label), for edges heading to the box right of the VPC (a
                    pipeline's push into ECR)
    VPC top         band icons + 130

A pipeline's **deploy edge** goes to the LEFT face centre of the ECS service
frame (the top takes the requests, the right the endpoint arrow, the bottom the
database path). Its lane runs down inside the VPC, beside the tiers: start the
tiers 200 px right of the VPC's left border instead of 70, so that the lane, 40 px
left of them, is clear of the VPC's label, and put the pipeline icon that deploys
at the lane's x with its name to the side or above. The edge is then one drop and
one turn,

    d.edge("e-deploy", "ic-pipe", "ecs-service", (0.5, 1), (0, 0.5),
           points=[(lane_x, y_service_centre)])

This is one of the few lanes outside the tiers that stays: the pipeline is
outside the VPC, so the edge has to come in from the side. It crosses the request
line between the internet gateway and the load balancer once; the jump arc shows
it. The push into ECR runs along the band's row, down a lane 40 px right of the
endpoint box and into the ECR icon's right face; the Region border is then 40 px
right of that lane. Actors outside AWS (a developer, GitHub) stay left of AWS
Cloud.

## Audit and security services

Amazon GuardDuty, AWS Security Hub, Amazon Inspector, Amazon Macie, Amazon
Detective, AWS Config and AWS CloudTrail watch the whole account. They are not
a step of any flow, so they get **ONE `stage()` box of their own, with no edge
to the workload**: the box is how the picture says "these are switched on".
Draw the box whenever the request names one of these services or the inventory
lists one (`BOX "Audit and security"`), and draw only the services named.

    label           「監査とセキュリティ」 (English diagrams: "Audit and security")
    where           inside the Region, UNDER the VPC: the box's top is 60 px
                    under the VPC's bottom border and its left border is on
                    the VPC's left border. The Region's bottom border is 40 px
                    under the box, and its right border 40 px past the box
                    when the box is the widest thing in it. In a diagram with
                    no VPC the box is the lowest thing in the AWS Cloud: 60 px
                    under the lowest label of the workload, its left border on
                    the leftmost stage's (no stages: 30 px left of the
                    leftmost icon inside the Cloud). Several VPCs, Regions or
                    accounts: still ONE box, under the first VPC, unless the
                    request says which account or Region the services are in
    icons           ONE row, 200 px apart (the labels are long: "AWS Security
                    Hub"), the first centred 100 px in from the box's left
                    border, the glyphs 80 px under the box's top, labels below.
                    Order: GuardDuty, Security Hub, Inspector, Macie,
                    Detective, Config, CloudTrail. ONE icon per service,
                    however many detectors or trails there are
    size            h = 190; w = 200 x the number of icons - 20 (five icons:
                    980), so the right border is about 40 px past the last label
    names           the service's own name and nothing under it - not the
                    detector's id, not the trail's name
    colours         GuardDuty, Security Hub, Inspector, Macie, Detective:
                    `C.SECURITY`. Config and CloudTrail: `C.APP_INT`
    stencils        `guardduty`, `security_hub`, `inspector`, `macie`,
                    `detective`, `config`, `cloudtrail`
    edges           none between the box and anything outside it. The ONE
                    edge that may be drawn is inside the box: when the request
                    or the inventory says where the trail's logs go, an
                    Amazon S3 icon (sub-label 「監査ログ」, "audit logs") is the
                    LAST icon of the row, right of CloudTrail, with one
                    straight SOLID arrow CloudTrail -> S3, face centre to
                    face centre. That bucket is drawn here and not in the
                    endpoint box. A bucket the workload uses as well stays
                    with the workload, and then there is no arrow: nothing
                    crosses the box's border
    steps           no badge and no step for the box: it is not on a flow. In
                    the full form one `note()` line may say what the box is;
                    the hand-over names the services either way

The `icon-unwired` I lines lint prints for these icons are expected: an audit
service in this box is one of the icons that go without a line.

## Auto Scaling group frame

EC2 instances in an Auto Scaling group are one
`frame(.., C.ASG, gricon="group_auto_scaling_group")` in the application tier
around ONE instance glyph on the spine, which says the zones
(`examples/hybrid_dx_vpn_tgw.py`):

    frame           60 px under the tier's top and 30 px above its bottom, label
                    "Auto Scaling<div>group</div>"
    instance        one `instance2` glyph on the spine, 60 px under the frame's
                    top, `az="1a, 1c"`, 20 px from its label to the frame's bottom
    edges           attach to the FRAME: top centre in, bottom centre to the
                    database
    badge           `badge_near(frame, "ne", dx=-12)` — the top-left holds the
                    label

## The EKS control plane

The control plane is drawn only when the request is about it - API endpoint
access (public or private), a private cluster, control-plane networking - or
names it. Add it to the picture in "ECS and EKS" and change nothing else:

    icon            ONE `service("eks", .., label_above=True)` labelled
                    `Amazon EKS<div><i>control plane</i></div>` (the sub-label in the
                    diagram's language: `コントロールプレーン`), outside the VPC, inside
                    the Region, in the column of the 「VPC エンドポイント経由」 box and
                    centred on it: glyph top 200 px above the box's top
    line            ONE dashed, arrowless edge (`arrows="none"`) drawn FROM the cluster
                    frame: `exit_at=(1, 0.25)` (the right-face centre is the image
                    pull's), along that y to a lane 30 px right of the VPC border, up
                    the lane to the glyph's row, into its left-face centre
                    (`points=[(lane, y_exit), (lane, glyph_centre_y)]`). Lint reports
                    the tail as I `exit-off-centre`
    endpoint badge  moves from the box's `nw` corner to `sw`: the lane passes `nw`, and
                    `ne` lands on the Region border
    step            says that the link is EKS-managed network interfaces in the
                    cluster's subnets, and that the control plane itself runs in a VPC
                    AWS manages

The cluster frame still carries every workload edge, and an `eks` service icon
does not go inside the VPC unless the request asks for EKS as one icon.

## Adding a node to a tier

First decide what the new resource is ("One icon per role"): the same role as
something already there is not a new icon but a zone in its label. A new role
gets an icon with its zones. In the row it joins it stands 200 px or more from its
neighbour (two labels side by side need their widths plus 20 px); on the spine
only when the request passes through it. A cache beside the database, say, joins
the data tier's row: the tiers and the VPC grow to the right by what it needs,
and the spine stays where it is.

A second icon row needs a taller tier: the upper block is 107 px (glyph and a
three-line label) and the gap to the next glyph at least 40 px, so the rows are
150 px apart or more.

When the lower node's edge comes from the upper node's right face, offset the
lower node to the right so the edge reaches its top face with one bend: the
turn, and so the lower glyph's centre, clears the upper label's right end by
10 px.

Growing a tier moves everything under it by the same amount: the tiers below
it, the bottoms of the VPC, the Region and the Cloud, the canvas height and the
step spacing (`(height - 36 - 170) // N`). Re-derive every waypoint, badge and
edge label below the change, and the box of services reached over VPC endpoints,
which stays centred on its caller.

## When a node's faces are full

A node has four faces, one of them under its label. When a new edge finds
none free, take the first of these that works:

1. **A tail on a face that already carries tails.** Exits on one face fan
   out ~12 px apart - at most three per face, the one that turns down
   earliest lowest, so no vertical crosses another run's horizontal. Only tails
   fan; every arrowhead still lands on a face centre.
2. **A tail beside an arrowhead.** A face whose centre takes an incoming
   arrowhead can still send a tail out ~12 px or more from that centre. On a
   round glyph keep it within 0.25 .. 0.75.
3. **Move the other end.** Put the new node where its run reaches a face that
   is still free.
4. **Move a label**, only now and only for one of the reasons in "Where the
   label goes": `label_pos="right"` frees the bottom face for a straight drop,
   and `label_above=True` frees it when the right face is taken too.

The ECS service frame has its own label in the corner and so all four face
centres free: requests at the top, the database path at the bottom, the endpoint
arrow at the right, a pipeline's deploy edge at the LEFT.

Two arrowheads on one face centre are right only as a fan-in that shares the
last segment (review-checklist item 5); anything else takes another face.
Never route an edge through the face its label sits on: lint reports
`edge-through-label-face`.

## Frames: a resource that holds others

A `frame()` is a dashed box in the service's colour with the service's own
glyph in the corner and its name top-left in English. It is for a **real AWS
resource that contains others**: an ECS cluster and its service, an EKS cluster
("ECS and EKS"), an Aurora DB cluster around its writer and its reader, an Auto
Scaling group.

It is NOT a second name for one icon: an "Aurora DB cluster" frame around a
single Aurora icon says one thing twice, so that icon stands in the tier without
a frame. `lint.py` reports `frame-restates-icon` when a frame holds exactly one
icon and the two have the same glyph.

    size            the outer frame 60 px under the tier's top (its two-line label)
                    and 30 px over its bottom; a frame inside it 60 px under its
                    top, 40 px in from its sides, 30 px over its bottom
    width           an edge that enters at the top centre passes beside the label:
                    width = 2 x (52 + the label's width + 20). Two-line labels
                    ("Amazon ECS<div>service</div>") keep it at 320
    corner glyph    the first 40 px of the top-left corner: no lane within 40 px
                    of a frame's left border
    Aurora members  120 px either side of the spine in a frame of 440, 80 px under
                    its top (the fork runs above them), 20 px or more under their
                    labels
    draw order      subnets, then the frames from the outside in, then the icons
    badges          `ne` or `nw` of the icon inside, on the side away from the
                    frame's label; a frame itself takes `ne`, never `nw`, and never
                    on the border line ("Step badges")

Edges cross frame borders freely; what they must not cross is a label.
`lint.py` estimates every label at its real position and reports
`label-crosses-border` when a border runs through it - but the estimate is
+-10 px, so look at the render.

## Availability Zone frames, when the request asks for them

Zone frames are not the default ("Subnet tiers and zones"). When the request
asks for them, or a diagram being revised has them, the zones become columns over
the tiers. `SP` is the spine; everything else stays where the grid puts it:

    d.subnet(...)         the tiers first, SP - 390, 780 wide, WITHOUT az=
    d.az("az-a", "Availability Zone<div>ap-northeast-1a</div>", SP - 450, TOP - 70, 360, H + 100)
    d.az("az-c", "Availability Zone<div>ap-northeast-1c</div>", SP + 90, TOP - 70, 360, H + 100)
    d.asked("az-frame", "<the user's words>")

    TOP, H                the first tier's top and the height of all the tiers
                          with their gaps. The VPC starts 60 px above the frames
    on the spine          what spans the zones: the load balancer, `az=` as usual
    in each column        SP - 180 and SP + 180: a copy per zone of what stands in
                          each one - the NAT gateway, the task, the node - and the
                          writer and the reader
    frames                they cross both zones: cluster SP -/+ 310, service
                          SP -/+ 270, Aurora SP -/+ 270 with a two-line label
                          ("Aurora<div>DB cluster</div>"), so that every label
                          ends before the zone's border

## Line jumps

Every edge carries `jumpStyle=arc;jumpSize=10`, so crossings arc over each
other instead of forming ambiguous plus signs; a couple of clean arcs read
better than a long detour. The PDFs have no arcs: `Diagram(jumps=False)`.

## Step badges

Place badges with `badge_near(cid, n, ref, corner)` so they follow the icon
when the grid moves: at a corner (`nw`, `ne`, `sw`, `se`) the 36 px badge spans
4 to 40 px beyond the glyph, at a face (`n`, `s`, `w`, `e`) 18 to 54 px. A step
that belongs to two places has its number at both.

- Keep 10 px clear of every line; `lint.py` measures it. Check each segment of
  a routed edge separately: a badge that clears the vertical run can sit
  exactly on the bend or on the horizontal run.
- Pick a corner or face that no edge uses: `badge_near(.., "e")` on a node
  whose right face carries an exit puts the badge on that edge.
- A label above a glyph fills the space a corner badge would use: badge
  `label_above` nodes at `w` or `sw`.
- Stage boxes centre their label on the top border; other boundaries
  put it top-left beside the group icon. A badge straddling a border there
  turns "Order intake" into "Order intak8". Badge a frame at `n` or `ne`,
  never at `nw` ("Frames: a resource that holds others" -> badges).
- Keep a badge off a border LINE too: it is drawn last, so it paints over the
  stroke and leaves a 36 px gap in the box. A node sitting just inside a
  boundary needs its badge pushed clear of it — `badge_near(.., "nw", dx=-30)`
  on an internet gateway 20 px inside the VPC border, not the `dx=0` that
  suits one centred on it (and the Region border then stands 10 px past that
  badge, which reaches further left than the label).
- Inside a stage box a `nw` / `ne` badge reaches 40 px above the glyph, so an
  icon row less than 80 px below the box top puts the badge on the centred
  label: keep the row at box top + 80 or more, or badge at `sw` / `se`.
- After moving any edge, re-check the badges: they sit in exactly the bands
  that horizontal runs like to use.

## Edge labels

`edge(label=...)` draws 13 px text centred on the midpoint of the whole
polyline, 14 px above it (`label_dy=-14`). On a routed edge that midpoint is
often on a vertical run or on the shared trunk of a bus, so move it along the
path first: `label_along` goes from -1 (source end) through 0 (midpoint) to 1
(target end); `label_dx` / `label_dy` then shift it in px. A label beside a
vertical run needs `label_dx` of about half its width plus 10 px (count 7 px
per Latin and 13 px per Japanese character). When a label does not fit the
lane it sits in, shorten the text first — 同期 instead of 同期レプリケーション
with the long form in the note — before re-deriving coordinates. Do not leave a label where it
straddles a vertical boundary line: keep the label's estimated width plus
20 px clear of any border or parallel line, and a labelled edge coming in from
outside the Region needs label width + 40 px between the border and the first
icon.

## Things that will bite

- A label is wider than its glyph: "Amazon Route 53" is about 130 px under a
  48 px square. Check neighbouring labels and break long ones with `<div>`,
  keeping "AWS" or "Amazon" with the first word (`"AWS Transit<div>Gateway</div>"`,
  `"Amazon RDS for<div>PostgreSQL</div>"`). A load balancer is not broken but
  shortened to `ALB` / `NLB` ("Where the label goes").
- Two horizontal edges sharing a lane overlap exactly; give them different y.
  lint reports `edge-overlap` for two unrelated edges on one line and
  `edge-parallel-close` for two under 8 px apart (W) or under 20 px apart over
  a long run (I: fine for the fan out of one face, a reason to look otherwise).
- An icon ON a border (an internet gateway on the VPC border) is drawn after
  the box: the builder then puts the page colour behind its label, and behind
  a round line-art glyph, so the border stops at the icon instead of running
  through the name. That works on an unfilled boundary only; do not put an
  icon on the border of a tinted subnet.
- An edge entering a stage box through the top border crosses the
  centred label unless it enters well off-centre (a top-left label bites near
  the left end). Shifting x is not always enough: if the edge turns inside the
  box, turn below the label band — box top + 45 or lower for a one-line label.
- Cells paint in call order: when a dashed edge shares a segment with a solid
  one (a log branch on a request bus), emit the dashed edge first, or the
  shared segment renders dashed.
- Two off-centre exits on opposite faces at similar heights read as one line
  passing behind the icon. Keep them well apart vertically, or turn one within
  20 px of the glyph so the eye sees a corner. The same goes for an exit on
  the face OPPOSITE a centred arrow on an ICON; a frame is wide enough that the
  eye sees two edges.

## Non-VPC diagrams

A serverless or event-driven design has no VPC, subnets or zones, so the grid
above does not apply. Group the services into `stage()` boxes (dashed grey,
label centred on top) and lay each stage out as a chain:

- `label_above=True` is the primary tool, not staggering. It frees the bottom
  face and lets two nodes stack with a straight vertical edge. Apply it by row
  or by column, consistently — mixed label positions in one row look jumbled.
- Where the bottom face cannot be freed, stagger by half a column and connect
  with a single-bend hop: exit a face centre, one bend, enter a face centre.
  A pipeline of single-bend hops has zero crossings, worth more than a tidy grid.
- One client with several destinations sends one bus from its right face: the
  straight branch has no waypoints, the others turn at a shared x
  (`points=[(x, y_client), (x, y_target)]`).
- Size the canvas to the chain, not to 16:9 ("Margins": the page ends 30 px
  under the lowest box - the AWS Cloud when the stages sit inside one - and
  the panel starts 20 px right of the outermost). A long linear pipeline
  either accepts an empty corner inside that page or folds into a staircase
  over two or three rows.
- `steps()` fits itself to the canvas height (96 to 150 px per step) and warns
  when a step's text overflows its box or the list runs past the bottom; ten
  steps need about 1100 px of height. Trust the warnings.
