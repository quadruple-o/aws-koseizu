"""Worked example: the OVERVIEW of a large existing environment - one icon per
GROUP line of `scripts/inventory.py`, one edge per line of its Edges section.

This is what `inventory.py tests/fixtures/existing/large.tfstate` (226
resources, 111 of them could each be an icon) asks for: the ten GROUP lines
become ten icons whose sub-label carries the count (サービス ×6, 関数 ×4,
キュー ×5 ...), every other line of the Resources section is one icon of its own
(load balancer, cache, search domain, CloudFront, WAF, ACM, Route 53), the ECS
cluster is the frame around the one "Amazon ECS service ×6" icon, the Aurora
cluster is the frame around its writer and reader, and no member name is on the
page - the hand-over names them (the `# HAND-OVER:` block below). Copy this file
for any state that prints `== LARGE ENVIRONMENT`; reference/existing.md -> "When
it does not fit on one page" says which line becomes what.

The VPC is the grid of examples/multi_az_alb_ecs_aurora.py (one `subnet()` box per
tier with its zones in the label, every icon saying its own, one NAT gateway),
with four additions the overview needs:

  * the application tier holds the ECS cluster frame on the spine AND the Lambda
    group icon of the functions that run in the VPC, right of it and UNDER the
    ECS arrow to the endpoint box: no edge of that Lambda icon crosses the drop
    down the spine;
  * the data tier has a second icon row under the Aurora DB cluster frame, for the
    cache and the search domain (one icon each);
  * the box 「VPC エンドポイント経由」 holds FIVE groups and is reached by ONE
    arrow from each of the two callers;
  * the event-driven groups (EventBridge rules, the Lambda functions outside the
    VPC, SNS topics) stand in a second stage box right of the endpoint box;
  * the box 「監査とセキュリティ」 under the VPC holds GuardDuty, Security Hub,
    Config, CloudTrail and the S3 bucket the trail writes to, with ONE arrow
    CloudTrail -> S3 and no edge to the workload (reference/layout.md ->
    "Audit and security services").

    python scripts/build.py examples/existing_overview.py -o /tmp/existing_overview.drawio.png

Layout grid (canvas 2772 x 1980, panel from x=2132; plain=True crops it to the picture)
---------------------------------------------------------------------------------------
    columns                                      rows
    30   users (actor, outside the Cloud)        190   AWS Cloud ..  1950
    150  AWS Cloud ..  2112                      225   the CloudFront -> S3 lane
    230  Route 53                                260   Region    ..  1920
    397  CloudFront (glyph)                      320   ACM, above the VPC, over the spine
    528  Region    ..  2082                      408   VPC       ..  1630
    602  VPC       ..  1412, the internet        468   public tier      ..  648
         gateway centred on its left border      518   the ingress row (users .. ALB)
    672  tiers     ..  1382 (710 wide)           688   application tier ..  1083
    972  the spine                               748   ECS cluster frame ..  938 (arrow row 843)
    1442 the lane CloudFront -> S3               936   the Lambda row (centre 960)
    1472 the endpoint box ..  1712               1123  data tier        ..  1600
    1752 the bus into the Lambda outside the VPC 1183  Aurora frame ..  1393;  1263 the writer row
    1792 the event-driven box ..  2042           1453  the second row: cache, search
                                                 1690  the audit box ..  1880 (602..1582)

    tiers   710 wide, the spine 300 px from the left border (the longest label,
            "Private subnet (application)", ends 277 px in, so the spine passes
            beside it). The right 410 px hold the Lambda icon, 340 px right of the
            spine: its arrow to the Aurora cluster frame enters the frame's RIGHT
            face down the lane x=1240 (28 px from the frame, 28 from the Lambda
            label); its label ends 26 px before the tier's border. The Aurora
            frame is 480 wide so that it stands 60 px from the tier's left border
    ecs     the cluster frame 320 x 190 (60 px under the tier's top, two-line
            label), the one icon in it 60 px under its top. Every edge attaches to
            the frame: the load balancer's drop at its top centre, the arrow to
            the endpoint box at its right-face centre (1132, 843), the database
            path at its BOTTOM-face centre. The drop is ONE trunk down the spine
            with two forks: y=1233 above the writer and reader, y=1423 above the
            cache and the search domain (the trunk runs through the Aurora frame
            between the two instances, whose labels end 73 px either side of it)
    lambda  the VPC functions' group icon: top face -> up to the ECS arrow and
            along it into the endpoint box (the two arrows share their last
            segment); right face <- the queues (same row as SQS, one straight
            line); left face -> the cluster frame's right face, down the lane
    box     1472..1712 x 518..1168, centred on the ECS arrow row (y=843) so that
            the arrow is straight. Icons at box top + 80 / 184 / 288 / 418 / 522:
            S3, DynamoDB, ECR, SQS, Secrets Manager. The order serves the edges:
            S3 and DynamoDB feed the Lambda outside the VPC from the top, SQS feeds
            both Lambda groups from the bottom half (its row is the Lambda row of
            the VPC, so SQS -> Lambda is one straight line), ECR and Secrets
            Manager have no edge of their own. The gap above SQS is 130, not 104:
            the SQS -> Lambda edge leaves SQS's TOP face and turns right in it,
            because SQS's right face carries the arrowhead from SNS
    events  box 1792..2042 x 600..1053: EventBridge rules (label above, so the
            arrow to the function is one vertical line), the Lambda group, the SNS
            group, one column. S3, DynamoDB and SQS reach the Lambda group on ONE
            bus (x=1752, between the two boxes), which enters its left face
    lane    CloudFront -> S3: out of CloudFront's right face 12 px above the
            ingress line, up to y=225 (between the Cloud's label and the Region's
            border), across, down x=1442 (30 px from the VPC and the box) and
            into S3's left face

What carries over to another large environment, and what does not: the grid,
one group icon per GROUP line with its count, ONE arrow per caller to the
endpoint box, the second icon row in the data tier, the stage box for the
event-driven groups and the HAND-OVER block are the pattern. The numbers - the
order of the icons in the endpoint box, the lanes, which face an edge leaves
by (e12, e14, e18 exist as they are because of THIS picture's face conflicts)
- are recomputed for each inventory.
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

# HAND-OVER: aws_cloudwatch_event_rule x4: market-prod-order-shipped, market-prod-inventory-hourly, market-prod-sessions-nightly, market-prod-dlq-check
# aws_dynamodb_table x6: market-prod-carts, market-prod-sessions, market-prod-inventory, market-prod-order-events, market-prod-notifications, market-prod-idempotency
# aws_ecr_repository x6: market-prod-catalog, market-prod-cart, market-prod-order, market-prod-payment, market-prod-user, market-prod-admin
# aws_ecs_service x6: market-prod-catalog, market-prod-cart, market-prod-order, market-prod-payment, market-prod-user, market-prod-admin
# aws_lambda_function x8 (outside the VPC): market-prod-email-sender, market-prod-order-stream, market-prod-image-resizer, market-prod-invoice-renderer, market-prod-inventory-sync, market-prod-session-sweeper, market-prod-dlq-alarm, market-prod-log-shipper
# aws_lambda_function x4 (in aws_subnet.app): market-prod-order-worker, market-prod-payment-worker, market-prod-search-indexer, market-prod-export-builder
# aws_s3_bucket x5: market-prod-assets, market-prod-uploads, market-prod-invoices, market-prod-exports, market-prod-logs
# aws_secretsmanager_secret x2: market-prod/db, market-prod/payment-gateway
# aws_sns_topic x3: market-prod-order-placed, market-prod-payment-settled, market-prod-ops-alerts
# aws_sqs_queue x5: market-prod-orders, market-prod-payments, market-prod-emails, market-prod-search-index, market-prod-exports
# not drawn - dead-letter queues x5: market-prod-orders-dlq, market-prod-payments-dlq, market-prod-emails-dlq, market-prod-search-index-dlq, market-prod-exports-dlq
# not drawn - monitoring: aws_cloudwatch_log_group x18, aws_cloudwatch_metric_alarm x23
# not drawn - aws_cloudwatch_event_bus.main "market-prod": nothing in the overview connects to it
# edge not drawn - aws_ecs_service x6 -> aws_sns_topic x3: only market-prod-order
# edge not drawn - aws_lambda_function x4 (in aws_subnet.app) -> aws_sns_topic x3: only market-prod-payment-worker
# edge not drawn - aws_lambda_function x8 (outside the VPC) -> aws_dynamodb_table x6: only market-prod-email-sender, market-prod-inventory-sync, market-prod-session-sweeper
# edge not drawn - aws_lambda_function x4 (in aws_subnet.app) -> aws_opensearch_domain.search "market-prod-search": only market-prod-search-indexer
# edge not drawn - aws_lambda_function x8 (outside the VPC) -> aws_cloudwatch_event_bus.main "market-prod": only market-prod-order-stream
# edge not drawn - aws_lambda_function x8 (outside the VPC) -> aws_s3_bucket x5: only market-prod-image-resizer, market-prod-invoice-renderer, market-prod-log-shipper
# edge not drawn - aws_lambda_function x8 (outside the VPC) -> aws_sns_topic x3: only market-prod-dlq-alarm

# Sized to the drawing, last: the AWS Cloud box ends at 2112 x 1950, so the panel
# starts at 2132 and the page ends at 1980 (reference/layout.md -> "Margins").
# The panel is 640 px, 23 % of the page.
W, H = 2772, 1980
d = Diagram(width=W, height=H, panel_x=2132, panel_w=640, plain=True)

d.title(
    "大規模な既存環境の概要（Terraform の状態ファイルから）",
    "同じ種類のリソースは 1 つのアイコンにまとめ、副ラベルに数を書いた。線は、設定が 2 つのまとまりを結んでいるものだけを描いている。<br>"
    "S3、DynamoDB、ECR、Secrets Manager、SQS への呼び出しは VPC エンドポイントを通る。",
)

# ---------------------------------------------------------------- boundaries
# From the inside out, as in the other VPC example: every box hugs what it holds
# (reference/layout.md -> "Margins"). The spine is 300 px inside the tiers' left
# border; the tiers reach 410 px right of it for the Lambda group icon.
ZONES = "1a, 1c"
SP = 972
d.group("aws-cloud", "AWS Cloud", 150, 190, 1962, 1760, C.LINE, gricon="group_aws_cloud")
# The Region starts 30 px past CloudFront's label and ends 40 px past the event
# box. The ACM icon stands in its top band, over the spine, so the VPC starts
# 148 px under the Region's top (ACM, its label and 40 px for its arrow).
d.group("region", "ap-northeast-1", 528, 260, 1554, 1660, C.REGION, gricon="group_region", dashed=1, dash="3 1")
d.group("vpc", "VPC<div>10.60.0.0/16</div>", 602, 408, 810, 1222, C.VPC, gricon="group_vpc2")

X_ROW, W_ROW = 672, 710                     # the tiers: left edge and width
Y_PUB, H_PUB = 468, 180                     # public tier (as in the standard grid)
Y_APP, H_APP = 688, 395                     # application tier: taller, it holds the Lambda row too
Y_DB, H_DB = 1123, 477                      # data tier: the Aurora frame and a second icon row
for cid, y, h, tier in [("pub", Y_PUB, H_PUB, "public"),
                        ("app", Y_APP, H_APP, "app"),
                        ("db", Y_DB, H_DB, "data")]:
    d.subnet("sn-" + cid, X_ROW, y, W_ROW, h, tier, az=ZONES)

# The ECS cluster with its one service group icon, and the Aurora DB cluster
# around its writer and reader. 320 wide: the drop from the load balancer enters
# the cluster's top centre beside its two-line label.
d.frame("ecs-cluster", "Amazon ECS<div>cluster</div>", SP - 160, 748, 320, 190, C.COMPUTE, gricon="ecs")
d.frame("db-cluster", "Aurora DB cluster", SP - 240, 1183, 480, 210, C.DATABASE, gricon="aurora")

# The box of the services reached over VPC endpoints: centred on the ECS arrow
# row (y=843) so that the arrow is one straight line. 240 wide, 60 px right of the
# VPC border; the icons at box top + 80 / 184 / 288 / 418 / 522.
GX, GY, GW, GH = 1472, 518, 240, 650
d.stage("grp-vpce", "VPC エンドポイント経由", GX, GY, GW, GH)
# The event-driven groups: a second stage box right of it, 80 px away (the bus
# into the Lambda group runs in the gap).
EX, EY, EW, EH = 1792, 600, 250, 453
d.stage("grp-events", "イベント駆動の処理", EX, EY, EW, EH)

# The audit and security box: inside the Region, 60 px under the VPC, its left border
# on the VPC's. 200 px per icon (the labels are long), 190 px high, but 980 wide, not
# 1000: the last label (監査ログ) is narrow, and the right border stays 40 px from it.
# The Region ends 40 px under it (reference/layout.md -> "Audit and security services").
AX, AY = 602, 1690
d.stage("grp-audit", "監査とセキュリティ", AX, AY, 980, 190)

# --------------------------------------------------------------------- icons
CX_W, CX_R = SP - 130, SP + 130             # the Aurora writer and reader; the cache and the search domain
Y_IN = 518                                  # the ingress row: users .. ALB, NAT gateway
Y_ECS = 808                                 # the one icon in the ECS cluster frame (arrow row 843)
Y_LAM = 936                                 # the Lambda row = the SQS row (one straight line)
Y_DBI = 1263
Y_DB2 = 1453                                # the second data row: cache and search domain

# Outside the Region: the actor, Route 53, CloudFront with the WAF that protects it.
d.icon("ic-users", "users", "利用者", 30, Y_IN, C.DARK)
d.service("ic-r53", "route_53", "Amazon Route 53", 230, Y_IN, C.NETWORK)
d.service("ic-cf", "cloudfront", "Amazon CloudFront", 397, Y_IN, C.NETWORK)
# The WAF stands over CloudFront; its label goes above so that its bottom face
# carries the association line down to CloudFront.
d.service("ic-waf", "waf", "AWS WAF", 397, Y_IN - 130, C.SECURITY, label_above=True)
d.icon("ic-igw", "internet_gateway", "internet<div>gateway</div>", 578, Y_IN, C.NETWORK)

# ACM: regional, outside the VPC, so in the Region's top band over the spine; its
# label goes above so that the line to the load balancer drops straight from its
# bottom face into the ALB's top face.
d.service("ic-acm", "certificate_manager_3", "AWS Certificate Manager", SP - 24, 320, C.SECURITY,
          label_above=True)

d.service("ic-alb", "elastic_load_balancing", "ALB", SP - 24, Y_IN, C.NETWORK, label_pos="right", az=ZONES)
# One NAT gateway icon for both zones, with no edge on purpose (reference/layout.md
# -> "NAT gateways"): the picture shows that egress exists.
d.icon("ic-nat", "nat_gateway", "NAT gateway", SP + 176, Y_IN, C.NETWORK, az=ZONES)

# The ECS services as ONE icon with their count, in the cluster frame.
d.icon("ic-ecs", "ecs_service", "Amazon ECS service<div><i>×6</i></div>", SP - 24, Y_ECS, C.COMPUTE, az=ZONES)

# The Lambda functions that run in the VPC: right of the cluster frame, UNDER the
# ECS arrow.
X_LAM = SP + 340                            # centre
d.service("ic-lam-vpc", "lambda", "AWS Lambda<div><i>関数 ×4</i></div>", X_LAM - 24, Y_LAM, C.COMPUTE, az=ZONES)

d.service("ic-db-w", "aurora", "Amazon Aurora<div><i>ライター</i></div>", CX_W - 24, Y_DBI, C.DATABASE, az="1a")
d.service("ic-db-r", "aurora", "Amazon Aurora<div><i>リーダー</i></div>", CX_R - 24, Y_DBI, C.DATABASE, az="1c")
d.service("ic-cache", "elasticache", "Amazon ElastiCache<div><i>Valkey</i></div>", CX_W - 24, Y_DB2, C.DATABASE, az=ZONES)
d.service("ic-search", "elasticsearch_service", "Amazon OpenSearch<div>Service</div>", CX_R - 24, Y_DB2, C.NETWORK, az=ZONES)

# The endpoint box, top to bottom. S3 and DynamoDB first: they feed the Lambda
# group outside the VPC from above and S3 is where CloudFront's lane ends. SQS
# comes after ECR, with a 130 px gap above it, and Secrets Manager last.
CX_G = GX + GW // 2 - 24
Y_S3, Y_DDB, Y_ECR, Y_SQS, Y_SEC = GY + 80, GY + 184, GY + 288, GY + 418, GY + 522
d.service("ic-s3", "s3", "Amazon S3<div><i>バケット ×5</i></div>", CX_G, Y_S3, C.STORAGE)
d.service("ic-ddb", "dynamodb", "Amazon DynamoDB<div><i>テーブル ×6</i></div>", CX_G, Y_DDB, C.DATABASE)
d.service("ic-ecr", "ecr", "Amazon ECR<div><i>リポジトリ ×6</i></div>", CX_G, Y_ECR, C.COMPUTE)
d.service("ic-sqs", "sqs", "Amazon SQS<div><i>キュー ×5</i></div>", CX_G, Y_SQS, C.APP_INT)
d.service("ic-sec", "secrets_manager", "AWS Secrets Manager<div><i>シークレット ×2</i></div>", CX_G, Y_SEC, C.SECURITY)

# The event-driven column: rules (label above), the Lambda group, the SNS topics.
CX_E = EX + EW // 2 - 24
Y_RULE, Y_LOUT, Y_SNS = 691, 808, Y_LAM
d.service("ic-rules", "eventbridge", "Amazon EventBridge<div><i>ルール ×4</i></div>", CX_E, Y_RULE, C.APP_INT,
          label_above=True)
d.service("ic-lam-out", "lambda", "AWS Lambda<div><i>関数 ×8</i></div>", CX_E, Y_LOUT, C.COMPUTE)
d.service("ic-sns", "sns", "Amazon SNS<div><i>トピック ×3</i></div>", CX_E, Y_SNS, C.APP_INT)

# The audit box, left to right: the first icon centred 100 px in, the glyphs 80 px
# under the box's top. The bucket is the trail's log bucket, so it stands here and
# not in the endpoint box.
Y_AUD = AY + 80
X_AUD = [AX + 100 - 24 + 200 * i for i in range(5)]
d.service("ic-gd", "guardduty", "Amazon GuardDuty", X_AUD[0], Y_AUD, C.SECURITY)
d.service("ic-sh", "security_hub", "AWS Security Hub", X_AUD[1], Y_AUD, C.SECURITY)
d.service("ic-cfg", "config", "AWS Config", X_AUD[2], Y_AUD, C.APP_INT)
d.service("ic-ct", "cloudtrail", "AWS CloudTrail", X_AUD[3], Y_AUD, C.APP_INT)
d.service("ic-s3-log", "s3", "Amazon S3<div><i>監査ログ</i></div>", X_AUD[4], Y_AUD, C.STORAGE)

# --------------------------------------------------------------------- edges
CY_ECS = 843                                # the ECS arrow and the box's left-border centre
CY_LAM = Y_LAM + 24                         # 960: the SQS row
# The way in, on the ingress row: one straight line from the actor to the ALB.
d.edge("e1", "ic-users", "ic-r53", (1, 0.5), (0, 0.5))
d.edge("e2", "ic-r53", "ic-cf", (1, 0.5), (0, 0.5))
d.edge("e3", "ic-cf", "ic-igw", (1, 0.5), (0, 0.5))
d.edge("e4", "ic-igw", "ic-alb", (1, 0.5), (0, 0.5))
# Associations: no arrowhead. The WAF's bottom face to CloudFront's top face;
# ACM's bottom face down the spine into the load balancer's top face.
d.edge("e5", "ic-waf", "ic-cf", (0.5, 1), (0.5, 0), arrows="none")
d.edge("e6", "ic-acm", "ic-alb", (0.5, 1), (0.5, 0), arrows="none")
# The services are one icon in the cluster frame; every edge of the ECS group
# starts or ends on the FRAME (its label is the icon's, under the glyph).
d.edge("e7", "ic-alb", "ecs-cluster", (0.5, 1), (0.5, 0))

# The application -> data path: ONE trunk down the spine from the cluster frame's
# bottom-face centre, with a fork 30 px above the writer and reader and a second
# one 30 px above the cache and the search domain.
Y_FORK1, Y_FORK2 = Y_DBI - 30, Y_DB2 - 30
d.edge("e8", "ecs-cluster", "ic-db-w", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK1), (CX_W, Y_FORK1)])
d.edge("e9", "ecs-cluster", "ic-db-r", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK1), (CX_R, Y_FORK1)])
d.edge("e10", "ecs-cluster", "ic-cache", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK2), (CX_W, Y_FORK2)])
d.edge("e11", "ecs-cluster", "ic-search", (0.5, 1), (0.5, 0), points=[(SP, Y_FORK2), (CX_R, Y_FORK2)])
# The VPC functions reach the cluster frame's right face: left out of the icon,
# down a lane between the Aurora frame and the icon's label, left into the frame.
# A lane only because the Lambda's bottom face carries its label.
X_LANE = SP + 268
d.edge("e12", "ic-lam-vpc", "db-cluster", (0, 0.5), (1, 0.5),
       points=[(X_LANE, CY_LAM), (X_LANE, 1183 + 105)])

# ONE arrow from each caller to the endpoint box's left-border centre. The
# Lambda arrow leaves its top face, goes up to the ECS line and joins it: the
# last segment is shared. Each caller normally sends its own arrow (layout.md);
# this one joins because the Lambda's right face carries the arrowhead from SQS.
# In another picture, give the second caller its own straight arrow if a face is free.
d.edge("e13", "ecs-cluster", "grp-vpce", (1, 0.5), (0, 0.5))
d.edge("e14", "ic-lam-vpc", "grp-vpce", (0.5, 0), (0, 0.5), points=[(X_LAM, CY_ECS)])

# CloudFront -> S3: a tail 12 px above the ingress line, up past the Region's
# label band, across the top and down the lane between the VPC and the box.
X_UP, Y_LANE, X_DOWN = 481, 225, GX - 30
d.edge("e15", "ic-cf", "ic-s3", (1, 0.25), (0, 0.5),
       points=[(X_UP, Y_IN + 12), (X_UP, Y_LANE), (X_DOWN, Y_LANE), (X_DOWN, Y_S3 + 24)])

# Event-driven edges. SNS -> SQS and SQS -> the VPC functions are straight lines
# on the SQS row; S3, DynamoDB and SQS reach the Lambda group outside the VPC on
# one bus (x=1752) that enters its left face.
X_BUS = GX + GW + 40
d.edge("e16", "ic-sns", "ic-sqs", (0, 0.5), (1, 0.5))
d.edge("e17", "ic-sqs", "ic-lam-vpc", (0, 0.5), (1, 0.5))
d.edge("e18", "ic-sqs", "ic-lam-out", (0.5, 0), (0, 0.5),
       points=[(CX_G + 24, Y_SQS - 21), (X_BUS, Y_SQS - 21), (X_BUS, Y_LOUT + 24)])
d.edge("e19", "ic-s3", "ic-lam-out", (1, 0.5), (0, 0.5), points=[(X_BUS, Y_S3 + 24), (X_BUS, Y_LOUT + 24)])
d.edge("e20", "ic-ddb", "ic-lam-out", (1, 0.5), (0, 0.5), points=[(X_BUS, Y_DDB + 24), (X_BUS, Y_LOUT + 24)])
d.edge("e21", "ic-rules", "ic-lam-out", (0.5, 1), (0.5, 0))

# The one edge inside the audit box: the trail's log delivery, straight, face centre
# to face centre. No edge joins the box to the workload.
d.edge("e22", "ic-ct", "ic-s3-log", (1, 0.5), (0, 0.5))

# -------------------------------------------------------------------- badges
d.badge_near("b1", "1", "ic-r53", "nw")
d.badge_near("b2", "2", "ic-cf", "nw")
d.badge_near("b3", "3", "ic-alb", "sw")
d.badge_near("b4", "4", "ecs-cluster", "ne", dx=-12)
d.badge_near("b5", "5", "ic-lam-vpc", "ne", dx=-12)
# The endpoint box's badge belongs on its "nw" corner (layout.md); here the lane
# from CloudFront to S3 runs down past that corner, so it is on "ne".
d.badge_near("b6", "6", "grp-vpce", "ne")
d.badge_near("b7", "7", "ic-lam-out", "ne")
d.badge_near("b8", "8", "ic-sns", "e", dy=-14)
d.badge_near("b9", "9", "ic-nat", "ne")

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はホスト名を <b>Amazon Route 53</b> で解決し、<b>Amazon CloudFront</b> に着く。配信には"
    "<b>AWS WAF</b> が付いている。",
    "CloudFront のオリジンは 2 つ。静的アセットは <b>Amazon S3</b>、動的な処理は <b>internet gateway</b> から"
    "ロードバランサーへ入る。",
    "インターネット向けの <b>ALB</b> が TLS を終端する。証明書は <b>AWS Certificate Manager</b> のもの。"
    "ALB は <b>Amazon ECS</b> クラスターの 6 つのサービスへ転送する。",
    "ECS のサービスは、<b>Amazon Aurora</b> のクラスター（ライターとリーダー）、<b>Amazon ElastiCache</b>、"
    "<b>Amazon OpenSearch Service</b> を使う。",
    "VPC 内の <b>AWS Lambda</b> 関数（4 つ）も Aurora のクラスターを使う。",
    "ECS は S3、DynamoDB、ECR、Secrets Manager、SQS を、VPC 内の Lambda は S3、DynamoDB、Secrets Manager を "
    "<b>VPC エンドポイント</b>経由で呼ぶ。5 つは 1 つの破線の枠にまとめ、呼び出し元から枠へ矢印を 1 本ずつ引いている。",
    "VPC の外では、<b>Amazon S3</b>、<b>Amazon DynamoDB</b>、<b>Amazon SQS</b>、<b>Amazon EventBridge</b> の"
    "ルールが 8 つの Lambda 関数を起動する。",
    "<b>Amazon SNS</b> のトピックは SQS のキューへ配信し、キューは VPC 内の Lambda 関数も起動する。",
    "<b>NAT gateway</b> はゾーンごとに 1 つ。VPC から外への通信の出口で、図では 1 つのアイコンにまとめ、線にしていない。",
], y0=36, spacing=(H - 36 - 220) // 9)

d.note("これは大規模な環境の概要図で、サービスごとのまとまりを 1 つのアイコンにしている。まとまりの中身、"
       "描いていない線（一部のリソースだけに当てはまるもの）、削ったリソースは、引き渡し文に書いてある。"
       "設定から読んだものであって、通信の実績ではない。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
