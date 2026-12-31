"""Worked example: Amazon EKS in detail - two nodes, three Deployments and their
Pods - behind an ALB, with Amazon SQS and ECR over VPC endpoints.

For a request that gives numbers or names of nodes, node groups, Pods or
Deployments. A request that only says "EKS" gets `eks_managed_nodes.py`, one Node
box and one Pod.

  * The nodes are solid ROWS, one per zone. The Deployments are dashed COLUMNS
    across them, because a Deployment runs on several nodes and a node runs Pods
    of several Deployments. A Pod stands where the two cross.
  * `ContainerGrid` works out all of it from the nodes and the columns, and the
    page is sized from the grid below ("the sums"): change what is declared, not
    a coordinate. For ECS on EC2 start from `ecs_on_ec2.py`.
  * Only what the request gives is written: the instance type, the Pods per node.
  * The columns stand in the order of the calls: the one behind the load balancer
    first, the one that talks to the queue last. A call to the next column is one
    straight arrow; one that skips a column goes over the top (`grid.over`).
  * Edges start and end on the columns, "dep-<name>"; the image pull is the
    cluster's.

    python scripts/build.py examples/eks_nodes_and_pods.py -o /tmp/eks_nodes_and_pods.drawio.png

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
grid = ContainerGrid("eks", 540, 630)       # the cluster frame's top-left corner
grid.node_group()                           # "Managed node group"; leave it out when nobody names one
grid.node("Node 1", "1a", "m7i.large")
grid.node("Node 2", "1c", "m7i.large")
grid.column("frontend", 1)                  # Pods on each node
grid.column("api", 2)
grid.column("worker", 1)
ZONES = "1a, 1c"

# -------------------------------------------------------------------- the sums
ALB_X = grid.above("frontend")              # the load balancer's centre: over the column it sends to
DB_X = grid.below("api", 440)               # the DB cluster frame, 440 wide: under the column that uses it most
X_ROW = 500
# The tiers end 40 px past the cluster, or further out where ALB and NAT gateway or the database need it.
W_ROW = max(grid.right + 40, ALB_X + 290, DB_X + 220 + 30) - X_ROW
Y_DB = grid.bottom + 30 + 40                # the data tier's top; the application tier ends 40 px above it
VPC_R, VPC_B = X_ROW + W_ROW + 30, Y_DB + 315 + 30
BX = VPC_R + 60                             # the endpoint box, 240 wide
CLOUD_R, CLOUD_B = BX + 240 + 40 + 30, VPC_B + 30 + 30
W, H = CLOUD_R + 20 + 600, CLOUD_B + 30

d = Diagram(width=W, height=H, panel_x=CLOUD_R + 20, panel_w=600, plain=True)
d.title(
    "Amazon EKS のノードと Pod の配置",
    "2 台のノードに 3 つの Deployment の Pod を分けて置き、片方のゾーンが止まっても処理を続ける。<br>"
    "時間のかかる処理は Amazon SQS を挟んで worker に渡す。",
)

# ---------------------------------------------------------------- boundaries
d.group("aws-cloud", "AWS Cloud", 150, 190, CLOUD_R - 150, CLOUD_B - 190, C.LINE, gricon="group_aws_cloud")
d.group("region", "ap-northeast-1", 356, 240, CLOUD_R - 30 - 356, CLOUD_B - 30 - 240, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")
d.group("vpc", "VPC<div>10.0.0.0/16</div>", 430, 290, VPC_R - 430, VPC_B - 290, C.VPC, gricon="group_vpc2")
d.subnet("sn-pub", X_ROW, 350, W_ROW, 180, "public", az=ZONES)
d.subnet("sn-app", X_ROW, 570, W_ROW, grid.bottom + 30 - 570, "app", az=ZONES)
d.subnet("sn-db", X_ROW, Y_DB, W_ROW, 315, "data", az=ZONES)

grid.draw(d)                                # cluster, node group, nodes, Deployments, Pods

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

# The queue is level with the columns' side faces, so that the last column's arrow is one straight line.
Y_Q = grid.cy("worker")
d.stage("grp-vpce", "VPC エンドポイント経由", BX, Y_Q - 104, 240, 338)
d.service("ic-sqs", "sqs", "Amazon SQS<div><i>ジョブキュー</i></div>", BX + 96, Y_Q - 24, C.APP_INT)
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", BX + 96, Y_Q + 122, C.COMPUTE)

# --------------------------------------------------------------------- edges
d.edge("e1", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e2", "ic-r53", "ic-igw", (1, 0.5), (0, 0.5))
d.edge("e3", "ic-igw", "ic-alb", (1, 0.5), (0, 0.5))
d.edge("e4", "ic-alb", "dep-frontend", (0.5, 1), (0.5, 0), points=grid.drop(ALB_X, "frontend"))
d.edge("e5", "dep-frontend", "dep-api", (1, 0.5), (0, 0.5))
# Both columns that use the database: down to its frame, joined 30 px above it.
for cid, name in (("e6", "api"), ("e7", "worker")):
    d.edge(cid, "dep-" + name, "db-cluster", (0.5, 1), (0.5, 0), points=grid.down(name, DB_X, Y_DB + 30))
d.edge("e8", "ic-db-w", "ic-db-r", (1, 0.5), (0, 0.5), dashed=1, label="レプリケーション", label_dy=-14)
# api skips a column: over the top and down the lane left of the endpoint box, into the worker's line.
d.edge("e9", "dep-api", "ic-sqs", (0.5, 0), (0, 0.5), points=grid.over("api", BX - 30, Y_Q))
# The worker polls the queue, so its arrow points AT the queue, one head, and may share api's way in.
d.edge("e10", "dep-worker", "ic-sqs", (1, 0.5), (0, 0.5))
# The nodes pull the images: from the cluster frame, level with the icon.
d.edge("e11", "cluster", "ic-ecr", grid.side(Y_Q + 146), (0, 0.5), dashed=1)

# -------------------------------------------------------------------- badges
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-alb", "sw")
d.badge_near("b3", "3", "dep-api", "s", dy=-66)         # inside the column, under its last row
d.badge_near("b4", "4", "ic-db-w", "nw")
d.badge_near("b5", "5", "ic-sqs", "e", dy=-6)
d.badge_near("b6", "6", "ic-ecr", "e", dy=-6)
d.badge_near("b7", "7", "ic-nat", "ne")

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はホスト名を <b>Amazon Route 53</b> で解決し、<b>internet gateway</b> から VPC に入る。",
    "インターネット向けの <b>Application Load Balancer</b>（図中は ALB）が、リクエストを frontend の Pod へ転送する。",
    "frontend は api を呼ぶ。<b>Amazon EKS</b> は各 Deployment の Pod を 1a と 1c のノードに分けて置く"
    "（ノード 1 台に frontend 1、api 2、worker 1）。",
    "api と worker は <b>Amazon Aurora PostgreSQL</b> を読み書きする。書き込みはライター（1a）に届き、"
    "障害が起きるとリーダー（1c）が昇格する。",
    "api は時間のかかる処理を <b>Amazon SQS</b> に入れ、worker がキューから取り出して処理する。",
    "ノードはコンテナイメージを <b>Amazon ECR</b> から取得する。SQS と ECR へは VPC エンドポイントを通る。",
    "それ以外のインターネット向け通信は、ゾーンごとに 1 つある <b>NAT gateway</b> から出ていく。",
], y0=36, spacing=150)

d.note("実線の横長の箱はノード、破線の縦長の箱は Deployment を表し、Pod は 2 つが交わるところにある。"
       "破線の矢印はレプリケーションとイメージの取得を表す。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
