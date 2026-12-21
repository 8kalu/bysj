"""从论文实验的 JSON 生成可插入正文的矢量图。绘图依赖 matplotlib。"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--replay", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--font", type=Path, help="支持简体中文的字体文件")
    args = parser.parse_args()

    main_result = json.loads(args.comparison.read_text(encoding="utf-8"))["summary"]
    replay = json.loads(args.replay.read_text(encoding="utf-8"))["summary"]
    if args.font:
        font_manager.fontManager.addfont(str(args.font))
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=args.font).get_name()
    plt.rcParams.update({"pdf.fonttype": 3, "axes.labelcolor": "#20344a", "text.color": "#20344a",
                         "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
                         "grid.color": "#dfe7f0", "axes.unicode_minus": False, "font.size": 10})
    colors = ("#53738f", "#2585a3", "#13634e")
    fig, (left, right) = plt.subplots(1, 2, figsize=(9, 3.65), gridspec_kw={"width_ratios": [2.1, 1]})
    groups = (("model", "无检索"), ("rag", "仅 RAG"), ("rag_tools", "RAG + 工具"))
    kinds = ("doc", "business", "oob")
    for i, ((key, label), color) in enumerate(zip(groups, colors)):
        counts = [main_result[key]["byKind"][kind]["passed"] for kind in kinds]
        bars = left.bar([j + 0.23*(i-1) for j in range(3)], counts, 0.21, label=label, color=color)
        left.bar_label(bars, padding=3, fontsize=8, color=color)
    left.set_xticks(range(3), ("文档与引用", "业务问答", "库外拒答"))
    left.set_title("三组模型对照", loc="left", pad=16, fontweight="bold")
    left.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncols=3, frameon=False, fontsize=9)
    bars = right.bar(
        ["混合证据", "仅 ERP 证据"],
        [main_result["rag_tools"]["byKind"]["business"]["passed"], replay["rag_tools"]["byKind"]["business"]["passed"]],
        width=0.52, color=(colors[1], colors[2]),
    )
    right.bar_label(bars, padding=3, fontsize=10)
    right.set_title("业务题来源复验", loc="left", pad=16, fontweight="bold")
    for axis in (left, right):
        axis.set_ylim(0, 6.7)
        axis.set_yticks(range(0, 7, 2))
        axis.set_ylabel("通过题数（每类 6 题）")
        axis.grid(axis="y")
        axis.spines["left"].set_color("#aab9c8")
        axis.spines["bottom"].set_color("#aab9c8")
    fig.tight_layout(rect=(0, 0.03, 1, 1), w_pad=3)
    fig.savefig(args.out, bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)


if __name__ == "__main__":
    main()
