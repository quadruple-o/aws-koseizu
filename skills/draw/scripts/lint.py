"""Geometric lint for diagrams written by awsdiagram.py - run it after save().

    python scripts/lint.py diagram.drawio.png [more ...]

Takes the .drawio.png that build.py ships (the diagram is inside it) or a plain .drawio.
Reads the uncompressed XML (absolute geometry, container=0, as the builder writes it)
and reports, per file:

  E  structure           not well-formed XML, no <mxfile>/<diagram>/<mxGraphModel>, compressed diagram,
                         root cell 0 or layer 1 missing, a vertex without <mxGeometry>, no page size,
                         a vertex nested in another cell (every cell is a child of layer 1, with
                         absolute geometry - the builder writes it that way)
  W  structure           mxGraphModel sets a background colour (unreadable on a dark canvas)
  W  small-font          a vertex uses fontSize below 10
  E  duplicate-id        two cells share an id (draw.io renames one and silently drops the edges)
  E  dangling-edge       edge source/target id does not exist
  E  unknown-stencil     shape / grIcon / resIcon not in reference/aws4-shapes.json
  W  stencil-superseded  a stencil whose artwork was replaced (quicksight, certificate_manager,
                         cloudwatch, group_vpc ...): the message names the current one
                         (reference/icons.md -> "Names that draw the wrong thing")
  W  stencil-empty       a name the registry keeps for older generators although it has no picture (iam, kms,
                         iam_role, sso ...): it draws an empty square. The message names the call to use
  W  resource-as-service a stencil that exists only as a resource (line-art) icon - cloudfront_functions,
                         lambda_function, queue ... - drawn with service(), the filled square AWS never
                         ships for it: use icon()
  W  service-as-resource the line art of a part (cloudwatch_logs, queue, topic, lambda_function) under the name of the
                         product ("Amazon CloudWatch Logs"): service("cloudwatch_2"), "sqs", "sns", "lambda"
  W  engine-icon         the glyph of one ElastiCache engine (elasticache_for_valkey ...) in a diagram that has
                         no other engine: service("elasticache") with the engine in the italic sub-label. Or a
                         wordmark as an icon (rds_mysql_instance, aurora_instance ...): service("rds"), service("aurora")
  W  service-colour      a service square in another colour than the official icon (AWS WAF in the purple of the
                         CloudFront beside it): the message names the constant (reference/icons.md -> "Colour
                         per service")
  W  aws-publication     a text claims the page is an AWS publication: the "AWS Reference Architecture"
                         wordmark, the review line, Amazon's copyright notice. Stays out even when the
                         request asks for it (reference/style.md -> "Branding")
  W  branding            the AWS Cloud box uses the logo form (group_aws_cloud_alt), or a text carries a
                         copyright line or a "not an official AWS publication" disclaimer: drawn only
                         when the request asks for it (reference/style.md -> "Branding")
  W  account-id          a text carries a 12-digit account ID or an ARN: label accounts and roles
                         by what they are for (Production account)
  W  onprem-in-cloud     a Corporate data center / on-premises box, or a traditional_server /
                         office_building icon, sits inside the AWS Cloud box: what is not on AWS is
                         drawn outside it (reference/layout.md -> "Services outside the VPC")
  E  out-of-page         a cell box or an edge waypoint leaves the page (viewer scales the render down)
  W  label-out-of-page   an estimated label box leaves the page
  W  overlap             two painted boxes overlap (label/label, label/icon, label/badge, icon/icon)
  W  edge-crosses-label  an edge segment passes through a label box (its own edge label excluded)
  W  edge-crosses-icon   an edge segment passes through an icon glyph that is not its terminal
  W  edge-through-label-face  the edge leaves/enters through the face the label sits on
  W  badge-near-edge     a step badge is closer than 10 px to an edge (layout.md: keep ~10 px clear)
  W  badge-near-label    a step badge is closer than 10 px to a label it does not own - the gap
                         a render shows is smaller than the estimate, so near-misses read as
                         touching (a `ne` badge under a stage box's centred label)
  W  badge-without-step  a number on the diagram has no step of that number in the panel
  W  step-without-badge  a step in the panel has no badge of that number on the diagram
  W  zone-twins          two icons of one VPC share a stencil and a label, the zones apart: the same role is
                         ONE icon that says its zones ("(2AZ)"), a NAT gateway included. Different
                         roles (writer / reader) say the role. Tasks, Pods and containers in a cluster may
                         be several where the node or the task names the zone. I instead of W outside a VPC
  W  zone-missing        a VPC with subnet boxes has a subnet, or an icon in one, that does not say its
                         Availability Zones: az="1a, 1c" (or "2AZ" when the names are not known). An icon in
                         a Node / EC2 / service box that says them is fine
  W  zone-outside-vpc    an icon on the border of a VPC or outside every VPC says a zone ("(2AZ)" on the internet
                         gateway): only what stands in a VPC is in a zone (layout.md -> "Zone labels")
  W  az-frame            an az() or multi_az() box: the zones are in the labels, not in frames
  W  container-levels    ECS or EKS in a subnet without its levels: cluster > service > task, cluster > Node >
                         Pod (layout.md -> "ECS and EKS"). Services and Deployments cross the machines they run
                         on: a task or Pod beside every machine, or a service inside one machine, is wrong too
  W  endpoint-from-outside  an edge joins the box of VPC endpoints to something outside every VPC, which reaches
                         the service without them: draw the edge to the icon in the box
  W  endpoint-fan-out    three or more edges from one icon inside a VPC to icons that all sit outside
                         it, to its right: the services reached over VPC endpoints are ONE stage()
                         box labelled "VPC エンドポイント経由" with ONE arrow, not an arrow per service
  W  store-without-client the icons of one service (a cache primary and its replica, two database
                         instances) are wired only to each other: nothing uses them. Draw the edge
                         from the application that reads and writes them
  W  tier-detour         an edge between two things that sit in the subnet tiers of one VPC (the
                         application -> database path) has a bend outside the x-range of the tier
                         boxes: it runs down a lane beside the tiers instead of through them
                         (reference/layout.md -> "The application -> database path")
  W  gateway-off-border  an internet gateway whose centre is not on the border of a VPC, although it stands
                         in one or an edge of it leads into one. One that nothing ties to a VPC box is
                         left alone, and so is one on the border of another VPC than its own
  W  global-in-region    an IAM / role / Route 53 / CloudFront / Global Accelerator icon sits inside a
                         Region box: global services belong to the account or the AWS Cloud, outside it
  I  icon-unwired        an icon with no edge to it or from it (nor to a box that holds it). Only NAT
                         gateways are left unwired on purpose; every other service the request relates
                         to another one is wired, a dashed edge for logs, pulls and replication
  I  edge-shared-exit    two edges leave one vertex at the SAME point, so their first segment is
                         drawn twice. Right for a bus (one client, several destinations); wrong
                         where the house style wants one arrow per target - look at the render
  W  edge-overlap        two edges with different sources AND different targets are drawn on top
                         of each other for more than 10 px: the reader sees one line. (Two edges
                         with the same source - a bus sharing its trunk - or the same target -
                         a fan-in sharing its way in - are not reported, however long the
                         shared stretch, unless one of them has a head at both ends and the
                         other has not: the shared stretch then points both ways for both)
  W  edge-parallel-close two edges run side by side less than 8 px apart for more than 40 px:
                         at 1x they merge into one thick line
  I  edge-parallel-close ... 8 px or more but under 20 px apart for more than 100 px: a bundle.
                         Right for the short fan out of one face (layout.md asks for ~12 px
                         there); over a long run look at the render and consider separate lanes
  W  text-overflow       estimated wrapped height of a text block exceeds its box
  W  panel-intrusion     a non-panel cell overlaps the step panel (e.g. the title rule)
  W  subnet-cidr         a subnet label carries a CIDR (by default a subnet says its tier and zones)
  W  subnet-unfilled     a subnet box has no fill (subnet() tints public and private tiers)
  W  subnet-tier         one tier drawn as two boxes: two subnets of one kind in a VPC that name different
                         zones, stand side by side, or are both public. Two private tiers with the same
                         label and zones, one above the other, are right
  W  subnet-per-az       a subnet box sits inside one Availability Zone box of a VPC that has several
  W  multi-az-many-icons a multi_az() redundancy box holds more than one icon
  W  frame-restates-icon a dashed frame holds exactly one icon with the frame's own glyph: one thing named
                         twice (an "Aurora DB cluster" box around one Aurora icon). Drop the frame
  W  lb-outside-subnet   a diagram that draws a public subnet has a load balancer glyph outside
                         every subnet, or an internet-facing one inside a private subnet
  W  label-crosses-border  a label box, or the icon in a box's corner, is crossed by the border line of another box
  W  label-too-close     the name of a box or the label of an edge is under 12 px from an icon (a stage box's name
                         on top of its first icon), the name of a box under 10 px from a border inside it, any
                         label under 6 px from another icon or a border, or a label under 12 px above or below
                         another one or the name of the box it stands in: the two read as one name
  W  box-over-border     a frame, a node or a stage box stands mostly inside a subnet, a VPC, a Region, an account or
                         the AWS Cloud and sticks out over its border; or a box inside one of them has a side on
                         that border (under 8 px), so that the two lines read as one
  W  arrowhead-off-centre  entry point is not one of the four face centres (review-checklist item 1
                         is 必須: every arrowhead lands on a face centre; only TAILS may fan out)
  W  edge-jog            the waypoint next to an end is 1 to 16 px off the line through that end: the edge makes a
                         small step there, and an arrowhead lies sideways on the icon
  I  exit-off-centre     exit point is not a face centre (allowed by layout.md, listed for review)
  I  edge-near-border    an edge runs parallel to a group border closer than 20 px
  W  page-margin         more than 60 px of empty page beyond the drawing on one side (the step
                         panel is not page: the right margin is measured to it). I instead of W
                         under the drawing when the panel's own text needs the height
  W  stage-form          a dashed grey box drawn with group() instead of stage(): its label is not
                         centred on the top border, so it is not the stage box of the house style.
                         Use d.stage() and move the edge, not the label
  W  agentcore-in-tile   a bedrock_agentcore icon inside a pale filled tile() box: an AgentCore
                         capability is a plain icon labelled "AgentCore Runtime", no box around it
                         (reference/icons.md -> "One service, many instances")
  W  loose-box           a boundary's border is more than 60 px (its top border: 100 px, for the
                         label band) from the nearest thing inside it - the box is bigger than what
                         it holds (layout.md -> "Margins"). The left and right borders may be further out
                         when the box is only as wide as its label needs beside an edge that enters at the
                         top centre; subnet tiers share one width, so one tier that needs it is enough. A name
                         that stands left of the contents (a node's row) counts as contents

A W that is there because the user asked for it - a CIDR on a subnet, zone frames - is reported as I with
"asked for by the user": the generator declares it with d.asked("<check>", "<the user's words>"). ASKABLE
below lists the checks that can be asked for. The other W are things that touch, overlap, run over each
other or do not fit their place, the file's structure, and aws-publication: those are fixed whoever asks.

Everything is an approximation:
  * text width = sum of per-character-class widths x fontSize (Helvetica-like: lower 0.52 em,
    upper 0.68, digit 0.56, space 0.28, CJK/fullwidth 1.0); line height = 1.2 x fontSize.
    Inline <b> is ignored (about +5%).
  * edge routes are rebuilt from exit/entry points and waypoints with a simple orthogonal
    router (straight if aligned, else L towards the entry face, or a Z at the midpoint for
    facing faces). draw.io's router can differ when waypoints are not axis-aligned with the
    terminals.
  * label boxes follow draw.io's placement rules (bottom label starts 2 px under the glyph,
    right label 10 px right of it, group label at spacingLeft/4 px; a centred group label
    - a stage box - is centred in the text area between spacingLeft and spacingRight,
    so a frame border or an edge through the middle of its top border is caught;
    verticalAlign=bottom puts it along the bottom border instead).
Exit code 1 if any E was reported. Warnings are approximations: look at
the render before acting on one, but do look.
"""
from __future__ import annotations

import html
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawio_png import read_xml  # noqa: E402

sys.stdout.reconfigure(errors="replace")

SHAPES_JSON = Path(__file__).resolve().parent.parent / "reference" / "aws4-shapes.json"
LINE_H = 1.2          # mxConstants.LINE_HEIGHT
BADGE_CLEAR = 10      # layout.md: keep ~10 px between a badge and any line
BADGE_TEXT_CLEAR = 10  # ... and enough from a label and a border that the render shows white
BOX_CLEAR = 8          # two nested borders; layout.md wants 30 px, the shipped examples keep 20 or more
JOG = 16               # a waypoint this close to the line through the edge's end was meant to be on it
LABEL_ICON_CLEAR = 12  # the name of a box or of an edge, and an icon; the shipped examples keep 17 px or more
LABEL_NAME_CLEAR = 10  # the name of a box and the border of a box inside it; the shipped examples keep 17 px
LABEL_CLEAR = 6        # an icon's label and another icon; any label and a border it does not cross
LABEL_STACK_CLEAR = 12  # two labels one above the other, no border between them; the shipped examples keep 18 px or more
BORDER_CLEAR = 20     # layout.md: >= 20 px between a line and a parallel box border
# boundaries a regional service may sit in and still be "outside everything"
OUTER_GRICONS = {"group_aws_cloud", "group_aws_cloud_alt", "group_region", "group_account"}
EDGE_GAP_MIN = 8      # two parallel edges closer than this read as one thick line
EDGE_GAP_BUNDLE = 20  # ... and closer than this, over a long run, as a bundle worth a look
# layout.md -> "Margins": the page hugs the drawing (30 px under the lowest box,
# 20 px before the panel) and every boundary hugs what it holds (30-40 px on the
# sides and the bottom, the label band plus 40 px under the top border).
PAGE_MARGIN_MAX = 60      # empty page beyond the drawing, per side
BOX_SLACK_MAX = 60        # a border to the nearest thing inside it: left, right, bottom
BOX_SLACK_TOP_MAX = 100   # ... and the top border, which carries the label band
TIER_W = 600              # the grid's tier width: no tier is asked to be narrower, however little stands in it
BADGE_ROOM = 40           # a diagram with no badges at all keeps the room they had: one badge and its gap
CENTRES = {(0.5, 0.0), (0.5, 1.0), (0.0, 0.5), (1.0, 0.5)}
# Three edges from one icon in a VPC to separate icons outside it and to its right are
# an arrow per regional service (reference/layout.md -> "Regional services reached
# over VPC endpoints"); the house style is one group box and one arrow.
MIN_ENDPOINT_FAN = 3

# House rules on subnets and load balancers (reference/layout.md -> "Subnet tiers",
# "Load balancers"): subnet boxes are one per tier for the whole VPC, filled,
# without a CIDR, and every load balancer glyph sits inside the subnets its
# nodes live in.
SUBNET_LABEL = re.compile(r"(?i)\b(public|private|isolated)\s+subnet\b")
ENDPOINT_BOX = re.compile(r"(?i)VPC\s*(エンドポイント|endpoint)")     # the stage box of the services reached over VPC endpoints
SQUARE_OF = {"cloudwatch_logs": "cloudwatch_2", "queue": "sqs", "topic": "sns", "lambda_function": "lambda",
             "cloudwatch_synthetics": "cloudwatch_2"}
WORDMARK = re.compile(r"(rds|aurora)_(\w+_)?instance(_alt)?")     # "MySQL", "Amazon Aurora" written into the icon
CIDR = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}\s*/\s*\d{1,2}")
LB_SHAPES = {"elastic_load_balancing", "application_load_balancer", "network_load_balancer",
             "classic_load_balancer", "gateway_load_balancer"}
INTERNET_FACING = re.compile(r"(?i)インターネット向け|internet[- ]facing")
from awsdiagram import C, GRICON_SIZE, MULTI_AZ_DASH  # noqa: E402  the corner icon; the redundancy box's dash pattern

# The checks that ask for the house STYLE. The request may ask for something else, and then the request wins:
# the generator declares it (Diagram.asked) and the finding becomes an I. Everything not listed here is a
# drawing that does not read - a line through a label, two icons on top of each other - whoever asked for it,
# or a text that would pass the page off as an AWS publication.
ASKABLE = {"account-id", "agentcore-in-tile", "arrowhead-off-centre", "az-frame", "badge-without-step", "branding",
           "container-levels", "endpoint-fan-out", "endpoint-from-outside", "engine-icon", "frame-restates-icon", "gateway-off-border", "global-in-region",
           "lb-outside-subnet", "loose-box", "multi-az-many-icons", "onprem-in-cloud", "page-margin", "resource-as-service",
           "service-as-resource", "service-colour",
           "small-font", "stage-form", "stencil-superseded", "step-without-badge", "store-without-client",
           "subnet-cidr", "subnet-per-az", "subnet-tier", "subnet-unfilled", "tier-detour", "zone-missing",
           "zone-outside-vpc", "zone-twins"}
BORDER_TOL = 6                              # px an internet gateway's centre may be off the VPC border
# asked("zone-twins", words): the words speak of the drawing, not of where or how many run (「各 AZ に追加」,
# 「AZ ごとに 1 台ずつ」)
HOW_DRAWN = re.compile(r"描|書[いかき]|図示|アイコン|(?:分けて|並べて|別々に)(?:表示|見せ)|"
                       r"\b(?:draw|drawn|icons?|depict(?:ed)?|show\s+(?:both|each|one|two|three))\b", re.I)
ASKED_FOR = "asked for by the user: "       # how a finding starts that asked() turned from W into I
# "1a", "ap-northeast-1a", or a number of zones ("2AZ").
# The borders name ASCII letters: \b and \w count a Japanese character as part of the word, and "1aのみ" is a zone.
_ZONE = r"(?:(?:[a-z]{2}(?:-[a-z]+)+-)?\d[a-z](?![A-Za-z0-9_./-])|\d\s*(?:つの)?\s*AZs?(?![A-Za-z0-9_]))"
ZONE = re.compile(r"(?<![A-Za-z0-9_.-])" + _ZONE)
ZONE_LIST = re.compile(r"(?<![A-Za-z0-9_.-])" + _ZONE + r"(?:\s*(?:[,、/・と]|and\b)\s*" + _ZONE
                       + r")*(?:\s*(?:のみ|だけ|only))?")

# A label that SAYS a zone: "(1a", "(2AZ", "ap-northeast-1a". Stricter than ZONE, which takes "4k" and "(2x)" for one:
# there a wrong hit keeps a check quiet, here it would raise one.
SAYS_ZONE = re.compile(r"[(（]\s*\d[a-f](?![A-Za-z0-9_./-])"
                       r"|(?<![A-Za-z0-9_.-])(?:[a-z]{2}(?:-[a-z]+)+-\d[a-f](?![A-Za-z0-9_./-])"
                       r"|\d\s*(?:つの)?\s*AZs?(?![A-Za-z0-9_]))")

# What an ECS or EKS cluster is counted in, and the box of a machine it runs on.
UNITS = {"ecs_task", "container_1", "container_2", "container_3"}
NODE = "group_ec2_instance_contents"
WORKLOAD = re.compile(r"(?:Deployment|StatefulSet|DaemonSet|ReplicaSet)\b")

# Boundaries can be dashed and carry a group icon too (a Region, an account, an
# on-premises box), and two identical icons inside one of them is normal.
BOUNDARY_GRICONS = {"group_region", "group_aws_cloud", "group_aws_cloud_alt", "group_vpc",
                    "group_vpc2", "group_account", "group_corporate_data_center",
                    "group_on_premise", "group_security_group", "group_subnet"}
# Stencils the registry keeps although the package replaced their artwork
# (reference/icons.md -> "Names that draw the wrong thing"): old name -> current one.
SUPERSEDED = {
    "quicksight": "quick_suite",
    "certificate_manager": "certificate_manager_3",
    "certificate_manager_2": "certificate_manager_3",
    "cloudwatch": "cloudwatch_2",
    "group_vpc": "group_vpc2",
}
# Names with no stencil behind them, kept in the registry for the generators that use them: an empty square from
# service() and icon() alike (the same table of reference/icons.md). Name -> the call that draws it.
EMPTY = {
    "iam": 'service("identity_and_access_management")',
    "iam_access_analyzer": 'icon("access_analyzer")',
    "iam_add_on": 'icon("addon")',
    "iam_aws_sts": 'icon("sts")',
    "iam_aws_sts_alternate": 'icon("sts_alternate")',
    "iam_data_encryption_key": 'icon("data_encryption_key")',
    "iam_encrypted_data": 'icon("encrypted_data")',
    "iam_long_term_security_credential": 'icon("long_term_security_credential")',
    "iam_mfa_token": 'icon("mfa_token")',
    "iam_permissions": 'icon("permissions")',
    "iam_role": 'icon("role")',
    "iam_temporary_security_credential": 'icon("temporary_security_credential")',
    "inspector_agent": 'icon("agent")',
    "kms": 'service("key_management_service")',
    "sso": 'service("single_sign_on")',
    "waf_filtering_rule": 'icon("filtering_rule")',
}
# The constants of C that are the colour of a service.
SERVICE_COLOURS = ("NETWORK", "COMPUTE", "DATABASE", "STORAGE", "AIML", "SECURITY", "APP_INT", "DEV_TOOLS", "IOT")
# Global services never sit inside a Region box (reference/layout.md -> "Services
# outside the VPC", "Several accounts"): IAM and its roles belong to the account,
# Route 53, CloudFront and Global Accelerator to the AWS Cloud. WAF is left out on
# purpose: a web ACL can be regional.
GLOBAL_STENCILS = {"identity_and_access_management", "iam", "iam_role", "role", "iam_permissions",
                   "route_53", "cloudfront", "global_accelerator"}
# Texts that pass the page off as an AWS publication: never on the page, whoever asks
# (reference/style.md -> "Branding"). The company's name alone is no claim: a trademark line and "not affiliated
# with .." carry it too. The Japanese wordmark counts as a heading, not inside a sentence (「..に沿った構成」).
AWS_PUBLICATION = re.compile(r"(?i)AWS\s+Reference\s+Architecture|Reviewed\s+for\s+technical\s+accuracy|"
                             r"^\s*AWS\s*リファレンス[\s・]*アーキテクチャ\s*(?:$|[:：|｜\-–—])|"
                             r"Amazon\s+Web\s+Services,?\s+Inc\.?\s+or\s+its\s+affiliates\.?\s+All\s+rights|"
                             r"(?:©|\(c\)|copyright)[\s\d,.\-–]*(?:by\s+)?(?:Amazon|AWS)(?![A-Za-z0-9_])")
# Copyright lines and disclaimers that only the request puts there. Matched case-insensitively
# against every cell's text; tests/check_case.py uses both lists.
BRANDING = ("Reference Architecture", "©", "All rights reserved", "Amazon Web Services, Inc",
            "公式発行物", "公式のものではありません",
            "not an official AWS", "not affiliated with")
ACCOUNT_ID = re.compile(r"(?<!\d)\d{12}(?!\d)")
ARN = re.compile(r"(?i)arn:aws")
# What is not on AWS stands outside the AWS Cloud box (reference/layout.md ->
# "Services outside the VPC"): the boxes and glyphs that only ever mean that.
CLOUD_GRICONS = {"group_aws_cloud", "group_aws_cloud_alt"}
ONPREM_GRICONS = {"group_corporate_data_center", "group_on_premise"}
ONPREM_STENCILS = {"traditional_server", "office_building"}
# Icons left without an edge on purpose (reference/layout.md -> "NAT gateways").
UNWIRED_OK = {"nat_gateway"}
AZ_STROKE = "#00A4A6"   # C.AZ: an az() box is the dashed teal group with no group icon


def declared(path: str | Path) -> set[str]:
    """The checks the generator declares with Diagram.asked()."""
    return set((ET.fromstring(read_xml(path)).get("asked") or "").split())


# ----------------------------------------------------------------- text metrics
def char_w(ch: str) -> float:
    o = ord(ch)
    if ch == " ":
        return 0.28
    if ch.isdigit():
        return 0.56
    if "A" <= ch <= "Z":
        return 0.68
    if "a" <= ch <= "z":
        return 0.52
    if o >= 0x2E80:          # CJK, kana, fullwidth forms
        return 1.0
    return 0.40              # punctuation and the rest


def html_lines(value: str) -> list[str]:
    """Split a draw.io HTML label into visual lines and strip the markup."""
    parts = re.split(r"<br\s*/?>|<div[^>]*>|</div>", value)
    out = []
    for p in parts:
        t = html.unescape(re.sub(r"<[^>]+>", "", p)).replace("\n", " ").strip()
        if t:
            out.append(t)
    return out or [""]


def text_size(value: str, fs: float, wrap_w: float | None = None) -> tuple[float, float, int]:
    """(width, height, lines) of a label; wrap_w wraps each paragraph to that width."""
    lines = html_lines(value)
    widths = [sum(char_w(c) for c in ln) * fs for ln in lines]
    if wrap_w and wrap_w > 0:
        n = sum(max(1, math.ceil(w / wrap_w)) for w in widths)
        return min(max(widths), wrap_w), n * fs * LINE_H, n
    return max(widths), len(lines) * fs * LINE_H, len(lines)


# ---------------------------------------------------------------------- boxes
class Box:
    def __init__(self, x0, y0, x1, y1, owner, kind, desc=""):
        self.x0, self.y0, self.x1, self.y1 = float(x0), float(y0), float(x1), float(y1)
        self.owner, self.kind, self.desc = owner, kind, desc

    def overlap(self, o: "Box") -> tuple[float, float]:
        return (min(self.x1, o.x1) - max(self.x0, o.x0), min(self.y1, o.y1) - max(self.y0, o.y0))

    def __repr__(self):
        return "%s(%d,%d..%d,%d)" % (self.kind, self.x0, self.y0, self.x1, self.y1)


def box_gap(a: Box, b: Box) -> float:
    """Shortest distance between two boxes; 0 when they touch or overlap."""
    dx = max(a.x0 - b.x1, b.x0 - a.x1, 0.0)
    dy = max(a.y0 - b.y1, b.y0 - a.y1, 0.0)
    return math.hypot(dx, dy)


def seg_hits_box(a, b, box: Box, margin=0.5) -> bool:
    """Axis-aligned segment a-b passes through the interior of box."""
    (ax, ay), (bx, by) = a, b
    x0, x1, y0, y1 = box.x0 + margin, box.x1 - margin, box.y0 + margin, box.y1 - margin
    if abs(ax - bx) < 0.01:            # vertical
        return x0 < ax < x1 and min(ay, by) < y1 and max(ay, by) > y0
    if abs(ay - by) < 0.01:            # horizontal
        return y0 < ay < y1 and min(ax, bx) < x1 and max(ax, bx) > x0
    return False


def seg_point_dist(a, b, p) -> float:
    (ax, ay), (bx, by), (px, py) = a, b, p
    dx, dy = bx - ax, by - ay
    if dx == dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


# -------------------------------------------------------------------- parsing
def parse_style(s: str) -> dict:
    d = {}
    for kv in s.split(";"):
        if "=" in kv:
            k, v = kv.split("=", 1)
            d[k] = v
        elif kv:
            d[kv] = True
    return d


def load_names() -> set:
    if not SHAPES_JSON.exists():
        return set()
    data = json.loads(SHAPES_JSON.read_text(encoding="utf-8"))
    names = set()
    for v in data.get("categories", {}).values():
        if isinstance(v, list):
            names.update(v)
        elif isinstance(v, dict):
            for inner in v.values():
                if isinstance(inner, list):
                    names.update(inner)
    return names


def load_resource_only() -> set:
    """Names the registry lists as a resource (line-art) icon and under no service
    category: drawing one of them as a service tile is a form AWS never ships."""
    if not SHAPES_JSON.exists():
        return set()
    cats = json.loads(SHAPES_JSON.read_text(encoding="utf-8")).get("categories", {})
    service = set()
    for k, v in cats.items():
        if k not in ("sub_resources", "groups") and isinstance(v, dict):
            service.update(v.get("shapes", []))
    return set(cats.get("sub_resources", {}).get("shapes", [])) - service


def load_service_colours() -> dict[str, set[str]]:
    """Service name -> the fill of its official icon: the fillColor of every category that lists it, two for a service
    AWS files twice. No entry where the official package has no icon to compare with."""
    if not SHAPES_JSON.exists():
        return {}
    out: dict[str, set[str]] = {}
    for v in json.loads(SHAPES_JSON.read_text(encoding="utf-8")).get("categories", {}).values():
        fill = str(v.get("fillColor")) if isinstance(v, dict) else ""
        for n in v["shapes"] if re.fullmatch(r"#[0-9A-Fa-f]{6}", fill) else ():
            out.setdefault(n, set()).add(fill.upper())
    return out


def drawing_bounds(path: Path) -> tuple[float, float, float, float] | None:
    """(x0, y0, x1, y1) of everything painted outside the step panel: boxes, glyphs, labels and edge runs.
    The builder's `plain=True` sizes the page with it."""
    found: list = []
    lint(path, found)
    return found[0] if found else None


def lint(path: Path, _bounds: list | None = None) -> list[tuple[str, str, str]]:
    findings: list[tuple[str, str, str]] = []

    asked: set[str] = set()        # the checks the generator declared with Diagram.asked()

    def add(level, check, msg):
        if level == "W" and check in asked:
            level, msg = "I", ASKED_FOR + msg
        findings.append((level, check, msg))

    # ---- document structure: what draw.io needs before any geometry matters
    try:
        xml = read_xml(path)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        add("E", "structure", "cannot read the diagram: %s" % e)
        return findings
    if not xml.strip():
        add("E", "structure", "the file is empty")
        return findings
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        add("E", "structure", "not well-formed XML: %s" % e)
        return findings
    asked |= set((root.get("asked") or "").split()) & ASKABLE
    if root.tag == "mxGraphModel":
        add("E", "structure", "root element is <mxGraphModel>; wrap it in <mxfile><diagram>...</diagram></mxfile>")
        model = root
    elif root.tag != "mxfile":
        add("E", "structure", "root element is <%s>; draw.io files start with <mxfile>" % root.tag)
        return findings
    else:
        diagrams = root.findall("diagram")
        if not diagrams:
            add("E", "structure", "<mxfile> has no <diagram> child")
            return findings
        model = root.find(".//mxGraphModel")
        if model is None:
            if any((d.text or "").strip() for d in diagrams):
                add("E", "structure", "the <diagram> content is compressed; lint needs the uncompressed XML the builder writes")
            else:
                add("E", "structure", "no <mxGraphModel> element inside <diagram>")
            return findings
    if model.get("background") is not None:
        add("W", "structure", "mxGraphModel sets background=%r; leave it unset so a dark canvas stays readable" % model.get("background"))
    all_cells = list(root.iter("mxCell"))
    if not any(c.get("id") == "0" for c in all_cells):
        add("E", "structure", 'root cell <mxCell id="0"> is missing')
    if not any(c.get("id") == "1" and c.get("parent") == "0" for c in all_cells):
        add("E", "structure", 'default layer <mxCell id="1" parent="0"> is missing')
    for c in all_cells:
        if c.get("vertex") != "1":
            continue
        if c.find("mxGeometry") is None:
            add("E", "structure", "vertex %r has no <mxGeometry>" % c.get("id"))
        m = re.search(r"fontSize=(\d+(?:\.\d+)?)", c.get("style", "") or "")
        if m and float(m.group(1)) < 10:
            add("W", "small-font", "%r uses fontSize=%s; keep every label at 10 px or more" % (c.get("id"), m.group(1)))
    W, H = float(model.get("pageWidth", 0)), float(model.get("pageHeight", 0))
    if W <= 0 or H <= 0:
        add("E", "structure", "mxGraphModel has no pageWidth / pageHeight; the page checks need them")
        return findings
    names = load_names()

    cells, order, seen = {}, [], set()
    for c in root.iter("mxCell"):
        cid = c.get("id")
        if cid in ("0", "1", "__frame", "__ring", "__page"):
            continue
        if cid in seen:
            add("E", "duplicate-id", "id %r is used more than once" % cid)
            continue
        seen.add(cid)
        st = parse_style(c.get("style", ""))
        g = c.find("mxGeometry")
        info = {"id": cid, "style": st, "value": c.get("value", "") or "", "raw": c, "geo": g}
        if c.get("edge") == "1":
            info["kind"] = "edge"
            info["src"], info["tgt"] = c.get("source"), c.get("target")
            pts = []
            if g is not None:
                for p in g.findall("./Array/mxPoint"):
                    pts.append((float(p.get("x")), float(p.get("y"))))
            info["points"] = pts
        else:
            if g is None:
                continue          # reported above as E structure
            if g.get("relative") == "1":
                info["kind"] = "edgelabel"
                info["parent"] = c.get("parent")
                off = g.find("mxPoint")
                info["offset"] = (float(off.get("x", 0)), float(off.get("y", 0))) if off is not None else (0, 0)
                # relative x: -1 = source end, 0 = midpoint, 1 = target end (awsdiagram's label_along)
                info["along"] = float(g.get("x", 0) or 0)
            else:
                if c.get("parent") != "1":
                    add("E", "structure", "vertex %r is nested in %r; every cell is a child of layer 1 with "
                        "absolute geometry (the builder writes it that way - do not nest cells)"
                        % (cid, c.get("parent")))
                x, y = float(g.get("x", 0)), float(g.get("y", 0))
                w, h = float(g.get("width", 0)), float(g.get("height", 0))
                info["box"] = (x, y, x + w, y + h)
                s = c.get("style", "")
                if cid == "panel":
                    info["kind"] = "panel"
                elif s.startswith("line;"):
                    info["kind"] = "rule"
                elif s.startswith("ellipse"):
                    info["kind"] = "badge"
                elif s.startswith("text;"):
                    info["kind"] = "text"
                elif "shape=mxgraph.aws4.group" in s or ("container=0" in s and "shape=" not in s):
                    info["kind"] = "group"
                elif "shape=mxgraph.aws4." in s:
                    info["kind"] = "icon"
                else:
                    info["kind"] = "other"
        cells[cid] = info
        order.append(cid)

    # ---- stencil names
    for cid in order:
        st = cells[cid]["style"]
        for key in ("shape", "grIcon", "resIcon"):
            v = st.get(key)
            if isinstance(v, str) and v.startswith("mxgraph.aws4."):
                n = v[len("mxgraph.aws4."):]
                if n in ("group", "resourceIcon"):
                    continue
                if names and n not in names:
                    add("E", "unknown-stencil", "%s: %s=%s is not in aws4-shapes.json" % (cid, key, n))
                elif n in SUPERSEDED:
                    add("W", "stencil-superseded", "%s: %s is the earlier artwork; use %s (reference/icons.md -> "
                        "\"Names that draw the wrong thing\")" % (cid, n, SUPERSEDED[n]))
                elif n in EMPTY:
                    add("W", "stencil-empty", "%s: %s has no picture and draws an empty square; use %s (reference/icons.md "
                        "-> \"Names that draw the wrong thing\")" % (cid, n, EMPTY[n]))
    resource_only = load_resource_only()
    for cid in order:
        st = cells[cid]["style"]
        n = str(st.get("resIcon", ""))[len("mxgraph.aws4."):]
        if st.get("shape") == "mxgraph.aws4.resourceIcon" and n in resource_only:
            add("W", "resource-as-service", "%s: %s is a resource icon (line art) drawn as a service tile, a "
                "form AWS never ships; draw it with d.icon(), or - if you mean the whole SERVICE - with the "
                "service's own stencil (reference/icons.md -> \"Service icon or resource icon\")" % (cid, n))
    colours = load_service_colours()
    for cid in order:
        st = cells[cid]["style"]
        n = str(st.get("resIcon", ""))[len("mxgraph.aws4."):]
        own = colours.get(SUPERSEDED.get(n, n))     # an earlier artwork: the colour of the one that replaces it
        fill = re.search(r"#[0-9A-Fa-f]{6}", str(st.get("fillColor", "")))
        if st.get("shape") != "mxgraph.aws4.resourceIcon" or not own or not fill:
            continue
        if fill.group(0).upper() not in own:
            official = ["%s (%s)" % (" / ".join("C." + k for k in SERVICE_COLOURS if getattr(C, k) == f), f)
                        for f in sorted(own)]
            add("W", "service-colour", "%s: %s is drawn in %s; the official icon is %s (reference/icons.md -> \"Colour "
                "per service\")" % (cid, n, fill.group(0), " or ".join(official)))
    for cid in order:
        n = str(cells[cid]["style"].get("shape", ""))[len("mxgraph.aws4."):]
        first = (html_lines(cells[cid]["value"]) or [""])[0]
        if n in SQUARE_OF and re.match(r"(Amazon|AWS)\s", first):
            add("W", "service-as-resource", "%s: %s is the line art of a part of the service, and the label names the product: "
                "d.service(\"%s\", ..) with the same label - the filled square (reference/icons.md -> \"Service icon or "
                "resource icon\")" % (cid, n, SQUARE_OF[n]))
    engines = {}
    for cid in order:
        for key in ("shape", "resIcon"):
            n = str(cells[cid]["style"].get(key, ""))
            if n.startswith("mxgraph.aws4.elasticache_for_"):
                engines.setdefault(n[len("mxgraph.aws4."):], cid)
    for cid in order:
        n = str(cells[cid]["style"].get("shape", ""))[len("mxgraph.aws4."):]
        n = str(cells[cid]["style"].get("resIcon", ""))[len("mxgraph.aws4."):] if n == "resourceIcon" else n
        if WORDMARK.fullmatch(n):
            add("W", "engine-icon", "%s: %s is a wordmark, not an icon: d.service(\"%s\") with the engine in the name or the "
                "italic sub-label (reference/icons.md -> \"Names that draw the wrong thing\")" % (cid, n, n.split("_")[0]))
    if len(engines) == 1:
        n, cid = next(iter(engines.items()))
        add("W", "engine-icon", "%s: %s tells engines apart and this diagram has one: d.service(\"elasticache\") with the "
            "engine in the italic sub-label (reference/icons.md -> \"Names that draw the wrong thing\")" % (cid, n))

    # ---- what must not be written on the page: AWS branding (or a disclaimer in
    #      its place) and anything that identifies a real account
    for cid in order:
        c = cells[cid]
        text = " ".join(html_lines(c["value"]))
        claim = AWS_PUBLICATION.search(text)
        if claim:
            add("W", "aws-publication", "%s: the text carries %r, which passes the page off as an AWS publication; "
                "take it out, also when the request asks for it, and say so in the hand-over "
                "(reference/style.md -> \"Branding\")" % (cid, claim.group(0)))
        for b in BRANDING:
            if not claim and b.lower() in text.lower():
                add("W", "branding", "%s: the text carries %r; no copyright line or disclaimer goes on the page "
                    "unless the request asks for it - the missing branding is what says the file is not an "
                    "AWS publication (reference/style.md -> \"Branding\")" % (cid, b))
        if str(c["style"].get("grIcon", "")) == "mxgraph.aws4.group_aws_cloud_alt":
            add("W", "branding", "%s: group_aws_cloud_alt is the AWS logo; use group_aws_cloud, the cloud glyph, "
                "unless the request asks for the logo (reference/style.md -> \"Branding\")" % cid)
        if ACCOUNT_ID.search(text) or ARN.search(text):
            add("W", "account-id", "%s: the text carries a 12-digit account ID or an ARN; label accounts and "
                "roles by what they are for (Production account, deploy role), unless the request asks "
                "for the ID itself" % cid)

    # ---- a stage box is drawn by stage(): the grey dashed box with its label
    #      anywhere but the top centre is a hand-made one (moved aside so that an
    #      edge could run through the border where the label belongs)
    for cid in order:
        c = cells[cid]
        st = c["style"]
        if (c.get("kind") == "group" and "shape" not in st and str(st.get("strokeColor", "")).upper() == "#7D8998"
                and st.get("rounded") != "1" and c["value"].strip() and st.get("align") != "center"):
            add("W", "stage-form", "%s: a grey dashed box with its label at the %s is not a stage box; draw it "
                "with d.stage() (label centred at the top) and bend the edge that crosses the label so that "
                "it enters below it, or move the icon off the centre line" % (cid, st.get("align") or "left"))

    # ---- an AgentCore capability is a plain icon: no pale filled tile() box around it
    for cid in order:
        c = cells[cid]
        st = c["style"]
        if (c.get("kind") == "group" and "box" in c and not st.get("grIcon") and st.get("rounded") != "1"
                and st.get("fillColor", "none") not in ("none", "")):
            b = c["box"]
            if any(cells[i]["style"].get("resIcon") == "mxgraph.aws4.bedrock_agentcore" and "box" in cells[i]
                   and b[0] <= cells[i]["box"][0] and b[1] <= cells[i]["box"][1]
                   and cells[i]["box"][2] <= b[2] and cells[i]["box"][3] <= b[3] for i in order):
                add("W", "agentcore-in-tile", "%s: a bedrock_agentcore icon sits in a pale tile box; draw each "
                    "AgentCore capability as a plain service icon labelled \"AgentCore Runtime\" with no box "
                    "around it (reference/icons.md -> \"One service, many instances\")" % cid)

    # ---- house style: one filled subnet box per tier; the zones in the labels;
    #      one icon per role; the levels of ECS and EKS; load balancers in a subnet
    def inside(a, b):
        return b[0] <= a[0] and b[1] <= a[1] and b[2] >= a[2] and b[3] >= a[3]

    def gric_of(c):
        g = str(c["style"].get("grIcon", ""))
        return g[len("mxgraph.aws4."):] if g.startswith("mxgraph.aws4.") else ""

    groups = [cid for cid in order if cells[cid]["kind"] == "group" and "box" in cells[cid]]
    vpc_boxes = [cells[cid]["box"] for cid in groups if gric_of(cells[cid]).startswith("group_vpc")]
    # an az() box: dashed, teal, no group icon (reference/style.md)
    az_ids = [cid for cid in groups
              if not cells[cid]["style"].get("grIcon")
              and str(cells[cid]["style"].get("strokeColor", "")).upper() == AZ_STROKE
              and cells[cid]["style"].get("dashed") == "1"]
    az_boxes = [cells[cid]["box"] for cid in az_ids]
    # a frame(): dashed, with a service glyph or a resource group icon in the
    # corner. A BOUNDARY can be dashed and carry a group icon too - a Region, an
    # account, an on-premises box - so boundaries are excluded. A multi_az()
    # redundancy box has no group icon and is told apart by its dash pattern.
    cloud_boxes = [cells[cid]["box"] for cid in groups if gric_of(cells[cid]) in CLOUD_GRICONS]
    for cid in order:
        c = cells[cid]
        if "box" not in c:
            continue
        if c["kind"] == "group":
            name = gric_of(c)
        elif c["kind"] == "icon":
            shape = str(c["style"].get("resIcon") or c["style"].get("shape") or "")
            name = shape[len("mxgraph.aws4."):]
        else:
            continue
        if name not in (ONPREM_GRICONS if c["kind"] == "group" else ONPREM_STENCILS):
            continue
        if any(inside(c["box"], cb) for cb in cloud_boxes):
            add("W", "onprem-in-cloud", "%s (%s) sits inside the AWS Cloud box: what the request does not place "
                "on AWS - an in-house API, an on-premises system, a SaaS - is drawn OUTSIDE it, the edge from "
                "the AWS side crossing the Cloud border (reference/layout.md -> \"Services outside the VPC\")"
                % (cid, name))

    def is_multi_az(c):
        return c["style"].get("dashed") == "1" and str(c["style"].get("dashPattern", "")) == MULTI_AZ_DASH
    frames = [cid for cid in groups
              if (cells[cid]["style"].get("dashed") == "1" and gric_of(cells[cid])
                  and gric_of(cells[cid]) not in BOUNDARY_GRICONS) or is_multi_az(cells[cid])]

    # A box that belongs in a boundary and sticks out of it. A box with less than half of itself in any one
    # boundary spans several of them on purpose (a cluster over one subnet per zone).
    for cid in groups:
        c = cells[cid]
        if cid in az_ids or is_multi_az(c) or gric_of(c) in BOUNDARY_GRICONS or c["style"].get("rounded") == "1":
            continue
        x0, y0, x1, y1 = c["box"]
        for out in groups:
            bx0, by0, bx1, by1 = cells[out]["box"]
            if gric_of(cells[out]) not in BOUNDARY_GRICONS or inside(cells[out]["box"], c["box"]):
                continue
            past = max(bx0 - x0, by0 - y0, x1 - bx1, y1 - by1)
            shared = max(0, min(x1, bx1) - max(x0, bx0)) * max(0, min(y1, by1) - max(y0, by0))
            if past > 1 and shared > 0.5 * (x1 - x0) * (y1 - y0):
                add("W", "box-over-border", "%s sticks out %d px over the border of %s: move it in, or widen %s; 30 px "
                    "between the two borders (reference/layout.md -> \"Margins\")" % (cid, round(past), out, out))

    # Two nested borders on top of each other: the subnet whose right side is the VPC's right side.
    for cid in groups:
        if cid in az_ids or is_multi_az(cells[cid]) or cells[cid]["style"].get("rounded") == "1":
            continue
        x0, y0, x1, y1 = cells[cid]["box"]
        for out in groups:
            bx0, by0, bx1, by1 = cells[out]["box"]
            if out == cid or gric_of(cells[out]) not in BOUNDARY_GRICONS:
                continue
            sides = {"left": x0 - bx0, "top": y0 - by0, "right": bx1 - x1, "bottom": by1 - y1}
            side = min(sides, key=sides.get)
            if -1 <= sides[side] < BOX_CLEAR and max(sides.values()) > 1:
                add("W", "box-over-border", "the %s side of %s is on the border of %s (%d px): 30 px between the two "
                    "borders (reference/layout.md -> \"Margins\")" % (side, cid, out, max(0, round(sides[side]))))

    # An internet gateway stands ON the border of its VPC (layout.md). Its VPC is the box it stands in or that an
    # edge of it leads into; with neither nothing tells which VPC it belongs to, and it is left alone. Any side
    # will do, and with several VPCs the border of any one of them.
    for cid in order:
        c = cells[cid]
        if c["kind"] != "icon" or "box" not in c or "internet_gateway" not in (
                str(c["style"].get(k, "")).replace("mxgraph.aws4.", "") for k in ("resIcon", "shape")):
            continue
        x0, y0, x1, y1 = c["box"]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        ends = [cells[o]["box"] for e in cells.values() if e["kind"] == "edge" and cid in (e["src"], e["tgt"])
                for o in (e["src"], e["tgt"]) if o != cid and o in cells and "box" in cells[o]]
        own = [v for v in vpc_boxes if inside((mx, my, mx, my), v) or any(inside(b, v) for b in ends)]

        def off(v):
            """How far the centre is from the outline of the box."""
            dx, dy = max(v[0] - mx, 0, mx - v[2]), max(v[1] - my, 0, my - v[3])
            return math.hypot(dx, dy) or min(mx - v[0], v[2] - mx, my - v[1], v[3] - my)
        if own and min(map(off, vpc_boxes)) > BORDER_TOL:
            v = min(own, key=off)
            # The nearest point of the outline. From outside that is the VPC's side the gateway is on; one that is
            # off in both directions goes to a corner, and from there along the side to its row.
            px, py = min(max(mx, v[0]), v[2]), min(max(my, v[1]), v[3])
            if (px, py) == (mx, my):
                px, py = min(((v[0], my), (v[2], my), (mx, v[1]), (mx, v[3])), key=lambda p: math.dist(p, (mx, my)))
            to = ["%s=%d" % (axis, round(p - size / 2)) for axis, p, now, size in
                  (("x", px, mx, x1 - x0), ("y", py, my, y1 - y0)) if p != now]
            add("W", "gateway-off-border", "%s stands %d px beside the border of its VPC: centre it ON the border, %s%s; "
                "its label crossing the line is intended" % (
                    cid, round(off(v)), ", ".join(to), " or further along that side" if len(to) == 2 else ""))

    def same_scope(a, b):
        """Both boxes in one VPC - or anywhere, in a diagram that draws none."""
        return not vpc_boxes or any(inside(a, v) and inside(b, v) for v in vpc_boxes)

    # A callout() is a rounded annotation box, not a boundary: it is the one
    # container=0 box with rounded=1, and its text naturally names subnets and
    # addresses ("... private subnet ... 10.0.0.0/16 ..."), which would trip
    # every subnet rule below.
    groups = [cid for cid in groups if cells[cid]["style"].get("rounded") != "1"]
    subnets: list[tuple[str, tuple, str, bool]] = []
    for cid in groups:
        c = cells[cid]
        text = " ".join(html_lines(c["value"]))
        if not (SUBNET_LABEL.search(text) or gric_of(c) == "group_subnet"):
            continue
        public = bool(re.search(r"(?i)\bpublic\b", text))
        subnets.append((cid, c["box"], text, public))
        if CIDR.search(text):
            add("W", "subnet-cidr", "%s: subnet label %r carries a CIDR; a subnet box says its tier and its "
                "zones, and a CIDR only when the request asks for one" % (cid, text))
        if str(c["style"].get("fillColor", "none")) in ("none", ""):
            add("W", "subnet-unfilled", "%s: subnet box is not filled; use subnet(tier=...) so the "
                "public and private tiers read at a glance" % cid)
        # A tier is ONE box for the VPC, also where zone frames were asked for.
        for z in az_boxes:
            if inside(c["box"], z) and sum(1 for w in az_boxes if same_scope(w, z)) > 1:
                add("W", "subnet-per-az", "%s: the subnet box sits inside one Availability Zone box; "
                    "a tier is one box spanning the zones, with the AZ borders drawn over it" % cid)
                break
    # A label with the zones taken out: "NAT gateway (1a)" and "NAT gateway (1c)" are one role drawn twice.
    def zoneless(text: str) -> str:
        return " ".join(re.sub(r"[(（]\s*[)）]", " ", ZONE_LIST.sub(" ", text)).split())

    def zone_names(text: str) -> set[str]:
        """The zones a label names; empty for a number of zones or none."""
        return {m[-2:] for m in ZONE.findall(text) if "AZ" not in m}

    def label_of(cid: str) -> str:
        return " ".join(html_lines(cells[cid]["value"]))

    # Two private tiers carry the same label, one above the other with the same zones. The same tier drawn once
    # per zone is told by its zones - (1a) and (1c) - or by standing side by side; a VPC has one public tier.
    for i, (cid_a, ba, ta, pub_a) in enumerate(subnets):
        for cid_b, bb, tb, _ in subnets[i + 1:]:
            if zoneless(ta) != zoneless(tb) or not same_scope(ba, bb):
                continue
            za, zb = zone_names(ta), zone_names(tb)
            per_zone = bool(za and zb and not za & zb)
            beside = min(ba[3], bb[3]) - max(ba[1], bb[1]) > 0.5 * min(ba[3] - ba[1], bb[3] - bb[1])
            if per_zone or beside or pub_a:
                add("W", "subnet-tier", "%s and %s are one tier (%r) drawn as two boxes; a tier is ONE box that "
                    "says all its zones (az=\"1a, 1c\")%s" % (cid_a, cid_b, zoneless(ta), "" if per_zone or not beside
                                                          else ", and two tiers stand one above the other"))
    # The zones are said in the labels: no frame per zone, no redundancy box.
    for cid in groups:
        if cid in az_ids or is_multi_az(cells[cid]):
            add("W", "az-frame", "%s (%r): the house style draws no Availability Zone frame and no redundancy box; "
                "take it out and give the subnets and the icons their zones (az=\"1a, 1c\"), unless the request "
                "asks for the frames" % (cid, label_of(cid)))

    def glyph_of(c: dict) -> str:
        return str(c["style"].get("resIcon") or c["style"].get("shape") or "")[len("mxgraph.aws4."):]

    icons = [cid for cid in order if cells[cid]["kind"] == "icon" and "box" in cells[cid]]
    subnet_of = {cid for cid, *_ in subnets}

    def zone_frame(cid: str) -> int:
        """Which az() box holds the icon (-1: none)."""
        return next((n for n, z in enumerate(az_boxes) if inside(cells[cid]["box"], z)), -1)

    def around(cid: str) -> list[str]:
        """The boxes an icon or a box stands in."""
        return [g for g in groups if g != cid and inside(cells[cid]["box"], cells[g]["box"])]

    def area(cid: str) -> float:
        b = cells[cid]["box"]
        return (b[2] - b[0]) * (b[3] - b[1])

    # One role is ONE icon that says all its zones. Where zone frames were asked for, a copy per frame is
    # what they are for. Tasks, Pods and their containers are what a cluster is counted in: in a zone that is
    # named, by the node or by the task itself, several are drawn (layout.md -> "ECS and EKS in detail"). In a
    # box that stands for all the zones, (2AZ), one per service or Deployment is enough.
    twins: dict[tuple, list[str]] = {}
    for cid in icons:
        column = ""
        if glyph_of(cells[cid]) in UNITS:
            boxes_of = sorted(around(cid), key=area)
            if any(gric_of(cells[g]) in ("ecs", "eks") for g in boxes_of):
                if zone_names(next((t for t in map(label_of, [cid] + boxes_of) if ZONE.search(t)), "")):
                    continue
                column = next((g for g in boxes_of if gric_of(cells[g]) != NODE), "")
        twins.setdefault((glyph_of(cells[cid]), zoneless(label_of(cid)), column), []).append(cid)
    for ids in twins.values():
        for i, first in enumerate(ids):
            other = next((o for o in ids[i + 1:] if same_scope(cells[first]["box"], cells[o]["box"])
                          and (zone_frame(first) == zone_frame(o) or zone_frame(first) < 0)), None)
            if other:
                in_vpc = any(inside(cells[first]["box"], v) for v in vpc_boxes)
                add("W" if in_vpc else "I", "zone-twins", "%s and %s are the same icon with the same label; the "
                    "same role in several zones is ONE icon that says them (az=\"1a, 1c\"), also when the request puts "
                    "one in each zone (「各 AZ に置く」 says where it runs, 「AZ ごとに描いて」 how it is drawn); different roles "
                    "say the role (writer / reader), and tasks or Pods drawn one by one stand in a row or say a zone "
                    "each (ContainerGrid)" % (first, other))
                break
    # Every subnet box and every icon in one says its zones, unless zone frames already do.
    for cid, box, text, _ in subnets:
        if any(same_scope(box, z) for z in az_boxes):
            continue
        if not ZONE.search(text):
            add("W", "zone-missing", "%s (%r) does not say its Availability Zones: az=\"1a, 1c\" on the subnet() "
                "call (\"2AZ\" when their names are not known). An existing diagram that never said them stays as it is: "
                "d.asked(\"zone-missing\", \"既存の図のまま\")" % (cid, text))
        for i in icons:
            b = cells[i]["box"]
            if not inside(b, box) or ZONE.search(label_of(i)):
                continue
            if any(inside(b, cells[g]["box"]) and inside(cells[g]["box"], box) and ZONE.search(label_of(g))
                   for g in groups if g not in subnet_of):
                continue            # the Node, the EC2 instance or the frame around it says them
            add("W", "zone-missing", "%s (%r) does not say its Availability Zones: az=\"1a, 1c\" on the icon, or on "
                "the box around it (\"1a\" for a member that stands in one zone, \"1aのみ\" for a service that runs "
                "in one only)" % (i, label_of(i)))
    # The reverse: a zone is a place in a VPC. The internet gateway on its border belongs to the whole VPC, S3 to the
    # Region, CloudFront to neither. Nothing to tell in a diagram that draws no VPC, nor in the Region or the account
    # of several that is drawn without its own (the replica "(2AZ)" in the second Region).
    homes = [cells[g]["box"] for g in groups if gric_of(cells[g]) in ("group_region", "group_account")]
    for cid in icons if vpc_boxes else ():
        b = cells[cid]["box"]
        home = min((h for h in homes if inside(b, h)), key=lambda h: (h[2] - h[0]) * (h[3] - h[1]), default=None)
        if home and not any(inside(v, home) for v in vpc_boxes):
            continue
        if SAYS_ZONE.search(label_of(cid)) and not any(inside(b, x) for x in vpc_boxes + az_boxes + [s[1] for s in subnets]):
            on_border = any(b[0] < v[2] and b[2] > v[0] and b[1] < v[3] and b[3] > v[1] for v in vpc_boxes)
            add("W", "zone-outside-vpc", "%s (%r) stands %s, and only what is in a VPC is in a zone: take its az= out - or, "
                "if it does run in a zone, move it into the VPC (layout.md -> \"Zone labels\")"
                % (cid, label_of(cid), "on the border of a VPC" if on_border else "outside the VPC"))
    # ECS and EKS inside the VPC show their levels (layout.md -> "ECS and EKS").
    for cid in icons:
        name = glyph_of(cells[cid])
        b = cells[cid]["box"]
        within = {gric_of(cells[g]) for g in around(cid)}
        if name in ("ecs", "eks", "fargate") and any(inside(b, sn[1]) for sn in subnets):
            add("W", "container-levels", "%s: %s as one icon in a subnet; draw its levels - %s (layout.md -> "
                "\"ECS and EKS\")" % (cid, name, "cluster frame > Node > Pod" if name == "eks" else
                                     "cluster frame > service frame > task icon"))
        elif name == "ecs_task" and not {"ecs", "ecs_service"} <= within:
            add("W", "container-levels", "%s: an ECS task sits in its service's frame (gricon \"ecs_service\"), and "
                "that in the cluster's frame (gricon \"ecs\")" % cid)
    for f in frames:
        if gric_of(cells[f]) == "ecs_service":
            if not any((gric_of(cells[x]) or glyph_of(cells[x])) == "ecs_task" and inside(cells[x]["box"], cells[f]["box"])
                       for x in groups + icons if x != f):
                add("W", "container-levels", "%s: an ECS service holds its tasks; put the task icon in it" % f)
            node = next((g for g in around(f) if gric_of(cells[g]) == NODE), None)
            if node:
                add("W", "container-levels", "%s stands inside the instance box %s; a service is not part of one "
                    "instance: let its frame cross the instance box, the task where they cross (ContainerGrid)" % (f, node))
            fx0, fy0, fx1, fy1 = cells[f]["box"]
            for g in groups:
                nx0, ny0, nx1, ny1 = cells[g]["box"]
                if (gric_of(cells[g]) == NODE and min(fx1, nx1) - max(fx0, nx0) > 1 and min(fy1, ny1) - max(fy0, ny0) > 1
                        and not inside(cells[f]["box"], cells[g]["box"])
                        and not (nx0 < fx0 and fx1 < nx1 and fy0 < ny0 and ny1 < fy1)):
                    add("W", "container-levels", "%s and %s cross the wrong way: the instance is the ROW, the service the "
                        "COLUMN that comes out above and below it. ContainerGrid draws both - copy "
                        "examples/ecs_on_ec2.py" % (f, g))
        if gric_of(cells[f]) not in ("ecs", "eks"):
            continue
        held = [x for x in groups + icons if x != f and inside(cells[x]["box"], cells[f]["box"])]
        # Rows of nodes: every Pod or task stands on one. The containers of a task box go with the box.
        nodes = [x for x in held if gric_of(cells[x]) == NODE]
        unit = "ecs_task" if gric_of(cells[f]) == "ecs" else "container_1"
        for x in held if nodes else ():
            if ((gric_of(cells[x]) or glyph_of(cells[x])) == unit
                    and not any(inside(cells[x]["box"], cells[n]["box"]) for n in nodes)
                    and not any("fargate" in label_of(g).lower() for g in [x] + around(x) if g != f)):
                add("W", "container-levels", "%s (%r) stands on no %s: its box has to lie inside one of the rows, or "
                    "say Fargate" % (x, label_of(x), "EC2 instance" if unit == "ecs_task" else "Node"))
        if gric_of(cells[f]) == "eks":
            plain_boxes = [x for x in held if x in groups and not gric_of(cells[x])]
            columns = [x for x in plain_boxes if WORKLOAD.match(label_of(x))]
            for x in columns:
                node = next((n for n in nodes if inside(cells[x]["box"], cells[n]["box"])), None)
                if node:
                    add("W", "container-levels", "%s stands inside the node box %s; a Deployment is not part of one node: "
                        "let its box cross the node box, the Pod where they cross (ContainerGrid)" % (x, node))
            for x in held if columns else ():
                # a box of any other name will do: a CronJob, a namespace
                if glyph_of(cells[x]) == unit and not any(inside(cells[x]["box"], cells[g]["box"]) for g in plain_boxes):
                    add("W", "container-levels", "%s (%r) belongs to no Deployment, and the others do: put it in the box "
                        "of its Deployment (ContainerGrid), or give it its own" % (x, label_of(x)))
        names = {gric_of(cells[x]) or glyph_of(cells[x]) for x in held}
        if gric_of(cells[f]) == "ecs" and "ecs_service" not in names:
            add("W", "container-levels", "%s: an ECS cluster holds its services; put a frame (gricon "
                "\"ecs_service\") with the task icon in it" % f)
        if gric_of(cells[f]) == "eks" and nodes and "container_1" not in names:
            add("W", "container-levels", "%s: the Node box %s is empty; the Pods run on it: put the Pod icon "
                "(icon(\"container_1\")) in it" % (f, nodes[0]))
        if (gric_of(cells[f]) == "eks" and not names & {"group_ec2_instance_contents", "ec2", "instance2"}
                and "fargate" not in " ".join(label_of(x) for x in held + [f]).lower()):
            add("W", "container-levels", "%s: an EKS cluster holds Nodes and the Pods run on them; put a Node box "
                "(group(), gricon \"group_ec2_instance_contents\") around the Pod icon - or say Fargate" % f)
    for f in frames:
        held = [cid for cid in icons if inside(cells[cid]["box"], cells[f]["box"])]
        if is_multi_az(cells[f]) and len(held) > 1:
            add("W", "multi-az-many-icons", "%s holds %d icons (%s); a redundancy box is drawn around the ONE icon "
                "of a resource that runs in every zone" % (f, len(held), ", ".join(held)))
        # one thing named twice: an "Aurora DB cluster" frame around one Aurora icon
        if len(held) == 1 and gric_of(cells[f]) and gric_of(cells[f]) == glyph_of(cells[held[0]]):
            add("W", "frame-restates-icon", "%s holds only %s, which has the same glyph; drop the frame - a frame is "
                "for a resource that contains others" % (f, held[0]))
    # Only once the diagram draws a public subnet: a page too small for the
    # public tier leaves it out altogether and says so in its note, and then
    # there is no box to put the load balancer in (reference/layout.md).
    for cid in order:
        c = cells[cid]
        if c["kind"] != "icon" or "box" not in c or not subnets:
            continue
        st = c["style"]
        shape = str(st.get("resIcon") or st.get("shape") or "")
        name = shape[len("mxgraph.aws4."):] if shape.startswith("mxgraph.aws4.") else ""
        if name not in LB_SHAPES:
            continue
        # The role is on the icon itself now: there is no load balancer frame to
        # inherit it from (reference/icons.md -> "Load balancers: one ordinary
        # icon"). Only subnets in the SAME VPC can hold this icon, so a public
        # tier drawn in another VPC cannot make it warn.
        role = c["value"]
        near = [s for s in subnets if same_scope(c["box"], s[1])]
        holding = [s for s in near if inside(c["box"], s[1])]
        if not holding:
            if any(s[3] for s in near):
                add("W", "lb-outside-subnet", "%s: the load balancer sits outside every subnet box; its "
                    "nodes live in a subnet of each Availability Zone - a public one when it is "
                    "internet-facing" % cid)
        elif INTERNET_FACING.search(role) and not any(s[3] for s in holding):
            add("W", "lb-outside-subnet", "%s: an internet-facing load balancer sits in a private "
                "subnet; its nodes belong in the public subnets" % cid)

    # ---- painted boxes
    boxes: list[Box] = []          # everything that paints pixels, for overlap / page checks
    labels: list[Box] = []         # label boxes only (subset of boxes)
    glyphs: dict[str, Box] = {}
    label_face: dict[str, str] = {}
    page = Box(0, 0, W, H, "page", "page")
    panel = None

    for cid in order:
        c = cells[cid]
        k = c["kind"]
        st = c["style"]
        fs = float(st.get("fontSize", 12))
        if k in ("edge", "edgelabel"):
            continue
        x0, y0, x1, y1 = c["box"]
        if k == "panel":
            panel = Box(x0, y0, x1, y1, cid, "panel")
            continue
        if k == "icon":
            gb = Box(x0, y0, x1, y1, cid, "icon", "glyph")
            glyphs[cid] = gb
            boxes.append(gb)
            tw, th, _ = text_size(c["value"], fs)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if st.get("labelPosition") == "right":
                lb = Box(x1 + 10, cy - th / 2, x1 + 10 + tw, cy + th / 2, cid, "label", "right")
                label_face[cid] = "right"
            elif st.get("verticalLabelPosition") == "top":
                lb = Box(cx - tw / 2, y0 - 2 - th, cx + tw / 2, y0 - 2, cid, "label", "top")
                label_face[cid] = "top"
            else:
                lb = Box(cx - tw / 2, y1 + 2, cx + tw / 2, y1 + 2 + th, cid, "label", "bottom")
                label_face[cid] = "bottom"
            if c["value"].strip():
                boxes.append(lb)
                labels.append(lb)
        elif k == "group":
            boxes.append(Box(x0, y0, x1, y1, cid, "groupbox"))
            if c["value"].strip():
                sl = float(st.get("spacingLeft", 0))
                sr = float(st.get("spacingRight", 0))
                area_w = (x1 - x0) - sl - sr - 4
                tw, th, _ = text_size(c["value"], fs, wrap_w=area_w)
                if st.get("align") == "center":
                    # centred in the text area [x0 + sl, x1 - sr] (AZ and stage boxes)
                    lx = x0 + sl + max(0.0, (area_w - tw) / 2)
                elif st.get("align") == "right":
                    lx = x1 - sr - tw
                else:
                    lx = x0 + sl
                ly = y1 - 4 - th if st.get("verticalAlign") == "bottom" else y0 + 4
                lb = Box(lx, ly, lx + tw, ly + th, cid, "label", "group")
                boxes.append(lb)
                labels.append(lb)
        elif k == "badge":
            boxes.append(Box(x0, y0, x1, y1, cid, "badge"))
        elif k == "text":
            w = x1 - x0
            tw, th, n = text_size(c["value"], fs, wrap_w=w - 4)
            painted = Box(x0, y0, x0 + (tw if n == 1 else w), y0 + th + 4, cid, "label", "text")
            boxes.append(painted)
            labels.append(painted)
            if th + 4 > (y1 - y0) + 2:
                add("W", "text-overflow", "%s: ~%d lines at %d px need ~%d px, box is %d px high"
                    % (cid, n, fs, th + 4, y1 - y0))
        elif k == "rule":
            boxes.append(Box(x0, y0 + (y1 - y0) / 2 - 1.5, x1, y0 + (y1 - y0) / 2 + 1.5, cid, "rule"))
        else:
            boxes.append(Box(x0, y0, x1, y1, cid, "other"))

    # ---- edges
    routes: dict[str, list] = {}
    for cid in order:
        c = cells[cid]
        if c["kind"] != "edge":
            continue
        st = c["style"]
        s, t = cells.get(c["src"]), cells.get(c["tgt"])
        if s is None or t is None or "box" not in (s or {}) or "box" not in (t or {}):
            add("E", "dangling-edge", "%s: source=%r target=%r - one of them is not a vertex" % (cid, c["src"], c["tgt"]))
            continue
        ex, ey = float(st.get("exitX", 0.5)), float(st.get("exitY", 0.5))
        nx, ny = float(st.get("entryX", 0.5)), float(st.get("entryY", 0.5))
        if (nx, ny) not in CENTRES:
            face = lambda o: (float(cells[o]["style"].get("entryX", 0.5)), float(cells[o]["style"].get("entryY", 0.5)))
            side = 0 if nx in (0, 1) else 1                          # the face is the x = 0 / 1 side, or the y = 0 / 1 one
            on_it = sum(1 for o in order if cells[o]["kind"] == "edge" and cells[o]["tgt"] == c["tgt"]
                        and face(o)[side] == (nx, ny)[side])
            add("W", "arrowhead-off-centre", "%s: enters %s at (%g, %g); an arrowhead belongs on a face centre - %s"
                % (cid, c["tgt"], nx, ny, "move the TAIL instead if the face is busy" if on_it < 2 or (nx, ny)[side] not in (0, 1)
                   else "%d arrows come in on that face: end them all at %s and let them share the last stretch; a dashed "
                        "line among them comes in on another face, for it would smear there"
                        % (on_it, "(%d, 0.5)" % nx if side == 0 else "(0.5, %d)" % ny)))
        if (ex, ey) not in CENTRES:
            add("I", "exit-off-centre", "%s: leaves %s at (%g, %g)" % (cid, c["src"], ex, ey))
        for node, fx, fy, what in ((c["src"], ex, ey, "leaves"), (c["tgt"], nx, ny, "enters")):
            if c["points"] and (fx in (0, 1)) != (fy in (0, 1)):
                bx0, by0, bx1, by1 = cells[node]["box"]
                px, py = c["points"][0 if what == "leaves" else -1]
                axis, at, on = ("y", py, by0 + fy * (by1 - by0)) if fx in (0, 1) else ("x", px, bx0 + fx * (bx1 - bx0))
                if 1 <= abs(at - on) < JOG:
                    add("W", "edge-jog", "%s %s %s with a step of %d px: the waypoint next to it has %s = %g, the end is at "
                        "%s = %g. Take the coordinate from the icon (x + 24, y + 24)"
                        % (cid, what, node, round(abs(at - on)), axis, at, axis, on))
            face = label_face.get(node)
            hit = (face == "bottom" and fy == 1) or (face == "top" and fy == 0) or (face == "right" and fx == 1)
            if hit:
                add("W", "edge-through-label-face", "%s: %s %s through its %s face, where the label sits" % (cid, what, node, face))
        sb, tb = s["box"], t["box"]
        p0 = (sb[0] + ex * (sb[2] - sb[0]), sb[1] + ey * (sb[3] - sb[1]))
        pn = (tb[0] + nx * (tb[2] - tb[0]), tb[1] + ny * (tb[3] - tb[1]))
        exit_dir = "h" if ex in (0.0, 1.0) else ("v" if ey in (0.0, 1.0) else "h")
        entry_dir = "h" if nx in (0.0, 1.0) else ("v" if ny in (0.0, 1.0) else "h")
        pts = [p0] + c["points"] + [pn]
        poly = [p0]
        prev = exit_dir
        for i in range(1, len(pts)):
            a, b = poly[-1], pts[i]
            last = i == len(pts) - 1
            if abs(a[0] - b[0]) <= 1.5:
                poly.append((a[0], b[1])); prev = "v"
            elif abs(a[1] - b[1]) <= 1.5:
                poly.append((b[0], a[1])); prev = "h"
            elif last and not c["points"] and exit_dir == entry_dir:
                if exit_dir == "h":
                    mx = (a[0] + b[0]) / 2
                    poly += [(mx, a[1]), (mx, b[1]), b]
                else:
                    my = (a[1] + b[1]) / 2
                    poly += [(a[0], my), (b[0], my), b]
                prev = exit_dir
            elif last:
                if entry_dir == "v":
                    poly += [(b[0], a[1]), b]; prev = "v"
                else:
                    poly += [(a[0], b[1]), b]; prev = "h"
            elif prev == "h":
                poly += [(b[0], a[1]), b]; prev = "v"
            else:
                poly += [(a[0], b[1]), b]; prev = "h"
        routes[cid] = poly
        for (px, py) in c["points"]:
            if not (0 <= px <= W and 0 <= py <= H):
                add("E", "out-of-page", "%s: waypoint (%d,%d) is outside the %dx%d page" % (cid, px, py, W, H))

    # ---- edge labels (position: half way along the route + offset)
    for cid in order:
        c = cells[cid]
        if c["kind"] != "edgelabel":
            continue
        poly = routes.get(c["parent"])
        if not poly:
            continue
        total = sum(math.dist(poly[i], poly[i + 1]) for i in range(len(poly) - 1))
        walk, mid = total * (c.get("along", 0.0) + 1) / 2, poly[0]
        for i in range(len(poly) - 1):
            seg = math.dist(poly[i], poly[i + 1])
            if walk <= seg:
                f = walk / seg if seg else 0
                mid = (poly[i][0] + f * (poly[i + 1][0] - poly[i][0]), poly[i][1] + f * (poly[i + 1][1] - poly[i][1]))
                break
            walk -= seg
        fs = float(c["style"].get("fontSize", 12))
        tw, th, _ = text_size(c["value"], fs)
        dx, dy = c["offset"]
        lb = Box(mid[0] + dx - tw / 2, mid[1] + dy - th / 2, mid[0] + dx + tw / 2, mid[1] + dy + th / 2, c["parent"], "label", "edgelabel")
        boxes.append(lb)
        labels.append(lb)

    # ---- page and panel
    for b in boxes:
        if b.x0 < -0.5 or b.y0 < -0.5 or b.x1 > W + 0.5 or b.y1 > H + 0.5:
            lvl = "W" if b.kind == "label" else "E"
            add(lvl, "label-out-of-page" if lvl == "W" else "out-of-page",
                "%s (%s) spans %d,%d..%d,%d on a %dx%d page" % (b.owner, b.desc or b.kind, b.x0, b.y0, b.x1, b.y1, W, H))
    if panel is not None:
        for b in boxes:
            if b.owner.startswith(("pb", "pt", "pnote")) or b.kind == "panel":
                continue
            ox, oy = b.overlap(panel)
            if ox > 0 and oy > 0:
                add("W", "panel-intrusion", "%s (%s) extends %d px into the step panel" % (b.owner, b.kind, ox))

    # ---- slack: the page hugs the drawing and every boundary hugs what it
    #      holds (reference/layout.md -> "Margins"). Edge segments count as
    #      content - a lane justifies the band it runs in - but only in their own
    #      direction: a vertical run for a left or right border, a horizontal
    #      one for a top or bottom border. A horizontal edge crossing a vertical
    #      border passes through the band; it does not fill it.
    def in_panel(b: Box) -> bool:
        return b.kind == "panel" or b.owner.startswith(("pb", "pt", "pnote"))

    drawing = [b for b in boxes if not in_panel(b)]
    vsegs: list[Box] = []
    hsegs: list[Box] = []
    for eid, poly in routes.items():
        for i in range(len(poly) - 1):
            (ax, ay), (bx, by) = poly[i], poly[i + 1]
            if math.dist(poly[i], poly[i + 1]) < 0.5:
                continue
            seg = Box(min(ax, bx), min(ay, by), max(ax, bx), max(ay, by), eid, "edge")
            (vsegs if abs(ax - bx) < 0.01 else hsegs).append(seg)
    if drawing:
        content = drawing + vsegs + hsegs
        dx0, dy0 = min(b.x0 for b in content), min(b.y0 for b in content)
        dx1, dy1 = max(b.x1 for b in content), max(b.y1 for b in content)
        if _bounds is not None:
            _bounds.append((dx0, dy0, dx1, dy1))
        right_edge = panel.x0 if panel is not None else W
        # The panel's text can need more height than the drawing does; then the
        # steps set the page height and the slack under the drawing is a fact to
        # know, not a defect to fix in the drawing.
        panel_needs = 0.0
        steps = sorted((c for k, c in cells.items() if c["kind"] == "text" and re.fullmatch(r"pt\d+", k)),
                       key=lambda c: c["box"][1])
        if steps:
            panel_needs = steps[0]["box"][1]
            for c in steps:
                fs = float(c["style"].get("fontSize", 12))
                panel_needs += text_size(c["value"], fs, wrap_w=c["box"][2] - c["box"][0] - 4)[1] + 34
            pn = cells.get("pnote")
            if pn is not None and "box" in pn:
                fs = float(pn["style"].get("fontSize", 12))
                panel_needs += text_size(pn["value"], fs, wrap_w=pn["box"][2] - pn["box"][0] - 4)[1] + 14
        for side, gap in (("left", dx0), ("top", dy0), ("right", right_edge - dx1), ("bottom", H - dy1)):
            if gap <= PAGE_MARGIN_MAX + 0.5:
                continue
            if side == "bottom" and panel_needs > dy1 + PAGE_MARGIN_MAX:
                add("I", "page-margin", "%d px of empty page under the drawing: the step panel needs the "
                    "height (~%d px), so shorten the steps or accept it" % (gap, panel_needs))
            else:
                add("W", "page-margin", "%d px of empty page %s of the drawing (want <= %d): size the "
                    "canvas to the drawing - 30 px under the lowest box, 20 px before the panel"
                    % (gap, side, PAGE_MARGIN_MAX))
    no_badges = not any(b.kind == "badge" for b in boxes)
    group_label = {b.owner: b for b in labels if b.desc == "group"}

    def label_width(cid: str) -> float:
        """The width a box needs for its top-left label beside an edge that enters at the top centre."""
        lb = group_label.get(cid)
        return 2 * (lb.x1 - cells[cid]["box"][0] + 20) if lb else 0.0

    def least_width(cid: str) -> float:
        b = cells[cid]["box"]
        same = [cid]
        if cid in subnet_of:        # tiers share one width, across VPCs and Regions too: the one that needs it sets it
            same += [s[0] for s in subnets if abs((s[1][2] - s[1][0]) - (b[2] - b[0])) < 1]
        return max([label_width(x) for x in same] + [TIER_W if cid in subnet_of else 0])

    def as_wide_as_its_label(cid: str) -> bool:
        b = cells[cid]["box"]
        return b[2] - b[0] <= least_width(cid) + 20

    slack: dict[str, dict[str, float]] = {}
    own_label = {b.owner: b for b in labels if b.desc == "group"}
    group_box = {b.owner: b for b in boxes if b.kind == "groupbox"}

    def room(g: Box) -> dict[str, float]:
        """The px between each border of a box and the nearest thing inside it; {} for an empty box."""
        def touching(b: Box) -> bool:
            """b lies inside g or crosses its border - not a box that encloses g."""
            if b.owner == g.owner:
                return False
            if b.x0 <= g.x0 + 0.5 and b.x1 >= g.x1 - 0.5 and b.y0 <= g.y0 + 0.5 and b.y1 >= g.y1 - 0.5:
                return False
            return b.x0 < g.x1 - 0.5 and b.x1 > g.x0 + 0.5 and b.y0 < g.y1 - 0.5 and b.y1 > g.y0 + 0.5

        inner = [b for b in drawing if touching(b)]
        across = inner + [b for b in vsegs if touching(b)]
        down = inner + [b for b in hsegs if touching(b)]
        out: dict[str, float] = {}
        if across:
            near = min(across, key=lambda b: b.x0)
            out["left"] = max(0.0, near.x0 - g.x0)
            own = own_label.get(g.owner)
            # A row's name stands left of what is in it (a node crossed by its columns): the room it takes
            # is not empty.
            if own and near.x0 >= own.x1 and min(own.y1, near.y1) - max(own.y0, near.y0) > 10:
                out["left"] = near.x0 - own.x1
            out["right"] = min(max(0.0, g.x1 - b.x1) for b in across)
        if down:
            out["top"] = min(max(0.0, b.y0 - g.y0) for b in down)
            out["bottom"] = min(max(0.0, g.y1 - b.y1) for b in down)
        return out

    def columns_beside(g: Box) -> list[Box]:
        """The other Deployments or services of its cluster that start and end at its height. They are columns of
        one height, so an empty row in one of them - no task in that zone, a node group with fewer nodes - is not
        room to take away while another one needs it."""
        clusters = [cells[c]["box"] for c in groups if gric_of(cells[c]) in ("ecs", "eks")]
        return [b for cid, b in group_box.items()
                if cid != g.owner and gric_of(cells[cid]) == gric_of(cells[g.owner])
                and abs(b.y0 - g.y0) < 1 and abs(b.y1 - g.y1) < 1 and (b.x0 >= g.x1 or b.x1 <= g.x0)
                and any(inside(cells[cid]["box"], c) and inside(cells[g.owner]["box"], c) for c in clusters)]

    def name_room(cid: str) -> float:
        """How far the left border of a tier can move inwards before the tier's name, which moves with it, comes too
        near a line, an icon or a badge: one to the right of it, at its height or just above or below."""
        own = own_label.get(cid)
        beside = [b.x0 for b in drawing + vsegs if own and b.owner != cid and own.x1 <= b.x0 < cells[cid]["box"][2]
                  and min(own.y1, b.y1) - max(own.y0, b.y0) > -LABEL_ICON_CLEAR]
        return min(beside) - own.x1 - LABEL_ICON_CLEAR if beside else math.inf

    for g in group_box.values():
        c = cells[g.owner]
        if c["style"].get("rounded") == "1" or is_multi_az(c):
            continue    # a callout is an annotation, not a boundary; a redundancy box is as wide as its zones ask
        free = room(g)          # {}: an empty box, which is some other defect
        for side in ("top", "bottom", "left", "right") if free else ():
            if side in ("left", "right") and as_wide_as_its_label(g.owner):
                continue
            d = free.get(side)
            limit = BOX_SLACK_TOP_MAX if side == "top" else BOX_SLACK_MAX
            if no_badges:
                limit += BADGE_ROOM       # where a badge stood in the full diagram (the builder's plain=True)
            if g.owner in subnet_of and side in ("left", "right"):
                slack.setdefault(side, {})[g.owner] = (d or 0.0) - limit
                continue            # judged below, for all the tiers of one width together
            if d is not None and d > limit + 0.5:
                if side in ("top", "bottom") and any(room(b).get(side, d) <= limit + 0.5 for b in columns_beside(g)):
                    continue
                add("W", "loose-box", "%s: %d px between its %s border and the nearest thing inside it "
                    "(want <= %d); pull the border in, or move what it holds towards it" % (g.owner, d, side, limit))

    # Tiers that are too wide. The advice has to work when it is followed to the letter: it moves every tier whose
    # border is on that line, stops at the width no tier is asked to go below and where a name would meet what is
    # beside it, and leaves no finding of this kind behind.
    limit = BOX_SLACK_MAX + (BADGE_ROOM if no_badges else 0)

    def on_line(side: str, cid: str) -> list[str]:
        """The tiers of one VPC whose border on that side is one line, this one included."""
        at = 0 if side == "left" else 2
        return [s[0] for s in subnets if s[0] == cid
                or abs(s[1][at] - cells[cid]["box"][at]) < 1 and same_scope(s[1], cells[cid]["box"])]

    def asked_to_move(side: str, cid: str) -> int:
        """The px that border stands too far out, seen alone; 0 where a tier on the line needs the width it has, or
        where the names leave hardly any room."""
        line = on_line(side, cid)
        over = min((slack[side][x] for x in line if x in slack.get(side, {})), default=0.0)
        if over <= 0.5 or any(as_wide_as_its_label(x) for x in line):
            return 0
        go = math.ceil(over) + limit - BOX_SLACK_MAX
        room = min(name_room(x) for x in line) if side == "left" else math.inf
        if room >= go:
            return go
        return 0 if room < min(over, 20) else math.floor(room)

    def moves(side: str, cid: str) -> int:
        """The same, with the width a tier has to spare shared between its two borders."""
        go = asked_to_move(side, cid)
        if not go:
            return 0
        spare = {x: math.floor(cells[x]["box"][2] - cells[x]["box"][0] - least_width(x)) for x in on_line(side, cid)}
        if side == "left":
            return min([go] + [max(px // 2, px - asked_to_move("right", x)) for x, px in spare.items()])
        return min([go] + [px - moves("left", x) for x, px in spare.items()])

    def vpc_follows(side: str, line: list[str], px: int) -> bool:
        """Nothing but these tiers stands where the border of their VPC would go: no tier further out, no attachment."""
        for c in groups:
            v = cells[c]["box"]
            if v in vpc_boxes and inside(cells[line[0]]["box"], v):
                others = [x for x in drawing + list(group_box.values()) if x.owner not in line and x.owner != c
                          and x.y0 < v[3] and x.y1 > v[1]]
                return not any(v[0] <= x.x0 < v[0] + px + BORDER_CLEAR if side == "left"
                               else v[2] - px - BORDER_CLEAR < x.x1 <= v[2] for x in others)
        return False

    for side in ("left", "right"):
        for cid, *_ in subnets:
            line = on_line(side, cid)
            px = moves(side, cid) if cid == line[0] else 0
            if px < 1:
                continue
            add("W", "loose-box", "%s: every subnet tier has more than %d px between its %s border and the "
                "nearest thing inside it; make the tiers narrower: move the %s border of all of them %d px inwards%s"
                % (", ".join(line), limit, side, side, px,
                   ", and the VPC's with them (an internet gateway on that border too)" if vpc_follows(side, line, px) else ""))

    # ---- overlaps between painted boxes (labels, glyphs, badges); group boxes excluded
    solid = [b for b in boxes if b.kind in ("label", "icon", "badge")]
    for i in range(len(solid)):
        for j in range(i + 1, len(solid)):
            a, b = solid[i], solid[j]
            if a.owner == b.owner:
                continue
            ox, oy = a.overlap(b)
            if ox > 1 and oy > 1:
                add("W", "overlap", "%s %s and %s %s overlap by %dx%d px" % (a.owner, a.desc or a.kind, b.owner, b.desc or b.kind, ox, oy))

    # ---- labels crossing group borders
    group_sides = []
    for b in boxes:
        if b.kind == "groupbox":
            group_sides += [(b.owner, (b.x0, b.y0), (b.x1, b.y0)), (b.owner, (b.x0, b.y1), (b.x1, b.y1)),
                            (b.owner, (b.x0, b.y0), (b.x0, b.y1)), (b.owner, (b.x1, b.y0), (b.x1, b.y1))]
    # ---- badges: the estimate is +-2 px, so anything under 6 px of white reads
    #      as touching in the render even when the boxes do not overlap
    for bb in [x for x in boxes if x.kind == "badge"]:
        for lb in labels:
            if lb.owner == bb.owner:
                continue
            gap = box_gap(bb, lb)
            if 0 <= gap < BADGE_TEXT_CLEAR:
                add("W", "badge-near-label", "badge %s is %.0f px from the label of %s (want %d); "
                    "a centred group label sits just inside its border, so a corner badge lands on it"
                    % (bb.owner, gap, lb.owner, BADGE_TEXT_CLEAR))

    # ---- labels: the estimate is a few px short under the text, so what is nearly touching here touches in the
    #      render. The nearest icon and the nearest border only: moving that one settles the others
    group_boxes = [b for b in boxes if b.kind == "groupbox"]
    icon_boxes = [b for b in boxes if b.kind == "icon"]
    for lb in labels:
        near = min(((box_gap(lb, ic), ic.owner) for ic in icon_boxes if ic.owner != lb.owner), default=None)
        want = LABEL_CLEAR if cells.get(lb.owner, {}).get("kind") == "icon" else LABEL_ICON_CLEAR
        if near and 0 < near[0] < want:
            add("W", "label-too-close", "the label of %s is %.0f px from the icon of %s (want %d): move the icon away "
                "from it or make the box larger - under a box's own label the first icon stands 60 to 80 px below the "
                "box's top" % (lb.owner, near[0], near[1], want))
        gaps = []
        for gb in group_boxes:
            if gb.owner == lb.owner or is_multi_az(cells[gb.owner]):
                continue
            within = min(lb.x0 - gb.x0, gb.x1 - lb.x1, lb.y0 - gb.y0, gb.y1 - lb.y1)
            gaps.append((within if within > 0 else box_gap(lb, gb), gb.owner))
        near = min((g for g in gaps if g[0] > 0), default=None)
        want = LABEL_NAME_CLEAR if cells.get(lb.owner, {}).get("kind") == "group" else LABEL_CLEAR
        if near and near[0] < want:
            add("W", "label-too-close", "the label of %s is %.0f px from the border of %s (want %d): widen the box, or "
                "move one of them - a box inside another starts 50 px below its top" % (lb.owner, near[0], near[1], want))

    # ---- two labels one above the other: at the line spacing of one label they read as one name of three or four
    #      lines. The name of the box around an icon counts too; between the names of two nested boxes runs a border
    stack = [b for b in labels if b.desc != "text"]
    for i, a in enumerate(stack):
        for b in stack[i + 1:]:
            boxed = [x for x in (a, b) if x.desc == "group"]
            other = b if boxed == [a] else a
            if a.owner == b.owner or len(boxed) == 2 or boxed and not inside(
                    (other.x0, other.y0, other.x1, other.y1), cells[boxed[0].owner]["box"]):
                continue
            ox, oy = a.overlap(b)
            if ox > 1 and -LABEL_STACK_CLEAR < oy <= 1:         # more than 1 px into each other is an overlap, above
                up, low = (a, b) if a.y0 < b.y0 else (b, a)
                add("W", "label-too-close", "the label of %s is %d px above the label of %s (want %d), and the two read as "
                    "one name: move one of them away, or put an icon's label on another side (label_pos=)"
                    % (up.owner, max(0, -oy), low.owner, LABEL_STACK_CLEAR))

    # ---- every number on the picture has its step in the panel, and the reverse: a step added or dropped
    #      late leaves the badges after it pointing at the wrong text, and nothing else notices
    is_step = lambda cid: re.fullmatch(r"pb\d+", cid) is not None        # the ids steps() gives its own badges
    on_panel = {str(cells[x.owner]["value"]).strip() for x in boxes if x.kind == "badge" and is_step(x.owner)}
    on_page = {str(cells[x.owner]["value"]).strip() for x in boxes if x.kind == "badge" and not is_step(x.owner)}
    if on_panel:
        for n in sorted(on_page - on_panel, key=lambda v: (len(v), v)):
            add("W", "badge-without-step", "badge %s is on the diagram but the step panel has no step %s: "
                "renumber the badges to the steps that are written (SKILL.md step 4)" % (n, n))
        for n in sorted(on_panel - on_page, key=lambda v: (len(v), v)):
            add("W", "step-without-badge", "step %s is in the panel but no badge %s is on the diagram: "
                "put the badge beside what the step describes, or fold the step into its neighbour" % (n, n))

    # ---- two edges leaving one vertex at the same point draw their first
    #      segment twice. A bus does this on purpose; a fan must not.
    exits: dict[tuple, str] = {}
    for cid in order:
        c = cells[cid]
        if c["kind"] != "edge" or not c.get("src"):
            continue
        st = c["style"]
        key = (c["src"], st.get("exitX"), st.get("exitY"))
        if None in key[1:]:
            continue
        if key in exits:
            add("I", "edge-shared-exit", "%s and %s leave %s at the same point (%s, %s)"
                % (exits[key], cid, c["src"], key[1], key[2]))
        else:
            exits[key] = cid

    # ---- an icon no edge touches. A NAT gateway is placed and left unwired on
    #      purpose (layout.md -> "NAT gateways"); every other service the request
    #      relates to another one - a cache the application uses, the access logs
    #      of a distribution, a WAF on CloudFront - is wired, dashed when what
    #      flows is a log, a pull or a replica. A box that holds the icon and is
    #      itself an edge end (the VPC-endpoint group, an ECS service frame) wires it.
    edge_ends = {x for cid in order if cells[cid]["kind"] == "edge"
                 for x in (cells[cid].get("src"), cells[cid].get("tgt")) if x}
    holders = [cells[g]["box"] for g in groups
               if g in edge_ends and gric_of(cells[g]) not in BOUNDARY_GRICONS]
    for cid in order:
        c = cells[cid]
        if c["kind"] != "icon" or "box" not in c or cid in edge_ends:
            continue
        shape = str(c["style"].get("resIcon") or c["style"].get("shape") or "")
        if shape[len("mxgraph.aws4."):] in UNWIRED_OK or any(inside(c["box"], b) for b in holders):
            continue
        add("I", "icon-unwired", "%s (%s) has no edge: wire it to what calls, reads, writes or logs to it "
            "(dashed for logs, pulls, replication); only NAT gateways and the services in the audit and security "
            "box go without a line"
            % (cid, " ".join(html_lines(c["value"])[:1])[:30]))

    # ---- the icons of one service wired only to each other: a primary and its
    #      replica joined by a replication edge, and nothing that uses either.
    #      The replication edge keeps both out of icon-unwired, yet the store
    #      has no client - an added cache or database is there for the
    #      application, so the edge from what uses it is part of adding it.
    peers: dict[str, list[str]] = {}
    for cid in order:
        if cells[cid]["kind"] == "icon" and "box" in cells[cid]:
            peers.setdefault(glyph_of(cells[cid]), []).append(cid)
    for name, ids in peers.items():
        if len(ids) < 2 or name in UNWIRED_OK:
            continue
        own = set(ids)
        boxes_holding = {g for g in groups if g in edge_ends and gric_of(cells[g]) not in BOUNDARY_GRICONS
                         and any(inside(cells[i]["box"], cells[g]["box"]) for i in ids)}
        touching = [e for e in order if cells[e]["kind"] == "edge"
                    and ({cells[e].get("src"), cells[e].get("tgt")} & (own | boxes_holding))]
        if touching and all({cells[e].get("src"), cells[e].get("tgt")} <= own for e in touching):
            add("W", "store-without-client", "%s: the %d %s icons are wired only to each other; draw the edge "
                "from what uses them (the application's icon, the ECS service frame, the EKS cluster frame; in detail "
                "the column, dep-<name> or svc-<name>; in an overview with one xN icon the cluster frame) - a store that "
                "nothing reads or writes is not part of the architecture" % (ids[0], len(ids), name))

    # ---- a VPC endpoint serves what is inside its VPC: a function outside every VPC calls the service itself
    for cid in order:
        c = cells[cid]
        ends = (c.get("src"), c.get("tgt")) if c["kind"] == "edge" and vpc_boxes else ()
        for box_, other in (ends, ends[::-1]) if all(e in cells and "box" in cells[e] for e in ends) and ends else ():
            if box_ in groups and not gric_of(cells[box_]) and ENDPOINT_BOX.search(label_of(box_)) \
                    and not any(same_scope(cells[other]["box"], v) or inside(cells[other]["box"], v) for v in vpc_boxes):
                add("W", "endpoint-from-outside", "%s joins %s, the box of VPC endpoints, to %s, which stands outside the VPC "
                    "and does not use them: draw the edge to the icon of the service it calls (in the box or not)"
                    % (cid, box_, other))

    # ---- regional services reached over VPC endpoints are ONE group with ONE
    #      arrow (layout.md -> "Regional services reached over VPC endpoints").
    #      Three or more edges from one icon or frame inside a VPC to icons that all sit
    #      outside that VPC and to its right are the old arrow-per-service picture.
    fan: dict[str, list[str]] = {}
    for cid in order:
        c = cells[cid]
        if c["kind"] != "edge" or not c.get("src"):
            continue
        s_, t_ = cells.get(c["src"]), cells.get(c["tgt"])
        if not s_ or not t_ or t_["kind"] != "icon" or "box" not in s_ or "box" not in t_:
            continue
        # a regional service is a service SQUARE that sits in no boundary of its
        # own: users in a data-center box or instances in a second VPC are not
        if "resIcon" not in t_["style"] or any(
                inside(t_["box"], cells[g]["box"]) for g in groups
                if gric_of(cells[g]) and gric_of(cells[g]) not in OUTER_GRICONS):
            continue
        for v in vpc_boxes:
            if inside(s_["box"], v) and t_["box"][0] >= v[2]:
                fan.setdefault(c["src"], []).append(c["tgt"])
                break
    for src, tgts in fan.items():
        tgts = list(dict.fromkeys(tgts))
        if len(tgts) >= MIN_ENDPOINT_FAN:
            add("W", "endpoint-fan-out", "%s sends one edge each to %s, all outside the VPC and to its right: "
                "group them in ONE stage() box (\"VPC endpoints\", or \"regional services\" where nothing says that "
                "there are endpoints) and draw ONE arrow from %s to the box "
                "(layout.md -> \"Regional services reached over VPC endpoints\")"
                % (src, ", ".join(tgts), src))

    # ---- the application -> database path stays among the tiers: an edge whose
    #      two ends both sit in the subnet tiers of one VPC (an icon or a
    #      frame inside a tier) goes through the tiers, never down a lane outside
    #      them. A bend left or right of every tier box
    #      is the old detour round the outside of the VPC's tiers.
    for cid in order:
        c = cells[cid]
        if c["kind"] != "edge" or cid not in routes:
            continue
        s_, t_ = cells.get(c["src"]), cells.get(c["tgt"])
        if not s_ or not t_ or "box" not in s_ or "box" not in t_:
            continue
        for v in vpc_boxes:
            tiers = [sn[1] for sn in subnets if inside(sn[1], v)]
            if not tiers or not (inside(s_["box"], v) and inside(t_["box"], v)):
                continue
            if not all(any(inside(e["box"], t) for t in tiers) for e in (s_, t_)):
                continue
            lo, hi = min(t[0] for t in tiers), max(t[2] for t in tiers)
            out = [p for p in routes[cid] if p[0] < lo - 0.5 or p[0] > hi + 0.5]
            if out:
                add("W", "tier-detour", "%s runs outside the subnet tiers (x=%d, tiers span %d..%d): a path "
                    "between two things in the VPC's tiers goes DOWN through the tiers, "
                    "then forks just above the target icons - no lane beside the tiers (layout.md -> "
                    "\"The application -> database path\")" % (cid, out[0][0], lo, hi))
            break

    # ---- global services (IAM and its roles, Route 53, CloudFront) never sit
    #      inside a Region box
    region_boxes = [(gid, cells[gid]["box"]) for gid in groups if gric_of(cells[gid]) == "group_region"]
    for cid in order:
        c = cells[cid]
        if c["kind"] != "icon" or "box" not in c or glyph_of(c) not in GLOBAL_STENCILS:
            continue
        for gid, rb in region_boxes:
            if inside(c["box"], rb):
                add("W", "global-in-region", "%s (%s) sits inside the Region box %s: %s is a global service - "
                    "an IAM role belongs to the ACCOUNT box, Route 53 / CloudFront to the AWS Cloud, both "
                    "OUTSIDE every Region box (layout.md -> \"Services outside the VPC\", \"Several accounts\")"
                    % (cid, glyph_of(c), gid, glyph_of(c)))
                break

    for lb in labels:
        for gid, a, b in group_sides:
            if lb.owner != gid and seg_hits_box(a, b, lb, margin=1):
                g = glyphs.get(lb.owner)
                if g is not None and seg_hits_box(a, b, g, margin=1):
                    # the node itself straddles this border (internet gateway on the VPC line):
                    # layout.md says its label crossing the line is intended
                    masked = cells[lb.owner]["style"].get("labelBackgroundColor") == "default"
                    add("I", "label-crosses-border", "%s straddles %s, so its label crosses the border (%s)"
                        % (lb.owner, gid, "the builder masked the line behind it" if masked else
                           "the line runs through the label: draw the icon AFTER an unfilled box and the "
                           "builder masks it"))
                else:
                    st = cells.get(lb.owner, {}).get("style", {})
                    room = "" if cells.get(lb.owner, {}).get("kind") != "icon" else (
                        ": break the name into two lines (internet<div>gateway</div>), or widen the space between the icon "
                        "and that border - 70 px on the side of the VPC where the internet gateway stands"
                        if "internet_gateway" in str(st.get("shape", "")) + str(st.get("resIcon", "")) else
                        ": break the name into two lines with <div>, or move the icon away from that border")
                    add("W", "label-crosses-border", "%s %s crosses the border of %s%s" % (lb.owner, lb.desc, gid, room))
    # A box begins with its corner icon (the padlock of a subnet): the border of another box does not run through it.
    for g in group_box.values():
        if gric_of(cells[g.owner]):
            size = GRICON_SIZE - 4                      # a border that only touches the icon's edge is not over it
            corner = Box(g.x0 + 4, g.y0 + 4, g.x0 + size, g.y0 + size, g.owner, "corner icon")
            for gid in sorted({gid for gid, a, b in group_sides if gid != g.owner and seg_hits_box(a, b, corner, margin=0)}):
                add("W", "label-crosses-border", "the border of %s runs through the corner icon of %s: move that border "
                    "clear of it" % (gid, g.owner))

    # ---- edges vs labels / glyphs / badges / borders
    for eid, poly in routes.items():
        c = cells[eid]
        for i in range(len(poly) - 1):
            a, b = poly[i], poly[i + 1]
            if math.dist(a, b) < 0.5:
                continue
            for lb in labels:
                if lb.desc == "edgelabel" and lb.owner == eid:
                    continue
                if seg_hits_box(a, b, lb, margin=1):
                    add("W", "edge-crosses-label", "%s crosses the %s label of %s (%r)" % (eid, lb.desc, lb.owner, html_lines(cells[lb.owner]["value"])[0][:30] if lb.owner in cells else ""))
            for gid, gb in glyphs.items():
                if gid in (c["src"], c["tgt"]):
                    continue
                if seg_hits_box(a, b, gb, margin=1):
                    add("W", "edge-crosses-icon", "%s passes through the icon %s" % (eid, gid))
            for bb in [x for x in boxes if x.kind == "badge"]:
                r = (bb.x1 - bb.x0) / 2
                d = seg_point_dist(a, b, ((bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2)) - r
                if d < 0:
                    add("W", "badge-near-edge", "%s runs through badge %s" % (eid, bb.owner))
                elif d < BADGE_CLEAR:
                    add("W", "badge-near-edge", "badge %s is %d px from edge %s (want %d)" % (bb.owner, d, eid, BADGE_CLEAR))
            for gid, ga, gb2 in group_sides:
                if gid in (c["src"], c["tgt"]):
                    continue
                vertical = abs(a[0] - b[0]) < 0.01
                gvert = abs(ga[0] - gb2[0]) < 0.01
                if vertical != gvert:
                    continue
                if vertical:
                    dist = abs(a[0] - ga[0])
                    ov = min(max(a[1], b[1]), max(ga[1], gb2[1])) - max(min(a[1], b[1]), min(ga[1], gb2[1]))
                else:
                    dist = abs(a[1] - ga[1])
                    ov = min(max(a[0], b[0]), max(ga[0], gb2[0])) - max(min(a[0], b[0]), min(ga[0], gb2[0]))
                if 0.5 < dist < BORDER_CLEAR and ov > 20:
                    add("I", "edge-near-border", "%s runs %d px from a border of %s for %d px" % (eid, dist, gid, ov))

    # ---- edges vs edges: runs drawn on top of each other, and runs side by side
    def runs(poly):
        """(is_vertical, fixed coordinate, low end, high end) per segment."""
        out = []
        for i in range(len(poly) - 1):
            a, b = poly[i], poly[i + 1]
            if math.dist(a, b) < 0.5:
                continue
            if abs(a[0] - b[0]) < 0.01:
                out.append((True, a[0], min(a[1], b[1]), max(a[1], b[1])))
            elif abs(a[1] - b[1]) < 0.01:
                out.append((False, a[1], min(a[0], b[0]), max(a[0], b[0])))
        return out

    edge_ids = list(routes)
    edge_runs = {eid: runs(routes[eid]) for eid in edge_ids}
    for i, e1 in enumerate(edge_ids):
        for e2 in edge_ids[i + 1:]:
            c1, c2 = cells[e1], cells[e2]
            related = c1["src"] == c2["src"] or c1["tgt"] == c2["tgt"]
            on_top = 0.0                 # longest stretch drawn on the same line
            close = (0.0, 0.0)           # (longest side-by-side stretch, its gap) under EDGE_GAP_MIN
            bundle = (0.0, 0.0)          # ... and under EDGE_GAP_BUNDLE
            for v1, k1, lo1, hi1 in edge_runs[e1]:
                for v2, k2, lo2, hi2 in edge_runs[e2]:
                    if v1 != v2:
                        continue
                    ov = min(hi1, hi2) - max(lo1, lo2)
                    gap = abs(k1 - k2)
                    if ov <= 0:
                        continue
                    if gap < 0.5:
                        on_top = max(on_top, ov)
                    elif gap < EDGE_GAP_MIN:
                        close = max(close, (ov, gap))
                    elif gap < EDGE_GAP_BUNDLE:
                        bundle = max(bundle, (ov, gap))
            if on_top > 10 and not related:
                add("W", "edge-overlap", "%s and %s are drawn on top of each other for %d px; give each its "
                    "own lane" % (e1, e2, on_top))
            two = [e for e in (e1, e2) if cells[e]["style"].get("startArrow", "none") != "none"]
            if on_top > 10 and related and len(two) == 1:
                add("W", "edge-overlap", "%s has a head at both ends and shares %d px with %s, so both seem to run "
                    "both ways; give it one head (a worker that polls a queue points AT the queue) or its own lane"
                    % (two[0], on_top, e2 if two[0] == e1 else e1))
            if close[0] > 40:
                add("W", "edge-parallel-close", "%s and %s run %d px apart for %d px; they read as one "
                    "thick line (want %d or more, ~12 in a fan)" % (e1, e2, close[1], close[0], EDGE_GAP_MIN))
            elif bundle[0] > 100:
                add("I", "edge-parallel-close", "%s and %s run %d px apart for %d px" % (e1, e2, bundle[1], bundle[0]))

    # de-duplicate identical messages (border check fires per side)
    uniq, out = set(), []
    for f in findings:
        if f not in uniq:
            uniq.add(f)
            out.append(f)
    return out


def main():
    rc = 0
    for arg in sys.argv[1:]:
        p = Path(arg)
        fs = lint(p)
        rank = {"E": 0, "W": 1, "I": 2}
        fs.sort(key=lambda f: (rank[f[0]], f[1]))
        print("== %s: %d findings (E=%d W=%d I=%d)" % (p.name, len(fs), *[sum(1 for f in fs if f[0] == L) for L in "EWI"]))
        for level, check, msg in fs:
            print("  %s %-24s %s" % (level, check, msg))
        if any(f[0] == "E" for f in fs):
            rc = 1
    sys.exit(rc)


if __name__ == "__main__":
    main()
