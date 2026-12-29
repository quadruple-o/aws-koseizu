"""Worked example: on-premises data centre <-> AWS over Direct Connect (primary)
and Site-to-Site VPN (backup) into a Transit Gateway hub, with a shared
services VPC (Route 53 Resolver endpoints, AWS Managed Microsoft AD) and a
production VPC (internal ALB -> EC2 Auto Scaling group -> RDS PostgreSQL primary
and standby). Both VPCs span two Availability Zones; the production VPC has no
internet path.

Copy this file for any hub-and-VPCs diagram. The parts worth reusing are the
two VPCs of one width and one tier x-range, the bus from the hub to the
attachments, the loop back to the attachment for the outbound endpoint, and the
Auto Scaling group frame.

  * Each tier is ONE `subnet()` box with its zones in the label; every icon in it
    says its zones (`az="1a, 1c"`), and one role is one icon. The RDS primary
    (`1a`) and standby (`1c`) are two roles, so two icons.
  * The Auto Scaling group is a frame around ONE `instance2` glyph that says
    `1a, 1c`. The load balancer's edge ends on the frame and the database edge
    starts on it.

    python scripts/build.py examples/hybrid_dx_vpn_tgw.py -o /tmp/hybrid_dx_vpn_tgw.drawio.png

Layout grid (canvas 2460 x 1977, panel from x=1860)
---------------------------------------------------
Every box hugs what it holds (reference/layout.md -> "Margins"): the boxes nest
30 px apart at the sides and the bottom, and on top by their label bands - Cloud
50 / Region 50 / VPC 60. The canvas ends 30 px under the AWS Cloud box and the
panel starts 20 px right of it.

    rows                                            columns
    160  title rule                                  40  Corporate data center .. 430
    190  AWS Cloud .. 1947                          470  AWS Cloud .. 1840
    240  Region    .. 1917                          500  Region    .. 1810
    290  Shared services VPC .. 987 (697 tall)      600  Direct Connect / VPN glyphs
   1037  Production VPC      .. 1887 (850 tall)     770  Transit Gateway glyph (centre 794)
   1088  hub row = centre of the VPC stack           910  bus trunk, 40 px before the VPC
    834  Corporate data center .. 1342: centred on   950  VPCs .. 1780 (830 wide)
         the hub row                               1026  attachments (centre 1050)
                                                   1150  tiers .. 1750 (600 wide)
                                                   1450  the spine

    tiers    600 wide in both VPCs: twice the longest label's right end ("Private
             subnet (application)" ends 277 px in) plus 20 px, so that the drop
             through the application and data tiers passes beside it. 40 px
             apart, each sized to its content: the first glyph 60 or 80 px under
             its top (80 where a nw badge reaches up), 40 px from its lowest
             label to its bottom. Shared VPC: DNS 350..687, directory 727..957.
             Production VPC: load balancer 1097..1267, application 1307..1587,
             data 1627..1857
    band     200 px between the VPC border and the tiers: the attachment's label
             (121 px) keeps 40 px to each side, the glyph is centred 100 px in
    icon rows  430 inbound / 540 outbound endpoint (staggered: x=1276 and 1576,
             so that each label is 44 px from a tier border and the outbound loop
             runs under the inbound label), 807 the directory; 1157 ALB, 1427
             EC2, 1687 RDS (glyph tops)
    ASG frame  1270..1630 x 1367..1557: 60 px under the tier's top, 30 px over its
             bottom; 360 wide = twice (52 + its two-line label + 20), so the drop
             enters at the top centre beside the label. The instance glyph is
             60 px under its top, 23 px from its label to the bottom
    RDS      the primary on the spine, so that the drop from the frame is one
             straight line; the standby 200 px right of it, its label ending
             38 px before the tier's border
    on-premises  glyphs at x=120 (users 914, DNS/AD 1214, either side of the hub
             row) and the customer gateway at x=300 on the hub row
    lanes    x=240   users and the DNS/AD server merge into the customer gateway
             x=910   the Transit Gateway bus trunk
             x=1050  the outbound endpoint's loop up into the attachment
             x=1450  ALB -> ASG frame -> RDS primary, two straight lines (the
                     ALB's label is right of the glyph, so its bottom face is free)
             y=1711  the RDS replication, straight between the two icons
"""

import sys
from pathlib import Path

# The builder lives in the skill's scripts/ directory, resolved here relative to
# examples/ so that this file also runs on its own. In a copy, delete this
# sys.path line instead of pointing it at the plugin: scripts/build.py imports
# the builder before it runs the generator (SKILL.md step 4).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from awsdiagram import C, Diagram  # noqa: E402

# The canvas ends 30 px under the AWS Cloud box (1947) and the panel starts
# 20 px right of it (1840); the 600 px panel is 24 % of the width.
W, H = 2460, 1977
d = Diagram(width=W, height=H, panel_x=1860, panel_w=600, plain=True)

d.title(
    "オンプレミスと AWS のハイブリッド接続構成",
    "AWS Direct Connect を主回線、AWS Site-to-Site VPN をバックアップ回線として AWS Transit Gateway に接続する。<br>"
    "共有サービス VPC と本番 VPC は 2 つのアベイラビリティゾーンに置き、本番 VPC はインターネットに接続しない。",
)

# ---------------------------------------------------------------------- grid
# Columns, left to right. The VPC's left band (950..1150) holds the attachment
# glyph and its 121 px label with 40 px to each border; the tiers start there,
# and the VPC's right border is 30 px past them, because nothing runs in that
# band. Both VPCs have the same x-range, so the tiers line up.
ZONES = "1a, 1c"
X_VPC, W_VPC = 950, 830                   # both VPCs: 950..1780
X_ROW, W_ROW = 1150, 600                  # the tiers, in both VPCs
SP = X_ROW + W_ROW // 2                   # the spine, 1450: every icon of the chains
X_ATT = 1026                              # attachment band (glyph centre 1050)
X_STANDBY = SP + 200                      # the RDS standby, right of the primary
X_ONP, X_CGW = 120, 300                   # on-premises glyphs; the customer gateway

# Rows. The shared services VPC first, then the production VPC 50 px under it;
# each tier is its first icon row - 60 or 80 on top and its lowest label + 40 at
# the bottom, the VPC 60 above the first tier and 30 below the last.
Y_VPC_S, H_VPC_S = 290, 697               # 290..987
Y_VPC_P, H_VPC_P = 1037, 850              # 1037..1887
Y_INB, Y_OUTB = 430, 540                  # the two Resolver endpoints, staggered in their tier
Y_AD = 807                                # the directory tier
Y_ALB, Y_EC2, Y_RDS = 1157, 1427, 1687    # the production tiers, one icon row each
HUB_Y = 1064                              # hub row: glyph top; centre 1088 = middle of the VPC stack
VPN_Y = HUB_Y + 180                       # Site-to-Site VPN, one row under the hub
Y_USERS, Y_DNS = HUB_Y - 150, HUB_Y + 150  # the on-premises actors, either side of the hub row

# ---------------------------------------------------------------- boundaries
# The data center box is a peer of the AWS Cloud box on the far left. It hugs
# its own content - the label band, the users glyph 80 px under the top
# border, the DNS/AD server's two-line label 40 px above the bottom, 40 px
# from the widest label to each side - and is centred on the hub row
# (reference/layout.md -> "Hub and several VPCs"): 834..1342 around 1088.
d.group("onprem", "Corporate data center", 40, HUB_Y - 230, 390, 508, C.ONPREM, gricon="group_corporate_data_center")
# AWS Cloud 30 px under the title rule and 30 px past the Region on every other
# side; the Region 50 px above the first VPC and 30 px past the VPCs otherwise.
d.group("aws-cloud", "AWS Cloud", 470, 190, 1370, 1757, C.LINE, gricon="group_aws_cloud")
d.group("region", "ap-northeast-1", 500, 240, 1310, 1677, C.REGION, gricon="group_region", dashed=1, dash="3 1")

# Two VPCs of the same width, stacked 50 px apart.
d.group("vpc-s", "Shared services VPC<div>10.1.0.0/16</div>", X_VPC, Y_VPC_S, W_VPC, H_VPC_S, C.VPC, gricon="group_vpc2")
d.group("vpc-p", "Production VPC<div>10.2.0.0/16</div>", X_VPC, Y_VPC_P, W_VPC, H_VPC_P, C.VPC, gricon="group_vpc2")

# One box per tier per VPC, 40 px apart, each sized to its content (see the
# docstring), labelled by what the tier holds and never by its CIDR. Both load
# balancers here are internal, so their tier is private; the two private tiers
# of one VPC are told apart by a label.
for cid, tier, label, y, h in [
    # shared services VPC: one DNS tier (both Resolver endpoints) and one directory tier
    ("s-dns", "private", "Private subnet (DNS)", 350, 337),
    ("s-ad", "private", "Private subnet (directory)", 727, 230),
    # production VPC: load balancer / application / data tiers
    ("p-alb", "private", "Private subnet (load balancer)", 1097, 170),
    ("p-app", "app", None, 1307, 280),
    ("p-db", "data", None, 1627, 230),
]:
    d.subnet("sn-" + cid, X_ROW, y, W_ROW, h, tier, label=label, az=ZONES)

# Auto Scaling group: one dashed orange frame in the application tier around the
# one EC2 glyph, 60 px under the tier's top and 30 px above its bottom. 360 wide:
# the drop from the ALB enters its top centre beside the label.
d.frame("asg", "Auto Scaling<div>group</div>", SP - 180, 1367, 360, 190, C.ASG, gricon="group_auto_scaling_group")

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
# in a subnet of each zone (step 4), so it is one icon that says both zones, in
# the band between the VPC border and the tiers, on the icon row of the tier it
# feeds. Resource icon: the package has no service icon for it.
#
# Both labels go ABOVE the glyph, which a service name does not normally do
# (reference/layout.md -> "Where the label goes"): the SHARED VPC's attachment
# needs its bottom face for the outbound resolver endpoint's return, and the
# production one matches it because the two are the symmetric pair the reader
# compares across the stacked VPCs - one above and one below would read as a
# difference that is not there.
for cid, y in [("att-s", Y_INB), ("att-p", Y_ALB)]:
    d.icon(cid, "transit_gateway_attachment", "transit gateway<div>attachment</div>", X_ATT, y,
           C.NETWORK, label_above=True, az=ZONES)

# Shared services VPC. Route 53 Resolver only exists as a resource icon, so
# line art; Directory Service has a service icon and AWS Managed Microsoft AD
# is its product. A Resolver endpoint and a managed directory are each ONE
# resource with an address in each zone, so each is one icon that says both.
d.icon("inb", "route_53_resolver",
       "Amazon Route 53 Resolver<div><i>インバウンドエンドポイント</i></div>", SP - 174, Y_INB, C.NETWORK, az=ZONES)
d.icon("outb", "route_53_resolver",
       "Amazon Route 53 Resolver<div><i>アウトバウンドエンドポイント</i></div>", SP + 126, Y_OUTB, C.NETWORK, az=ZONES)
d.service("ad", "directory_service",
          "AWS Managed Microsoft AD<div><i>ドメインコントローラー</i></div>", SP - 24, Y_AD, C.SECURITY, az=ZONES)

# Production VPC. The ALB and the two database instances are ordinary service
# icons with the role in an italic sub-label; EC2 instances are the chip line
# art (instance2 - `instance` renders blank), which has no service icon. Long
# AWS names are broken with <div>, never shortened - the load balancer's `ALB`
# is the one short form the skill accepts.
# The load balancer and the Auto Scaling group's instances each run in both
# zones, so each is one icon that says them. The RDS primary and standby are
# different instances with different roles, so each has its own icon and zone.
# `ALB` with the role underneath, to the RIGHT of the glyph: the drop to the
# Auto Scaling group below is a straight vertical line from the glyph's bottom
# face, and a label under the glyph would block that face.
d.service("alb", "elastic_load_balancing", "ALB<div><i>内部向け</i></div>",
          SP - 24, Y_ALB, C.NETWORK, label_pos="right", az=ZONES)
d.icon("ec2", "instance2", "Amazon EC2<div><i>アプリケーション</i></div>", SP - 24, Y_EC2, C.COMPUTE, az=ZONES)
# The primary is on the spine, so the drop from the frame is one straight line;
# the standby stands 200 px to its right.
d.service("rds-a", "rds", "Amazon RDS for<div>PostgreSQL</div><div><i>プライマリ</i></div>",
          SP - 24, Y_RDS, C.DATABASE, az="1a")
d.service("rds-c", "rds", "Amazon RDS for<div>PostgreSQL</div><div><i>スタンバイ</i></div>",
          X_STANDBY - 24, Y_RDS, C.DATABASE, az="1c")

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
# spine - because the attachment, the load balancer and the Auto Scaling group
# are each one icon or frame.
d.edge("e9", "att-p", "alb", (1, 0.5), (0, 0.5))
# The load balancer's label is to its right, so its bottom face is free: the
# drop is one straight vertical line down the spine, from the ALB's bottom face
# centre to the Auto Scaling group frame's top centre, and on from the frame's
# bottom centre to the primary's top face. No waypoints.
d.edge("e10", "alb", "asg", (0.5, 1), (0.5, 0))
d.edge("e11", "asg", "rds-a", (0.5, 1), (0.5, 0))
# Synchronous replication primary -> standby: a straight dashed run from the
# primary's right face to the standby's left face (a bottom exit would cut the
# primary's label). The label only needs lifting off the line.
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
d.badge_near("b5", "5", "inb", "nw", dy=14)
d.badge_near("b6", "6", "outb", "ne")
d.badge_near("b7", "7", "ad", "ne")
d.badge_near("b8", "8", "alb", "sw")   # the label is to the right, the drop leaves the bottom centre
d.badge_near("b9", "9", "asg", "ne", dx=-12)   # the frame's top-left holds its label
d.badge_near("b10a", "10", "rds-a", "w", dy=-10)
d.badge_near("b10c", "10", "rds-c", "ne")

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
    "内部向けの <b>Application Load Balancer</b>（図中は ALB）に届く。ノードは 1a と 1c のプライベートサブネットに置かれる。",
    "ロードバランサーは <b>Amazon EC2 Auto Scaling</b> が管理するインスタンスへ要求を転送する。"
    "Auto Scaling group は 1a と 1c にまたがり、負荷と正常性に応じて台数を増減する。図ではインスタンスを 1 つにまとめている。",
    "<b>Amazon RDS for PostgreSQL</b> はプライマリを 1a、スタンバイを 1c に置く。プライマリの更新はスタンバイへ"
    "同期レプリケーションされ、障害時はスタンバイへ自動でフェイルオーバーする。スタンバイは読み取りには使えない。",
], y0=36, spacing=(H - 36 - 220) // 10)

d.note("サブネットは CIDR ではなく層ごとに 1 つの箱で描き、箱とアイコンのラベルにアベイラビリティゾーンを書いている"
       "（1a は ap-northeast-1a）。両ゾーンにまたがる 1 つのリソース（VPC アタッチメント、Resolver エンドポイント、"
       "ディレクトリ、ロードバランサー、Auto Scaling group のインスタンス）は 1 つのアイコンにまとめ、"
       "ゾーンごとに実体が違う RDS のプライマリとスタンバイだけを分けている。"
       "破線は Amazon RDS の同期レプリケーションを表す。DNS と認証の戻り通信も同じ回線を通る。", end + 4)

d.save()   # to the path scripts/build.py passes; run on its own it writes nothing
