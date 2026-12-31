"""Worked example: ALB -> ECS on Fargate -> Aurora in two Availability Zones,
with S3, ECR and Bedrock reached over VPC endpoints.

Copy this file, change the coordinates and the services. The grid, the edge /
face assignment and the nested frames are the parts worth reusing.

  * The tiers are ROWS: public, private application, private data. One
    `subnet()` box per tier for the whole VPC, its zones in the label (`az="1a,
    1c"`: "Private subnet (1a, 1c)"). There is no box per zone and no
    Availability Zone frame.
  * Every icon in a subnet has `az=` too, and one ROLE is one icon: one load
    balancer, one NAT gateway and one task icon, for which the builder writes the
    number, "ALB (2AZ)". The Aurora writer (`1a`) and reader (`1c`) are two
    roles, so they are two icons, each with its zone.
  * ECS is drawn with its levels: the "Amazon ECS cluster" frame, the "Amazon
    ECS service" frame in it, the task icon in that. Requests, the database path
    and the endpoint arrow start and end on the SERVICE frame. On the EC2 launch
    type the service crosses the instance box, and with several services, tasks or
    instances both become a grid: `ContainerGrid` (reference/layout.md -> "ECS and
    EKS").
  * The spine is one vertical line at x=800: ALB -> service -> database. The
    ALB's label stands to the right of its glyph, so its bottom face is free.
  * The services reached over VPC endpoints are ONE `stage()` box beside the VPC
    with ONE arrow.

    python scripts/build.py examples/multi_az_alb_ecs_aurora.py -o /tmp/multi_az_alb_ecs_aurora.drawio.png

Layout grid (canvas 2080 x 1415, panel from x=1520)
---------------------------------------------------
    columns                                   rows
    150  AWS Cloud ..  1500                   160  title rule
    356  Region    ..  1470                   190  AWS Cloud ..  1385
    430  internet gateway, centred on the     240  Region    ..  1355
         VPC left border                      290  VPC       ..  1325
    430  VPC       ..  1130                   350  public tier      ..  530
    500  tiers     ..  1100                   570  application tier ..  940
    800  the spine: ALB, task icon            980  data tier        .. 1295
    1000 the NAT gateway                      400  ingress row: Route 53, internet
    680 / 920  Aurora writer / reader              gateway, ALB, NAT gateway
    1190 endpoint box ..  1430                750  the task;  1120  the Aurora row

    tiers    600 wide: the spine passes beside every tier's label ("Private subnet
             (1a, 1c, 1d)" ends 290 px in), and the ALB with its label and the
             NAT gateway fit right of it. 40 px between the tiers, 30 px to the VPC
             border
    cluster  600..1000 x 630..910, 60 px under the tier's top (its two-line label)
    service  640..960 x 690..880, 40 px inside the cluster, 60 px under its top.
             320 wide = twice its own label (140 px) plus 20 px: the spine enters
             at the top centre
    Aurora   580..1020 x 1040..1265, 30 px over the tier's bottom; the path from the
             service forks 30 px above the two instances
    endpoint box  centred on the service frame (y=785): the arrow is one straight
             line. Icon rows at box top + 80 / 184 / 288, ending 40 px under the
             last label
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

# Sized to the drawing, last: the AWS Cloud box ends at 1500 x 1385, so the
# panel starts at 1520 and the page ends at 1415 (reference/layout.md ->
# "Margins"). The panel is 560 px, 27 % of the page.
W, H = 2080, 1415
d = Diagram(width=W, height=H, panel_x=1520, panel_w=560, plain=True)

# The subtitle holds two lines, one sentence each.
d.title(
    "Amazon ECS によるマルチ AZ コンテナ基盤",
    "インターネット向けの ALB、Fargate 上の ECS サービス、Aurora を 2 つのアベイラビリティゾーンで動かす。<br>"
    "S3、ECR、Bedrock への通信は、インターネットを経由せず VPC エンドポイントを通る。",
)

# ---------------------------------------------------------------- boundaries
# Route 53 is a global service, so the Region box starts to its right; the AWS
# Cloud box holds both. Each box hugs what it holds (reference/layout.md ->
# "Margins"): 30 px at the sides and the bottom, a label band on top.
d.group("aws-cloud", "AWS Cloud", 150, 190, 1350, 1195, C.LINE, gricon="group_aws_cloud")
d.group("region", "ap-northeast-1", 356, 240, 1114, 1115, C.REGION, gricon="group_region", dashed=1, dash="3 1")
d.group("vpc", "VPC<div>10.0.0.0/16</div>", 430, 290, 700, 1035, C.VPC, gricon="group_vpc2")

ZONES = "1a, 1c"
X_ROW, W_ROW = 500, 600                     # the tiers: left edge and width
d.subnet("sn-pub", X_ROW, 350, W_ROW, 180, "public", az=ZONES)
d.subnet("sn-app", X_ROW, 570, W_ROW, 370, "app", az=ZONES)
d.subnet("sn-db", X_ROW, 980, W_ROW, 315, "data", az=ZONES)

# The levels of ECS, outside in, each frame 40 px inside the one around it. The
# labels are two lines, which is as tall as the glyph beside them. No zones on
# the frames: the task icon says where the tasks run.
SP = 800                                    # the spine, the tiers' centre
d.frame("ecs-cluster", "Amazon ECS<div>cluster</div>", SP - 200, 630, 400, 280, C.COMPUTE, gricon="ecs")
d.frame("ecs-service", "Amazon ECS<div>service</div>", SP - 160, 690, 320, 190, C.COMPUTE, gricon="ecs_service")
d.frame("db-cluster", "Aurora DB cluster", SP - 220, 1040, 440, 225, C.DATABASE, gricon="aurora")

# --------------------------------------------------------------------- icons
# Service icons (filled square) everywhere; line art only for what the official
# package ships no service icon for - the gateways, the ECS task
# (reference/icons.md).
Y_IN, Y_TASK, Y_DBI = 400, 750, 1120
CX_W, CX_R = SP - 120, SP + 120             # the Aurora writer and reader

d.icon("ic-users", "users", "利用者", 30, Y_IN, C.DARK)
d.service("ic-r53", "route_53", "Amazon Route 53", 230, Y_IN, C.NETWORK)
# Centred on the VPC border, the way the AWS PDFs draw it.
d.icon("ic-igw", "internet_gateway", "internet<div>gateway</div>", 406, Y_IN, C.NETWORK)

# `ALB` rather than `Application Load Balancer`: the label stands to the right of
# the glyph, so that the bottom face is free for the drop to the service.
d.service("ic-alb", "elastic_load_balancing", "ALB", SP - 24, Y_IN, C.NETWORK, label_pos="right", az=ZONES)
# One NAT gateway icon for both zones. It has no edge on purpose
# (reference/layout.md -> "NAT gateways").
d.icon("ic-nat", "nat_gateway", "NAT gateway", 976, Y_IN, C.NETWORK, az=ZONES)

d.icon("ic-task", "ecs_task", "Task<div><i>AWS Fargate</i></div>", SP - 24, Y_TASK, C.COMPUTE, az=ZONES)

d.service("ic-db-w", "aurora", "Amazon Aurora<div><i>ライター</i></div>", CX_W - 24, Y_DBI, C.DATABASE, az="1a")
d.service("ic-db-r", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", CX_R - 24, Y_DBI, C.DATABASE, az="1c")

# The regional services: ONE stage() box, 60 px right of the VPC, centred on the
# service frame's row. 240 wide for its own label.
GX, GY, GW, GH = 1190, 587, 240, 396
d.stage("grp-vpce", "VPC エンドポイント経由", GX, GY, GW, GH)
CX_G = GX + GW // 2 - 24
d.service("ic-s3", "s3", "Amazon S3<div><i>静的アセット</i></div>", CX_G, GY + 80, C.STORAGE)
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", CX_G, GY + 184, C.COMPUTE)
d.service("ic-bedrock", "bedrock", "Amazon Bedrock", CX_G, GY + 288, C.AIML)

# --------------------------------------------------------------------- edges
# Every arrowhead on a face centre.
d.edge("e1", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e2", "ic-r53", "ic-igw", (1, 0.5), (0, 0.5))
d.edge("e3", "ic-igw", "ic-alb", (1, 0.5), (0, 0.5))
# One vertical line into the service frame's top centre, through the cluster's.
d.edge("e4", "ic-alb", "ecs-service", (0.5, 1), (0.5, 0))
# The database path leaves the service frame's bottom centre and forks 30 px
# above the instances. The two edges share their first segment, so the drop is
# drawn once.
Y_FORK = Y_DBI - 30
d.edge("e5", "ecs-service", "ic-db-w", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK), (CX_W, Y_FORK)])
d.edge("e6", "ecs-service", "ic-db-r", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK), (CX_R, Y_FORK)])
d.edge("e7", "ic-db-w", "ic-db-r", (1, 0.5), (0, 0.5), dashed=1, label="レプリケーション", label_dy=-14)
# The ONE arrow to the endpoint box: no arrow per service.
d.edge("e8", "ecs-service", "grp-vpce", (1, 0.5), (0, 0.5))

# -------------------------------------------------------------------- badges
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-igw", "nw")
d.badge_near("b3", "3", "ic-alb", "sw")
d.badge_near("b4", "4", "ic-task", "ne")
d.badge_near("b5", "5", "ic-db-w", "nw")
d.badge_near("b6", "6", "ic-db-r", "ne")
d.badge_near("b7", "7", "ic-nat", "ne")
d.badge_near("b8", "8", "grp-vpce", "nw")

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はアプリケーションのホスト名を <b>Amazon Route 53</b> で解決する。ロードバランサーを指す"
    "エイリアスレコードが返る。",
    "トラフィックは <b>internet gateway</b> から VPC に入る。この経路を持つのはパブリックサブネットだけ。",
    "インターネット向けの <b>Application Load Balancer</b>（図中は ALB）が TLS を終端する。実体は 1a と 1c の"
    "パブリックサブネットに置かれる。",
    "ALB は <b>Amazon ECS</b> サービスのタスクへリクエストを転送する。サービスは <b>AWS Fargate</b> のタスクを "
    "1a と 1c に維持し、片方のゾーンを失ってももう片方が処理を続ける。",
    "書き込みは <b>Amazon Aurora</b> のクラスターエンドポイント宛に行い、現在のライターインスタンス（1a）に届く。"
    "データ層のサブネットにはインターネットへの経路がない。",
    "参照系のクエリはリーダーエンドポイントからリーダーインスタンス（1c）へ送る。ストレージ層で複製されて"
    "いて、ライターに障害が起きるとリーダーが自動的に昇格する。",
    "それ以外のインターネット向け通信は、自ゾーンの <b>NAT gateway</b> から <b>internet gateway</b> を経由して"
    "出ていく。NAT gateway はゾーンごとに 1 つあり、図では 1 つのアイコンにまとめて (2AZ) と書いている。",
    "<b>Amazon S3</b>、<b>Amazon ECR</b>、<b>Amazon Bedrock</b> への呼び出しは <b>VPC エンドポイント</b>"
    "を通る。3 つを 1 つの枠にまとめ、1 本の矢印で示している。S3 はゲートウェイ型、ECR と Bedrock は"
    "インターフェース型。",
], y0=36, spacing=(H - 36 - 170) // 8)

d.note("サブネットのラベルはアベイラビリティゾーンの名前（1a は ap-northeast-1a）、アイコンと箱の (2AZ) は"
       "動いているゾーンの数。役割が同じものは 1 つのアイコンにまとめ、役割が違うもの（ライターとリーダー）は"
       "分けている。破線の矢印はレプリケーションを表す。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
