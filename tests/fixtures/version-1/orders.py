"""Worked example: ALB -> ECS on Fargate -> Aurora across two Availability Zones,
with S3, ECR and Bedrock reached over VPC endpoints.

Copy this file, change the coordinates and the services. The grid, the
edge / face assignment and the dashed boxes are the parts worth reusing.

Availability Zones are COLUMNS and tiers are ROWS: the public tier on top, the
private application tier under it, the private data tier at the bottom, one
`subnet()` box per tier for the whole VPC running from inside the left zone,
through the corridor, into the right one. Subnets are not split per zone and
never carry a CIDR: what the reader needs from a box is which tier it is, and
"10.0.10.0/24" does not say that. The two dashed AZ boxes are drawn over the
tiers, so their borders are the lines that say which half of a tier sits in
which zone - and their labels sit above every tier, where nothing crosses them.

Stacking the tiers leaves the whole right-hand side free, which is where the
services the application reaches over VPC endpoints go: a column of ordinary
service icons inside ONE `stage()` box labelled 「VPC エンドポイント経由」, reached
by ONE arrow from the ECS service to the box's border.

The corridor between the two AZ boxes is the column that belongs to BOTH
zones, and it is where every multi-AZ resource is drawn: one Application Load
Balancer icon, one Amazon ECS icon, each an ordinary service square centred in
its tier inside a `multi_az()` box - the grey dashed "マルチ AZ 冗長化" frame
that says this one icon runs in both zones. One icon, not a look-alike pair,
and no second box repeating the icon's own name. Only things that are
genuinely different per zone stay per zone, in that zone's half of the tier:
the two NAT gateways, and the Aurora writer and reader, which are the two
members of one real resource and therefore keep a `frame()`. The request path
is then one straight vertical line down the corridor, because the load
balancer's label stands to the RIGHT of its glyph and leaves the bottom face
free.

The page hugs the drawing and every box hugs what it holds
(reference/layout.md -> "Margins"): the grid below was built from the inside
out - icon rows and lanes first, then each tier around them, the AZ boxes
around the tiers, then the VPC, Region and Cloud, then the canvas.

    python scripts/build.py examples/multi_az_alb_ecs_aurora.py -o /tmp/multi_az_alb_ecs_aurora.drawio.png

Layout grid (canvas 2330 x 1575, panel from x=1690)
---------------------------------------------------
    columns                                   rows
    150  AWS Cloud ..  1670                   160  title rule
    356  Region    ..  1640                   190  AWS Cloud ..  1545
    430  internet gateway, centred on the     240  Region    ..  1515
         VPC left border                      290  VPC       ..  1485
    430  VPC       ..  1300                   350  AZ boxes  ..  1455 (labels 354..392,
    490  AZ-a      ..  790                         above every tier: nothing crosses them)
    790  corridor  ..  970  (180 px)          420  public tier row ..   760
    970  AZ-c      ..  1270                   800  application row ..  1095
    550  tier rows ..  1210                   1135 data row       ..  1425
    680 / 1080  the zone columns: the NAT     520  the load balancer row, 650 the NAT row
         gateways and the Aurora instances    930  the ECS row;  1275  the Aurora row
         (glyph x 656 / 1056)
    880  corridor centre: every multi-AZ icon
    1360 the services reached over the VPC endpoints: ONE stage() box
         1360..1600 x 756..1152, centred on the ECS row (y=954), the S3, ECR and
         Bedrock icons stacked inside it at box top + 80 / 184 / 288 (glyph
         x 1456)
    boxes   multi_az() ALB 710..1050 x 450..620 and ECS 690..1070 x 860..1065,
            both crossing the two AZ borders (790 and 970) with 80 px or more
            to spare, so the one icon inside reads as redundant. The ALB box
            carries its label centred on the TOP border, inside the 180 px
            corridor ("マルチ AZ 冗長化" is 127 px). The ECS box cannot: the
            spine comes in through the middle of its top border and the drop
            to the database leaves through the middle of its bottom one, so
            its label is two lines at the top-left, in the 100 px between the
            box's left border and the AZ-a border (multi_az(label_dx=-140)).
            The ALB box is as tall as its step badge needs: the glyph, then the
            `sw` badge (40 px under the glyph) and 10 px to the border
    frame   Aurora 580..1180 x 1195..1395 - a real resource holding two
            DIFFERENT icons, the writer and the reader. It hugs their labels
            (160 px wide, 20 px inside each side border; 30 px above the bottom
            one) and the data tier hugs the frame (30 px at the sides and the
            bottom, 60 px under the tier's label on top). Its label sits
            top-left, so it has to END before the left AZ box's inner border
            (790): the instances stand 200 px from the corridor centre for that
    group   stage() 1360..1600 x 756..1152, 60 px right of the VPC border:
            240 wide because its own label (180 px) needs 30 px each side -
            wider than any icon label in it (ECR's, 128 px). Its left-border
            centre (1360, 954) is where the ONE arrow ends; the icon rows are
            at box top + 80 / 184 / 288 (the first 80 px down so the `nw`
            badge sits outside the corner) and the box ends 40 px under Bedrock's label
    db path x=880: ECS -> the Aurora writer and reader is ONE drop from the
            bottom-face centre of the ECS redundancy box, straight down the
            corridor into the data tier, forking 30 px above the instance
            icons into the top-face centre of each. No lane beside the tier
            rows: the 60 px band between the tiers (550..1210) and the AZ
            borders (490 / 1270) stays empty (lint: `tier-detour`)
    spine   x=880: the ingress runs straight in from the internet gateway and
            the drop to the ECS service runs straight down the same column,
            because each of them is a single icon on the column that belongs to
            both zones. The drop leaves the load balancer's bottom face centre
            and enters the ECS service's top face centre: no waypoint
    ecs     the ECS service's four faces: the load balancer's arrow comes in at
            the TOP centre, the ONE arrow to the endpoint group leaves the
            RIGHT centre, and the label is underneath. The left face is
            free, and the database edges do not start at the icon at all:
            they leave the bottom-face centre of its redundancy box
    margins canvas height = AWS Cloud bottom + 30, panel_x = AWS Cloud right
            + 20. Cloud 30 under the rule, 50 above the Region, 30 below it;
            Region 50 above the VPC, 30 below; VPC 60 above the AZ boxes, 30
            below; AZ boxes 70 above the tiers, 30 below; 40 between tier rows.
            Sideways: Cloud left = Route 53's badge and label - 40, Region left
            = the internet gateway's label - 40 (its badge - 10), VPC right =
            the AZ-c border + 30, group box = VPC right + 60, Region right =
            the group box + 40, Cloud right = Region + 30
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

# Sized to the drawing, last: the AWS Cloud box ends at 1670 x 1545, so the
# panel starts at 1690 and the page ends at 1575 (reference/layout.md ->
# "Margins"). The panel is 640 px, 27 % of the page.
W, H = 2330, 1575
d = Diagram(width=W, height=H, panel_x=1690, panel_w=640, plain=True)

# The subtitle box is `panel_x - 300` px wide (1390 here) and holds two lines;
# the two sentences flow into them without a forced break, which on this rule
# would make a third line.
d.title(
    "Amazon ECS によるマルチ AZ コンテナ基盤",
    # One sentence per line: the subtitle box is panel_x - 300 px wide, so the
    # repeated "Amazon" and the load balancer's full name go (they are on the
    # icons and in the step panel) rather than letting a sentence wrap mid-word.
    "インターネット向けの ALB、Fargate 上の ECS サービス、Aurora クラスターを 2 つのアベイラビリティゾーンに分散配置する。<br>"
    "S3、ECR、Bedrock への通信は、インターネットを経由せず VPC エンドポイントを通る。",
)

# ---------------------------------------------------------------- boundaries
# Route 53 is a global service, so the Region box starts to its right; the AWS
# Cloud box holds both. Global edge services (CloudFront, WAF) go in the same
# gap when a diagram has them. Each box hugs what it holds: the Cloud's left
# border is 40 px from Route 53's badge and label, the Region's 40 px from the
# internet gateway's label (10 px from its badge), and on the right the Region
# stands 40 px past the endpoint group's box, the Cloud 30 px past the Region.
# Top and bottom: 30 px under the title rule, 50 px of one-line label band above
# the next box, 30 px under it.
d.group("aws-cloud", "AWS Cloud", 150, 190, 1520, 1355, C.LINE, gricon="group_aws_cloud")
d.group("region", "ap-northeast-1", 356, 240, 1284, 1275, C.REGION, gricon="group_region", dashed=1, dash="3 1")
# 60 px above the AZ boxes (a two-line label band) and 30 below; the right
# border 30 px past the AZ-c box: nothing runs between them.
d.group("vpc", "VPC<div>10.0.0.0/16</div>", 430, 290, 870, 1195, C.VPC, gricon="group_vpc2")

X_ROW, W_ROW = 550, 660                     # tier rows: left edge and width
Y_PUB, H_PUB = 420, 340                     # the three tier rows, stacked, 40 px apart
Y_APP, H_APP = 800, 295
Y_DB, H_DB = 1135, 290
# One box per tier for the whole VPC - not one per Availability Zone - and the
# tiers are ROWS, stacked, so the AZ boxes are columns and the free half of the
# page is on the right. Each box crosses the corridor, and the AZ borders drawn
# over it say which half is in which zone. subnet() picks the stroke, the fill
# and the label from the tier and refuses a label with a CIDR in it: the VPC
# box carries the addressing (reference/layout.md -> "Subnet tiers").
#
# Heights, from the inside out: the public tier holds the redundancy box
# (30 px under the tier top) and, beside it, the NAT row 30 px under the box's
# bottom, ending 40 px under the NAT labels. The application tier holds the ECS
# redundancy box 60 px under its top (clear of the two-line tier label) and
# ends 30 px under that box. The data tier holds the Aurora frame 60 px under
# its top and 30 px above its bottom.
for cid, y, h, tier in [("pub", Y_PUB, H_PUB, "public"),
                        ("app", Y_APP, H_APP, "app"),
                        ("db", Y_DB, H_DB, "data")]:
    d.subnet("sn-" + cid, X_ROW, y, W_ROW, h, tier)

# The AZ boxes come AFTER the tiers so their dashed borders stay whole across
# the fills. As columns they carry their labels above every tier row, so the
# official centred label needs no nudging. 70 px above the tiers (the two-line
# label), 30 px below them, 60 px outside them at the sides - a band no edge
# between two tiers runs in (the database path drops down the corridor).
d.az("az-a", "Availability Zone<div>ap-northeast-1a</div>", 490, 350, 300, 1105)
d.az("az-c", "Availability Zone<div>ap-northeast-1c</div>", 970, 350, 300, 1105)

# Two kinds of dashed box, and they say different things:
#
#   multi_az()  grey, no group icon: the ONE icon inside it runs in every
#               Availability Zone the box crosses. It adds redundancy to the
#               picture without renaming the icon.
#   frame()     the service's colour and glyph: a real AWS resource that
#               CONTAINS several different icons - here the Aurora DB cluster
#               around its writer and its reader.
#
# A frame around a single icon would only repeat that icon's name (lint:
# `frame-restates-icon`), which is why the load balancer and the ECS service
# get a multi_az() box and no frame at all.
#
# The multi_az() label is centred, so it has to fit inside the corridor
# (790..970) or the dashed AZ line cuts through it - and it has to sit on a
# border no edge crosses. The ALB box's top border is free; the ECS box's top
# and bottom centres are both crossed, so its label goes to the top-left.
d.multi_az("mz-alb", 710, 450, 340, 170)
# Both the ALB's drop and the drop to the database cross the ECS box's centre
# line (top and bottom borders), so its label cannot sit there: two lines, in the
# 100 px left of the AZ-a border (690..790), 13 px clear of each.
d.multi_az("mz-ecs", 690, 860, 380, 205, label="マルチ AZ<div>冗長化</div>", label_dx=-140)
# The frame hugs the two instance labels: 20 px outside each of them at the
# sides, 30 px under them. Its label starts 52 px in, beside the group icon,
# and has to end before the left AZ box's inner border at 790 - that is what
# fixes the instances 200 px from the corridor centre.
d.frame("db-cluster", "Aurora DB cluster", 580, 1195, 600, 200, C.DATABASE, gricon="aurora")

# --------------------------------------------------------------------- icons
# Service icons (filled square) everywhere, the load balancer and the ECS
# service included: the product icon is what the reader knows. Line art only
# for the VPC resources the official package ships no service icon for - the
# internet and NAT gateways here (reference/icons.md).
CX_SPINE = 880                  # corridor centre: the multi-AZ icons
CX_A, CX_C = 680, 1080          # the zone columns: the NAT gateways and the
                                # Aurora instances share them; the Aurora labels
                                # (160 px) then stay 20 px inside their frame
                                # (580..1180)
Y_LB, Y_NAT = 520, 650          # public tier: the load balancer row, then the NAT row
Y_ECS, Y_DBI = 930, 1275        # the application and the data rows
Y_IN = Y_LB                     # the ingress comes straight in on the load balancer row

d.icon("ic-users", "users", "利用者", 30, Y_IN, C.DARK)
d.service("ic-r53", "route_53", "Amazon Route 53", 230, Y_IN, C.NETWORK)
# Centred on the VPC border, the way the AWS PDFs draw it. A node that
# straddles a boundary can only use the two faces PARALLEL to it: an edge on
# the top or bottom face would run along the border line itself. Two is enough
# here - in from Route 53, out to the load balancer.
d.icon("ic-igw", "internet_gateway", "internet<div>gateway</div>", 406, Y_IN, C.NETWORK)

# The corridor belongs to both zones, so the single icon of each multi-AZ
# resource goes there, centred in its tier, inside its multi_az() box.
#
# The ECS service's name goes UNDER the glyph, where a service name belongs
# (reference/layout.md -> "Where the label goes"). The load balancer is the
# exception that says why: its flow drops straight down to the ECS icon, which
# is centred on the same column, and its right face is otherwise free - so
# its label stands to the RIGHT of the glyph and the bottom face is free for
# that drop, one vertical line with no waypoint.
#
# `ALB` rather than `Application Load Balancer`: the full name would not fit
# between the glyph and the AZ border. The full name and the role are in step 3.
d.service("ic-alb", "elastic_load_balancing", "ALB", CX_SPINE - 24, Y_LB, C.NETWORK,
          label_pos="right")
d.service("ic-ecs", "ecs", "Amazon ECS<div><i>サービス</i></div>", CX_SPINE - 24, Y_ECS, C.COMPUTE)

# Per zone, in that zone's half of the tier: the two NAT gateways (one per
# zone, so a zone failure cannot take the other's egress) and the Aurora writer
# and reader, which are different instances with different endpoints.
d.icon("ic-nat-a", "nat_gateway", "NAT gateway", CX_A - 24, Y_NAT, C.NETWORK)
d.icon("ic-nat-c", "nat_gateway", "NAT gateway", CX_C - 24, Y_NAT, C.NETWORK)
d.service("ic-db-a", "aurora", "Amazon Aurora<div><i>ライターインスタンス</i></div>",
          CX_A - 24, Y_DBI, C.DATABASE)
d.service("ic-db-c", "aurora", "Amazon Aurora<div><i>リーダーインスタンス</i></div>",
          CX_C - 24, Y_DBI, C.DATABASE)

# The services the application reaches over VPC endpoints, grouped: ONE
# stage() box, 60 px right of the VPC border, and ONE arrow from the ECS
# service to its border. The icons stay ordinary service squares in a column
# inside it. No endpoints glyph and no callout: the box label says what the
# callout used to. The box is centred on the ECS row (its vertical centre is
# the ECS right face centre, y=954), so the arrow is a single straight
# horizontal line. Icon rows at box top + 80 / 184 / 288: the first row 80 px
# down so a `nw` badge on the box clears the label, the box ending 40 px under
# Bedrock's label. 240 wide: its own label is 180 px and needs 30 px each side,
# which is wider than any icon label inside it.
GX, GY, GW, GH = 1360, 756, 240, 396
d.stage("grp-vpce", "VPC エンドポイント経由", GX, GY, GW, GH)
CX_G = GX + GW // 2 - 24
d.service("ic-s3", "s3", "Amazon S3<div><i>静的アセット</i></div>", CX_G, GY + 80, C.STORAGE)
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", CX_G, GY + 184, C.COMPUTE)
d.service("ic-bedrock", "bedrock", "Amazon Bedrock", CX_G, GY + 288, C.AIML)

# --------------------------------------------------------------------- edges
# One edge per face wherever a face is free, every arrowhead on a face centre.
# The NAT gateways carry no edge at all: they are placed so the reader sees one
# in each zone, and the step panel carries the egress story
# (reference/layout.md -> "NAT gateways").
CY_LB, CY_ECS, CY_DBI = Y_LB + 24, Y_ECS + 24, Y_DBI + 24
d.edge("e1", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e2", "ic-r53", "ic-igw", (1, 0.5), (0, 0.5))
# Straight in on the load balancer row: the NAT gateways sit a row lower, so
# nothing stands in the way of the ingress.
d.edge("e3", "ic-igw", "ic-alb", (1, 0.5), (0, 0.5))
# The label is on the right, so the bottom face is free: one vertical line from
# its centre to the ECS service's top centre, through both redundancy boxes.
d.edge("e4", "ic-alb", "ic-ecs", (0.5, 1), (0.5, 0))
# The application -> database path goes DOWN the corridor, never round the outside
# of the tiers: out of the bottom-face centre of the ECS service's redundancy
# box (the icon's own bottom face is under its label), straight down the
# corridor centre through the data tier's border and the Aurora frame, to a
# fork 30 px above the instances' tops, then left to the writer and right to
# the reader, each entering the top-face centre of its icon. The two edges share
# their first segment (a bus), so the drop is drawn once.
Y_FORK = Y_DBI - 30
d.edge("e5", "mz-ecs", "ic-db-a", (0.5, 1), (0.5, 0), points=[(CX_SPINE, Y_FORK), (CX_A, Y_FORK)])
d.edge("e9", "mz-ecs", "ic-db-c", (0.5, 1), (0.5, 0), points=[(CX_SPINE, Y_FORK), (CX_C, Y_FORK)])

# The ONE arrow to the endpoint group: straight out of the right face centre
# into the centre of the box's left border - no arrow per service.
d.edge("e6", "ic-ecs", "grp-vpce", (1, 0.5), (0, 0.5))
# Storage-level replication: straight across the corridor between the two
# instances, with the label lifted off the line.
d.edge("e10", "ic-db-a", "ic-db-c", (1, 0.5), (0, 0.5), dashed=1,
       label="レプリケーション", label_dy=-22)

# -------------------------------------------------------------------- badges
# badge_near() keeps a badge glued to its icon when the grid moves. The load
# balancer takes `sw`, not `ne`: its label is on the right, the ingress arrives
# on the left face and the drop leaves the bottom, so the corner under the
# glyph on the side away from the spine's line is free. The group's badge sits
# on the box's nw corner.
# The internet gateway's badge is the outermost thing in the Region's left
# band: the Region border stands 10 px left of it. The Aurora instances take
# the corner that looks away from the frame's label.
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-igw", "nw")
d.badge_near("b3", "3", "ic-alb", "sw")
d.badge_near("b4", "4", "ic-ecs", "nw")
d.badge_near("b5", "5", "ic-db-a", "nw")
d.badge_near("b6", "6", "ic-db-c", "ne")
d.badge_near("b7", "7", "db-cluster", "ne", dx=-24)  # the top-left holds the label; the corridor centre holds the drop
d.badge_near("b8a", "8", "ic-nat-a", "sw", dx=-40)
d.badge_near("b8c", "8", "ic-nat-c", "se", dx=40)
d.badge_near("b9", "9", "grp-vpce", "nw")

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はアプリケーションのホスト名を <b>Amazon Route 53</b> で解決する。ロードバランサーを指す"
    "エイリアスレコードが返る。",
    "トラフィックは <b>internet gateway</b> から VPC に入る。この経路を持つのはパブリックサブネットだけ。",
    "インターネット向けの <b>Application Load Balancer</b>（図中は ALB）が TLS を終端する。"
    "ロードバランサーは 1 つなので"
    "アイコンも 1 つ、2 つのゾーンの中間に描き、灰色の破線（マルチ AZ 冗長化）でその実体が各"
    "アベイラビリティゾーンのパブリックサブネットに置かれることを示している。",
    "ロードバランサーは正常な <b>Amazon ECS</b> のタスクへリクエストを転送する。ECS サービスは 1 つで、"
    "両ゾーンのプライベートサブネット（アプリケーション層）に <b>AWS Fargate</b> タスクを維持する。"
    "片方のゾーンを失ってもそのタスクが外れるだけで、もう片方が処理を続ける。",
    "書き込みは <b>Amazon Aurora</b> のクラスターエンドポイント宛に行う。このエンドポイントは常に現在の"
    "ライターインスタンスへ解決される。データ層のサブネットにはインターネットへの経路がない。",
    "参照系のクエリはリーダーエンドポイントへ送られ、別のアベイラビリティゾーンにあるリーダーインスタンスへ"
    "分散される。ライターとリーダーは別のインスタンスなので、ゾーンごとに描いている。",
    "ライターとリーダーは 1 つの Aurora DB クラスター（紫の破線の枠）に属する。Aurora はストレージ層で"
    "レプリケーションし、3 つのアベイラビリティゾーンにデータを 6 重に保持する。ライターに障害が起きると"
    "リーダーが自動的に昇格する。",
    "それ以外のインターネット向け通信は、自ゾーンのパブリックサブネットにある <b>NAT gateway</b> から "
    "<b>internet gateway</b> を経由して出ていく。ゾーンごとの別リソースなので 2 つ描いてあるが、"
    "戻りの経路は図では線にせず、配置だけを示している。",
    "<b>Amazon S3</b>、<b>Amazon ECR</b>、<b>Amazon Bedrock</b> への呼び出しは <b>VPC エンドポイント</b>"
    "を通る。3 つのサービスは 1 つの破線の枠にまとめ、ECS からは枠へ 1 本の矢印で示している。"
    "S3 はゲートウェイ型、ECR と Bedrock はインターフェース型。この通信は AWS ネットワーク内に"
    "留まり、<b>NAT gateway</b> には到達しない。",
], y0=36, spacing=(H - 36 - 220) // 9)

d.note("アベイラビリティゾーンを列、階層を行にして、サブネットを縦に積んでいる。層ごとに 1 つの箱が"
       "両ゾーンにまたがり、AZ の破線がその上を横切ってどちらのゾーンかを示す。破線の箱は 2 種類ある。"
       "灰色の「マルチ AZ 冗長化」は、中のアイコン 1 つが両ゾーンで動くことを表す。色付きの枠は"
       "実在の AWS リソース（Aurora DB クラスター）で、性格の違う複数のアイコンを束ねる。ゾーンごとに"
       "実体が違うもの（NAT gateway、Aurora のライターとリーダー）だけをゾーンごとに描いている。"
       "破線の矢印はリクエストトラフィックではなくレプリケーションを表す。", end + 4)
# No footer: the drawing is the last thing on the page, which ends 30 px under
# the AWS Cloud box (SKILL.md -> "Hard rules").

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
