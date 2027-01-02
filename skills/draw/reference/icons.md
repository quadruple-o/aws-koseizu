# Icons

Which **stencil name** (the `shape` argument, `mxgraph.aws4.<name>`) to give
`service()` (a **service icon**: glyph on a filled square), `icon()` (a
**resource icon**: line art) and `group(gricon=)` (a **group icon** in a
boundary's corner), which colour constant goes with it, and which names draw
something other than what they are called. Paths are relative to the skill
directory.

## Contents

- Service icon or resource icon
- Colour per service
- Stencil name per service
- Names that do not exist
- Names that draw the wrong thing
- One service, many instances
- Amazon ECS and Amazon EKS: icons for the levels
- Load balancers: one ordinary icon
- Group icons
- Probing a name
- Naming in labels
- Are these icons current?
- Verification log

## Service icon or resource icon

Use `service()` for every AWS service, inside a VPC or not: the official
reference architectures draw filled squares wherever a service icon exists.
Use `icon()` only where the package ships no service icon:

| Line art | Stencil names |
| --- | --- |
| VPC gateways, endpoints, attachments | `internet_gateway`, `nat_gateway`, `customer_gateway`, `vpn_gateway`, `vpn_connection`, `endpoints`, `transit_gateway_attachment`, `elastic_network_interface` |
| EC2 instances in a subnet | `instance2` (one), `instances` (several) |
| RDS instance roles | `service("rds")` / `service("aurora")` with the role in the italic sub-label (*プライマリ* / *スタンバイ* / *リーダー*). The `db_instance` (M) / `db_instance_standby` (S) / `db_instance_read_replica` (R) cylinders only where the diagram's subject IS the instance roles — see "One service, many instances" |
| Route 53 components | `route_53_resolver`, `route_53_resolver_dns_firewall`, `hosted_zone` |
| Components inside their own service's boundary | `lambda_function`, `cloudfront_functions`, `glue_crawlers`, `glue_data_catalog`, `eventbridge_scheduler`, `queue`, `topic`, `container_1` (a Pod, a container), `ecs_task`; `application_load_balancer` / `network_load_balancer` — only where a diagram really is about the nodes; the load balancer itself is a service icon, see "Load balancers: one ordinary icon" |
| Generic actors and devices, in `C.DARK` | `users`, `user`, `client`, `mobile_client`, `internet`, `internet_alt1`, `internet_alt2`, `traditional_server`, `office_building`, `generic_application`, `generic_database`, `generic_firewall`; sensors `sensor`, `iot_thing_*` in `C.IOT`. A generic icon for something the request does not place on AWS (an in-house API, a SaaS) stands OUTSIDE the AWS Cloud box - in a Corporate data center box when it is in-house (layout.md "Services outside the VPC") |

**A sub-resource name standing on its own is the trap.** `cloudwatch_logs`,
`cloudwatch_synthetics`, `queue`, `topic`, `ecs_task`, `lambda_function` are
the line-art glyphs for something INSIDE its service's boundary. A diagram
that reaches CloudWatch Logs, SQS or ECS as a regional service from outside
draws the service's own square — `service("cloudwatch_2", "Amazon CloudWatch
Logs")`, `service("sqs")`, `service("ecs")` — with the full product name as
the label and the role in the italic sub-label. The giveaway in a render is a
column of filled squares with one line-art glyph in it; lint reports it as W
`service-as-resource` (a task on its own as `container-levels`), and the checklist has
it as item 22.

`lint.py` checks these traps. `stencil-superseded` (W) names the current glyph
for the older artwork the registry keeps: `quicksight` -> `quick_suite`,
`certificate_manager` / `certificate_manager_2` -> `certificate_manager_3`,
`cloudwatch` -> `cloudwatch_2`, `group_vpc` -> `group_vpc2` (the table "Names
that draw the wrong thing" below; the list is `SUPERSEDED` in `scripts/lint.py`
and the two move together). `stencil-empty` (W) does the same for a name that has no
picture at all (`EMPTY`, same table). `resource-as-service` (W) reports a name that the
registry lists only as a resource icon - `cloudfront_functions`,
`lambda_function`, `queue` ... - drawn with `service()`; a name that exists in
both forms (`certificate_manager`) is left alone.

The registry `reference/aws4-shapes.json` tells the two apart without a
render: a name under a domain category (`compute`, `networking` ...) is a
service icon, a name under `sub_resources` a resource icon, `groups` holds
group icons. Where `x` and `x_2` / `x_3` both exist the suffixed name is the newer
artwork. A resource glyph on a filled square
(`service("nat_gateway")`) and a service glyph as line art
(`icon("elastic_load_balancing")`) are forms AWS never ships; the names are
real, so `save()` cannot catch either — probe.

## Colour per service

Constants in `scripts/awsdiagram.py`, values read from the official
`Arch_*_48.svg` files; where two official categories share a value one
constant serves both. Resource icons take the colour of their service
(`endpoints` is `C.NETWORK`, `db_instance` is `C.DATABASE`). The colour goes with the
service, not with its neighbours in the picture: AWS WAF beside CloudFront stays
`C.SECURITY`. `lint.py` compares every square with the registry, which holds the same
values per category (W `service-colour`).

| Constant | Value | Services |
| --- | --- | --- |
| `C.COMPUTE` | `#ED7100` | EC2, Lambda, Fargate, Elastic Beanstalk, Batch; Containers: ECS, EKS, ECR; also Media Services |
| `C.DATABASE` | `#C925D1` | RDS, Aurora, DynamoDB, ElastiCache, DocumentDB, Neptune, MemoryDB, DMS |
| `C.STORAGE` | `#7AA116` | S3, EBS (`elastic_block_store`), EFS (`elastic_file_system`), FSx, AWS Backup; also Cloud Financial Management |
| `C.NETWORK` | `#8C4FFF` | VPC, Elastic Load Balancing, Route 53, CloudFront, Transit Gateway, Direct Connect, Site-to-Site VPN, Client VPN, PrivateLink, Global Accelerator, API Gateway; Analytics: Kinesis Data Streams, Data Firehose, Glue, Athena, Lake Formation, OpenSearch Service, MSK, EMR, Redshift, and the unified Amazon SageMaker platform (`sagemaker_2`) |
| `C.AIML` | `#01A88D` | Bedrock, Bedrock AgentCore, SageMaker AI (`sagemaker`), Comprehend, Rekognition, Textract, Transcribe, Polly, Lex; also Migration (DataSync, Transfer Family) and End User Computing (WorkSpaces) |
| `C.SECURITY` | `#DD344C` | IAM, KMS, Cognito, WAF, Shield, Certificate Manager, Secrets Manager, Directory Service, GuardDuty; also Amplify (Front-End Web & Mobile) and Amazon Quick, SES and Connect (Business Applications) |
| `C.APP_INT` | `#E7157B` | EventBridge, SQS, SNS, Step Functions, AppFlow, Amazon MQ; Management & Governance: CloudWatch, Systems Manager, CloudTrail, Config, CloudFormation, Organizations |
| `C.DEV_TOOLS` | `#C925D1` | CodePipeline, CodeBuild, CodeDeploy, CodeCommit, CodeArtifact, X-Ray (`xray`) — same value as Database |
| `C.IOT` | `#7AA116` | IoT Core, IoT Greengrass, IoT SiteWise, and the `sensor` / `iot_thing_*` line art — same value as Storage |

## Stencil name per service

S = `service()`, R = `icon()`, G = `group(gricon=)`. Every name below exists
in the registry and renders as the official glyph; "Names that draw the wrong
thing" lists the near misses.

| Service | Stencil name | Notes |
| --- | --- | --- |
| Transit Gateway | `transit_gateway` S; `transit_gateway_attachment` R | One attachment per VPC, in the band between the VPC border and the tiers, level with the first tier's icon row |
| Direct Connect | `direct_connect` S | No stencil for the Direct Connect gateway (the package has a resource icon for it); describe it in the step text |
| Site-to-Site VPN, Client VPN | `site_to_site_vpn` S, `client_vpn` S; `customer_gateway`, `vpn_gateway`, `vpn_connection` R | |
| Route 53 | `route_53` S; `route_53_resolver`, `route_53_resolver_dns_firewall`, `hosted_zone` R | The official hybrid-DNS diagram draws Resolver endpoints as line art too |
| Directory Service, Managed Microsoft AD | `directory_service` S + italic sub-label; `aws_managed_microsoft_ad` R | The square for the service; the line art for one directory inside a picture that already has the square |
| EKS | `frame(gricon="eks")` for the cluster, `group_ec2_instance_contents` for the node, `container_1` R for the Pod — "Amazon ECS and Amazon EKS". `eks` S for a control plane the request asks for, or for EKS as one step outside a VPC. `eks_cloud`, `eks_anywhere`, `eks_distro` are other products | `C.COMPUTE` |
| ECS, Fargate | `frame(gricon="ecs")` for the cluster, `frame(gricon="ecs_service")` for the service, `ecs_task` R for the task — same section. `ecs` S for ECS as one step outside a VPC. `fargate` S is the product glyph, for a diagram about Fargate itself; `container_1` ... `container_3` R for containers inside a task | `C.COMPUTE` |
| ECR | `ecr` S; `container_registry_image`, `registry` R | |
| CodePipeline, CodeBuild, CodeDeploy, CodeCommit, CodeArtifact, X-Ray | same names S (`xray`) | `C.DEV_TOOLS` |
| CodeConnections | none, in draw.io or in the package | Edge label or step text; `codestar` is the retired CodeStar glyph |
| IoT Core | `iot_core` S; `sensor`, `iot_thing_temperature_sensor` ... R | `C.IOT` |
| Kinesis Data Streams, Data Firehose | `kinesis_data_streams` S, `kinesis_data_firehose` S | `kinesis` is the family glyph. Label the second "Amazon Data Firehose": the glyph is the renamed product's |
| Glue, Athena | `glue` S, `athena` S; `glue_crawlers`, `glue_data_catalog` R | |
| QuickSight, Amazon Quick | `quick_suite` S | The package now ships only Amazon Quick (`C.SECURITY` value); `quicksight` is the older chart glyph. Label with the name the user uses |
| OpenSearch Service | `elasticsearch_service` S; `opensearch_*` R for nodes and dashboards | The name is old, the glyph is current |
| MSK | `managed_streaming_for_kafka` S; `msk_amazon_msk_connect` R | |
| SageMaker | `sagemaker` S = SageMaker AI (`C.AIML`); `sagemaker_2` S = the unified Amazon SageMaker platform (`C.NETWORK`) | Two products, two glyphs |
| Bedrock, AgentCore | `bedrock` S, `bedrock_agentcore` S | AgentCore has no resource icons: one square per capability, labelled "AgentCore Runtime"; see "One service, many instances" |
| API Gateway | `api_gateway` S | `C.NETWORK`: AWS files it under Networking & Content Delivery, not with EventBridge and SQS |
| EventBridge, SQS, SNS, Step Functions, AppFlow | same names S; `eventbridge_scheduler`, `eventbridge_pipes`, `queue`, `topic` R | `C.APP_INT` |
| CloudWatch, Systems Manager, CloudTrail | `cloudwatch_2` S, `systems_manager` S, `cloudtrail` S; `cloudwatch_logs`, `cloudwatch_synthetics` R | `C.APP_INT`; plain `cloudwatch` is the older glyph |
| Cognito, WAF, Shield, Secrets Manager, Amplify | same names S | `C.SECURITY` |
| GuardDuty, Security Hub, Inspector, Macie, Detective | `guardduty` S, `security_hub` S, `inspector` S, `macie` S, `detective` S | `C.SECURITY`; in the 「監査とセキュリティ」 box with Config (`config` S) and CloudTrail, see layout.md |
| Certificate Manager | `certificate_manager_3` S | `certificate_manager` and `certificate_manager_2` are older glyphs |
| IAM, KMS | `identity_and_access_management` S, `key_management_service` S | `iam` and `kms` draw empty squares |
| CloudFront | `cloudfront` S; `cloudfront_functions` R | |
| Elastic Load Balancing | `elastic_load_balancing` S, labelled `ALB` / `NLB` to the right of the glyph when it drops straight to the icon below, under it otherwise | `application_load_balancer`, `network_load_balancer`, `gateway_load_balancer`, `classic_load_balancer` R when types must be told apart |
| ElastiCache | `elasticache` S + italic engine | `elasticache_for_valkey` / `_redis` / `_memcached` R only when engines must be told apart in one diagram |
| RDS, Aurora, DynamoDB | `rds`, `aurora`, `dynamodb` S; `rds_multi_az`, `db_instance*` R | |
| EC2, Lambda | `ec2` S, `lambda` S; `instance2`, `instances`, `lambda_function` R | |
| S3, EBS, EFS | `s3`, `elastic_block_store`, `elastic_file_system` S; `s3_files` R (S3 Files) | `ebs` and `efs` do not exist |
| Corporate data center, on-premises | `group_corporate_data_center` G (building), `group_on_premise` G (server rack, the official "Server contents") | `corporate_data_center` / `corporate_data_center2` R are draw.io-only building glyphs; `office_building` R is the official one |
| People | `users` (three), `user` (one) R | Official `Res_Users` / `Res_User`; `illustration_users` is draw.io-only |
| Devices | `client` (desktop) R, `mobile_client` (phone) R | Official `Res_Client` / `Res_Mobile-client`; `illustration_devices`, `mobile` are draw.io-only |
| Internet, servers, generic | `internet`, `internet_alt1`, `internet_alt2`, `traditional_server`, `generic_application`, `generic_database`, `generic_firewall` R | Official General icons |

## Names that do not exist

`save()` refuses these (`check_shapes()` validates every name against the
registry), and `scripts/probe.py` names the closest real ones.

| Wanted | Does not exist | Use |
| --- | --- | --- |
| Public / private subnet group icon | `group_public_subnet`, `group_private_subnet` | `group_security_group` (padlock, the official subnet glyph) or `group_subnet`; the stroke colour tells them apart |
| Managed Microsoft AD | `managed_microsoft_ad` | `directory_service` + sub-label; its line art is `aws_managed_microsoft_ad` |
| CodeConnections | `codeconnections` | Edge label |
| Devices | `devices` | `client`, `mobile_client`, `illustration_devices` |
| Hosted zone | `route_53_hosted_zone` | `hosted_zone` |
| OpenSearch Service | `opensearch_service` | `elasticsearch_service` |
| Bedrock Agents, AgentCore | `bedrock_agents` | `bedrock_agentcore` |
| Direct Connect gateway | `direct_connect_gateway` | Step text |
| Short names | `ebs`, `efs`, `x_ray` | `elastic_block_store`, `elastic_file_system`, `xray` |
| Kubernetes pod, node | `pod`, `node`, `kubernetes` | `container_1`, `instance2` |

## Names that draw the wrong thing

These exist, so `save()` accepts them and the render is wrong. Probe anything
not in the tables above.

| Wanted | Do not use | Use |
| --- | --- | --- |
| Amazon ECS as one icon | `icon("ecs_service")` or `icon("ecs_task")` on its own — a stack of cards, one card, which do not read as ECS without the frames around them | in a VPC the levels (cluster > service > task); outside one `service("ecs")`, the filled square |
| Amazon Aurora | `aurora_instance`, `aurora_instance_alt` — the "Amazon Aurora" wordmark, illegible at diagram size | `aurora` (cylinder with a spark) for every instance, role in the sub-label |
| RDS instance | `rds_instance`, `rds_instance_alt`, `rds_postgresql_instance`, `rds_mysql_instance` ... — wordmarks (W `engine-icon`) | `db_instance` / `db_instance_standby` / `db_instance_read_replica`, or `service("rds")` |
| EC2 instance | `instance` — an empty rounded square | `instance2` (chip); `ec2` is the service glyph, `instances` a stack |
| VPC endpoint (only where the endpoint ITSELF is the subject; a diagram that merely reaches services over one draws no glyph — layout.md "Regional services reached over VPC endpoints") | `vpc_privatelink`, `privatelink` via `icon()` — the PrivateLink service glyph without its square | `endpoints` |
| IAM, KMS, IAM Identity Center | `iam`, `kms`, `sso` — no picture: an empty square from either call (W `stencil-empty`, as for the next two rows) | `identity_and_access_management`, `key_management_service`, `single_sign_on` |
| Parts of IAM, WAF, Inspector | `iam_access_analyzer`, `iam_add_on`, `iam_aws_sts`, `iam_aws_sts_alternate`, `iam_data_encryption_key`, `iam_encrypted_data`, `iam_long_term_security_credential`, `iam_mfa_token`, `iam_permissions`, `iam_temporary_security_credential`, `waf_filtering_rule`, `inspector_agent` — an empty square | `icon()` with the name without its prefix: `access_analyzer`, `addon`, `sts`, `sts_alternate`, `data_encryption_key`, `encrypted_data`, `long_term_security_credential`, `mfa_token`, `permissions`, `temporary_security_credential`, `filtering_rule`, `agent` |
| IAM role | `iam_role` — an empty square | `icon("role")` (the official hard-hat glyph, `C.SECURITY`), main label "IAM role", role in the sub-label. IAM is global: the role stands in its ACCOUNT box, outside the Region box (layout.md "Several accounts") |
| Certificate Manager | `certificate_manager` (key in a circle), `certificate_manager_2` (window with a tick) — earlier artwork | `certificate_manager_3` (document with a star seal) |
| CloudWatch | `cloudwatch` — earlier artwork, an open arc in the lens | `cloudwatch_2` (double ring in the lens) |
| QuickSight | `quicksight` — the earlier chart glyph of a renamed product | `quick_suite` |
| SageMaker AI | `sagemaker_2` — that is the unified Amazon SageMaker platform | `sagemaker` |
| People | `users` via `service()` (a dark block), `illustration_users` (draw.io-only) | `icon("users")`, `icon("user")` |
| Any actor or device via `service()` | the fill is `C.DARK`, so a navy block | `icon()` |
| Application Load Balancer | `elastic_load_balancing` via `icon()` — a service glyph as line art, and a filled square per AZ, which reads as two load balancers | always `service("elastic_load_balancing")` labelled `ALB` with its zones, on the spine of the tier its nodes live in — see "Load balancers: one ordinary icon" |
| Availability Zone | `group_availability_zone` — exists in draw.io (pin glyph); the package has no AZ group icon | the zones in the labels (`az=`); `az()`, no group icon, when the request asks for the frames |
| VPC | `group_vpc` — cloud with a lock, earlier artwork | `group_vpc2` (cloud with a shield) |
| ElastiCache engine | `service("elasticache_for_valkey")` — an engine glyph on a square | `service("elasticache")` + italic engine; `icon("elasticache_for_valkey")` only to tell engines apart (W `engine-icon` when the diagram has one engine) |
| Corporate data center as an icon | `corporate_data_center`, `corporate_data_center2` — draw.io-only glyphs | the `group_corporate_data_center` boundary, or `office_building` |

## One service, many instances

Repeat the same service icon and put the role in the italic sub-label: that is
the official convention when the package has no per-capability resource icon,
and it keeps every instance recognisable as the same product.

- **Lambda.** Three functions are three `service("lambda")` squares with *API
  ハンドラー*, *サムネイル生成* ... underneath. `lambda_function` (λ in a circle) is
  for functions drawn inside a Lambda or workflow boundary; the official
  diagrams use it there and the square everywhere else.
- **A service with one icon and many capabilities** — Bedrock AgentCore is
  the current case: the package has one icon, so the same `bedrock_agentcore`
  square is repeated once per capability, drawn like any other service —
  `service(.., "bedrock_agentcore", "AgentCore Runtime", ..)`, one upright
  line "AgentCore <Capability>" (Runtime, Gateway, Memory, Identity ...), no
  tile, no caption, no stage box around the group. The label alone tells the
  squares apart. If a named
  thing runs on a capability and the request names it (an MCP server), it
  takes the italic second line like any service.
  `examples/agentcore_agent.py` is the worked example.
- **Aurora.** `aurora` twice, *ライター* / *リーダー*, each with its own zone.
- **RDS Multi-AZ and read replicas.** Draw the instances as ordinary
  `service("rds")` / `service("aurora")` squares with the role in the italic
  sub-label (*プライマリ* / *スタンバイ* / *リーダー*) — the reader knows the
  product icon, and this is the strictly official form. The M / S / R cylinders
  (`db_instance`, `db_instance_standby`, `db_instance_read_replica`) carry the
  role in the glyph itself, which draw.io keeps from an earlier icon
  generation; reach for them only where the instance ROLES are the subject of
  the diagram, and never for Aurora. The current package has only
  `Res_Amazon-RDS_Multi-AZ` (`rds_multi_az`: two cylinders, no letters).
- **ElastiCache.** `service("elasticache")` with *Valkey プライマリ* / *Valkey
  レプリカ*; an engine resource icon on a square is a form AWS does not ship.

## Amazon ECS and Amazon EKS: icons for the levels

A container workload in a VPC shows its levels. The calls, the sizes and where the
edges attach are in `reference/layout.md` → "ECS and EKS" and "ECS and EKS in
detail"; these are the glyphs:

| Level | Drawn as | Label |
| --- | --- | --- |
| ECS cluster | `frame(.., C.COMPUTE, gricon="ecs")` | `Amazon ECS<div>cluster</div>` |
| EC2 instance (EC2 launch type) | `group(.., C.COMPUTE, gricon="group_ec2_instance_contents", az=..)` | `EC2 instance` |
| ECS service | `frame(.., C.COMPUTE, gricon="ecs_service")` | `Amazon ECS<div>service</div>`; one the request names `ECS service<div><i>web</i></div>` |
| Deployment, one of several | `stage(..)` — no official icon | `Deployment<div><i>api</i></div>` |
| A task with its containers | `frame(.., C.COMPUTE, gricon="ecs_task")` around `icon("container_1")` | `Task`; `app`, `log router` |
| ECS task | `icon("ecs_task")` | `Task<div><i>AWS Fargate</i></div>`, or the application's name in italics |
| EKS cluster | `frame(.., C.COMPUTE, gricon="eks")` | `Amazon EKS<div>cluster</div>` |
| EKS node | `group(.., C.COMPUTE, gricon="group_ec2_instance_contents", az=..)` | `Managed node<div>Amazon EC2</div>`; one by one `Node 1<div>m7i.large</div>` |
| Pod | `icon("container_1")` | `Pod<div><i>Web アプリ</i></div>` |

The package has no Pod, node or namespace icon. The launch type is a word in a
label, never a `fargate` square beside the task.

## Load balancers: one ordinary icon

A load balancer is one `service("elastic_load_balancing")` square, labelled
`ALB` (or `NLB`), with the role in an italic sub-label (*インターネット向け* /
*内部向け*) and its zones, `ALB (2AZ)`. Where it stands, where
its label goes and what happens when the public tier is left out is in
`reference/layout.md` → "Load balancers".

Do not wrap it in a frame with a line-art `application_load_balancer` node
inside: two names for one thing, and "Load balancer node" is jargon the
diagram does not need. `network_load_balancer` and `gateway_load_balancer` are
the same picture for the other types.

## Group icons

`group(gricon=...)` takes these names, and `frame(gricon=...)` takes any
service or resource stencil as well — the group shape draws a non-group
stencil as line art in the stroke colour, which is how the ECS, EKS and Aurora
frames get their corner glyphs. Official counterparts are the
`Architecture-Group-Icons` SVGs; strokes are in `reference/style.md` →
"Exact values".

| Stencil name | Glyph | Boundary | Stroke |
| --- | --- | --- | --- |
| `group_aws_cloud` | cloud | AWS Cloud — the form this skill uses, no logo (`reference/style.md` → "Branding") | `C.LINE`, solid |
| `group_aws_cloud_alt` | "aws" logo | AWS Cloud — the form most official PDFs use | `C.LINE`, solid |
| `group_region` | flag | Region | `C.REGION`, `dashed=1, dash="3 1"` |
| `group_vpc2` | cloud with shield | VPC; `group_vpc` (cloud with lock) is the older glyph | `C.VPC`, solid |
| `group_security_group` | padlock | Public and private subnet. Despite its name this is the glyph of the official subnet group icons, and draw.io's own subnet templates use it | `C.PUBLIC_SUBNET` / `C.PRIVATE_SUBNET`, solid |
| `group_subnet` | cloud with network | Subnet, older glyph; still legible | same |
| none | — | Availability Zone: not framed by default (the zones are in the labels) and no official group icon. `az()` draws the dashed box for a request that asks for it; `group_availability_zone` exists in draw.io only | `C.AZ`, `dash="4 3"` |
| `group_corporate_data_center` | building | Corporate data center | `C.ONPREM`, solid |
| `group_on_premise` | server rack | Server contents — an on-premises server room | `C.ONPREM`, solid |
| `group_auto_scaling_group` | arrows | Auto Scaling group, a `frame()` inside the application tier | `C.ASG`, dashed |
| `ecs`, `ecs_service`, `eks`, `aurora` | line art, not a filled square | the corner glyph of an ECS cluster, an ECS service, an EKS cluster or an Aurora DB cluster frame (`frame()`); no official group icon exists for these, the official PDFs use the service glyph the same way | `C.COMPUTE` / `C.DATABASE`, dashed |
| `elastic_load_balancing` | connected circles | the Application / Network Load Balancer itself, as a `service()` square; `group_elastic_load_balancing` is a draw.io-only filled square, not this | `C.NETWORK` |
| `group_ec2_instance_contents` | chip | EC2 instance contents: a node with its Pods, an instance with its ECS tasks | `#ED7100`, solid |
| `group_spot_fleet` | target | Spot Fleet | `#ED7100`, solid |
| `group_account` | shapes | AWS account | `C.ACCOUNT`, solid |
| `group_iot_greengrass_deployment` | ring | IoT Greengrass deployment | `C.IOT`, solid |

draw.io-only, with no group icon in the package: `group_availability_zone`,
`group_aws_step_functions_workflow`, `group_elastic_beanstalk`,
`group_elastic_load_balancing`, `group_iot_greengrass`. The deck draws those
groups as plain coloured boxes (Step Functions workflow `#E7157B`, security
group `#DD344C`, Elastic Beanstalk container `#ED7100`).

## Probing a name

Look a name up, then look at what it draws; both are `scripts/probe.py`:

```bash
python3 scripts/probe.py --grep gateway                                        # registry names containing the word
python3 scripts/probe.py transit_gateway customer_gateway -o orders-probe.png  # each name three ways; Read the PNG
```

The sheet shows every name as `icon()`, `service()` and `group(gricon=)`, so
the form is chosen by looking, and unknown names come back with the closest
real ones. Probe every name not in the tables above and every name with a
`_2` / `_3` sibling. Name the output after the task: the scratchpad is shared.

## Naming in labels

AWS writes infrastructure objects in lower case ("internet gateway", "NAT
gateway") and products in title case ("Amazon Route 53", "Application Load
Balancer"). Keep the main label to the product or object name, verbatim, and
put the role in an italic sub-label - in the prose language, so Japanese
unless the user asked for an English diagram (SKILL.md → "Language"):

```python
d.service("db1", "aurora", "Amazon Aurora<div><i>ライターインスタンス</i></div>", x, y, C.DATABASE)
d.icon("fn", "cloudfront_functions", "CloudFront Functions<div><i>URL の書き換え</i></div>", x, y, C.NETWORK)
```

## Are these icons current?

draw.io ships the AWS shapes packed in `js/stencils.min.js` (`Sidebar-AWS4.js` names
the current palette, `Sidebar-AWS4b.js` the legacy one). AWS refreshes its icon
package about quarterly and draw.io follows later, so artwork changed in
between renders as the old glyph and a new service has no name at all. When
the diagram matters, compare:

1. Download the current package from <https://aws.amazon.com/architecture/icons/>
   and list the entries for the service:

   ```bash
   curl -sL -o pkg.zip "<Asset package URL from that page>"
   python3 -c "import zipfile;print([n for n in zipfile.ZipFile('pkg.zip').namelist() if 'Aurora' in n and n.endswith('_48.svg')])"
   ```

2. Extract the SVG and render it beside a probe sheet of the draw.io name
   (headless Chrome renders an SVG with `--screenshot`, the way
   `scripts/render.py` renders the diagram), then compare the glyphs.
3. `Arch_*` is a service icon, `Res_*` a resource icon; if only `Res_` exists,
   use `icon()`. If draw.io has no matching glyph, use the closest one and say
   so in the hand-over notes.

`reference/aws4-shapes.json` records the draw.io version it was generated from
(`generated_from`). A stale viewer cache is a separate problem:
`reference/known-issues.md` → "Rendering: viewer cache and stale stencils".

<details>
<summary>Verification log</summary>

- 2026-08-30: compared `Icon-package_07312026` (305 service icons in 24
  categories, 419 resource icons plus 47 General, 13 group icons) with the
  draw.io stencils the registry was generated from (draw.io 29.6.1, stencils
  dated 2026-03-06, 1057 names). Every name in the tables above exists in the
  registry and was rendered on probe sheets next to the official SVG. Current
  artwork: `cloudwatch_2`, `certificate_manager_3`, `sagemaker` (SageMaker AI),
  `sagemaker_2` (Amazon SageMaker, `#8C4FFF`), `quick_suite` (`Arch_Amazon-Quick`,
  `#DD344C`), `group_vpc2`, `group_security_group` (the same padlock in
  `Public-subnet_32` and `Private-subnet_32`). Older artwork still in draw.io:
  `cloudwatch`, `certificate_manager`, `certificate_manager_2`, `quicksight`,
  `group_vpc`, `group_subnet`.
- Not in the package: any `Illustration_*` asset, a corporate data center
  resource icon, the M / S / R cylinders (only `Res_Amazon-RDS_Multi-AZ`), an
  Availability Zone group icon, CodeConnections, EKS pod or node icons. In the
  package but not in draw.io: `Res_AWS-Direct-Connect_Gateway`,
  `Res_AWS-Directory-Service_AWS-Managed-Microsoft-AD`. `Arch_AWS-X-Ray` is
  `#C925D1`, `Arch_AWS-Amplify` `#DD344C`.
- 2027-01-02: the registry's `fillColor` now holds the package's values and its
  categories follow the package (the draw.io sidebar differs for ten of them); the
  same package again, all 305 service icons compared by name. It files API Gateway
  under Networking & Content Delivery only (`#8C4FFF`) and DMS under Databases only
  (`#C925D1`); so do the tables above, the examples and lint from version 3.0.0 on.
  The draw.io sidebar still has API Gateway in pink, as version 2 drew it.
- 2027-01-02: draw.io 33.0.9 against 31.4.1, shape by shape: 13 names more, none gone,
  no drawing changed. Where draw.io files the new service icons agrees with the same
  package (Interconnect `C.NETWORK`, FinOps Agent `C.STORAGE`, Elemental Inference
  `C.AIML`, Sustainability and Console Mobile Application `C.APP_INT`). The Direct
  Connect gateway still has no stencil.
- AgentCore: one stencil (`bedrock_agentcore`), one official service icon
  (`Arch_Amazon-Bedrock-AgentCore`), no resource icons. Of 18 AWS blog and
  Solutions Guidance diagrams looked at on 2026-12-10 (published Jun–Dec 2026),
  14 draw each capability as a plain icon with its name, 3 box each capability
  with a caption, 1 boxes only the Runtime.
</details>
