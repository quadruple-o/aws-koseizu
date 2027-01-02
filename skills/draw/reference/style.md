# Style: AWS Reference Architecture

The look of the AWS reference architecture PDFs, reduced to the constants in
`scripts/awsdiagram.py`. The PDFs are the authority; this file is the summary
and says where each value came from. A **boundary** is an AWS box with a
**group icon** in its corner; a **stage box** (`stage()`) is a box that is not;
a **step badge** is the black numbered circle; an **edge** a connection line.

## Contents

- Which official look this is
- The look
- Exact values
- Sizes as ratios of the icon
- Rules from the official deck
- Line jumps
- Stage boxes
- Fonts and Japanese line breaking
- Branding
- What not to do
- Getting and measuring the official sources
- Verification log

## Which official look this is

AWS has published more than one look. This skill reproduces the reference
architecture PDFs of 2024–2026 with **black circular step badges**, dark
boundary labels and flat filled icons (hybrid DNS, GovCloud, OpenSearch, data
mesh, industrial computer vision, Bedrock AgentCore). The networking PDFs
(Direct Connect, SD-WAN) and the 2020–2022 diagrams look different: blue
rounded-square badges, boundary labels in the border colour, lightly filled
subnets, an Availability Zone in `#007CBD` or `#00A0C8`. Extending one of
those, match it deliberately; do not mix the two.

## The look

| Element | What the PDFs do |
| --- | --- |
| Service icons | Filled colour square with the product glyph, label centred underneath in dark text, optional italic sub-label. No rounded container, no category word. Line art only where the package has no service icon (`reference/icons.md`) |
| Boundaries | Thin coloured border, group icon in the top-left corner, label in dark text beside it — never in the border colour. Region dashed; VPC and subnets solid. No fill, with one exception: public and private subnets are tinted, so the tiers read at a glance (`subnet()`) — the one place this skill follows the older AWS look, which lightly fills its subnets |
| Availability Zones | No frame: each tier names its zones after its name (`Private subnet (1a, 1c)`), each icon in it says how many it runs in (`ALB (2AZ)`), `az=`. The PDFs draw a teal dashed box per zone and repeat the icons in each; this skill does that (`az()`) only when the request asks for it |
| Frames | Dashed box in the service's colour, the service's own glyph as line art in the corner, label top-left in dark text; for a real AWS resource that holds others — `frame()`: an ECS cluster and the service in it, an EKS cluster, an Aurora DB cluster with its writer and reader, an Auto Scaling group. An EC2 instance that holds tasks or Pods is a solid box with its group icon. Drawn in detail, the instances are rows and the services or Deployments dashed boxes across them (`reference/layout.md` → "ECS and EKS in detail"). Never a frame that only repeats the name of the one icon in it |
| Stage boxes | Thin dashed grey box, no group icon, label centred at the top — `stage()` |
| Step badges | Black filled circles with white bold numerals, about three quarters of the icon side, the same size in the diagram and in the panel. The PDFs let them straddle a boundary border; this skill keeps them off border lines, which they would paint over (`reference/layout.md` → "Step badges") |
| Step panel | Full-height light grey column on the right, 21–27 % of the page width. Black badges, prose, service names in bold, no per-step heading |
| Title | Large bold title, regular subtitle, then a grey rule between the title block and the diagram |
| Edges | Thin dark lines, straight and right-angled, small solid arrowheads |
| AWS Cloud group icon | Most PDFs use the logo form (`group_aws_cloud_alt`); this skill uses the cloud form (`group_aws_cloud`) unless the request asks for the logo — see "Branding" |
| Shadows, gradients | None |

## Exact values

The builder's constants. Theme pairs use draw.io's `light-dark()` so a diagram
opened on a dark canvas stays readable; the official diagrams are light-only,
and the pairs cost nothing.

```
text                light-dark(#232F3E,#F2F3F3)       C.DARK
edges               light-dark(#232F3E,#D5DBDB)       C.LINE    strokeWidth 1.75
step panel          light-dark(#EAEDED,#2A3439)       C.PANEL
step badge          fill light-dark(#000000,#FFFFFF)  text light-dark(#FFFFFF,#000000)
title rule          light-dark(#545B64,#9BA7B0)       C.RULE    strokeWidth 3
footnotes           light-dark(#7F7F7F,#9BA7B0)       C.GRAY

AWS Cloud           C.LINE   solid                    group_aws_cloud
Region              #00A4A6  dashed, pattern 3 1      group_region
VPC                 #8C4FFF  solid                    group_vpc2
Public subnet       #7AA116  solid, fill light-dark(#F2F6E8,#2C3A22)   group_security_group / group_subnet
Private subnet      #00A4A6  solid, fill light-dark(#E6F6F7,#1B3639)   same
Availability Zone   #00A4A6  dashed, pattern 4 3, no group icon, label centred   az(), only when asked for
Stage box           #7D8998  dashed, pattern 4 3, label centred                  stage()
Redundancy box      #7D8998  dashed, pattern 6 3, label centred on a border    multi_az(), only when asked for
Corporate data center, on-premises   #7D8998 solid   group_corporate_data_center / group_on_premise
Auto Scaling group  #ED7100  dashed                   group_auto_scaling_group   frame()
EKS cluster          C.COMPUTE dashed, pattern 3 3, glyph eks as line art   frame()
ECS cluster         C.COMPUTE dashed, pattern 3 3, glyph ecs as line art   frame()
ECS service         C.COMPUTE dashed, pattern 3 3, glyph ecs_service       frame()
EC2 instance        C.COMPUTE solid                    group_ec2_instance_contents
Aurora DB cluster   C.DATABASE dashed, pattern 3 3, glyph aurora as line art        frame()
AWS account         #E7157B  solid                    group_account
boundary strokeWidth 2.25
```

Icon category colours (`reference/icons.md` maps each service to one):

```
Compute / Containers    #ED7100     Database          #C925D1     Storage      #7AA116
Networking / Analytics  #8C4FFF     AI/ML             #01A88D     Security     #DD344C
App integration / Mgmt  #E7157B     Developer Tools   #C925D1     IoT          #7AA116
```

Three values are not official, so do not reintroduce them: `#147EBA` for the
Availability Zone (draw.io's own sidebar template), `#687078` for the rule and
`#EDEFF0` for the panel (earlier versions of this skill). None of them appears in the icon package, the deck or the PDFs.

## Sizes as ratios of the icon

Everything scales from the icon side. The official PDFs draw the icon small
and text and lines large relative to it; keeping those proportions is what
makes a diagram read as official at any pixel size. Builder constants at
`ICON = 48`:

| Element | Official ratio | Builder |
| --- | ---: | --- |
| icon side | 1 | `ICON` 48 |
| icon label, subnet / VPC / frame labels, panel text, note, footer | 0.32 | `LABEL_FS` 16 |
| AWS Cloud and Region labels, subtitle | 0.42 | `BIG_LABEL_FS` 20 |
| title | 0.85 | `TITLE_FS` 40 |
| step badge diameter; numeral half of it | 0.76 | `BADGE_D` 36, `BADGE_FS` 18 |
| group icon | 0.85 | `GRICON_SIZE` 40 |
| boundary stroke | 0.045 | `GROUP_STROKE` 2.25 |
| edge stroke | 0.036 | `EDGE_STROKE` 1.75 |
| title rule | 0.07 | `RULE_STROKE` 3 |
| edge label | 0.21–0.28 | 13 px |
| panel width | 21–27 % of the page | `panel_w / width` |

Change these together or not at all: one larger constant on its own stops the
diagram looking official, and `reference/layout.md` assumes these values.

## Rules from the official deck

The icon deck (the PPTx toolkit offered next to the icon package) states the
rules the PDFs follow:

- Labels take at most two lines (here the zones are a third), never break inside a word, and keep "AWS" or
  "Amazon" on the same line as the first word of the service name. Break long
  labels yourself with `<div>` rather than letting draw.io wrap.
- One step-badge size per diagram; the builder uses `BADGE_D` in the diagram
  and in the panel for that reason.
- Edges are straight lines and right angles only, no curves or diagonals. The
  deck prefers open arrowheads; the PDFs use small solid ones and the builder
  follows the PDFs.
- Boundaries are unfilled, with a thin border and the label in the text
  colour rather than the border colour.
- The step panel takes 21–27 % of the page width.

## Line jumps

Every edge carries `jumpStyle=arc` (the builder adds it), so crossings arc
over each other instead of forming ambiguous crosses. The official PDFs have
no jumps; they avoid crossings by layout. The arcs are a deliberate legibility
deviation, and `Diagram(jumps=False)` removes them for a strictly official
look.

## Stage boxes

`stage()` — a functional group that is not an AWS boundary ("Order intake",
"Training pipeline", 取り込み): thin dashed grey, no group icon, label centred
at the top. The deck's "Generic group" and the pipeline boxes in the PDFs look
like this.

AWS boundaries stay unfilled whatever they contain. A stage label is the
classic step-badge collision: a badge placed on the top edge of a stage box
lands on the centred label, so put badges on a corner and re-check after every
layout change.

## Fonts and Japanese line breaking

The font is a stack, inlined into every style string by the builder:

```
Helvetica,Hiragino Kaku Gothic ProN,Yu Gothic,Meiryo,sans-serif
```

Amazon Ember is not available, and Helvetica has no Japanese glyphs; the
browser falls through per character, so Latin keeps Helvetica and Japanese
picks up the first face that has it (commas are safe in a draw.io style; only
`;` and `=` are delimiters). Bold renders in both scripts. Prose is Japanese,
AWS names and boundary labels stay English (the language table is in SKILL.md).

禁則処理 is handled for you. The builder wraps any label containing Japanese in
`<span lang="ja" style="line-break:strict;">`, because draw.io otherwise starts
lines with a 長音符 or a small kana (「解決する。ロ / ードバランサー」). Chrome
honours `line-break: strict` only when the same element carries `lang="ja"`;
neither alone works. Do not add the wrapper by hand as well, or labels end up
double-wrapped.

## Branding

Match the layout, colours and typography of the PDFs, not the marks that make a
page an AWS publication:

| On the page | Default | When the request asks for it |
| --- | --- | --- |
| The "AWS Reference Architecture" wordmark (or「AWS リファレンスアーキテクチャ」as a heading), the "Reviewed for technical accuracy <date>" line, Amazon's copyright notice | left out | **still left out**: the page would claim to be an AWS publication. The hand-over says so. W `aws-publication`, which `d.asked()` does not take |
| The AWS logo form of the AWS Cloud group icon (`group_aws_cloud_alt`, what most official PDFs use) | the cloud form, `group_aws_cloud` | drawn: `d.asked("branding", ..)` |
| The user's own copyright line, a disclaimer (「AWS の公式発行物ではない」), a footer | left out: the missing branding says it, and the page ends 30 px under the lowest box (`reference/layout.md` → "Margins") | drawn: `d.asked("branding", ..)` when lint reports it |

## What not to do

The common "AWS-ish" house style - pastel rounded containers around every
icon with a category word on the box, teal rounded-square step badges, a blue
step panel with bold headings, an orange title rule - is not what the AWS PDFs
look like. When asked for "the AWS official look", ignore it. Dropping the
containers also stops long service names overflowing a fixed-width box.

## Getting and measuring the official sources

Download a PDF and rasterise it (`pip install pypdfium2`, no system
dependencies); <https://aws.amazon.com/architecture/reference-architecture-diagrams/>
lists the names:

```bash
curl -sL -o ref.pdf "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/<name>.pdf"
pip install pypdfium2 pillow
python3 -c "import pypdfium2 as p; p.PdfDocument('ref.pdf')[0].render(scale=2.2).to_pil().save('ref.png')"
```

For exact values read the vectors rather than the pixels: `pip install pymupdf`,
then `page.get_drawings()` gives stroke colours, widths and dash patterns and
`page.get_text("dict")` font sizes; a page is 960 × 540 pt, so divide by the
icon side you measure to get the ratios above. Colours come from the icon
package on <https://aws.amazon.com/architecture/icons/>:

```python
import zipfile, re
z = zipfile.ZipFile("Icon-package.zip")
svg = z.read("<Architecture-Service-Icons_.../Arch_Storage/48/Arch_Amazon-Simple-Storage-Service_48.svg>").decode()
print(re.findall(r'fill[:="\s]*#([0-9A-Fa-f]{6})', svg))
```

Group colours are one SVG each in `Architecture-Group-Icons_<release>/`. The
line styles of boxes that have no group icon (Availability Zone, security
group, generic group) are on the "Groups" slide of the PPTx deck offered on the
same page.

<details>
<summary>Verification log</summary>

- 2026-08-30: measured with PyMuPDF, 13 PDFs (technical-accuracy dates).
  Black-badge family: hybrid-dns_route53-resolver-endpoint-ra (2025-01),
  hybrid-connectivity-between-aws-govcloud-and-commercial-regions (2024-11),
  amazon-opensearch-trending-queries-with-glue-and-amazon-bedrock (2024-12),
  identify-product-defects-using-industrial-computer-vision-ra (2024-10),
  data-mesh-with-amazon-datazone (2024-11), building-unified-catalog-with-datazone
  (2024), cost-analysis-and-optimization-with-amazon-bedrock-agentcore-on-aws
  (2026-06-15, docs.aws.amazon.com/solutions). The other family:
  traffic-encryption-options-direct-connect-ra (2025-03),
  sd-wan-deployment-models-ra (2024-12), scaling-PHP-applications-on-AWS-ra
  (2022-01), Temenos-on-aws (2021), serverless-architecture-for-global-applications-ra
  (2020), serverless-analytics-for-mobile-gaming (2021-08).
- Black-badge family, page 960 × 540 pt: icon 28.3 pt (21.3–29.3); labels
  9 pt Amazon Ember, sub-labels italic; title 24 pt bold (20 in two);
  subtitle 12; badge 21.5 pt with Arial Bold 11 numerals (17 / 9 and 20 / 9
  in two); panel `#EAEDED` in 13 of 13, width 21.3–26.9 %; rule `#545B64`
  2.0 pt in 12 of 13 (one `#16191F` 1.0); boundary strokes 1.0–1.26 pt;
  edges 1.0 pt with solid heads; Region `#00A4A6` dash [3.78 1.26]; AZ
  `#00A4A6` dash [5.04 3.78], label black 10 pt centred; stage boxes
  `#7D8998` [4.8 3.6] or `#5A6B86` [4 3], label centred; the AWS Cloud group icon in its
  logo form in 6 of the 7 PDFs that have one; no line jumps, no shadows.
- `Icon-package_07312026` and `AWS-Architecture-Icons-Deck_For-Light-BG_07312026.pptx`:
  category fills as in "Exact values" (all 305 service icons flat, no
  gradients); deck defaults icon 36 pt, group icon 30 pt, labels 12 pt Arial,
  boundaries 1.25 pt unfilled; AZ `#00A4A6` dash with a centred label
  (slides 9, 25); Region sysDash; ASG dash; callouts 25.9 / 21.6 pt and "do
  not mix sizes" (slide 18); label rules (slide 17); arrow rules (slide 16).
- `#147EBA` appears only in draw.io `Sidebar-AWS4.js` (the 'Availability
  Zone' template and the Region `fontColor`); `#687078` and `#EDEFF0` appear
  in none of the official material.
</details>
