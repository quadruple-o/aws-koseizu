"""What already exists, as an inventory a diagram can be drawn from.

    python inventory.py network.tfstate app.tfstate     # one or several Terraform state files
    python inventory.py infra/                          # a directory: every *.tfstate and *.tf under it
    python inventory.py state.json                      # `terraform show -json` output works too

A state file is large, repeats itself and holds secrets (database passwords,
keys), so it is not something to read whole. This prints the part a diagram
needs and nothing else:

  Network     VPCs, the subnet groups (public / private / isolated, by their
              routes), their zones, gateways, VPC endpoints
  Resources   what could become an icon, with where it is placed
  Edges       who talks to whom, each with the evidence it was read from
  Permitted   what a role shared by several resources allows: not edges
  Calls       services a role may call that have no resource in these states
  Entry       what the internet can reach
  Unwired     resources no evidence connects

A state records configuration, not traffic. An edge is listed only when the
configuration says so, graded by how it says it:

  wired       AWS itself connects the two: a listener and its target group, an
              event source mapping, a bucket notification, a subscription, an
              EventBridge target, an API integration, a CloudFront origin, a
              Route 53 alias, replication
  allowed     a security group rule lets one reach the other on a port, or an
              IAM policy of the caller's role names the other's ARN
  referenced  the caller's configuration names it: an environment variable
              with its endpoint, name or URL, the container image, the log group

Terraform's own `dependencies` are creation order, not communication, and are
never turned into an edge. Several states are read as one system: an ID, ARN or
endpoint found in one state resolves to the resource in another.

Only whitelisted attributes are printed (names, engines, sizes, zones, CIDRs);
environment variables by name, never by value; 12-digit account IDs are
masked. For *.tf sources (no state) the output is the resource list with the
references each block makes; read the blocks it points at for the rest.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

SHOW = ("engine", "engine_version", "instance_class", "node_type", "instance_type", "launch_type", "desired_count",
        "load_balancer_type", "internal", "runtime", "multi_az", "billing_mode", "type", "availability_zone",
        "service_name", "vpc_endpoint_type", "cidr_block", "protocol_type", "family", "writer")
NAME_KEYS = ("name", "bucket", "function_name", "identifier", "cluster_identifier", "family", "domain_name",
             "replication_group_id", "cluster_id", "domain")
STRONG_KEYS = ("id", "arn", "dns_name", "endpoint", "reader_endpoint", "repository_url", "url", "invoke_arn",
               "execution_arn", "qualified_arn", "domain_name", "bucket_regional_domain_name", "bucket_domain_name",
               "address", "primary_endpoint_address", "configuration_endpoint_address", "reader_endpoint_address",
               "api_endpoint", "function_url", "stream_arn", "website_endpoint", "hosted_zone_id")
SG_KEYS = ("security_groups", "vpc_security_group_ids", "security_group_ids", "cluster_security_group_id")
SUBNET_KEYS = ("subnet_ids", "subnets", "subnet_id", "vpc_zone_identifier", "subnet_mapping")
SUBNET_GROUP_KEYS = ("db_subnet_group_name", "subnet_group_name", "cluster_subnet_group_name")
SUBNET_GROUP_TYPES = ("aws_db_subnet_group", "aws_elasticache_subnet_group", "aws_redshift_subnet_group",
                      "aws_docdb_subnet_group", "aws_neptune_subnet_group", "aws_memorydb_subnet_group",
                      "aws_dax_subnet_group")
ROLE_KEYS = ("role", "role_arn", "task_role_arn", "execution_role_arn", "iam_role_arn", "service_role", "iam_role",
             "iam_roles")
# Never an icon: structure, permissions and the glue between two things that are.
PLUMBING = ("aws_iam_", "aws_security_group", "aws_vpc_security_group_", "aws_route", "aws_main_route", "aws_eip",
            "aws_lb_listener", "aws_alb_listener", "aws_lb_target_group", "aws_alb_target_group", "aws_network_acl",
            "aws_subnet", "aws_vpc", "aws_default_", "aws_db_subnet_group", "aws_elasticache_subnet_group",
            "aws_lambda_permission", "aws_lambda_event_source_mapping", "aws_s3_bucket_", "aws_sns_topic_subscription",
            "aws_sns_topic_policy", "aws_sqs_queue_policy", "aws_cloudwatch_event_target", "aws_api_gateway_",
            "aws_apigatewayv2_", "aws_wafv2_web_acl_association", "aws_ecs_task_definition", "aws_launch_template",
            "aws_autoscaling_attachment", "aws_acm_certificate_validation", "aws_kms_", "aws_appautoscaling_",
            "aws_cloudwatch_log_subscription_filter", "aws_db_proxy_target", "aws_db_proxy_default_target_group",
            "aws_db_parameter_group", "aws_rds_cluster_parameter_group", "aws_ecs_cluster_capacity_providers",
            "aws_ecr_lifecycle_policy", "aws_ecr_repository_policy", "aws_secretsmanager_secret_version",
            "aws_ssm_parameter", "aws_key_pair", "aws_internet_gateway_attachment", "aws_flow_log",
            "aws_ec2_transit_gateway_route", "aws_vpn_connection_route", "aws_service_discovery_",
            "aws_eks_pod_identity_association", "aws_eks_addon", "aws_eks_access_",
            "aws_guardduty_", "aws_securityhub_", "aws_config_", "aws_inspector2_", "aws_inspector_", "aws_macie2_",
            "aws_detective_", "aws_cloudtrail_")
# Audit and security services that watch the whole account: each is ONE icon in the box "Audit and security", with
# no edge to the workload. The resource that switches the service on stands for it; its settings are plumbing.
AUDIT = {"aws_guardduty_detector": "Amazon GuardDuty", "aws_securityhub_account": "AWS Security Hub",
         "aws_inspector2_enabler": "Amazon Inspector", "aws_macie2_account": "Amazon Macie",
         "aws_detective_graph": "Amazon Detective", "aws_config_configuration_recorder": "AWS Config",
         "aws_cloudtrail": "AWS CloudTrail"}                         # the box's order, left to right; a log bucket comes last
AUDIT_BOX = 'in the box "Audit and security", outside the VPC: no edge to the workload'
ICON_AFTER_ALL = ("aws_api_gateway_rest_api", "aws_apigatewayv2_api", "aws_vpc_endpoint", "aws_vpc_peering_connection",
                  "aws_route53_record", "aws_route53_zone", "aws_route53_health_check") + tuple(AUDIT)
NETWORK = ("aws_internet_gateway", "aws_nat_gateway", "aws_vpc_endpoint", "aws_ec2_transit_gateway", "aws_vpn_",
           "aws_customer_gateway", "aws_vpc_peering_connection", "aws_dx_", "aws_egress_only_internet_gateway")
PASS_THROUGH = ("aws_lb_listener", "aws_alb_listener", "aws_lb_listener_rule", "aws_alb_listener_rule",
                "aws_lb_target_group", "aws_alb_target_group")
# A child that only exists to configure its parent: evidence found on it belongs to the parent.
FOLD = {"aws_ecs_task_definition": ("task_definition",), "aws_iam_instance_profile": ("iam_instance_profile",),
        "aws_launch_template": ("launch_template",)}
SECONDARY_SERVICES = {"guardduty", "securityhub", "cloudtrail", "config", "inspector", "inspector2", "macie2", "detective",
                      "logs", "ecr", "xray", "cloudwatch", "kms", "ssm", "ssmmessages", "ec2messages", "sts", "ec2",
                      "iam", "elasticloadbalancing", "autoscaling", "application-autoscaling", "tag", "servicediscovery"}
# The last part of a VPC endpoint's service name -> the resources reached through it.
ENDPOINT_TYPES = {"s3": "aws_s3_bucket", "dynamodb": "aws_dynamodb_table", "ecr": "aws_ecr_repository",
                  "secretsmanager": "aws_secretsmanager_secret", "sqs": "aws_sqs_queue", "sns": "aws_sns_topic",
                  "kinesis-streams": "aws_kinesis_stream", "states": "aws_sfn_state_machine", "ssm": "aws_ssm_parameter"}
SELF = "<self>"
# More resources than this that could each be an icon, and the report groups them: a diagram holds about twenty.
LARGE_AT = 30
# Watching, not architecture: at most one icon for the lot in an overview, and no edge.
MONITORING = ("aws_cloudwatch_metric_alarm", "aws_cloudwatch_composite_alarm", "aws_cloudwatch_log_group",
              "aws_cloudwatch_dashboard", "aws_cloudwatch_log_metric_filter")
# What a bare name in an environment variable is, by the variable's own name.
ENV_HINTS = {"TABLE": "aws_dynamodb_table", "BUCKET": "aws_s3_bucket", "QUEUE": "aws_sqs_queue", "TOPIC": "aws_sns_topic",
             "STREAM": "aws_kinesis_stream", "FUNCTION": "aws_lambda_function", "SECRET": "aws_secretsmanager_secret"}
# An attribute that holds a bare name says which kind of resource it names.
NAMES_A = {"rule": "aws_cloudwatch_event_rule", "bucket": "aws_s3_bucket", "function_name": "aws_lambda_function",
           "db_proxy_name": "aws_db_proxy", "table_name": "aws_dynamodb_table", "log_group_name": "aws_cloudwatch_log_group",
           "autoscaling_group_name": "aws_autoscaling_group", "db_cluster_identifier": "aws_rds_cluster",
           "db_instance_identifier": "aws_db_instance", "cluster_identifier": "aws_rds_cluster",
           "replicate_source_db": "aws_db_instance", "s3_bucket_name": "aws_s3_bucket", "rest_api_id": "aws_api_gateway_rest_api", "api_id": "",
           "cluster_name": "aws_eks_cluster"}
# (type, from, to, what it is, directed). Paths are attribute names, dotted to go into a block.
WIRING = [
    ("aws_lambda_event_source_mapping", ["event_source_arn"], ["function_name", "function_arn"], "event source mapping", True),
    ("aws_lambda_permission", ["source_arn"], ["function_name"], "invoke permission", True),
    ("aws_s3_bucket_notification", ["bucket"], ["lambda_function.lambda_function_arn", "queue.queue_arn", "topic.topic_arn"], "S3 event notification", True),
    ("aws_sns_topic_subscription", ["topic_arn"], ["endpoint"], "SNS subscription", True),
    ("aws_cloudwatch_event_target", ["rule"], ["arn"], "EventBridge target", True),
    ("aws_scheduler_schedule", [SELF], ["target.arn"], "schedule target", True),
    ("aws_api_gateway_integration", ["rest_api_id"], ["uri"], "API integration", True),
    ("aws_apigatewayv2_integration", ["api_id"], ["integration_uri"], "API integration", True),
    ("aws_api_gateway_authorizer", ["rest_api_id"], ["provider_arns", "authorizer_uri"], "authorizer", False),
    ("aws_apigatewayv2_authorizer", ["api_id"], ["authorizer_uri", "jwt_configuration.issuer"], "authorizer", False),
    ("aws_cloudfront_distribution", [SELF], ["origin.domain_name"], "CloudFront origin", True),
    ("aws_cloudfront_distribution", ["web_acl_id"], [SELF], "WAF web ACL", False),
    ("aws_wafv2_web_acl_association", ["web_acl_arn"], ["resource_arn"], "WAF association", False),
    ("aws_route53_record", [SELF], ["alias.name"], "alias record", True),
    ("aws_lb_listener", ["certificate_arn"], ["load_balancer_arn"], "TLS certificate", False),
    ("aws_cloudfront_distribution", ["viewer_certificate.acm_certificate_arn"], [SELF], "TLS certificate", False),
    ("aws_rds_cluster_instance", ["cluster_identifier"], [SELF], "cluster member", False),
    ("aws_eks_node_group", ["cluster_name"], [SELF], "node group of the cluster", False),
    ("aws_eks_fargate_profile", ["cluster_name"], [SELF], "Fargate profile of the cluster", False),
    ("aws_lb_listener", ["load_balancer_arn"], [SELF], "listener", True),
    ("aws_lb_listener", [SELF], ["default_action"], "listener", True),
    ("aws_lb_listener_rule", ["listener_arn"], [SELF], "listener rule", True),
    ("aws_lb_listener_rule", [SELF], ["action"], "listener rule", True),
    ("aws_lb_target_group_attachment", ["target_group_arn"], ["target_id"], "target group", True),
    ("aws_autoscaling_attachment", ["lb_target_group_arn"], ["autoscaling_group_name"], "target group", True),
    ("aws_ecs_service", ["load_balancer.target_group_arn"], [SELF], "target group", True),
    ("aws_autoscaling_group", ["target_group_arns"], [SELF], "target group", True),
    ("aws_rds_cluster", ["replication_source_identifier"], [SELF], "replication", True),
    ("aws_rds_cluster", ["global_cluster_identifier"], [SELF], "global database member", False),
    ("aws_db_instance", ["replicate_source_db"], [SELF], "replication", True),
    ("aws_s3_bucket_replication_configuration", ["bucket"], ["rule.destination.bucket"], "S3 replication", True),
    ("aws_kinesis_firehose_delivery_stream", ["kinesis_source_configuration.kinesis_stream_arn"], [SELF], "delivery stream source", True),
    ("aws_kinesis_firehose_delivery_stream", [SELF], ["extended_s3_configuration.bucket_arn", "s3_configuration.bucket_arn", "opensearch_configuration.domain_arn", "redshift_configuration.cluster_jdbcurl"], "delivery stream destination", True),
    ("aws_cloudwatch_log_subscription_filter", ["log_group_name"], ["destination_arn"], "log subscription", True),
    ("aws_sfn_state_machine", [SELF], ["definition"], "state machine task", True),
    ("aws_db_proxy_target", ["db_proxy_name"], ["db_cluster_identifier", "db_instance_identifier"], "RDS Proxy target", True),
    ("aws_appsync_datasource", ["api_id"], ["lambda_config.function_arn", "dynamodb_config.table_name"], "AppSync data source", True),
    ("aws_ec2_transit_gateway_vpc_attachment", ["vpc_id"], ["transit_gateway_id"], "Transit Gateway attachment", False),
    ("aws_vpn_connection", ["customer_gateway_id"], ["transit_gateway_id", "vpn_gateway_id"], "Site-to-Site VPN", False),
    ("aws_vpc_peering_connection", ["vpc_id"], ["peer_vpc_id"], "VPC peering", False),
    ("aws_cloudtrail", [SELF], ["s3_bucket_name"], "trail log delivery", True),
    ("aws_dx_gateway_association", ["dx_gateway_id"], ["associated_gateway_id"], "Direct Connect gateway association", False),
]
ALIASES = {"aws_alb": "aws_lb", "aws_alb_listener": "aws_lb_listener", "aws_alb_listener_rule": "aws_lb_listener_rule",
           "aws_alb_target_group": "aws_lb_target_group", "aws_alb_target_group_attachment": "aws_lb_target_group_attachment"}
AWS_ID = re.compile(r"^[a-z][a-z0-9]{1,15}-[0-9a-f]{8,}$")
ACCOUNT = re.compile(r"(?<![0-9A-Za-z])\d{12}(?![0-9A-Za-z])")


class Node:
    def __init__(self, state: str, addr: str, type_: str, name: str):
        self.state, self.addr, self.type, self.name = state, addr, ALIASES.get(type_, type_), name
        self.insts: list[dict] = []
        self.keys: list = []
        self.deps: set[str] = set()

    def strs(self, *paths: str) -> list[str]:
        return [s for a in self.insts for p in paths for s in strings_at(a, p)]

    def first(self, key: str):
        return next((a[key] for a in self.insts if a.get(key) not in (None, "", [], {})), None)

    def label(self) -> str:
        tags = self.first("tags") if isinstance(self.first("tags"), dict) else {}
        for v in [tags.get("Name")] + [self.first(k) for k in NAME_KEYS]:
            if isinstance(v, str) and v:
                return v
        return ""


def strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)


def strings_at(v, path: str):
    """Every string under attribute `path` (dotted; a list of blocks is walked through)."""
    if path == SELF:
        return
    head, _, rest = path.partition(".")
    if isinstance(v, list):
        for x in v:
            yield from strings_at(x, path)
    elif isinstance(v, dict) and head in v:
        if rest:
            yield from strings_at(v[head], rest)
        else:
            yield from strings(v[head])


def strings_under(v, keys: tuple[str, ...]):
    """Every string under any attribute named in `keys`, at any depth."""
    if isinstance(v, dict):
        for k, x in v.items():
            if k in keys:
                yield from strings(x)
            else:
                yield from strings_under(x, keys)
    elif isinstance(v, list):
        for x in v:
            yield from strings_under(x, keys)


# ---------------------------------------------------------------- reading

def read_state(path: Path, label: str) -> tuple[list[Node], list[str]]:
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    nodes: dict[str, Node] = {}
    notes: list[str] = []

    def node(addr: str, type_: str, name: str) -> Node:
        if addr not in nodes:
            nodes[addr] = Node(label, addr, type_, name)
        return nodes[addr]

    if isinstance(doc.get("resources"), list):                      # a state file, version 4
        for r in doc["resources"]:
            addr = "%s%s.%s" % (r["module"] + "." if r.get("module") else "", r["type"], r["name"])
            if r.get("mode") != "managed":
                if r["type"] == "terraform_remote_state":
                    notes.append("reads another state: data.terraform_remote_state.%s (pass that state too if it is not here)" % r["name"])
                continue
            n = node(addr, r["type"], r["name"])
            for i in r.get("instances", []):
                n.insts.append(i.get("attributes") or {})
                n.keys.append(i.get("index_key"))
                n.deps.update(i.get("dependencies") or [])
    elif "values" in doc or "planned_values" in doc:                # terraform show -json (state or plan)
        def walk(mod: dict) -> None:
            for r in mod.get("resources", []):
                if r.get("mode") != "managed":
                    continue
                addr = re.sub(r"\[[^\]]*\]$", "", r["address"])
                n = node(addr, r["type"], r["name"])
                n.insts.append(r.get("values") or {})
                n.keys.append(r.get("index"))
                n.deps.update(r.get("depends_on") or [])
            for child in mod.get("child_modules", []):
                walk(child)
        walk((doc.get("values") or doc.get("planned_values") or {}).get("root_module", {}))
    elif "modules" in doc:
        raise ValueError("a state in the format of Terraform 0.11 or older; run `terraform show -json` and pass its output")
    else:
        raise ValueError("neither a Terraform state nor `terraform show -json` output")
    return list(nodes.values()), notes


TF_BLOCK = re.compile(r'^[ \t]*(resource|module|data)\s+"([^"]+)"(?:\s+"([^"]+)")?\s*\{', re.M)
TF_REF = re.compile(r"\b((?:data\.)?(?:aws|awscc)_[a-z0-9_]+\.[A-Za-z0-9_-]+|module\.[A-Za-z0-9_-]+)\b")


def read_tf(path: Path, root: Path) -> list[str]:
    """One line per resource / module block of a .tf file, with the resources it refers to."""
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    out = []
    for m in TF_BLOCK.finditer(text):
        depth, i = 0, m.end() - 1
        while i < len(text):                                         # to the matching brace; good enough for HCL
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            if depth == 0:
                break
            i += 1
        body = text[m.end():i]
        kind, a, b = m.groups()
        line = text.count("\n", 0, m.start()) + 1
        where = "%s:%d" % (path.relative_to(root).as_posix(), line)
        if kind == "module":
            src = re.search(r'^\s*source\s*=\s*"([^"]+)"', body, re.M)
            head = "module.%s  (source %s)" % (a, src.group(1) if src else "?")
        elif kind == "data":
            if a != "terraform_remote_state":
                continue
            head = "data.terraform_remote_state.%s  (another state: ask for it, or for its code)" % b
        else:
            head = "%s.%s" % (a, b)
        many = re.search(r"^\s*(count|for_each)\s*=\s*(.+)$", body, re.M)
        me = head.split()[0]
        refs = sorted({r for r in TF_REF.findall(body) if r != me and not r.startswith("data.")})
        out.append("%-58s %s%s%s" % (head, where, "  %s = %s" % (many.group(1), many.group(2).strip()[:50]) if many else "",
                                     "\n      refers to: " + ", ".join(refs) if refs else ""))
    return out


# ---------------------------------------------------------------- the model

class Inventory:
    def __init__(self, nodes: list[Node]):
        self.nodes = nodes
        self.strong: dict[str, Node] = {}
        self.names: dict[str, list[Node]] = defaultdict(list)
        # What is drawn claims an ID first: an EventBridge target's `arn` is the ARN of what it targets.
        for n in sorted(nodes, key=lambda n: n.type == "aws_cloudwatch_event_target" or is_plumbing(n)):
            for a in n.insts:
                for k in STRONG_KEYS:
                    v = a.get(k)
                    if not isinstance(v, str) or len(v) < 4:
                        continue
                    if v.startswith("arn:") or AWS_ID.match(v) or ("." in v and len(v) >= 12) or v.startswith("http"):
                        self.strong.setdefault(self.norm(v), n)
                    elif k == "id":
                        self.names[v].append(n)
                for k in NAME_KEYS:
                    v = a.get(k)
                    if isinstance(v, str) and v and n not in self.names[v]:
                        self.names[v].append(n)
        self.edges: dict[tuple[int, int, bool], list[tuple[str, str]]] = defaultdict(list)
        self.calls: dict[tuple[int, str], set[str]] = defaultdict(set)
        self.entry: dict[int, set[str]] = defaultdict(set)
        self.by_id = {id(n): n for n in nodes}
        self.owner: dict[int, list[Node]] = {}
        for n in nodes:
            keys = FOLD.get(n.type)
            if keys:
                parents = [p for p in nodes if p is not n and n in self.resolve_all(strings_under_all(p, keys))]
                if parents:
                    self.owner[id(n)] = parents

    @staticmethod
    def norm(v: str) -> str:
        v = v.strip()
        if v.startswith("arn:"):
            return v
        v = re.sub(r"^https?://", "", v.lower()).rstrip(".")
        return v[len("dualstack."):] if v.startswith("dualstack.") else v

    def resolve(self, s: str, types: tuple[str, ...] = (), exact: str = "") -> list[Node]:
        """The resources a string names: an exact ID / ARN / endpoint, a unique name, or an ARN or host inside it."""
        found: list[Node] = []

        def add(n: Node | None) -> None:
            if n is not None and n not in found and (not types or n.type.startswith(types)):
                found.append(n)

        if not isinstance(s, str) or not s:
            return found
        add(self.strong.get(self.norm(s)))
        named = [n for n in self.names.get(s, []) if (not types or n.type.startswith(types)) and (not exact or n.type == exact)]
        if len(named) > 1 and not exact:                             # a bucket and its notification share a name
            named = [n for n in named if not is_plumbing(n)] or named
        if not found and len(named) == 1 and len(s) >= 3:
            add(named[0])
        if found:
            return found
        for piece in re.split(r"(?=arn:aws)", s):                    # an ARN, or one with a suffix: trim from the right
            if not piece.startswith("arn:"):
                continue
            arn = re.split(r"[\s\"',}\]]", piece)[0].rstrip("*")
            for _ in range(8):
                arn = arn.rstrip("/:*")
                if arn in self.strong:
                    add(self.strong[arn])
                    break
                cut = max(arn.rfind("/"), arn.rfind(":"))
                if cut <= 8:
                    break
                arn = arn[:cut]
        for host in re.findall(r"[A-Za-z0-9][A-Za-z0-9.-]+\.[A-Za-z]{2,}", s):
            add(self.strong.get(self.norm(host)))
        for token in re.findall(r"\b[a-z][a-z0-9]{1,15}-[0-9a-f]{8,}\b", s):
            add(self.strong.get(token))
        return found

    def resolve_all(self, strs, types: tuple[str, ...] = (), exact: str = "") -> list[Node]:
        out: list[Node] = []
        for s in strs:
            for n in self.resolve(s, types, exact):
                if n not in out:
                    out.append(n)
        return out

    def top(self, n: Node) -> list[Node]:
        """The resource evidence on `n` belongs to: the ECS service of a task definition, and so on."""
        seen, out, todo = set(), [], [n]
        while todo:
            x = todo.pop()
            if id(x) in seen:
                continue
            seen.add(id(x))
            parents = self.owner.get(id(x))
            if parents:
                todo += parents
            else:
                out.append(x)
        return out

    def edge(self, a: Node, b: Node, grade: str, why: str, directed: bool = True) -> None:
        for x in self.top(a):
            for y in self.top(b):
                if x is y:
                    continue
                key = (id(x), id(y), directed)
                if not directed and (id(y), id(x), False) in self.edges:
                    key = (id(y), id(x), False)
                if (grade, why) not in self.edges[key]:
                    self.edges[key].append((grade, why))

    def named(self, n: Node, paths: list[str]) -> list[Node]:
        out: list[Node] = []
        for p in paths:
            for hit in self.resolve_all(n.strs(p), exact=NAMES_A.get(p.split(".")[-1], "")):
                if hit not in out and hit is not n:
                    out.append(hit)
        return out

    # -- evidence

    def wiring(self) -> None:
        for n in self.nodes:
            for type_, src, dst, what, directed in WIRING:
                if n.type != type_:
                    continue
                froms = [n] if src == [SELF] else self.named(n, src)
                tos = [n] if dst == [SELF] else self.named(n, dst)
                for a in froms:
                    for b in tos:
                        if a is not b:
                            self.edge(a, b, "wired", what, directed)
            if n.type == "aws_lambda_permission" and not self.resolve_all(n.strs("source_arn")):
                for fn in self.resolve_all(n.strs("function_name")):
                    for p in n.strs("principal"):
                        self.entry[id(fn)].add("may be invoked by %s" % p)

    def collapse(self) -> None:
        """A listener or a target group is not an icon: A -> it -> B becomes A -> B."""
        for p in [n for n in self.nodes if n.type in PASS_THROUGH]:
            ins = [(k, v) for k, v in self.edges.items() if k[1] == id(p)]
            outs = [(k, v) for k, v in self.edges.items() if k[0] == id(p)]
            for (a, _, _), why_in in ins:
                for (_, b, _), why_out in outs:
                    if a != b:
                        for g, w in why_in + why_out:
                            if (g, w) not in self.edges[(a, b, True)]:
                                self.edges[(a, b, True)].append((g, w))
            for k, _ in ins + outs:
                self.edges.pop(k, None)

    def security_groups(self) -> None:
        rules: list[tuple[str, str, str]] = []                       # (destination sg, source, port)

        def port(proto, lo, hi) -> str:
            proto = str(proto).lower()
            if proto in ("-1", "all"):
                return "all traffic"
            if lo in (None, "") or (str(lo) == "0" and str(hi) in ("0", "65535")):
                return "%s/all" % proto
            return "%s/%s" % (proto, lo if str(lo) == str(hi) else "%s-%s" % (lo, hi))

        for n in self.nodes:
            for a in n.insts:
                if n.type == "aws_security_group":
                    for r in a.get("ingress") or []:
                        p = port(r.get("protocol"), r.get("from_port"), r.get("to_port"))
                        for src in (r.get("security_groups") or []) + (r.get("cidr_blocks") or []) + (r.get("ipv6_cidr_blocks") or []) + (r.get("prefix_list_ids") or []):
                            rules.append((a.get("id"), src, p))
                elif n.type == "aws_security_group_rule" and a.get("type") == "ingress":
                    p = port(a.get("protocol"), a.get("from_port"), a.get("to_port"))
                    for src in [a.get("source_security_group_id")] + (a.get("cidr_blocks") or []) + (a.get("ipv6_cidr_blocks") or []) + (a.get("prefix_list_ids") or []):
                        if src:
                            rules.append((a.get("security_group_id"), src, p))
                elif n.type == "aws_vpc_security_group_ingress_rule":
                    p = port(a.get("ip_protocol"), a.get("from_port"), a.get("to_port"))
                    for src in (a.get("referenced_security_group_id"), a.get("cidr_ipv4"), a.get("cidr_ipv6"), a.get("prefix_list_id")):
                        if src:
                            rules.append((a.get("security_group_id"), src, p))
        holders: dict[str, list[Node]] = defaultdict(list)
        for n in self.nodes:
            if n.type.startswith(("aws_security_group", "aws_vpc_security_group_", "aws_vpc_endpoint")):
                continue
            for sg in {s for a in n.insts for s in strings_under(a, SG_KEYS)}:
                holders[sg.split("/")[-1]].append(n)
        for dst, src, p in rules:
            for b in holders.get(dst, []):
                if src.startswith("sg-") or src.split("/")[-1].startswith("sg-"):
                    for a in holders.get(src.split("/")[-1], []):
                        self.edge(a, b, "allowed", "security group %s" % p)
                elif src in ("0.0.0.0/0", "::/0"):
                    for t in self.top(b):
                        self.entry[id(t)].add("open to the internet on %s" % p)
                else:
                    for t in self.top(b):
                        self.entry[id(t)].add("reachable from %s on %s" % (src, p))

    def iam(self) -> None:
        roles = [n for n in self.nodes if n.type == "aws_iam_role"]
        docs: dict[int, list] = defaultdict(list)
        managed: dict[int, set[str]] = defaultdict(set)

        def attach(role: Node, policy_arn: str) -> None:
            pol = self.resolve_all([policy_arn], ("aws_iam_policy",))
            for p in pol:
                docs[id(role)] += p.strs("policy")
            if not pol and isinstance(policy_arn, str):
                managed[id(role)].add(policy_arn.split("/")[-1])

        for r in roles:
            for a in r.insts:
                docs[id(r)] += [ip.get("policy") for ip in a.get("inline_policy") or [] if isinstance(ip, dict)]
                for arn in a.get("managed_policy_arns") or []:
                    attach(r, arn)
        for n in self.nodes:
            if n.type == "aws_iam_role_policy":
                for r in self.resolve_all(n.strs("role"), ("aws_iam_role",)):
                    docs[id(r)] += n.strs("policy")
            elif n.type == "aws_iam_role_policy_attachment":
                for r in self.resolve_all(n.strs("role"), ("aws_iam_role",)):
                    for arn in n.strs("policy_arn"):
                        attach(r, arn)
            elif n.type == "aws_iam_policy_attachment":
                for r in self.resolve_all(n.strs("roles"), ("aws_iam_role",)):
                    for arn in n.strs("policy_arn"):
                        attach(r, arn)
        used_by: dict[int, list[tuple[Node, str]]] = defaultdict(list)
        for n in self.nodes:
            if n.type.startswith(("aws_iam_role", "aws_iam_policy")):
                continue
            for a in n.insts:
                for k in ROLE_KEYS:
                    for r in self.resolve_all(strings_under(a, (k,)), ("aws_iam_role",)):
                        pair = (n, " (execution role)" if k == "execution_role_arn" else "")
                        if pair not in used_by[id(r)]:
                            used_by[id(r)].append(pair)
        # A role that Pods assume is held by no resource of the state: IAM roles for service accounts trust the
        # cluster's OIDC provider, and a Pod Identity association names the cluster. Both are the cluster's Pods.
        clusters = [n for n in self.nodes if n.type == "aws_eks_cluster"]
        for n in self.nodes:
            if n.type == "aws_eks_pod_identity_association":
                for r in self.resolve_all(n.strs("role_arn"), ("aws_iam_role",)):
                    owners = self.resolve_all(n.strs("cluster_name"), exact="aws_eks_cluster")
                    used_by[id(r)] = [(c, " (Pod Identity role %s)" % r.label()) for c in owners]
        for r in roles:
            trust = " ".join(r.strs("assume_role_policy"))
            if used_by.get(id(r)) or "oidc" not in trust:
                continue
            mine = [c for c in clusters if any(i.replace("https://", "") in trust for i in c.strs("identity") if "oidc" in i)]
            for c in mine or (clusters if len(clusters) == 1 else []):
                used_by[id(r)].append((c, " (IRSA role %s)" % r.label()))
        for r in roles:
            users = used_by.get(id(r))
            if not users:
                continue
            shared = " (one role shared by %d resources)" % len(users) if len(users) > 1 else ""
            for name in sorted(managed[id(r)]):
                for u, how in users:
                    for t in self.top(u):
                        self.calls[(id(t), "managed policy")].add(name + how)
            for raw in docs[id(r)]:
                try:
                    doc = json.loads(raw) if isinstance(raw, str) else raw
                except ValueError:
                    continue
                stmts = (doc or {}).get("Statement") or []
                for st in [stmts] if isinstance(stmts, dict) else stmts:
                    if not isinstance(st, dict) or st.get("Effect") != "Allow" or "Action" not in st:
                        continue
                    actions = [st["Action"]] if isinstance(st["Action"], str) else list(st["Action"])
                    res = st.get("Resource", "*")
                    for target in [res] if isinstance(res, str) else list(res):
                        hits = self.resolve_all([target]) if target != "*" else []
                        service = target.split(":")[2] if target.startswith("arn:") and target.count(":") >= 5 else ""
                        acts = [a for a in actions if not service or a == "*" or a.split(":")[0] in (service, "*")] or actions
                        short = ", ".join(sorted(acts)[:4]) + (" (+%d)" % (len(acts) - 4) if len(acts) > 4 else "")
                        for u, how in users:
                            for h in hits:
                                self.edge(u, h, "allowed", "IAM %s%s%s" % (short, how, shared))
                            if not hits:
                                for a in acts:
                                    svc = a.split(":")[0]
                                    if svc != "*" and svc not in SECONDARY_SERVICES:
                                        for t in self.top(u):
                                            self.calls[(id(t), svc)].add(a.split(":")[-1] + how + shared)

    def references(self) -> None:
        for n in self.nodes:
            for a in n.insts:
                pairs: list[tuple[str, str]] = []
                for env in a.get("environment") or []:
                    if isinstance(env, dict) and isinstance(env.get("variables"), dict):
                        pairs += [("environment variable %s" % k, v) for k, v in env["variables"].items()]
                if isinstance(a.get("container_definitions"), str):
                    try:
                        containers = json.loads(a["container_definitions"])
                    except ValueError:
                        containers = []
                    for c in containers if isinstance(containers, list) else []:
                        pairs += [("environment variable %s" % e.get("name"), e.get("value")) for e in c.get("environment") or []]
                        pairs += [("secret %s" % e.get("name"), e.get("valueFrom")) for e in c.get("secrets") or []]
                        pairs.append(("container image", (c.get("image") or "").split(":")[0].split("@")[0]))
                        pairs += [("log configuration", v) for v in ((c.get("logConfiguration") or {}).get("options") or {}).values()]
                for why, value in pairs:
                    kind = next((t for word, t in ENV_HINTS.items() if word in why.upper()), "")
                    for hit in self.resolve(value, exact=kind) or self.resolve(value) if isinstance(value, str) else []:
                        self.edge(n, hit, "referenced", why)

    # -- network

    def subnets(self) -> dict[str, tuple[Node, dict, str]]:
        """subnet id -> (its resource, its attributes, public / private / isolated)."""
        routes: dict[str, set[str]] = defaultdict(set)
        assoc: dict[str, str] = {}
        for n in self.nodes:
            for a in n.insts:
                if n.type == "aws_route_table":
                    routes[a.get("id")].update(())
                    for r in a.get("route") or []:
                        routes[a.get("id")].update(str(v) for k, v in r.items() if k.endswith("_id") and v)
                elif n.type == "aws_route":
                    routes[a.get("route_table_id")].update(str(v) for k, v in a.items() if k.endswith("_id") and v and k != "route_table_id")
                elif n.type == "aws_route_table_association" and a.get("subnet_id"):
                    assoc[a["subnet_id"]] = a.get("route_table_id")
        out = {}
        for n in self.nodes:
            if n.type != "aws_subnet":
                continue
            for a in n.insts:
                via = routes.get(assoc.get(a.get("id"), ""), None)
                if via is None:
                    kind = "public (assigns public IPs; no route table association in these states)" if a.get("map_public_ip_on_launch") \
                        else "private (no route table association in these states)"
                elif any(v.startswith("igw-") for v in via):
                    kind = "public (route to the internet gateway)"
                elif any(v.startswith("nat-") for v in via):
                    kind = "private (egress through a NAT gateway)"
                elif any(v.startswith("tgw-") for v in via):
                    kind = "private (routes to a Transit Gateway)"
                else:
                    kind = "isolated (no route out)"
                out[a.get("id")] = (n, a, kind)
        return out

    def placement(self, n: Node, subnets: dict) -> list[str]:
        ids = {s for a in n.insts for s in strings_under(a, SUBNET_KEYS)}
        # A subnet group is named, and a database and a cache commonly give theirs the same name: the kind of
        # resource that names it says which kind of group is meant.
        family = n.type.split("_")[1] if n.type.count("_") else ""
        kinds = {"rds": "db", "db": "db"}.get(family, family)
        order = sorted(SUBNET_GROUP_TYPES, key=lambda t: t != "aws_%s_subnet_group" % kinds)
        for name in {s for a in n.insts for s in strings_under(a, SUBNET_GROUP_KEYS)}:
            for t in order:
                groups = self.resolve(name, (t,), exact=t)
                if groups:
                    ids |= {s for g in groups for a in g.insts for s in strings_under(a, SUBNET_KEYS)}
                    break
        if not ids and n.type in ("aws_rds_cluster_instance", "aws_docdb_cluster_instance", "aws_neptune_cluster_instance"):
            kind = n.type[:-len("_instance")]
            for name in strings_under_all(n, ("cluster_identifier",)):
                for c in self.resolve(name, (kind,), exact=kind):
                    ids |= set(self.placement(c, subnets))
        return sorted(i for i in ids if i in subnets)


def strings_under_all(n: Node, keys: tuple[str, ...]) -> list[str]:
    return [s for a in n.insts for s in strings_under(a, keys)]


def is_plumbing(n: Node) -> bool:
    return n.type.startswith(PLUMBING) and not (n.type in ICON_AFTER_ALL)


# ---------------------------------------------------------------- output

def report(inv: Inventory, several: bool) -> list[str]:
    out: list[str] = []

    def ref(n: Node) -> str:
        label = n.label()
        return "%s%s%s%s" % ("[%s] " % n.state if several else "", n.addr, " x%d" % len(n.insts) if len(n.insts) > 1 else "",
                             ' "%s"' % label if label and label != n.name else "")

    def attrs(n: Node) -> str:
        bits = []
        for k in SHOW:
            vals = []
            for a in n.insts:
                v = a.get(k)
                if v not in (None, "", [], {}) and not isinstance(v, (dict, list)) and str(v) not in vals:
                    vals.append(str(v))
            if vals:
                cut = 12 if n.type == "aws_vpc_endpoint" else 4        # which services have an endpoint decides a box's label
                bits.append("%s=%s" % (k, "/".join(vals[:cut]) + ("/..." if len(vals) > cut else "")))
        return ", ".join(bits)

    subnets = inv.subnets()
    regions = sorted({a.get("availability_zone", "")[:-1] for _, a, _ in subnets.values() if a.get("availability_zone")})
    holds: dict[int, list[str]] = defaultdict(list)
    placed: dict[int, str] = {}
    for n in inv.nodes:
        if n.type.startswith(("aws_subnet", "aws_route", "aws_db_subnet_group", "aws_elasticache_subnet_group", "aws_network_acl")):
            continue
        ids = inv.placement(n, subnets)
        if not ids:
            continue
        groups = []
        for i in ids:
            if subnets[i][0] not in groups:
                groups.append(subnets[i][0])
        zones = sorted({subnets[i][1].get("availability_zone", "?") for i in ids})
        placed[id(n)] = "in %s (%s)" % (", ".join(g.addr for g in groups), ", ".join(zones))
        if not is_plumbing(n) or n.type.startswith(NETWORK):
            for g in groups:
                holds[id(g)].append(n.addr)

    out.append("== Network")
    if regions:
        out.append("Region: %s" % ", ".join(regions))
    for v in [n for n in inv.nodes if n.type == "aws_vpc"]:
        out.append("VPC %s  %s" % (ref(v), attrs(v)))
    if not subnets:
        out.append("(no subnets in these states: nothing here says what is inside a VPC)")
    for g in [n for n in inv.nodes if n.type == "aws_subnet"]:
        kinds = sorted({subnets[a.get("id")][2] for a in g.insts if a.get("id") in subnets})
        out.append("subnets %s: %s" % (ref(g), "; ".join(kinds)))
        out.append("    " + ", ".join("%s %s" % (a.get("availability_zone", "?"), a.get("cidr_block", "")) for a in g.insts[:8])
                   + (" ..." if len(g.insts) > 8 else ""))
        if holds.get(id(g)):
            out.append("    holds: " + ", ".join(dict.fromkeys(holds[id(g)])))
    for n in [n for n in inv.nodes if n.type.startswith(NETWORK)]:
        extra = attrs(n) if n.type == "aws_vpc_endpoint" else ""
        out.append("%s%s%s" % (ref(n), "  " + extra if extra else "", "  " + placed[id(n)] if id(n) in placed and n.type != "aws_vpc_endpoint" else ""))

    out.append("")
    drawn = [n for n in inv.nodes if not is_plumbing(n) and not n.type.startswith(NETWORK) and n.type.startswith(("aws_", "awscc_"))]
    boxed: dict[int, str] = {id(n): AUDIT_BOX for n in drawn if n.type in AUDIT}
    touched: dict[int, set[bool]] = defaultdict(set)                 # bucket -> is what it has an edge with an audit service?
    for (a, b, _d) in inv.edges:
        for one, other in ((a, b), (b, a)):
            if inv.by_id[one].type == "aws_s3_bucket" and not is_plumbing(inv.by_id[other]):
                touched[one].add(inv.by_id[other].type in AUDIT)
    for n in drawn:
        if n.type == "aws_s3_bucket" and touched.get(id(n)) == {True}:
            boxed[id(n)] = AUDIT_BOX.replace(": no edge to the workload", ", beside the service that writes to it")
    audit = sorted((n for n in drawn if id(n) in boxed), key=lambda n: list(AUDIT).index(n.type) if n.type in AUDIT else 99)
    large = len(drawn) - len(audit) > LARGE_AT
    group_of: dict[int, str] = {}                                   # large: node -> the group that stands for it
    if large:
        # Dead-letter queues and monitoring are left out of the picture; everything else of one type in one
        # place is one group, drawn as one icon with the count.
        dlq_arns = set()
        for n in drawn:
            for a in n.insts:
                m = re.search(r'"deadLetterTargetArn"\s*:\s*"([^"]+)"', str(a.get("redrive_policy") or ""))
                if m:
                    dlq_arns.add(m.group(1))
        dlqs = [n for n in drawn if n.type == "aws_sqs_queue" and n.first("arn") in dlq_arns]
        watching = [n for n in drawn if n.type in MONITORING]
        aside = {id(n) for n in dlqs + watching}
        buckets: dict[tuple, list[Node]] = defaultdict(list)
        for n in drawn:
            if id(n) not in aside:
                buckets[(n.type, placed.get(id(n), "") or boxed.get(id(n), ""))].append(n)
        members: dict[str, list[Node]] = {}
        for (t, where), ns in sorted(buckets.items()):
            if len(ns) == 1:
                name = ref(ns[0])
            else:
                split = sum(1 for k in buckets if k[0] == t and not k[1].startswith("in the box")) > 1         # one type in two places: say which group is which
                name = "GROUP %s x%d%s" % (t, len(ns), "" if not split else
                                           " (%s)" % where.split(" (")[0] if where and not where.startswith("in the box") else " (outside the VPC)")
            members[name] = ns
            for n in ns:
                group_of[id(n)] = name
        out.append("== LARGE ENVIRONMENT: %d resources could each be an icon, and a diagram holds about twenty. Draw the OVERVIEW "
                   "below: a GROUP is ONE icon whose italic sub-label carries the count, and the edges are between groups. "
                   "Name every group's members in the hand-over, and say there that one part (a service, a flow) can be drawn "
                   "in detail on request." % len(drawn))
        out.append("")
        out.append("== Resources (OVERVIEW: one line is one icon, and EVERY line is drawn - %d icons. A line that is not a "
                   "GROUP is a single resource: a cache or a search domain beside the database gets a second icon row in "
                   "its tier, it is not dropped for want of room. The gateways of the Network section above are drawn as "
                   "well: the internet gateway on the VPC border, one NAT gateway icon with its zones)" % len(members))
        for name, ns in members.items():
            a = attrs(ns[0]) if len(ns) == 1 else ""
            out.append("%s%s" % (name, "  " + a if a else ""))
            out.append("    %s" % (placed.get(id(ns[0])) or boxed.get(id(ns[0]))
                                   or "not in a subnet: a regional or global service, outside the VPC"))
            if len(ns) > 1:
                out.append("    members: " + ", ".join(n.label() or n.name for n in ns))
        if dlqs:
            out.append("left out: %d dead-letter queues (%s) - say so in the hand-over" % (len(dlqs), ", ".join(n.label() or n.name for n in dlqs)))
        if watching:
            kinds = defaultdict(int)
            for n in watching:
                kinds[n.type] += 1
            out.append("left out: monitoring (%s) - at most ONE Amazon CloudWatch icon outside the VPC, with no edge"
                       % ", ".join("%s x%d" % kv for kv in sorted(kinds.items())))
    else:
        out.append("== Resources (what can become an icon; several instances of one resource are ONE icon unless their roles differ)")
        for n in sorted(drawn, key=lambda n: (n.type, n.addr)):
            a = attrs(n)
            out.append("%s%s" % (ref(n), "  " + a if a else ""))
            out.append("    %s" % (placed.get(id(n)) or boxed.get(id(n))
                                   or "not in a subnet: a regional or global service, outside the VPC"))
    other = sorted({n.type for n in inv.nodes if not n.type.startswith(("aws_", "awscc_"))})
    if other:
        out.append("not AWS (outside the AWS Cloud box if drawn at all): " + ", ".join(other))

    out.append("")
    out.append("== Edges (wired > allowed > referenced; draw EVERY one of these, and no edge that is not here)" if not large else
               "== Edges (OVERVIEW, between groups; wired > allowed > referenced. Draw EVERY line of this section as one edge: "
               "'<->' is one line with an arrowhead at each end, a line to BOX ends on the box's border. No edge that is not here)")
    shown = set()
    order = {"wired": 0, "allowed": 1, "referenced": 2}
    rows = []
    weak = []                                                        # a shared role's permission and nothing else
    merged: dict[tuple, dict] = {}                                   # large: (group, group, directed) -> what its members' edges say
    for (a, b, directed), why in inv.edges.items():
        x, y = inv.by_id[a], inv.by_id[b]
        if x.type in PASS_THROUGH or y.type in PASS_THROUGH:
            continue
        if (is_plumbing(x) and not x.type.startswith(NETWORK)) or (is_plumbing(y) and not y.type.startswith(NETWORK)):
            if not (x.type == "aws_vpc" or y.type == "aws_vpc"):
                continue
        why = sorted(set(why), key=lambda gw: order[gw[0]])
        grade = why[0][0]
        if (x.type in AUDIT or y.type in AUDIT) and not (id(x) in boxed and id(y) in boxed):
            weak.append("%s -> %s: an audit service has no edge to the workload (%s)" % (ref(x), ref(y), "; ".join(w for _, w in why[:2])))
            continue
        if all("one role shared by" in w for _, w in why):
            weak.append("%s -> %s: %s" % (ref(x), ref(y), "; ".join(w for _, w in why[:3])))
            continue
        shown.update((a, b))
        if large:
            gx, gy = group_of.get(id(x)), group_of.get(id(y))
            if gx is None or gy is None or gx == gy:
                continue                                             # an end that is left out, or inside one group
            m = merged.setdefault((gx, gy, directed), {"grade": 9, "why": [], "from": [], "to": []})
            m["grade"] = min(m["grade"], order[grade])
            m["why"] += [w for w in ("%s: %s" % gw for gw in why) if w not in m["why"]]
            m["from"] += [x] if x not in m["from"] else []
            m["to"] += [y] if y not in m["to"] else []
            continue
        rows.append((order[grade], "%-10s %s %s %s\n             %s" % (
            grade, ref(x), "->" if directed else "--", ref(y), "; ".join("%s: %s" % gw for gw in why[:6]))))
    names = {v: k for k, v in order.items()}
    boxed_out: list[str] = []
    igw = [n for n in inv.nodes if n.type == "aws_internet_gateway"]
    minor: list[str] = []
    if large:
        # What a resource in the VPC reaches over a VPC endpoint is drawn as ONE arrow to the endpoint box, whatever
        # number of services the box holds (layout.md): fold those edges, per source.
        endpoint_types = set()
        for n in inv.nodes:
            if n.type == "aws_vpc_endpoint":
                for name in strings_under_all(n, ("service_name",)):
                    endpoint_types.add(ENDPOINT_TYPES.get(name.split(".", 3)[-1].split(".")[0]))
        endpoint_types.discard(None)
        in_box = [g for g, ns in members.items() if ns[0].type in endpoint_types and id(ns[0]) not in placed
                  and id(ns[0]) not in boxed]
        to_box: dict[str, list[str]] = defaultdict(list)
        for (gx, gy, directed) in list(merged):
            if directed and gy in in_box and id(members[gx][0]) in placed:
                to_box[gx].append(gy)
                del merged[(gx, gy, directed)]
        # What fewer than half of a group does is not the group's edge: named, not drawn.
        for key in list(merged):
            gx, gy, directed = key
            m = merged[key]
            total = len(members[gx])
            if m["grade"] > 0 and total > 1 and len(m["from"]) * 2 < total:
                minor.append("%s -> %s: only %s" % (gx.replace("GROUP ", ""), gy.replace("GROUP ", ""),
                                                    ", ".join(n.label() or n.name for n in m["from"])))
                del merged[key]
        # Two groups that call each other get one line with a head at each end.
        for (gx, gy, directed) in list(merged):
            back = merged.get((gy, gx, True))
            if directed and back is not None and (gx, gy, True) in merged:
                m = merged[(gx, gy, True)]
                m["both"] = True
                m["grade"] = min(m["grade"], back["grade"])
                m["why"] += [w for w in back["why"] if w not in m["why"]]
                del merged[(gy, gx, True)]
        if in_box:
            boxed_out.append("BOX \"VPC endpoints\" (the one dashed stage box right of the VPC, labelled as layout.md says) holds: "
                             + "; ".join(in_box))
            for gx, targets in to_box.items():
                boxed_out.append("%-10s %s -> BOX \"VPC endpoints\"\n             ONE arrow to the box's border; it stands for: %s"
                                 % ("allowed", gx, "; ".join(targets)))
    if audit:
        boxed_out.append("BOX \"Audit and security\" (ONE dashed stage box inside the Region, under the VPC or under the last "
                         "stage, labelled as layout.md says; ONE icon per service however many detectors or trails there are, in "
                         "one row in the order given here, each named as the service - %s - and NO edge joins the box to the "
                         "workload) holds: "
                         % ", ".join(dict.fromkeys(AUDIT[n.type] for n in audit if n.type in AUDIT))
                         + "; ".join(group_of.get(id(n)) or ref(n) for n in audit))
    for (gx, gy, directed), m in merged.items():
        part = []
        for side, grp in (("from", gx), ("to", gy)):
            total = len(members[grp])
            if total > 1 and len(m[side]) < total and not m.get("both"):
                part.append("%d of the %d %s: %s" % (len(m[side]), total, grp.split(" ")[1], ", ".join(n.label() or n.name for n in m[side])))
        via = ""
        lb = members[gy][0]
        if igw and directed and lb.type == "aws_lb" and lb.first("internal") is False and id(members[gx][0]) not in placed:
            via = ("\n             drawn THROUGH the internet gateway on the VPC border, as two edges: %s -> %s -> %s"
                   % (gx.split(" ")[0], igw[0].addr, lb.addr))
        rows.append((m["grade"], "%-10s %s %s %s\n             %s%s%s" % (
            names[m["grade"]], gx, "<->" if m.get("both") else "->" if directed else "--", gy, "; ".join(m["why"][:4]),
            "\n             only " + "; only ".join(part) if part else "", via)))
    out += boxed_out
    if large:
        used = {g for (gx, gy, _d) in merged for g in (gx, gy)} | set(to_box) | {g for ts in to_box.values() for g in ts}
        alone = [g for g in members if g not in used and not any(id(n) in inv.entry for n in members[g])
                 and id(members[g][0]) not in boxed
                 and not members[g][0].type.startswith(("aws_ecs_cluster", "aws_rds_cluster_instance"))]
        # ... and such a resource leaves the icon list printed above
        start = next(i for i, line in enumerate(out) if line.startswith("== Resources (OVERVIEW"))
        for g in alone:
            i = out.index(g if g.startswith("GROUP") else next(l for l in out[start:] if l.startswith(g)), start)
            j = i + 1
            while j < len(out) and out[j].startswith("    "):
                j += 1
            del out[i:j]
        out[start] = out[start].replace("%d icons" % len(members), "%d icons" % (len(members) - len(alone)))
        rows.append((8, "not in the overview (no icon, no edge; they are in the hand-over list): "
                     + ("; ".join(["%s (no edge left)" % g.replace("GROUP ", "") for g in alone] + minor) or "nothing")))
    out += [r for _, r in sorted(rows)] or ["(none found)"]

    out.append("")
    out.append("== Permitted, not edges (one role shared by several resources allows it and nothing says which of them does it, "
               "or one end is an audit service. "
               "Draw none of these; name them in the hand-over)")
    for (holder, svc), acts in sorted(inv.calls.items(), key=lambda kv: kv[0][1]):
        if svc != "managed policy" and all("one role shared by" in a for a in acts):
            weak.append("%s -> the service %s: %s" % (ref(inv.by_id[holder]), svc, ", ".join(sorted(acts)[:5])))
    out += sorted(weak) or ["(none)"]

    out.append("")
    out.append("== Calls a role allows to services with no resource in these states (the policy names no resource: draw the "
               "service and the edge when it is something an application calls - a model, mail, a queue - and say so)")
    by_holder: dict[int, list[str]] = defaultdict(list)
    for (holder, svc), acts in sorted(inv.calls.items(), key=lambda kv: kv[0][1]):
        if svc != "managed policy" and all("one role shared by" in a for a in acts):
            continue                                                 # listed under "Permitted, not edges"
        shown.add(holder)
        if large and svc == "managed policy":
            continue                                                 # an execution role per service: nothing to draw
        by_holder[holder].append("%s: %s" % (svc, ", ".join(sorted(acts)[:5])))
    for holder, lines in by_holder.items():
        out.append("%s\n    %s" % (ref(inv.by_id[holder]), "\n    ".join(lines)))
    if not by_holder:
        out.append("(none)")

    out.append("")
    out.append("== Entry (what something outside these states can reach)")
    entries = []
    for n in inv.nodes:
        why = set(inv.entry.get(id(n), ()))
        if n.type == "aws_lb" and n.first("internal") is False:
            why.add("internet-facing load balancer")
        if n.type in ("aws_cloudfront_distribution", "aws_api_gateway_rest_api", "aws_apigatewayv2_api", "aws_lambda_function_url"):
            why.add("public endpoint unless restricted")
        if why and not is_plumbing(n) or (why and n.type in ICON_AFTER_ALL):
            entries.append("%s: %s" % (ref(n), "; ".join(sorted(why))))
    out += entries or ["(nothing found)"]

    out.append("")
    out.append("== Unwired (no evidence connects these; leave them without an edge and say so in the hand-over)")
    lonely = [ref(n) for n in drawn if id(n) not in shown and not n.type.startswith(("aws_ecs_cluster", "aws_cloudwatch_log_group"))
              and not (large and id(n) not in group_of) and id(n) not in boxed]
    out += lonely or ["(none)"]

    out.append("")
    hidden: dict[str, int] = defaultdict(int)
    for n in inv.nodes:
        if is_plumbing(n) and n.type not in ("aws_vpc", "aws_subnet"):
            hidden[n.type] += len(n.insts)
    out.append("== Not icons (read for the edges above): " + (", ".join("%s %d" % kv for kv in sorted(hidden.items())) or "none"))
    if large:
        out.append("")
        out.append("== For the hand-over (an overview hides these. Copy the lines below into the generator NOW, as a comment "
                   "block whose first line starts '# HAND-OVER:' - build.py prints the block back after every clean build - "
                   "and put every one of them into the hand-over)")
        out.append("This diagram was read from the configuration; it is no record of real traffic.")
        for name, ns in members.items():
            if len(ns) > 1:
                out.append("%s: %s" % (name.replace("GROUP ", ""), ", ".join(n.label() or n.name for n in ns)))
        if audit:
            out.append("drawn in the box of audit and security services, without an edge to the workload: %s"
                       % ", ".join(dict.fromkeys(AUDIT[n.type] for n in audit if n.type in AUDIT)))
        if dlqs:
            out.append("not drawn - dead-letter queues x%d: %s" % (len(dlqs), ", ".join(n.label() or n.name for n in dlqs)))
        if watching:
            out.append("not drawn - monitoring: %s" % ", ".join("%s x%d" % kv for kv in sorted(kinds.items())))
        for g in alone:
            out.append("not drawn - %s: nothing in the overview connects to it" % g.replace("GROUP ", ""))
        for line in minor:
            out.append("edge not drawn - %s" % line)
        out.append("One part (a service, a flow) can be drawn in detail on request.")
    return out


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    states: list[Path] = []
    sources: list[tuple[Path, Path]] = []
    for arg in argv:
        p = Path(arg)
        if p.is_dir():
            skip = lambda f: any(part in (".terraform", ".git", "node_modules") for part in f.parts)   # noqa: E731
            states += sorted(f for f in p.rglob("*.tfstate") if not skip(f))
            sources += [(f, p) for f in sorted(p.rglob("*.tf")) if not skip(f)]
        elif p.is_file():
            (sources.append((p, p.parent)) if p.suffix == ".tf" else states.append(p))
        else:
            print("not found: %s" % arg)
            return 2
    if not states and not sources:
        print("no *.tfstate and no *.tf under: %s\nOnly Terraform is read: draw nothing and answer as SKILL.md says "
              "(\"Nothing to draw from?\")" % ", ".join(argv))
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out: list[str] = []
    nodes: list[Node] = []
    labels = [s.stem if len({x.stem for x in states}) == len(states) else s.as_posix() for s in states]
    for path, label in zip(states, labels):
        try:
            got, notes = read_state(path, label)
        except (ValueError, KeyError, OSError) as e:
            print("cannot read %s: %s" % (path, e))
            return 2
        nodes += got
        out.append("state %s: %d resources%s" % (path.as_posix(), len(got), "".join("\n    " + n for n in notes)))
    if nodes:
        inv = Inventory(nodes)
        inv.wiring()
        inv.security_groups()
        inv.iam()
        inv.references()
        inv.collapse()
        out.append("A state is configuration, not traffic: every edge below names the evidence it was read from.")
        out.append("")
        out += report(inv, len(states) > 1)
    if sources:
        out += ["", "== Terraform source (no state for these: the blocks say what is declared, not what is deployed)"]
        for path, root in sources:
            out += read_tf(path, root)
        out.append("Read the blocks above for the evidence the state sections would have given: target groups, security "
                   "group rules, IAM policies, environment variables.")
    print(ACCOUNT.sub("<account>", "\n".join(out)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
