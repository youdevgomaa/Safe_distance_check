"""Draws docs/architecture.png (run inside node0: python docs/make_architecture.py)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

BLUE, GREEN, GREY, DARK = "#dbeafe", "#dcfce7", "#f1f5f9", "#0f172a"


def box(ax, x, y, w, h, title, lines, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15",
                                facecolor=color, edgecolor=DARK, linewidth=1.2))
    ax.text(x + w / 2, y + h - 0.32, title, ha="center", va="top", fontsize=11, weight="bold", color=DARK)
    ax.text(x + w / 2, y + h - 0.85, "\n".join(lines), ha="center", va="top", fontsize=8.5, color=DARK)


def arrow(ax, start, end, text, offset=(0, 0.18)):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14, linewidth=1.3, color=DARK))
    ax.text((start[0] + end[0]) / 2 + offset[0], (start[1] + end[1]) / 2 + offset[1], text,
            ha="center", fontsize=8, color=DARK)


fig, ax = plt.subplots(figsize=(12, 6.6))
ax.set_xlim(0, 12); ax.set_ylim(0, 6.6); ax.axis("off")
ax.text(6, 6.4, "Car safe-distance check on a 3-node Ray cluster (Docker)", ha="center",
        fontsize=14, weight="bold", color=DARK)

box(ax, 0.2, 3.3, 2.2, 1.9, "User", ["browser (website)", "or make run / test / bench"], GREY)
box(ax, 3.2, 2.7, 3.6, 3.0, "node0  (Ray head)", [
    "Flask website :8000",
    "driver: read photos, plan_tasks()",
    "small photo -> 1 task",
    "big photo -> strips + halo + whole pass",
    "ray.put(photo)  ->  tasks round-robin",
    "merge pieces -> same lane -> gap < 1 m ?"], BLUE)
for i, (name, y) in enumerate((("node0", 4.4), ("node1", 2.55), ("node2", 0.7))):
    box(ax, 8.1, y, 3.6, 1.6, f"{name}: 2 workers", ["Ray actor CarDetector x 2 (1 CPU each)",
                                                  "YOLOv8s-OBB loaded once",
                                                  "detect(strip) -> rotated boxes"], GREEN)
    arrow(ax, (6.8, 4.2 - i * 0.6), (8.1, y + 0.8), "")
    arrow(ax, (8.1, y + 0.45), (6.8, 3.9 - i * 0.6), "")
ax.text(7.45, 2.35, "tasks ->\n(photo ref\n+ strip)", ha="center", fontsize=8, color=DARK)
ax.text(7.45, 0.75, "<- vehicles\n(corners,\ntype)", ha="center", fontsize=8, color=DARK)
arrow(ax, (2.4, 4.6), (3.2, 4.6), "photos")
arrow(ax, (3.2, 3.6), (2.4, 3.6), "result", (0, -0.3))
ax.text(6, 0.15, "All 3 nodes are Docker containers on one network (clusternet); the repo is mounted at /app in every node.",
        ha="center", fontsize=8.5, style="italic", color=DARK)
plt.tight_layout()
plt.savefig("docs/architecture.png", dpi=150)
print("saved docs/architecture.png")
