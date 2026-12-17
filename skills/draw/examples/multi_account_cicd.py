"""Worked example: three AWS accounts. A Tooling account runs the pipeline
(GitHub -> CodePipeline -> CodeBuild -> ECR, images encrypted with KMS) and
deploys across accounts into a Development account and a Production account,
each holding one VPC (internet gateway -> ALB -> ECS on Fargate across two
Availability Zones). CodePipeline assumes an IAM role in each workload account;
each ECS service pulls its image from the Tooling account's ECR.

Copy this file for any several-accounts diagram. The parts worth reusing are
the account-in-account nesting (Cloud > account > Region > VPC), the tooling
band across the top with two dashed buses dropping into the accounts, and the
two identical workload accounts side by side.

    python scripts/build.py examples/multi_account_cicd.py -o /tmp/multi_account_cicd.drawio.png

Layout grid (canvas 3100 x 1386, panel from x=2500; every box hugs what it
holds: 30 px box-in-box at the sides and the bottom, 50 px under a one-line
label on top, 40 px from the outermost icon label to the border around it -
reference/layout.md -> "Margins"). Every number below is derived in the
constant block under the imports; change the inputs there, not the outputs.
--------------------------------------------------------------------------
    rows                                          columns
    160  title rule                                 40  developer glyph, 180 GitHub glyph (outside AWS)
    190  AWS Cloud .. 1356   (rule + 30)           300  AWS Cloud .. 2480   (accounts + 30 each side)
    240  Tooling account .. 528   (Cloud + 50)     330  Tooling account .. 2450: as wide as the two
    290  its Region .. 498   (account + 50)             workload accounts under it; its Region 360 .. 2420
    380  tooling icon row (labels above; the        447 / 1059 / 1671 / 2284  CodePipeline / CodeBuild /
          two-line label tops sit at Region + 50,       ECR / KMS at ONE 612 px pitch: the first label
          the sw badges reach 468, border 30 under)     40 px inside the Region's left border, the last
    568  gap run: the image-pull bus, ECR -> both        40 px inside its right, no empty stretch
          pull lanes (branches share the drop)
    598  gap run: the AssumeRole bus, CodePipeline
          -> both corridors (branches share the drop
          and the run to the first corridor)
    638  workload accounts .. 1326  (runs 40 / 30 / 40)
    698  IAM role glyph row (account + 60): IAM is global, so the role stands in the ACCOUNT's
          band above the Region box, outside it; "sts:AssumeRole" at 668 beside its drop
    776  their Regions .. 1296   (role glyph + 48 + 30)  330  Development account .. 1375;  1405  Production
    806  the image-pull label, under the Region label       .. 2450 (a 30 px gap; every Production x = Development x + 1075)
    826  VPC .. 1266   (Region + 50)                    360  Region .. 1345  (40 px past the internet gateway
    886  AZ boxes .. 1236  (VPC + 60 / 30 under)             label on the left, pull lane + 40 on the right)
    921  "デプロイ" label, corridor above the tier     435  VPC .. 1285  (Region + 75 / AZ-c + 30)
    956  application tier row .. 1206 (AZ + 70;       411  internet gateway (centred on the VPC border 435)
          250 tall: ECS label bottom + 40)             475  ALB glyph (centre 499; its ne badge ends at 563,
   1076  the icon row (centre 1100): internet               12 px before the AZ-a border)
          gateway, ALB and the one ECS service     575  AZ-a .. 825;  825 corridor .. 1005;  1005 AZ-c .. 1255
          icon, in one straight line at y=1100          (250 px boxes: the tier label "Private subnet"
                                                         has to end inside the 190 px zone half; an
                                                         180 px corridor; the halves mirror about 915)
                                                   635  the tier row .. 1195  (60 px inside each AZ box)
                                                   891  ECS and IAM role glyphs: the corridor centre (915)
    lanes    x=1305 / 2380  image pull, 20 px right of the VPC border, 40 px inside the Region;
                            the bus drops from ECR (centre 1695) to y=568 and turns into both lanes
             x=915 / 1990   the AssumeRole drop and the deploy drop, straight down the corridor
                            (the deploy drop leaves the role, crosses the Region and VPC borders at
                            right angles and enters the ECS top face)
    labels   y=668  "sts:AssumeRole" left of the role drop, in the account's band above the Region;
                    y=806 "イメージ取得" left of the pull lane, under the Region label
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
# Derived from the inside out (reference/layout.md -> "Margins"): icon rows
# and lanes first, then every box 30 px around what it holds (50 px under a
# one-line label on top, 40 px from an icon's label), then the canvas.
GAP = 30                          # box-in-box at the sides and the bottom; between sibling boxes
TOP = 50                          # under a one-line box label (Cloud, account, Region)

# Workload account, horizontal. Everything hangs off the VPC's left border.
VPC_X0 = 435
X_IGW = VPC_X0 - 24               # internet gateway centred on the VPC border
X_ALB = VPC_X0 + 40               # 64 px right of the gateway: "ALB" clears its two-line label
AZ_W = 250                        # a 190 px zone half: the tier label "Private subnet" starts 52 px
                                  # in and is ~115 px wide, so it ends 23 px before the AZ-a border
                                  # (the 143 px two-line AZ label alone would fit 190)
CORRIDOR = 180
AZA_X0 = VPC_X0 + 140             # the ALB's ne badge ends 12 px before this border
AZA_X1 = AZA_X0 + AZ_W
AZC_X0 = AZA_X1 + CORRIDOR
AZC_X1 = AZC_X0 + AZ_W
CX = (AZA_X1 + AZC_X0) // 2       # corridor centre: the ECS service and the IAM role
X_ECS = X_ROLE = CX - 24
TIER_X0, TIER_X1 = AZA_X0 + 60, AZC_X1 - 60     # 60 px inside each AZ box ("The grid")
VPC_X1 = AZC_X1 + GAP
X_LANE = VPC_X1 + 20              # pull lane, 20 px from the parallel VPC border
REGION_X0 = VPC_X0 - 35 - 40      # 40 px past the internet gateway's 67 px label (centred on the border)
REGION_X1 = X_LANE + 40           # a lane + 40 to the border it runs beside
ACCT_X0, ACCT_X1 = REGION_X0 - GAP, REGION_X1 + GAP
DX = ACCT_X1 - ACCT_X0 + GAP      # Production = Development + 955: identical grids, 30 px apart
CLOUD_X0, CLOUD_X1 = ACCT_X0 - GAP, ACCT_X1 + DX + GAP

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
PITCH = (X_KMS - X_PIPE) // 3                    # 612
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
REGION_Y0 = Y_ROLE + 48 + GAP    # the band holds the role glyph + 30
Y_XLABEL = REGION_Y0 + 30        # the image-pull label, under the Region label
VPC_Y0 = REGION_Y0 + TOP         # 50 px under the one-line Region label
AZ_Y0 = VPC_Y0 + 60              # two-line AZ labels on the top border
TIER_Y0 = AZ_Y0 + 70
Y_IN = TIER_Y0 + 120             # the icon row (centre + 24): internet gateway, ALB, ECS service in a line
TIER_Y1 = Y_IN + 48 + 42 + 40                    # glyph, ECS's two-line label, + 40 -> 250 px tall
Y_DEPLOY = (AZ_Y0 + TIER_Y0) // 2                # "デプロイ" label, in the corridor above the tier
AZ_Y1 = TIER_Y1 + GAP
VPC_Y1 = AZ_Y1 + GAP
REGION_Y1 = VPC_Y1 + GAP
ACCT_Y1 = REGION_Y1 + GAP
CLOUD_Y1 = ACCT_Y1 + GAP

W, H = CLOUD_X1 + 20 + 600, CLOUD_Y1 + 30        # panel 20 px right of the Cloud; page ends 30 px under it
d = Diagram(width=W, height=H, panel_x=CLOUD_X1 + 20, panel_w=600, plain=True)

d.title(
    "マルチアカウント構成（共有ツーリングアカウントからのクロスアカウントデプロイ）",
    "Tooling account の AWS CodePipeline がイメージをビルドして Amazon ECR に置き、"
    "Development / Production account の Amazon ECS へクロスアカウントロールでデプロイする。<br>"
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
# a band above the VPC for the IAM role, then the base example's VPC with the
# zones as columns and one tier row across them. Two-line AZ labels: a 190 px
# column cannot hold the one-line form.
ACCOUNTS = [("d", 0, "Development account", "10.1"), ("p", DX, "Production account", "10.2")]
for sfx, ox, name, cidr in ACCOUNTS:
    d.group("acct-" + sfx, name, ACCT_X0 + ox, ACCT_Y0, ACCT_X1 - ACCT_X0, ACCT_Y1 - ACCT_Y0,
            C.ACCOUNT, gricon="group_account")
    d.group("region-" + sfx, "ap-northeast-1", REGION_X0 + ox, REGION_Y0, REGION_X1 - REGION_X0,
            REGION_Y1 - REGION_Y0, C.REGION, gricon="group_region", dashed=1, dash="3 1")
    d.group("vpc-" + sfx, "VPC<div>%s.0.0/16</div>" % cidr, VPC_X0 + ox, VPC_Y0, VPC_X1 - VPC_X0,
            VPC_Y1 - VPC_Y0, C.VPC, gricon="group_vpc2")
    # Availability Zones are columns and tiers are rows, so the one tier this
    # VPC shows is a row crossing the corridor between them; the AZ borders
    # drawn over it say which half is in which zone, and their labels sit above
    # it. The two halves mirror each other about the corridor. The public tier
    # with the load balancer nodes is left out for space and the note says so.
    d.subnet("sn-" + sfx, TIER_X0 + ox, TIER_Y0, TIER_X1 - TIER_X0, TIER_Y1 - TIER_Y0, "app")
    d.az("az-a-" + sfx, "Availability Zone<div>ap-northeast-1a</div>", AZA_X0 + ox, AZ_Y0, AZ_W, AZ_Y1 - AZ_Y0)
    d.az("az-c-" + sfx, "Availability Zone<div>ap-northeast-1c</div>", AZC_X0 + ox, AZ_Y0, AZ_W, AZ_Y1 - AZ_Y0)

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
    # name). Its top face takes the AssumeRole drop and its bottom face the
    # deploy bus, so the label goes to the right.
    d.icon("role-" + sfx, "role", "IAM role<div><i>デプロイ用</i></div>", X_ROLE + ox, Y_ROLE, C.SECURITY,
           label_pos="right")
    # Centred on the VPC left border, as the base example draws it.
    d.icon("igw-" + sfx, "internet_gateway", "internet<div>gateway</div>", X_IGW + ox, Y_IN, C.NETWORK)
    # One icon for the whole load balancer; its nodes live in public subnets
    # that this diagram leaves out (step 8 says so). Its name goes UNDER the
    # glyph like every other service name here; `ALB` is short enough to clear
    # the internet gateway's two-line label 64 px to its left, which
    # "Application Load Balancer" was not.
    d.service("alb-" + sfx, "elastic_load_balancing", "ALB", X_ALB + ox, Y_IN, C.NETWORK)
    # One ECS service is one icon, on the corridor that belongs to both
    # zones; the service keeps tasks in each of them (step 7). No multi_az()
    # box: the tier row is 250 px tall and the deploy edge drops into the top
    # face, exactly where a centred box label would sit, so the note says it
    # instead (reference/layout.md -> "Redundancy boxes" -> when there is no room).
    d.service("ecs-" + sfx, "ecs", "Amazon ECS<div><i>サービス</i></div>",
              X_ECS + ox, Y_IN, C.COMPUTE)   # the corridor centre: one icon for both zones

# --------------------------------------------------------------------- edges
# Every arrowhead on a face centre. The ECS icon takes three entries - top from
# the role (deploy), left from the ALB (traffic), right from ECR (image) - and
# its label blocks the bottom. Cross-account relations are dashed buses: the
# branches share their FIRST segment, so the dash phase matches on the trunk
# (a dashed fan-in, sharing the last segment, renders as a mess).
d.edge("e1", "dev", "github", (1, 0.5), (0, 0.5))
d.edge("e2", "github", "pipe", (1, 0.5), (0, 0.5))
d.edge("e3", "pipe", "build", (1, 0.5), (0, 0.5))
d.edge("e4", "build", "ecr", (1, 0.5), (0, 0.5))
d.edge("e5", "ecr", "kms", (1, 0.5), (0, 0.5))

PIPE_CX, ECR_CX = X_PIPE + 24, X_ECR + 24

for sfx, ox, name, cidr in ACCOUNTS:
    role_cx = X_ROLE + 24 + ox
    ecs_cx = X_ECS + 24 + ox
    lane = X_LANE + ox
    # AssumeRole bus: out of CodePipeline's bottom face, down into the gap
    # under the band, along y=598, and down into each role's top face. The
    # branches share the drop and the run as far as the Development corridor.
    # The label sits left of each drop, in the band under the Region label;
    # label_along puts it at y=718 on the last segment.
    ar_len = (Y_AR - (Y_T + 48)) + (role_cx - PIPE_CX) + (Y_ROLE - Y_AR)
    ar_pos = (Y_AR - (Y_T + 48)) + (role_cx - PIPE_CX) + (Y_ARLABEL - Y_AR)
    d.edge("e6-" + sfx, "pipe", "role-" + sfx, (0.5, 1), (0.5, 0), dashed=1,
           points=[(PIPE_CX, Y_AR), (role_cx, Y_AR)],
           label="sts:AssumeRole", label_along=ar_pos / (ar_len / 2) - 1, label_dx=-59, label_dy=0)
    # Deploy: straight down the corridor from the role's bottom face into the
    # ECS top face - the role sits on the same column, so there is no bend.
    # The label sits left of the drop, in the corridor above the tier.
    dep_len = Y_IN - (Y_ROLE + 48)
    dep_pos = Y_DEPLOY - (Y_ROLE + 48)
    d.edge("e7-" + sfx, "role-" + sfx, "ecs-" + sfx, (0.5, 1), (0.5, 0),
           label="デプロイ", label_along=dep_pos / (dep_len / 2) - 1, label_dx=-36, label_dy=0)
    # Image pull bus: out of ECR's bottom face, down into the gap under the
    # band (y=568), left to the Development lane and right to the Production
    # lane, down each lane in the band between the VPC and Region borders, and
    # into the ECS right face. The branches share their first segment, the
    # drop. One label per account, LEFT of the lane at y=718: the lane is
    # 40 px from the Region's right border and the label is 78 px wide, so on
    # the right it would cross that border.
    pts = [(ECR_CX, Y_PULL), (lane, Y_PULL), (lane, Y_IN + 24)]
    pull_len = (Y_PULL - (Y_T + 48)) + abs(lane - ECR_CX) + (Y_IN + 24 - Y_PULL) + (lane - ecs_cx - 24)
    pull_pos = (Y_PULL - (Y_T + 48)) + abs(lane - ECR_CX) + (Y_XLABEL - Y_PULL)
    d.edge("e8-" + sfx, "ecr", "ecs-" + sfx, (0.5, 1), (1, 0.5), dashed=1, points=pts,
           label="イメージ取得", label_along=pull_pos / (pull_len / 2) - 1, label_dx=-49, label_dy=0)
    # Traffic: internet gateway -> ALB -> ECS service, one straight run along
    # the icon row, because each of the three is a single icon. It crosses the
    # AZ-a half of the tier, which this VPC leaves empty.
    d.edge("e9-" + sfx, "igw-" + sfx, "alb-" + sfx, (1, 0.5), (0, 0.5))
    d.edge("e10-" + sfx, "alb-" + sfx, "ecs-" + sfx, (1, 0.5), (0, 0.5))

# -------------------------------------------------------------------- badges
# Label-above icons take sw (the label fills the nw / ne spots; w would sit on
# the left-face entry). The role's nw spot is under the AssumeRole label, so w.
# The ECS icon takes ne: nw is on the deploy run coming in from the left.
d.badge_near("b1", "1", "github", "nw")
d.badge_near("b2", "2", "pipe", "sw")
d.badge_near("b3", "3", "build", "sw")
d.badge_near("b4", "4", "ecr", "sw")
d.badge_near("b5", "5", "kms", "sw")
for sfx, ox, name, cidr in ACCOUNTS:
    d.badge_near("b6-" + sfx, "6", "role-" + sfx, "w")
    d.badge_near("b7-" + sfx, "7", "ecs-" + sfx, "ne")
    d.badge_near("b8-" + sfx, "8", "alb-" + sfx, "ne")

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
    "引き受けたロールで <b>Amazon ECS</b> サービスのタスク定義を新しいイメージに更新する。<b>AWS Fargate</b> の"
    "新しいタスクは起動時に Tooling account の ECR からイメージを取得し（破線）、ローリング更新で旧タスクと"
    "入れ替わる。",
    "利用者のトラフィックは <b>internet gateway</b> から入り、インターネット向けの <b>Application Load "
    "Balancer</b> を経て ECS サービスに届く。ロードバランサーのノードは各ゾーンのパブリックサブネット"
    "（図では省略）に置く。両アカウントの VPC は同じ構成で、開発環境で検証したイメージがそのまま本番環境で動く。",
], y0=36, spacing=(H - 36 - 220) // 8)

d.note("破線はアカウントをまたぐ関係（ロールの引き受けとイメージの取得）、実線はアカウント内の処理と通信を表す。"
       "アベイラビリティゾーンを列、階層を行にして描き、1 つの箱が両ゾーンにまたがる。ロードバランサーと "
       "ECS サービスはそれぞれ 1 つの論理リソースなので、アイコンも 1 つだけ、2 つのゾーンの中間に置いている。"
       "3 アカウントを 1 ページに収める都合で「マルチ AZ 冗長化」の枠は入れていないが、ECS サービスは"
       "両ゾーンでタスクを維持する（手順 7）。"
       "アカウント ID は意図的に記載していない。パブリックサブネット、NAT gateway / VPC エンドポイント、"
       "データベースは省略した。", end + 4)
# No footer: the page ends 30 px under the AWS Cloud box (SKILL.md hard rules).

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
