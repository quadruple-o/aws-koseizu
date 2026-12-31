"""Showcase: a production e-commerce platform with a warm-standby DR Region.

Amazon Route 53 (failover routing) -> Amazon CloudFront (AWS WAF) -> ALB -> an
Amazon EKS cluster -> Aurora in ap-northeast-1, with an asynchronous order path
(SQS -> Lambda -> DynamoDB) and the VPC-endpoint group beside the VPC; a smaller
copy of the same VPC in ap-northeast-3 that Route 53 fails over to, fed by the
Aurora Global Database.

    python skills/draw/scripts/build.py docs/showcase/global_commerce.py -o docs/showcase/global_commerce.drawio.png

Both VPCs are the grid of `examples/eks_managed_nodes.py` (600 px tiers, EKS
cluster > Node > Pod, rows at the same y in both Regions) - translated, not
reflected: the Regions are side by side, the Route 53 failover comes down the gap
into the standby internet gateway's left face, and the Aurora Global Database
edge runs along the data row from the primary writer to the standby's reader
icon. The standby's readers have one role, so they are ONE icon "3a, 3c" with no
DB cluster frame.

Layout grid (canvas 3618 x 1455, panel from x=2798)
---------------------------------------------------
    rows
    160   title rule;  190 AWS Cloud ..1425;  260 the failover lane (forks off the trunk
          right of CloudFront at x=504 -> over both Regions -> down the gap);  310 Regions ..1395
    360   VPCs ..1365;  420 public tier ..600;  640 application tier ..990;  1030 data tier ..1335
    470   ingress row: users, Route 53, CloudFront, internet gateway, ALB, NAT gateway (face centres 494)
    700   EKS cluster frame ..960;  760 Node ..930;  820 the Pod
    1090  Aurora DB cluster frame ..1305;  1140 fork;  1170 the Aurora row (face centres 1194)

    columns
    30    users;  150 AWS Cloud;  240 Route 53;  420 CloudFront (AWS WAF above it)
    530   Region 1 ..1684;  604 VPC ..1304 (the internet gateway centred on its border)
    674   tiers ..1274 (600 wide);  974 the spine: ALB, cluster, Pod;  1150 NAT gateway
    1344  lane to the async chain, 40 px outside the VPC;  1384..1644 the two stage boxes
    1684 .. 1944  gap (260): the Aurora Global Database label, centred on 1814
    1904  failover lane, 40 px outside Region 3
    1944  Region 3 ..2748;  2018 VPC ..2718 (= the primary's grid + 1414);  2088 tiers;  2388 spine
    2778  AWS Cloud right;  2798 panel

    stage boxes: the async chain 360..660 (three icons at 76 px), the endpoint group
    700..1116; its arrow leaves the cluster frame at (1, 0.8), y=908, so it is straight
"""

from awsdiagram import C, Diagram

W, H = 3618, 1455
d = Diagram(width=W, height=H, panel_x=2798, panel_w=820, plain=False)

d.title(
    "グローバル EC プラットフォーム（ウォームスタンバイ DR 付き）",
    "東京リージョン（ap-northeast-1）の Amazon EKS と Aurora で EC サイトを動かし、Amazon Route 53 のフェイルオーバーで"
    "大阪リージョン（ap-northeast-3）のウォームスタンバイへ切り替える。<br>"
    "データは Aurora Global Database で複製し、注文イベントは SQS、Lambda、DynamoDB で非同期に処理する。",
    rule_w=2738,
)

# ---------------------------------------------------------------- boundaries
d.group("aws-cloud", "AWS Cloud", 150, 190, 2628, 1235, C.LINE, gricon="group_aws_cloud")

R1_X, R1_W = 530, 1154
R3_X, R3_W = 1944, 804
d.group("region-1", "ap-northeast-1 (primary)", R1_X, 310, R1_W, 1085, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")
d.group("region-3", "ap-northeast-3 (standby)", R3_X, 310, R3_W, 1085, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")

# One grid, two VPCs: every x of the standby is the primary's plus DX.
V1 = 604                                    # primary VPC left border (the internet gateway's centre)
V3 = 2018
DX = V3 - V1
VPC_W = 700
d.group("vpc-1", "VPC<div>10.0.0.0/16</div>", V1, 360, VPC_W, 1005, C.VPC, gricon="group_vpc2")
d.group("vpc-3", "VPC<div>10.1.0.0/16</div>", V3, 360, VPC_W, 1005, C.VPC, gricon="group_vpc2")

# (region id, VPC left x, zones)
VPCS = [("1", V1, "1a, 1c"), ("3", V3, "3a, 3c")]

for r, vx, zones in VPCS:
    sp = vx + 370                           # the spine: the tiers' centre
    d.subnet("sn-pub-" + r, vx + 70, 420, 600, 180, "public", az=zones)
    d.subnet("sn-app-" + r, vx + 70, 640, 600, 350, "app", az=zones)
    d.subnet("sn-db-" + r, vx + 70, 1030, 600, 305, "data", az=zones)
    # EKS: cluster > Node > Pod. The nodes are EC2 instances in both zones with the same role, so ONE Node box.
    d.frame("cluster-" + r, "Amazon EKS<div>cluster</div>", sp - 200, 700, 400, 260, C.COMPUTE, gricon="eks")
    d.group("node-" + r, "Managed node<div>Amazon EC2</div>", sp - 145, 760, 290, 170, C.COMPUTE,
            gricon="group_ec2_instance_contents", az=zones)

# Only the primary has a DB cluster frame: the standby's readers are ONE icon.
SP1, SP3 = V1 + 370, V3 + 370
d.frame("db-cluster-1", "Aurora DB cluster", SP1 - 220, 1090, 440, 215, C.DATABASE, gricon="aurora")

# Primary only: the asynchronous chain on top, the endpoint group under it, in the band right of the VPC
# (80 px from its border: the lane to the chain runs 40 px outside it, 40 px before the boxes).
GX, GW = V1 + VPC_W + 80, 260
AY, AH = 360, 300                           # the async stage starts at the VPC's top
GY, GH = 700, 416                           # the endpoint group: centred on the cluster's exit at (1, 0.8), y=908
d.stage("grp-async", "注文イベントの非同期処理", GX, AY, GW, AH)
d.stage("grp-vpce", "VPC エンドポイント経由", GX, GY, GW, GH)

# --------------------------------------------------------------------- icons
Y_IN = 470                                  # ingress row (face centres 494): also the ALB's and the NAT gateway's
Y_POD, Y_DBI = 820, 1170

# Outside the Regions, inside the Cloud: Route 53, CloudFront and AWS WAF. The users stay outside.
d.icon("ic-users", "users", "利用者", 30, Y_IN, C.DARK)
d.service("ic-r53", "route_53", "Amazon Route 53<div><i>フェイルオーバー</i></div>", 240, Y_IN, C.NETWORK)
d.service("ic-cf", "cloudfront", "Amazon<div>CloudFront</div>", 420, Y_IN, C.NETWORK)
# The WAF label goes above its glyph: the bottom face carries the association edge to CloudFront and a
# label to the right would cross the Region border.
d.service("ic-waf", "waf", "AWS WAF", 420, Y_IN - 130, C.SECURITY, label_above=True)

for r, vx, zones in VPCS:
    sp = vx + 370
    d.icon("ic-igw-" + r, "internet_gateway", "internet<div>gateway</div>", vx - 24, Y_IN, C.NETWORK)
    # ALB on the spine, label to the right so the bottom face is free for the straight drop.
    d.service("ic-alb-" + r, "elastic_load_balancing", "ALB", sp - 24, Y_IN, C.NETWORK, label_pos="right", az=zones)
    # One NAT gateway for both zones, without an edge (reference/layout.md -> "NAT gateways").
    d.icon("ic-nat-" + r, "nat_gateway", "NAT gateway", sp + 176, Y_IN, C.NETWORK, az=zones)
    # The Node box says the zones, so the Pod does not.
    d.icon("ic-pod-" + r, "container_1", "Pod<div><i>EC アプリ</i></div>", sp - 24, Y_POD, C.COMPUTE)

# Aurora: a writer (right, nearest the gap) and a reader in the primary; ONE reader icon in the standby.
d.service("ic-db-w", "aurora", "Amazon Aurora<div><i>ライター</i></div>", SP1 + 120 - 24, Y_DBI, C.DATABASE, az="1a")
d.service("ic-db-r", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", SP1 - 120 - 24, Y_DBI, C.DATABASE, az="1c")
d.service("ic-db-s", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", SP3 - 24, Y_DBI, C.DATABASE, az="3a, 3c")

# The endpoint group (ECR, S3, Secrets Manager) and the asynchronous chain.
CXG = GX + GW // 2 - 24
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", CXG, GY + 80, C.COMPUTE)
d.service("ic-s3", "s3", "Amazon S3<div><i>静的アセット</i></div>", CXG, GY + 184, C.STORAGE)
d.service("ic-secrets", "secrets_manager", "AWS Secrets Manager<div><i>DB 認証情報</i></div>", CXG, GY + 288, C.SECURITY)
# The chain flows down, so the labels go to the right of the glyphs: the bottom faces stay free.
CX_A = GX + 30
d.service("ic-sqs", "sqs", "Amazon SQS<div><i>注文イベント</i></div>", CX_A, AY + 66, C.APP_INT, label_pos="right")
d.service("ic-lambda", "lambda", "AWS Lambda<div><i>注文処理</i></div>", CX_A, AY + 146, C.COMPUTE, label_pos="right")
d.service("ic-ddb", "dynamodb", "Amazon DynamoDB<div><i>注文データ</i></div>", CX_A, AY + 226, C.DATABASE, label_pos="right")

# --------------------------------------------------------------------- edges
d.edge("e-users", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e-r53-cf", "ic-r53", "ic-cf", (1, 0.5), (0, 0.5))
d.edge("e-waf-cf", "ic-waf", "ic-cf", (0.5, 1), (0.5, 0), arrows="none")
d.edge("e-cf-igw", "ic-cf", "ic-igw-1", (1, 0.5), (0, 0.5))

# Failover: CloudFront's origin is a Route 53 failover record, so the standby is reached THROUGH CloudFront and
# AWS WAF. The path forks off the trunk between CloudFront and the internet gateway, runs over both Regions and
# down the gap into the standby internet gateway. label_dx puts the label in the middle of the run over the Regions.
LANE_Y, LANE_X = 260, R3_X - 40
FORK_X = 504
d.edge("e-failover", "ic-cf", "ic-igw-3", (1, 0.5), (0, 0.5),
       points=[(FORK_X, LANE_Y), (LANE_X, LANE_Y), (LANE_X, Y_IN + 24)], dashed=1,
       label="フェイルオーバー時", label_dx=-15)

for r, vx, zones in VPCS:
    d.edge("e-igw-alb-" + r, "ic-igw-" + r, "ic-alb-" + r, (1, 0.5), (0, 0.5))
    d.edge("e-alb-cluster-" + r, "ic-alb-" + r, "cluster-" + r, (0.5, 1), (0.5, 0))

# The path to Aurora: one drop from the cluster frame's bottom face; in the primary a fork 30 px above the
# instances, in the standby a straight line into the one icon.
Y_FORK = Y_DBI - 30
d.edge("e-cluster-db-w", "cluster-1", "ic-db-w", (0.5, 1), (0.5, 0), points=[(SP1, Y_FORK), (SP1 + 120, Y_FORK)])
d.edge("e-cluster-db-r", "cluster-1", "ic-db-r", (0.5, 1), (0.5, 0), points=[(SP1, Y_FORK), (SP1 - 120, Y_FORK)])
d.edge("e-cluster-db-s", "cluster-3", "ic-db-s", (0.5, 1), (0.5, 0))
# Replication inside the primary cluster (writer -> reader), and the Global Database edge to the standby's icon.
d.edge("e-db-repl", "ic-db-w", "ic-db-r", (0, 0.5), (1, 0.5), dashed=1, label="レプリケーション", label_dy=-22)
# Aurora Global Database replicates cluster to cluster: out of the writer's right face (the writer -> reader
# edge uses its left face), straight along the Aurora row into the standby icon's left face. The label is
# centred on the gap.
GAP_X = (R1_X + R1_W + R3_X) // 2
mid = (SP1 + 120 + 24 + SP3 - 24) // 2
d.edge("e-gdb", "ic-db-w", "ic-db-s", (1, 0.5), (0, 0.5), dashed=1, label="Aurora Global Database",
       label_dx=GAP_X - mid)

# The image pull and the calls to S3 / Secrets Manager: ONE arrow to the endpoint group, solid because the box
# holds services the application calls. It leaves the cluster frame at (1, 0.8) so that it is straight.
d.edge("e-vpce", "cluster-1", "grp-vpce", (1, 0.8), (0, 0.5))
# The order event: out of the cluster frame's right face (above the endpoint arrow), up the lane
# 40 px outside the VPC, into the first icon of the asynchronous chain.
LANE_A = V1 + VPC_W + 40
d.edge("e-async", "cluster-1", "ic-sqs", (1, 0.15), (0, 0.5),
       points=[(LANE_A, 700 + 39), (LANE_A, AY + 66 + 24)], dashed=1)
d.edge("e-sqs-lambda", "ic-sqs", "ic-lambda", (0.5, 1), (0.5, 0), dashed=1)
d.edge("e-lambda-ddb", "ic-lambda", "ic-ddb", (0.5, 1), (0.5, 0))

# -------------------------------------------------------------------- badges
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-cf", "nw")
d.badge_near("b3", "3", "ic-waf", "w")
d.badge_near("b4", "4", "ic-alb-1", "sw")
d.badge_near("b5", "5", "cluster-1", "ne", dx=-40, dy=-6)
d.badge_near("b5p", "5", "ic-pod-1", "e", dy=-4)
d.badge_near("b6w", "6", "ic-db-w", "ne")
d.badge_near("b6r", "6", "ic-db-r", "nw")
d.badge_near("b7", "7", "ic-nat-1", "ne")
d.badge_near("b8", "8", "grp-vpce", "sw")
d.badge_near("b9", "9", "grp-async", "nw")
# on the Aurora Global Database edge, above its label in the gap between the Regions
d.badge("b10", "10", GAP_X - 18, Y_DBI - 56)
d.badge_near("b10s", "10", "ic-db-s", "ne")
d.badge_near("b11a", "11", "ic-alb-3", "sw")
d.badge("b11b", "11", 1098, 212)

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はホスト名を <b>Amazon Route 53</b> で解決し、<b>Amazon CloudFront</b> に届く。",
    "<b>Amazon CloudFront</b> がエッジで静的コンテンツをキャッシュし、動的なリクエストをオリジンの ALB へ転送する。"
    "オリジンの名前は Route 53 のフェイルオーバーレコードで、平常時は東京の ALB に解決される。",
    "<b>AWS WAF</b> の Web ACL を CloudFront に関連付け、不正なリクエストをエッジで遮断する。",
    "トラフィックは <b>internet gateway</b> から VPC に入り、インターネット向けのロードバランサー（図中は ALB）が "
    "TLS を終端する。ALB は 1 つのアイコンで、1a と 1c のパブリックサブネットに実体がある。",
    "ALB は <b>Amazon EKS</b> クラスター（橙の破線の枠）の Pod へ転送する。<b>マネージドノードグループ</b>が 1a と 1c に"
    "ノード（<b>Amazon EC2</b>）を維持する。コントロールプレーンは AWS 管理の VPC にあるので描いていない。",
    "Pod は書き込みを <b>Amazon Aurora PostgreSQL</b> のライター（1a）へ、参照をリーダー（1c）へ送る。2 つは 1 つの "
    "Aurora DB クラスター（紫の破線の枠）に属し、ストレージ層で複製される。",
    "<b>NAT gateway</b> から <b>internet gateway</b> を経由して、インターネット向けの外向き通信が出ていく。"
    "NAT gateway はゾーンごとに 1 つあり、図では 1 つのアイコンにまとめている。戻りの経路は線にせず、配置だけを示している。",
    "<b>Amazon ECR</b> からのイメージ取得、<b>Amazon S3</b> と <b>AWS Secrets Manager</b> の呼び出しは "
    "<b>VPC エンドポイント</b>を通る。まとめて 1 つの枠に入れ、クラスターからは矢印 1 本で示している。",
    "Pod は注文イベントを <b>Amazon SQS</b> に送る。<b>AWS Lambda</b> がキューから取り出して処理し、結果を "
    "<b>Amazon DynamoDB</b> に書く。応答を待たない非同期の経路なので破線で示している。",
    "東京のライターから、大阪のセカンダリクラスターへ <b>Aurora Global Database</b> がストレージ層で非同期に"
    "複製する。セカンダリクラスターは読み取り専用で、3a と 3c のリーダーを 1 つのアイコンにまとめている。",
    "東京のヘルスチェックが失敗すると、<b>Route 53</b> はオリジンの名前を大阪の ALB に解決し、CloudFront と WAF を"
    "通ったリクエストが大阪に届く。平常時は最小台数の EKS を拡張し、セカンダリクラスターをプライマリに昇格させる。",
], y0=36, spacing=(H - 36 - 220) // 11)

d.note("サブネットのラベルはアベイラビリティゾーンの名前、アイコンの (2AZ) は動いているゾーンの数。"
       "同じ役割のもの（ALB、NAT gateway、Pod、大阪のリーダー）は 1 つにまとめ、役割が違うもの（東京のライターと"
       "リーダー）は分けた。大阪リージョンは同じ構成のスタンバイで、VPC エンドポイントと非同期処理（SQS、Lambda、"
       "DynamoDB）は東京側だけに描き、大阪側は省略した。"
       "破線の矢印はレプリケーション、非同期の呼び出し、フェイルオーバー時にだけ使う経路を表す。",
       end + 4)

d.save()
