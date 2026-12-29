"""Worked example: Amazon ECS on Fargate in detail - three services, their tasks
in two Availability Zones and the containers in one of them.

For a request that gives numbers or names of services, tasks or containers. A
request that only says "ECS" gets `multi_az_alb_ecs_aurora.py`, one service and
one task.

  * On Fargate there is no machine to draw: each service is a closed box and every
    task names its zone. One row per zone (`grid.zone`). On EC2 the instances are
    rows across the services: `eks_nodes_and_pods.py`.
  * `ContainerGrid` works out the boxes, and the page is sized from the grid below
    ("the sums"): change what is declared, not a coordinate.
  * A task is a box with its containers in it only where the request asks for the
    containers (`containers=[..]`).
  * The load balancer sends to two services: it stands between them and its line
    forks above them (`grid.above`, `grid.drop`).
  * Edges start and end on the services, "svc-<name>"; logs and image pulls are
    the cluster's.

    python scripts/build.py examples/ecs_fargate_services.py -o /tmp/ecs_fargate_services.drawio.png

Rows and columns of the page as in `eks_nodes_and_pods.py`.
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
grid.zone("1a")
grid.zone("1c")
grid.column("web", 2)                       # tasks in each zone
grid.column("api", 1, containers=["app", "log router"])
grid.column("worker", 1)
ZONES = "1a, 1c"

# -------------------------------------------------------------------- the sums
ALB_X = grid.above("web", "api")            # the load balancer's centre: between the services it sends to
DB_X = grid.below("api", 440)               # the DB cluster frame, 440 wide: under the service that uses it most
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
    "Amazon ECS (Fargate) のサービスとタスクの配置",
    "3 つのサービスのタスクを 2 つのアベイラビリティゾーンに分けて動かす。<br>"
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

grid.draw(d)                                # cluster, services, tasks, containers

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

# The queue is level with the services' side faces, so that the last one's arrow is one straight line.
Y_Q = grid.cy("worker")
d.stage("grp-vpce", "VPC エンドポイント経由", BX, Y_Q - 104, 240, 428)
d.service("ic-sqs", "sqs", "Amazon SQS<div><i>ジョブキュー</i></div>", BX + 96, Y_Q - 24, C.APP_INT)
d.service("ic-logs", "cloudwatch_2", "Amazon CloudWatch<div><i>ログ</i></div>", BX + 96, Y_Q + 92, C.APP_INT)
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", BX + 96, Y_Q + 208, C.COMPUTE)

# --------------------------------------------------------------------- edges
d.edge("e1", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e2", "ic-r53", "ic-igw", (1, 0.5), (0, 0.5))
d.edge("e3", "ic-igw", "ic-alb", (1, 0.5), (0, 0.5))
# One line out of the load balancer that forks above the two services.
d.edge("e4", "ic-alb", "svc-web", (0.5, 1), (0.5, 0), points=grid.drop(ALB_X, "web"))
d.edge("e5", "ic-alb", "svc-api", (0.5, 1), (0.5, 0), points=grid.drop(ALB_X, "api"))
d.edge("e6", "svc-web", "svc-api", (1, 0.5), (0, 0.5))
# Both services that use the database: down to its frame, joined 30 px above it.
for cid, name in (("e7", "api"), ("e8", "worker")):
    d.edge(cid, "svc-" + name, "db-cluster", (0.5, 1), (0.5, 0), points=grid.down(name, DB_X, Y_DB + 30))
d.edge("e9", "ic-db-w", "ic-db-r", (1, 0.5), (0, 0.5), dashed=1, label="レプリケーション", label_dy=-14)
# api skips a column: over the top, from 0.85 because the load balancer's arrow has the top centre.
d.edge("e10", "svc-api", "ic-sqs", (0.85, 0), (0, 0.5), points=grid.over("api", BX - 30, Y_Q, leave=0.85))
# The worker polls the queue, so its arrow points AT the queue, one head, and may share api's way in.
d.edge("e11", "svc-worker", "ic-sqs", (1, 0.5), (0, 0.5))
# Logs and image pulls: one dashed line out of the cluster that forks in the lane left of the box.
Y_OUT = Y_Q + 174
for cid, icon, y in (("e12", "ic-logs", Y_Q + 116), ("e13", "ic-ecr", Y_Q + 232)):
    d.edge(cid, "cluster", icon, grid.side(Y_OUT), (0, 0.5), dashed=1, points=[(BX - 30, Y_OUT), (BX - 30, y)])

# -------------------------------------------------------------------- badges
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-alb", "sw")
d.badge_near("b3", "3", "svc-web", "s", dy=-64)         # inside the box, under its last row
d.badge_near("b4", "4", "ic-db-w", "nw")
d.badge_near("b5", "5", "ic-sqs", "e", dy=-6)
d.badge_near("b6", "6", "ic-logs", "e", dy=-6)
d.badge_near("b7", "7", "ic-ecr", "e", dy=-6)
d.badge_near("b8", "8", "ic-nat", "ne")

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はホスト名を <b>Amazon Route 53</b> で解決し、<b>internet gateway</b> から VPC に入る。",
    "インターネット向けの <b>Application Load Balancer</b>（図中は ALB）が、パスによって web と api に振り分ける。",
    "<b>Amazon ECS</b> は各サービスのタスクを 1a と 1c に分けて <b>AWS Fargate</b> で動かす"
    "（web は 2 つずつ、api と worker は 1 つずつ）。web は api を呼ぶ。",
    "api と worker は <b>Amazon Aurora PostgreSQL</b> を読み書きする。書き込みはライター（1a）に届き、"
    "障害が起きるとリーダー（1c）が昇格する。",
    "api は時間のかかる処理を <b>Amazon SQS</b> に入れ、worker がキューから取り出して処理する。",
    "ログは <b>Amazon CloudWatch</b> に送る。api のタスクでは、ログルーターのコンテナがこれを受け持つ。",
    "タスクの起動時に <b>Amazon ECR</b> からコンテナイメージを取得する。SQS、CloudWatch、ECR へは "
    "VPC エンドポイントを通る。",
    "それ以外のインターネット向け通信は、ゾーンごとに 1 つある <b>NAT gateway</b> から出ていく。",
], y0=36, spacing=140)

d.note("タスクのラベルの 1a、1c は、そのタスクが動くアベイラビリティゾーン。"
       "破線の矢印はレプリケーション、ログの送信、イメージの取得を表す。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
