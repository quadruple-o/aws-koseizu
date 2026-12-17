# Layout and edge routing

How to place boundaries, nodes and edges so the render reads like an AWS
architecture PDF. Numbers assume the builder's sizes — 48 px icons, 16 px
labels (20 px on AWS Cloud and Region), 36 px step badges, 40 px group icons,
13 px edge labels — and label widths of 0.55 em per Latin and 1.0 em per CJK
character (what `est_lines` in `scripts/awsdiagram.py` uses): at 16 px, 9 px
per Latin and 16 px per Japanese character and 19 px per line, so a glyph
with a two-line label under it is an 88 px block.

Terms: **boundary** — an AWS box (Cloud, Region, VPC, AZ, subnet) with a
**group icon** in its corner; **redundancy box** — the grey dashed box from
`multi_az()` around the ONE icon of a resource that runs in every zone;
**frame** — the dashed box from `frame()` for a resource that holds several
different icons (an Aurora DB cluster, an EKS cluster), or for an Auto Scaling
group, a resource of its own even around one instance; **stage box** —
the dashed grey group from `stage()`; **edge** — a connection line;
**face** — one side of a node; **lane** — an empty strip edges run through: the **corridor**, the 180 px column between the two AZ
boxes that belongs to both zones, or a **channel**, any other gap between two
boxes (between two tier rows, between a tier row and its AZ border, between
two stage boxes); **step badge** — the numbered black circle.

## Contents

- Nesting
- Margins: the page hugs the drawing
- The grid
- Subnet tiers
- One icon per logical resource
- Where the label goes
- Redundancy boxes: showing that one icon spans the zones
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
- EKS cluster frame
- Adding a node to a tier
- When a node's faces are full
- Frames: a resource that holds several icons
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

## Margins: the page hugs the drawing

Size the canvas to the drawing and every boundary to what it holds. Empty
page and empty bands inside boxes make the diagram smaller when it is scaled
to fit a slide or a README, and they say nothing. `lint.py` reports
`page-margin` (more than 60 px of empty page beyond the drawing on a side)
and `loose-box` (a border more than 60 px — the top border 100 px — from the
nearest thing inside it); fix both like any other W.

    page            title at (40, 30) and the rule at 160 as `title()` draws
                    them; the outermost box 30 px under the rule; the canvas
                    ends 30 px under the lowest box and the panel starts 20 px
                    right of the outermost box (`panel_x` = its right border
                    + 20). Nothing sits under the drawing: no footer line
    box in a box    30 px between an outer border and an inner one on the
                    sides and the bottom, where nothing else sits in the band.
                    On the top, the outer label band plus the clearance under
                    it: 50 px under a one-line label (AWS Cloud, Region),
                    60 px under a two-line one (VPC)
    box around icons  40 px from the outermost label - or badge, when a
                    corner badge reaches further - to the border on the
                    sides and the bottom (30 px where two boxes share a
                    border and one holds two-line labels); the icon row
                    starts 80 px under a stage box's top ("Step badges"),
                    100 to 140 under a tier row's ("The grid" -> icon row)
    a band that holds something  exactly what it holds plus the clearances:
                    a glyph's label + 40 px to the border (the Route 53 band
                    left of the Region), a badge + 10 px when it reaches past
                    the label (the gateway's `2` sets the Region's left
                    border), a lane + 40 px to the border it runs beside (the
                    band between the AZ box and the VPC border when a run to
                    something outside the VPC has to turn there; the one
                    straight arrow to the endpoint group needs none, so that
                    band is the plain 30 px), a label's estimated width
                    + 20 px on each side
    what stays wide  the corridor (180 px, "The grid"), a redundancy box
                    (it has to cross both AZ borders, "Redundancy boxes"),
                    the zone halves (mirrored about the corridor, so the wider
                    tier sets both: 240 px in the example), the gap between
                    two Regions (the replication label, "Several Regions").
                    Lint leaves the redundancy boxes and the width of the
                    subnet tiers alone for this reason
    panel           `steps()` spreads the steps over the panel's height, but
                    its default spacing stops at 150 px and starts at 96, so
                    pick it so the note lands at the bottom: `spacing =
                    (height - 36 - room) // N` with `room` the note's height
                    plus 40 - about 90 for a two-line note, 220 for a long
                    one - and on a short page a value by hand (100 in
                    `examples/serverless_api.py`) so the list ends about
                    60 px above the bottom

Tightening a diagram is done from the inside out: set the icon rows and
lanes, wrap each tier around them, the AZ boxes around the tiers, then the
VPC, Region and Cloud, then the canvas. `examples/multi_az_alb_ecs_aurora.py`
carries every number.

## The grid

For a VPC diagram put Availability Zones on **columns** and tiers on **rows**:
the public tier on top, the private application tier under it, the private
data tier at the bottom, each one box spanning both zones. Two AZ columns and
three tier rows leave the whole right-hand side of the page free, which is
where the group of services the workload reaches over VPC endpoints goes, and
they put both AZ labels above every tier, where nothing crosses them.
`examples/multi_az_alb_ecs_aurora.py` is the reference grid; its docstring
carries these numbers.

    tier row        one per tier for the whole VPC - not one per zone -
                    660 wide and 290 to 340 tall (data 290, application 295,
                    public 340), running from 60 px inside the left AZ box to
                    60 px inside the right one, so it crosses the corridor;
                    group icon and two-line label in the top-left. 40 px
                    between rows
    corridor        180 px between the AZ boxes: the COLUMN that belongs to
                    BOTH zones, and where every resource that spans them is
                    drawn, centred on it
    zone half       the part of a tier row inside one AZ box, for the
                    resources that really are one per zone: 240 px wide,
                    which is the widest per-zone label (the Aurora instances')
                    plus 20 px to the frame border and 30 px to the tier border,
                    with the rest as air: no lane runs in the zone half. Put every per-zone glyph
                    on one zone column (200 px from the corridor centre in the
                    example: the Aurora column, shared by the NAT gateways);
                    the two halves mirror each other about the corridor, so
                    the zones read as equals
    icon row        the first icon row sits under the tier label band: tier
                    top + 140 for a bare icon (clear of the two-line label and
                    of a `nw` badge), + 100 when it sits inside a redundancy
                    box whose own label band takes the badge's place (the
                    load balancer's), + 130 inside a box that starts 60 px
                    under the tier top (the ECS service's, `nw` badge), + 150
                    when a lane runs above the box; a second row 130 - 150 px
                    lower when the tier needs it, as the public tier does for
                    its NAT gateways ("Adding a node to a tier")
    frame label     a frame crosses the corridor and puts its label top-left,
                    inside the LEFT AZ box: keep that label under ~150 px so it
                    ends before that box's inner border, breaking it in two
                    lines when it does not fit, or the dashed AZ line runs
                    through the text
    AZ box          70 px above the tier rows (the two-line AZ label) and
                    30 px below them; label centred on the top border, above
                    every tier; 60 px from its side borders to the tier (the
                    band is empty: the application -> database path runs down
                    the corridor, not here - "The application -> database path")
    VPC             60 px above the AZ boxes and 30 below; the internet gateway
                    centred on the left border, no glyph on the right one, and
                    the box of services reached over VPC endpoints in the band
                    between that border and the Region. The right border sits
                    30 px past the right AZ box, and the endpoint group's box
                    60 px past the border
    Region / Cloud  Region 50 px above the VPC, 30 below; Cloud 50 above the
                    Region, 30 below, and 30 px under the rule `title()`
                    returns. On the left the Region border stands 40 px past
                    the internet gateway's label and the Cloud border 40 px
                    past Route 53's; on the right the Region border stands
                    40 px past the endpoint group's box and the Cloud 30 px
                    past the Region ("Margins")

A row is as tall as what it holds plus 40 px under the lowest label: the
public row (a redundancy box beside the NAT row) is 340, the application row
(a redundancy box 60 px under the tier's top) 295, the data row (the Aurora
frame) 290 — "Redundancy boxes" and "Frames: a resource that holds several
icons" below have the numbers.

## Subnet tiers

Split a VPC into **tiers, not CIDRs**: the public tier, the private
application tier and the private data tier. Draw **one `subnet()` box per
tier for the whole VPC** — not one per Availability Zone — filled, labelled
`Public subnet`, `Private subnet / application`, `Private subnet / data`. The
box runs from inside the left AZ box, through the corridor, into the right
one, so a tier is one continuous thing; the dashed AZ borders drawn over it
are the lines that say which half sits in which zone. Draw the tiers FIRST
and the AZ boxes after them, so those borders stay whole across the fills.

The reader has to see at a glance which tier a resource sits in, and
`10.0.10.0/24` does not say that; the VPC box carries the addressing.
`subnet()` refuses a label with a CIDR in it, and `lint.py` reports
`subnet-cidr`, `subnet-unfilled`, `subnet-tier` (two boxes with the same
label in one VPC) and `subnet-per-az` (a box that fits inside one AZ box of a
VPC that has several).

    size            "The grid" -> tier row has the width and the heights
    fewer tiers     a VPC with no data tier drops that row; a VPC with one
                    private tier only uses tier="private", label `Private
                    subnet`. Name the tier whenever two private boxes are
                    stacked in one VPC (`load balancer`, `resolver endpoints`,
                    `directory` in `examples/hybrid_dx_vpn_tgw.py`)
    leaving one out a page too small for the public tier may omit it, but then
                    the note has to say so and the load balancer stands in the
                    band between the VPC border and the AZ boxes
                    (`examples/multi_region_dr.py`)

**The AZ labels.** With the zones as columns their labels sit on the top
border of each column, above every tier row, and nothing crosses them: the
official centred position needs no nudging. `az()` still has `label_dx` (slide
it along the border) and `label_bottom=True` (move it to the bottom border) for
the diagram that has to put something above its tiers.

## One icon per logical resource

A resource that spans the zones is **one icon, centred on the corridor
column**, never a look-alike pair with one icon per zone. One Application Load Balancer,
one ECS service and its task, one Auto Scaling group instance, one Transit
Gateway attachment, one Route 53 Resolver endpoint, one managed directory:
each is a single resource that keeps a node, a task or an ENI in every zone,
and the dashed `multi_az()` box around it and the step panel are what say so.
Two identical squares in two boxes say "two load balancers".

What stays **one icon per zone**, in that zone's half of its tier:

- separate zonal resources — a NAT gateway in each zone;
- members with different roles that the diagram names — an Aurora writer and
  reader, an RDS primary and standby;
- members with the SAME role in different zones — two Aurora readers in a
  standby cluster — **with the zone in the italic sub-label**
  (*リーダーインスタンス（ap-northeast-3a）* / *（3c）*). Two icons that differ
  in nothing but position tell the reader nothing; the zone in the label is
  what makes them two instances rather than one drawn twice.

`lint.py` reports `frame-twin-icons` when one dashed box - a `multi_az()`
redundancy box or a `frame()` - holds two icons with the same stencil AND the
same label. That is the check the third case above satisfies by naming the
zone: identical labels inside one box are the look-alike pair the box exists
to replace. Outside a box it does not fire: two `NAT gateway` glyphs in the
two halves of the public tier are correct.

The payoff is that everything on the corridor lines up in one column, so the
request path is a straight drop: in
`examples/multi_az_alb_ecs_aurora.py` the internet gateway runs straight into
the load balancer and the load balancer straight down into the ECS service — no
bus, no mirrored labels, no off-centre arrowheads, no bend. The icon the drop
leaves has its label to the RIGHT of the glyph so its bottom face is free
("Where the label goes").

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

**A corridor icon that drops straight down is labelled to the RIGHT.** An icon
centred on the corridor whose outgoing edge goes straight down to an icon
centred on the corridor in the tier below, and whose right face is otherwise
free, takes `label_pos="right"`. The edge is then ONE vertical line from its
bottom-face centre (0.5, 1) to the lower icon's top-face centre (0.5, 0) with
no waypoints - a straight drop beats a three-bend step round a label, which
is what the name under the glyph used to cost. The load balancer is the normal
case (`ALB` to the right of the glyph, inside its redundancy box and clear of
the AZ border: `examples/multi_az_alb_ecs_aurora.py`, and the ALB in
`examples/hybrid_dx_vpn_tgw.py`). Two limits:

- the right face has to be free. An icon whose right face carries an edge - the
  ECS service, with its arrow to the endpoint group - keeps its name under the
  glyph;
- the label has to fit between the glyph and the nearest border or lane: a
  one-word `ALB` does, a two-line name beside the corridor's 180 px may not.

A step badge for such an icon does not go at `ne`, where the label is: take
`sw` (the line runs down the centre, so the corner under the glyph on the
side away from the label is free).

**A name that does not fit is shortened, not moved.** The corridor is 180 px:
a label to the right of a glyph on its centre has 60 px before the AZ border,
and `Application Load Balancer` does not fit there or under it in one clean
line. It is written **ALB** on the glyph (and `NLB` for a Network Load
Balancer) with the full name in the step panel, which is the one place this
skill accepts a short form for an AWS name - it is what the console and the AWS
docs call it. Everything else stays verbatim: never `ECS svc`, never
`RDS(Postgres)`.

## Redundancy boxes: showing that one icon spans the zones

One icon on the corridor is right, and on its own it is not enough: nothing in
a single ECS square says the service keeps a task in each zone. That is what
`multi_az()` is for - a **grey dashed box around the one icon, crossing both AZ
borders**, labelled マルチ AZ 冗長化.

    d.multi_az("mz-alb", 710, 450, 340, 170)                       # label on top
    # the ECS box has a drop through its top AND its bottom border: a two-line
    # label in the top-left, left of the AZ-a border, in a box widened to 380
    d.multi_az("mz-ecs", 690, 860, 380, 205, label="マルチ AZ<div>冗長化</div>", label_dx=-140)

It is deliberately neutral: grey, no group icon, no service colour, no second
copy of the icon's name. It makes a claim about availability - losing a zone
does not take this out - and nothing else.

    width           crosses both AZ borders with 80 px to spare on each side:
                    710..1050 over a corridor of 790..970
    height          the icon, its label, and the box's own label band (22 px)
                    with ~25 px of air between them
    label position  the label sits centred ON a border, so put it on a border
                    no edge crosses. The spine drops down the corridor centre,
                    which is exactly where a centred label sits. A box the
                    spine only leaves (the load balancer's) keeps the label on
                    top; a box the spine drops INTO but nothing leaves would
                    take `label_bottom=True`. The ECS box is crossed at the
                    centre line on BOTH borders (the load balancer's drop in,
                    the database path out), so its label goes to the side:
                    `label="マルチ AZ<div>冗長化</div>"` with `label_dx=-140`,
                    a two-line 73 px label in the 100 px left of the AZ-a
                    border (the box widened to 380, 690..1070), 13 px clear of
                    the border and of the box edge
    label width     it has to stay inside the corridor or the dashed AZ line
                    cuts through it: マルチ AZ 冗長化 is 127 px, a 180 px
                    corridor takes it, a 160 px one only just
    where to use it the resources whose redundancy is the point of the diagram
                    - the load balancer, the application (ECS service, EC2
                    fleet), the database. Not every shared endpoint that
                    happens to have an ENI per zone

**When there is no room.** A tier row 220 px tall cannot hold the box's label,
the icon's label and the icon, and a diagram that leaves its public tier out
altogether has no zones to cross. Then the step panel says it instead, the way
`examples/multi_region_dr.py` and `examples/multi_account_cicd.py` do - and the
note says which one the page is doing. Do not shrink the box until it stops
crossing the AZ borders: a box that fits inside one zone says the opposite of
what it is there for.

## Load balancers

A load balancer has **nodes in a subnet of every Availability Zone it is
enabled in** - public subnets for an internet-facing one, private for an
internal one - so it belongs inside the tier, not in the band beside it. Draw
it as **one ordinary `service("elastic_load_balancing")` icon** centred on the
corridor in a `multi_az()` box, labelled `ALB` to the RIGHT of the glyph. No
frame and no "load balancer node": the icon is the resource the reader knows,
and the box is what says it runs in both zones.

    public tier     340 tall: the load balancer on the first icon row, the two
                    NAT gateways on a second one 130 px lower, beside the box
    label           `ALB`, to the right of the glyph (`label_pos="right"`, see
                    "Where the label goes"): the ingress comes straight in on
                    the left face, and the bottom face is free for the drop to
                    the application tier - ONE vertical line from (0.5, 1) to
                    the ECS service's top-face centre (0.5, 0), no waypoints,
                    through the box's bottom border and the next tier's
                    redundancy box. The label ends ~30 px before the AZ-c
                    border, inside the box. A role in an italic sub-label goes
                    under `ALB` where the corridor is wide enough for it
    redundancy box  450..620 around an icon row at 520: the box's own label
                    on top, the glyph, then the `sw` badge (40 px under the
                    glyph) and 10 px to the border
    badge           `sw`, not `ne`: the label is on the right, and the corner
                    under the glyph on the left of the drop is free
    NAT gateways    one in each zone half, on the second icon row, so the
                    ingress run crosses an empty half. Badge `sw` with
                    `dx=-40` on the left one and `se` with `dx=40` on the
                    right, clear of their own labels

`network_load_balancer` and `gateway_load_balancer` are the same picture for
the other types. A load balancer that does NOT drop straight to an icon on the
corridor below it - one whose right face carries an edge, say - keeps its name
under the glyph like any other icon.

## Regional services reached over VPC endpoints

Stacking the tiers leaves the whole right of the page free, and that is where
the regional services the workload reaches over **VPC endpoints** go: a column
of ordinary service icons in the band between the VPC border and the Region's,
inside **ONE `stage()` box** labelled 「VPC エンドポイント経由」 (English
diagrams: "via VPC endpoints") and reached by **ONE arrow**.

Draw **no endpoints glyph**. An `icon("endpoints")` on the VPC border is one
more thing to explain, it forces every service arrow through a single round
node, and a round node is where arrowheads float off the glyph. Draw **no
arrow per service** and **no `callout()`** either: one line per service
crowds the calling icon's faces and the page, and the box label already says
what a callout used to say. The services stay ordinary service icons - S3, ECR
and Bedrock keep their own glyph and name - so the reader still sees which
services they are; it is the path that is drawn once.

    box             `stage()`, thin grey dashed, label centred at the top,
                    60 px right of the VPC border. It hugs its contents
                    ("Margins"): 40 px under the lowest label, 30 px each side
                    of its own label (180 px, wider than any icon label in it:
                    240 in the example). A group of one service is still
                    boxed - the label is what says "over a VPC endpoint"
    icons           one column, ~104 px apart, the first 80 px under the box's
                    top, as in any stage box (the `nw` badge sits outside the corner)
    centring        the box is centred VERTICALLY on the calling icon's row,
                    so the arrow is a straight horizontal line
    arrow           ONE edge from the calling icon's right-face centre
                    (1, 0.5) to the box's left-border centre (0, 0.5). No
                    waypoints. Two different icons that call services over
                    endpoints each send their own single arrow to the box
    badge           the step's badge sits on the box's `nw` corner; the step
                    text says the services are grouped and reached by one
                    arrow
    Region border   40 px past the box
    opposite faces  an edge that leaves the LEFT face of the calling icon at
                    the same height as the arrow leaves the right one reads,
                    at 1x, as one line passing straight through the icon. The
                    ECS service's left face is free in the standard diagram (the
                    database path leaves the bottom, "The application ->
                    database path"); if something does use it, send that edge
                    off-centre - (0, 0.2), 14 px above the centre - or turn it
                    within 20 px of the glyph
    attach points   a service square is filled, so a tail anywhere on its face
                    touches the glyph; keep exits ~9 px apart and inside the
                    face. A ROUND glyph (`internet_gateway`) is a circle
                    inscribed in its 48 px box, and a tail further than 12 px
                    from the face centre - outside 0.25 .. 0.75 - floats
                    visibly off it

## The application -> database path

The path from the application to the database goes **down, through the
corridor, and splits inside the data tier**. It never leaves the tiers: no lane
in the band between the tier rows and the AZ borders, no run down the outside of
the VPC. The picture is one vertical line down the corridor centre and a short
fork just above the database icons:

    start           the bottom of the ECS service: the bottom-face centre of its
                    redundancy box (the icon's own bottom face is under its
                    label), `exit_at=(0.5, 1)` on `mz-ecs`. An application that
                    is a bare icon with its label to the side starts on the
                    icon's own bottom face
    drop            straight down the corridor centre (x = the spine, 880 in
                    the example) through the tier border, the gap and the data
                    tier's border, into the Aurora DB cluster frame: one vertical
                    run, drawn once, because the writer and the reader edge
                    SHARE it (a bus: both leave the same point, so their first
                    segment is the same line - lint lists that as an I)
    fork            a horizontal run 30 px above the instances' tops
                    (`Y_FORK = Y_DBI - 30`), under the frame's label band so it
                    cuts no label, from the spine to each instance's centre x
    entry           down into the TOP-face centre of the writer and of the
                    reader, `entry_at=(0.5, 0)`: 30 px of vertical run for the
                    arrowhead
    waypoints       `points=[(spine_x, Y_FORK), (instance_cx, Y_FORK)]` on both
                    edges
    badges          the two instances take their OUTER top corner (`nw` on the
                    left one, `ne` on the right one): the fork runs between
                    them. The frame's own badge takes `ne` with `dx=-24`, off
                    the corridor centre the drop runs down
    redundancy box  the drop crosses BOTH the top and the bottom border of the
                    ECS box at its centre line, so the box's label cannot sit
                    centred on either: two lines (`マルチ AZ<div>冗長化</div>`) in
                    the box's top-left corner, in the 100 px left of the AZ-a
                    border - the box is 380 wide (690..1070 over a corridor of
                    790..970), `label_dx=-140`
    replication     the writer -> reader dashed edge stays straight between the
                    two instances at the icons' centre height, its label lifted
                    22 px (`label_dy=-22`): the fork is a row above it

`lint.py` reports `tier-detour` (W) for an edge between two things inside the
subnet tiers of one VPC whose route has a bend left or right of every tier box -
the old picture, two lanes round the outside of the tiers. Lanes outside the
tier rows stay legitimate only for an edge with one end OUTSIDE the tier stack:
a pipeline's deploy edge entering the ECS box's left face ("Services outside the
VPC"), an ingress run in from the internet gateway, the arrow to the VPC-endpoint
group. A database fork in a zone half works the same way in a smaller diagram:
`examples/multi_region_dr.py` drops from the ECS icon's bottom face (its label is
above) to a fork at y=1020, 30 px above its Aurora instances, in both Regions.

## NAT gateways

Draw a NAT gateway in each zone's half of the public tier and **give it no
edges at all**. It is there so the reader sees that egress is per zone; the
step panel says where the traffic goes.

Wiring it costs more than it buys. The return path is two long runs back
across the page, through the halves the ingress already crosses, and it puts a
third edge on the internet gateway, which straddles the VPC border and has
only two usable faces. Nothing in the picture is clearer for it.

**This exception is for NAT gateways and nothing else.** Which icons get a
line, and which lines are dashed, is in SKILL.md -> "Hard rules"; `lint.py`
lists an icon that no edge touches as `icon-unwired` (I).

## Hub and several VPCs

A Transit Gateway with two or more VPCs puts the hub on the left and stacks the
VPCs on the right; the AZ-column grid still applies inside each VPC.

- Stack the VPCs vertically, 50 px apart. Their height is the sum of their tier
  rows (40 px apart) plus 190 px — the AZ box 70 px above the rows and 30
  below, the VPC 60 above the AZ boxes and 30 below
  (`examples/hybrid_dx_vpn_tgw.py`: 810 px for two tiers of 350 and 230,
  1040 for three of 250, 280 and 240). A corridor wider than the 180 px of a
  single-VPC page — 280 px there — is worth it when the icons on it carry a
  role sub-label as well as a name. Use the same rows in every VPC
  so the grids line up. Give the VPCs the same width; widen the
  subnets of the emptier VPC rather than leaving a ragged right edge.
- Put the hub left of the VPCs at the vertical centre of the stack with
  `label_above=True`: its left face takes the Direct Connect link, its bottom
  face the VPN and its right face one bus to every attachment. A corporate
  data center box on the far left sits centred on the hub's row and is sized
  to its content: label band + 80 px to the first glyph, 40 px from its
  lowest and widest labels to the borders (390 × 508 in the example).
- Bus trunk: exit the hub's right face centre, run to 40 px before the VPC
  border, branch up and down along that x, and enter each attachment's left
  face centre: `points=[(trunk_x, hub_cy), (trunk_x, attachment_cy)]`.
- One `transit_gateway_attachment` per VPC — it is one resource with an ENI in
  a subnet of each zone — in the band between the VPC border and the AZ boxes,
  level with the icon row of the first tier; its right face runs straight
  into that tier's icon on the corridor. Make the band between the VPC border and the AZ
  boxes 200 px with the glyph centred 100 px inside the VPC border: the
  attachment's two-line label is ~121 px wide and keeps 40 px to each border.
  The VPC label ("Shared services VPC" is ~160 px from its group icon)
  reaches past the AZ box's left border; the 60 px between the VPC top and
  the AZ boxes is what keeps it clear.
- A VPC label this long also collides with a one-line AZ label centred on the
  AZ top border; break the AZ label in two ("Availability Zone" /
  "ap-northeast-1a") and give the AZ box 70 px above the tiers, as "The grid"
  says. With the zones as columns both AZ labels sit on the top border above
  every tier, so neither box needs `label_bottom`.
- The canvas ends up about 2100–2300 px high for two VPCs (2280 in the
  example: rule at 160, Cloud 190..2250, 30 px under it); 16:9 is not worth
  fighting for. The default `steps()` spacing caps at 150 px and leaves the
  lower panel empty on a tall canvas: pass `spacing=(height - 36 - 220) // N`.
  `examples/hybrid_dx_vpn_tgw.py` carries the worked numbers.

## Several Regions

Two Regions go side by side inside one AWS Cloud, each with the AZ-column grid
above, and the standby is the primary **reflected** about the gap, not copied:
the data column and the S3 column of both Regions then face the gap, so the
Aurora Global Database and S3 replication edges are straight dashed
horizontals that cross only borders at right angles. A translated copy sends
both edges on a detour under the page. The price is that the standby's request
flow reads right to left; the symmetry is worth it.
`examples/multi_region_dr.py` carries the numbers.

    Region          1180 wide: an 80 px band for the internet gateway centred
                    on the VPC border (the Region border 47 px past its
                    label, room for its badge), a 160 px band inside the VPC
                    for the ALB (glyph 60 px in, the AZ box 52 px after it),
                    680 px of AZ boxes and corridor (260 + 160 + 260), a
                    30 px band to the VPC border where nothing runs, a 230 px
                    S3 column (its 144 px label 40 px from each border)
    gap             260 px between the Region boxes: the longer replication
                    label (212 px at 13 px) plus 24 px each side; both labels
                    sit at label_along=0, which by symmetry is the gap centre
    global service  Route 53 in a band above both Regions, centred on the gap,
                    label below it; users above the Cloud with
                    `label_above=True` so they drop into its top face. The
                    fan-out leaves its left and right faces along one y, drops
                    down a lane 40 px outside each Region (and 40 px inside the
                    Cloud) and enters the internet gateway's outer face; the
                    standby leg is dashed with its label on the horizontal run.
                    Region top = Route 53 glyph top + 120
    replication     one edge per row and nothing else on that row: Aurora on
                    the data tier icon row (y=1074), S3 on the application
                    tier icon row (y=794)
    AZ boxes        VPC top + 70, 10 more than "The grid": in the reflected VPC the AZ box
                    starts 30 px in from the border, where the VPC label's
                    second line reaches 42 px down
    ECS -> S3       one straight edge along the application row, from the
                    ECS icon's gap-side face into the S3 face that looks at
                    the VPC, crossing the tier, AZ and VPC borders at right
                    angles; the band between the AZ box and the VPC border is
                    30 px because nothing runs in it
    ECS -> Aurora   the drop down the corridor centre from the ECS icon's
                    bottom face (its label is above) to a fork at y=1020,
                    30 px above the instances' tops and under the data tier's
                    label (which ends at 972), one leg to each instance's
                    top-face centre ("The application -> database path");
                    the badges take the outer top corners. Both Regions draw
                    the same fork; every box and glyph is an exact
                    reflection
    canvas          3660 x 1330 with an 820 px panel (22 %); 8 steps at
                    `spacing=(height - 36 - 220) // 8`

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
over VPC endpoints"). The compute icon's (the ECS service's) gap-side face
sends one straight edge along the application row to it or to its box, and
ONE dashed edge joins the two tables with `arrows="both"`. The example's
Aurora rows are simply left out.

## Several accounts

An account boundary is `group(.., C.ACCOUNT, gricon="group_account")`,
labelled by role (Tooling account, Production account), never by ID. Nest
Cloud > account > Region > VPC and draw the Region in every account even when
it is the same Region everywhere: it is the box a VPC lives in. Nesting steps:
Cloud→account, account→Region and Region→VPC are 30 px at the sides and the
bottom and 50 px on top (the one-line label band), except where the band
holds something: the Region's left border stands 40 px past the internet
gateway's label (VPC border − 75) and its right border 40 px past the pull
lane (VPC border + 60). `examples/multi_account_cicd.py` carries the numbers
(canvas 3100 × 1386).

- Put the shared-services account in a band across the top, as wide as the
  workload accounts under it, and spread its chain at ONE pitch across the
  band: the first label 40 px inside the Region's left border, the last
  40 px inside its right, so the band holds no empty stretch. The price is
  one long arrow per hop (612 px pitch in the example) — accept it rather
  than adding an icon to fill the band. `label_above=True` along the whole
  row keeps the bottom faces free for the drops; the two-line labels start
  50 px under the Region top. Give its Region 70 px under the glyphs: a `sw`
  badge reaches 40 px below the glyph and the border sits 30 px under the
  badge.
- Workload accounts go side by side with identical grids, so the second is
  the first plus one x offset (1075 px in the example, a 30 px gap). Inside
  each, **the IAM role stands in the ACCOUNT's band above the Region box, never
  inside the Region**: IAM is a global service, a role belongs to the account,
  and `lint.py` reports `global-in-region` (W) for a role in a Region box. The
  band is the account top + 60 to the role glyph (an `icon("role")`,
  `label_pos="right"` because its top and bottom faces are both used) and 30 px
  under the glyph to the Region top; the VPC top is 50 px under the Region top
  (a one-line label band). The role holds the account-side end of every
  cross-account edge: the AssumeRole drop comes in through the account's top
  border, the deploy drop leaves the role's bottom face and crosses the Region
  and VPC borders at right angles into the ECS top face. `sts:AssumeRole`
  sits beside the AssumeRole drop in the band (account top + 30), the
  image-pull label at Region top + 30.
- Cross-account edges are dashed **buses**: the branches share their *first*
  segment. A dashed fan-in (shared last segment) puts two dash phases on one
  run and renders as a smear. So draw ECR → ECS in the data direction, not
  four pulls fanning into ECR. The source glyph sits where the pitch puts
  it, not above a lane: the bus drops from its bottom face into the gap
  under the band and branches there, left and right to the two lanes (the
  shared segment is the drop). The gap is 110 px: the pull run at account
  bottom + 40, the AssumeRole run at + 70, the workload accounts 40 px under
  it; the labels sit inside the workload Regions at Region top + 30, beside
  each lane, not in the gap. The ECS top face takes the deploy run, which
  drops down the corridor with the AssumeRole bus, so run each pull down the
  band between the VPC and the Region borders (60 px: the lane 20 px outside
  the VPC border, 40 px inside the Region's) and turn in on the right face.
- Give the role a solid edge onward (「デプロイ」 to the ECS services) so it is
  not a dead end; the same 「デプロイ」 bus enters the ECS top faces from a run
  18 px above the glyphs, the tightest spot on the page.
- What bit: a 78 px label right of a lane 40 px from the Region border
  crosses the border — put lane labels on the inner side. A one-line AZ
  label needs a 290 px box; use two lines, 70 px above the tier ("The grid").
  The AZ width is then set by the tier's own label: "Private subnet" starts
  52 px into the tier, so with the tier 60 px inside the box the zone half
  needs 190 px and the box 250 (the two-line AZ label alone would fit 190) —
  lint reports `label-crosses-border` on the subnet otherwise. The left VPC
  band is 140 px: the internet gateway on the border, the ALB 64 px to its
  right, and the ALB's `ne` badge ending 12 px before the AZ box.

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
    Namespaces on EKS   `examples/eks_managed_nodes.py` unchanged in its
                        geometry: ONE "Amazon EKS cluster" frame, one node
                        per zone, ONE Pod icon in each node. Only the Pods'
                        sub-labels change: the first node's Pod carries one
                        tenant's Namespace, the second node's another's
                        (「テナント A」 / 「テナント B」, or the names the
                        request gives - SHORT: the sub-label must fit the
                        190 px node, and 「テナント A の Namespace」 touches its
                        border) - two different labels, which is also what
                        keeps lint's `frame-twin-icons` quiet. A step says the
                        Pods of every tenant are spread over both nodes and
                        that the Namespace is what separates them. A second
                        service in the endpoint box (S3 beside ECR) grows that
                        box by one icon pitch, as in any diagram.
                        No cluster frame, node group or VPC per tenant, and no
                        second Pod icon in a node (a 190 px node holds one)
    account per tenant  "Several accounts": the shared services account on
                        top, the tenant accounts side by side with the same
                        grid, cross-account relations dashed

The identity provider (Cognito) sits outside the VPC with the entry and is
tied to it by one dashed edge labelled with what it does.

## Services outside the VPC

Global services — Route 53, CloudFront, WAF, ACM, and IAM with its roles —
sit inside AWS Cloud (an IAM role: inside its account box) but OUTSIDE every
Region box, on the ingress row, where the example puts Route 53. A global
service never sits inside a Region box: `lint.py` reports `global-in-region`
(W) for an IAM, role, Route 53, CloudFront or Global Accelerator icon inside
one (WAF is left out - a web ACL can be regional).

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
when the request is about it: its band and numbers are in "EKS cluster frame",
not here.)

    band icon row   Region top + 130
    bridge lane     60 px above the band icons: an edge that has to hop over a
                    neighbour leaves the top face, runs along the lane and
                    drops into the target's left face
    run lane        110 px below the band icons (20 px under a two-line
                    label), for edges heading to the box right of the VPC (a
                    pipeline's push into ECR)
    VPC top         band icons + 130

Place a band element that connects into the VPC directly above the lane it
drops through - the corridor, for an icon on it - with `label_above=True`, so
the edge is one straight line down that lane.

When the target is the ECS service on the corridor with the load balancer
above it, the corridor is not free (a drop would run through the ALB) and the
ECS icon's own faces are taken ("When a node's faces are full", step 5). The
deploy edge then runs down the band between the VPC border and the AZ box
(60 px: lane x = VPC left + 30) and turns in along the ECS row to the LEFT face
centre of the service's `multi_az()` box: put the pipeline icon at that x, so
the edge is one drop and one turn,

    d.edge("e-deploy", "ic-pipe", "mz-ecs", (0.5, 1), (0, 0.5),
           points=[(lane_x, y_box_centre)])

with `y_box_centre` the box's top + half its height. This is one of the few
lanes outside the tier rows that stays: the pipeline is outside the VPC, so the
edge has to come in from the side. The database path leaves the box's BOTTOM
face ("The application -> database path"), so nothing else runs along the ECS
row to its left. Actors outside AWS (a developer, GitHub) stay left of AWS Cloud.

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

An Auto Scaling group is one `frame(.., C.ASG, gricon="group_auto_scaling_group")`
inside the application tier, crossing both AZ borders, holding ONE instance
glyph on the corridor. This is the one frame that is right around a single
icon, and the reason is in its label: an Auto Scaling group is a resource of
its own, not a second name for the instance — which is why `lint.py` exempts a
`group_*` corner glyph from `frame-restates-icon`, and why the frame does the
job a `multi_az()` box would do elsewhere. Do not draw both. The frame and the
step panel say it keeps instances in every zone. `examples/hybrid_dx_vpn_tgw.py`
carries the numbers (an 840 px tier row, a 280 px corridor):

    frame           1260..1980 x 1640..1820 in a tier row of 1210..2050 x
                    1570..1850: 70 px under the tier's top (clear of its
                    two-line label) and 30 px above its bottom, 50 - 70 px
                    inside its sides, so it crosses both AZ borders
    frame label     "Auto Scaling group" starts 52 px in, beside the group
                    icon, and ends (~1459) inside the left AZ box (..1490) -
                    "The grid" -> frame label
    instance        one `instance2` glyph centred on the corridor, 60 px under
                    the frame's top; its two-line label ends ~30 px above the
                    frame's bottom
    badge           `badge_near(frame, "ne", dx=-12)` — the top-left holds the
                    label

A frame that grows the tier moves everything under the tier: apply "Adding a
node to a tier" the same way.

## EKS cluster frame

A workload on Amazon EKS is drawn the way the AWS-published reference diagrams
draw it on a VPC / AZ / subnet grid: ONE frame labelled "Amazon EKS cluster",
with the EKS glyph in its corner, INSIDE the VPC across the private application
tier, holding the nodes and their Pods - and no control plane. (In the diagrams
AWS publishes - the "OpenText InfoArchive on Amazon EKS" and "Expose microservices
using Amazon EKS" reference architectures, the Prescriptive Guidance PrivateLink
pattern, the EKS Best Practices Guide - workload diagrams put the cluster frame in
the VPC; the control plane appears outside it only where the link to it is the
subject, looked at on 2026-12-17.)
`examples/eks_managed_nodes.py` carries the numbers (the multi-AZ grid of
`examples/multi_az_alb_ecs_aurora.py` with 350 px AZ boxes, an application tier
of 800..1190):

    cluster frame   ONE `frame(.., "Amazon EKS cluster", .., C.COMPUTE, gricon="eks")`,
                    580..1280 x 870..1150 in the application tier (70 px under its top,
                    40 above its bottom), crossing both AZ borders. One-line label,
                    which ends (~800) before the AZ-a border (840). It is where an Auto
                    Scaling group frame would stand, and it REPLACES it
    node            one `group(.., C.COMPUTE, gricon="group_ec2_instance_contents")` per
                    zone half, solid, 190 x 190 (a node is a box that holds Pods, and a
                    box belongs to the one zone its instance is in), label
                    "Managed node<div>(Amazon EC2)</div>" - the managed node group is
                    said here and in the step text, not drawn as a frame - 45 px inside
                    the cluster frame, 25 px clear of the AZ border, 210 px from the
                    corridor centre either side
    pod             one `icon("container_1", "Pod<div><i>レプリカ 1</i></div>")` in each
                    node, 66 px under the node's top (there is no Pod icon; the two labels
                    differ so lint's `frame-twin-icons` stays quiet). No `ecs` icon
    wider AZ boxes  350 px (300 in the base example): a node needs 25 px to the AZ
                    border, the frame 45 px outside the node, the tier 30 px outside that
    edges           the ALB's drop ends on the frame's top-face centre; the path to
                    Aurora leaves its bottom-face centre and forks 30 px above the
                    instances exactly as "The application -> database path"; the one
                    dashed arrow to the endpoint box (ECR) leaves its right-face centre.
                    Every arrowhead on a face centre
    no band         the VPC stays where the base example has it: nothing is drawn
                    between the Region's top and the VPC's, and the VPC's right border
                    is 30 px past the AZ-c box

The steps say that the managed node group keeps nodes in both zones, that Pods
are scheduled on the nodes, and - in ONE sentence - that the EKS control plane is
run by AWS outside this VPC and is therefore not drawn. Every badge has its step.

Mistakes to avoid:

- An `eks` **service icon** or a control plane drawn when the request does not ask
  for one. The control plane lives in an AWS-managed VPC; the reader does not need
  it to read the workload, and the published diagrams leave it out.
- A separate Auto Scaling group frame (`group_auto_scaling_group`) around the nodes,
  inside or beside the cluster frame: the cluster frame is the one box, and the node
  group is said in the node label and the text.
- Workload edges anywhere but the cluster frame: the load balancer, the database,
  the endpoint box and the other stores leave and enter the **cluster frame**, never
  a Pod or a node.
- Keep 40 px between nested borders and 20 px between a frame label and the next
  box. An edge that ends on a frame enters a face whose centre is clear of the frame's
  own label and of every icon on the way there; badge the frame at `ne`.

**When the request is about the control plane** - API endpoint access (public or
private), a private cluster, control-plane networking - or names it, add it to the
picture above and change nothing else:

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

The cluster frame still carries every workload edge. The `eks` glyph is the corner
glyph of the cluster frame and, in this variant only, the one service icon outside
the VPC; an `eks` service icon never goes inside the VPC.

## Adding a node to a tier

First decide what the new resource is ("One icon per logical resource"): ONE
icon on the corridor, in its own `multi_az()` box, when it spans the zones; an
icon in each zone half, mirrored about the corridor, when it is one per zone
or a pair of members. Then give it a row of its own in the tier — a node on
the corridor and a pair in the zone halves can share a column, as the load
balancer and the NAT gateways do ("Load balancers"), because they sit on
different rows.

A second icon row needs a taller tier: the upper block is 88 px (glyph and a
two-line label) and the gap between its label and the next glyph at least
40 px, so the rows are 130 px apart or more.

    icon rows    140 apart in `examples/hybrid_dx_vpn_tgw.py` (the two Resolver
                 endpoints, tier top + 80 and + 220); 130 where nothing runs
                 between them, as the public tier's load balancer and NAT
                 gateways do in `examples/multi_az_alb_ecs_aurora.py` (+ 100
                 and + 230); 150 where a lane does
    tier row     taller by the same pitch. Both zone halves are in that one
                 row, so they stay equal by construction; a per-zone icon is
                 mirrored in the other half

When the lower node's edge comes from the upper node's right face, offset the
lower node to the right so the edge reaches its top face with one bend: the
turn, and so the lower glyph's centre, clears the upper label's right end by
10 px, and the half or the corridor still holds the lower label — turn x plus
half its width plus 20 px.

Growing a tier moves everything under it by the same amount: the tier rows
below it, the bottoms of the AZ boxes, the VPC, the Region and the Cloud, the
canvas height and the step spacing (`(height - 36 - 220) // N`). Re-derive
every waypoint, badge and edge label below the change, and the box of
services reached over VPC endpoints, which stays centred on its caller's row.

## When a node's faces are full

A node has four faces, one of them under its label. When a new edge finds
none free, take the first of these that works:

1. **A tail on a face that already carries tails.** Exits on one face fan
   out ~12 px apart - at most three per face, the one that turns down
   earliest lowest, so no vertical crosses another run's horizontal. The ECS
   service's right face in a diagram with a second caller of the endpoint box
   does this: the arrow to the group at the centre, the second tail ~12 px
   beside it. Only tails fan; every arrowhead still lands on a face centre.
2. **A tail beside an arrowhead.** A face whose centre takes an incoming
   arrowhead can still send a tail out ~12 px or more from that centre. On a
   round glyph keep it within 0.25 .. 0.75.
3. **Move the other end.** Put the new node where its run reaches a face that
   is still free - a pair in the zone halves level with a free side face, an
   icon on the corridor under a free bottom face.
4. **Move a label**, only now and only for one of the reasons in "Where the
   label goes": `label_pos="right"` frees the bottom face for a straight drop
   (a corridor icon whose right face is free - the load balancer), and
   `label_above=True` frees it when the right face is taken too.

5. **The redundancy box's face.** An icon in a `multi_az()` box whose four
   faces are all taken - the standard ECS service has the load balancer on
   top, the endpoint arrow on the right, its label below and (for a pipeline's
   deploy edge) the left - is reached on, or leaves from, the BOX's face centre:
   the box is that service across the zones, and an edge to or from it is an
   edge of the service (`check_case.py` resolves the box to its one icon). The
   database path leaves the box's bottom-face centre this way. Never an off-centre
   arrowhead (`arrowhead-off-centre` is a W). The box's label sits in its
   top-left corner, which leaves its left and right face centres free of it;
   take the side whose face centre no other edge crosses within 12 px (the
   endpoint arrow leaves the right side, so a deploy edge takes the LEFT).

Two arrowheads on one face centre are right only as a fan-in that shares the
last segment (review-checklist item 5); anything else takes another face.
Never route an edge through the face its label sits on: lint reports
`edge-through-label-face`.

## Frames: a resource that holds several icons

A `frame()` is a dashed box in the service's colour with the service's own
glyph in the corner and its name top-left in English. It is for a **real AWS
resource that contains several different icons** and spans the zones: an Aurora
DB cluster around its writer and its reader, an EKS cluster around its nodes
and Pods ("EKS cluster frame"). An Auto Scaling group is the exception: a resource
of its own, so its frame is right even around a single icon.

It is NOT for a single icon. A dashed box labelled "Amazon ECS service" around
one ECS icon is two names for one thing, and three of them nested - cluster,
service, task - is three boxes for one deployment. What a lone icon needs is
the grey `multi_az()` box: it says the icon runs in every zone without
renaming it. `lint.py` reports `frame-restates-icon` for a frame whose group
icon is a service glyph and that holds exactly one icon. (A group icon -
`group_auto_scaling_group` - is exempt: an Auto Scaling group is a resource in
its own right, not a second name for the instance.)

`examples/multi_az_alb_ecs_aurora.py` carries the numbers below for its one
frame, the Aurora DB cluster.

Two rules the corner glyph imposes:

- A frame draws its group icon in the first 40 px of its top-left corner, so
  **no lane may run within 40 px of a frame's left border**. A subnet tier
  has the same corner glyph plus its label. That is why the edges into the
  frame's members do not come in along the sides at all: they drop in from the
  corridor and fork above the instances ("The application -> database path"),
  clear of both corners, and the data tier hugs the frame at 30 px.
- The label starts 52 px in, beside that glyph, and has to END before the left
  AZ box's inner border ("The grid" -> frame label).

    frame width     600 over a 660 px tier row (580..1180), centred on the
                    corridor: 20 px outside each member's label, so its own
                    label, which starts 52 px in, ends ~30 px before the left
                    AZ box's inner border
    frame rows      60 px under the tier row's top, 30 px under the members'
                    labels and 30 px above the row's bottom (1235..1435, 200
                    tall)
    icon rows       a zone half's row is tier top + 140, far enough under the
                    tier label that a `ne` badge clears both it and the frame
                    label
    frame labels    "Aurora DB cluster", "Auto Scaling group" - "Amazon Aurora
                    DB cluster" needs 250 px and wraps
    draw order      subnets, then the AZ boxes, then the frames and the
                    redundancy boxes, then the icons
    badges          `ne` on the icons inside a frame (`nw` is where the edge
                    from the corridor turns in); a frame itself at `n`, above
                    the middle of its top border in the band under the tier's
                    label (`dy=6` in the example), since its top-left holds the
                    label and its corners hold the lanes. A frame whose corner
                    no lane passes takes `ne` instead (the Auto Scaling group);
                    never `nw`, and never on the border line ("Step badges")

Edges cross frame borders freely - the ECS -> Aurora drop crosses the tier and
frame borders - what they must not cross is a label.

**The labels a frame can cut.** With the zones as columns, the AZ labels sit
centred on the AZ boxes' top borders, above every tier and every frame, so no
frame border reaches them ("Subnet tiers" -> "The AZ labels"). What a frame's
border CAN cut is a label inside the tier: the frame's own label, which has to
end before the left AZ box's inner border ("The grid" -> frame label), and the
tier's label in its top-left corner, which is why a frame starts 60 - 70 px
under the tier's top. `lint.py` estimates every label at its real position
and reports `label-crosses-border` when a border runs through it - but the
estimate is +-10 px, so look at the render.

## Line jumps

Every edge carries `jumpStyle=arc;jumpSize=10`, so crossings arc over each
other instead of forming ambiguous plus signs; a couple of clean arcs read
better than a long detour. The PDFs have no arcs: `Diagram(jumps=False)`.

## Step badges

Place badges with `badge_near(cid, n, ref, corner)` so they follow the icon
when the grid moves: at a corner (`nw`, `ne`, `sw`, `se`) the 36 px badge spans
4 to 40 px beyond the glyph, at a face (`n`, `s`, `w`, `e`) 18 to 54 px. Use
the same number in both AZs for an identical step: the symmetry is the point.

- Keep 10 px clear of every line; `lint.py` measures it. Check each segment of
  a routed edge separately: a badge that clears the vertical run can sit
  exactly on the bend or on the horizontal run.
- Pick a corner or face that no edge uses: `badge_near(.., "e")` on a node
  whose right face carries an exit puts the badge on that edge.
- A label above a glyph fills the space a corner badge would use: badge
  `label_above` nodes at `w` or `sw`.
- Stage boxes and AZs centre their label on the top border; other boundaries
  put it top-left beside the group icon. A badge straddling a border there
  turns "Order intake" into "Order intak8". Badge a frame at `n` or `ne`,
  never at `nw` ("Frames: a resource that holds several icons" -> badges).
- Keep a badge off a border LINE too: it is drawn last, so it paints over the
  stroke and leaves a 36 px gap in the box. A node sitting just inside a
  boundary needs its badge pushed clear of it — `badge_near(.., "nw", dx=-30)`
  on an internet gateway 20 px inside the VPC border, not the `dx=0` that
  suits one centred on it (and the Region border then stands 10 px past that
  badge, which reaches further left than the label).
- Inside a stage box a `nw` / `ne` badge reaches 40 px above the glyph, so an
  icon row less than 80 px below the box top puts the badge on the centred
  label: keep the row at box top + 80 or more, or badge at `sw` / `se`.
- A `multi_az()` box draws its label just INSIDE the border, not on it, so the
  same trap catches a redundancy box: a `ne` badge on an icon 70 px under the
  box top lands on マルチ AZ 冗長化. `lint.py` measures the label box, not the
  look of it, so this is one to catch in a crop - push the badge down with
  `dy`, or badge the corner on the side the box's label is not on.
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
- Two horizontal edges sharing a corridor overlap exactly; give them different y.
  lint reports `edge-overlap` for two unrelated edges on one line and
  `edge-parallel-close` for two under 8 px apart (W) or under 20 px apart over
  a long run (I: fine for the fan out of one face, a reason to look otherwise).
- An icon ON a border (an internet gateway on the VPC border) is drawn after
  the box: the builder then puts the page colour behind its label, and behind
  a round line-art glyph, so the border stops at the icon instead of running
  through the name. That works on an unfilled boundary only; do not put an
  icon on the border of a tinted subnet.
- An edge entering a stage box or an AZ through the top border crosses the
  centred label unless it enters well off-centre (a top-left label bites near
  the left end). Shifting x is not always enough: if the edge turns inside the
  box, turn below the label band — box top + 45 or lower for a one-line label.
- Cells paint in call order: when a dashed edge shares a segment with a solid
  one (a log branch on a request bus), emit the dashed edge first, or the
  shared segment renders dashed.
- Two off-centre exits on opposite faces at similar heights read as one line
  passing behind the icon. Keep them well apart vertically, or turn one within
  20 px of the glyph so the eye sees a corner. The same goes for an exit on
  the face OPPOSITE a centred arrow: an edge on the ECS service's LEFT face
  (a deploy edge into the box) sits at 0.2, not at the centre, if the arrow to
  the endpoint group leaves the right face at the centre.

## Non-VPC diagrams

A serverless or event-driven design has no VPC, subnets or AZs, so the grid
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
