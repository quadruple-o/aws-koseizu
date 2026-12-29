"""Worked example: ALB -> Pods on an Amazon EKS cluster (managed node group) ->
Aurora PostgreSQL in two Availability Zones, with the images pulled from ECR
over a VPC endpoint.

It is `multi_az_alb_ecs_aurora.py` with the levels of ECS replaced by those of
EKS; read that file's docstring for the grid, the zones in the labels and the
database fork. What EKS adds:

  * Cluster > Node > Pod: the "Amazon EKS cluster" `frame()` (gricon `eks`) in
    the application tier, ONE solid Node box in it (`group()` with
    `group_ec2_instance_contents`), the Pod (`container_1`, line art: the
    package has no Pod icon) in that. The Node box says the zones for itself and
    for the Pod: "(2AZ)". The managed node group is said in the Node's label and
    in the step text, not drawn as another frame. A request that gives numbers or
    names of nodes, Pods or Deployments gets `eks_nodes_and_pods.py` instead.
  * No `eks` service icon and no control plane: it runs in a VPC that AWS
    manages. A request about the control plane is reference/layout.md -> "ECS and
    EKS".
  * Every edge starts or ends on the CLUSTER frame: the ALB at its top centre,
    the database path at its bottom centre, the image pull at its right centre.

    python scripts/build.py examples/eks_managed_nodes.py -o /tmp/eks_managed_nodes.drawio.png

Layout grid (canvas 2080 x 1395, panel from x=1520)
---------------------------------------------------
    columns as in multi_az_alb_ecs_aurora.py  rows
    150  AWS Cloud ..  1500                   350  public tier      ..  530
    356  Region    ..  1470                   570  application tier ..  920
    430  VPC       ..  1130                   960  data tier        .. 1275
    500  tiers     ..  1100                   400  ingress row
    800  the spine                            750  the Pod;  1100  the Aurora row
    cluster  600..1000 x 630..890, 60 px under the tier's top
    node     655..945 x 690..860, 60 px under the cluster's top, 30 px over its
             bottom. No edge ends on it, so its label may run past the spine
    endpoint box  1190..1430 x 654..866, centred on the cluster (y=760)
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

W, H = 2080, 1395
d = Diagram(width=W, height=H, panel_x=1520, panel_w=560, plain=True)

d.title(
    "Amazon EKS による Web アプリ基盤",
    "インターネット向けの ALB、EKS クラスター上の Pod、Aurora PostgreSQL を 2 つのアベイラビリティゾーンで動かす。<br>"
    "コンテナイメージは VPC エンドポイント経由で ECR から取得する。",
)

# ---------------------------------------------------------------- boundaries
d.group("aws-cloud", "AWS Cloud", 150, 190, 1350, 1175, C.LINE, gricon="group_aws_cloud")
d.group("region", "ap-northeast-1", 356, 240, 1114, 1095, C.REGION, gricon="group_region", dashed=1, dash="3 1")
d.group("vpc", "VPC<div>10.0.0.0/16</div>", 430, 290, 700, 1015, C.VPC, gricon="group_vpc2")

ZONES = "1a, 1c"
X_ROW, W_ROW = 500, 600                     # the tiers: left edge and width
d.subnet("sn-pub", X_ROW, 350, W_ROW, 180, "public", az=ZONES)
d.subnet("sn-app", X_ROW, 570, W_ROW, 350, "app", az=ZONES)
d.subnet("sn-db", X_ROW, 960, W_ROW, 315, "data", az=ZONES)

# The levels of EKS, outside in. The nodes are EC2 instances in both zones; they
# have the same role, so they are ONE box that says "(2AZ)".
SP = 800                                    # the spine, the tiers' centre
d.frame("cluster", "Amazon EKS<div>cluster</div>", SP - 200, 630, 400, 260, C.COMPUTE, gricon="eks")
d.group("node", "Managed node<div>Amazon EC2</div>", SP - 145, 690, 290, 170, C.COMPUTE,
        gricon="group_ec2_instance_contents", az=ZONES)
d.frame("db-cluster", "Aurora DB cluster", SP - 220, 1020, 440, 225, C.DATABASE, gricon="aurora")

# --------------------------------------------------------------------- icons
Y_IN, Y_POD, Y_DBI = 400, 750, 1100
CX_W, CX_R = SP - 120, SP + 120             # the Aurora writer and reader

d.icon("ic-users", "users", "利用者", 30, Y_IN, C.DARK)
d.service("ic-r53", "route_53", "Amazon Route 53", 230, Y_IN, C.NETWORK)
# Centred ON the VPC border (430); its label crosses the border on purpose.
d.icon("ic-igw", "internet_gateway", "internet<div>gateway</div>", 406, Y_IN, C.NETWORK)
d.service("ic-alb", "elastic_load_balancing", "ALB", SP - 24, Y_IN, C.NETWORK, label_pos="right", az=ZONES)
d.icon("ic-nat", "nat_gateway", "NAT gateway", 976, Y_IN, C.NETWORK, az=ZONES)

# The Node box around it says the zones, so the Pod does not.
d.icon("ic-pod", "container_1", "Pod<div><i>Web アプリ</i></div>", SP - 24, Y_POD, C.COMPUTE)

d.service("ic-db-w", "aurora", "Amazon Aurora<div><i>ライター</i></div>", CX_W - 24, Y_DBI, C.DATABASE, az="1a")
d.service("ic-db-r", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", CX_R - 24, Y_DBI, C.DATABASE, az="1c")

# The endpoint box holds ECR only: the nodes pull images, nothing else leaves the
# VPC this way. Centred on the cluster frame's row (y=760).
GX, GY, GW, GH = 1190, 654, 240, 212
d.stage("grp-vpce", "VPC エンドポイント経由", GX, GY, GW, GH)
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", GX + GW // 2 - 24, GY + 80, C.COMPUTE)

# --------------------------------------------------------------------- edges
d.edge("e1", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e2", "ic-r53", "ic-igw", (1, 0.5), (0, 0.5))
d.edge("e3", "ic-igw", "ic-alb", (1, 0.5), (0, 0.5))
d.edge("e4", "ic-alb", "cluster", (0.5, 1), (0.5, 0))
# Out of the cluster frame's bottom centre to a fork 30 px above the instances.
Y_FORK = Y_DBI - 30
d.edge("e5", "cluster", "ic-db-w", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK), (CX_W, Y_FORK)])
d.edge("e6", "cluster", "ic-db-r", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK), (CX_R, Y_FORK)])
d.edge("e7", "ic-db-w", "ic-db-r", (1, 0.5), (0, 0.5), dashed=1, label="レプリケーション", label_dy=-14)
# The image pull: dashed, because the box holds only what pulls reach.
d.edge("e8", "cluster", "grp-vpce", (1, 0.5), (0, 0.5), dashed=1)

# -------------------------------------------------------------------- badges
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-igw", "nw")
d.badge_near("b3", "3", "ic-alb", "sw")
# Between the node box and the cluster frame: inside the node box it would read as the Pod's badge.
d.badge_near("b4", "4", "node", "ne", dx=6, dy=40)
d.badge_near("b5", "5", "ic-pod", "e", dx=20)
d.badge_near("b6", "6", "ic-db-w", "nw")
d.badge_near("b7", "7", "ic-db-r", "ne")
d.badge_near("b8", "8", "ic-nat", "ne")
d.badge_near("b9", "9", "grp-vpce", "nw")

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はアプリケーションのホスト名を <b>Amazon Route 53</b> で解決する。ロードバランサーを指す"
    "エイリアスレコードが返る。",
    "トラフィックは <b>internet gateway</b> から VPC に入る。この経路を持つのはパブリックサブネットだけ。",
    "インターネット向けの <b>Application Load Balancer</b>（図中は ALB）が TLS を終端し、リクエストを "
    "EKS クラスターの Pod へ転送する。",
    "<b>Amazon EKS</b> クラスターの<b>マネージドノードグループ</b>が、ノード（<b>Amazon EC2</b>）を 1a と 1c に"
    "維持し、不健全なノードを入れ替える。コントロールプレーンは AWS が管理する VPC で動くので描いていない。",
    "Kubernetes のスケジューラーが <b>Pod</b> を両ゾーンのノードに割り当てる。Pod の数は Deployment の設定で"
    "決まり、図では 1 つにまとめている。",
    "書き込みは <b>Amazon Aurora PostgreSQL</b> のクラスターエンドポイント宛に行い、現在のライター"
    "インスタンス（1a）に届く。データ層のサブネットにはインターネットへの経路がない。",
    "参照系のクエリはリーダーエンドポイントからリーダーインスタンス（1c）へ送る。ライターに障害が起きると"
    "リーダーが自動的に昇格する。",
    "それ以外のインターネット向け通信は、自ゾーンの <b>NAT gateway</b> から <b>internet gateway</b> を経由して"
    "出ていく。NAT gateway はゾーンごとに 1 つあり、図では 1 つのアイコンにまとめている。",
    "ノードはコンテナイメージを <b>Amazon ECR</b> から <b>VPC エンドポイント</b>経由で取得する"
    "（ECR はインターフェース型、イメージのレイヤーは S3 のゲートウェイ型）。",
], y0=36, spacing=(H - 36 - 170) // 9)

d.note("サブネットのラベルはアベイラビリティゾーンの名前（1a は ap-northeast-1a）、アイコンと箱の (2AZ) は"
       "動いているゾーンの数。役割が同じものは 1 つにまとめ、役割が違うもの（ライターとリーダー）は"
       "分けている。破線の矢印はレプリケーションとイメージの取得を表す。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
