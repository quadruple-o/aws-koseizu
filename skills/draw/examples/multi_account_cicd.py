"""Worked example: three AWS accounts. A Tooling account runs the pipeline
(GitHub -> CodePipeline -> CodeBuild -> ECR, images encrypted with KMS) and
deploys across accounts into a Development account and a Production account,
each holding one VPC (internet gateway -> ALB -> ECS on Fargate in two
Availability Zones). CodePipeline assumes an IAM role in each workload account;
each ECS service pulls its image from the Tooling account's ECR.

Copy this file for any several-accounts diagram. The parts worth reusing are
the account-in-account nesting (Cloud > account > Region > VPC), the tooling
band across the top with two dashed buses dropping into the accounts, and the
two identical workload accounts side by side.

  * Each workload VPC has two tiers (public, private), one `subnet()` box each
    with its zones in the label; the ALB and the task icon say "(2AZ)". ECS
    shows its levels (cluster > service > task), and every edge starts or ends
    on the SERVICE frame: requests at the top, the image pull at the right, the
    deploy edge at the left (reference/layout.md -> "ECS and EKS", "Services
    outside the VPC").
  * The IAM role stands in the ACCOUNT's band above the Region (IAM is global).
    Its deploy edge runs down a lane in the account's left band, outside the
    Region, and turns right into the service frame; the image pull comes down a
    lane between the VPC and the Region's right border.

    python scripts/build.py examples/multi_account_cicd.py -o /tmp/multi_account_cicd.drawio.png

Layout grid (canvas 2410 x 1606, panel from x=1850). Every number below is derived
in the constant block under the imports; change the inputs there, not the outputs.
--------------------------------------------------------------------------
    rows                                          columns
    160  title rule                                 300  AWS Cloud .. 1830
    190  AWS Cloud .. 1576                          330  Tooling account .. 1800, as wide as the two
    240  Tooling account .. 528                          workload accounts; its Region 360 .. 1770
    380  tooling icon row (labels above)            447 .. 1634  CodePipeline / CodeBuild / ECR / KMS at one
    568  image-pull bus;  598  AssumeRole bus            395 px pitch, 40 px inside the Region's borders
    638  workload accounts .. 1546                  330 / 1080  Development / Production account, 720 wide
    698  IAM role row;  766  the deploy run          370  deploy lane (40 px from the account border and the
    796  Region .. 1516                                   Region's); the role stands at 580
    846  VPC .. 1486 (igw centred on its top)       410  Region .. 1020;  440  VPC .. 960, 30 px round the tiers
    906  public tier .. 1046                        470  tiers .. 930 (460 wide), spine 700
   1086  private tier .. 1456                       980  pull lane, 20 px from the VPC, 40 px inside the Region
   1146  cluster .. 1426;  1206  service .. 1396
   1301  the service's side faces: deploy and pull
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

# ---------------------------------------------------------------- the grid
# Derived from the inside out (reference/layout.md -> "Margins"): tiers and
# lanes first, then every box 30 px around what it holds (50 px under a
# one-line label on top), then the canvas.
GAP = 30                          # box-in-box at the sides and the bottom; between sibling boxes
TOP = 50                          # under a one-line box label (Cloud, account, Region)

# Workload account, horizontal.
CLOUD_X0 = 300                    # the developer and GitHub stand left of it
ACCT_X0 = CLOUD_X0 + GAP
X_LANE_D = ACCT_X0 + 40           # deploy lane: in the account's left band, 40 px from its border
REGION_X0 = X_LANE_D + 40         # and 40 px from the Region's, as the pull lane is on the right
X_ROLE = ACCT_X0 + 250            # the role's drop comes in right of the account's label (ends ~230 px in)
VPC_X0 = REGION_X0 + GAP
TIER_X0 = VPC_X0 + GAP
TIER_W = 460                      # the cluster frame (400) + 30 px each side; "Private subnet" ends 178 px in
SP = TIER_X0 + TIER_W // 2        # the spine: ALB, service frame, task icon
TIER_X1 = TIER_X0 + TIER_W
VPC_X1 = TIER_X1 + GAP
X_LANE_P = VPC_X1 + 20            # image-pull lane, 20 px from the parallel VPC border
REGION_X1 = X_LANE_P + 40         # a lane + 40 to the border it runs beside
ACCT_X1 = REGION_X1 + GAP
DX = ACCT_X1 - ACCT_X0 + GAP      # Production = Development + DX: identical grids, 30 px apart
CLOUD_X1 = ACCT_X1 + DX + GAP

# Tooling band, horizontal: as wide as the two workload accounts under it, and
# the four icons spread at ONE pitch across it - the first label 40 px inside
# the Region's left border, the last 40 px inside its right - so the band
# holds no empty stretch. Neither CodePipeline nor ECR sits above a lane, so
# both cross-account buses drop into the gap under the band and branch there.
REGION_T_X0 = ACCT_X0 + GAP
ACCT_T_X1 = ACCT_X1 + DX                         # the Production account's right border
REGION_T_X1 = ACCT_T_X1 - GAP
X_PIPE = REGION_T_X0 + 40 + 71 - 24              # "AWS CodePipeline" is 142 px wide
X_KMS = REGION_T_X1 - 40 - 72 - 24               # "イメージ暗号化キー" is 144 px wide
PITCH = (X_KMS - X_PIPE) // 3
X_BUILD, X_ECR = X_PIPE + PITCH, X_PIPE + 2 * PITCH

# Vertical, top down.
RULE_Y = 160
CLOUD_Y0 = RULE_Y + 30
ACCT_T_Y0 = CLOUD_Y0 + TOP
REGION_T_Y0 = ACCT_T_Y0 + TOP
Y_T = REGION_T_Y0 + 50 + 40      # tooling row: glyph top; the two-line labels above it start at Region + 50
REGION_T_Y1 = Y_T + 48 + 70      # a sw badge reaches 40 px below the glyph, plus 30
ACCT_T_Y1 = REGION_T_Y1 + GAP
Y_PULL, Y_AR = ACCT_T_Y1 + 40, ACCT_T_Y1 + 70    # the two horizontal runs in the gap under the tooling account
ACCT_Y0 = Y_AR + 40                              # the runs sit 40 px from both account borders
Y_ROLE = ACCT_Y0 + 60            # IAM role row: IAM is global, so the role belongs to the ACCOUNT
                                 # box and sits in the band above the Region box, never inside it
Y_ARLABEL = ACCT_Y0 + 30         # "sts:AssumeRole", beside the drop into the role, in that band
Y_RUN = Y_ROLE + 48 + 20         # the deploy edge's run to its lane, under the role
REGION_Y0 = Y_RUN + GAP          # the band holds the role glyph, that run and 30 px more
Y_XLABEL = REGION_Y0 + 30        # the image-pull label, under the Region label
VPC_Y0 = REGION_Y0 + TOP         # 50 px under the one-line Region label
PUB_Y0 = VPC_Y0 + 60             # 60 px under the two-line VPC label
PUB_Y1 = PUB_Y0 + 140            # ALB row at +50, 40 px under the glyph
APP_Y0 = PUB_Y1 + 40
APP_Y1 = APP_Y0 + 370
Y_ALB = PUB_Y0 + 50
Y_CLUSTER = APP_Y0 + 60          # the levels, each 60 px under the top of the one around it
Y_SERVICE = Y_CLUSTER + 60
Y_TASK = Y_SERVICE + 60
Y_SVC_C = Y_SERVICE + 95         # centre of the 190 px service frame: deploy and pull enter here
VPC_Y1 = APP_Y1 + GAP
REGION_Y1 = VPC_Y1 + GAP
ACCT_Y1 = REGION_Y1 + GAP
CLOUD_Y1 = ACCT_Y1 + GAP

W, H = CLOUD_X1 + 20 + 560, CLOUD_Y1 + 30        # panel 20 px right of the Cloud; page ends 30 px under it
d = Diagram(width=W, height=H, panel_x=CLOUD_X1 + 20, panel_w=560, plain=True)

d.title(
    "マルチアカウント構成（ツーリングアカウントからのクロスアカウントデプロイ）",
    "Tooling account の AWS CodePipeline が Amazon ECR にイメージを置き、"
    "クロスアカウントロールで各環境の Amazon ECS へデプロイする。<br>"
    "2 つのワークロードアカウントは同じ構成の VPC を持ち、Tooling account の ECR から同じイメージを取得する。",
)

# ---------------------------------------------------------------- boundaries
# Cloud > account > Region > VPC. Every account box is labelled by role, never
# by ID. The Region is the same everywhere and is still drawn in each account:
# it is the box a VPC lives in, and the tooling services are regional too.
d.group("aws-cloud", "AWS Cloud", CLOUD_X0, CLOUD_Y0, CLOUD_X1 - CLOUD_X0, CLOUD_Y1 - CLOUD_Y0,
        C.LINE, gricon="group_aws_cloud")

# Tooling account: a band across the top, as wide as the two workload accounts
# under it. Its Region needs 70 px under the glyphs so that the step badges at
# the icons' bottom-left corners stay 30 px clear of the Region border.
d.group("acct-t", "Tooling account", ACCT_X0, ACCT_T_Y0, ACCT_T_X1 - ACCT_X0, ACCT_T_Y1 - ACCT_T_Y0,
        C.ACCOUNT, gricon="group_account")
d.group("region-t", "ap-northeast-1", REGION_T_X0, REGION_T_Y0, REGION_T_X1 - REGION_T_X0,
        REGION_T_Y1 - REGION_T_Y0, C.REGION, gricon="group_region", dashed=1, dash="3 1")

# Two workload accounts side by side, identical grids DX px apart. Inside each:
# a band above the Region for the IAM role, then a VPC with a public tier (the
# ALB) over a private tier (the ECS levels). The VPC hugs the tiers; the deploy
# lane runs in the Region's left band and the image-pull lane in its right one.
ZONES = "1a, 1c"
ACCOUNTS = [("d", 0, "Development account", "10.1"), ("p", DX, "Production account", "10.2")]
for sfx, ox, name, cidr in ACCOUNTS:
    d.group("acct-" + sfx, name, ACCT_X0 + ox, ACCT_Y0, ACCT_X1 - ACCT_X0, ACCT_Y1 - ACCT_Y0,
            C.ACCOUNT, gricon="group_account")
    d.group("region-" + sfx, "ap-northeast-1", REGION_X0 + ox, REGION_Y0, REGION_X1 - REGION_X0,
            REGION_Y1 - REGION_Y0, C.REGION, gricon="group_region", dashed=1, dash="3 1")
    d.group("vpc-" + sfx, "VPC<div>%s.0.0/16</div>" % cidr, VPC_X0 + ox, VPC_Y0, VPC_X1 - VPC_X0,
            VPC_Y1 - VPC_Y0, C.VPC, gricon="group_vpc2")
    d.subnet("sn-pub-" + sfx, TIER_X0 + ox, PUB_Y0, TIER_W, PUB_Y1 - PUB_Y0, "public", az=ZONES)
    d.subnet("sn-app-" + sfx, TIER_X0 + ox, APP_Y0, TIER_W, APP_Y1 - APP_Y0, "private", az=ZONES)
    # ECS on Fargate shows its levels: cluster > service > task. The edges
    # attach to the service frame, whose four face centres are all free.
    d.frame("ecs-cluster-" + sfx, "Amazon ECS<div>cluster</div>", SP - 200 + ox, Y_CLUSTER, 400, 280,
            C.COMPUTE, gricon="ecs")
    d.frame("ecs-" + sfx, "Amazon ECS<div>service</div>", SP - 160 + ox, Y_SERVICE, 320, 190,
            C.COMPUTE, gricon="ecs_service")

# --------------------------------------------------------------------- icons
# Outside AWS: the developer and the source repository, generic line art. The
# package has no GitHub or CodeConnections glyph (reference/icons.md); the
# repository is the git_repository resource icon and the connection is named
# in step 1.
d.icon("dev", "user", "開発者", 40, Y_T, C.DARK)
d.icon("github", "git_repository", "GitHub<div><i>ソースリポジトリ</i></div>", 180, Y_T, C.DARK)

# Tooling row. Labels above along the whole row: CodePipeline's bottom face
# carries the AssumeRole bus, ECR's bottom face the image-pull bus, and mixed
# label positions in one row look jumbled. The four glyphs sit at one pitch
# from the band's left border to its right; the buses branch in the gap below.
d.service("pipe", "codepipeline", "AWS CodePipeline", X_PIPE, Y_T, C.DEV_TOOLS, label_above=True)
d.service("build", "codebuild", "AWS CodeBuild", X_BUILD, Y_T, C.DEV_TOOLS, label_above=True)
d.service("ecr", "ecr", "Amazon ECR<div><i>コンテナイメージ</i></div>", X_ECR, Y_T, C.COMPUTE, label_above=True)
d.service("kms", "key_management_service", "AWS KMS<div><i>イメージ暗号化キー</i></div>",
          X_KMS, Y_T, C.SECURITY, label_above=True)

for sfx, ox, name, cidr in ACCOUNTS:
    # The deployment role is the IAM role resource icon (the hard hat; the
    # `iam_role` service name draws an empty square - probe before trusting a
    # name). Its top face takes the AssumeRole drop and its left face sends the
    # deploy edge, so the label goes to the right.
    d.icon("role-" + sfx, "role", "IAM role<div><i>デプロイ用</i></div>", X_ROLE - 24 + ox, Y_ROLE, C.SECURITY,
           label_pos="right")
    # The internet gateway is centred on the VPC's top border, over the spine,
    # so the request runs straight down: gateway -> ALB -> service frame. Its
    # label goes to the right; its bottom face carries the edge.
    d.icon("igw-" + sfx, "internet_gateway", "internet<div>gateway</div>", SP - 24 + ox, VPC_Y0 - 24, C.NETWORK,
           label_pos="right")
    # One ALB icon for both zones (its nodes live in the two public subnets);
    # `ALB` to the right of the glyph keeps the bottom face free for the drop.
    d.service("alb-" + sfx, "elastic_load_balancing", "ALB", SP - 24 + ox, Y_ALB, C.NETWORK,
              label_pos="right", az=ZONES)
    d.icon("task-" + sfx, "ecs_task", "Task<div><i>AWS Fargate</i></div>", SP - 24 + ox, Y_TASK, C.COMPUTE, az=ZONES)

# --------------------------------------------------------------------- edges
# Every arrowhead on a face centre. The ECS service frame takes three entries:
# the ALB at the top, the deploy edge at the left, the image pull at the right.
# Cross-account relations are dashed buses: the branches share their FIRST
# segment, so the dash phase matches on the trunk (a dashed fan-in, sharing the
# last segment, renders as a mess).
d.edge("e1", "dev", "github", (1, 0.5), (0, 0.5))
d.edge("e2", "github", "pipe", (1, 0.5), (0, 0.5))
d.edge("e3", "pipe", "build", (1, 0.5), (0, 0.5))
d.edge("e4", "build", "ecr", (1, 0.5), (0, 0.5))
d.edge("e5", "ecr", "kms", (1, 0.5), (0, 0.5))

PIPE_CX, ECR_CX = X_PIPE + 24, X_ECR + 24

for sfx, ox, name, cidr in ACCOUNTS:
    role_cx = X_ROLE + ox
    lane_d = X_LANE_D + ox
    lane = X_LANE_P + ox
    # AssumeRole bus: out of CodePipeline's bottom face, down into the gap
    # under the band, along y=598, and down into each role's top face. The
    # branches share the drop and the run as far as the Development role.
    # The label sits right of each drop, in the account's band above the Region;
    # label_along puts it at y=668 on the last segment.
    ar_len = (Y_AR - (Y_T + 48)) + (role_cx - PIPE_CX) + (Y_ROLE - Y_AR)
    ar_pos = (Y_AR - (Y_T + 48)) + (role_cx - PIPE_CX) + (Y_ARLABEL - Y_AR)
    d.edge("e6-" + sfx, "pipe", "role-" + sfx, (0.5, 1), (0.5, 0), dashed=1,
           points=[(PIPE_CX, Y_AR), (role_cx, Y_AR)],
           label="sts:AssumeRole", label_along=ar_pos / (ar_len / 2) - 1, label_dx=59, label_dy=0)
    # Deploy: out of the role's bottom face, left along y=Y_RUN to the lane in
    # the account's left band, down it, then one turn into the service frame's
    # LEFT face centre (the top takes the requests, the right the pull). It runs
    # outside the Region and the VPC, so it passes no label; the lane is 40 px
    # from each border it runs between. The label sits above the first run.
    run1 = role_cx - lane_d
    seg0 = Y_RUN - (Y_ROLE + 48)
    dep_len = seg0 + run1 + (Y_SVC_C - Y_RUN) + (SP - 160 + ox - lane_d)
    d.edge("e7-" + sfx, "role-" + sfx, "ecs-" + sfx, (0.5, 1), (0, 0.5),
           points=[(role_cx, Y_RUN), (lane_d, Y_RUN), (lane_d, Y_SVC_C)],
           label="デプロイ", label_along=(seg0 + run1 / 2) / (dep_len / 2) - 1, label_dx=-30, label_dy=-14)
    # Image pull bus: out of ECR's bottom face, down into the gap under the
    # band (y=568), left to the Development lane and right to the Production
    # lane, down each lane in the band between the VPC and Region borders, and
    # into the service frame's right face. The branches share their first
    # segment, the drop. One label per account, LEFT of the lane at y=806: the
    # lane is 40 px from the Region's right border and the label is 78 px wide,
    # so on the right it would cross that border.
    pts = [(ECR_CX, Y_PULL), (lane, Y_PULL), (lane, Y_SVC_C)]
    pull_len = (Y_PULL - (Y_T + 48)) + abs(lane - ECR_CX) + (Y_SVC_C - Y_PULL) + (lane - (SP + 160 + ox))
    pull_pos = (Y_PULL - (Y_T + 48)) + abs(lane - ECR_CX) + (Y_XLABEL - Y_PULL)
    d.edge("e8-" + sfx, "ecr", "ecs-" + sfx, (0.5, 1), (1, 0.5), dashed=1, points=pts,
           label="イメージ取得", label_along=pull_pos / (pull_len / 2) - 1, label_dx=-49, label_dy=0)
    # Requests: internet gateway -> ALB -> service frame, one straight line down
    # the spine through the tier and cluster borders.
    d.edge("e9-" + sfx, "igw-" + sfx, "alb-" + sfx, (0.5, 1), (0.5, 0))
    d.edge("e10-" + sfx, "alb-" + sfx, "ecs-" + sfx, (0.5, 1), (0.5, 0))

# -------------------------------------------------------------------- badges
# Label-above icons take sw (the label fills the nw / ne spots; w would sit on
# the left-face entry). The role's left face is free, so w.
# The task takes ne (a frame would put the badge on the cluster's border).
d.badge_near("b1", "1", "github", "nw")
d.badge_near("b2", "2", "pipe", "sw")
d.badge_near("b3", "3", "build", "sw")
d.badge_near("b4", "4", "ecr", "sw")
d.badge_near("b5", "5", "kms", "sw")
for sfx, ox, name, cidr in ACCOUNTS:
    d.badge_near("b6-" + sfx, "6", "role-" + sfx, "w")
    d.badge_near("b7-" + sfx, "7", "task-" + sfx, "ne")
    d.badge_near("b8-" + sfx, "8", "alb-" + sfx, "ne", dy=-3)

# --------------------------------------------------------------- right panel
end = d.steps([
    "開発者がアプリケーションのソースコードを GitHub のリポジトリにプッシュする。<b>AWS CodeConnections</b> の"
    "接続を通じて変更が Tooling account の <b>AWS CodePipeline</b> に伝わり、パイプラインが起動する。",
    "<b>AWS CodePipeline</b> がソース、ビルド、開発環境へのデプロイ、承認、本番環境へのデプロイの各ステージを"
    "順に実行する。パイプラインとその成果物は Tooling account にだけ置き、ワークロードアカウントには置かない。",
    "<b>AWS CodeBuild</b> がコンテナイメージをビルドし、コミットハッシュのタグを付けて <b>Amazon ECR</b> に"
    "プッシュする。両環境にデプロイされるのは、ここで作った 1 つのイメージである。",
    "<b>Amazon ECR</b> のリポジトリは Tooling account に 1 つだけ置く。リポジトリポリシーで Development "
    "account と Production account からの取得（pull）を許可する。",
    "<b>AWS KMS</b> のカスタマーマネージドキーでイメージを暗号化する。クロスアカウントのパイプラインでは、"
    "成果物を置く Amazon S3 バケット（図では省略）もカスタマーマネージドキーで暗号化し、キーポリシーと"
    "バケットポリシーで各ワークロードアカウントに使用を許可する必要がある。",
    "デプロイステージで CodePipeline のサービスロールが、各ワークロードアカウントにある <b>IAM role</b> を "
    "sts:AssumeRole で引き受ける（破線）。ロールの信頼ポリシーは Tooling account のサービスロールだけを許可し、"
    "権限は ECS サービスの更新と成果物の読み取りに絞る。",
    "引き受けたロールで <b>Amazon ECS</b> サービスのタスク定義を新しいイメージに更新する。サービスは "
    "<b>AWS Fargate</b> のタスクを 1a と 1c に維持する。新しいタスクは起動時に Tooling account の ECR から"
    "イメージを取得し（破線）、ローリング更新で旧タスクと入れ替わる。",
    "利用者のトラフィックは <b>internet gateway</b> から入り、パブリックサブネットの <b>Application Load "
    "Balancer</b>（図中は ALB）を経て ECS サービスに届く。両アカウントの VPC は同じ構成で、開発環境で検証した"
    "イメージがそのまま本番環境で動く。",
], y0=36, spacing=(H - 36 - 220) // 8)

d.note("破線はアカウントをまたぐ関係（ロールの引き受けとイメージの取得）、実線はアカウント内の処理と通信を表す。"
       "サブネットのラベルはアベイラビリティゾーンの名前（1a は ap-northeast-1a）、アイコンと箱の (2AZ) は"
       "動いているゾーンの数。"
       "アカウント ID は意図的に記載していない。NAT gateway、VPC エンドポイント、データベースは省略した。", end + 4)
# No footer: the page ends 30 px under the AWS Cloud box (layout.md -> "Margins").

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
