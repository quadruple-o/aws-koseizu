"""Showcase: a production e-commerce platform with a warm-standby DR Region.

Amazon Route 53 (failover routing) -> Amazon CloudFront (AWS WAF) -> ALB -> an
Amazon EKS cluster -> Aurora in ap-northeast-1, with an asynchronous order path
(SQS -> Lambda -> DynamoDB) and the VPC-endpoint group beside the VPC; a smaller
copy of the same VPC in ap-northeast-3 that Route 53 fails over to, fed by the
Aurora Global Database.

    python skills/draw/scripts/build.py docs/showcase/global_commerce.py -o docs/showcase/global_commerce.drawio.png

Both VPCs are the grid of `examples/eks_managed_nodes.py` (350 px AZ boxes, a
180 px corridor, 970 px VPC, rows at the same y in both Regions) - translated,
not reflected: the Regions are side by side, the Route 53 failover comes down the
gap into the standby internet gateway's left face, and the Aurora Global Database
edge runs along the data row from the primary writer (right zone, nearest the gap)
to the standby's left-zone reader.

Layout grid (canvas 4158 x 1740, panel from x=3338)
---------------------------------------------------
    rows
    160   title rule;  190 AWS Cloud ..1710;  260 the failover lane (forks off the trunk
          right of CloudFront at x=504 -> over both Regions -> down the gap);  310 Regions ..1680;  360 VPCs ..1650
    420   AZ boxes ..1620;  490 public tier ..830;  870 application tier ..1260;
          1300 data tier ..1590
    590   ingress row: users, Route 53, CloudFront, internet gateway, ALB (face centres 614)
    720   NAT gateways;  940..1220 EKS cluster frame (centre y 1080: the endpoint box's
          centre);  1360..1560 Aurora frame, instances at 1440 (face centres 1464), fork 1410

    columns
    30    users;  150 AWS Cloud;  240 Route 53;  420 CloudFront (AWS WAF above it);
    580   primary internet gateway, centred on the VPC border 604
    530   Region 1 ..1954;  604 VPC ..1574;  664 AZ-1c ..1014;  1014 corridor ..1194;
          1194 AZ-1a ..1544;  1104 corridor centre (spine);  zone columns 904 / 1304
    1574  VPC right;  1614 lane to the async chain;  1654..1914 the two stage boxes
    1954 .. 2214  gap (260): the Aurora Global Database label, centred on 2084
    2174  failover lane, 40 px outside Region 3
    2214  Region 3 ..3288;  2288 VPC ..3258 (= the primary's grid + 1684);  2264 internet gateway
"""

from awsdiagram import C, Diagram

W, H = 4158, 1740
d = Diagram(width=W, height=H, panel_x=3338, panel_w=820, plain=False)

d.title(
    "グローバル EC プラットフォーム（ウォームスタンバイ DR 付き）",
    "東京リージョン（ap-northeast-1）の Amazon EKS と Aurora で EC サイトを動かし、Amazon Route 53 のフェイルオーバーで"
    "大阪リージョン（ap-northeast-3）のウォームスタンバイへ切り替える。<br>"
    "データは Aurora Global Database で複製し、注文イベントは SQS、Lambda、DynamoDB で非同期に処理する。",
    rule_w=3278,
)

# ---------------------------------------------------------------- boundaries
d.group("aws-cloud", "AWS Cloud", 150, 190, 3168, 1520, C.LINE, gricon="group_aws_cloud")

R1_X, R1_W = 530, 1424
R3_X, R3_W = 2214, 1074
d.group("region-1", "ap-northeast-1 (primary)", R1_X, 310, R1_W, 1370, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")
d.group("region-3", "ap-northeast-3 (standby)", R3_X, 310, R3_W, 1370, C.REGION,
        gricon="group_region", dashed=1, dash="3 1")

# One grid, two VPCs: every x of the standby is the primary's plus DX.
V1 = 604                                    # primary VPC left border (the internet gateway's centre)
V3 = 2288
DX = V3 - V1
VPC_W = 970
d.group("vpc-1", "VPC<div>10.0.0.0/16</div>", V1, 360, VPC_W, 1290, C.VPC, gricon="group_vpc2")
d.group("vpc-3", "VPC<div>10.1.0.0/16</div>", V3, 360, VPC_W, 1290, C.VPC, gricon="group_vpc2")

Y_PUB, H_PUB = 490, 340
Y_APP, H_APP = 870, 390
Y_DB, H_DB = 1300, 290
AZ_Y, AZ_H = 420, 1200

# (region id, VPC left x, AZ names left -> right)
VPCS = [("1", V1, ("1c", "1a")), ("3", V3, ("3a", "3c"))]

for r, vx, azs in VPCS:
    for cid, y, h, tier in [("pub", Y_PUB, H_PUB, "public"), ("app", Y_APP, H_APP, "app"),
                            ("db", Y_DB, H_DB, "data")]:
        d.subnet("sn-%s-%s" % (cid, r), vx + 120, y, 760, h, tier)
    d.az("az-" + azs[0], "Availability Zone<div>ap-northeast-%s</div>" % azs[0], vx + 60, AZ_Y, 350, AZ_H)
    d.az("az-" + azs[1], "Availability Zone<div>ap-northeast-%s</div>" % azs[1], vx + 590, AZ_Y, 350, AZ_H)
    sp = vx + 500                           # corridor centre
    d.multi_az("mz-alb-" + r, sp - 170, 520, 340, 170)
    d.frame("cluster-" + r, "Amazon EKS cluster", sp - 350, 940, 700, 280, C.COMPUTE, gricon="eks")
    d.group("node-l-" + r, "Managed node<div>(Amazon EC2)</div>", sp - 305, 990, 190, 190, C.COMPUTE,
            gricon="group_ec2_instance_contents")
    d.group("node-r-" + r, "Managed node<div>(Amazon EC2)</div>", sp + 115, 990, 190, 190, C.COMPUTE,
            gricon="group_ec2_instance_contents")
    d.frame("db-cluster-" + r, "Aurora DB cluster", sp - 300, 1360, 600, 200, C.DATABASE, gricon="aurora")

# Primary only: the endpoint group and the asynchronous chain, in the band right of the
# VPC (80 px from its border: the lane to the chain runs 40 px outside it, 40 px before the boxes).
GX, GW = V1 + VPC_W + 80, 260
GY, GH = 869, 422                           # centred on the cluster frame's row (y=1080)
AY, AH = 482, 347                           # the async stage ends 40 px above the endpoint box
d.stage("grp-async", "注文イベントの非同期処理", GX, AY, GW, AH)
d.stage("grp-vpce", "VPC エンドポイント経由", GX, GY, GW, GH)

# --------------------------------------------------------------------- icons
Y_IN = 590                                  # ingress row (face centres 614), the ALB's row
Y_NAT, Y_POD, Y_DBI = 720, 1056, 1440

# Outside the Regions, inside the Cloud: Route 53, CloudFront and AWS WAF. The users stay outside.
d.icon("ic-users", "users", "利用者", 30, Y_IN, C.DARK)
d.service("ic-r53", "route_53", "Amazon Route 53<div><i>フェイルオーバー</i></div>", 240, Y_IN, C.NETWORK)
d.service("ic-cf", "cloudfront", "Amazon<div>CloudFront</div>", 420, Y_IN, C.NETWORK)
# The WAF label goes above its glyph: the bottom face carries the association edge to CloudFront and a
# label to the right would cross the Region border.
d.service("ic-waf", "waf", "AWS WAF", 420, 460, C.SECURITY, label_above=True)

for r, vx, azs in VPCS:
    sp = vx + 500
    d.icon("ic-igw-" + r, "internet_gateway", "internet<div>gateway</div>", vx - 24, Y_IN, C.NETWORK)
    # ALB on the corridor, label to the right so the bottom face is free for the straight drop.
    d.service("ic-alb-" + r, "elastic_load_balancing", "ALB", sp - 24, Y_IN, C.NETWORK, label_pos="right")
    d.icon("ic-nat-l-" + r, "nat_gateway", "NAT gateway", sp - 224, Y_NAT, C.NETWORK)
    d.icon("ic-nat-r-" + r, "nat_gateway", "NAT gateway", sp + 176, Y_NAT, C.NETWORK)
    n = "1" if r == "1" else "3"
    d.icon("ic-pod-l-" + r, "container_1", "Pod<div><i>レプリカ 1</i></div>", sp - 234, Y_POD, C.COMPUTE)
    d.icon("ic-pod-r-" + r, "container_1", "Pod<div><i>レプリカ 2</i></div>", sp + 186, Y_POD, C.COMPUTE)

# Aurora: a writer (right zone, nearest the gap) and a reader in the primary; two readers in the standby.
d.service("ic-db-w-1", "aurora", "Amazon Aurora<div><i>ライターインスタンス</i></div>", V1 + 500 + 176, Y_DBI, C.DATABASE)
d.service("ic-db-r-1", "aurora", "Amazon Aurora<div><i>リーダーインスタンス</i></div>", V1 + 500 - 224, Y_DBI, C.DATABASE)
d.service("ic-db-a-3", "aurora", "Amazon Aurora<div><i>リーダー（3a）</i></div>", V3 + 500 - 224, Y_DBI, C.DATABASE)
d.service("ic-db-c-3", "aurora", "Amazon Aurora<div><i>リーダー（3c）</i></div>", V3 + 500 + 176, Y_DBI, C.DATABASE)

# The endpoint group (ECR, S3, Secrets Manager) and the asynchronous chain.
CXG = GX + GW // 2 - 24
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", CXG, GY + 80, C.COMPUTE)
d.service("ic-s3", "s3", "Amazon S3<div><i>静的アセット</i></div>", CXG, GY + 184, C.STORAGE)
d.service("ic-secrets", "secrets_manager", "AWS Secrets Manager<div><i>DB 認証情報</i></div>", CXG, GY + 288, C.SECURITY)
# The chain flows down, so the labels go to the right of the glyphs: the bottom faces stay free.
CX_A = GX + 30
d.service("ic-sqs", "sqs", "Amazon SQS<div><i>注文イベント</i></div>", CX_A, AY + 80, C.APP_INT, label_pos="right")
d.service("ic-lambda", "lambda", "AWS Lambda<div><i>注文処理</i></div>", CX_A, AY + 176, C.COMPUTE, label_pos="right")
d.service("ic-ddb", "dynamodb", "Amazon DynamoDB<div><i>注文データ</i></div>", CX_A, AY + 272, C.DATABASE, label_pos="right")

# --------------------------------------------------------------------- edges
d.edge("e-users", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e-r53-cf", "ic-r53", "ic-cf", (1, 0.5), (0, 0.5))
d.edge("e-waf-cf", "ic-waf", "ic-cf", (0.5, 1), (0.5, 0), arrows="none")
d.edge("e-cf-igw", "ic-cf", "ic-igw-1", (1, 0.5), (0, 0.5))

# Failover: CloudFront's origin is a Route 53 failover record, so the standby is reached THROUGH CloudFront and
# AWS WAF. The path forks off the trunk between CloudFront and the internet gateway, runs over both Regions and
# down the gap into the standby internet gateway.
LANE_Y, LANE_X = 260, R3_X - 40
FORK_X = 504
d.edge("e-failover", "ic-cf", "ic-igw-3", (1, 0.5), (0, 0.5),
       points=[(FORK_X, LANE_Y), (LANE_X, LANE_Y), (LANE_X, Y_IN + 24)], dashed=1,
       label="フェイルオーバー時", label_dx=1500 - 1276)

for r, vx, azs in VPCS:
    sp = vx + 500
    d.edge("e-igw-alb-" + r, "ic-igw-" + r, "ic-alb-" + r, (1, 0.5), (0, 0.5))
    d.edge("e-alb-cluster-" + r, "ic-alb-" + r, "cluster-" + r, (0.5, 1), (0.5, 0))

# The path to Aurora: one drop from the cluster frame's bottom face, a fork 30 px above the instances.
Y_FORK = Y_DBI - 30
for r, vx, targets in [("1", V1, ["w", "r"]), ("3", V3, ["a", "c"])]:
    sp = vx + 500
    for t in targets:
        cx = sp + 200 if t in ("w", "c") else sp - 200
        d.edge("e-cluster-db-%s%s" % (t, r), "cluster-" + r, "ic-db-%s-%s" % (t, r), (0.5, 1), (0.5, 0),
               points=[(sp, Y_FORK), (cx, Y_FORK)])
# Replication inside the primary cluster (writer -> reader), and the Global Database edge to the standby.
d.edge("e-db-repl", "ic-db-w-1", "ic-db-r-1", (0, 0.5), (1, 0.5), dashed=1, label="レプリケーション", label_dy=-22)
sp1, sp3 = V1 + 500, V3 + 500
# Aurora Global Database replicates cluster to cluster: from the primary cluster frame's right-face
# centre to the standby frame's left-face centre, so it never leaves the writer's right face (the
# writer -> reader edge uses its left face, and the two would read as one line through the icon).
mid = ((sp1 + 300) + (sp3 - 300)) // 2
d.edge("e-gdb", "db-cluster-1", "db-cluster-3", (1, 0.5), (0, 0.5), dashed=1, label="Aurora Global Database",
       label_dx=(R1_X + R1_W + R3_X) // 2 - mid)

# The image pull and the calls to S3 / Secrets Manager: ONE arrow to the endpoint group, solid because the box
# holds services the application calls.
d.edge("e-vpce", "cluster-1", "grp-vpce", (1, 0.5), (0, 0.5))
# The order event: out of the cluster frame's right face (above the endpoint arrow), up the lane
# 40 px outside the VPC, into the first icon of the asynchronous chain.
LANE_A = V1 + VPC_W + 40
d.edge("e-async", "cluster-1", "ic-sqs", (1, 0.15), (0, 0.5),
       points=[(LANE_A, 940 + 42), (LANE_A, AY + 80 + 24)], dashed=1)
d.edge("e-sqs-lambda", "ic-sqs", "ic-lambda", (0.5, 1), (0.5, 0), dashed=1)
d.edge("e-lambda-ddb", "ic-lambda", "ic-ddb", (0.5, 1), (0.5, 0))

# -------------------------------------------------------------------- badges
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-cf", "nw")
d.badge_near("b3", "3", "ic-waf", "w")
d.badge_near("b4", "4", "ic-alb-1", "sw")
d.badge_near("b5", "5", "cluster-1", "ne", dx=-40, dy=-6)
d.badge_near("b5l", "5", "ic-pod-l-1", "e", dy=-4)
d.badge_near("b5r", "5", "ic-pod-r-1", "w", dy=-4)
d.badge_near("b6w", "6", "ic-db-w-1", "ne")
d.badge_near("b6r", "6", "ic-db-r-1", "nw")
d.badge_near("b7l", "7", "ic-nat-l-1", "sw", dx=-40)
d.badge_near("b7r", "7", "ic-nat-r-1", "se", dx=40)
d.badge_near("b8", "8", "grp-vpce", "sw")
d.badge_near("b9", "9", "grp-async", "nw")
# on the Aurora Global Database edge, above its label in the gap between the Regions
d.badge("b10", "10", (R1_X + R1_W + R3_X) // 2 - 18, 1384)
d.badge_near("b11a", "11", "ic-alb-3", "sw")
d.badge("b11b", "11", 1394, 212)

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はホスト名を <b>Amazon Route 53</b> で解決し、<b>Amazon CloudFront</b> に届く。",
    "<b>Amazon CloudFront</b> がエッジで静的コンテンツをキャッシュし、動的なリクエストをオリジンの ALB へ転送する。"
    "オリジンの名前は Route 53 のフェイルオーバーレコードで、平常時は東京の ALB に解決される。",
    "<b>AWS WAF</b> の Web ACL を CloudFront に関連付け、不正なリクエストをエッジで遮断する。",
    "トラフィックは <b>internet gateway</b> から VPC に入り、インターネット向けのロードバランサー（図中は ALB）が "
    "TLS を終端する。ALB は 1 つで、灰色の破線は両ゾーンに実体があることを表す。",
    "ALB は <b>Amazon EKS</b> クラスター（橙の破線の枠）の Pod へ転送する。<b>マネージドノードグループ</b>が両ゾーンに"
    "ノード（<b>Amazon EC2</b>）を維持する。コントロールプレーンは AWS 管理の VPC にあるので描いていない。",
    "Pod は書き込みを <b>Amazon Aurora PostgreSQL</b> のライターへ、参照をリーダーへ送る。2 つは 1 つの Aurora DB "
    "クラスター（紫の破線の枠）に属し、ストレージ層で複製される。",
    "ゾーンごとの <b>NAT gateway</b> から <b>internet gateway</b> を経由して、インターネット向けの外向き通信が出ていく。"
    "戻りの経路は線にせず、配置だけを示している。",
    "<b>Amazon ECR</b> からのイメージ取得、<b>Amazon S3</b> と <b>AWS Secrets Manager</b> の呼び出しは "
    "<b>VPC エンドポイント</b>を通る。まとめて 1 つの枠に入れ、クラスターからは矢印 1 本で示している。",
    "Pod は注文イベントを <b>Amazon SQS</b> に送る。<b>AWS Lambda</b> がキューから取り出して処理し、結果を "
    "<b>Amazon DynamoDB</b> に書く。応答を待たない非同期の経路なので破線で示している。",
    "東京のライターから、大阪のセカンダリクラスターへ <b>Aurora Global Database</b> がストレージ層で非同期に"
    "複製する。セカンダリクラスターは読み取り専用で、各ゾーンにリーダーを持つ。",
    "東京のヘルスチェックが失敗すると、<b>Route 53</b> はオリジンの名前を大阪の ALB に解決し、CloudFront と WAF を"
    "通ったリクエストが大阪に届く。平常時は最小台数の EKS を拡張し、セカンダリクラスターをプライマリに昇格させる。",
], y0=36, spacing=(H - 36 - 220) // 11)

d.note("アベイラビリティゾーンを列、階層を行にして、サブネットを縦に積んでいる。大阪リージョンは同じ構成のスタンバイで、"
       "VPC エンドポイントと非同期処理（SQS、Lambda、DynamoDB）は東京側だけに描き、大阪側は省略した。"
       "破線の矢印はレプリケーション、非同期の呼び出し、フェイルオーバー時にだけ使う経路を表す。",
       end + 4)

d.save()
