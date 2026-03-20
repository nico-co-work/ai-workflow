#!/usr/bin/env python3
"""
Codex レビュー結果をもとに Claude がコードを修正するスクリプト。
"""
import os
import json
import argparse
from pathlib import Path
import anthropic


TOOLS = [
    {
        "name": "write_file",
        "description": "ファイルを作成または上書きする",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "ファイルパス（リポジトリルートからの相対パス）"},
                "content": {"type": "string", "description": "ファイルの内容"}
            },
            "required": ["path", "content"]
        }
    }
]


def fix_issues(review: dict, design: str) -> dict:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    issues_text = "\n".join(f"- {i}" for i in review.get("issues", []))
    fix_instructions = review.get("fix_instructions", "")
    suggestions_text = "\n".join(f"- {s}" for s in review.get("suggestions", []))

    system = f"""あなたはエキスパートソフトウェアエンジニアです。
コードレビューで指摘された問題を修正してください。

## 元のデザインドキュメント
{design}

## レビューで見つかった問題
{issues_text}

## 修正指示
{fix_instructions}

## 改善提案（できれば対応）
{suggestions_text}

`write_file` ツールを使って、問題のあるファイルを修正してください。
デザインドキュメントの意図から外れないよう注意してください。"""

    messages = [{"role": "user", "content": "レビューの問題点を修正してください。"}]
    fixed_files = []

    while True:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=8096,
            system=system,
            tools=TOOLS,
            messages=messages
        )

        tool_results = []
        for block in response.content:
            if block.type == "tool_use" and block.name == "write_file":
                path = Path(block.input["path"])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(block.input["content"])
                fixed_files.append(str(path))
                print(f"  [fix] {path}")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": f"修正完了: {path}"
                })

        if response.stop_reason == "end_turn" or not tool_results:
            break

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    return {"fixed_files": fixed_files}


def main():
    parser = argparse.ArgumentParser(description="Claude でレビュー問題を修正")
    parser.add_argument("--review", default="review_result.json", help="レビュー結果JSONのパス")
    parser.add_argument("--design", default="design.md", help="デザインドキュメントのパス")
    args = parser.parse_args()

    review = json.loads(Path(args.review).read_text())
    design = Path(args.design).read_text() if Path(args.design).exists() else ""

    print(f"Claude でレビュー問題を修正中...")
    print(f"問題点: {len(review.get('issues', []))} 件")

    result = fix_issues(review, design)

    print(f"\n修正完了: {len(result['fixed_files'])} ファイル修正")
    for f in result["fixed_files"]:
        print(f"  ✓ {f}")


if __name__ == "__main__":
    main()
