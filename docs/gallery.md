# 作例

同梱の例（`skills/draw/examples/`）の図です。それぞれ、上の依頼文に対する答えとして描いたもので、
生成スクリプトから `python tools/gallery.py` で作り直しています。画像は縮めてあります。
編集できる `.drawio.png` は、例のスクリプトを `skills/draw/scripts/build.py` に渡すと得られます。
スクリプトの既定は図だけ（`plain=True`）なので、タイトルと説明パネルも付けるときは `plain=False` に変えてから渡します。

2 リージョンの EC サイトを 1 枚に作り込んだ例は [showcase/global_commerce.drawio.png](showcase/global_commerce.drawio.png)
（生成スクリプトは [showcase/global_commerce.py](showcase/global_commerce.py)）にあります。

## Bedrock AgentCore（VPC なし、1 アイコンを機能ごとに繰り返す）

> Amazon Bedrock AgentCore でエージェント基盤の構成図を描いてください。利用者 → Cognito 認証 → AgentCore Runtime（Strands Agents）→ AgentCore Gateway → Lambda ツール／社内 API、AgentCore Memory で会話記憶、AgentCore Identity でツール向け認可、基盤モデルは Bedrock、RAG は Bedrock Knowledge Bases（S3 + OpenSearch Serverless）、可観測性は CloudWatch。VPC なし。

![Bedrock AgentCore（VPC なし、1 アイコンを機能ごとに繰り返す）](gallery/agentcore_agent.png)

生成スクリプト: [`agentcore_agent.py`](../skills/draw/examples/agentcore_agent.py)

## ECS の詳しい図（Fargate、サービス 3 つ、タスクとコンテナ）

> ECS (Fargate) で動く Web アプリの構成図を描いてください。東京リージョン、2 AZ。ECS サービスは 3 つです: web（4 タスク）、api（2 タスク。1 つのタスクに app と log router の 2 つのコンテナ）、worker（2 タスク）。タスクは 1a と 1c に半分ずつ動かします。利用者 → Route 53 → internet gateway → Application Load Balancer と進み、ALB がパスによって web と api に振り分けます。web は api を呼びます。api と worker は Aurora PostgreSQL（ライター／リーダー）を使います。api は時間のかかる処理を SQS に入れ、worker が取り出して処理します。ログは CloudWatch Logs に送り、コンテナイメージは ECR から取得します。

![ECS の詳しい図（Fargate、サービス 3 つ、タスクとコンテナ）](gallery/ecs_fargate_services.png)

生成スクリプト: [`ecs_fargate_services.py`](../skills/draw/examples/ecs_fargate_services.py)

## ECS（EC2 起動タイプ、2 AZ）

> ECS で動く Web アプリの構成図を描いてください。Fargate ではなく EC2 起動タイプを使います。東京リージョン、2 AZ。利用者 → Route 53 → internet gateway → Application Load Balancer → ECS → Aurora（ライター／リーダー）。

![ECS（EC2 起動タイプ、2 AZ）](gallery/ecs_on_ec2.png)

生成スクリプト: [`ecs_on_ec2.py`](../skills/draw/examples/ecs_on_ec2.py)

## EKS（マネージドノードグループ、2 AZ）

> Amazon EKS で動く Web アプリ基盤の構成図を描いてください。東京リージョン、2 AZ。利用者 → Route 53 → Application Load Balancer → EKS のマネージドノードグループ上の Pod → Aurora PostgreSQL（ライター／リーダー）。コンテナイメージは ECR から取得します。

![EKS（マネージドノードグループ、2 AZ）](gallery/eks_managed_nodes.png)

生成スクリプト: [`eks_managed_nodes.py`](../skills/draw/examples/eks_managed_nodes.py)

## EKS の詳しい図（ノード 2 台、Deployment 3 つ、Pod の数）

> Amazon EKS で動く Web アプリの構成図を、ノードと Pod の配置が分かるように描いてください。東京リージョン、2 AZ。マネージドノードグループに m7i.large のノードが 2 台あります（1a と 1c に 1 台ずつ）。Deployment は frontend（2 Pod）、api（4 Pod）、worker（2 Pod）で、Pod は 2 台のノードに均等に載ります。利用者 → Route 53 → internet gateway → Application Load Balancer → frontend → api → Aurora PostgreSQL（ライター／リーダー）。api は時間のかかる処理を SQS に入れ、worker が取り出して処理し、結果を Aurora に書き込みます。コンテナイメージは ECR から取得します。

![EKS の詳しい図（ノード 2 台、Deployment 3 つ、Pod の数）](gallery/eks_nodes_and_pods.png)

生成スクリプト: [`eks_nodes_and_pods.py`](../skills/draw/examples/eks_nodes_and_pods.py)

## 既存環境（tfstate 1 本、約 230 リソース）

> large.tfstate から、この環境の AWS 構成図を描いてください。

![既存環境（tfstate 1 本、約 230 リソース）](gallery/existing_overview.png)

生成スクリプト: [`existing_overview.py`](../skills/draw/examples/existing_overview.py)

## マルチ VPC ＋ ハイブリッド（Transit Gateway ハブ）

> オンプレミス（業務ユーザーと社内 DNS/AD）から Direct Connect 主回線と Site-to-Site VPN バックアップで Transit Gateway に接続し、共有サービス VPC（Route 53 Resolver エンドポイント、Managed Microsoft AD）と本番 VPC（内部 ALB → EC2 Auto Scaling → RDS PostgreSQL Multi-AZ）を 2 AZ で描いてください。 タイトルと、番号付きの説明パネルも付けてください。

![マルチ VPC ＋ ハイブリッド（Transit Gateway ハブ）](gallery/hybrid_dx_vpn_tgw.png)

生成スクリプト: [`hybrid_dx_vpn_tgw.py`](../skills/draw/examples/hybrid_dx_vpn_tgw.py)

## クロスアカウント（共有ツーリングアカウントからの CI/CD）

> マルチアカウント構成図を描いてください。共有ツーリングアカウントの CodePipeline → CodeBuild → ECR でコンテナイメージをビルドし、開発アカウントと本番アカウントの ECS (Fargate、2 AZ、ALB 経由) にクロスアカウントロールでデプロイします。ECS は ECR からイメージを取得。アカウント ID は書かないでください。

![クロスアカウント（共有ツーリングアカウントからの CI/CD）](gallery/multi_account_cicd.png)

生成スクリプト: [`multi_account_cicd.py`](../skills/draw/examples/multi_account_cicd.py)

## マルチ AZ／ALB → ECS → Aurora／VPC 外サービス

> Amazon ECS によるマルチ AZ の Web アプリ構成図を描いてください。利用者 → Route 53 → internet gateway → Application Load Balancer → ECS (Fargate) → Aurora（ライター／リーダー）。2 AZ、NAT gateway、S3 と Bedrock は VPC エンドポイント経由。 タイトルと、番号付きの説明パネルも付けてください。

![マルチ AZ／ALB → ECS → Aurora／VPC 外サービス](gallery/multi_az_alb_ecs_aurora.png)

生成スクリプト: [`multi_az_alb_ecs_aurora.py`](../skills/draw/examples/multi_az_alb_ecs_aurora.py)

## マルチリージョン（アクティブ／スタンバイ DR）

> 東京リージョンを本番、大阪リージョンを待機系とするマルチリージョン DR 構成図を描いてください。利用者 → Route 53（フェイルオーバールーティング、ヘルスチェック）→ 各リージョンの Application Load Balancer → ECS (Fargate) → Aurora。2 AZ。Aurora Global Database でリージョン間レプリケーション、S3 はクロスリージョンレプリケーション。待機系への経路は破線で。

![マルチリージョン（アクティブ／スタンバイ DR）](gallery/multi_region_dr.png)

生成スクリプト: [`multi_region_dr.py`](../skills/draw/examples/multi_region_dr.py)

## VPC なし（サーバーレス API、ステージ箱）

> モバイルアプリ向けサーバーレス API の構成図。利用者 → CloudFront → API Gateway (REST) → Lambda → DynamoDB、認証は Cognito、画像は署名付き URL で S3 に直接 put して別の Lambda がサムネイル生成、注文確定は EventBridge → SQS → Lambda → SNS。VPC なし。

![VPC なし（サーバーレス API、ステージ箱）](gallery/serverless_api.png)

生成スクリプト: [`serverless_api.py`](../skills/draw/examples/serverless_api.py)
