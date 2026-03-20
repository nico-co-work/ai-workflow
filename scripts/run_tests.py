#!/usr/bin/env python3
"""
テストフレームワークを自動検出して実行するスクリプト。
結果は test_output.txt に保存される。
終了コード: 0=成功, 1=失敗, 2=テストなし
"""
import os
import sys
import json
import subprocess
from pathlib import Path


def detect_test_command() -> list[str] | None:
    """リポジトリのテストコマンドを自動検出"""

    # Node.js / npm
    if Path("package.json").exists():
        with open("package.json") as f:
            pkg = json.load(f)
        scripts = pkg.get("scripts", {})
        if "test" in scripts:
            # CI フラグ付きで実行（インタラクティブウォッチモードを回避）
            return ["npm", "test", "--", "--passWithNoTests", "--watchAll=false"]

    # Python - pytest
    if any(Path(f).exists() for f in ["pytest.ini", "pyproject.toml", "setup.cfg", "setup.py"]):
        return ["python", "-m", "pytest", "-v", "--tb=short", "--no-header"]

    # Python - unittest (pytest がなければ)
    if list(Path(".").glob("test_*.py")) or list(Path(".").glob("**/test_*.py")):
        return ["python", "-m", "pytest", "-v", "--tb=short"]

    # Go
    if Path("go.mod").exists():
        return ["go", "test", "-v", "./..."]

    # Rust
    if Path("Cargo.toml").exists():
        return ["cargo", "test"]

    # Ruby
    if Path("Gemfile").exists():
        if Path("spec").exists():
            return ["bundle", "exec", "rspec"]
        return ["bundle", "exec", "rake", "test"]

    # Makefile の test ターゲット
    if Path("Makefile").exists():
        result = subprocess.run(
            ["grep", "-q", r"^test:", "Makefile"],
            capture_output=True
        )
        if result.returncode == 0:
            return ["make", "test"]

    return None


def install_dependencies():
    """依存関係をインストール（ベストエフォート）"""
    if Path("package.json").exists():
        print("npm ci でパッケージをインストール中...")
        subprocess.run(["npm", "ci", "--if-present"], capture_output=True)

    elif Path("requirements.txt").exists():
        print("pip で依存関係をインストール中...")
        subprocess.run(
            ["pip", "install", "-r", "requirements.txt", "-q"],
            capture_output=True
        )

    elif Path("Gemfile").exists():
        subprocess.run(["bundle", "install", "--quiet"], capture_output=True)


def main():
    # 依存関係インストール
    install_dependencies()

    # テストコマンド検出
    cmd = detect_test_command()

    if not cmd:
        msg = "テストフレームワークが検出されませんでした。テストをスキップします。"
        print(msg)
        Path("test_output.txt").write_text(msg)
        sys.exit(2)  # テストなし = スキップ扱い

    print(f"テスト実行: {' '.join(cmd)}")
    print("-" * 60)

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=300,
        env={**os.environ, "CI": "true", "FORCE_COLOR": "0"}
    )

    # 標準出力に表示
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print("STDERR:", result.stderr)

    print("-" * 60)
    status = "PASSED" if result.returncode == 0 else "FAILED"
    print(f"テスト結果: {status} (exit code: {result.returncode})")

    # test_output.txt に保存（Claude のフィードバック用）
    output = (
        f"コマンド: {' '.join(cmd)}\n"
        f"結果: {status}\n"
        f"終了コード: {result.returncode}\n\n"
        f"=== STDOUT ===\n{result.stdout}\n"
        f"=== STDERR ===\n{result.stderr}"
    )
    Path("test_output.txt").write_text(output)

    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
