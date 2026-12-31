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

Layout grid (canvas 3380 x 1425, panel from x=2680). The standby is the primary
reflected about x=1350 (`flip()` below); the primary's numbers are given.
-----------------------------------------------------------------------------
    rows
    160   title rule;  210 users (label above);  300 AWS Cloud .. 1395
    360   Route 53;  384 its fan-out, above both Regions
    480   Region .. 1365 (Route 53 glyph top + 120);  530 VPC .. 1335
    590   application tier .. 960;  1000 data tier .. 1305
    650   ECS cluster .. 930;  710 service .. 900;  770 task
    781   the row of the internet gateway, ALB, ECS service and S3 (face centres 805)
    1060  Aurora DB cluster .. 1275;  1110 fork;  1140 Aurora row (face centres 1164)

    columns (primary, left)
    80    lane: Route 53 -> primary internet gateway
    120   Region .. 1220;  200 VPC .. 990, the internet gateway centred on its border
    260   ALB, in the band between the VPC border and the tiers
    360   tiers .. 960 (600 wide);  660 the spine: service, task, Aurora fork
    540   Aurora reader;  780 Aurora writer
    990   S3 column .. 1220 (the 144 px S3 label 38 px from each border)
    1220 .. 1480  gap, 260: the longer replication label (212 px) + 24 px each side
    standby Region 1480 .. 2580, VPC 1710 .. 2500, tiers 1740 .. 2340, spine 2040
    2620  lane: Route 53 -> standby internet gateway;  2660 AWS Cloud right;  2680 panel

    No public tier: it would make the page a third taller. The ALB stands in the
    band left of the tiers, on the row of the service it feeds, and the note says so.
    Aurora: the primary has a writer (1a) and a reader (1c) in a DB cluster frame;
    the standby's readers have one role, so they are ONE icon "3a, 3c" and no frame.
    cross-Region edges: Aurora Global Database along the Aurora row (y=1164), S3
    replication along the service row (y=805); both straight, nothing else on those rows
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, ICON, Diagram  # noqa: E402

# Sized to the drawing, last: the AWS Cloud ends at y=1395 and x=2660, so the
# page is 1425 tall and the panel starts at 2680 (reference/layout.md ->
# "Margins"). 700 px of panel is 21 % of the width.
W, H = 3380, 1425
d = Diagram(width=W, height=H, panel_x=2680, panel_w=700, plain=True)

d.title(
    "マルチリージョン構成（アクティブ／スタンバイ DR）",
    "東京リージョン（ap-northeast-1）を稼働系、大阪リージョン（ap-northeast-3）を待機系とし、"
    "Amazon Route 53 のフェイルオーバールーティングで切り替える。<br>"
    "データは Amazon Aurora Global Database と Amazon S3 のクロスリージョンレプリケーションで待機系へ複製する。",
)

# ---------------------------------------------------------------- boundaries
CX_MID = 1350                   # gap centre: Route 53, the users and both replication labels sit on it


def flip(x, w=ICON):
    """x of a box or glyph `w` wide after reflection about the gap centre. The
    standby Region is the primary mirrored, not copied, so the data column and
    the S3 column of both Regions face the gap."""
    return 2 * CX_MID - x - w


# Route 53 is global, so it sits inside AWS Cloud but above both Region boxes,
# centred on the gap between them. The users stay outside the Cloud, above it.
# The Cloud's right border is 40 px past the standby fan-out lane, its bottom
# 30 px under the Regions.
d.group("aws-cloud", "AWS Cloud", 40, 300, 2620, 1095, C.LINE, gricon="group_aws_cloud")
# Region: 47 px past the internet gateway's label on the outer side, 30 px past
# the S3 column on the gap side, 50 px above the VPC and 30 below it.
REGION_X, REGION_W = 120, 1100
d.group("region-1", "ap-northeast-1 (primary)", REGION_X, 480, REGION_W, 885, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")
d.group("region-3", "ap-northeast-3 (standby)", flip(REGION_X, REGION_W), 480, REGION_W, 885, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")

# VPC: the internet gateway is centred on the outer border; the band to the
# tiers holds the load balancer. The inner border is 30 px past the tiers,
# because nothing runs in that band (the ECS -> S3 edge only crosses it).
VPC_X, VPC_W = 200, 790
d.group("vpc-1", "VPC<div>10.0.0.0/16</div>", VPC_X, 530, VPC_W, 805, C.VPC, gricon="group_vpc2")
d.group("vpc-3", "VPC<div>10.1.0.0/16</div>", flip(VPC_X, VPC_W), 530, VPC_W, 805, C.VPC, gricon="group_vpc2")

# One subnet box per tier per VPC, its zones on the label. The public tier (it
# would hold only the load balancer nodes), the NAT gateways and the VPC
# endpoints are left out to keep two Regions on one page - the note says so,
# and the load balancer stands in the band between the VPC border and the tiers.
SN_X, SN_W = 360, 600
ZONES = {"1": "1a, 1c", "3": "3a, 3c"}
for r, x in (("1", SN_X), ("3", flip(SN_X, SN_W))):
    d.subnet("sn-app-" + r, x, 590, SN_W, 370, "app", az=ZONES[r])
    d.subnet("sn-db-" + r, x, 1000, SN_W, 305, "data", az=ZONES[r])

# ECS with its levels, in both Regions, each frame 40 px inside the one around
# it. The task icon says where the tasks run; the frames say no zones.
SP = SN_X + SN_W // 2                       # the spine of the primary, 660
for r, sp in (("1", SP), ("3", flip(SP, 0))):
    d.frame("ecs-cluster-" + r, "Amazon ECS<div>cluster</div>", sp - 200, 650, 400, 280, C.COMPUTE, gricon="ecs")
    d.frame("ecs-service-" + r, "Amazon ECS<div>service</div>", sp - 160, 710, 320, 190, C.COMPUTE,
            gricon="ecs_service")
# The primary's writer and reader are two roles in one DB cluster. The standby
# has no frame: its readers are one role and ONE icon, and a frame around one
# Aurora icon would name it twice.
d.frame("db-cluster-1", "Aurora DB cluster", SP - 220, 1060, 440, 215, C.DATABASE, gricon="aurora")

# --------------------------------------------------------------------- icons
Y_R53 = 360                     # Route 53 row; its fan-out runs at 384, the face centres
Y_ROW = 781                     # internet gateway, ALB, ECS service and S3: face centres at 805
Y_FORK = 1110                   # the ECS -> Aurora fork, 30 px above the instances
Y_DBI = 1140                    # the Aurora row: face centres at 1164

# Users above the Cloud with the label above, so the bottom face is free for a
# straight drop into Route 53's top face. Route 53 keeps its label below and
# fans out from its left and right faces.
d.icon("users", "users", "利用者", CX_MID - 24, 210, C.DARK, label_above=True)
d.service("r53", "route_53", "Amazon Route 53<div><i>フェイルオーバールーティング</i></div>",
          CX_MID - 24, Y_R53, C.NETWORK)

# One grid, two Regions. `fwd` is the face the request flow leaves through and
# `back` the face it arrives on: right / left in the primary, left / right in
# the reflected standby. Every glyph x of the standby is the primary's reflected.
PRIMARY = dict(igw=176, alb=260, s3=VPC_X + VPC_W + 91)
REGIONS = [
    dict(r="1", fwd=1, back=0, sp=SP, badge_out="nw", badge_in="ne", **PRIMARY),
    dict(r="3", fwd=0, back=1, sp=flip(SP, 0), badge_out="ne", badge_in="nw",
         **{k: flip(v) for k, v in PRIMARY.items()}),
]
S3_ROLE = {"1": "レプリケーション元", "3": "レプリケーション先"}
CX_W, CX_R = SP + 120, SP - 120         # the primary's writer (gap side) and reader

for p in REGIONS:
    r, fwd, back, sp = p["r"], p["fwd"], p["back"], p["sp"]
    # On the VPC border, centred on it, like the AWS PDFs: only the two faces
    # parallel to the border are usable, so the Route 53 edge takes the outer
    # face and the ALB edge the inner one.
    d.icon("igw-" + r, "internet_gateway", "internet<div>gateway</div>", p["igw"], Y_ROW, C.NETWORK)
    # One ALB per Region, in the band between the VPC border and the tiers, on
    # the row of the service it feeds: its nodes live in the (omitted) public
    # subnets, so it says its zones itself.
    d.service("alb-" + r, "elastic_load_balancing", "ALB", p["alb"], Y_ROW, C.NETWORK, az=ZONES[r])
    d.icon("task-" + r, "ecs_task", "Task<div><i>AWS Fargate</i></div>", sp - 24, 770, C.COMPUTE, az=ZONES[r])
    # Regional service outside the VPC, in the column between the VPC and the
    # Region border, on the service row so the ECS edge reaches it there.
    d.service("s3-" + r, "s3", "Amazon S3<div><i>%s</i></div>" % S3_ROLE[r], p["s3"], Y_ROW, C.STORAGE)

    # ----- edges inside the Region: one face per edge, arrowheads on centres
    # internet gateway -> ALB -> ECS service -> S3 is one straight line, and the
    # service frame's bottom face carries the path to the database.
    d.edge("e-igw-alb-" + r, "igw-" + r, "alb-" + r, (fwd, 0.5), (back, 0.5))
    d.edge("e-alb-ecs-" + r, "alb-" + r, "ecs-service-" + r, (fwd, 0.5), (back, 0.5))
    d.edge("e-ecs-s3-" + r, "ecs-service-" + r, "s3-" + r, (fwd, 0.5), (back, 0.5))

    # ----- badges: the same number in both Regions, corners mirrored
    d.badge_near("b2-" + r, "2", "igw-" + r, p["badge_out"])
    d.badge_near("b3-" + r, "3", "alb-" + r, p["badge_in"])
    d.badge_near("b4-" + r, "4", "task-" + r, "ne")
    d.badge_near("b7-" + r, "7", "s3-" + r, p["badge_out"])

# The primary's Aurora: the writer on the gap side, so the Global Database edge
# runs straight out of its right face; the reader on the other side.
d.service("db-w", "aurora", "Amazon Aurora<div><i>ライター</i></div>", CX_W - 24, Y_DBI, C.DATABASE, az="1a")
d.service("db-r", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", CX_R - 24, Y_DBI, C.DATABASE, az="1c")
# The standby's readers: one role, one icon on the spine, both zones.
SP_3 = flip(SP, 0)
d.service("db-s", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", SP_3 - 24, Y_DBI, C.DATABASE, az=ZONES["3"])

# The drop leaves the service frame's bottom centre. In the primary it forks 30 px
# above the instances (the two edges share the drop, so it is drawn once); in the
# standby it runs straight into the one icon.
d.edge("e-ecs-db-w", "ecs-service-1", "db-w", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK), (CX_W, Y_FORK)])
d.edge("e-ecs-db-r", "ecs-service-1", "db-r", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK), (CX_R, Y_FORK)])
d.edge("e-ecs-db-s", "ecs-service-3", "db-s", (0.5, 1), (0.5, 0))
# Inside the primary cluster: writer -> reader, straight between the two icons.
d.edge("e-repl", "db-w", "db-r", (0, 0.5), (1, 0.5), dashed=1, label="レプリケーション")
# The fork runs between the two instances, so each takes its OUTER top corner.
d.badge_near("b5w", "5", "db-w", "ne")
d.badge_near("b5r", "5", "db-r", "nw")
d.badge_near("b6", "6", "db-s", "ne")

# ------------------------------------------------------- edges between boxes
d.edge("e-users", "users", "r53", (0.5, 1), (0.5, 0))
# Route 53 fan-out: out of the left / right face, along y=384 above the
# Regions, down a lane 40 px outside each Region (and 40 px inside the Cloud),
# then in through the Region border to the internet gateway's outer face on
# the service row. The path is 1236 + 421 + 96 = 1753 px, so its midpoint lies
# 876 px along the horizontal run, at x=440 (2260 in the standby); label_dx
# moves the label to the middle of that run, x=698 (2002), 30 px up so that
# badge 8 fits beside it clear of the line.
Y_FAN = Y_R53 + 24
LANE_1, LANE_3 = 80, 2620
d.edge("e-r53-1", "r53", "igw-1", (0, 0.5), (0, 0.5), points=[(LANE_1, Y_FAN), (LANE_1, Y_ROW + 24)],
       label="通常時", label_dx=258, label_dy=-30)
d.edge("e-r53-3", "r53", "igw-3", (1, 0.5), (1, 0.5), points=[(LANE_3, Y_FAN), (LANE_3, Y_ROW + 24)], dashed=1,
       label="フェイルオーバー時", label_dx=-258, label_dy=-30)
# Aurora Global Database: the primary writer -> the standby's reader icon, straight
# along the Aurora row; it crosses only borders (all at right angles) and no other
# edge. Its label is centred on the gap, like the S3 one (x=1350).
x_w, x_s = CX_W + 24, SP_3 - 24
d.edge("e-gdb", "db-w", "db-s", (1, 0.5), (0, 0.5), dashed=1, label="Aurora Global Database",
       label_dx=CX_MID - (x_w + x_s) // 2)
d.edge("e-crr", "s3-1", "s3-3", (1, 0.5), (0, 0.5), dashed=1, label="クロスリージョン レプリケーション")

d.badge_near("b1", "1", "r53", "nw")
# Left of the フェイルオーバー時 label (117 px centred on 2002, so it starts at
# 1943): 12 px clear of it, and 12 px above the run at 384.
d.badge("b8", "8", 1890, 336)

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はアプリケーションのホスト名を <b>Amazon Route 53</b> で解決する。フェイルオーバールーティング"
    "ポリシーにより、ヘルスチェックが正常な間はプライマリリージョン（ap-northeast-1）のロードバランサーを"
    "指すレコードが返る。",
    "トラフィックは <b>internet gateway</b> から VPC に入る。両リージョンの VPC は同じ構成で、"
    "CIDR だけを変えてある（10.0.0.0/16 と 10.1.0.0/16）。",
    "インターネット向けの <b>Application Load Balancer</b>（図中は ALB）が TLS を終端し、正常なターゲットへ"
    "リクエストを転送する。ノードは各ゾーンのパブリックサブネットに置かれる。",
    "<b>Amazon ECS</b> サービスが <b>AWS Fargate</b> のタスクを両ゾーンに分散する（東京は 1a と 1c、大阪は 3a と 3c）。"
    "大阪でも同じサービスを少ないタスク数で常時稼働させておく（ウォームスタンバイ）。",
    "書き込みは <b>Amazon Aurora</b> クラスターのライター（1a）へ、参照系のクエリはリーダーエンドポイント経由で"
    "別ゾーンのリーダー（1c）へ送られる。ライターに障害が起きるとリーダーが自動的に昇格する。",
    "このクラスターを <b>Amazon Aurora Global Database</b> のプライマリクラスターとし、ストレージ層の"
    "変更を大阪のセカンダリクラスターへ非同期にレプリケーションする。セカンダリクラスターは読み取り専用で、"
    "3a と 3c のリーダーを 1 つのアイコンにまとめている。",
    "アプリケーションが扱うオブジェクトは <b>Amazon S3</b> に置き、クロスリージョンレプリケーションで"
    "大阪のバケットへ非同期に複製する。",
    "東京のヘルスチェックが失敗すると、<b>Amazon Route 53</b> は大阪のロードバランサーを指すレコードを返す。"
    "あわせてセカンダリクラスターをプライマリに昇格させ、大阪で書き込みを再開する。",
], y0=36, spacing=(H - 36 - 220) // 8)     # spread over the page so the note lands at the bottom

d.note("サブネットのラベルはアベイラビリティゾーンの名前、アイコンの (2AZ) は動いているゾーンの数。"
       "同じ役割のもの（ALB、ECS のタスク、大阪のリーダー）は 1 つのアイコンにまとめ、役割が違うもの（東京のライターと"
       "リーダー）は分けた。2 つのリージョンを 1 ページに収める都合で、パブリックサブネット、NAT gateway、"
       "VPC エンドポイントは省略し、ALB はサブネットの外に置いている。"
       "破線は Aurora Global Database と S3 のレプリケーション、およびフェイルオーバー時にだけ使う経路を表す。",
       end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
