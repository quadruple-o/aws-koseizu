"""L1 for scripts/inventory.py: what it reads out of Terraform states and code, and what it must not print.

    python -m pytest tests/test_inventory.py -q

The fixtures under tests/fixtures/existing are made up: the account ID is the one of the AWS documentation, and
every value that looks like a secret contains FIXTURE.
"""
from __future__ import annotations

import json
import re

from test_plugin import ROOT, SCRIPTS, _py

FIX = ROOT / "tests" / "fixtures" / "existing"


def _inventory(*paths) -> str:
    r = _py(SCRIPTS / "inventory.py", *paths)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def _edges(out: str) -> dict[tuple[str, str], str]:
    """(from, to) -> the evidence line, addresses without the [state] prefix and the name."""
    body = out.split("== Edges")[1].split("\n== ")[0]
    found = {}
    for head, why in re.findall(r"^\w+ +(.+?)\n +(.+)$", body, re.M):
        a, b = re.split(r" -> | -- ", head)
        clean = lambda s: re.sub(r'^\[[^\]]+\] | x\d+| ".*"$', "", s.strip())   # noqa: E731
        found[clean(a), clean(b)] = why
    return found


def test_two_states_are_read_as_one_system():
    out = _inventory(FIX / "states" / "network.tfstate", FIX / "states" / "app.tfstate")
    assert "Region: ap-northeast-1" in out
    # the tiers come from the routes, and what a tier holds from another state
    assert re.search(r"aws_subnet\.public x2 .*: public \(route to the internet gateway\)", out)
    assert re.search(r"aws_subnet\.app x2 .*: private \(egress through a NAT gateway\)", out)
    assert re.search(r"aws_subnet\.data x2 .*: isolated", out)
    assert re.search(r"holds: .*aws_ecs_service\.app", out) and re.search(r"holds: .*aws_rds_cluster\.main", out)
    edges = _edges(out)
    assert "wired: listener" in edges["aws_lb.app", "aws_ecs_service.app"]            # through the target group
    assert "security group tcp/8080" in edges["aws_lb.app", "aws_ecs_service.app"]
    assert "wired: alias record" in edges["aws_route53_record.app", "aws_lb.app"]
    db = edges["aws_ecs_service.app", "aws_rds_cluster.main"]
    assert "security group tcp/5432" in db and "environment variable DB_HOST" in db
    s3 = edges["aws_ecs_service.app", "aws_s3_bucket.uploads"]                        # the task definition's role
    assert "IAM s3:GetObject, s3:PutObject" in s3 and "environment variable UPLOAD_BUCKET" in s3
    assert "container image" in edges["aws_ecs_service.app", "aws_ecr_repository.app"]
    assert "log configuration" in edges["aws_ecs_service.app", "aws_cloudwatch_log_group.app"]
    # a listener, a target group and a task definition are evidence, never an end of an edge
    assert not [k for k in edges if re.search(r"listener|target_group|task_definition|security_group|iam_", " ".join(k))]
    # a call the role allows on "*": a service without a resource in the states
    assert re.search(r"aws_ecs_service\.app.*\n +bedrock: InvokeModel", out)
    assert "internet-facing load balancer" in out and "open to the internet on tcp/443" in out
    assert "reads another state: data.terraform_remote_state.network" in out


def test_nothing_secret_or_identifying_is_printed():
    raw = "".join(p.read_text(encoding="utf-8") for p in FIX.rglob("*.tfstate"))
    assert "FIXTURE-not-a-real-password" in raw and "123456789012" in raw      # the fixtures do hold them
    out = _inventory(FIX)
    assert "FIXTURE" not in out and "not-a-real" not in out
    assert not re.search(r"(?<!\d)\d{12}(?!\d)", out), "an account ID got through"
    assert "PAYMENT_API_KEY" not in out          # an environment variable that names no resource is not printed at all
    assert "203.0.113" not in out and "master_username" not in out and "booking_admin" not in out


def test_wiring_gives_the_direction_and_a_shared_role_is_marked():
    out = _inventory(FIX / "serverless.tfstate")
    assert "no subnets in these states" in out
    edges = _edges(out)
    assert "API integration" in edges["aws_apigatewayv2_api.http", "aws_lambda_function.api"]
    assert "S3 event notification" in edges["aws_s3_bucket.images", "aws_lambda_function.resize"]
    assert "event source mapping" in edges["aws_sqs_queue.jobs", "aws_lambda_function.worker"]
    assert "EventBridge target" in edges["aws_cloudwatch_event_rule.nightly", "aws_lambda_function.nightly"]
    # four functions share one role: only the one whose environment names the queue has a second reason
    api = edges["aws_lambda_function.api", "aws_sqs_queue.jobs"]
    assert "one role shared by 4 resources" in api and "environment variable JOBS_QUEUE_URL" in api
    # ... and the other three are taken out of the edges: permitted, with nothing that says who does it
    assert ("aws_lambda_function.nightly", "aws_sqs_queue.jobs") not in edges
    assert len([k for k in edges if k[1] == "aws_dynamodb_table.orders"]) == 4
    permitted = out.split("== Permitted, not edges")[1].split("\n== ")[0]
    assert re.search(r"aws_lambda_function\.nightly .* -> aws_sqs_queue\.jobs", permitted)
    assert len(re.findall(r"-> the service ses: SendEmail", permitted)) == 4
    # `orders` is the table and the API: the variable's name says which
    assert "environment variable TABLE_NAME" in edges["aws_lambda_function.worker", "aws_dynamodb_table.orders"]
    assert re.search(r"== Unwired.*\naws_ses_email_identity\.notice", out)


def test_terraform_dependencies_are_not_edges(tmp_path):
    state = {"version": 4, "resources": [
        {"mode": "managed", "type": "aws_sqs_queue", "name": "a",
         "instances": [{"attributes": {"id": "https://sqs.ap-northeast-1.amazonaws.com/123456789012/a", "name": "a",
                                       "arn": "arn:aws:sqs:ap-northeast-1:123456789012:a"}}]},
        {"mode": "managed", "type": "aws_lambda_function", "name": "f",
         "instances": [{"attributes": {"id": "f", "function_name": "f", "arn": "arn:aws:lambda:ap-northeast-1:123456789012:function:f"},
                        "dependencies": ["aws_sqs_queue.a"]}]}]}
    path = tmp_path / "x.tfstate"
    path.write_text(json.dumps(state), encoding="utf-8")
    out = _inventory(path)
    assert "(none found)" in out.split("== Edges")[1].split("== Calls")[0]
    assert "aws_lambda_function.f" in out.split("== Unwired")[1]


def test_show_json_output_is_read_like_a_state(tmp_path):
    doc = {"format_version": "1.0", "values": {"root_module": {
        "resources": [{"address": "aws_s3_bucket.a", "mode": "managed", "type": "aws_s3_bucket", "name": "a",
                       "values": {"id": "assets-bucket", "bucket": "assets-bucket", "arn": "arn:aws:s3:::assets-bucket",
                                  "bucket_regional_domain_name": "assets-bucket.s3.ap-northeast-1.amazonaws.com"}}],
        "child_modules": [{"address": "module.cdn", "resources": [
            {"address": "module.cdn.aws_cloudfront_distribution.this[0]", "mode": "managed",
             "type": "aws_cloudfront_distribution", "name": "this", "index": 0,
             "values": {"id": "E2FIXTURE", "domain_name": "d111111abcdef8.cloudfront.net",
                        "origin": [{"domain_name": "assets-bucket.s3.ap-northeast-1.amazonaws.com", "origin_id": "s3"}]}}]}]}}}
    path = tmp_path / "show.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    edges = _edges(_inventory(path))
    assert "CloudFront origin" in edges["module.cdn.aws_cloudfront_distribution.this", "aws_s3_bucket.a"]


def test_terraform_source_lists_blocks_with_their_references():
    out = _inventory(FIX / "repo")
    assert "== Terraform source" in out and "== Edges" not in out
    assert re.search(r"aws_subnet\.app +infra/network\.tf:\d+  count = 2", out)
    assert re.search(r"aws_ecs_service\.app +infra/app\.tf:\d+\n +refers to: .*aws_lb_target_group\.app.*aws_security_group\.app", out)
    assert re.search(r"aws_vpc_endpoint\.interface .*for_each = ", out)


def test_a_missing_path_and_a_file_that_is_no_state_are_refused(tmp_path):
    r = _py(SCRIPTS / "inventory.py", tmp_path / "nope.tfstate")
    assert r.returncode == 2 and "not found" in r.stdout
    (tmp_path / "x.tfstate").write_text('{"hello": 1}', encoding="utf-8")
    r = _py(SCRIPTS / "inventory.py", tmp_path / "x.tfstate")
    assert r.returncode == 2 and "neither a Terraform state" in r.stdout
    (tmp_path / "empty").mkdir()
    r = _py(SCRIPTS / "inventory.py", tmp_path / "empty")
    assert r.returncode == 2 and "no *.tfstate and no *.tf" in r.stdout


def test_roles_that_pods_assume_belong_to_the_eks_cluster():
    out = _inventory(FIX / "eks.tfstate")
    edges = _edges(out)
    assert "security group tcp/5432" in edges["aws_eks_cluster.main", "aws_rds_cluster.main"]      # the cluster security group
    assert "IRSA role shop-prod-api" in edges["aws_eks_cluster.main", "aws_s3_bucket.media"]
    queue = edges["aws_eks_cluster.main", "aws_sqs_queue.orders"]
    assert "IRSA role shop-prod-worker" in queue and "IRSA role shop-prod-api" in queue
    assert "node group of the cluster" in edges["aws_eks_cluster.main", "aws_eks_node_group.app"]
    # each role is one service account's, not one role for all: nothing is held back as "permitted"
    assert "(none)" in out.split("== Permitted, not edges")[1].split("== Calls")[0]
    assert re.search(r"== Entry.*\n\(nothing found\)", out)      # the Ingress's load balancer is not in a state
    assert "EXAMPLED539" not in out and "FIXTURE" not in out


def test_a_large_state_is_reported_as_an_overview_of_groups():
    """232 resources: resources of one type in one place are one group, edges run between groups, and what watches
    the system or catches its failures is left out by name - a page holds about twenty icons."""
    out = _inventory(FIX / "large.tfstate")
    assert "== LARGE ENVIRONMENT: " in out and "== Resources (OVERVIEW" in out
    res = out.split("== Resources")[1].split("\n== ")[0]
    icons = [line for line in res.splitlines()[1:] if line and not line.startswith((" ", "left out"))]
    assert len(icons) <= 26, icons
    assert "GROUP aws_ecs_service x6" in res and "market-prod-catalog, market-prod-cart" in res
    # one type in two places stays two groups, each where it is
    assert "GROUP aws_lambda_function x4 (in aws_subnet.app)" in res and "GROUP aws_lambda_function x8 (outside the VPC)" in res
    assert "left out: 5 dead-letter queues" in res and "aws_cloudwatch_metric_alarm x23" in res
    edges = out.split("== Edges")[1].split("\n== ")[0]
    assert len(re.findall(r"^(?:wired|allowed|referenced) ", edges, re.M)) <= 22
    # what a resource in the VPC reaches over an endpoint is one arrow to the box, per source
    assert 'BOX "VPC endpoints"' in edges and "holds: GROUP aws_dynamodb_table x6" in edges
    assert re.search(r'allowed +GROUP aws_ecs_service x6 -> BOX "VPC endpoints"\n +ONE arrow', edges)
    assert "GROUP aws_ecs_service x6 -> GROUP aws_dynamodb_table" not in edges
    # what fewer than half of a group does is named, not drawn; a resource left without an edge is no icon
    assert "aws_ecs_service x6 -> aws_sns_topic x3: only market-prod-order" in edges
    assert "aws_cloudwatch_event_bus.main" not in res and "25 icons" in out
    # the account's audit and security services keep their icons, in a box of their own with no edge to the workload
    box = next(line for line in edges.splitlines() if line.startswith('BOX "Audit and security"'))
    assert box.index("aws_guardduty_detector.main") < box.index("aws_cloudtrail.main") < box.index("aws_s3_bucket.audit_logs")
    assert "audit_logs" not in next(line for line in edges.splitlines() if line.startswith('BOX "VPC endpoints"'))
    assert re.search(r"wired +aws_cloudtrail\.main .* -> aws_s3_bucket\.audit_logs", edges)
    assert "aws_guardduty_detector_feature 1" in out.split("== Not icons")[1] and "GROUP aws_s3_bucket x5\n" in res
    assert re.search(r"wired +aws_lb\.main .* -> GROUP aws_ecs_service x6\n", edges)
    assert "only 1 of the 5 aws_sqs_queue: market-prod-emails" in edges
    assert "FIXTURE" not in out and "123456789012" not in out
    assert len(out.splitlines()) < 220
    # what the page hides is repeated at the very end, ready to be kept in the generator
    tail = out.split("== For the hand-over")[1]
    assert "\nThis diagram was read from the configuration; it is no record of real traffic.\n" in tail
    assert re.search(r"^drawn in the box of audit and security services, .*GuardDuty.*CloudTrail", tail, re.M)
    assert "aws_ecs_service x6: market-prod-catalog" in tail and "not drawn - dead-letter queues x5" in tail


def test_a_database_and_a_cache_with_subnet_groups_of_one_name_are_both_placed():
    """Both subnet groups are called market-prod; the name alone does not say which is meant."""
    res = _inventory(FIX / "large.tfstate").split("== Resources")[1]
    for addr in ("aws_rds_cluster.main", "aws_elasticache_replication_group.main", "aws_rds_cluster_instance.main"):
        assert re.search(r"^%s .*\n    in aws_subnet\.data " % re.escape(addr), res, re.M), addr
