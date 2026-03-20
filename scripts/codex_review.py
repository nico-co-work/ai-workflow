#!/usr/bin/env python3
"""
Codex (GPT-4o) でコード差分をレビューするスクリプト。
承認 → exit 0, 問題あり → exit 1
"""
import os
import sys
import json
import subprocess
import argparse
from pathlib import Path
from openai import OpenAI


def get_diff(base_branch: str = "main") -> str:
    """git diff を取得（ベースブランチとの差分）"""
    # origin/main との差分を試みる
    for cmd in [
        ["git", "diff", f"origin/{base_branch}...HEAD"],
        ["git", "diff", f"{base_branch}...HEAD"],
        ["git", "diff", "HEAD~1", "HEAD"],
    ]:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.stdout.strip():
            return result.stdout

    return ""


def review_code(diff: str, design: str) -> dict:
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    # diff が大きすぎる場合は切り詰め
    diff_truncated = diff[:10000]
    if len(diff) > 10000:
        diff_truncated += f"\n\n... (差分が長いため {len(diff) - 10000} 文字省略)"

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": """あなたはシニアコードレビュアーです。
コードの変更点をレビューし、以下のJSON形式で回答してください：

{
  "approved": true または false,
  "severity": "none" | "minor" | "major" | "critical",
  "issues": ["問題点のリスト（承認する場合は空配列）"],
  "fix_instructions": "Claudeへの修正指示（問題がある場合のみ）",
  "suggestions": ["改善提案（任意）"],
  "summary": "レビュー総評（日本語、2〜3文）"
}

判定基準：
- approved: false → severity が major または critical の場合
- bugs, セキュリティホール, デザインの逸脱 → major/critical
- スタイル, 軽微な改善 → minor（承認可）
- 問題なし → none（承認）"""
            },
            {
                "role": "user",
                "content": f"""## デザインドキュメント
{design[:3000]}

## コード変更（git diff）
```diff
{diff_truncated}
```

このコード変更をレビューしてください。"""
            }
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )

    return json.loads(response.choices[0].message.content)


def main():
    parser = argparse.ArgumentParser(description="Codex でコードレビュー")
    parser.add_argument("--design", default="design.md", help="デザインドキュメントのパス")
    parser.add_argument("--base-branch", default="main", help="ベースブランチ名")
    parser.add_argument("--output", default="review_result.json", help="結果JSONのパス")
    args = parser.parse_args()

    print("Codex (GPT-4o) でコードレビュー中...")

    design = Path(args.design).read_text() if Path(args.design).exists() else ""
    diff = get_diff(args.base_branch)

    if not diff:
        print("警告: 差分が見つかりませんでした")
        result = {
            "approved": True,
            "severity": "none",
            "issues": [],
            "fix_instructions": "",
            "suggestions": [],
            "summary": "差分なし。レビュースキップ。"
        }
    else:
        result = review_code(diff, design)

    # 結果を保存
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2))

    # 結果を表示
    print(f"\n{'='*50}")
    print(f"レビュー結果: {'✅ 承認' if result.get('approved') else '❌ 要修正'}")
    print(f"重要度: {result.get('severity', 'unknown')}")
    print(f"総評: {result.get('summary', '')}")
    if result.get("issues"):
        print("\n問題点:")
        for issue in result["issues"]:
            print(f"  - {issue}")
    print('='*50)

    # 承認 → exit 0, 否認 → exit 1
    sys.exit(0 if result.get("approved", False) else 1)


if __name__ == "__main__":
    main()
