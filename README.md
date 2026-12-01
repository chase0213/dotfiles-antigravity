# dotfiles-antigravity

Google Antigravity（Gemini）向けのグローバル設定のうち、公開して安全なルール・カスタムサブエージェント・スキルを **1つのプラグイン (`dev-workflow`)** として管理するリポジトリです。

Antigravity 公式のカスタマイズ方針に従い、ルール・サブエージェント・スキルをバラバラに配置せずプラグインにバンドルすることで、UI（Customizations ページ）や CLI（`agy plugin enable/disable`）から一括で ON/OFF でき、端末固有の `~/.gemini/config/config.json` には一切触れずに運用できます。

## 構成

| パス | 配置先 | 内容 |
| --- | --- | --- |
| `plugin/plugin.json` | `~/.gemini/config/plugins/dev-workflow/plugin.json` | プラグインマニフェスト |
| `plugin/rules/AGENTS.md` | `~/.gemini/config/plugins/dev-workflow/rules/AGENTS.md` | 全プロジェクト共通の作業・検証・Reviewability・Git 方針（frontmatter なし・常時適用） |
| `plugin/agents/*.md` | `~/.gemini/config/plugins/dev-workflow/agents/` | 専門サブエージェント定義（10種） |
| `plugin/skills/*/SKILL.md` | `~/.gemini/config/plugins/dev-workflow/skills/` | 段階的開示されるワークフロー（5種） |
| `docs/agent-style-guide.md` | リポジトリ管理のみ | Antigravity 用カスタムエージェント・スキル設計規約 |
| `install.sh` | 任意 | 競合を事前検査してから `~/.gemini/config/plugins/dev-workflow` へシンボリックリンクを作成 |
| `scripts/verify.py` | 任意 | マニフェスト、ルールサイズ、agent 権限・frontmatter、skill の構造検証 |
| `scripts/test_install.py` | 任意 | 一時ディレクトリでインストール挙動を検証 |

### サブエージェント (`plugin/agents/`)

すべてのサブエージェントは `subagent: true`, `mainAgent: false`、モデル省略（親セッションのモデルを継承）で定義しています。

| 名前 | 役割 | ツール権限 |
| --- | --- | --- |
| `implementer` | 仕様と受け入れ条件が確定したサブタスクの実装 | `read_file`, `edit_file`, `write_file`, `run_command`, `manage_task` |
| `test-writer` | 仕様から normal / abnormal / boundary の失敗テストを先に書く | `read_file`, `edit_file`, `write_file`, `run_command`, `manage_task` |
| `security-reviewer` | OWASP 系・秘匿情報・認可・入力検証（読取専用） | `read_file`, `run_command`, `manage_task` |
| `performance-reviewer` | N+1・計算量・I/O・インデックス・再レンダー（読取専用） | `read_file`, `run_command`, `manage_task` |
| `domain-reviewer` | ドメイン規則・用語・レイヤリング（`GEMINI.md`/`AGENTS.md`/`CLAUDE.md` を参照・読取専用） | `read_file`, `run_command`, `manage_task` |
| `maintainability-reviewer` | 命名・複雑度・重複・抽象漏れ（読取専用） | `read_file`, `run_command`, `manage_task` |
| `dependency-reviewer` | 依存マニフェスト・lockfile・コンテナベースイメージ（CVE 調査可・読取専用） | `read_file`, `run_command`, `manage_task`, `search_web` |
| `migration-reviewer` | DB スキーマ変更・ロック・デプロイ順序（読取専用） | `read_file`, `run_command`, `manage_task` |
| `a11y-reviewer` | UI アクセシビリティ（読取専用） | `read_file`, `run_command`, `manage_task` |
| `api-contract-reviewer` | 公開 API / スキーマ / SDK の後方互換性（読取専用） | `read_file`, `run_command`, `manage_task` |

### スキル (`plugin/skills/`)

| 名前 | 役割 |
| --- | --- |
| `feature-dev` | 大きめ・曖昧な機能の開発ワークフロー（Design → Implement → Integrate） |
| `multi-review` | 変更の挙動とリスクに関係する観点を選び、独立サブエージェントを並列実行して証拠ベースで統合 |
| `red-team` | 信頼境界に沿った攻撃シナリオを検証（security review と重複する指摘は統合） |
| `human-review` | レビュー資料の依頼時や人間の判断を伴う引き渡し時に、意思決定の経緯を含む HTML を作成 |
| `fix-github-issue` | GitHub Issue の分析・最小修正・テスト（commit / push / PR は明示依頼時のみ） |

## 使い方

### 1. 構造検証とインストール

```sh
python3 scripts/verify.py
./install.sh
```

既存の `~/.gemini/config/plugins/dev-workflow` がある場合、通常実行は何も変更せず終了します。既存の配置先を日時+PID 付きの `.bak.*` に退避して置き換える場合だけ `--force` を指定してください。

```sh
./install.sh --force
```

再実行は安全で、すでに正しいリンクになっている場合は何も変更しません。インストール後、Antigravity はプラグインを自動検出し、次のターンからルール・スキル・サブエージェントが利用可能になります（無効化・確認は UI の Customizations ページまたは `agy plugin disable dev-workflow` から行えます）。

### 2. 回帰テスト

```sh
python3 scripts/verify.py
python3 scripts/test_install.py
```

## 管理しないもの

端末固有の状態・認証情報・権限設定はリポジトリに含めません（`install.sh` もこれらには一切触れません）。

- `~/.gemini/config/config.json` — プラグイン有効/無効、UI 設定、権限付与（Antigravity 本体が管理）
- `~/.gemini/antigravity-cli/settings.json` — CLI 固有の端末設定
- `~/.gemini/config/mcp_config.json` — 端末固有の MCP 接続・トークン
- 会話履歴・アーティファクト・キャッシュ類
