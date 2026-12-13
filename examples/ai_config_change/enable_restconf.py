"""準備: ニルヴァーナの擬似 Catalyst で RESTCONF を有効にする(最初に1回だけ)。

実機と同じく `ip http secure-server` と `restconf` の2行が要る。
CLI はニルヴァーナの /api/cli で送る(SSH で打つのと同じ扱い)。

使い方:
  python enable_restconf.py              # device_id=catalyst
  python enable_restconf.py --device cat1
"""

import argparse

import nirvana_api as api


def main():
    p = argparse.ArgumentParser(description="擬似 Catalyst で RESTCONF を有効にする")
    p.add_argument("--device", default="catalyst", help="ニルヴァーナの device_id(既定: catalyst)")
    args = p.parse_args()

    for cmd in ["enable", "configure terminal", "ip http secure-server", "restconf", "end"]:
        api.cli(args.device, cmd)
    print(api.cli(args.device, "show running-config | include restconf|ip http"))
    print(f"{args.device} で RESTCONF を有効にしました。")


if __name__ == "__main__":
    main()
