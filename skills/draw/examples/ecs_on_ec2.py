"""Worked example: Amazon ECS on the EC2 launch type, one icon per role, behind an ALB
with Aurora.

The picture for a request that says "EC2 launch type" and gives no numbers. With
numbers or names of instances, services or tasks, change the declarations of the
grid at the top (reference/layout.md -> "ECS and EKS in detail").

  * A service is not part of one instance, so its frame is not inside the instance
    box: the instance is a solid ROW, the service a dashed COLUMN that comes out
    above and below it, and the task stands where they cross.
  * `ContainerGrid` places those boxes and the page is sized from the grid ("the
    sums"): change what is declared, not a coordinate.
  * One box for the instances of both zones, `EC2 instance (2AZ)`. No instance type,
    no task count and no name for the service: the request gives none. With a name it
    is `grid.column("orders")`, and the edges are on "svc-orders" instead of "svc".
  * As on Fargate, every edge is on the service frame: the load balancer, the drop to
    the database that forks above the writer and the reader, the one arrow to the
    endpoint box.

    python scripts/build.py examples/ecs_on_ec2.py -o /tmp/ecs_on_ec2.drawio.png

Rows of the page: ingress 400; public tier 350..530; application tier from 570,
the cluster 60 px under its top; the data tier 40 px under it, 315 tall. Columns:
tiers from x=500, the VPC border at 430, the Region at 356, the Cloud at 150.
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, ContainerGrid, Diagram  # noqa: E402

# ------------------------------------------------------ what the request gives
grid = ContainerGrid("ecs", 540, 630)       # the cluster frame's top-left corner
grid.node("EC2 instance", "1a, 1c")         # one box for the instances of both zones
grid.column()                               # the service; without a name its frame is "svc"
ZONES = "1a, 1c"

# -------------------------------------------------------------------- the sums
ALB_X = grid.above()                        # the load balancer's centre: over the service
DB_X = grid.below(w=440)                    # the DB cluster frame, 440 wide: under the service
X_ROW = 500
# The tiers end 40 px past the cluster, or further out where ALB and NAT gateway or the database need it.
W_ROW = max(grid.right + 40, ALB_X + 290, DB_X + 220 + 30) - X_ROW
Y_DB = grid.bottom + 30 + 40                # the data tier's top; the application tier ends 40 px above it
VPC_R, VPC_B = X_ROW + W_ROW + 30, Y_DB + 315 + 30
BX = VPC_R + 60                             # the endpoint box, 240 wide
CLOUD_R, CLOUD_B = BX + 240 + 40 + 30, VPC_B + 30 + 30
W, H = CLOUD_R + 20 + 560, CLOUD_B + 30

d = Diagram(width=W, height=H, panel_x=CLOUD_R + 20, panel_w=560, plain=True)
d.title(
    "Amazon ECS（EC2 起動タイプ）による Web アプリ",
    "インターネット向けの ALB、EC2 インスタンス上の ECS サービス、Aurora を 2 つのゾーンで動かす。<br>"
    "コンテナイメージは VPC エンドポイントを通して取得する。",
)

# ---------------------------------------------------------------- boundaries
d.group("aws-cloud", "AWS Cloud", 150, 190, CLOUD_R - 150, CLOUD_B - 190, C.LINE, gricon="group_aws_cloud")
d.group("region", "ap-northeast-1", 356, 240, CLOUD_R - 30 - 356, CLOUD_B - 30 - 240, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")
d.group("vpc", "VPC<div>10.0.0.0/16</div>", 430, 290, VPC_R - 430, VPC_B - 290, C.VPC, gricon="group_vpc2")
d.subnet("sn-pub", X_ROW, 350, W_ROW, 180, "public", az=ZONES)
d.subnet("sn-app", X_ROW, 570, W_ROW, grid.bottom + 30 - 570, "app", az=ZONES)
d.subnet("sn-db", X_ROW, Y_DB, W_ROW, 315, "data", az=ZONES)

grid.draw(d)                                # cluster, instance, service, task
d.frame("db-cluster", "Aurora DB cluster", DB_X - 220, Y_DB + 60, 440, 225, C.DATABASE, gricon="aurora")

# --------------------------------------------------------------------- icons
Y_IN = 400
d.icon("ic-users", "users", "利用者", 30, Y_IN, C.DARK)
d.service("ic-r53", "route_53", "Amazon Route 53", 230, Y_IN, C.NETWORK)
# Centred ON the VPC border (430); its label crosses the border on purpose.
d.icon("ic-igw", "internet_gateway", "internet<div>gateway</div>", 406, Y_IN, C.NETWORK)
d.service("ic-alb", "elastic_load_balancing", "ALB", ALB_X - 24, Y_IN, C.NETWORK, label_pos="right", az=ZONES)
d.icon("ic-nat", "nat_gateway", "NAT gateway", X_ROW + W_ROW - 124, Y_IN, C.NETWORK, az=ZONES)
d.service("ic-db-w", "aurora", "Amazon Aurora<div><i>ライター</i></div>", DB_X - 144, Y_DB + 140, C.DATABASE, az="1a")
d.service("ic-db-r", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", DB_X + 96, Y_DB + 140, C.DATABASE, az="1c")

# The endpoint box is centred on the service, so that its one arrow is a straight line.
Y_SVC = grid.cy()
d.stage("grp-vpce", "VPC エンドポイント経由", BX, Y_SVC - 106, 240, 212)
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", BX + 96, Y_SVC - 26, C.COMPUTE)

# --------------------------------------------------------------------- edges
d.edge("e1", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e2", "ic-r53", "ic-igw", (1, 0.5), (0, 0.5))
d.edge("e3", "ic-igw", "ic-alb", (1, 0.5), (0, 0.5))
d.edge("e4", "ic-alb", "svc", (0.5, 1), (0.5, 0), points=grid.drop(ALB_X))
# One drop from the service that forks 30 px above the two instances.
Y_FORK = Y_DB + 110
for cid, icon, x in (("e5", "ic-db-w", DB_X - 120), ("e6", "ic-db-r", DB_X + 120)):
    d.edge(cid, "svc", icon, (0.5, 1), (0.5, 0), points=[(DB_X, Y_FORK), (x, Y_FORK)])
d.edge("e7", "ic-db-w", "ic-db-r", (1, 0.5), (0, 0.5), dashed=1, label="レプリケーション", label_dy=-14)
# Dashed, because only the image pull goes there.
d.edge("e8", "svc", "grp-vpce", (1, 0.5), (0, 0.5), dashed=1)

# -------------------------------------------------------------------- badges
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-alb", "sw")
d.badge_near("b3", "3", "node-1", "sw", dx=60, dy=-60)     # inside the instance box, under its name
d.badge_near("b4", "4", "ic-db-w", "nw")
d.badge_near("b5", "5", "grp-vpce", "nw")
d.badge_near("b6", "6", "ic-nat", "ne")

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はホスト名を <b>Amazon Route 53</b> で解決し、<b>internet gateway</b> から VPC に入る。",
    "インターネット向けの <b>Application Load Balancer</b>（図中は ALB）が、リクエストを ECS サービスのタスクへ転送する。",
    "<b>Amazon ECS</b> サービスは、1a と 1c の <b>Amazon EC2</b> インスタンスにタスクを分けて動かす。"
    "片方のゾーンが止まっても、もう片方のタスクが処理を続ける。",
    "アプリケーションは <b>Amazon Aurora</b> を読み書きする。書き込みはライター（1a）に届き、"
    "障害が起きるとリーダー（1c）が昇格する。",
    "タスクの起動時に、VPC エンドポイントを通して <b>Amazon ECR</b> からコンテナイメージを取得する。",
    "それ以外のインターネット向け通信は、ゾーンごとに 1 つある <b>NAT gateway</b> から出ていく。",
], y0=36, spacing=150)

d.note("実線の横長の箱は EC2 インスタンス、それをまたぐ破線の縦長の箱は ECS サービスを表す。"
       "破線の矢印はレプリケーションとイメージの取得を表す。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
