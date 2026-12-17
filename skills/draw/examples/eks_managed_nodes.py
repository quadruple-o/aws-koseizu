"""Worked example: ALB -> Pods on an Amazon EKS cluster (managed node group) ->
Aurora PostgreSQL across two Availability Zones, with the images pulled from ECR
over a VPC endpoint.

Copy this file, change the coordinates and the services. It is
`multi_az_alb_ecs_aurora.py` with the ECS service replaced by the EKS pieces,
and nothing else changed in kind: the same columns and rows, the same corridor,
the same database fork, the same endpoint box. Read that file's docstring for
the grid; this one carries what EKS adds.

The picture is the one the AWS-published reference diagrams draw for a workload
on a VPC / AZ / subnet grid: an "Amazon EKS cluster" frame INSIDE the VPC, in the
private application tier, with the nodes and their Pods in it - and no control
plane. Two things are EKS-specific, and a small model gets each of them wrong
without this example:

  * The CLUSTER is ONE `frame(.., "Amazon EKS cluster", .., C.COMPUTE, gricon="eks")`
    in the application tier, crossing both AZ borders. It is a resource of its own
    that holds several things (the nodes, the Pods), so a frame is right here. It
    is NOT an Auto Scaling group frame: the managed node group is said in the
    nodes' label and in the step text, not drawn as a second box around them.
    There is no `eks` SERVICE icon and no control plane in the picture: the
    control plane runs in an AWS-managed VPC, so it is not in this one, and the
    request does not ask for it. (When a request is about the control plane -
    API endpoint access, a private cluster, control-plane networking - or names
    it, reference/layout.md -> "EKS cluster frame" says how it is added.)
  * The NODES are EC2 instances and an instance lives in one zone, so they are
    the per-zone members: one `group(.., C.COMPUTE, gricon="group_ec2_instance_contents")`
    in each zone half, mirrored about the corridor, each holding its Pod
    (`container_1`, line art: the package has no Pod icon). No `ecs` icon.

The workload's edges leave the CLUSTER frame: the load balancer comes in at the
frame's top-face centre, the path to Aurora leaves its bottom-face centre and
forks above the writer and the reader, and the arrow to the endpoint box (the
image pull) leaves its right-face centre.

    python scripts/build.py examples/eks_managed_nodes.py -o /tmp/eks_managed_nodes.drawio.png

Layout grid (canvas 2430 x 1670, panel from x=1790)
---------------------------------------------------
    columns                                   rows
    150  AWS Cloud ..  1770                   160  title rule
    356  Region    ..  1740                   190  AWS Cloud ..  1640
    430  internet gateway, centred on the     240  Region    ..  1610
         VPC left border                      290  VPC       ..  1580
    430  VPC       ..  1400                   350  AZ boxes  ..  1550 (labels 354..392,
    490  AZ-a      ..  840                         above every tier: nothing crosses them)
    840  corridor  ..  1020  (180 px)         420  public tier row ..  760
    1020 AZ-c      ..  1370                   800  application row ..  1190
    550  tier rows ..  1310                   1230 data row        ..  1520
    730 / 1130  the zone columns: the NAT     450  ALB box 450..620, glyph row 520
         gateways and the Aurora instances    650  the NAT row;  1370 the Aurora row
    930  corridor centre: the multi-AZ icon,
         the cluster frame's top and bottom
         face centres
    1460 the endpoint box: ONE stage() box 1460..1700 x 904..1116, centred on the
         cluster frame's row (y=1010), ECR at box top + 80 (glyph x 1556)
    frame   cluster 580..1280 x 870..1150 in a tier row 550..1310 x 800..1190:
            70 px under the tier's top (clear of its two-line label), 40 px under
            the nodes, 40 px above the tier's bottom, 30 px inside its sides, so it
            crosses both AZ borders (840, 1020). One-line label "Amazon EKS
            cluster" ends ~800, inside AZ-a (..840)
    node    625..815 and 1045..1235 x 920..1110 - 190 wide, 45 px inside the frame,
            25 px clear of the AZ border, 210 px from the corridor centre either
            side. Their two-line label "Managed node / (Amazon EC2)" is 20 px under
            the frame's label; the Pod glyph is 66 px under the node's top
    wider AZ boxes  350 wide (300 in the base example): a 190 px node needs 25 px to
            the AZ border, 45 px to the frame border and 30 px to the tier border
    frame   Aurora 630..1230 x 1290..1490, as in the base example (the instances
            stand 200 px from the corridor centre)
    db path x=930: cluster frame -> writer and reader is ONE drop from the frame's
            bottom-face centre, straight down the corridor, forking 30 px above
            the instance icons (y=1340) into the top-face centre of each
    margins as in the base example: no band above the VPC, the VPC's right border
            30 px past the AZ-c box, the endpoint box 60 px right of it
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

# Sized to the drawing, last: the AWS Cloud box ends at 1770 x 1640, so the panel
# starts at 1790 and the page ends at 1670 (reference/layout.md -> "Margins").
W, H = 2430, 1670
d = Diagram(width=W, height=H, panel_x=1790, panel_w=640, plain=True)

d.title(
    "Amazon EKS による Web アプリ基盤",
    "インターネット向けの ALB、EKS クラスター上の Pod、Aurora PostgreSQL を 2 つのアベイラビリティゾーンに分散配置する。<br>"
    "コンテナイメージは VPC エンドポイント経由で ECR から取得する。",
)

# ---------------------------------------------------------------- boundaries
d.group("aws-cloud", "AWS Cloud", 150, 190, 1620, 1450, C.LINE, gricon="group_aws_cloud")
d.group("region", "ap-northeast-1", 356, 240, 1384, 1370, C.REGION, gricon="group_region", dashed=1, dash="3 1")
# 50 px under the Region's top (a one-line label band), as in the base example:
# there is nothing between the Region and the VPC, because no EKS control plane
# is drawn (it is not in this VPC).
d.group("vpc", "VPC<div>10.0.0.0/16</div>", 430, 290, 970, 1290, C.VPC, gricon="group_vpc2")

X_ROW, W_ROW = 550, 760                     # tier rows: left edge and width
Y_PUB, H_PUB = 420, 340
Y_APP, H_APP = 800, 390
Y_DB, H_DB = 1230, 290
for cid, y, h, tier in [("pub", Y_PUB, H_PUB, "public"),
                        ("app", Y_APP, H_APP, "app"),
                        ("db", Y_DB, H_DB, "data")]:
    d.subnet("sn-" + cid, X_ROW, y, W_ROW, h, tier)

# Wider than the base example's 300: a 190 px node has to stand 25 px clear of
# the AZ border, with the frame 45 px outside it and the tier 30 px outside that.
d.az("az-a", "Availability Zone<div>ap-northeast-1a</div>", 490, 350, 350, 1200)
d.az("az-c", "Availability Zone<div>ap-northeast-1c</div>", 1020, 350, 350, 1200)

# The ALB is one icon on the corridor in a grey multi_az() box, label on the top
# border (nothing crosses it), exactly as in the base example.
d.multi_az("mz-alb", 760, 450, 340, 170)

# The cluster: ONE frame with the EKS glyph in its corner, 70 px under the
# application tier's top and crossing both AZ borders. It stands where an Auto
# Scaling group frame would stand and replaces it: the managed node group is not a
# second box, it is said in the nodes' label and in the step text. One line label
# that ends before the AZ-a border at 840.
d.frame("cluster", "Amazon EKS cluster", 580, 870, 700, 280, C.COMPUTE, gricon="eks")
# The nodes: one per zone half, solid COMPUTE boxes with the EC2-contents glyph.
# 20 px under the frame's label, 45 px inside the frame, 25 px clear of the AZ
# border.
d.group("node-a", "Managed node<div>(Amazon EC2)</div>", 625, 920, 190, 190, C.COMPUTE, gricon="group_ec2_instance_contents")
d.group("node-c", "Managed node<div>(Amazon EC2)</div>", 1045, 920, 190, 190, C.COMPUTE, gricon="group_ec2_instance_contents")

d.frame("db-cluster", "Aurora DB cluster", 630, 1290, 600, 200, C.DATABASE, gricon="aurora")

# --------------------------------------------------------------------- icons
SP = 930                        # corridor centre
CX_A, CX_C = 730, 1130          # the Aurora instances and the NAT gateways
CX_NA, CX_NC = 720, 1140        # the node columns (corridor centre -/+ 210)
Y_LB, Y_NAT = 520, 650
Y_DBI = 1370
Y_IN = Y_LB

d.icon("ic-users", "users", "利用者", 30, Y_IN, C.DARK)
d.service("ic-r53", "route_53", "Amazon Route 53", 230, Y_IN, C.NETWORK)
d.icon("ic-igw", "internet_gateway", "internet<div>gateway</div>", 406, Y_IN, C.NETWORK)
d.service("ic-alb", "elastic_load_balancing", "ALB", SP - 24, Y_LB, C.NETWORK, label_pos="right")

# One Pod per node. `container_1` is line art (there is no Pod icon in the
# package). The two labels differ (the replica number), so the two Pods are not
# the look-alike pair that lint's frame-twin-icons reports. No `eks` service icon
# anywhere: the cluster is the frame above, and the control plane is not drawn.
d.icon("ic-pod-a", "container_1", "Pod<div><i>レプリカ 1</i></div>", CX_NA - 24, 986, C.COMPUTE)
d.icon("ic-pod-c", "container_1", "Pod<div><i>レプリカ 2</i></div>", CX_NC - 24, 986, C.COMPUTE)

d.icon("ic-nat-a", "nat_gateway", "NAT gateway", CX_A - 24, Y_NAT, C.NETWORK)
d.icon("ic-nat-c", "nat_gateway", "NAT gateway", CX_C - 24, Y_NAT, C.NETWORK)
d.service("ic-db-a", "aurora", "Amazon Aurora<div><i>ライターインスタンス</i></div>", CX_A - 24, Y_DBI, C.DATABASE)
d.service("ic-db-c", "aurora", "Amazon Aurora<div><i>リーダーインスタンス</i></div>", CX_C - 24, Y_DBI, C.DATABASE)

# The endpoint box holds ECR only: the nodes pull images, nothing else crosses
# it. Centred on the cluster frame's row (y=1010), so the arrow is one straight
# horizontal line; the icon 80 px under the box top, the box ending 40 px under
# ECR's two-line label.
GX, GY, GW, GH = 1460, 904, 240, 212
d.stage("grp-vpce", "VPC エンドポイント経由", GX, GY, GW, GH)
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", GX + GW // 2 - 24, GY + 80, C.COMPUTE)

# --------------------------------------------------------------------- edges
d.edge("e1", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e2", "ic-r53", "ic-igw", (1, 0.5), (0, 0.5))
d.edge("e3", "ic-igw", "ic-alb", (1, 0.5), (0, 0.5))
# The ALB's label is on the right, so its bottom face is free: ONE vertical line
# down the corridor, through the ALB's box and the public tier, into the cluster
# frame's top-face centre (the frame's label is at the left).
d.edge("e4", "ic-alb", "cluster", (0.5, 1), (0.5, 0))
# Out of the frame's bottom-face centre, down the corridor to a fork 30 px above
# the instances, then to the top-face centre of the writer and of the reader.
Y_FORK = Y_DBI - 30
d.edge("e5", "cluster", "ic-db-a", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK), (CX_A, Y_FORK)])
d.edge("e9", "cluster", "ic-db-c", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK), (CX_C, Y_FORK)])
# The image pull leaves the cluster frame's right-face centre for the one
# endpoint box: dashed, because the box holds only what pulls reach.
d.edge("e6", "cluster", "grp-vpce", (1, 0.5), (0, 0.5), dashed=1)
d.edge("e10", "ic-db-a", "ic-db-c", (1, 0.5), (0, 0.5), dashed=1, label="レプリケーション", label_dy=-22)

# -------------------------------------------------------------------- badges
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-igw", "nw")
d.badge_near("b3", "3", "ic-alb", "sw")
d.badge_near("b4", "4", "cluster", "ne", dx=-40, dy=-6)
d.badge_near("b5a", "5", "ic-pod-a", "e", dy=-4)
d.badge_near("b5c", "5", "ic-pod-c", "w", dy=-4)
d.badge_near("b6a", "6", "ic-db-a", "nw")
d.badge_near("b6c", "6", "ic-db-c", "ne")
d.badge_near("b7", "7", "db-cluster", "ne", dx=-24, dy=-8)
d.badge_near("b8a", "8", "ic-nat-a", "sw", dx=-40)
d.badge_near("b8c", "8", "ic-nat-c", "se", dx=40)
d.badge_near("b9", "9", "grp-vpce", "nw")

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はアプリケーションのホスト名を <b>Amazon Route 53</b> で解決する。ロードバランサーを指す"
    "エイリアスレコードが返る。",
    "トラフィックは <b>internet gateway</b> から VPC に入る。この経路を持つのはパブリックサブネットだけ。",
    "インターネット向けの <b>Application Load Balancer</b>（図中は ALB）が TLS を終端し、リクエストを "
    "EKS クラスターのノード上の Pod へ転送する。ロードバランサーは 1 つなのでアイコンも 1 つ、2 つのゾーンの中間に描き、"
    "灰色の破線（マルチ AZ 冗長化）でその実体が各ゾーンのパブリックサブネットに置かれることを示している。",
    "<b>Amazon EKS</b> クラスター（橙の破線の枠）は、両ゾーンのプライベートサブネット（アプリケーション層）に"
    "またがる。<b>マネージドノードグループ</b>がノード（<b>Amazon EC2</b> インスタンス）を両ゾーンに維持し、"
    "不健全なノードは入れ替わる。ノードはゾーンごとに別のインスタンスなので、ゾーンごとの枠で描いている。"
    "コントロールプレーンは AWS が管理する VPC で動き、この VPC には接続用の ENI だけが置かれるので描いていない。",
    "Kubernetes のスケジューラーが <b>Pod</b> をノードに割り当てる。Pod は 1 つのノードの中で動くので、ノードの枠の"
    "中に描いた。実際の Pod の数は Deployment の設定で決まり、図は各ノードに 1 つずつ示している。"
    "ロードバランサーからの経路もデータベースへの経路も、クラスターの枠から出入りする。",
    "Pod からの書き込みは <b>Amazon Aurora PostgreSQL</b> のクラスターエンドポイント宛に行う。このエンドポイントは"
    "常に現在のライターインスタンスへ解決される。参照系のクエリはリーダーエンドポイントから、別のゾーンにある"
    "リーダーインスタンスへ分散される。",
    "ライターとリーダーは 1 つの Aurora DB クラスター（紫の破線の枠）に属し、ストレージ層でレプリケーション"
    "する（破線の矢印）。ライターに障害が起きるとリーダーが自動的に昇格する。データ層のサブネットには"
    "インターネットへの経路がない。",
    "それ以外のインターネット向け通信は、自ゾーンのパブリックサブネットにある <b>NAT gateway</b> から "
    "<b>internet gateway</b> を経由して出ていく。ゾーンごとの別リソースなので 2 つ描いてあるが、"
    "戻りの経路は図では線にせず、配置だけを示している。",
    "ノードは Pod のコンテナイメージを <b>Amazon ECR</b> から取得する。この通信は <b>VPC エンドポイント</b>を通る"
    "（ECR はインターフェース型、イメージのレイヤーは S3 のゲートウェイ型）。インターネットにも <b>NAT gateway</b> "
    "にも出ない。クラスターの枠から枠へ 1 本の破線で示している。",
], y0=36, spacing=(H - 36 - 220) // 9)

d.note("アベイラビリティゾーンを列、階層を行にして、サブネットを縦に積んでいる。橙の破線の枠が EKS クラスターで、"
       "両ゾーンにまたがり、枠の中にゾーンごとのノード（マネージドノードグループの EC2 インスタンス）と Pod がある。"
       "コントロールプレーンは AWS が管理する VPC で動くので描いていない。"
       "ゾーンごとに実体が違うもの（ノード、NAT gateway、Aurora のライターとリーダー）だけをゾーンごとに描いている。"
       "破線の矢印はレプリケーションとイメージの取得を表す。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
