#!/usr/bin/env python3
"""
Claude (claude-sonnet-4-6) でデザインドキュメントをもとにコードを実装するスクリプト。
テスト失敗時のエラーフィードバックを受けてリトライにも対応。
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
                "path": {
                    "type": "string",
                    "description": "リポジトリルートからの相対パス（例: src/main.py）"
                },
                "content": {
                    "type": "string",
                    "description": "ファイルの内容"
                }
            },
            "required": ["path", "content"]
        }
    },
    {
        "name": "delete_file",
        "description": "ファイルを削除する",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "削除するファイルのパス"
                }
            },
            "required": ["path"]
        }
    }
]


def apply_tool(name: str, inputs: dict) -> str:
    """ツール呼び出しを実行してファイルシステムに反映"""
    if name == "write_file":
        path = Path(inputs["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(inputs["content"])
        print(f"  [write] {path}")
        return f"ファイルを書き込みました: {path}"

    elif name == "delete_file":
        path = Path(inputs["path"])
        if path.exists():
            path.unlink()
            print(f"  [delete] {path}")
            return f"ファイルを削除しました: {path}"
        return f"ファイルが見つかりません（スキップ）: {path}"

    return f"不明なツール: {name}"


def implement(design: str, error_feedback: str = None) -> dict:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    if error_feedback:
        system = f"""あなたはエキスパートソフトウェアエンジニアです。
以下のデザインドキュメントにしたがって実装し、テスト失敗を修正してください。

## デザインドキュメント
{design}

## テスト失敗の内容（前回の試行）
{error_feedback}

上記のエラーを修正し、テストが通るよう実装してください。
`write_file` ツールを使ってファイルを作成・修正してください。"""
    else:
        system = f"""あなたはエキスパートソフトウェアエンジニアです。
以下のデザインドキュメントにしたがって実装してください。

## デザインドキュメント
{design}

`write_file` ツールを使って必要なファイルをすべて作成してください。
- クリーンで本番品質のコードを書くこと
- テストファイルも必ず作成すること
- 既存ファイルとの整合性を保つこと"""

    messages = [{"role": "user", "content": "デザインドキュメントにしたがって実装してください。"}]
    written_files = []
    deleted_files = []

    while True:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=8096,
            system=system,
            tools=TOOLS,
            messages=messages
        )

        # tool_use ブロックを処理
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result_text = apply_tool(block.name, block.input)
                if block.name == "write_file":
                    written_files.append(block.input["path"])
                elif block.name == "delete_file":
                    deleted_files.append(block.input["path"])
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result_text
                })

        if response.stop_reason == "end_turn" or not tool_results:
            # 最後のテキストメッセージを取得
            summary = next(
                (b.text for b in response.content if hasattr(b, "text") and b.text),
                "実装完了"
            )
            break

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    return {
        "written_files": written_files,
        "deleted_files": deleted_files,
        "summary": summary
    }


def main():
    parser = argparse.ArgumentParser(description="Claude でコードを実装")
    parser.add_argument("--design", default="design.md", help="デザインドキュメントのパス")
    parser.add_argument("--error-feedback", default="", help="前回のテスト失敗内容")
    parser.add_argument("--output-json", default="implement_result.json", help="結果JSONのパス")
    args = parser.parse_args()

    design = Path(args.design).read_text()
    error_feedback = args.error_feedback.strip() if args.error_feedback else None

    if error_feedback:
        print(f"Claude で修正実装中（エラーフィードバックあり）...")
    else:
        print(f"Claude で初回実装中...")

    result = implement(design, error_feedback)

    Path(args.output_json).write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"\n実装完了: {len(result['written_files'])} ファイル作成")
    for f in result["written_files"]:
        print(f"  ✓ {f}")


if __name__ == "__main__":
    main()
