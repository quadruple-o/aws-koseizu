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
    d.multi_az("mz-ecs", 700, 380, 310, 260)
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
    NETWORK = "#8C4FFF"     # VPC, ALB, NAT, IGW, Route 53, CloudFront, endpoints; also Analytics
    COMPUTE = "#ED7100"     # EC2, ECS, EKS, Lambda, Fargate; also Containers
    DATABASE = "#C925D1"    # RDS, Aurora, DynamoDB, ElastiCache
    STORAGE = "#7AA116"     # S3, EBS, EFS
    AIML = "#01A88D"        # Bedrock, SageMaker
    SECURITY = "#DD344C"    # IAM, Cognito, WAF, KMS, ACM, Directory Service, Amplify
    APP_INT = "#E7157B"     # EventBridge, SQS, SNS, Step Functions, API Gateway; also CloudWatch, Systems Manager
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
# can tell them apart: a frame() is "3 3", an Availability Zone and a stage
# box "4 3", and the multi_az() redundancy box "6 3".
MULTI_AZ_DASH = "6 3"
# Short enough to sit inside the 180 px corridor between the AZ boxes.
MULTI_AZ_LABEL = "マルチ AZ 冗長化"
EDGE_STROKE = 1.75
RULE_STROKE = 3
# title(): the subtitle box holds two lines above the rule.
SUBTITLE_LINES = 2

_JA = re.compile(r"[぀-ゟ゠-ヿ一-鿿々ー]")
_CJK = re.compile(r"[぀-ゟ゠-ヿ一-鿿々ー（）、。「」・〜]")
_TAG = re.compile(r"<[^>]+>")
_CIDR = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}\s*/\s*\d{1,2}")

# subnet(): tier -> (stroke, fill, default label). The tiers, not the CIDRs,
# are what a subnet box says; see Diagram.subnet and reference/layout.md.
_SUBNET_TIERS = {
    "public": (C.PUBLIC_SUBNET, C.PUBLIC_SUBNET_FILL, "Public subnet"),
    "app": (C.PRIVATE_SUBNET, C.PRIVATE_SUBNET_FILL, "Private subnet<div>application</div>"),
    "data": (C.PRIVATE_SUBNET, C.PRIVATE_SUBNET_FILL, "Private subnet<div>data</div>"),
    "private": (C.PRIVATE_SUBNET, C.PRIVATE_SUBNET_FILL, "Private subnet"),
}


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

    `right` has two uses. An icon on the corridor whose flow drops straight to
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
              sl=None, fill=None, dash="3 3", align="left", sr=0, valign="top"):
        """A boundary box (AWS Cloud, Region, VPC, subnet, Availability Zone,
        corporate data center, Auto Scaling group) or a stage box.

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
        an Availability Zone or a stage box. `align="center"` centres the
        label the way the official deck draws AZs and stage boxes; see the
        az() and stage() helpers. `sr` (spacingRight) narrows the text area
        from the right, which slides a centred label left by half of it.
        `valign="bottom"` runs the label along the bottom border instead of
        the top - see az() and multi_az()."""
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

    def subnet(self, cid, x, y, w, h, tier, label=None):
        """A subnet box: filled, and labelled by the tier it holds.

        `tier` is "public", "app", "data" or "private" and decides the stroke,
        the fill and the default label:

            public   Public subnet            C.PUBLIC_SUBNET  + PUBLIC_SUBNET_FILL
            app      Private subnet / application
            data     Private subnet / data    C.PRIVATE_SUBNET + PRIVATE_SUBNET_FILL
            private  Private subnet           (one private tier only)

        Split a VPC into these tiers - the public tier, the private
        application tier and the private data tier - with ONE box per tier for
        the whole VPC, running from inside the left Availability Zone box,
        through the corridor, into the right one. Not one box per zone, and
        not one per CIDR: the reader needs to see which tier a resource sits
        in, and 10.0.10.0/24 does not say that. The VPC box keeps its CIDR;
        the subnets do not carry one, and a subnet label containing one raises
        here. Draw the tiers before the az() boxes, so the dashed AZ borders
        stay whole across the fills (reference/layout.md -> "Subnet tiers").

        The padlock (group_security_group) is the official subnet group glyph
        despite the name - reference/icons.md."""
        try:
            stroke, fill, default = _SUBNET_TIERS[tier]
        except KeyError:
            raise ValueError("subnet %s: tier must be one of %s, not %r"
                             % (cid, ", ".join(_SUBNET_TIERS), tier)) from None
        label = default if label is None else label
        if _CIDR.search(_TAG.sub(" ", label)):
            raise ValueError(
                "subnet %s: label %r carries a CIDR. Subnets are drawn per tier, not per CIDR - "
                "use tier=\"public\" / \"app\" / \"data\" and leave the addressing to the step panel."
                % (cid, label))
        self.group(cid, label, x, y, w, h, stroke, gricon="group_security_group", fill=fill)

    def az(self, cid, label, x, y, w, h, label_dx=0, label_bottom=False):
        """Availability Zone: teal dashed 4:3 box, no group icon, label centred
        at the top - the official deck's definition.

        With the zones as COLUMNS and the tiers as rows, the label sits on the
        top border above every tier and nothing crosses it, so the defaults
        are what a VPC diagram wants (reference/layout.md -> "Subnet tiers"
        -> "The AZ labels"). Two escape hatches remain for a diagram that has
        to put something above its tiers: `label_dx` slides the label along
        the border, in px, without moving the box (lint estimates it at the
        shifted position), and `label_bottom=True` moves it to the bottom
        border."""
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
        """Redundancy box: a dashed grey box that says the ONE icon inside it
        runs in every Availability Zone it crosses.

        A resource that spans the zones is drawn as ONE icon on the corridor
        between the AZ boxes (reference/layout.md -> "One icon per logical
        resource"), and on its own that icon says nothing about redundancy.
        This box does: draw it around the icon so it crosses both AZ borders,
        and the reader sees one load balancer, one ECS service, living in both
        zones. It carries no group icon and no service colour on purpose - it
        is not an AWS resource, and nothing in it repeats the icon's own name.

        Use frame() instead for a real AWS resource that CONTAINS several
        different icons (an Aurora DB cluster with its writer and reader), or
        for an Auto Scaling group, which is a resource of its own even around
        one instance and replaces this box. Never both around one icon, and never a frame
        whose label only restates the icon under it - lint reports
        `frame-restates-icon` for that.

        The label is centred on the top border, so keep that border clear of
        edges. `label_bottom=True` moves it to the bottom one, which is what
        the box around the icon the spine drops INTO needs: the spine runs
        down the corridor centre, exactly where a centred label sits.
        `label_dx` slides it along the border instead. Either way it has to
        stay inside the corridor, or the dashed AZ line cuts through it."""
        va = "bottom" if label_bottom else "top"
        if label_dx >= 0:
            self.group(cid, label, x, y, w, h, C.STAGE, dashed=1, dash=MULTI_AZ_DASH,
                       align="center", sl=8 + 2 * label_dx, valign=va)
        else:
            self.group(cid, label, x, y, w, h, C.STAGE, dashed=1, dash=MULTI_AZ_DASH,
                       align="center", sr=-2 * label_dx, valign=va)

    def frame(self, cid, label, x, y, w, h, stroke, gricon, dash="3 3"):
        """Dashed frame for a real AWS resource that CONTAINS several
        different icons and spans the Availability Zones - an Aurora DB
        cluster around its writer and its reader.

        An EKS cluster is the same kind of frame: "Amazon EKS cluster" with the
        `eks` glyph, around the nodes and their Pods (reference/layout.md ->
        "EKS cluster frame").

        The one exception is a group that IS a resource of its own rather than
        a second name for what is inside it: an Auto Scaling group, drawn with
        its `group_*` icon around ONE instance glyph.
        There the frame does the job multi_az() does elsewhere, and lint
        exempts a `group_*` corner glyph from `frame-restates-icon`. Never
        draw both boxes around one icon.

        One icon on its own does NOT get a frame: a dashed box labelled
        "Amazon ECS service" around a single ECS icon is two names for one
        thing, and lint reports `frame-restates-icon`. What that icon needs is
        multi_az(), which says it runs in both zones without renaming it.

        Inside a frame, draw ONE icon per logical member, centred on the
        corridor between the AZ boxes. Only things that really differ per zone
        - a NAT gateway, an Aurora writer and reader - get an icon each, in
        that zone's half of the tier; lint reports `frame-twin-icons` for a
        look-alike pair inside one frame.

        `stroke` is the service's colour constant (C.COMPUTE for ECS, C.DATABASE
        for Aurora and EKS, C.ASG for an Auto Scaling group). `gricon` is a group
        icon (`group_auto_scaling_group`) or the service's own glyph (`ecs`,
        `eks`, `aurora`), which the group shape draws as line art in
        the stroke colour in the top-left corner. Label in English, top-left.
        Draw it after the subnets it crosses and before the icons inside it;
        nest frames 40 px apart (reference/layout.md -> "Frames")."""
        self.group(cid, label, x, y, w, h, stroke, gricon=gricon, dashed=1, dash=dash)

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
             label_above=False, label_pos=None):
        """Resource icon: line art with no background square.

        Only for things the official package ships no service icon for -
        internet / NAT / customer gateways, Transit Gateway attachments, a VPC
        endpoint where the endpoint itself is the subject (a diagram that only
        reaches services over one draws no glyph), EC2 instances (`instance2`), the RDS M / S / R cylinders,
        generic actors (reference/icons.md has the table). Everything else,
        inside a VPC or not, uses service().

        `label_pos` is "bottom" (default), "top" or "right"; `label_above=True`
        is an alias for "top". Moving the label frees the face it covered and
        blocks the one it moves to - and a name under the glyph is the house
        style, so move it only for a reason (reference/layout.md -> "Where the
        label goes"): "right" for a corridor icon that drops straight down,
        "top" for the three cases listed there."""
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
                label_above=False, label_pos=None):
        """Service icon: the product logo on a filled colour square. The default
        for every AWS service, inside a VPC or not - the ALB
        (`elastic_load_balancing`) in the public tier its nodes live in and
        the ECS service (`ecs`) in the application tier included. One icon on
        the corridor, in a multi_az() box when it runs in every zone; never a
        frame() around a line-art node (reference/layout.md -> "Load
        balancers").

        The label belongs UNDER the glyph - that is the default, and where the
        AWS PDFs put a service name. Two exceptions free the bottom face:
        `label_pos="right"` for an icon centred on the corridor whose flow drops
        straight down to the icon below and whose right face is free (the load
        balancer: its edge is one vertical line from (0.5, 1) to (0.5, 0), and
        the badge goes at `sw`), and `label_above=True` (or `label_pos="top"`),
        which costs the top face and needs one of the three cases in
        reference/layout.md -> "Where the label goes". Shorten a name that will
        not fit (the load balancer is labelled `ALB`) rather than moving it."""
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
            '<mxfile host="Electron" version="29.6.1">\n'
            '  <diagram name="%s" id="diagram-1">\n'
            '    <mxGraphModel dx="%d" dy="%d" grid="0" gridSize="10" guides="1" tooltips="1" '
            'connect="1" arrows="1" fold="1" page="0" pageScale="1" pageWidth="%d" pageHeight="%d" '
            'math="0" shadow="0">\n'
            "      <root>\n"
            '        <mxCell id="0" />\n'
            '        <mxCell id="1" parent="0" />\n'
            % (self.name, self.width + 60, self.height + 70, self.width, self.height)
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
        return out
