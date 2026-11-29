"""自律型ラボ検証(AI が障害を見つけて直し、決まった手順で判定する)。

  python3 -m tools.autolab.orchestrator --list
  python3 -m tools.autolab.orchestrator ospf-area-mismatch --agent ai
  python3 -m tools.autolab.mcp_server            # 外の AI(MCP クライアント)からラボを操作する

説明は docs/autolab.md。
"""
