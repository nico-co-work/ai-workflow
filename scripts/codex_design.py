#!/usr/bin/env python3
"""
Codex (GPT-4o) でデザインドキュメントを生成するスクリプト
"""
import os
import sys
import subprocess
import argparse
from pathlib import Path
from openai import OpenAI


def get_repo_structure() -> str:
    """リポジトリのファイル構造を取得"""
    try:
        result = subprocess.run(
            ["find", ".", "-type", "f",
             "-not", "-path", "./.git/*",
             "-not", "-path", "./node_modules/*",
             "-not", "-path", "./.ai-pipeline-scripts/*",
             "-not", "-path", "./dist/*",
             "-not", "-path", "./__pycache__/*"],
            capture_output=True, text=True
        )
        lines = result.stdout.strip().split("\n")[:100]  # 最大100ファイル
        return "\n".join(lines)
    except Exception:
        return "（リポジトリ構造の取得に失敗）"


def get_existing_code() -> str:
    """主要なソースコードの概要を取得"""
    snippets = []
    for ext in ["*.py", "*.ts", "*.tsx", "*.js", "*.go", "*.rs"]:
        result = subprocess.run(
            ["find", ".", "-name", ext,
             "-not", "-path", "./.git/*",
             "-not", "-path", "./node_modules/*"],
            capture_output=True, text=True
        )
        files = result.stdout.strip().split("\n")
        for f in files[:5]:  # 各言語最大5ファイル
            if f and Path(f).exists():
                try:
                    content = Path(f).read_text()[:500]
                    snippets.append(f"### {f}\n```\n{content}\n```")
                except Exception:
                    pass
    return "\n\n".join(snippets[:10]) if snippets else "（既存コードなし）"


def generate_design(instruction: str) -> str:
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    repo_structure = get_repo_structure()
    existing_code = get_existing_code()

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": """あなたはシニアソフトウェアアーキテクトです。
実装指示をもとに、詳細なデザインドキュメントをMarkdown形式で作成してください。

以下のセクションを含めること：
## 概要
実装する機能の概要

## 技術方針
- 使用する技術・ライブラリ
- アーキテクチャの判断理由

## 実装ファイル一覧
作成・変更するファイルと、各ファイルの役割

## 実装ステップ
順序立てた実装手順（Claude が実装しやすい粒度で）

## テストシナリオ
- 正常系テストケース
- 異常系テストケース
- エッジケース

## 注意事項
セキュリティ、パフォーマンス、その他の考慮点"""
            },
            {
                "role": "user",
                "content": f"""## 実装指示
{instruction}

## リポジトリ構造
{repo_structure}

## 既存コードのサンプル
{existing_code}

上記をもとに、詳細なデザインドキュメントを作成してください。"""
            }
        ],
        temperature=0.3,
    )

    return response.choices[0].message.content


def main():
    parser = argparse.ArgumentParser(description="Codex でデザインドキュメントを生成")
    parser.add_argument("--instruction", required=True, help="実装指示")
    parser.add_argument("--output", default="design.md", help="出力ファイルパス")
    args = parser.parse_args()

    print(f"Codex (GPT-4o) でデザインドキュメントを生成中...")
    design = generate_design(args.instruction)

    Path(args.output).write_text(design)
    print(f"デザインドキュメントを {args.output} に保存しました")
    print(f"\n--- デザインドキュメント（先頭500文字） ---")
    print(design[:500])


if __name__ == "__main__":
    main()
