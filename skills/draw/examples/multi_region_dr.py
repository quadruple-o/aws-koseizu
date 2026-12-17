"""Worked example: active / standby disaster recovery across two Regions.
Route 53 failover routing in front of the same ALB -> ECS on Fargate -> Aurora
stack in ap-northeast-1 (primary) and ap-northeast-3 (standby), with Aurora
Global Database and S3 cross-Region replication between them.

Copy this file for any two-Region diagram. The parts worth reusing are the
band above the Regions for the global service, the mirrored Region grid (the
standby is the primary reflected, so both replication edges cross only the
gap as straight lines) and the Route 53 fan-out down the outside of each
Region into the internet gateways.

    python scripts/build.py examples/multi_region_dr.py -o /tmp/multi_region_dr.drawio.png

Layout grid (canvas 3660 x 1330, panel from x=2840). The page hugs the drawing
(reference/layout.md -> "Margins"): every nested bottom is 30 px, the canvas
ends 30 px under the Cloud, the panel starts 20 px right of it, and every band
holds exactly what it holds plus the clearance.
-----------------------------------------------------------------------------
    rows
    160   title rule
    210   users, label above, outside the Cloud; the label starts 29 px under the rule
    300   AWS Cloud .. 1300
    360   Route 53 glyph, centred on the gap (x=1430); badge 1 20 px under the Cloud top
    384   Route 53 fan-out runs, above both Regions (the glyph's face centres)
    480   Region .. 1270 = Route 53 glyph top + 120: its two-line label ends at 448
    530   VPC .. 1240 (Region top + 50, a one-line Region label)
    600   AZ boxes .. 1210 (VPC top + 70: the VPC label reaches 42 px down, and in the
          standby the AZ box starts only 30 px in from that border; the AZ label sits
          just inside the top border, to 642)
    670   application tier row .. 890 (AZ top + 70)
    770   its icon row: internet gateway, ALB, ECS and S3 in one line, face centres at 794
    1020  the ECS -> Aurora fork inside the data tier: the drop runs down the corridor centre,
          30 px above the instances' tops, one leg to each (arrowheads on the top-face centres)
    930   data tier row .. 1180 (its labels end at 1138)
    1050  the Aurora icon row, face centres at 1074
    1210  AZ bottom;  1240 VPC;  1270 Region;  1300 AWS Cloud;  1330 canvas: 30 px each

    columns (primary Region, left)
    40    AWS Cloud .. 2820
    80    lane: Route 53 -> primary internet gateway (40 px inside the Cloud, 40 outside the Region)
    120   Region .. 1300 (1180 wide)
    200   VPC .. 1070; the internet gateway centred on that border: glyph 176 .. 224, label
          167 .. 233 (the Region border 47 px past it), badge 2 at 136 .. 172 (16 px clear)
    260   ALB glyph (centre 284); its badge 3 ends at 347, 13 px before the AZ border
    360   AZ-1c .. 620;  620 corridor .. 780 (160 wide);  780 AZ-1a .. 1040
          (zones are COLUMNS; AZ-a is the column nearest the gap in both Regions)
    420   the tier rows .. 980 (560 wide), 60 px inside each AZ box
    496   Aurora reader (AZ-1c half centre 520);  676 ECS (corridor centre 700);
          856 Aurora writer (AZ-1a half centre 880)
    1070  VPC right = AZ-1a right + 30: nothing runs in that band
    1160  S3 glyph (centre 1184): its 144 px label sits 42 px from the VPC border and
          44 px from the Region border
    1300 .. 1560  gap between the Regions: 260 = the longer replication label (212 px)
          + 24 px each side; both labels are centred on 1430
    standby Region 1560 .. 2740 = the primary reflected about x=1430 (flip() below):
          S3 1652, VPC 1790 .. 2660, AZ-3a 1820 .. 2080, corridor 2080 .. 2240,
          AZ-3c 2240 .. 2500, tiers 1880 .. 2440, Aurora 1956 / 2316, ECS 2136, ALB 2552,
          internet gateway 2636 (on the VPC border 2660)
    2780  lane: Route 53 -> standby internet gateway;  2820 AWS Cloud right;  2840 panel
    cross-Region edges: Aurora Global Database on the Aurora row (y=1074), S3 replication on
          the application row (y=794); both straight, nothing else on those rows
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, ICON, Diagram  # noqa: E402

# The canvas is sized last, to the drawing: the AWS Cloud ends at y=1300 and
# x=2820, so the page is 1330 tall and the panel starts at 2840. 820 px of panel
# is 22 % of the width (the official 21-27 %).
W, H = 3660, 1330
d = Diagram(width=W, height=H, panel_x=2840, panel_w=820, plain=True)

d.title(
    "マルチリージョン構成（アクティブ／スタンバイ DR）",
    "東京リージョン（ap-northeast-1）を稼働系、大阪リージョン（ap-northeast-3）を待機系とし、"
    "Amazon Route 53 のフェイルオーバールーティングで切り替える。<br>"
    "データは Amazon Aurora Global Database と Amazon S3 のクロスリージョンレプリケーションで待機系へ複製する。",
)

# ---------------------------------------------------------------- boundaries
CX_MID = 1430                   # gap centre: Route 53, the users and both replication labels sit on it


def flip(x, w=ICON):
    """x of a box or glyph `w` wide after reflection about the gap centre. The
    standby Region is the primary mirrored, not copied, so the data column and
    the S3 column of both Regions face the gap."""
    return 2 * CX_MID - x - w


# Route 53 is global, so it sits inside AWS Cloud but above both Region boxes,
# centred on the gap between them. The users stay outside the Cloud, above it.
# The Cloud's right border is 40 px past the standby fan-out lane, its bottom
# 30 px under the Regions.
d.group("aws-cloud", "AWS Cloud", 40, 300, 2780, 1000, C.LINE, gricon="group_aws_cloud")
# Region: 47 px past the internet gateway's label on the outer side, 44 px past
# the S3 label on the gap side, 50 px above the VPC and 30 below it.
REGION_X, REGION_W = 120, 1180
d.group("region-1", "ap-northeast-1 (primary)", REGION_X, 480, REGION_W, 790, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")
d.group("region-3", "ap-northeast-3 (standby)", flip(REGION_X, REGION_W), 480, REGION_W, 790, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")

# VPC: the internet gateway is centred on the outer border; the inner border
# is 30 px past the AZ box, because nothing runs in that band (the ECS -> S3
# and replication edges only cross it). The VPC label ("VPC / 10.1.0.0/16")
# runs ~90 px right of the VPC border and 42 px down; in the standby VPC the
# AZ box starts only 30 px in from that border, so the AZ boxes sit 70 px under
# the VPC top (40 would put the AZ top border through the label). Same offset
# in both VPCs: same grid.
VPC_X, VPC_W = 200, 870
d.group("vpc-1", "VPC<div>10.0.0.0/16</div>", VPC_X, 530, VPC_W, 710, C.VPC, gricon="group_vpc2")
d.group("vpc-3", "VPC<div>10.1.0.0/16</div>", flip(VPC_X, VPC_W), 530, VPC_W, 710, C.VPC, gricon="group_vpc2")

# One subnet box per tier per VPC - not one per AZ - and the tiers are rows,
# stacked, crossing the corridor between the two zone columns, 60 px inside
# each AZ box. Here: the private application tier and the private data tier.
# The public tier (it would hold only the load balancer nodes), the NAT
# gateways and the VPC endpoints are left out to keep two Regions on one page
# - the note says so, and the load balancer therefore stands in the band
# between the VPC border and the AZ boxes. The tiers are drawn BEFORE the AZ
# boxes, so the dashed AZ borders stay visible across the fills.
SN_X, SN_W = 420, 560
for cid, tier, y, h in [("app", "app", 670, 220), ("db", "data", 930, 250)]:
    d.subnet("sn-%s-1" % cid, SN_X, y, SN_W, h, tier)
    d.subnet("sn-%s-3" % cid, flip(SN_X, SN_W), y, SN_W, h, tier)

# Zones are columns, so both labels sit inside the top border above every tier
# and need no nudging; two lines, because a 260 px column cannot hold the
# one-line form. AZ-a is the column nearest the gap in both Regions -
# mirrored, like the rest of the grid - so the Global Database edge between
# the two clusters is a straight line that passes no other icon. The box is
# 70 px above the tiers (the two-line label) and 30 px below them.
AZ_W, AZ_Y, AZ_H = 260, 600, 610
d.az("az-1c", "Availability Zone<div>ap-northeast-1c</div>", 360, AZ_Y, AZ_W, AZ_H)
d.az("az-1a", "Availability Zone<div>ap-northeast-1a</div>", 780, AZ_Y, AZ_W, AZ_H)
d.az("az-3a", "Availability Zone<div>ap-northeast-3a</div>", flip(780, AZ_W), AZ_Y, AZ_W, AZ_H)
d.az("az-3c", "Availability Zone<div>ap-northeast-3c</div>", flip(360, AZ_W), AZ_Y, AZ_W, AZ_H)

# --------------------------------------------------------------------- icons
Y_R53 = 360                     # Route 53 row; its fan-out runs at 384, the face centres
Y_IN = 770                      # the application tier icon row (tier top + 100): face centres at 794
Y_FORK = 1020                   # the ECS -> Aurora fork, 30 px above the instances: under the data tier's label (ends 972)
Y_DBI = 1050                    # the data tier icon row (tier top + 120): face centres at 1074

# Users above the Cloud with the label above, so the bottom face is free for a
# straight drop into Route 53's top face. Route 53 keeps its label below and
# fans out from its left and right faces.
d.icon("users", "users", "利用者", CX_MID - 24, 210, C.DARK, label_above=True)
d.service("r53", "route_53", "Amazon Route 53<div><i>フェイルオーバールーティング</i></div>",
          CX_MID - 24, Y_R53, C.NETWORK)

# One grid, two Regions. `fwd` is the face the request flow leaves through and
# `back` the face it arrives on: right / left in the primary, left / right in
# the reflected standby. `top` names the Aurora instance that takes the
# straight drop into its top face - the one in the RIGHT half of each VPC -
# and `side` the one under the tier's own label, reached from the corridor.
# Every glyph x of the standby is the primary's reflected about the gap.
PRIMARY = dict(igw=176, alb=260, ecs=676, db_a=856, db_c=496, s3=1160)
REGIONS = [
    dict(r="1", fwd=1, back=0, top="a", side="c", badge_out="nw", badge_in="ne", **PRIMARY),
    dict(r="3", fwd=0, back=1, top="c", side="a", badge_out="ne", badge_in="nw",
         **{k: flip(v) for k, v in PRIMARY.items()}),
]
DB_ROLE = {
    "1a": "ライター", "1c": "リーダー",
    "3a": "リーダー（3a）", "3c": "リーダー（3c）",
}   # The primary Region's writer and reader have different roles, so they stay
    # two icons. The standby Region has two readers with the SAME role: two
    # identical labels would read as one instance drawn twice, so the zone goes
    # in the sub-label (layout.md -> "One icon per logical resource"). The
    # short form: the full "（ap-northeast-3a）" is ~230 px and crosses the AZ
    # border; "リーダー（3a）" is ~115 px and stays 40 px clear of it.
S3_ROLE = {"1": "レプリケーション元", "3": "レプリケーション先"}

for p in REGIONS:
    r, fwd, back = p["r"], p["fwd"], p["back"]
    # No multi_az() box around the ECS service here, and none around the load
    # balancer: two Regions on one page leave the application tier 220 px tall,
    # which the box's label, the icon's label and the icon do not fit into, and
    # the load balancer is drawn outside the AZ boxes altogether because this
    # page has no public tier. Step 4 and the note carry it instead
    # (reference/layout.md -> "Redundancy boxes").
    # On the VPC border, centred on it, like the AWS PDFs: only the two faces
    # parallel to the border are usable, so the Route 53 edge takes the outer
    # face and the ALB edge the inner one.
    d.icon("igw-" + r, "internet_gateway", "internet<div>gateway</div>", p["igw"], Y_IN, C.NETWORK)
    # One icon per Region stands for the load balancer; its nodes live in the
    # (omitted) public subnets and the note says so. Its name goes UNDER the
    # glyph, and `ALB` keeps that one line so it clears the internet gateway's
    # label 35 px to its left. The glyph starts 60 px inside the VPC border and
    # the AZ box 52 px after it: 40 for the band plus room for badge 3.
    d.service("alb-" + r, "elastic_load_balancing", "ALB", p["alb"], Y_IN, C.NETWORK)
    # One ECS service is one icon, on the corridor column that belongs to both
    # zones. The service keeps tasks in every zone - step 4 says so - but two
    # look-alike squares would read as two services. The label stays above:
    # the icon needs its bottom face for the bus down to the database.
    d.service("ecs-" + r, "ecs", "Amazon ECS<div><i>サービス</i></div>", p["ecs"], Y_IN, C.COMPUTE,
              label_above=True)
    # The Aurora instances differ per zone, so they stay one per zone, each on
    # the centre of its half of the data tier row.
    for az in ("a", "c"):
        d.service("db-%s%s" % (r, az), "aurora",
                  "Amazon Aurora<div><i>%s</i></div>" % DB_ROLE[r + az], p["db_" + az], Y_DBI,
                  C.DATABASE)
    # Regional service outside the VPC, in the column between the VPC and the
    # Region border, on the application row so the ECS edge reaches it there.
    # Its 144 px label sets the column: 42 px from the VPC border, 44 to the Region's.
    d.service("s3-" + r, "s3", "Amazon S3<div><i>%s</i></div>" % S3_ROLE[r], p["s3"], Y_IN, C.STORAGE)

    # ----- edges inside the Region: one face per edge, arrowheads on centres
    # Everything on the application row is a single icon, so the request flow is
    # one straight line: internet gateway -> ALB -> ECS service -> S3. It
    # crosses the outer zone's half of the tier, which this VPC leaves empty.
    d.edge("e-igw-alb-" + r, "igw-" + r, "alb-" + r, (fwd, 0.5), (back, 0.5))
    d.edge("e-alb-ecs-" + r, "alb-" + r, "ecs-" + r, (fwd, 0.5), (back, 0.5))
    d.edge("e-ecs-s3-" + r, "ecs-" + r, "s3-" + r, (fwd, 0.5), (back, 0.5))
    # Down to the two database instances: out of the ECS icon's bottom face,
    # straight down the corridor centre through the application tier and the
    # data tier, to a fork 30 px above the instances' tops, then one leg to each
    # instance, entering its top-face centre. The path never leaves the tiers:
    # no lane beside them (reference/layout.md -> "The application -> database
    # path"). The fork is under the tier's own label (it ends at y=972), so
    # neither leg crosses it. The two legs share the drop, a bus; in the standby
    # the arrowheads still land on the top faces, so the AZ-3a reader's LEFT
    # face stays free for the Global Database edge.
    ecs_cx = p["ecs"] + 24
    for az in ("a", "c"):
        d.edge("e-ecs-db-%s%s" % (r, az), "ecs-" + r, "db-%s%s" % (r, az), (0.5, 1), (0.5, 0),
               points=[(ecs_cx, Y_FORK), (p["db_" + az] + 24, Y_FORK)])

    # ----- badges: the same number in both Regions, corners mirrored
    # The internet gateway's outer top corner: 16 px clear of the Region border.
    d.badge_near("b2-" + r, "2", "igw-" + r, p["badge_out"])
    # The ALB's badge takes the corner away from the internet gateway; the ECS
    # carries its label above, so its badge takes the outer bottom corner.
    d.badge_near("b3-" + r, "3", "alb-" + r, p["badge_in"])
    d.badge_near("b4-" + r, "4", "ecs-" + r, p["badge_out"].replace("n", "s"))
    # The fork runs 30 px above the instances between the two legs, so each
    # instance's badge takes its OUTER top corner, clear of the line.
    for az in ("a", "c"):
        corner = "nw" if p["db_" + az] < p["ecs"] else "ne"
        d.badge_near("b56-%s%s" % (r, az), "5" if r == "1" else "6", "db-%s%s" % (r, az), corner)
    d.badge_near("b7-" + r, "7", "s3-" + r, p["badge_out"])

# ------------------------------------------------------- edges between boxes
d.edge("e-users", "users", "r53", (0.5, 1), (0.5, 0))
# Route 53 fan-out: out of the left / right face, along y=384 above the
# Regions, down a lane 40 px outside each Region (and 40 px inside the Cloud),
# then in through the Region border to the internet gateway's outer face on
# the application row. The path is 1326 + 410 + 96 = 1832 px, so its midpoint
# lies 916 px along the horizontal run, at x=490 (2370 in the standby);
# label_dx moves the label to the middle of that run, x=743 (2117), 30 px up
# so badge 8 fits beside it clear of the line.
Y_FAN = Y_R53 + 24
LANE_1, LANE_3 = 80, 2780
d.edge("e-r53-1", "r53", "igw-1", (0, 0.5), (0, 0.5), points=[(LANE_1, Y_FAN), (LANE_1, Y_IN + 24)],
       label="通常時", label_dx=253, label_dy=-30)
d.edge("e-r53-3", "r53", "igw-3", (1, 0.5), (1, 0.5), points=[(LANE_3, Y_FAN), (LANE_3, Y_IN + 24)], dashed=1,
       label="フェイルオーバー時", label_dx=-253, label_dy=-30)
# Aurora Global Database: primary writer -> secondary cluster, straight along
# the Aurora row; it crosses only borders (all at right angles) and no other
# edge. S3 replication does the same along the application row. Both labels
# are centred on the gap (x=1430) and stay 24 px clear of each Region border.
d.edge("e-gdb", "db-1a", "db-3a", (1, 0.5), (0, 0.5), dashed=1, label="Aurora Global Database")
d.edge("e-crr", "s3-1", "s3-3", (1, 0.5), (0, 0.5), dashed=1, label="クロスリージョン レプリケーション")

d.badge_near("b1", "1", "r53", "nw")
# Left of the フェイルオーバー時 label (117 px centred on 2117, so it starts at
# 2058): 12 px clear of it, and 12 px above the run at 384.
d.badge("b8", "8", 2010, 336)

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はアプリケーションのホスト名を <b>Amazon Route 53</b> で解決する。フェイルオーバールーティング"
    "ポリシーにより、ヘルスチェックが正常な間はプライマリリージョン（ap-northeast-1）のロードバランサーを"
    "指すレコードが返る。",
    "トラフィックは <b>internet gateway</b> から VPC に入る。両リージョンの VPC は同じ構成で、"
    "CIDR だけを変えてある（10.0.0.0/16 と 10.1.0.0/16）。",
    "インターネット向けの <b>Application Load Balancer</b> が TLS を終端し、正常なターゲットへ"
    "リクエストを転送する。ノードは各アベイラビリティゾーンのパブリックサブネットに置かれる。",
    "<b>Amazon ECS</b> サービスが 2 つのアベイラビリティゾーンに <b>AWS Fargate</b> タスクを分散する。"
    "スタンバイリージョンでも同じサービスを少ないタスク数で常時稼働させておく（ウォームスタンバイ）。",
    "書き込みは <b>Amazon Aurora</b> クラスターのライターインスタンスへ、参照系のクエリはリーダー"
    "エンドポイント経由で別ゾーンのリーダーインスタンスへ送られる。ライターに障害が起きるとリーダーが"
    "自動的に昇格する。",
    "このクラスターを <b>Amazon Aurora Global Database</b> のプライマリクラスターとし、ストレージ層の"
    "変更をスタンバイリージョンのセカンダリクラスターへ非同期にレプリケーションする。セカンダリクラスターは"
    "読み取り専用で、各ゾーンにリーダーインスタンスを持つ。",
    "アプリケーションが扱うオブジェクトは <b>Amazon S3</b> に置き、クロスリージョンレプリケーションで"
    "スタンバイリージョンのバケットへ非同期に複製する。",
    "プライマリリージョンのヘルスチェックが失敗すると、<b>Amazon Route 53</b> はスタンバイリージョンの"
    "ロードバランサーを指すレコードを返す。あわせてセカンダリクラスターをプライマリに昇格させ、"
    "スタンバイ側で書き込みを再開する。",
], y0=36, spacing=(H - 36 - 220) // 8)     # spread over the page so the note lands at the bottom

d.note("サブネットは CIDR ではなく層で分けて描き、層ごとに 1 つの箱が両アベイラビリティゾーンにまたがる。"
       "ロードバランサーと ECS サービスはそれぞれ 1 つの論理リソースなので、アイコンも 1 つだけ、2 つのゾーンの"
       "中間に置いている。2 つのリージョンを 1 ページに収める都合で「マルチ AZ 冗長化」の枠は入れていないが、"
       "どちらも各ゾーンに実体を持つ（手順 3・4）。ゾーンごとに実体が違う Aurora のインスタンスだけを"
       "ゾーンごとに描いた。"
       "破線は Amazon Aurora Global Database と Amazon S3 のレプリケーション、およびフェイルオーバー時にだけ"
       "使う経路を表す。ロードバランサーのノードが置かれるパブリックサブネット、NAT gateway、VPC エンドポイントは"
       "省略している。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
