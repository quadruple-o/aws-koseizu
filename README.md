# aws-koseizu

構成の概要、IaC（Terraform）のコード、tfstate のどれかを渡すと、AWS の構成図を描く Claude Code 用プラグインです。
Claude Haiku 5.5 のサブエージェントが、draw.io で編集できる `.drawio.png` を作ります。

## 作例

### 構成の概要から

> Amazon ECS によるマルチ AZ の Web アプリ構成図を描いてください。利用者 → Route 53 → internet gateway → Application Load Balancer → ECS (Fargate) → Aurora（ライター／リーダー）。2 AZ、NAT gateway、S3 と Bedrock は VPC エンドポイント経由。タイトルと、番号付きの説明パネルも付けてください。

![マルチ AZ の Web アプリの構成図。タイトルと番号付きの説明パネルが付いている](docs/gallery/multi_az_alb_ecs_aurora.png)

> モバイルアプリ向けサーバーレス API の構成図。利用者 → CloudFront → API Gateway (REST) → Lambda → DynamoDB、認証は Cognito、画像は署名付き URL で S3 に直接 put して別の Lambda がサムネイル生成、注文確定は EventBridge → SQS → Lambda → SNS。VPC なし。

![サーバーレス API の構成図](docs/gallery/serverless_api.png)

### tfstate から

> large.tfstate から、この環境の AWS 構成図を描いてください。

![約 230 リソースの tfstate から描いた構成図](docs/gallery/existing_overview.png)

EKS、マルチリージョン、マルチアカウントなどの図は[作例のページ](docs/gallery.md)にあります。

## インストール

### Claude Code に頼む

次の文を Claude Code に貼り付けてください。

```text
Claude Code のプラグイン aws-koseizu をインストールしてください。

1. `claude plugin marketplace add quadruple-o/aws-koseizu` を実行する
2. `claude plugin install aws-koseizu@aws-koseizu` を実行する
3. Python 3.11 以上、Pillow 13.0.0 以上、Chrome または Edge があるかを確認し、足りないものを教える
```

### /plugin で入れる

Claude Code で次の 2 つを順に実行してください。

```text
/plugin marketplace add quadruple-o/aws-koseizu
/plugin install aws-koseizu@aws-koseizu
```

どちらの方法でも、インストールしたあとに `/reload-plugins` を実行すると、開いているセッションで使えるようになります。

### 必要なもの

- Python 3.11 以上
- Pillow 13.0.0 以上（`pip install "pillow>=13.0.0"`）
- Chrome または Edge
- Claude Haiku 5.5 を使えるアカウント

描画に使う draw.io のビューワー（約 10 MB）は、初めて図を描くときに自動でダウンロードされます。

## 使い方

Claude Code に構成図を頼むと、図 `<name>.drawio.png` と生成スクリプト `<name>.py` ができます。
スキルを指定して頼むときは `/aws-koseizu:draw` を使います。
図を描くサブエージェントは会話を見ていないので、要件やファイルのパスは 1 回の依頼にすべて書いてください。

| 渡すもの | プロンプト例 | 描かれるもの |
| --- | --- | --- |
| 構成の概要や要件 | コンテナで動く Web アプリの本番環境の構成図を描いてください。東京リージョンで、AZ 障害でも止まらないこと。データベースは PostgreSQL 互換、静的ファイルは S3。 | 要件を満たす構成。書かれていない部分は一般的な構成で補い、補ったものを報告します |
| Terraform のコード | このリポジトリの Terraform（infra/）を読んで、AWS 構成図を描いてください。 | コードが宣言しているものだけ |
| tfstate | states/network.tfstate と states/app.tfstate を分析して、いま動いている環境の AWS 構成図を描いてください。 | state にあるものだけ（1 本でも複数でも） |

| やりたいこと | 頼み方 |
| --- | --- |
| 図を直す | 図のパスと直したい点を伝える（「docs/arch/orders.drawio.png の ALB の手前に CloudFront を足してください」） |
| タイトルと番号付きの説明を付ける | 「タイトルと、番号付きの説明パネルも付けてください」と添える（既定は図だけ） |
| 英語の図にする | 「英語で」と添える |

[作例](docs/gallery.md) ／ [変更履歴](CHANGELOG.md) ／ [テスト方針](tests/README.md) ／ [バージョニング](docs/versioning.md) ／ [MIT ライセンス](LICENSE)
