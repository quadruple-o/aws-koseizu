"""Worked example, no VPC: a mobile-app serverless API. CloudFront -> API Gateway
(REST) -> Lambda -> DynamoDB with a Cognito user-pool authorizer, a presigned-URL
upload to S3 with a thumbnail Lambda, and an EventBridge -> SQS -> Lambda -> SNS
push-notification loop back to the device. Amazon CloudWatch sits alone in a
monitoring stage.

Copy this file for any serverless / event-driven design. The parts worth
reusing: stage boxes instead of AWS boundaries, one label position per row, a
single bus out of the client, and a grid whose pitch is the same on every row.

    python scripts/build.py examples/serverless_api.py -o /tmp/serverless_api.drawio.png

Layout grid (canvas 2030 x 1200, panel from x=1470, 560 wide = 28 % of the page)
--------------------------------------------------------------
    rows (y)                                      columns (glyph left x, pitch 230; c4 -> c5 is 270)
    160   title rule                              60    client, outside AWS Cloud (label 28 px from the page edge)
    190   AWS Cloud .. 1170                       190   bus: the client's three edges split here
    240   stage "API"        .. 640               230   left border of the images / notify stages
    690   stage "images"     .. 890               460   left border of the API stage
    940   stage "notify"     .. 1140              320   c1  S3 upload bucket / SNS
    940   stage "monitoring" .. 1140              550   c2  CloudFront / Lambda thumbnails / Lambda notify
                                                  780   c3  API Gateway + Cognito / S3 thumbnails / SQS
    icon rows (glyph top)                         1010  c4  Lambda API handler / EventBridge
    330   B   client, CloudFront, API Gateway,    1280  c5  DynamoDB / CloudWatch
              Lambda, DynamoDB  - labels ABOVE    1420  right border of the API / monitoring stages
    510   B'  Cognito - label below              1450  AWS Cloud right border; panel at 1470
    770   C   S3 -> Lambda -> S3            - labels below, badges at nw
    1020  D   SNS <- Lambda <- SQS <- EventBridge, CloudWatch - labels below

    Why the API row starts one column right of the others: the notify chain is
    four icons long and runs right to left from EventBridge, which must sit
    directly under the API Lambda for a straight drop. With one pitch on every
    row that puts SNS in c1 and the Lambda in c4, so CloudFront lands in c2.
    Row B carries its labels above so the Lambda's bottom face is free; Cognito
    then goes UNDER API Gateway (its label below, top face free for the dashed
    authorizer edge) instead of above it.

    Margins (layout.md "Margins"): the page hugs the drawing and every box hugs
    what it holds - work from the icons outwards.
    stage top      icon row - 80 (the centred label plus a nw/ne badge). Row B
                   is at +90: its two-line labels ABOVE the glyphs reach 40 px
                   up like a badge, and 90 leaves 26 px of air between two
                   lines of text rather than 16
    stage bottom   lowest label + 40 (API: Cognito's label ends at 598). The
                   notify and monitoring stages share a bottom: the notify
                   labels end at 1108 and CloudWatch's one-line label at 1089,
                   so 1140 is 32 px under the first and 51 under the second
                   (40 under the first would leave 59 under the second, lint's
                   limit); the images stage takes the same 32 px, so the two
                   stacked stages match
    stage sides    outermost label + 40 (API: CloudFront's label starts at 501,
                   DynamoDB's ends at 1370; notify: EventBridge's ends at
                   1111), or the bus lane at x=190 + 40 for the two left
                   borders at 230 (the S3 label is then 26 px in, the SNS one 50)
    stage gaps     50 px between the three stacked stages; the first gap holds
                   the upload edge's label
    c5 = 1280      the monitoring stage stands 40 px right of the notify stage's
                   1150, and CloudWatch's label needs 40 px inside it, which
                   puts the glyph at 1280 rather than 1240; DynamoDB moves with
                   it so the API and monitoring stages end together at 1420
    AWS Cloud      rule + 30 on top, 50 above the API stage (one-line label),
                   30 outside the stages at the sides and bottom, 40 from the
                   bus lane on the left
    canvas         Cloud bottom + 30 = 1200; panel_x = Cloud right + 20 = 1470;
                   560 wide keeps the panel under 28 % of a 2030 px page

    lanes
    x=190    bus vertical: client -> Cognito (turns at y=534) and -> S3 (turns at y=794)
    x=1034   Lambda API bottom face straight down into EventBridge; 114 px right of the images stage
    x=84     SNS left face -> left along y=1044 -> up into the client's bottom face
    y=665    gap between the API and images stages: the upload edge's label sits here
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

# Sized last, from the drawing: height = Cloud bottom (1170) + 30, panel_x =
# Cloud right border (1450) + 20, width = panel_x + panel_w.
d = Diagram(width=2030, height=1200, panel_x=1470, panel_w=560, plain=True)

d.title(
    "モバイルアプリ向けサーバーレス API",
    # Two lines, each at most about (rule_w - 160) px by the builder's estimate:
    # 20 px per full-width character and 11 px per Latin one, so a line full of
    # service names holds far fewer than the 58 CJK characters the box suggests.
    "Amazon Cognito で認証し、Amazon CloudFront、Amazon API Gateway 経由で AWS Lambda、"
    "Amazon DynamoDB を呼ぶ。<br>"
    "画像は署名付き URL で Amazon S3 へ直接アップロードし、注文確定は Amazon EventBridge、SQS、SNS "
    "で通知する。",
)

# ---------------------------------------------------------------- boundaries
# The only AWS boundary is AWS Cloud: a serverless design has no VPC, and the
# official serverless diagrams draw no Region box either. Everything else is a
# stage() - a functional grouping, dashed grey, label centred on the top border.
# Every box is derived from what it holds (docstring -> Margins): the Cloud
# 30 px under the rule and 30 px outside the stages, each stage 40 px past its
# outermost labels, 80 px above its icon row (90 for the label-above row B).
d.group("aws-cloud", "AWS Cloud", 150, 190, 1300, 980, C.LINE, gricon="group_aws_cloud")
d.stage("st-api", "API リクエスト経路（同期）", 460, 240, 960, 400)
d.stage("st-img", "画像アップロードとサムネイル生成", 230, 690, 690, 200)
d.stage("st-notify", "注文確定イベントの非同期通知", 230, 940, 920, 200)
d.stage("st-mon", "監視", 1190, 940, 230, 200)

# --------------------------------------------------------------------- icons
C1, C2, C3, C4, C5 = 320, 550, 780, 1010, 1280     # glyph left x, pitch 230; c5 is 270 on (docstring)
Y_B, Y_B2, Y_C, Y_D = 330, 510, 770, 1020          # glyph top y per row

# The client is the one line-art node (a generic actor, reference/icons.md).
# Label above: its bottom face takes the push-notification return path.
d.icon("ic-client", "mobile_client", "利用者<div><i>モバイルアプリ</i></div>", 60, Y_B, C.DARK,
       label_above=True)   # x=60: its 112 px label then starts 28 px from the page edge, near the title's 40

# Row B, labels above on the whole row. The Lambda needs its bottom face for
# the drop to EventBridge; giving only that icon label_above would leave the
# row looking jumbled, so the row shares one label position.
d.service("ic-cf", "cloudfront", "Amazon CloudFront", C2, Y_B, C.NETWORK, label_above=True)
d.service("ic-apigw", "api_gateway", "Amazon API Gateway<div><i>REST API（リージョン型）</i></div>",
          C3, Y_B, C.NETWORK, label_above=True)      # AWS files it under Networking & Content Delivery
d.service("ic-lambda-api", "lambda", "AWS Lambda<div><i>API ハンドラー</i></div>", C4, Y_B, C.COMPUTE,
          label_above=True)
d.service("ic-ddb", "dynamodb", "Amazon DynamoDB", C5, Y_B, C.DATABASE, label_above=True)
# Row B': Cognito directly under API Gateway, label below, so its top face
# receives the authorizer edge in a straight line and its left face the sign-in.
d.service("ic-cognito", "cognito", "Amazon Cognito<div><i>ユーザープール</i></div>", C3, Y_B2, C.SECURITY)

# Row C: a straight chain, labels below. The glyphs sit 80 px under the stage
# top so a badge at a top corner clears the centred stage label by about 17 px.
d.service("ic-s3-up", "s3", "Amazon S3<div><i>アップロード用バケット</i></div>", C1, Y_C, C.STORAGE)
d.service("ic-lambda-thumb", "lambda", "AWS Lambda<div><i>サムネイル生成</i></div>", C2, Y_C, C.COMPUTE)
d.service("ic-s3-thumb", "s3", "Amazon S3<div><i>サムネイル用バケット</i></div>", C3, Y_C, C.STORAGE)

# Row D, right to left so the loop back to the client stays short. Several
# Lambdas: repeat the lambda service icon and tell them apart by the sub-label.
d.service("ic-eb", "eventbridge", "Amazon EventBridge", C4, Y_D, C.APP_INT)
d.service("ic-sqs", "sqs", "Amazon SQS", C3, Y_D, C.APP_INT)
d.service("ic-lambda-notify", "lambda", "AWS Lambda<div><i>通知送信</i></div>", C2, Y_D, C.COMPUTE)
d.service("ic-sns", "sns", "Amazon SNS<div><i>モバイルプッシュ</i></div>", C1, Y_D, C.APP_INT)
# cloudwatch_2 is the current glyph; plain cloudwatch is the old one
d.service("ic-cw", "cloudwatch_2", "Amazon CloudWatch", C5, Y_D, C.APP_INT)

# --------------------------------------------------------------------- edges
# One bus out of the client's right face: the three edges share the segment to
# x=190 and split there. The straight branch has no waypoints; the other two
# turn at the shared x and enter their target's left face centre.
X_BUS = 190
cx, cy = d.geometry("ic-client")[0] + 24, d.geometry("ic-client")[1] + 24     # (84, 354)
d.edge("e-cf", "ic-client", "ic-cf", (1, 0.5), (0, 0.5))
d.edge("e-signin", "ic-client", "ic-cognito", (1, 0.5), (0, 0.5),
       points=[(X_BUS, cy), (X_BUS, Y_B2 + 24)])
# Path: 102 px to the bus, 440 px down it, 130 px into S3 (672 in all). The
# midpoint is on the vertical run inside the API stage's band, so slide the
# label along the path to y=665 - the gap between the two stages - then push it
# right of the vertical by half its width plus 10 px.
d.edge("e-upload", "ic-client", "ic-s3-up", (1, 0.5), (0, 0.5),
       points=[(X_BUS, cy), (X_BUS, Y_C + 24)],
       label="署名付き URL で PUT", label_along=0.23, label_dx=80, label_dy=0)

# API path, all on left / right faces
d.edge("e-apigw", "ic-cf", "ic-apigw", (1, 0.5), (0, 0.5))
d.edge("e-lambda", "ic-apigw", "ic-lambda-api", (1, 0.5), (0, 0.5))
d.edge("e-ddb", "ic-lambda-api", "ic-ddb", (1, 0.5), (0, 0.5))
# Authorizer: dashed, straight down from API Gateway into Cognito's top face.
# Label beside a vertical run: label_dx = half its width + 10.
d.edge("e-auth", "ic-apigw", "ic-cognito", (0.5, 1), (0.5, 0), dashed=1,
       label="トークンを検証", label_dx=58, label_dy=0)

# image pipeline
d.edge("e-s3ev", "ic-s3-up", "ic-lambda-thumb", (1, 0.5), (0, 0.5), label="イベント通知")
d.edge("e-thumb", "ic-lambda-thumb", "ic-s3-thumb", (1, 0.5), (0, 0.5))

# order-confirmed loop: the drop is one straight line because EventBridge sits
# in the Lambda's column; the chain then runs right to left and SNS returns to
# the client along the bottom and up the far-left lane.
d.edge("e-eb", "ic-lambda-api", "ic-eb", (0.5, 1), (0.5, 0))
d.edge("e-sqs", "ic-eb", "ic-sqs", (0, 0.5), (1, 0.5))
d.edge("e-notify", "ic-sqs", "ic-lambda-notify", (0, 0.5), (1, 0.5))
d.edge("e-sns", "ic-lambda-notify", "ic-sns", (0, 0.5), (1, 0.5))
d.edge("e-push", "ic-sns", "ic-client", (0, 0.5), (0.5, 1), points=[(cx, Y_D + 24)])

# -------------------------------------------------------------------- badges
# badge_near() keeps each badge glued to its icon. Row B's labels are above,
# so its badges take the free bottom-left corner (sw); rows with labels below
# take a top corner. Every badge is 28 px from the nearest line.
d.badge_near("b1", "1", "ic-cognito", "nw")
d.badge_near("b2", "2", "ic-cf", "sw")
d.badge_near("b3", "3", "ic-apigw", "sw")
d.badge_near("b4", "4", "ic-lambda-api", "sw")
d.badge_near("b5", "5", "ic-s3-up", "nw")
d.badge_near("b6", "6", "ic-lambda-thumb", "nw")
d.badge_near("b7", "7", "ic-eb", "ne")
d.badge_near("b8", "8", "ic-sqs", "nw")
d.badge_near("b9", "9", "ic-lambda-notify", "nw")
d.badge_near("b10", "10", "ic-sns", "nw")
d.badge_near("b11", "11", "ic-cw", "ne")

# --------------------------------------------------------------- right panel
end = d.steps([
    "利用者はモバイルアプリから <b>Amazon Cognito</b> ユーザープールにサインインし、ID トークンと"
    "アクセストークン（JWT）を受け取る。",
    "アプリは JWT を Authorization ヘッダーに付けて API を呼び出す。<b>Amazon CloudFront</b> が TLS を"
    "終端し、リージョン型の REST API エンドポイントへ転送する。",
    "<b>Amazon API Gateway</b> の Cognito オーソライザーがトークンを検証する。有効なトークンを持つ"
    "リクエストだけが後段の統合に渡される。",
    "<b>AWS Lambda</b>（API ハンドラー）が業務ロジックを実行し、<b>Amazon DynamoDB</b> のテーブルを"
    "読み書きする。",
    "画像アップロードでは、Lambda が <b>Amazon S3</b> の署名付き URL を発行して返し、アプリはその URL で"
    "アップロード用バケットに直接 PUT する。画像データは API を経由しない。",
    "アップロードを契機に S3 のイベント通知が別の <b>AWS Lambda</b> を起動する。関数はサムネイルを"
    "生成し、サムネイル用バケットに書き込む。再帰呼び出しを避けるため入出力のバケットを分ける。",
    "注文が確定すると、API ハンドラーの Lambda が <b>Amazon EventBridge</b> のイベントバスに"
    "注文確定イベントを送信する。",
    "EventBridge のルールがイベントを <b>Amazon SQS</b> のキューに配信する。キューがバッファとなり、"
    "処理に失敗したメッセージは再試行される。",
    "通知用の <b>AWS Lambda</b> が SQS からメッセージを受け取り、<b>Amazon SNS</b> に"
    "パブリッシュする。",
    "SNS がプラットフォームエンドポイント（APNs / FCM）を通じて、利用者の端末にプッシュ通知を届ける。",
    "<b>Amazon CloudWatch</b> が各サービスのメトリクスとログを集約し、エラー率やレイテンシーの"
    "アラームを上げる。",
], y0=36, spacing=100)   # 11 steps end at 1136 on a 1200 px page, so the note lands at the bottom

d.note("破線はトークン検証、実線はリクエストとイベントの流れ。", end + 4)
# No footer: the page ends 30 px under the AWS Cloud box (layout.md -> "Margins").

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
