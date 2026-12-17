"""Worked example: on-premises data centre <-> AWS over Direct Connect (primary)
and Site-to-Site VPN (backup) into a Transit Gateway hub, with a shared
services VPC (Route 53 Resolver endpoints, AWS Managed Microsoft AD) and a
production VPC (internal ALB -> EC2 Auto Scaling group -> RDS Multi-AZ). Both
VPCs span two Availability Zones; the production VPC has no internet path.

Copy this file for any hub-and-VPCs diagram. The parts worth reusing are the
stacked-VPC grid, the bus from the hub to the attachments, the loop over the
row for the outbound endpoint, and the Auto Scaling group frame.

    python scripts/build.py examples/hybrid_dx_vpn_tgw.py -o /tmp/hybrid_dx_vpn_tgw.drawio.png

Layout grid (canvas 2820 x 2280, panel from x=2220)
---------------------------------------------------
Every box hugs what it holds (reference/layout.md -> "Margins"): the canvas
ends 30 px under the AWS Cloud box and the panel starts 20 px right of it;
the boxes nest 30 px apart at the sides and the bottom, and on top by their
label bands - Cloud 50 / Region 50 / VPC 60 / AZ 70 px. Nothing sits under
the drawing: no footer line.

    rows                                             columns
    160  title rule                                   40  Corporate data center .. 430
    190  AWS Cloud .. 2250                           470  AWS Cloud .. 2200
    240  Region    .. 2220                           500  Region    .. 2170
    290  Shared services VPC .. 1100 (810 tall)      600  Direct Connect / VPN glyphs
   1150  Production VPC      .. 2190 (1040 tall)     770  Transit Gateway glyph (centre 794)
   1240  hub row = centre of the VPC stack (290..    910  bus trunk, 40 px before the VPC
         2190); Transit Gateway glyph top 1216       950  VPCs .. 2140 (30 px past the AZ boxes)
   1396  Site-to-Site VPN glyph, 180 px under the   1026  attachments (centre 1050) in the
         hub                                              200 px band between the VPC border
    986  Corporate data center .. 1494: centred on        and the AZ boxes: their two-line
         the hub row, users glyph 80 px under its         label is 121 px wide and keeps
         top border, 40 px under its lowest label         40 px to each border
    AZ columns   1150..1490 and 1770..2110 in both VPCs, 70 px above the tier
                 rows and 30 below them, with a 280 px corridor between them.
                 Zones are COLUMNS and tiers are ROWS, so both AZ labels sit on
                 the top border above every tier and need no nudging
    tier rows    1210..2050 wide (60 px inside each AZ box): ONE box per tier
                 for the VPC, crossing the corridor, 40 px apart. Shared VPC:
                 resolver endpoints 420..770, directory 810..1040. Production
                 VPC: load balancer 1280..1530, application 1570..1850, data
                 1890..2130. Each row is sized to its content: 80 px from its
                 top to the first corridor glyph (a nw badge then clears the
                 border by 40) and 40 px from its lowest label to its bottom
    icon rows    500 / 640 the two Resolver endpoints, 890 the directory;
                 1390 ALB, 1700 EC2, 1980 RDS (glyph tops)
    corridor     1630 is its centre, and every resource that spans the zones is
                 one icon on it: the attachment feeds the first tier of each VPC
                 in a straight line, and the production chain is a straight drop
    zone halves  1400 and 1860: the RDS primary and standby, the only per-zone
                 icons here. 1400 keeps the drop into the primary clear of the
                 data tier's own label (1262..1377)
    icon x       1026 attachments;  1606 everything on the corridor
    ALB box      multi_az() 1430..1830 x 1310..1500, crossing both AZ borders:
                 30 px under the tier's top, the glyph 80 px under the box's
                 top, its label to the RIGHT of the glyph so the drop to the
                 instance is one straight line, its badge at sw; 30 px above the tier's
    ASG frame    1260..1980 x 1640..1820, crossing both AZ borders, 70 px under
                 the tier's top and 30 above its bottom; its label (1312..1459)
                 ends inside the left AZ box
    on-premises  glyphs at x=120 (users 1066, DNS/AD 1366, either side of the
                 hub row) and the customer gateway at x=300 on the hub row
    lanes        x=240   users and the DNS/AD server merge into the customer gateway
                 x=910   the Transit Gateway bus trunk
                 x=1630  the ALB drop: one straight line from the ALB's bottom face
                         to the instance's top face (the ALB's label is to the
                         right of the glyph, so its bottom face is free)
                 x=1400  EC2 -> RDS primary turns down at the primary's centre
                 y=2004  RDS replication is a straight run between the two halves
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

# The canvas ends 30 px under the AWS Cloud box (2250) and the panel starts
# 20 px right of it (2200); the 600 px panel is 21 % of the width.
W, H = 2820, 2280
d = Diagram(width=W, height=H, panel_x=2220, panel_w=600, plain=True)

d.title(
    "オンプレミスと AWS のハイブリッド接続構成",
    "AWS Direct Connect を主回線、AWS Site-to-Site VPN をバックアップ回線として AWS Transit Gateway に接続し、"
    "共有サービス VPC と本番 VPC を 2 つのアベイラビリティゾーンに配置する。<br>"
    "本番 VPC はインターネットに接続しない（internet gateway も NAT gateway も置かない）。",
)

# ---------------------------------------------------------------------- grid
# Columns, left to right. The VPC's left band (950..1150) holds the attachment
# glyph and its 121 px label with 40 px to each border; the AZ boxes start
# there, the tier rows 60 px inside them, and the VPC's right border is 30 px
# past the AZ boxes, because nothing runs in that band.
X_VPC, W_VPC = 950, 1190                  # both VPCs: 950..2140
X_AZ_A, X_AZ_C, W_AZ = 1150, 1770, 340    # AZ columns; 1490..1770 is the 280 px corridor
X_ROW, W_ROW = 1210, 840                  # tier rows: 60 px inside each AZ box
X_ATT, X_COR = 1026, 1606                 # attachment band (centre 1050), corridor centre (1630)
X_DB_A, X_DB_C = 1376, 1836               # the two zone halves of the data tier
X_ONP, X_CGW = 120, 300                   # on-premises glyphs; the customer gateway

# Rows. The shared services VPC first, then the production VPC 50 px under it;
# each tier row is its first icon row - 80 on top and its lowest label + 40 at
# the bottom, the AZ boxes 70 above the rows and 30 below, the VPC 60 above the
# AZ boxes and 30 below.
Y_VPC_S, H_VPC_S = 290, 810               # 290..1100
Y_VPC_P, H_VPC_P = 1150, 1040             # 1150..2190
Y_INB, Y_OUTB = 500, 640                  # the two Resolver endpoints, stacked in their tier
Y_AD = 890                                # the directory tier
Y_ALB, Y_EC2, Y_RDS = 1390, 1700, 1980    # the production tiers, one icon row each
HUB_Y = 1216                              # hub row: glyph top; centre 1240 = middle of the VPC stack
VPN_Y = HUB_Y + 180                       # Site-to-Site VPN, one row under the hub
Y_USERS, Y_DNS = HUB_Y - 150, HUB_Y + 150  # the on-premises actors, either side of the hub row

# ---------------------------------------------------------------- boundaries
# The data center box is a peer of the AWS Cloud box on the far left. It hugs
# its own content - the label band, the users glyph 80 px under the top
# border, the DNS/AD server's two-line label 40 px above the bottom, 40 px
# from the widest label to each side - and is centred on the hub row
# (reference/layout.md -> "Hub and several VPCs"): 986..1494 around 1240.
d.group("onprem", "Corporate data center", 40, HUB_Y - 230, 390, 508, C.ONPREM, gricon="group_corporate_data_center")
# AWS Cloud 30 px under the title rule and 30 px past the Region on every other
# side; the Region 50 px above the first VPC and 30 px past the VPCs otherwise.
d.group("aws-cloud", "AWS Cloud", 470, 190, 1730, 2060, C.LINE, gricon="group_aws_cloud")
d.group("region", "ap-northeast-1", 500, 240, 1670, 1980, C.REGION, gricon="group_region", dashed=1, dash="3 1")

# Two VPCs of the same width, stacked 50 px apart. Inside each, the zones are
# columns and the tiers rows, so both AZ labels sit above every tier and the
# corridor between the columns carries everything that spans the zones.
d.group("vpc-s", "Shared services VPC<div>10.1.0.0/16</div>", X_VPC, Y_VPC_S, W_VPC, H_VPC_S, C.VPC, gricon="group_vpc2")
d.group("vpc-p", "Production VPC<div>10.2.0.0/16</div>", X_VPC, Y_VPC_P, W_VPC, H_VPC_P, C.VPC, gricon="group_vpc2")

# One box per tier per VPC - not one per AZ - as rows crossing the corridor.
# Labelled by what the tier holds and never by its CIDR; both load balancers
# here are internal, so their tier is private. Rows are 40 px apart and each
# is sized to its content (see the docstring).
for cid, tier, label, y, h in [
    # shared services VPC: one DNS tier (both Resolver endpoints) and one directory tier
    ("s-dns", "private", "Private subnet<div>resolver endpoints</div>", 420, 350),
    ("s-ad", "private", "Private subnet<div>directory</div>", 810, 230),
    # production VPC: load balancer / application / data tiers
    ("p-alb", "private", "Private subnet<div>load balancer</div>", 1280, 250),
    ("p-app", "app", None, 1570, 280),
    ("p-db", "data", None, 1890, 240),
]:
    d.subnet("sn-" + cid, X_ROW, y, W_ROW, h, tier, label=label)

# The AZ boxes come after the tiers, so their dashed borders stay whole across
# the fills. 70 px above the first tier row (the two-line AZ label) and 30 px
# under the last one.
d.az("s-az-a", "Availability Zone<div>ap-northeast-1a</div>", X_AZ_A, 350, W_AZ, 720)
d.az("s-az-c", "Availability Zone<div>ap-northeast-1c</div>", X_AZ_C, 350, W_AZ, 720)
d.az("p-az-a", "Availability Zone<div>ap-northeast-1a</div>", X_AZ_A, 1210, W_AZ, 950)
d.az("p-az-c", "Availability Zone<div>ap-northeast-1c</div>", X_AZ_C, 1210, W_AZ, 950)

# The load balancer is one icon on the corridor, so a grey multi_az() box says
# what the icon cannot: it has a node in the private subnet of both zones. The
# box carries its label on the TOP border, 30 px under the tier's top; the
# glyph sits 80 px under the box's top so its ne badge clears that label, and
# the box reaches down to 1500 so the icon's own two-line label (1440..1478)
# stays inside it, 30 px above the tier's bottom (1530).
d.multi_az("mz-alb", 1430, 1310, 400, 190)

# Auto Scaling group: one dashed orange frame inside the application tier,
# crossing both AZ borders, with the one EC2 glyph centred on the corridor.
# 70 px under the tier's top and 30 px above its bottom; its label ends at
# about 1459, inside the left AZ box (..1490), so the dashed AZ line misses it.
d.frame("asg", "Auto Scaling group", 1260, 1640, 720, 180, C.ASG, gricon="group_auto_scaling_group")

# --------------------------------------------------------------------- icons
# On-premises. Generic actors and the customer gateway (a VPC resource with no
# service icon) are line art. The customer gateway's label goes above so that
# its bottom face is free for the VPN edge. The users sit 150 px above the hub
# row and the DNS/AD server 150 px below it, so the data center box stays
# short and centred on the hub.
d.icon("users", "illustration_users", "業務ユーザー", X_ONP, Y_USERS, C.DARK)
d.icon("dns-ad", "traditional_server", "社内 DNS<div>Active Directory</div>", X_ONP, Y_DNS, C.DARK)
d.icon("cgw", "customer_gateway", "customer gateway", X_CGW, HUB_Y, C.NETWORK, label_above=True)

# Connectivity services in the Region. The hub's label is above: left face
# Direct Connect, bottom face VPN, right face the bus to the attachments.
d.service("dx", "direct_connect", "AWS Direct Connect<div><i>主回線</i></div>", 600, HUB_Y, C.NETWORK)
d.service("vpn", "site_to_site_vpn", "AWS Site-to-Site VPN<div><i>バックアップ回線</i></div>", 600, VPN_Y, C.NETWORK)
d.service("tgw", "transit_gateway", "AWS Transit Gateway", 770, HUB_Y, C.NETWORK, label_above=True)

# One Transit Gateway VPC attachment per VPC - it is one resource with an ENI
# in a subnet of each zone (step 4), so it is one icon, in the band between the
# VPC border and the AZ boxes, on the icon row of the tier it feeds.
# Resource icon: the package has no service icon for it.
#
# Both labels go ABOVE the glyph, which a service name does not normally do
# (reference/layout.md -> "Where the label goes"): the SHARED VPC's attachment
# needs its bottom face for the outbound resolver endpoint's return, and the
# production one matches it because the two are the symmetric pair the reader
# compares across the stacked VPCs - one above and one below would read as a
# difference that is not there.
for cid, y in [("att-s", Y_INB), ("att-p", Y_ALB)]:
    d.icon(cid, "transit_gateway_attachment", "transit gateway<div>attachment</div>", X_ATT, y,
           C.NETWORK, label_above=True)

# Shared services VPC. Route 53 Resolver only exists as a resource icon, so
# line art; Directory Service has a service icon and AWS Managed Microsoft AD
# is its product. The endpoints sit on the column centres of the production
# VPC below, so the icons line up across both VPCs.
# A Resolver endpoint and a managed directory are each ONE resource with an
# address in each zone, so each is one icon on the corridor.
d.icon("inb", "route_53_resolver",
       "Amazon Route 53 Resolver<div><i>インバウンドエンドポイント</i></div>", X_COR, Y_INB, C.NETWORK)
d.icon("outb", "route_53_resolver",
       "Amazon Route 53 Resolver<div><i>アウトバウンドエンドポイント</i></div>", X_COR, Y_OUTB, C.NETWORK)
d.service("ad", "directory_service",
          "AWS Managed<div>Microsoft AD</div><div><i>ドメインコントローラー</i></div>", X_COR, Y_AD, C.SECURITY)

# Production VPC. The ALB and the two database instances are ordinary service
# icons with the role in an italic sub-label; EC2 instances are the chip line
# art (instance2 - `instance` renders blank), which has no service icon. Long
# AWS names are broken with <div>, never shortened - the load balancer's `ALB`
# is the one short form the skill accepts.
# The load balancer and the Auto Scaling group each span both zones, so each
# is one icon on the corridor. The RDS primary and standby are different
# instances with different roles, so they stay one per zone, each in its half
# of the data tier.
# `ALB` with the role underneath, to the RIGHT of the glyph: the drop to the
# instance below is a straight vertical line from the glyph's bottom face, and
# a label under the glyph would block that face. The 280 px corridor holds the
# label (1664..~1720) beside the glyph; its right face is otherwise free.
d.service("alb", "elastic_load_balancing", "ALB<div><i>内部向け</i></div>",
          X_COR, Y_ALB, C.NETWORK, label_pos="right")
d.icon("ec2", "instance2", "Amazon EC2<div><i>アプリケーション</i></div>", X_COR, Y_EC2, C.COMPUTE)
d.service("rds-a", "rds", "Amazon RDS for<div>PostgreSQL</div><div><i>プライマリ</i></div>",
          X_DB_A, Y_RDS, C.DATABASE)
d.service("rds-c", "rds", "Amazon RDS for<div>PostgreSQL</div><div><i>スタンバイ</i></div>",
          X_DB_C, Y_RDS, C.DATABASE)

# --------------------------------------------------------------------- edges
HUB_CY = HUB_Y + 24
VPN_CY = VPN_Y + 24
TRUNK_X = 910          # 40 px before the VPC border
LANE_ONP = 240         # between the on-premises labels (..211) and the customer gateway's (260..)

# On-premises: fan-in. Users and the DNS/AD server both enter the customer
# gateway's left face centre down one lane; the arrowheads coincide.
d.edge("e1a", "users", "cgw", (1, 0.5), (0, 0.5), points=[(LANE_ONP, Y_USERS + 24), (LANE_ONP, HUB_CY)])
d.edge("e1b", "dns-ad", "cgw", (1, 0.5), (0, 0.5), points=[(LANE_ONP, Y_DNS + 24), (LANE_ONP, HUB_CY)])
# Primary: straight through Direct Connect into the hub's left face.
d.edge("e2", "cgw", "dx", (1, 0.5), (0, 0.5))
d.edge("e4", "dx", "tgw", (1, 0.5), (0, 0.5))
# Backup: out of the customer gateway's bottom face (label above), one row
# down into the VPN, then up into the hub's bottom face.
d.edge("e3", "cgw", "vpn", (0.5, 1), (0, 0.5), points=[(X_CGW + 24, VPN_CY)])
d.edge("e5", "vpn", "tgw", (1, 0.5), (0.5, 1), points=[(794, VPN_CY)])
# Bus: one exit from the hub's right face, a trunk 40 px before the VPC
# border, one branch per attachment ending on its left face centre.
for cid, tgt, y in [("e6s", "att-s", Y_INB), ("e6p", "att-p", Y_ALB)]:
    d.edge(cid, "tgw", tgt, (1, 0.5), (0, 0.5), points=[(TRUNK_X, HUB_CY), (TRUNK_X, y + 24)])
# Shared services VPC: queries reach the inbound endpoint from the attachment
# along the row of the first tier, a straight line into its left face.
d.edge("e7", "att-s", "inb", (1, 0.5), (0, 0.5))
# The outbound endpoint's forwarded queries go back out of its left face, along
# its own row (its bottom face is the label, and its top face would have to
# hop the inbound icon), and up into the attachment's bottom face (its label
# is above).
d.edge("e8", "outb", "att-s", (0, 0.5), (0.5, 1), points=[(X_ATT + 24, Y_OUTB + 24)])
# Production VPC: one straight chain - along the first tier's row, then down the
# corridor - because the attachment, the load balancer and the Auto Scaling
# group are each one icon.
# The database is not: the edge turns down the channel between the application
# and data tiers into the primary's left face.
d.edge("e9", "att-p", "alb", (1, 0.5), (0, 0.5))
# The load balancer's label is to its right, so its bottom face is free: the
# drop is one straight vertical line down the corridor centre (x=1630), from
# the ALB's bottom face centre to the instance's top face centre, no waypoints.
d.edge("e10", "alb", "ec2", (0.5, 1), (0.5, 0))
d.edge("e11", "ec2", "rds-a", (0, 0.5), (0.5, 0),
       points=[(X_DB_A + 24, Y_EC2 + 24)])
# Synchronous replication primary -> standby: a straight dashed run from the
# primary's right face to the standby's left face across the corridor (a
# bottom exit would cut the primary's label). The midpoint is the corridor
# centre, so the label only needs lifting off the line.
d.edge("e12", "rds-a", "rds-c", (1, 0.5), (0, 0.5), dashed=1,
       label="レプリケーション", label_dy=-22)

# -------------------------------------------------------------------- badges
# badge_near() glues each badge to its icon. The hub's label is above, so its
# badge hugs the bottom-left corner of the glyph (clear of the VPN edge that
# enters the bottom face); the outbound endpoint takes ne because its loop
# leaves the left face just under the nw spot.
d.badge_near("b1a", "1", "users", "nw")
d.badge_near("b1b", "1", "dns-ad", "nw")
d.badge_near("b2", "2", "dx", "nw")
d.badge_near("b3", "3", "vpn", "nw")
d.badge_near("b4", "4", "tgw", "sw", dx=-8)
d.badge_near("b5", "5", "inb", "nw")
d.badge_near("b6", "6", "outb", "ne")
d.badge_near("b7", "7", "ad", "nw")
d.badge_near("b8", "8", "alb", "sw")   # the label is to the right, the drop leaves the bottom centre
for sfx in ("a", "c"):
    # dy: the data tier's own label sits just inside its top border, and a bare
    # `nw` badge lands 8 px under it - close enough to read as touching.
    d.badge_near("b10" + sfx, "10", "rds-" + sfx, "nw", dy=10)
d.badge_near("b9", "9", "asg", "ne", dx=-12)   # the frame's top-left holds its label

# --------------------------------------------------------------- right panel
# A tall canvas: pass spacing, or the default caps at 150 px and the lower
# panel stays empty. (height - 36 - 220) // N spreads the steps so the note
# lands at the bottom of the panel.
end = d.steps([
    "業務ユーザーと社内 DNS / Active Directory からの通信は、データセンターの <b>customer gateway</b>"
    "（ルーター）から AWS へ向かう。オンプレミス側の経路は BGP で広報する。",
    "主回線は <b>AWS Direct Connect</b>。Direct Connect gateway に transit 仮想インターフェイスで接続し、"
    "その Direct Connect gateway を <b>AWS Transit Gateway</b> に関連付ける。",
    "バックアップ回線は <b>AWS Site-to-Site VPN</b>。Transit Gateway に VPN アタッチメントとして直接接続する。"
    "BGP のローカルプリファレンスなどで Direct Connect を優先し、障害時は VPN に切り替わる。",
    "<b>AWS Transit Gateway</b> がハブになり、オンプレミスと 2 つの VPC の間を経路制御する。"
    "VPC アタッチメントは各アベイラビリティゾーンのサブネットに ENI を置く。",
    "共有サービス VPC の <b>Amazon Route 53 Resolver</b> インバウンドエンドポイントは、オンプレミス DNS から"
    "転送された AWS 側ドメインの問い合わせを受け取る。エンドポイントは 2 つのゾーンに IP アドレスを持つ。",
    "アウトバウンドエンドポイントは、転送ルールに従って社内ドメインの問い合わせをオンプレミス DNS へ転送する。"
    "ルールは本番 VPC にも関連付けて共有できる。",
    "<b>AWS Managed Microsoft AD</b> は 2 つのゾーンにドメインコントローラーを配置する。オンプレミスの "
    "Active Directory とは信頼関係を結び、認証トラフィックはこの回線を通る。",
    "本番 VPC には internet gateway も NAT gateway も無い。オンプレミスからの要求は Transit Gateway 経由で"
    "内部向けの <b>Application Load Balancer</b> に届く。ノードは各ゾーンのプライベートサブネットに置かれる。",
    "ロードバランサーは <b>Amazon EC2 Auto Scaling</b> が管理するインスタンスへ要求を転送する。"
    "Auto Scaling group は 2 つのゾーンにまたがり、負荷と正常性に応じて台数を増減する。",
    "<b>Amazon RDS for PostgreSQL</b> はマルチ AZ 配置。プライマリの更新は別ゾーンのスタンバイへ同期"
    "レプリケーションされ、障害時はスタンバイへ自動でフェイルオーバーする。スタンバイは読み取りには使えない。",
], y0=36, spacing=(H - 36 - 220) // 10)

d.note("サブネットは CIDR ではなく層で分けて描き、層ごとに 1 つの箱が両アベイラビリティゾーンにまたがる。"
       "両ゾーンにまたがる 1 つのリソース（VPC アタッチメント、Resolver エンドポイント、ディレクトリ、"
       "ロードバランサー、Auto Scaling group）はアイコンも 1 つだけ、2 つのゾーンの中間に置いた。"
       "ゾーンごとに実体が違う RDS のプライマリとスタンバイだけをゾーンごとに描いている。"
       "破線は Amazon RDS の同期レプリケーションを表す。DNS と認証の戻り通信も同じ回線を通る。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
