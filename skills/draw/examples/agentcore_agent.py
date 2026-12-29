"""Worked example, no VPC: an agent platform on Amazon Bedrock AgentCore. A chat
client signs in with Cognito and calls the agent on AgentCore Runtime with the
JWT; the agent reasons with a Bedrock foundation model, keeps the conversation
in AgentCore Memory, retrieves documents through Bedrock Knowledge Bases
(S3 -> OpenSearch Serverless), and calls tools through AgentCore Gateway (MCP),
which fetches outbound credentials from AgentCore Identity. Tools are a Lambda
function over DynamoDB and an in-house API; traces go to CloudWatch. The
in-house API is not on AWS, so it stands in a Corporate data center box OUTSIDE
the AWS Cloud box and the edge to it crosses the Cloud border (reference/layout.md
-> "Services outside the VPC": what the request does not place on AWS is drawn
outside it).

Copy this file for any AgentCore / agent design. The parts worth reusing: each
AgentCore capability is an ordinary service icon - the one `bedrock_agentcore`
square, labelled "AgentCore Runtime" on one line, no box around it, no caption
(reference/icons.md "One service, many instances") - and one bus out of the
Runtime's bottom face that feeds Memory straight down and turns left along a bar
to the model and the knowledge base.

    python scripts/build.py examples/agentcore_agent.py -o /tmp/agentcore_agent.drawio.png

Layout grid (canvas 2610 x 1000, panel from x=2010, 600 wide = 23 % of the page)
--------------------------------------------------------------
    rows (y)                                      columns (glyph left x)
    160   title rule                              62    client, outside AWS Cloud
    190   AWS Cloud .. 970                        190   bus: the client's two edges split here
    310   stage "tools"          .. 518           320   Cognito (row A)
    440   stage "knowledge base" .. 940           250   S3 (documents)
                                                  390   Knowledge Bases / OpenSearch Serverless
    icon rows (glyph top)                         698   Bedrock foundation model (row C)
    280   A   Cognito                             876   Runtime (row B, label above) / Memory below it
    390   B   client, Runtime, Gateway, Lambda,   1110  Gateway (row B, label above) / Identity below it
              DynamoDB                            1060  CloudWatch, bottom row, under the gap between them
    540   C   Memory, Identity, Bedrock FM, KB,   1340  Lambda tool (row B)
              S3, in-house API                    1530  DynamoDB
    814   D   OpenSearch Serverless, CloudWatch   1692  AWS Cloud right border
                                                  1752  Corporate data center .. 1990, OUTSIDE the Cloud:
                                                        the in-house API (glyph 1847) on row C

    Margins (reference/layout.md "Margins"): every border is derived from what
    it holds, inside out, and lint's `loose-box` / `page-margin` hold it there.
    stage sides      40 px past the outermost label or badge inside:
                     knowledge base 185 = S3 label left (226) - 40, 615 = the
                     right-hand KB label's end (574) + 40; tools 1260 = the
                     Lambda badge's left (1300) - 40, 1662 = the DynamoDB label's
                     end (1622) + 40. The Corporate data center box (1752..1990 x
                     460..670) wraps the in-house API's label + 40; it stands 60 px
                     right of the Cloud
    stage tops       80 px above the first icon row for the centred label and a
                     nw badge: tools 310 = row B (390) - 80. The knowledge stage
                     stays at 440, 38 px above the bar at 478, so the bar enters
                     through its right border and the drop misses the centred
                     label (a top border may be up to 100 px from its content)
    stage bottoms    40 px under the lowest label: tools 518 = Lambda label bottom
                     (478) + 40; knowledge base 940 = OpenSearch label bottom
                     (900) + 40
    AWS Cloud        left 150 = the bus lane (190) - 40; top 190 = rule + 30;
                     right 1692 = tools stage (1662) + 30; bottom 970 = knowledge
                     stage (940) + 30
    canvas           height 1000 = Cloud bottom + 30 (the nine-step panel needs
                     about this much); panel_x 2010 = Corporate data center box
                     (1990) + 20; nothing under the drawing - no footer line

    Why the Runtime's bottom face is a bus: the Runtime talks to five things
    (client, Gateway, Memory, foundation model, knowledge base) and has three
    usable faces (its label sits above, which takes the fourth). Left takes the
    client, right the Gateway, and the bottom carries a bus: straight down into
    Memory, and a bar at y=478 running left, dropping into the model's top face at
    x=722 and the knowledge base's top face at x=414. The knowledge stage's top
    border sits ABOVE the bar so the bar enters through its right border and the
    drop never crosses the centred stage label. The knowledge base carries its
    label on the RIGHT: the bar needs its top face and the vector store its
    bottom face. The foundation model sits centred in the band between the
    knowledge stage (615) and the Memory label (828), so its 164 px label keeps
    ~25 px from both.
    The Runtime's right face is a second, shorter bus: the straight branch is the
    Gateway, the dashed branch turns down at x=1005 - between the Memory label
    and the Identity label - to CloudWatch.

    lanes
    x=190    bus vertical: client -> Cognito (turns at y=304)
    y=478    bar: Runtime -> Bedrock FM (drop at x=722) and -> Knowledge Bases (drop at x=414)
    x=1005   Runtime -> CloudWatch, dashed (branches off the Gateway line, runs down between the labels)
    x=1230   Gateway -> in-house API: turns down between the Gateway and the tools stage (30 px from
             the border), then runs right along y=564, under the tools stage, crossing the Cloud border
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

# Canvas sized last, from the boxes below: height = AWS Cloud bottom (970) + 30,
# panel_x = the Corporate data center's right border (1990) + 20, width = panel_x + panel_w.
d = Diagram(width=2610, height=1000, panel_x=2010, panel_w=600, plain=True)

d.title(
    "Amazon Bedrock AgentCore によるエージェント基盤",
    "Amazon Cognito で認証した利用者の要求を AgentCore Runtime 上のエージェントが受け、"
    "Amazon Bedrock の基盤モデルで推論する。<br>"
    "ツールは AgentCore Gateway 経由で MCP として呼び出し、会話は AgentCore Memory に、"
    "ツール側の認証情報は AgentCore Identity に預ける。",
)

# ---------------------------------------------------------------- boundaries
# AWS Cloud is the only AWS boundary: AgentCore, Bedrock and the tools are all
# regional services with no VPC in the picture. The two stage() boxes are
# functional groupings; the AgentCore capabilities need none - they sit in the
# diagram like Lambda or DynamoDB. Each box hugs what it holds (docstring
# "Margins"): the stages differ in top and bottom because their contents do.
d.group("aws-cloud", "AWS Cloud", 150, 190, 1542, 780, C.LINE, gricon="group_aws_cloud")
d.stage("st-tools", "ツール", 1260, 310, 402, 208)               # row B - 80 on top, labels/badge + 40 elsewhere
d.stage("st-kb", "ナレッジベース（RAG）", 185, 440, 430, 500)     # labels + 40; top above the bar at 478
# The in-house API is not on AWS: the request puts it in the company's own data
# center, so it stands OUTSIDE the AWS Cloud box, in a Corporate data center box
# 60 px right of it, and the edge from the Gateway crosses the Cloud border.
d.group("onprem", "Corporate data center", 1752, 460, 238, 210, C.ONPREM, gricon="group_corporate_data_center")

# --------------------------------------------------------------------- icons
Y_A, Y_B, Y_C, Y_D = 280, 390, 540, 814          # glyph top y per row
RX, GX = 876, 1110                               # glyph left x: Runtime / Memory column, Gateway / Identity column

# The client is line art (a generic actor). Its label stays under 110 px so it
# clears both the page edge and the AWS Cloud border.
d.icon("ic-client", "client", "利用者<div><i>チャット画面</i></div>", 62, Y_B, C.DARK)   # x=62: the 96 px label starts 38 px from the page edge, like the title

# Row A: Cognito above the client's row, fed by the bus branch; label below.
d.service("ic-cognito", "cognito", "Amazon Cognito<div><i>ユーザープール</i></div>", 320, Y_A, C.SECURITY)

# The four AgentCore capabilities: the same bedrock_agentcore square four
# times, one upright line "AgentCore <Capability>" under (or over) each - the
# label alone tells them apart. Runtime and Gateway label ABOVE so their bottom
# faces are free for the drops.
d.service("ic-runtime", "bedrock_agentcore", "AgentCore Runtime", RX, Y_B, C.AIML, label_above=True)
d.service("ic-gateway", "bedrock_agentcore", "AgentCore Gateway", GX, Y_B, C.AIML, label_above=True)
d.service("ic-memory", "bedrock_agentcore", "AgentCore Memory", RX, Y_C, C.AIML)
d.service("ic-identity", "bedrock_agentcore", "AgentCore Identity", GX, Y_C, C.AIML)

# Bedrock twice: the foundation model and Knowledge Bases, told apart by the
# italic line. The model is centred in the band between the knowledge stage
# and the Memory label; the knowledge base carries its label on the right so its
# top face takes the query and its bottom face the vector store.
d.service("ic-fm", "bedrock", "Amazon Bedrock<div><i>基盤モデル（Claude）</i></div>", 698, Y_C, C.AIML)
d.service("ic-kb", "bedrock", "Amazon Bedrock<div><i>Knowledge Bases</i></div>", 390, Y_C, C.AIML,
          label_pos="right")
d.service("ic-s3", "s3", "Amazon S3<div><i>ドキュメント</i></div>", 250, Y_C, C.STORAGE)
# elasticsearch_service is the current OpenSearch glyph under its old name;
# the label is the product's name as AWS writes it.
d.service("ic-aoss", "elasticsearch_service", "Amazon OpenSearch Serverless<div><i>ベクトルストア</i></div>",
          390, Y_D, C.NETWORK)

# Tools: a Lambda function over DynamoDB (AWS) and the in-house API (line art: it
# is not an AWS service, so it is inside the Corporate data center box).
d.service("ic-lambda", "lambda", "AWS Lambda<div><i>ツール関数</i></div>", 1340, Y_B, C.COMPUTE)
d.service("ic-ddb", "dynamodb", "Amazon DynamoDB", 1530, Y_B, C.DATABASE)
d.icon("ic-api", "traditional_server", "社内 API<div><i>既存の業務 API</i></div>", 1847, Y_C, C.DARK)

# Observability: CloudWatch in the bottom row, label to the right so the dashed
# line from the Runtime can enter its left face.
d.service("ic-cw", "cloudwatch_2", "Amazon CloudWatch<div><i>AgentCore Observability</i></div>",
          1060, Y_D, C.APP_INT, label_pos="right")

# --------------------------------------------------------------------- edges
X_BUS = 190
ccx, ccy = d.geometry("ic-client")[0] + 24, d.geometry("ic-client")[1] + 24   # (86, 414)

# Client: one bus from its right face. The straight branch is the agent call;
# the other turns up at X_BUS into Cognito's left face.
d.edge("e-signin", "ic-client", "ic-cognito", (1, 0.5), (0, 0.5),
       points=[(X_BUS, ccy), (X_BUS, Y_A + 24)],
       label="サインイン", label_along=0.44)
# 766 px straight run; slide the label right of Cognito's column.
d.edge("e-invoke", "ic-client", "ic-runtime", (1, 0.5), (0, 0.5),
       label="JWT を付けて呼び出し", label_along=-0.2)

# Runtime -> Gateway, with the dashed observability branch leaving the same
# right face and turning down at X_OBS. Dashed first, so the shared stretch
# paints solid.
X_OBS = 1005
d.edge("e-obs", "ic-runtime", "ic-cw", (1, 0.5), (0, 0.5), dashed=1,
       points=[(X_OBS, Y_B + 24), (X_OBS, Y_D + 24)],
       label="トレース／メトリクス", label_along=0.31, label_dx=70, label_dy=0)
d.edge("e-gw", "ic-runtime", "ic-gateway", (1, 0.5), (0, 0.5), label="MCP", label_along=0.13, label_dy=14)
d.edge("e-idp", "ic-gateway", "ic-identity", (0.5, 1), (0.5, 0), dashed=1,
       label="認可情報", label_dx=36)

# The Runtime's bottom-face bus: Memory straight down; the model and the
# knowledge base via the bar at y=478, which runs left out of the column.
rcx = d.geometry("ic-runtime")[0] + 24                                          # 900
Y_BAR = 478
fmcx = d.geometry("ic-fm")[0] + 24                                              # 722
kbcx = d.geometry("ic-kb")[0] + 24                                              # 414
d.edge("e-mem", "ic-runtime", "ic-memory", (0.5, 1), (0.5, 0),
       label="会話の記憶", label_dx=-43, label_dy=16)
d.edge("e-fm", "ic-runtime", "ic-fm", (0.5, 1), (0.5, 0), points=[(rcx, Y_BAR), (fmcx, Y_BAR)])
d.edge("e-kb", "ic-runtime", "ic-kb", (0.5, 1), (0.5, 0), points=[(rcx, Y_BAR), (kbcx, Y_BAR)])

# Knowledge base: documents in from the left, vector store below.
d.edge("e-s3", "ic-s3", "ic-kb", (1, 0.5), (0, 0.5), label="取り込み")
d.edge("e-aoss", "ic-kb", "ic-aoss", (0.5, 1), (0.5, 0), arrows="both",
       label="ベクトル検索", label_dx=49, label_dy=0)

# Gateway -> tools: a bus out of the right face; the MCP-server branch turns
# down in the 30 px channel between the Gateway and the tools stage box.
X_CH = 1230
d.edge("e-lambda", "ic-gateway", "ic-lambda", (1, 0.5), (0, 0.5))
d.edge("e-api", "ic-gateway", "ic-api", (1, 0.5), (0, 0.5), points=[(X_CH, Y_B + 24), (X_CH, Y_C + 24)])
d.edge("e-ddb", "ic-lambda", "ic-ddb", (1, 0.5), (0, 0.5))

# -------------------------------------------------------------------- badges
# Label-above icons take sw (Runtime se: the bar runs under its sw corner); label-below icons in row C take ne (away from the
# bar over the model, the knowledge base's drop and the Memory drop). KB takes
# sw: its nw corner is where the S3 edge enters, its se corner is under its
# right-hand label.
d.badge_near("b1", "1", "ic-cognito", "nw")
d.badge_near("b2", "2", "ic-runtime", "se")
d.badge_near("b3", "3", "ic-fm", "ne")
d.badge_near("b4", "4", "ic-memory", "ne")
d.badge_near("b5", "5", "ic-kb", "sw")
d.badge_near("b6", "6", "ic-gateway", "sw")
d.badge_near("b7", "7", "ic-identity", "ne")
d.badge_near("b8", "8", "ic-lambda", "nw")
d.badge_near("b8b", "8", "ic-api", "nw")      # same step, second tool
d.badge_near("b9", "9", "ic-cw", "nw")

# --------------------------------------------------------------- right panel
# spacing=100 spreads nine steps over the 1000 px page so the two-line note
# ends about 30 px above the bottom, level with the drawing's own margin.
end = d.steps([
    "利用者はチャット画面から <b>Amazon Cognito</b> ユーザープールにサインインし、アクセストークン"
    "（JWT）を受け取る。",
    "クライアントは JWT を Authorization ヘッダーに付けて <b>Amazon Bedrock AgentCore</b> Runtime の"
    "エンドポイントを呼び出す。Runtime は Cognito の公開鍵でトークンを検証し、セッションごとに分離した"
    "実行環境でエージェント（Strands Agents）を動かす。",
    "エージェントは <b>Amazon Bedrock</b> の基盤モデル（Claude）を呼び出して推論し、次に取る行動を"
    "決める。",
    "会話の履歴は <b>AgentCore Memory</b> に保存する。セッション内の短期記憶と、セッションをまたぐ"
    "要約や嗜好の長期記憶を、次のターンで想起する。",
    "社内文書に関する質問では <b>Amazon Bedrock</b> Knowledge Bases を検索する（RAG）。<b>Amazon S3</b> の"
    "文書を取り込み、埋め込みベクトルを <b>Amazon OpenSearch Serverless</b> に保存する。",
    "ツールが必要になると、エージェントは <b>AgentCore Gateway</b> に MCP で接続し、ツール一覧の取得と"
    "呼び出しを行う。Gateway は AWS 上の Lambda 関数と、AWS Cloud の外にある社内 API を MCP ツールとして公開する。",
    "Gateway はツール側の認証に必要な API キーや OAuth トークンを <b>AgentCore Identity</b> から取得する。"
    "認証情報をエージェントのコードに持たせない。",
    "<b>AWS Lambda</b> のツール関数が <b>Amazon DynamoDB</b> の業務データを読み書きする。社内 API は"
    "社内のデータセンターにある既存の業務 API で、Gateway から AWS Cloud の境界を越えて呼び出す。",
    "Runtime 上のエージェントの実行トレースとメトリクスは <b>AgentCore Observability</b> を通じて "
    "<b>Amazon CloudWatch</b> に送られ、推論回数やツール呼び出しの失敗を追跡できる。",
], y0=36, spacing=100)

d.note("破線は認可情報の取得とトレースの送信、実線はリクエストとデータの流れ。", end + 4)
# No footer: the page ends 30 px under the AWS Cloud box (layout.md -> "Margins").

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
