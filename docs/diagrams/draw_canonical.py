"""Draws 03_architecture_pipeline.png: StageGate as the course's Canonical Architecture (6)
'Case and Workflow Intelligence Agentic AI Pipeline'. Bold = canonical element, below = StageGate component."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

C = {"human": ("#BEE3F8", "#2B6CB0"), "sys": ("#B2F5EA", "#2C7A7B"), "ai": ("#E9D8FD", "#6B46C1"), "data": ("#E2E8F0", "#4A5568"),
     "warn": ("#FEEBC8", "#B7791F"), "out": ("#C6F6D5", "#276749")}
fig, ax = plt.subplots(figsize=(14, 7.3)); ax.set_xlim(-0.1, 14); ax.set_ylim(0, 7.3); ax.axis("off")
P = {}
def box(key, x, y, w, h, title, body, kind, n=None):
    fc, ec = C[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.5))
    ax.text(x + w / 2, y + h - 0.2, title, ha="center", va="center", fontsize=10.5, fontweight="bold", color="#1A202C")
    ax.text(x + w / 2, y + (h - 0.4) / 2, body, ha="center", va="center", fontsize=9, color="#2D3748", linespacing=1.25)
    if n:
        ax.add_patch(Circle((x + 0.02, y + h - 0.02), 0.19, fc="#2D3748", ec="white", lw=1.5, zorder=5))
        ax.text(x + 0.02, y + h - 0.02, str(n), ha="center", va="center", color="white", fontsize=9, fontweight="bold", zorder=6)
    P[key] = (x, y, w, h)
def pt(k, s, f=0.5):
    x, y, w, h = P[k]
    return {"r": (x + w, y + h * f), "l": (x, y + h * f), "t": (x + w * f, y + h), "b": (x + w * f, y)}[s]
def arrow(a, sa, b, sb, color="#4A5568", ls="-", fa=0.5, fb=0.5, both=False):
    ax.add_patch(FancyArrowPatch(pt(a, sa, fa), pt(b, sb, fb), arrowstyle="<|-|>" if both else "-|>", mutation_scale=13, color=color, lw=1.5, linestyle=ls, shrinkA=1, shrinkB=1))
def note(x, y, t, color="#4A5568"): ax.text(x, y, t, fontsize=8.6, color=color, ha="center", va="center")

W, H, Y = 1.9, 1.75, 3.0
xs = [0.25 + i * 2.3 for i in range(6)]
box("intake", xs[0], Y, W, H, "Case Intake\nService", "StageGate:\nIntake Interface\ntype, regions, flags", "human", 1)
box("store", xs[1], Y, W, H, "Case Record +\nState Store", "StageGate:\nAsset & Stage\nRegistry (SQLite)", "data", 2)
box("orch", xs[2], Y, W, H, "Workflow\nOrchestrator", "StageGate:\nRules Engine +\nGate Check", "sys", 3)
box("queue", xs[3], Y, W, H, "Task + Queue\nService", "StageGate:\none review task per\nrequired stage, by role", "sys", 4)
box("bench", xs[4], Y, W, H, "Human\nWorkbench", "StageGate: Reviewer\nWorkspace + Director\nOverride Console", "human", 5)
box("out", xs[5], Y, W, H, "Outcome +\nAudit Record", "StageGate:\nAudit Log (hash chain),\nreadiness, override", "out", 6)
box("ai", 4.05, 5.3, 1.85, 0.95, "GenAI (advisory)", "suggests flags;\nhuman confirms", "ai")
box("rules", 6.1, 5.3, 1.85, 0.95, "Rules Table", "versioned,\nimmutable", "data")
box("sla", 2.7, 1.2, 5.3, 0.95, "Deadline + SLA Monitor", "StageGate: escalation sweep, alert when a required\nstage is open 48h or more (configurable)", "warn")
box("trk", 11.4, 1.2, 2.3, 0.95, "External tracker", "status mirror, retried;\nnever changes readiness", "data")

for a, b in (("intake", "store"), ("store", "orch")):
    arrow(a, "r", b, "l", both=(a == "store"))
arrow("orch", "r", "queue", "l"); arrow("queue", "r", "bench", "l", both=True); arrow("bench", "r", "out", "l")
arrow("ai", "b", "orch", "t", "#6B46C1", "--", fb=0.25); arrow("rules", "b", "orch", "t", fb=0.75)
note(4.55, 4.82, "advisory only", "#6B46C1")
arrow("sla", "t", "store", "b", "#B7791F", fa=0.12, fb=0.5); arrow("sla", "t", "queue", "b", "#B7791F", fa=0.9, fb=0.3)
arrow("sla", "r", "bench", "b", "#B7791F", fa=0.5, fb=0.35); note(9.25, 2.0, "alerts: CM + Ops", "#B7791F")
arrow("out", "b", "trk", "t", "#4A5568", "--", fa=0.5, fb=0.55)
ax.text(0.1, 7.05, "Canonical Architecture (6): Case and Workflow Intelligence Agentic AI Pipeline", fontsize=11.5, fontweight="bold", color="#14202E", va="center")
ax.text(0.1, 6.75, "Bold = course element. Numbers 1-6 follow the canonical execution sequence. Humans keep authority at 5.", fontsize=9, color="#4A5568", va="center")
ax.add_patch(FancyBboxPatch((0.1, 0.25), 13.7, 0.5, boxstyle="round,pad=0.02,rounding_size=0.08", fc="#2D3748", ec="#1A202C"))
ax.text(6.95, 0.5, "Identity & Access Control: authenticate, then authorize EVERY write action (role to action, role to stage)", ha="center", va="center", color="white", fontsize=10)
plt.savefig("03_architecture_pipeline.png", dpi=190, bbox_inches="tight", facecolor="white")
