#!/usr/bin/env bash
##############################################################################
# setup.sh — 任意のプロジェクトに AI Pipeline を追加するセットアップスクリプト
#
# 使い方:
#   bash setup.sh <your-github-org-or-username> [project-directory]
#
# 例:
#   bash setup.sh myorg .
#   bash setup.sh myorg ~/projects/my-app
##############################################################################

set -euo pipefail

ORG="${1:?使い方: bash setup.sh <your-github-org> [project-dir]}"
PROJECT_DIR="${2:-.}"
WORKFLOWS_DIR="$PROJECT_DIR/.github/workflows"

echo "========================================"
echo "  AI Pipeline セットアップ"
echo "  Org/User: $ORG"
echo "  プロジェクト: $PROJECT_DIR"
echo "========================================"

# .github/workflows ディレクトリ作成
mkdir -p "$WORKFLOWS_DIR"

# ワークフローファイルを生成
cat > "$WORKFLOWS_DIR/ai.yml" << EOF
##############################################################################
# AI Pipeline — 自動生成ファイル
# セットアップ: setup.sh により生成
##############################################################################
name: AI Pipeline

on:
  issues:
    types: [labeled]

  workflow_dispatch:
    inputs:
      instruction:
        description: '何を実装しますか？（自然言語で）'
        required: true
        type: string
      issue_number:
        description: '関連Issue番号（任意）'
        required: false
        type: string
        default: ''

jobs:
  ai-pipeline:
    if: |
      github.event_name == 'workflow_dispatch' ||
      (github.event_name == 'issues' && github.event.label.name == 'ai-implement')

    uses: $ORG/ai-workflow/.github/workflows/ai-pipeline.yml@main
    with:
      instruction: >-
        \${{
          github.event_name == 'workflow_dispatch'
          && inputs.instruction
          || format('{0}\n\n{1}', github.event.issue.title, github.event.issue.body)
        }}
      issue_number: >-
        \${{
          github.event_name == 'workflow_dispatch'
          && inputs.issue_number
          || github.event.issue.number
        }}
      base_branch: main
      max_implement_retries: 3
      max_review_retries: 3
    secrets:
      OPENAI_API_KEY: \${{ secrets.OPENAI_API_KEY }}
      ANTHROPIC_API_KEY: \${{ secrets.ANTHROPIC_API_KEY }}
EOF

echo ""
echo "✅ ワークフロー追加完了: $WORKFLOWS_DIR/ai.yml"
echo ""
echo "========================================"
echo "  次のステップ"
echo "========================================"
echo ""
echo "1. GitHub Secrets を設定:"
echo "   リポジトリ → Settings → Secrets and variables → Actions"
echo "   → New repository secret"
echo ""
echo "   OPENAI_API_KEY   : OpenAI APIキー"
echo "   ANTHROPIC_API_KEY: Anthropic APIキー"
echo ""
echo "2. 'ai-implement' ラベルを作成:"
echo "   リポジトリ → Issues → Labels → New label"
echo "   名前: ai-implement"
echo ""
echo "3. 使い方:"
echo "   [自動] Issue を作成して 'ai-implement' ラベルを付ける"
echo "   [手動] Actions タブ → AI Pipeline → Run workflow"
echo ""
echo "4. ai-workflow リポジトリが必要です:"
echo "   https://github.com/$ORG/ai-workflow"
echo "========================================"
