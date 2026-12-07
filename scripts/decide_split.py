#!/usr/bin/env python3
"""拆包判据计算器：把 D/S/M（要不要保留为层）与 C/J/D/S（要不要二级拆公共包）
两套判据固化成可复算结论。只给排序建议，不替代人工裁决；S（共享状态机）永远一票否决。

用法：
  python decide_split.py layer --D 1 --S true --M false
  python decide_split.py split \
      --A app,canvas,handler \
      --B app,canvas,commands,snapshots,repository,task \
      --deps-removed true --shared-state false
"""

import argparse
import sys


def yesno(value: str) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y", "t"}


def parse_set(raw: str) -> set:
    return {item.strip() for item in raw.split(",") if item.strip()}


def decide_layer(D: int, S: bool, M: bool) -> dict:
    """保留为独立层 ⟺ D >= 2 且 S 且 !M。"""
    keep = D >= 2 and S and not M
    if keep:
        verdict = "保留为独立层（D≥2 且持有状态机且不能被单一单调能力吸收）"
        action = "维持顶层包，配契约测试与消费守卫"
    elif S and not M:
        verdict = "不是层：持有状态机但消费域单一/过少"
        action = "随业务域归位，做私有适配器/子包（不设顶层包）"
    elif not S or M:
        verdict = "不是层：无跨能力状态机，或可被单调能力吸收"
        action = "拆散并入单调基础能力，或直接删薄壳委托"
    else:
        verdict = "不满足保留条件"
        action = "按 P2 四类拆解归位"
    return {"keep": keep, "verdict": verdict, "action": action,
            "checks": {"D>=2": D >= 2, "S": S, "!M": not M}}


def decide_split(A: set, B: set, deps_removed: bool, shared_state: bool) -> dict:
    """C/J/D/S 四信号。消费者集合直接给出，自动算 Jaccard。"""
    inter = len(A & B)
    union = len(A | B)
    J = inter / union if union else 1.0
    both_multi = len(A) >= 2 and len(B) >= 2
    split_ok = both_multi and J <= 0.33 and deps_removed and not shared_state
    keep_reasons = []
    if J >= 0.6:
        keep_reasons.append("J≥0.6（消费者高度重叠）")
    if shared_state:
        keep_reasons.append("S=true（共享事务/锁/状态机/规范化类型，一票否决）")
    if not both_multi:
        keep_reasons.append("存在仅 1 个消费者的一侧")
    if not deps_removed:
        keep_reasons.append("D 为空（拆开后依赖闭包没有变小）")
    return {
        "J": round(J, 3), "intersection": inter, "union": union,
        "C_A": sorted(A), "C_B": sorted(B),
        "split_public_package": split_ok,
        "verdict": "拆成两个公共包" if split_ok else "保留一包 / 仅做内部子包",
        "reasons": keep_reasons or ["四信号均支持拆分"],
        "checks": {"|A|>=2": len(A) >= 2, "|B|>=2": len(B) >= 2,
                   "J<=0.33": J <= 0.33, "D非空": deps_removed, "!S": not shared_state},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="拆包判据计算器")
    sub = parser.add_subparsers(dest="mode", required=True)

    p_layer = sub.add_parser("layer", help="D/S/M：要不要保留为独立层")
    p_layer.add_argument("--D", type=int, required=True, help="生产 import 它的不同顶层域数")
    p_layer.add_argument("--S", required=True, help="是否持有跨能力状态机 true/false")
    p_layer.add_argument("--M", required=True, help="能否被单一单调能力吸收 true/false")

    p_split = sub.add_parser("split", help="C/J/D/S：要不要二级拆公共包")
    p_split.add_argument("--A", required=True, help="能力 A 的消费者集合，逗号分隔")
    p_split.add_argument("--B", required=True, help="能力 B 的消费者集合，逗号分隔")
    p_split.add_argument("--deps-removed", required=True, help="拆开后是否有依赖从闭包消失 true/false")
    p_split.add_argument("--shared-state", required=True, help="是否共享事务/锁/状态机/规范化类型 true/false")

    args = parser.parse_args()

    if args.mode == "layer":
        r = decide_layer(args.D, yesno(args.S), yesno(args.M))
        print("== D/S/M 层判别 ==")
        print(f"  判据: {r['checks']}")
        print(f"  结论: {r['verdict']}")
        print(f"  动作: {r['action']}")
    else:
        r = decide_split(parse_set(args.A), parse_set(args.B),
                         yesno(args.deps_removed), yesno(args.shared_state))
        print("== C/J/D/S 二级拆判别 ==")
        print(f"  J(A,B) = {r['J']}  (交集 {r['intersection']} / 并集 {r['union']})")
        print(f"  判据: {r['checks']}")
        print(f"  结论: {r['verdict']}")
        for reason in r["reasons"]:
            print(f"    - {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
