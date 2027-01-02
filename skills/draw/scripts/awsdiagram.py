"""Builder for AWS Reference Architecture style draw.io diagrams.

Produces uncompressed .drawio XML that matches the house style of the
architecture PDFs on d1.awsstatic.com: filled service icons with labels
underneath, unfilled boundary boxes with a group icon in the corner, black
circular step badges, and a light grey step panel down the right-hand side.

Import it from a generator script (it has no CLI):

    from awsdiagram import Diagram, C

    d = Diagram(width=2540, height=1180, panel_x=1960)
    d.title("Title", "One or two lines of subtitle.")
    d.group("vpc", "VPC<br>10.0.0.0/16", 430, 265, 1260, 740, C.VPC, gricon="group_vpc2")
    d.subnet("sn-pub", 500, 350, 600, 180, "public", az="1a, 1c")
    d.service("alb", "elastic_load_balancing", "ALB", 776, 400, C.NETWORK, az="1a, 1c")
    d.service("r53", "route_53", "Amazon Route 53", 245, 610, C.NETWORK)
    d.icon("igw", "internet_gateway", "internet<div>gateway</div>", 406, 610, C.NETWORK)
    d.edge("e1", "r53", "igw", (1, 0.5), (0, 0.5))
    d.badge_near("b1", "1", "r53", "nw")
    d.steps(["First step ...", "Second step ..."])
    d.save()                      # to the path scripts/build.py passes

`scripts/build.py <this file>` then turns it into `<name>.drawio.png`: it runs
the generator into a temporary .drawio, lints it, renders it and packs the XML
into the PNG, so the diagram ships as one file.

Every geometry number is an absolute canvas coordinate: no cell is nested
inside another, which keeps the orthogonal edge router predictable.
reference/builder-api.md documents every call and the text budgets.
"""

from __future__ import annotations

import html
import json
import math
import os
import re
import sys
from pathlib import Path

SHAPES_JSON = Path(__file__).resolve().parent.parent / "reference" / "aws4-shapes.json"


class C:
    """Colours. Theme-aware pairs use draw.io's light-dark() so the diagram
    stays readable if it is opened with a dark canvas."""

    DARK = "light-dark(#232F3E,#F2F3F3)"      # all label text
    LINE = "light-dark(#232F3E,#D5DBDB)"      # arrows, AWS Cloud border
    PANEL = "light-dark(#EAEDED,#2A3439)"     # right-hand step panel (13/13 official PDFs)
    BADGE_F = "light-dark(#000000,#FFFFFF)"   # step badge fill
    BADGE_T = "light-dark(#FFFFFF,#000000)"   # step badge number
    RULE = "light-dark(#545B64,#9BA7B0)"      # title rule (12/13 official PDFs)
    GRAY = "light-dark(#7F7F7F,#9BA7B0)"      # footnotes
    STAGE = "#7D8998"                         # dashed stage boxes (Generic group in the official deck)

    # boundary strokes - from the official Architecture-Group-Icons SVGs
    REGION = "#00A4A6"
    VPC = "#8C4FFF"
    PUBLIC_SUBNET = "#7AA116"
    PRIVATE_SUBNET = "#00A4A6"
    # Subnets are the one filled boundary: a tint of the stroke colour, so the
    # public tier and the two private tiers are told apart at a glance without
    # reading a label. Every other boundary stays unfilled (reference/style.md).
    PUBLIC_SUBNET_FILL = "light-dark(#F2F6E8,#2C3A22)"
    PRIVATE_SUBNET_FILL = "light-dark(#E6F6F7,#1B3639)"
    AZ = "#00A4A6"          # official deck: dashed 4:3, no group icon, label centred (reference/style.md)
    ONPREM = "#7D8998"      # Corporate data center / on-premises
    ASG = "#ED7100"         # Auto Scaling group, dashed
    ACCOUNT = "#E7157B"

    # icon categories - from the official Architecture-Service-Icons SVGs,
    # not from memory. reference/icons.md maps common services to these.
    NETWORK = "#8C4FFF"     # VPC, ALB, NAT, IGW, Route 53, CloudFront, API Gateway, endpoints; also Analytics
    COMPUTE = "#ED7100"     # EC2, ECS, EKS, Lambda, Fargate; also Containers
    DATABASE = "#C925D1"    # RDS, Aurora, DynamoDB, ElastiCache
    STORAGE = "#7AA116"     # S3, EBS, EFS
    AIML = "#01A88D"        # Bedrock, SageMaker
    SECURITY = "#DD344C"    # IAM, Cognito, WAF, KMS, ACM, Directory Service, Amplify
    APP_INT = "#E7157B"     # EventBridge, SQS, SNS, Step Functions; also CloudWatch, Systems Manager
    DEV_TOOLS = "#C925D1"   # CodePipeline, CodeBuild, CodeDeploy (same value as Database)
    IOT = "#7AA116"         # IoT Core (same value as Storage)


_GROUP_POINTS = ("points=[[0,0],[0.25,0],[0.5,0],[0.75,0],[1,0],[1,0.25],[1,0.5],[1,0.75],"
                 "[1,1],[0.75,1],[0.5,1],[0.25,1],[0,1],[0,0.75],[0,0.5],[0,0.25]];")
_ICON_POINTS = ("points=[[0,0,0],[0.25,0,0],[0.5,0,0],[0.75,0,0],[1,0,0],[0,1,0],[0.25,1,0],"
                "[0.5,1,0],[0.75,1,0],[1,1,0],[0,0.25,0],[0,0.5,0],[0,0.75,0],[1,0.25,0],"
                "[1,0.5,0],[1,0.75,0]];")

# Line jumps: every edge arcs over any edge it crosses.
JUMP = "jumpStyle=arc;jumpSize=10;"

# Font stack, inlined verbatim into every style string below.
# Helvetica has no Japanese glyphs, so the browser falls through per character:
# Latin keeps Helvetica, Japanese picks up the first face that has it. Commas are
# safe inside a draw.io style - only ";" and "=" are delimiters.
FONT = "Helvetica,Hiragino Kaku Gothic ProN,Yu Gothic,Meiryo,sans-serif"

# Text budgets (measured on the rendered output, Helvetica / Yu Gothic):
# a CJK character is about 1.0 em wide, a Latin character about 0.55 em, and
# a wrapped line takes about 1.3 em of height. These drive the overflow warnings.
CJK_EM = 1.0
LATIN_EM = 0.55
LINE_EM = 1.3
# Sizes, all derived from the icon. Measured on the 2024-26 official PDFs
# (icon 28.3 pt): label 0.32x, title 0.85x, subtitle 0.42x, step badge 0.76x,
# panel text 0.32x, group icon 0.85x, boundary stroke 0.045x, arrow 0.036x.
ICON = 48
LABEL_FS = 16          # icon labels, subnet / VPC / AZ labels, panel text, note, footer
BIG_LABEL_FS = 20      # AWS Cloud / Region labels, subtitle
TITLE_FS = 40
PLAIN_MARGIN = 30      # plain=True: the page ends this far from the drawing on every side
BADGE_D = 36           # same size in the diagram and in the panel; the deck forbids mixing
BADGE_FS = 18
GRICON_SIZE = 40
GROUP_STROKE = 2.25
# Dash patterns, one per kind of dashed box, so the reader - and lint.py -
# can tell them apart: a frame() is "3 3", a stage box "4 3". The two boxes the
# house style does not draw have theirs too, for a request that asks for them:
# az() is "4 3" in teal and multi_az() "6 3".
MULTI_AZ_DASH = "6 3"
MULTI_AZ_LABEL = "マルチ AZ 冗長化"
EDGE_STROKE = 1.75
RULE_STROKE = 3
# title(): the subtitle box holds two lines above the rule.
SUBTITLE_LINES = 2

_JA = re.compile(r"[぀-ゟ゠-ヿ一-鿿々ー]")
_CJK = re.compile(r"[぀-ゟ゠-ヿ一-鿿々ー（）、。「」・〜]")
_TAG = re.compile(r"<[^>]+>")

# subnet(): tier -> (stroke, fill, label). The label says public or private and the
# zones; what a tier is for is read from what stands in it.
_SUBNET_TIERS = {
    "public": (C.PUBLIC_SUBNET, C.PUBLIC_SUBNET_FILL, "Public subnet"),
    "app": (C.PRIVATE_SUBNET, C.PRIVATE_SUBNET_FILL, "Private subnet"),
    "data": (C.PRIVATE_SUBNET, C.PRIVATE_SUBNET_FILL, "Private subnet"),
    "private": (C.PRIVATE_SUBNET, C.PRIVATE_SUBNET_FILL, "Private subnet"),
}
# In version 1 the default label of these two said the tier. A subnet() written the way it was then, without az= and
# label=, still gets it, so that a revision does not change an older picture; save() says so.
_TIER_NAMES = {"app": "application", "data": "data"}


# Line-art glyphs whose outline is a circle inscribed in the icon box. One of
# these drawn ON a border gets a page-coloured disc behind it, so the border
# stops at the circle instead of running through the glyph.
ROUND_GLYPHS = {"internet_gateway", "nat_gateway", "vpn_gateway", "customer_gateway", "endpoints",
                "transit_gateway_attachment", "transit_gateway", "peering", "router", "virtual_router",
                "vpc_carrier_gateway", "elastic_network_interface"}


def _esc(text: str) -> str:
    """Escape a label for an XML attribute.

    Pass markup as plain text: `"Amazon Aurora<div><i>ライターインスタンス</i></div>"`.
    html.escape turns it into &lt;div&gt;..., which XML parses back to <div> and
    draw.io renders as HTML because every style here sets html=1.

    Japanese text is wrapped so that line breaking obeys 禁則処理. Without this,
    draw.io happily starts a line with a 長音符 or a small kana:
    「解決する。ロ / ードバランサー」. Chrome only applies `line-break: strict`
    when the same element also carries `lang="ja"` - neither alone is enough.
    """
    if _JA.search(text) and 'lang="ja"' not in text:
        text = '<span lang="ja" style="line-break:strict;">%s</span>' % text
    return html.escape(text, quote=True)


# Zone labels (reference/layout.md -> "Zone labels"). A subnet names its zones, everything else says how many
# it runs in; a single zone is named.
_ZONE_NAME = re.compile(r"(?<![A-Za-z0-9])(?:[a-z]{2}(?:-[a-z]+)+-)?(\d[a-z])(?![A-Za-z0-9])")
_ZONE_COUNT = re.compile(r"(\d+)\s*(?:つの)?\s*AZs?(?![A-Za-z0-9])")
_ONLY = re.compile(r"\s*(のみ|だけ|only)\s*$")
_BREAK = re.compile(r"<div\b|<br\s*/?>", re.I)
# The second line of a box's label when the NAME runs over two: "Auto Scaling / group". Anything else there -
# an instance type, a CIDR, an italic role - is said about the name, and the zones go before it.
_NAME_GOES_ON = re.compile(r"^((?:<[^>]+>)?(?:DB |node )?(?:cluster|group|service|instance|node|gateway))(?=<|$)", re.I)
ZONE_LABEL_W = 150     # px: a wider one-line name takes the zones on a line of their own under an icon


def zone_text(az: str, names: bool = False) -> str:
    """The bracket a label gets for `az`: "1a, 1c" -> "(2AZ)", and with `names` (a subnet) "(1a, 1c)"; "1a" ->
    "(1a)", a member that stands in that zone; "1aのみ" -> "(1aのみ)", a service that runs in one zone only;
    "2AZ" -> "(2AZ)", for zones whose names are not known."""
    az = str(az).strip().strip("()（）").strip()
    found, count = _ZONE_NAME.findall(az), _ZONE_COUNT.search(az)
    if count and not found:
        return "(%sAZ)" % count.group(1)
    only = _ONLY.search(az)
    if len(found) == 1:
        return "(%s%s)" % (found[0], "" if not only else " only" if only.group(1) == "only" else only.group(1))
    if found and not names:
        return "(%dAZ)" % len(set(found))
    return "(%s)" % (", ".join(found) if found else az)


def _zoned(label: str, az: str | None, box: bool = False, names: bool = False) -> str:
    """The label with its zones in brackets.

    A box says them right after its name, on the name's own line: "Private subnet (1a, 1c)", "Node 1 (1a)" with
    the instance type under it. Under an icon they follow the name where that is one short line - "ALB (2AZ)",
    "NAT gateway (2AZ)" - and are the last line where a role stands under the name or the name is long."""
    if not az:
        return label
    zones = zone_text(az, names)
    cut = _BREAK.search(label)
    if not box:
        wide = sum(CJK_EM if _CJK.match(ch) else LATIN_EM for ch in html.unescape(label) + " " + zones) * LABEL_FS
        return "%s %s" % (label, zones) if not cut and wide <= ZONE_LABEL_W else "%s<div>%s</div>" % (label, zones)
    if not cut:
        return "%s %s" % (label, zones)
    first, rest = label[:cut.start()], label[cut.start():]
    brk = re.match(r"<[^>]+>", rest).group(0)
    goes_on = _NAME_GOES_ON.match(rest[len(brk):])
    if goes_on and not goes_on.group(1).startswith("<i"):
        end = len(brk) + goes_on.end()
        return "%s%s %s%s" % (first, rest[:end], zones, rest[end:])
    return "%s %s%s" % (first, zones, rest)


def est_lines(text: str, width_px: float, fs: float) -> int:
    """Estimate how many lines `text` takes when wrapped in `width_px` at `fs`.

    Explicit <br> / <div> breaks are honoured - `A<div>B</div>` is two lines,
    as draw.io renders it; tags are ignored for width. It is an estimate (real
    glyph widths vary), good to about one line."""
    total = 0
    for part in re.split(r"<br\s*/?>|<div\b[^>]*>|</div>|<p\b[^>]*>|</p>", text):
        plain = html.unescape(_TAG.sub("", part))
        if not plain.strip():
            continue
        w = sum((CJK_EM if _CJK.match(ch) else LATIN_EM) * fs for ch in plain)
        total += max(1, -(-int(w) // max(1, int(width_px))))
    return max(1, total)


def _label_style(label_pos: str) -> str:
    """Where the label sits relative to the glyph.

    `right` has two uses. An icon on the spine whose flow drops straight to
    the icon below it (the load balancer) takes it so that the drop is ONE
    vertical edge from the bottom-face centre, with the right face otherwise
    free (reference/layout.md -> "Where the label goes"). And it suits a
    vertical list of one service's capabilities, where labelling underneath is
    the norm, so reach for it there only when there is no room for that. It
    costs you the right face - an edge cannot
    leave through the label - so plan for left / top / bottom only.
    """
    if label_pos == "top":
        return "verticalLabelPosition=top;verticalAlign=bottom;align=center;"
    if label_pos == "right":
        return ("labelPosition=right;verticalLabelPosition=middle;align=left;"
                "verticalAlign=middle;spacingLeft=10;")
    return "verticalLabelPosition=bottom;verticalAlign=top;align=center;"


def _warn(msg: str) -> None:
    # ASCII only: the console may be cp932 and a stray em-dash would kill the run.
    print("WARNING: " + msg.encode("ascii", "replace").decode("ascii"))


class Diagram:
    def __init__(self, width=2540, height=1180, panel_x=None, panel_w=600, name="Page-1", jumps=True,
                 plain=False):
        """`panel_x` switches on the grey step panel (official width: 21-27 %
        of the page). `jumps=False` turns off the arcs where edges cross; the
        official PDFs have none, the arcs are a legibility deviation.

        `plain=True` draws the picture alone - no title, subtitle or rule, no
        step panel, no numbered badges - which is what a request gets unless
        it asks for the title and the explanation (SKILL.md step 2). It is ONE
        switch on an ordinary generator: `title()`, `steps()`, `note()`,
        `badge()` and `badge_near()` draw nothing, every coordinate stays as
        written, and `save()` moves the drawing to the page's corner and sizes
        the page to it (30 px all round). `plain=False` draws all of it.
        The environment variable AWSDIAGRAM_PLAIN (0 or 1) overrides the
        argument: the tests build every example both ways with it.

        Size the canvas to the drawing, not the other way round: `height` is
        the lowest box's bottom plus 30, `panel_x` the AWS Cloud box's right
        border plus 20 (reference/layout.md -> "Margins"; lint.py reports
        `page-margin` and `loose-box` beyond that)."""
        self._jump = JUMP if jumps else ""
        self.plain = {"0": False, "1": True}.get(os.environ.get("AWSDIAGRAM_PLAIN", ""), bool(plain))
        if self.plain:
            panel_x = None
        if panel_x is not None and width:
            ratio = panel_w / float(width)
            if not 0.19 <= ratio <= 0.28:
                _warn("panel is %.0f%% of the page; the official PDFs use 21-27%% - "
                      "adjust panel_w or the canvas width" % (ratio * 100))
        self.width = width
        self.height = height
        self.panel_x = panel_x
        self.panel_w = panel_w
        self.name = name
        self._cells: list[str] = []
        self._ids: set[str] = set()
        self._shapes_used: list[tuple[str, str]] = []
        self._geom: dict[str, tuple[int, int, int, int]] = {}
        self._boxes: list[tuple[int, int, int, int]] = []   # every unfilled group() drawn so far
        self._asked: dict[str, str] = {}                    # lint check -> the user's words that cause it
        self._named_tiers: list[str] = []                   # the subnets that got their tier's name (_TIER_NAMES)
        if panel_x is not None:
            self._cell('<mxCell id="panel" value="" style="rounded=0;whiteSpace=wrap;html=1;'
                       'fillColor=%s;strokeColor=none;" vertex="1" parent="1">'
                       '<mxGeometry x="%d" y="0" width="%d" height="%d" as="geometry" /></mxCell>'
                       % (C.PANEL, panel_x, panel_w, height))

    # ---------------------------------------------------------------- internals
    def _cell(self, s: str) -> None:
        self._cells.append("        " + s)

    def _id(self, cid: str) -> str:
        if cid in self._ids:
            raise ValueError("duplicate cell id %r - every id must be unique" % cid)
        self._ids.add(cid)
        return cid

    def _use(self, cid: str, shape: str) -> None:
        self._shapes_used.append((cid, shape))

    def _place(self, cid: str, x: int, y: int, w: int, h: int) -> None:
        self._geom[cid] = (x, y, w, h)
        if x < 0 or y < 0 or x + w > self.width or y + h > self.height:
            _warn("%s (%d,%d %dx%d) is outside the %dx%d canvas" % (cid, x, y, w, h, self.width, self.height))

    def _label_mask(self, x: int, y: int, size: int) -> str:
        """Style for the label of a glyph that sits ON a boundary's border (an
        internet gateway on the VPC border): the border would run through the
        text, so the label gets the page colour behind it and the line breaks
        around the words instead. Only boxes drawn before the icon count -
        draw the box first, which is the order a generator uses anyway - and
        only unfilled ones: on a tinted subnet or a tile the page colour would
        show as a white patch, so an icon on such a border is left as it is."""
        for bx, by, bw, bh in self._boxes:
            apart = x + size <= bx or bx + bw <= x or y + size <= by or by + bh <= y
            inside = bx <= x and x + size <= bx + bw and by <= y and y + size <= by + bh
            if not apart and not inside:
                return "labelBackgroundColor=default;"
        return ""

    def geometry(self, cid: str) -> tuple[int, int, int, int]:
        """(x, y, w, h) of a vertex placed earlier."""
        if cid not in self._geom:
            raise KeyError("no vertex %r placed yet" % cid)
        return self._geom[cid]

    # -------------------------------------------------------- the user's wishes
    def asked(self, check, words):
        """The request asks for something the house style does not draw: draw it,
        and name the lint check it trips together with the user's own words.

            d.asked("subnet-cidr", "サブネットに CIDR を書いてください")

        lint then reports that check as I ("asked for") instead of W, so it does
        not hold up the hand-over. Only the checks in lint.ASKABLE - questions of
        style - can be asked for; a line through a label or two overlapping
        icons is a defect whoever asked for the diagram, and raises here, and so
        does a text that passes the page off as an AWS publication. The
        words stay in the generator; the diagram carries only the check's name."""
        import lint                                   # here, not at the top: lint imports this module
        if check not in lint.ASKABLE:
            raise ValueError("asked(%r): not a question of style, so fix the drawing. What a request can ask for: %s"
                             % (check, ", ".join(sorted(lint.ASKABLE))))
        if not str(words).strip():
            raise ValueError("asked(%r): quote the words of the request that ask for it" % check)
        if check == "zone-twins" and not lint.HOW_DRAWN.search(str(words)):
            raise ValueError("asked('zone-twins'): %r says where or how many run, not how it is drawn: draw ONE icon with its "
                             "zones (az=\"1a, 1c\") - (2AZ) says it is in each of them. Only words about the drawing "
                             "(「AZ ごとに描いて」, 「アイコンを 2 つ」) ask for an icon per zone; if the request has them, "
                             "quote those" % str(words))
        self._asked[check] = str(words)

    # ------------------------------------------------------------------- header
    def title(self, title: str, subtitle: str = "", x=40, y=30, rule_w=None, rule_y=160):
        """Large bold title, regular subtitle, then a grey rule.

        `rule_w` defaults to the panel's left edge minus 140 (or the canvas
        width minus 2*x without a panel). The subtitle box is `rule_w - 160`
        wide and holds two lines; a third line lands on the rule, so break
        long subtitles with <br> and keep them to two lines. Returns the y of
        the rule; the first boundary sits 30 px under it (reference/layout.md
        -> "Margins")."""
        if self.plain:
            return rule_y
        if rule_w is None:
            rule_w = (self.panel_x - 140) if self.panel_x is not None else (self.width - 2 * x)
        self.text("title", title, x, y, rule_w - 180, 52, fs=TITLE_FS, style=1)
        if subtitle:
            n = est_lines(subtitle, rule_w - 160, BIG_LABEL_FS)
            if n > SUBTITLE_LINES:
                _warn("subtitle needs about %d lines but the box holds %d; shorten it or break it with <br>"
                      % (n, SUBTITLE_LINES))
            self.text("subtitle", subtitle, x, y + 58, rule_w - 160, 58, fs=BIG_LABEL_FS)
        self._cell('<mxCell id="%s" value="" style="line;strokeWidth=%s;html=1;strokeColor=%s;'
                   'fontFamily=%s;" vertex="1" parent="1">'
                   '<mxGeometry x="%d" y="%d" width="%d" height="10" as="geometry" /></mxCell>'
                   % (self._id("rule"), RULE_STROKE, C.RULE, FONT, x, rule_y, rule_w))
        return rule_y

    # ------------------------------------------------------------------- groups
    def group(self, cid, label, x, y, w, h, stroke, gricon=None, dashed=0, fs=None,
              sl=None, fill=None, dash="3 3", align="left", sr=0, valign="top", az=None):
        """A boundary box (AWS Cloud, Region, VPC, subnet, corporate data
        center, an EC2 instance around what runs on it) or a stage box.

        `az` ("1a", "1a, 1c") adds the zones in brackets after the name: "Node 1 (1a)",
        "EC2 instance (2AZ)" for a box that stands for the instances of two zones.

        `gricon` draws the group icon in the top-left corner and must be a real
        stencil name (group_aws_cloud, group_region, group_vpc2, group_subnet,
        group_corporate_data_center, group_auto_scaling_group ...); see
        reference/icons.md for the ones that do not exist. Labels are always
        dark text, never the stroke colour.

        `fill` tints the box. AWS boundaries are unfilled with one exception -
        public and private subnets, which subnet() tints; leave it None for
        every other boundary. Pass a light-dark() pair; draw a filled box
        before the icons inside it, or the fill paints over them.

        `fs` defaults to BIG_LABEL_FS with an AWS Cloud / Region group icon and
        LABEL_FS otherwise; `sl` (label inset) to just right of the group icon.
        `dash` is the dash pattern when dashed: "3 1" for a Region, "4 3" for
        a stage box. `align="center"` centres the label the way the official
        deck draws stage boxes; see the stage() helper. `sr` (spacingRight)
        narrows the text area from the right, which slides a centred label left
        by half of it. `valign="bottom"` runs the label along the bottom border
        instead of the top."""
        label = _zoned(label, az, box=True)
        bg = fill or "none"
        if fs is None:
            fs = BIG_LABEL_FS if gricon in ("group_aws_cloud", "group_aws_cloud_alt", "group_region") else LABEL_FS
        if sl is None:
            sl = GRICON_SIZE + 12 if gricon else 8
        dash_st = "dashed=1;dashPattern=%s;" % dash if dashed else "dashed=0;"
        sr_st = "spacingRight=%d;" % sr if sr else ""
        if gricon:
            self._use(cid, gricon)
            st = (_GROUP_POINTS +
                  "outlineConnect=0;gradientColor=none;html=1;whiteSpace=wrap;fontSize=%d;fontStyle=0;"
                  "shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.%s;grIconSize=%d;strokeColor=%s;strokeWidth=%s;"
                  "fillColor=%s;verticalAlign=%s;align=%s;spacingLeft=%d;%sspacingTop=2;fontColor=%s;%scontainer=0;"
                  "pointerEvents=0;collapsible=0;recursiveResize=0;fontFamily=%s;"
                  % (fs, gricon, GRICON_SIZE, stroke, GROUP_STROKE, bg, valign, align, sl, sr_st,
                     C.DARK, dash_st, FONT))
        else:
            st = ("rounded=0;whiteSpace=wrap;html=1;fillColor=%s;strokeColor=%s;strokeWidth=%s;%s"
                  "verticalAlign=%s;align=%s;spacingLeft=%d;%sspacingTop=6;fontSize=%d;fontStyle=0;"
                  "fontColor=%s;container=0;pointerEvents=0;collapsible=0;recursiveResize=0;"
                  "fontFamily=%s;" % (bg, stroke, GROUP_STROKE, dash_st, valign, align, sl, sr_st, fs,
                                      C.DARK, FONT))
        self._cell('<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
                   '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry" /></mxCell>'
                   % (self._id(cid), _esc(label), st, x, y, w, h))
        self._place(cid, x, y, w, h)
        if not fill:
            self._boxes.append((x, y, w, h))

    def subnet(self, cid, x, y, w, h, tier, label=None, az=None):
        """A subnet box: filled, and labelled with its zones.

            d.subnet("sn-pub", 500, 350, 600, 180, "public", az="1a, 1c")      Public subnet (1a, 1c)
            d.subnet("sn-app", 500, 570, 600, 370, "app", az="1a, 1c")         Private subnet (1a, 1c)
            d.subnet("sn-db", 500, 980, 600, 315, "data", az="1a, 1c")         Private subnet (1a, 1c)

        `tier` is "public", "app", "data" or "private" and decides the stroke and
        the fill. Two private tiers carry the same label: what stands in them
        tells them apart, so no tier name is written.

        Split a VPC into tiers with ONE box per tier for the whole VPC. The zones
        are in the label, so there is no box per zone and no Availability Zone
        frame (reference/layout.md -> "Subnet tiers").

        A private tier with neither `az` nor `label` is a call of version 1
        and gets the label it had then, "Private subnet / application" or
        "/ data"; the build prints a NOTE. A new diagram without zones in the
        labels passes `label="Private subnet"`.

        `label` replaces the name. The VPC box says its CIDR and the subnets do
        not, unless the request asks for it: then write
        `label="Public subnet<div>10.0.0.0/24, 10.0.1.0/24</div>"` and declare
        it with asked("subnet-cidr", "<the user's words>").

        The padlock (group_security_group) is the official subnet group glyph
        despite the name - reference/icons.md."""
        try:
            stroke, fill, default = _SUBNET_TIERS[tier]
        except KeyError:
            raise ValueError("subnet %s: tier must be one of %s, not %r"
                             % (cid, ", ".join(_SUBNET_TIERS), tier)) from None
        if label is None and not az and tier in _TIER_NAMES:
            default += "<div>%s</div>" % _TIER_NAMES[tier]
            self._named_tiers.append(cid)
        self.group(cid, _zoned(default if label is None else label, az, box=True, names=True), x, y, w, h, stroke,
                   gricon="group_security_group", fill=fill)

    def az(self, cid, label, x, y, w, h, label_dx=0, label_bottom=False):
        """Availability Zone frame: teal dashed 4:3 box, no group icon, label
        centred at the top - the official deck's definition.

        NOT part of the house style: the zones are in the labels (`az=` on
        subnet(), service(), icon(), frame()). It is here for a request that asks
        for zone frames and for a diagram that already has them; declare it with
        asked("az-frame", "<the user's words>"). Draw it after the subnets, so
        its dashed border stays whole across the fills. `label_dx` slides the
        label along the border, `label_bottom=True` moves it to the bottom one."""
        va = "bottom" if label_bottom else "top"
        if label_dx >= 0:
            self.group(cid, label, x, y, w, h, C.AZ, dashed=1, dash="4 3", align="center",
                       sl=8 + 2 * label_dx, valign=va)
        else:
            self.group(cid, label, x, y, w, h, C.AZ, dashed=1, dash="4 3", align="center",
                       sr=-2 * label_dx, valign=va)

    def stage(self, cid, label, x, y, w, h):
        """Stage box: a functional grouping that is not an AWS boundary (an
        ingestion stage, a training pipeline). Thin dashed grey, label centred
        at the top.

        Also the ONE box around the regional services a workload reaches over
        VPC endpoints, labelled 「VPC エンドポイント経由」 ("via VPC endpoints")
        and reached by one straight arrow from the calling icon's right-face
        centre to the box's left-border centre (reference/layout.md ->
        "Regional services reached over VPC endpoints")."""
        self.group(cid, label, x, y, w, h, C.STAGE, dashed=1, dash="4 3", align="center")

    def multi_az(self, cid, x, y, w, h, label=MULTI_AZ_LABEL, label_bottom=False,
                 label_dx=0):
        """Redundancy box: a dashed grey box around ONE icon that runs in every
        Availability Zone it crosses.

        NOT part of the house style: the icon says its zones itself
        (`az="1a, 1c"`). It is here for a request that asks for such a box and
        for a diagram that already has them; declare it with
        asked("az-frame", "<the user's words>"). `label_bottom=True` moves the
        label to the bottom border, `label_dx` slides it along the border."""
        va = "bottom" if label_bottom else "top"
        if label_dx >= 0:
            self.group(cid, label, x, y, w, h, C.STAGE, dashed=1, dash=MULTI_AZ_DASH,
                       align="center", sl=8 + 2 * label_dx, valign=va)
        else:
            self.group(cid, label, x, y, w, h, C.STAGE, dashed=1, dash=MULTI_AZ_DASH,
                       align="center", sr=-2 * label_dx, valign=va)

    def frame(self, cid, label, x, y, w, h, stroke, gricon, dash="3 3", az=None):
        """Dashed frame for an AWS resource that CONTAINS others:

            Amazon ECS cluster  > Amazon ECS service > Task   gricon "ecs", then "ecs_service"
            Amazon EKS cluster  > Node > Pod                  gricon "eks"
            Aurora DB cluster   > writer, reader              gricon "aurora"
            Auto Scaling group  > EC2 instance                gricon "group_auto_scaling_group"

        reference/layout.md -> "ECS and EKS" has the levels with coordinates (an
        EC2 instance or a Node between them is a group() with
        `group_ec2_instance_contents`). Edges attach to a frame like to an icon:
        requests go to the ECS SERVICE frame, or to the EKS cluster frame.

        Never a frame around one icon with the same glyph: that is one thing
        named twice, and lint reports `frame-restates-icon`. Inside a frame, ONE
        icon per role, its zones in its label; an Aurora writer and reader are
        two roles.

        `stroke` is the service's colour constant (C.COMPUTE for ECS and EKS,
        C.DATABASE for Aurora, C.ASG for an Auto Scaling group). `gricon` is a
        group icon or the service's own glyph, drawn as line art in the stroke
        colour in the top-left corner. Label in English, top-left; `az` adds the
        zones after the name. Draw it after the subnet it sits in and before what
        is inside it."""
        self.group(cid, label, x, y, w, h, stroke, gricon=gricon, dashed=1, dash=dash, az=az)

    def tile(self, cid, label, x, y, w, h, fill="light-dark(#F0F0F0,#3A3F44)"):
        """Pale filled box with a thin dark border and the label top-left. Kept
        so that older generators still build; the house style does not use it
        (an AgentCore capability is a plain service icon). Draw it before the
        icons inside it."""
        self.group(cid, label, x, y, w, h, C.LINE, fill=fill)

    def callout(self, cid, value, x, y, w, h=None, fs=LABEL_FS):
        """Annotation box: a rounded, pale box of wrapped italic text that
        explains something the arrows cannot say on their own - "the dashed
        line is replication, not request traffic", say. It is NOT the way to say
        "via VPC endpoints": the services reached that way sit in one stage()
        box whose label says it.

        It is not a boundary and holds no icons. Put it in free space beside
        the thing it explains, never over a box or a line. `h` defaults to the
        estimated height of the text."""
        h = h or int(est_lines(value, w - 24, fs) * fs * LINE_EM) + 20
        st = ("rounded=1;arcSize=12;whiteSpace=wrap;html=1;fillColor=%s;strokeColor=%s;strokeWidth=1.25;"
              "align=left;verticalAlign=middle;spacingLeft=10;spacingRight=10;fontSize=%d;fontStyle=2;"
              "fontColor=%s;container=0;pointerEvents=0;collapsible=0;recursiveResize=0;fontFamily=%s;"
              % ("light-dark(#F7F7F7,#2A3439)", C.GRAY, fs, C.DARK, FONT))
        self._cell('<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
                   '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry" /></mxCell>'
                   % (self._id(cid), _esc(value), st, x, y, w, h))
        self._place(cid, x, y, w, h)

    # -------------------------------------------------------------------- icons
    def icon(self, cid, shape, label, x, y, color, size=ICON, fs=LABEL_FS,
             label_above=False, label_pos=None, az=None):
        """Resource icon: line art with no background square. `az` as in service().

        Only for things the official package ships no service icon for -
        internet / NAT / customer gateways, Transit Gateway attachments, a VPC
        endpoint where the endpoint itself is the subject (a diagram that only
        reaches services over one draws no glyph), EC2 instances (`instance2`), an ECS task (`ecs_task`), a
        container or Pod (`container_1`), the RDS M / S / R cylinders,
        generic actors (reference/icons.md has the table). Everything else,
        inside a VPC or not, uses service().

        `label_pos` is "bottom" (default), "top" or "right"; `label_above=True`
        is an alias for "top". Moving the label frees the face it covered and
        blocks the one it moves to - and a name under the glyph is the house
        style, so move it only for a reason (reference/layout.md -> "Where the
        label goes"): "right" for an icon on the spine that drops straight down,
        "top" for the three cases listed there."""
        label = _zoned(label, az)
        self._use(cid, shape)
        mask = self._label_mask(x, y, size)
        pos = _label_style(label_pos or ("top" if label_above else "bottom")) + mask
        if mask and shape in ROUND_GLYPHS:
            # the border the glyph sits on must not show through the line art
            self._cell('<mxCell id="%s" value="" style="rounded=1;arcSize=50;fillColor=default;strokeColor=none;'
                       'pointerEvents=0;" vertex="1" parent="1">'
                       '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry" /></mxCell>'
                       % (self._id(cid + "-disc"), x + 1, y + 1, size - 2, size - 2))
        st = ("sketch=0;outlineConnect=0;fontColor=%s;gradientColor=none;fillColor=%s;strokeColor=none;"
              "dashed=0;%shtml=1;fontSize=%d;fontStyle=0;aspect=fixed;pointerEvents=1;"
              "shape=mxgraph.aws4.%s;fontFamily=%s;" % (C.DARK, color, pos, fs, shape, FONT))
        self._cell('<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
                   '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry" /></mxCell>'
                   % (self._id(cid), _esc(label), st, x, y, size, size))
        self._place(cid, x, y, size, size)

    def service(self, cid, shape, label, x, y, color, size=ICON, fs=LABEL_FS,
                label_above=False, label_pos=None, az=None):
        """Service icon: the product logo on a filled colour square. The default
        for every AWS service, inside a VPC or not - the ALB
        (`elastic_load_balancing`) in the public tier its nodes live in
        included. ECS and EKS inside a VPC are drawn with their levels instead,
        see frame().

        `az` says the zones in brackets: `az="1a, 1c"` becomes "ALB (2AZ)" - write
        the names, the builder counts. Every icon in a subnet has it: one icon for
        all the zones a role runs in; one icon per role, a member in one zone
        named by it (an Aurora writer `az="1a"`, its reader `az="1c"`: "(1a)",
        "(1c)"); `az="1aのみ"` for a service that runs in one zone only.

        The label belongs UNDER the glyph - that is the default, and where the
        AWS PDFs put a service name. Two exceptions free the bottom face:
        `label_pos="right"` for an icon centred on the spine whose flow drops
        straight down to the icon below and whose right face is free (the load
        balancer: its edge is one vertical line from (0.5, 1) to (0.5, 0), and
        the badge goes at `sw`), and `label_above=True` (or `label_pos="top"`),
        which costs the top face and needs one of the three cases in
        reference/layout.md -> "Where the label goes". Shorten a name that will
        not fit (the load balancer is labelled `ALB`) rather than moving it."""
        label = _zoned(label, az)
        self._use(cid, shape)
        pos = _label_style(label_pos or ("top" if label_above else "bottom")) + self._label_mask(x, y, size)
        st = ("sketch=0;" + _ICON_POINTS +
              "outlineConnect=0;fontColor=%s;fillColor=%s;strokeColor=#ffffff;dashed=0;"
              "%shtml=1;fontSize=%d;"
              "fontStyle=0;aspect=fixed;shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.%s;"
              "fontFamily=%s;" % (C.DARK, color, pos, fs, shape, FONT))
        self._cell('<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
                   '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry" /></mxCell>'
                   % (self._id(cid), _esc(label), st, x, y, size, size))
        self._place(cid, x, y, size, size)

    # ------------------------------------------------------------------ badges
    def badge(self, cid, n, x, y, d=BADGE_D, fs=BADGE_FS):
        """Black circular step badge at an absolute position."""
        if self.plain:
            return          # a number with no step to read is noise
        st = ("ellipse;whiteSpace=wrap;html=1;fillColor=%s;strokeColor=none;fontColor=%s;fontStyle=1;"
              "fontSize=%d;fontFamily=%s;align=center;verticalAlign=middle;"
              "labelBackgroundColor=none;" % (C.BADGE_F, C.BADGE_T, fs, FONT))
        self._cell('<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
                   '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry" /></mxCell>'
                   % (self._id(cid), n, st, x, y, d, d))
        self._place(cid, x, y, d, d)

    def badge_near(self, cid, n, ref, corner="nw", dx=0, dy=0, d=BADGE_D, fs=BADGE_FS):
        """Step badge placed relative to a vertex placed earlier, so it follows
        the icon when the layout moves. `corner` is one of nw, ne, sw, se, n, s,
        w, e: the badge's centre sits on that corner or face-centre of `ref`,
        pushed outward so it clears the glyph; `dx`/`dy` fine-tune."""
        if self.plain:
            return
        x, y, w, h = self.geometry(ref)
        cx = {"nw": x, "sw": x, "w": x, "ne": x + w, "se": x + w, "e": x + w, "n": x + w / 2, "s": x + w / 2}[corner]
        cy = {"nw": y, "ne": y, "n": y, "sw": y + h, "se": y + h, "s": y + h, "w": y + h / 2, "e": y + h / 2}[corner]
        px = {"nw": -d * 0.6, "sw": -d * 0.6, "w": -d, "ne": d * 0.6, "se": d * 0.6, "e": d, "n": 0, "s": 0}[corner]
        py = {"nw": -d * 0.6, "ne": -d * 0.6, "n": -d, "sw": d * 0.6, "se": d * 0.6, "s": d, "w": 0, "e": 0}[corner]
        self.badge(cid, n, int(cx + px - d / 2 + dx), int(cy + py - d / 2 + dy), d=d, fs=fs)

    # ------------------------------------------------------------------- edges
    def edge(self, cid, src, tgt, exit_at, entry_at, points=None, dashed=0,
             label=None, label_along=0.0, label_dx=0, label_dy=-14, arrows="end"):
        """Orthogonal line from `src` to `tgt`.

        exit_at / entry_at are (x, y) fractions of the source and target shape.
        Aim for (0.5, 0), (0.5, 1), (0, 0.5) or (1, 0.5) so the arrowhead lands
        on the centre of a face - see reference/layout.md.

        `points` are absolute waypoints the router must pass through.
        `arrows` is "end" (default), "both" or "none" (an association, e.g. a
        WAF web ACL attached to CloudFront).

        A `label` sits on the path at `label_along`: 0 is the midpoint of the
        whole polyline, -1 the source end, 1 the target end. `label_dx` /
        `label_dy` then shift it in px. On a route with waypoints the midpoint
        is often on a vertical run, so move it with `label_along` rather than
        by trial and error.
        """
        ex, ey = exit_at
        nx, ny = entry_at
        start = "startArrow=block;startFill=1;" if arrows == "both" else "startArrow=none;"
        end = "endArrow=none;" if arrows == "none" else "endArrow=block;endFill=1;"
        st = ("edgeStyle=orthogonalEdgeStyle;html=1;%s%srounded=0;"
              "strokeColor=%s;strokeWidth=%s;dashed=%d;%sfontFamily=%s;"
              "exitX=%s;exitY=%s;exitDx=0;exitDy=0;entryX=%s;entryY=%s;entryDx=0;entryDy=0;"
              % (end, start, C.LINE, EDGE_STROKE, dashed, self._jump, FONT, ex, ey, nx, ny))
        geo = '<mxGeometry relative="1" as="geometry">'
        if points:
            geo += '<Array as="points">' + "".join(
                '<mxPoint x="%d" y="%d" />' % (round(px), round(py)) for px, py in points) + "</Array>"
        geo += "</mxGeometry>"
        for end_id in (src, tgt):
            if end_id not in self._geom:
                raise KeyError("edge %s: no vertex %r placed yet" % (cid, end_id))
        self._cell('<mxCell id="%s" style="%s" edge="1" parent="1" source="%s" target="%s">%s</mxCell>'
                   % (self._id(cid), st, src, tgt, geo))
        if label:
            lst = ("edgeLabel;html=1;align=center;verticalAlign=middle;resizable=0;points=[];"
                   "labelBackgroundColor=none;fontSize=13;fontColor=%s;fontFamily=%s;" % (C.DARK, FONT))
            self._cell('<mxCell id="%s" value="%s" style="%s" connectable="0" vertex="1" parent="%s">'
                       '<mxGeometry relative="1" x="%s" y="0" as="geometry">'
                       '<mxPoint x="%d" y="%d" as="offset" /></mxGeometry></mxCell>'
                       % (self._id(cid + "-l"), _esc(label), lst, cid, label_along, label_dx, label_dy))

    # -------------------------------------------------------------------- text
    def text(self, cid, value, x, y, w, h, fs=14, style=0, color=None, align="left", va="top"):
        st = ("text;html=1;whiteSpace=wrap;align=%s;verticalAlign=%s;spacingTop=-4;fontSize=%d;"
              "fontStyle=%d;fontColor=%s;labelBackgroundColor=none;fontFamily=%s;"
              % (align, va, fs, style, color or C.DARK, FONT))
        self._cell('<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
                   '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry" /></mxCell>'
                   % (self._id(cid), _esc(value), st, x, y, w, h))
        self._place(cid, x, y, w, h)

    # ------------------------------------------------------------- right panel
    def steps(self, texts, y0=36, spacing=None, fs=LABEL_FS):
        """Numbered prose in the right panel. Bold the service names with <b>;
        do not give each step its own bold heading - that is not the AWS style.

        Each step gets `spacing` px; the text box is `spacing - 10` tall and
        `panel_w - 100` wide (about 31 CJK characters per line at 16 px on a
        600 px panel, 21 px per line). Warns when a step's text is longer than
        its box or the list runs past the canvas. Returns the y where the list
        ended, for placing a note underneath."""
        if self.plain:
            return y0
        if self.panel_x is None:
            raise ValueError("steps() needs a panel: pass panel_x to Diagram()")
        if spacing is None:
            spacing = min(150, max(96, (self.height - y0 - 120) // max(1, len(texts))))
        bx = self.panel_x + 26
        tx = self.panel_x + 76
        tw = self.panel_w - 100
        y = y0
        for i, s in enumerate(texts, 1):
            need = est_lines(s, tw, fs) * fs * LINE_EM + 6
            if need > spacing - 10:
                _warn("step %d needs about %d px but has %d; shorten it or raise spacing"
                      % (i, need, spacing - 10))
            self.badge("pb%d" % i, str(i), bx, y)
            self.text("pt%d" % i, s, tx, y + 4, tw, spacing - 10, fs=fs)
            y += spacing
        if y > self.height - 50:
            _warn("steps end at y=%d on a %d px canvas: no room for a note; lower spacing or shorten"
                  % (y, self.height))
        return y

    def note(self, value, y, fs=LABEL_FS):
        """Italic footnote under the steps; grows with the text."""
        if self.plain:
            return
        w = self.panel_w - 100
        h = int(est_lines(value, w, fs) * fs * LINE_EM) + 10
        self.text("pnote", "<i>%s</i>" % value, self.panel_x + 76, y, w, h, fs=fs, color=C.GRAY)

    def footer(self, value, x=40, y=None, fs=LABEL_FS):
        """Italic grey line at the bottom-left; default 60 px above the bottom.

        Optional, and the shipped diagrams draw none: the page ends 30 px under
        the lowest box (reference/layout.md -> "Margins"), and a line saying
        the diagram is not an official AWS publication is not wanted - the
        absence of the AWS branding already says so. Use it only for a line
        the reader needs (a data classification, a document reference), and
        then make the canvas 60 px taller for it."""
        self.text("footer", "<i>%s</i>" % value, x, y if y is not None else self.height - 60,
                  1200, 28, fs=fs, color=C.GRAY)

    # ---------------------------------------------------------------- shape check
    @staticmethod
    def registry() -> set[str]:
        """Every valid stencil name, from reference/aws4-shapes.json."""
        if not SHAPES_JSON.exists():
            raise SystemExit("stencil registry missing: %s - cannot validate shape names" % SHAPES_JSON)
        data = json.loads(SHAPES_JSON.read_text(encoding="utf-8"))
        names: set[str] = set()
        for value in data.get("categories", {}).values():
            if isinstance(value, list):
                names.update(value)
            elif isinstance(value, dict):
                for inner in value.values():
                    if isinstance(inner, list):
                        names.update(inner)
        return names

    def check_shapes(self):
        """Return a list of (cell id, shape) whose stencil does not exist.

        The mxgraph aws4 library does NOT contain every name the AWS docs use -
        group_public_subnet and group_private_subnet are the classic trap: they
        silently render with no group icon at all. save() runs this.
        """
        names = self.registry()
        return [(cid, shape) for cid, shape in self._shapes_used if shape not in names]

    # -------------------------------------------------------------------- save
    def to_xml(self) -> str:
        return (
            '<mxfile host="Electron" version="29.6.1"%s>\n'
            '  <diagram name="%s" id="diagram-1">\n'
            '    <mxGraphModel dx="%d" dy="%d" grid="0" gridSize="10" guides="1" tooltips="1" '
            'connect="1" arrows="1" fold="1" page="0" pageScale="1" pageWidth="%d" pageHeight="%d" '
            'math="0" shadow="0">\n'
            "      <root>\n"
            '        <mxCell id="0" />\n'
            '        <mxCell id="1" parent="0" />\n'
            % (' asked="%s"' % " ".join(sorted(self._asked)) if self._asked else "",
               self.name, self.width + 60, self.height + 70, self.width, self.height)
            + "\n".join(self._cells)
            + "\n      </root>\n    </mxGraphModel>\n  </diagram>\n</mxfile>\n"
        )

    def _fit(self, out: Path) -> None:
        """plain=True: move the drawing to the page's top-left corner and size the page to it.

        The generator keeps the coordinates of the full diagram, which leave room for a title above and a panel
        to the right. What is painted - labels and edge runs included - is measured by lint's own model of the
        page, so the margins this leaves are the ones lint then checks."""
        import lint                                   # here, not at the top: lint imports this module
        found = lint.drawing_bounds(out)
        if found is None:
            return
        x0, y0, x1, y1 = found
        dx, dy = int(math.floor(x0)) - PLAIN_MARGIN, int(math.floor(y0)) - PLAIN_MARGIN

        def vertex(m):
            return '<mxGeometry x="%d" y="%d" width=' % (int(m.group(1)) - dx, int(m.group(2)) - dy)

        def waypoint(m):
            return '<mxPoint x="%d" y="%d" />' % (int(m.group(1)) - dx, int(m.group(2)) - dy)

        cells = []
        for c in self._cells:
            c = re.sub(r'<mxGeometry x="(-?\d+)" y="(-?\d+)" width=', vertex, c)
            cells.append(re.sub(r'<mxPoint x="(-?\d+)" y="(-?\d+)" />', waypoint, c))
        self._cells = cells
        self._geom = {k: (x - dx, y - dy, w, h) for k, (x, y, w, h) in self._geom.items()}
        self.width = int(math.ceil(x1)) - dx + PLAIN_MARGIN
        self.height = int(math.ceil(y1)) - dy + PLAIN_MARGIN
        out.write_text(self.to_xml(), encoding="utf-8", newline="\n")

    def save(self, path=None):
        """Write the diagram. A generator calls `d.save()`: the path is the one
        scripts/build.py passes as sys.argv[1], a temporary file. Run on its own
        the generator has nowhere to write - it stops instead of leaving a
        `.drawio` in the working directory that nothing would clean up."""
        if path is None:
            if len(sys.argv) < 2:
                gen = Path(sys.argv[0]).name or "<name>.py"
                raise SystemExit(
                    "%s wrote nothing: a generator is run through build.py, which lints and renders it "
                    "and writes the .drawio.png -\n    python %s %s"
                    % (gen, Path(__file__).resolve().with_name("build.py"), gen))
            path = sys.argv[1]
        bad = self.check_shapes()
        if bad:
            raise SystemExit("Unknown aws4 stencils (they would render blank): %s"
                             % ", ".join("%s=%s" % b for b in bad))
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(self.to_xml(), encoding="utf-8", newline="\n")   # LF on Windows too
        if self.plain:
            self._fit(out)
        print("wrote %s (%d cells, %d stencil names checked, %d bytes)"
              % (out, len(self._cells), len(self._shapes_used), out.stat().st_size))
        if self._named_tiers:
            print(('NOTE: %s: the label says the tier ("application", "data"), as in version 1, because subnet() has '
                   'neither az= nor label=. NEW diagram: write label="Private subnet" there. REVISION of a diagram '
                   'that has these names: leave them.' % ", ".join(self._named_tiers))
                  .encode("ascii", "backslashreplace").decode("ascii"))
        return out


class ContainerGrid:
    """EKS or ECS in detail: rows are the nodes, columns are the Deployments or ECS services, and a Pod or task
    stands where the two cross. It works out every coordinate from the nodes and the columns.

    A Deployment runs on several nodes and a node runs Pods of several Deployments, so neither box is inside the
    other: the nodes are solid rows, the Deployments dashed columns across them. On Fargate there is no node; the
    columns are closed boxes and every task says its zone.

        grid = ContainerGrid("eks", 540, 630)           # "eks" or "ecs"; the cluster frame's top-left corner
        grid.node_group()                               # only when the request names one
        grid.node("Node 1", "1a", "m7i.large")          # a row: name, zone, instance type (only if given)
        grid.node("Node 2", "1c", "m7i.large")
        grid.column("frontend", 1)                      # a column: name, Pods in each row
        grid.column("api", [2, 1])                      # ... or a number per row
        ...
        d.subnet("sn-app", 500, 570, grid.right + 40 - 500, grid.bottom + 30 - 570, "app", az="1a, 1c")
        grid.draw(d)
        d.edge("e4", "ic-alb", "dep-frontend", (0.5, 1), (0.5, 0), points=grid.drop(ALB_X, "frontend"))

    Fargate: `grid.zone("1a")` for each zone instead of node(). Declare the rows and columns first, then read
    `right`, `bottom`, cx() and the rest: they come from what is declared.

    Ids for the edges: "cluster", "node-group" (a named one "node-group-<name>"), "node-1", "node-2", ..., and the
    columns "dep-<name>" (EKS) or "svc-<name>" (ECS), "dep" or "svc" for one without a name. A name that stands in
    several node groups, a DaemonSet, is "gpu/log" for cx() and the rest and "dep-gpu-log" for an edge. A second
    grid on the page needs `prefix="osaka"`: its ids are "osaka-cluster", "osaka-dep-web". reference/layout.md -> "ECS and EKS in detail"."""

    PITCH = 100         # two Pods or tasks side by side
    COL_GAP = 60        # between two columns: room for the arrow from one to the next
    MAX_ICONS = 3       # so many of a kind in one row are drawn one by one; from 4 on it is one icon with ×N

    def __init__(self, kind, x, y, label=None, prefix=""):
        if kind not in ("eks", "ecs"):
            raise ValueError('ContainerGrid(%r): "eks" or "ecs"; Fargate is zone() instead of node()' % (kind,))
        self.kind, self.x, self.y, self._label, self.prefix = kind, x, y, label, prefix
        self._groups: list[dict] = []
        self._frames = False        # node_group() was called: every group has its frame
        self._rows_are = None       # "node" or "zone"

    # ------------------------------------------------------------ what is in it
    def node_group(self, name="", label=None):
        """The nodes and columns declared after this stand in a node group's frame. Call it again for the next
        group, which stands to the right of the first. `name` is the group's own name; `label` replaces the whole
        label ("Auto Scaling<div>group</div>" for ECS on EC2)."""
        if self._groups and not self._frames:
            raise ValueError("node_group() comes before the node() and column() calls of its group")
        if self._groups and (not name or any(g["name"] in ("", name) for g in self._groups)):
            raise ValueError('several node groups need a name each: node_group("general"), then node_group("gpu")')
        self._frames = True
        label = label or ("Node group<div><i>%s</i></div>" % name if name else "Managed<div>node group</div>")
        self._groups.append({"name": name, "label": label, "rows": [], "cols": []})

    def _group(self) -> dict:
        if not self._groups:
            self._groups.append({"name": "", "label": None, "rows": [], "cols": []})
        return self._groups[-1]

    def _row(self, what, row):
        if self._rows_are not in (None, what):
            raise ValueError("one ContainerGrid has node() rows (EC2) or zone() rows (Fargate), not both")
        self._rows_are = what
        self._group()["rows"].append(row)

    def node(self, name, az, note=None):
        """One row: a node or EC2 instance in the zone `az`. Several of one group in the same zone are ONE row,
        `node("Node ×3", "1a")`; a row that stands for the instances of two zones has `az="1a, 1c"`. `note` is the
        second line, the instance type, when the request gives it."""
        self._row("node", {"name": name, "az": az, "note": note})

    def zone(self, az):
        """One row on Fargate: the tasks (Pods) that run in the zone `az`, each labelled with it."""
        self._row("zone", {"name": "", "az": az, "note": None})

    def column(self, name="", each=1, kind=None, containers=None):
        """One column: a Deployment (EKS) or a service (ECS). Leave the name out when the request gives none: the
        box says "Amazon ECS service", and cx(), above(), below() and the rest need no name either.

        `each` is the number of Pods or tasks in every row, or a list with one number per row; 0 leaves a crossing
        empty. `kind` is the word over the name, "Deployment" or "ECS service" unless given ("StatefulSet",
        "DaemonSet"). `containers=["app", "log router"]` draws each Pod or task as a box with its containers in
        it, for a request that asks for them."""
        if not isinstance(name or "", str):
            raise ValueError("column(%r): the name comes first, column(\"web\", %r); for a service the request does not "
                             "name write column(each=%r)" % (name, name, name))
        def number(n):
            return isinstance(n, int) and not isinstance(n, bool) and n >= 0
        if not (number(each) or isinstance(each, (list, tuple)) and all(map(number, each))):
            raise ValueError("column(%r, each=%r): the number of Pods or tasks in every row, 0 or more: 2, or one "
                             "number per row: [2, 1]" % (name, each))
        if kind is not None and not isinstance(kind, str):
            raise ValueError('column(%r, kind=%r): the word over the name: kind="DaemonSet"' % (name, kind))
        if containers is not None and (isinstance(containers, str) or not all(
                isinstance(c, str) and c.strip() for c in containers)):
            raise ValueError('column(%r, containers=%r): a list of names: containers=["app", "log router"]'
                             % (name, containers))
        name = name or ""
        if not name and any(not c["name"] for g in self._groups for c in g["cols"]):
            raise ValueError("two columns without a name cannot be told apart: name them, or draw them as one")
        if name and any(c["name"] == name for c in self._group()["cols"]):
            raise ValueError("column(%r) is there already%s: one call per Deployment or service, with one number per "
                             "row: each=[2, 1]" % (name, " in this node group" if self._frames else ""))
        self._group()["cols"].append({"name": name, "each": each, "containers": list(containers or []), "kind":
                                      kind or ("Deployment" if self.kind == "eks" else "ECS service")})

    # ---------------------------------------------------------------- the sums
    @staticmethod
    def _text_w(*lines) -> int:
        return int(max(sum(CJK_EM if _CJK.match(ch) else LATIN_EM for ch in line) * LABEL_FS for line in lines)) + 1

    def _column_label(self, col) -> str:
        if col["name"]:
            return "%s<div><i>%s</i></div>" % (col["kind"], col["name"])
        return "Amazon ECS<div>service</div>" if col["kind"] == "ECS service" else col["kind"]

    def _key(self, group, col) -> str:
        """What tells a column from the others: its name, with the node group's before it where several have it."""
        same = [c for g in self._groups for c in g["cols"] if c["name"] == col["name"]]
        return "%s/%s" % (group["name"], col["name"]) if len(same) > 1 else col["name"]

    def _counts(self, group, col) -> list[int]:
        n = len(group["rows"])
        each = [col["each"]] * n if isinstance(col["each"], int) else list(col["each"])
        if len(each) != n:
            raise ValueError("column %r: %d numbers for %d rows; give one per node() or zone() call"
                             % (col["name"], len(each), n))
        return each

    def _unit(self, count, az) -> str:
        """The label of one Pod or task: ×N when the icon stands for more than MAX_ICONS, the zone where no node
        says it."""
        return "%s%s%s" % ("Pod" if self.kind == "eks" else "Task", " ×%d" % count if count > self.MAX_ICONS else "",
                           " " + zone_text(az) if self._rows_are == "zone" else "")

    def _plan(self) -> dict:
        """Every box as (x, y, w, h), from the declarations."""
        def tens(v):
            return int(math.ceil(v / 10.0)) * 10
        if not self._groups or any(not g["rows"] or not g["cols"] for g in self._groups):
            raise ValueError("a ContainerGrid needs at least one node() or zone() and one column() in every group")
        on_nodes, boxed = self._rows_are == "node", any(c["containers"] for g in self._groups for c in g["cols"])
        row_h = (160 if boxed else 120) if on_nodes else (140 if boxed else 80)
        row_gap, end = (50, 60) if on_nodes else (30, 26 if boxed else 30)
        top = self.y + (60 if on_nodes else 80) + (30 if self._frames else 0)
        # Rows of several groups line up by zone: a slot is a zone and its how-manieth row in it. A group with a row
        # for all the zones, (2AZ), has its rows from the top.
        def by_zone(g) -> list[tuple] | None:
            out: list[tuple] = []
            for r in g["rows"]:
                found = _ZONE_NAME.findall(str(r["az"]))
                if len(found) != 1:
                    return None
                out.append((found[0], sum(z == found[0] for z, _ in out) + 1))
            return out
        slotted = [by_zone(g) for g in self._groups]
        slots = list(dict.fromkeys(s for each in slotted for s in each or ()))
        zones = list(dict.fromkeys(z for z, _ in slots))
        if len(self._groups) > 1:
            zones.sort()
        slots.sort(key=lambda s: (zones.index(s[0]), s[1]))
        places = [[slots.index(s) for s in each] if each else list(range(len(g["rows"])))
                  for g, each in zip(self._groups, slotted)]
        # Every column ends under the last row of all the groups, so that an arrow from one group to the next is one
        # straight line, whatever the number of their nodes.
        bottom = top + 60 + max(map(max, places)) * (row_h + row_gap) + row_h + end
        plan = {"groups": [], "top": top, "row_h": row_h}
        x = self.x + (30 if on_nodes or self._frames else 40)
        for g, at in zip(self._groups, places):
            gx = x
            x += 30 if self._frames else 0
            row_x = x
            ys = [top + 60 + i * (row_h + row_gap) for i in at]
            if on_nodes:                    # the row's name stands left of the first column
                x += tens(GRICON_SIZE + 12 + 10 + max(self._text_w("%s %s" % (r["name"], zone_text(r["az"])),
                                                                   r["note"] or "") for r in g["rows"]))
            cols = []
            for c in g["cols"]:
                counts = self._counts(g, c)
                shown = [n if n <= self.MAX_ICONS else 1 for n in counts]
                k = max(shown + [1])
                name_w = self._text_w(*[t for t in _TAG.split(self._column_label(c)) if t.strip()])
                w = name_w + (40 if self.kind == "eks" else GRICON_SIZE + 12 + 20)
                pitch = box_w = 0
                if c["containers"]:
                    pitch = max(110, self._text_w(*c["containers"]) + 20)
                    box_w = tens(max(pitch * len(c["containers"]) + 20, GRICON_SIZE + 12 + 12
                                     + max(self._text_w(self._unit(n, r["az"])) for n, r in zip(counts, g["rows"]))))
                    w = max(w, k * box_w + (k - 1) * 20 + 60)
                w = tens(max(w, self.PITCH * k + 40, 150))
                cols.append({"col": c, "key": self._key(g, c), "counts": counts, "shown": shown, "x": x, "w": w,
                             "pitch": pitch, "box_w": box_w})
                x += w + self.COL_GAP
            x -= self.COL_GAP
            for i, r in enumerate(g["rows"]):
                if not on_nodes and not any(c["counts"][i] for c in cols):
                    raise ValueError("no column has a Pod or task in zone(%r): leave that zone() out, or say all the zones "
                                     "in one row, zone(\"1a, 1c\")" % r["az"])
            row_r = x + (30 if on_nodes else 0)
            x = row_r + (30 if self._frames else 0)
            plan["groups"].append({"group": g, "x": gx, "w": x - gx, "row_x": row_x, "row_w": row_r - row_x, "ys": ys,
                                   "cols": cols, "bottom": bottom})
            x += self.COL_GAP
        x -= self.COL_GAP
        plan["right"] = x + (30 if on_nodes or self._frames else 40)
        plan["bottom"] = max(g["bottom"] for g in plan["groups"]) + 30 + (30 if self._frames else 0)
        return plan

    def _column(self, name) -> tuple[dict, dict]:
        """The column with this name, or with "<node group>/<name>". Without a name: the only one there is."""
        every = [(g, c) for g in self._plan()["groups"] for c in g["cols"]]
        if not name and len(every) == 1:
            return every[0]
        hits = [(g, c) for g, c in every if name in (c["key"], c["col"]["name"])] or [
            (g, c) for g, c in every if name == "%s/%s" % (g["group"]["name"], c["col"]["name"])]
        if len(hits) > 1:
            raise ValueError("column %r stands in %d node groups; say which one: %s"
                             % (name, len(hits), " or ".join('"%s"' % c["key"] for _, c in hits)))
        if not hits:
            raise KeyError("no column %r; there is %s" % (name, ", ".join(repr(c["key"]) for _, c in every)))
        return hits[0]

    @property
    def right(self) -> int:
        """The cluster frame's right border. The tier ends 40 px past it."""
        return self._plan()["right"]

    @property
    def bottom(self) -> int:
        """The cluster frame's bottom border. The tier ends 30 px under it."""
        return self._plan()["bottom"]

    def cx(self, name="") -> int:
        """The centre x of a column: where its edges enter and leave at the top and the bottom."""
        _, c = self._column(name)
        return c["x"] + c["w"] // 2

    def cy(self, name="") -> int:
        """The centre y of a column: where its edges enter and leave on the left and the right."""
        g, _ = self._column(name)
        top = self._plan()["top"]
        return top + (g["bottom"] - top) // 2

    # --------------------------------------------------------------- the edges
    def above(self, *names) -> int:
        """The x for a load balancer over the columns it sends to: over the one, or between the first and the last,
        and always clear of the cluster frame's label, which its line has to pass."""
        xs = [self.cx(n) for n in names or ("",)]
        label = [t for t in _TAG.split(self._cluster_label()) if t.strip()]
        return max((min(xs) + max(xs)) // 2, self.x + GRICON_SIZE + 12 + self._text_w(*label) + 20)

    def drop(self, x, name="") -> list:
        """Waypoints from the bottom face of an icon at centre `x` above the cluster into the top of a column."""
        cx = self.cx(name)
        lane = self.y - 30 if self._rows_are == "node" else self.y + 55
        return [] if abs(cx - x) < 1 else [(x, lane), (cx, lane)]

    def below(self, name="", w=440) -> int:
        """The centre x for something `w` wide in the tier under the cluster, a DB cluster frame (440): under the column
        that uses it, but never past the tier's left border (it starts 40 px left of the cluster). On the right the
        tier has to reach it: `max(grid.right + 40, DB_X + w // 2 + 30)`."""
        return max(self.cx(name), self.x - 40 + 30 + w // 2)

    def down(self, name, x, y) -> list:
        """Waypoints from the bottom of a column to something under the cluster with its centre at `x`: down to the
        height `y`, 30 px above it, and across. [] when the column stands right over it."""
        cx = self.cx(name)
        return [] if abs(cx - x) < 1 else [(cx, y), (x, y)]

    def over(self, name, to, y=None, leave=0.5) -> list:
        """Waypoints from the top of a column over its neighbours: to the top of another column (`to` is its name),
        or to the lane x=`to` right of the cluster and down it to `y`. The edge leaves at `(leave, 0)`; take 0.85
        for a column whose top centre already takes an arrow."""
        g, c = self._column(name)
        lane = self.y + (30 if self._rows_are == "node" else 55)
        x = round(c["x"] + leave * c["w"])
        if isinstance(to, str):
            return [(x, lane), (self.cx(to), lane)]
        return [(x, lane), (to, lane), (to, y)]

    def side(self, y) -> tuple:
        """`exit_at` on the cluster frame's right border at the height `y`, for one straight line to an icon there. An
        icon above or below the cluster gets the nearest height on the border, 20 px from the corner."""
        return 1, (min(max(y, self.y + 20), self.bottom - 20) - self.y) / (self.bottom - self.y)

    # ----------------------------------------------------------------- drawing
    def _cluster_label(self) -> str:
        if self._label:
            return self._label
        name = "Amazon %s" % self.kind.upper()
        return ("%s<div>cluster</div>" if self._rows_are == "node" else "%s cluster<div><i>AWS Fargate</i></div>") % name

    def _name_id(self, kind, name="") -> str:
        """"dep" and a name -> "dep-<name>", behind the grid's own prefix."""
        return "-".join(filter(None, (self.prefix, kind, re.sub(r"[^\w-]+", "-", _TAG.sub("", str(name))).strip("-"))))

    def draw(self, d) -> None:
        """Draw it on the Diagram `d`, after the subnet it stands in."""
        plan = self._plan()
        head = "dep" if self.kind == "eks" else "svc"
        if self._name_id("cluster") in d._ids:
            raise ValueError('this page has a ContainerGrid already: give this one a prefix, ContainerGrid(%r, %d, %d, '
                             'prefix="osaka"); its ids are then "osaka-cluster", "osaka-%s-web"'
                             % (self.kind, self.x, self.y, head))
        ids: dict[str, str] = {}
        for c in (c for g in plan["groups"] for c in g["cols"]):
            cid = self._name_id(head, c["key"])
            if cid in ids:
                raise ValueError("columns %r and %r would both get the id %r: change one name" % (ids[cid], c["key"], cid))
            ids[cid] = c["key"]
        d.frame(self._name_id("cluster"), self._cluster_label(), self.x, self.y, plan["right"] - self.x, plan["bottom"] - self.y,
                C.COMPUTE, gricon=self.kind)
        glyph, unit = ("container_1", "pod") if self.kind == "eks" else ("ecs_task", "task")
        nth = 0
        for g in plan["groups"]:
            name = g["group"]["name"]
            if self._frames:
                d.frame(self._name_id("node-group", name), g["group"]["label"], g["x"],
                        plan["top"] - 30, g["w"], g["bottom"] + 30 - (plan["top"] - 30), C.ASG,
                        gricon="group_auto_scaling_group")
            for r, y in zip(g["group"]["rows"], g["ys"]):
                nth += 1
                if self._rows_are == "node":
                    d.group(self._name_id("node", nth), r["name"] + ("<div>%s</div>" % r["note"] if r["note"] else ""), g["row_x"],
                            y, g["row_w"], plan["row_h"], C.COMPUTE, gricon="group_ec2_instance_contents", az=r["az"])
            for c in g["cols"]:
                col = c["col"]
                label = self._column_label(col)
                box = (c["x"], plan["top"], c["w"], g["bottom"] - plan["top"])
                if self.kind == "eks":
                    d.stage(self._name_id(head, c["key"]), label, *box)
                else:
                    d.frame(self._name_id(head, c["key"]), label, *box, C.COMPUTE, gricon="ecs_service")
                cx = c["x"] + c["w"] // 2
                for i, (r, y, count, shown) in enumerate(zip(g["group"]["rows"], g["ys"], c["counts"], c["shown"]), 1):
                    text = self._unit(count, r["az"])
                    step = c["box_w"] + 20 if col["containers"] else self.PITCH
                    for j in range(shown if count else 0):
                        ux = cx + (2 * j - (shown - 1)) * step // 2
                        uid = self._name_id(unit, "%s-%d-%d" % (c["key"], i, j + 1))
                        if not col["containers"]:
                            # the glyph 24 px under a node's border, and level with the containers beside it
                            d.icon(uid, glyph, text, ux - ICON // 2, y + {120: 24, 80: 0, 140: 38}.get(plan["row_h"], 44), C.COMPUTE)
                            continue
                        by = y + (plan["row_h"] - 140) // 2
                        d.frame(uid, text, ux - c["box_w"] // 2, by, c["box_w"], 140, C.COMPUTE, gricon=glyph)
                        for m, inner in enumerate(col["containers"]):
                            ix = ux + (2 * m - (len(col["containers"]) - 1)) * c["pitch"] // 2
                            d.icon("%s-c%d" % (uid, m + 1), "container_1", inner, ix - ICON // 2, by + 52, C.COMPUTE)
