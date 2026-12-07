"""Draws 03_architecture_pipeline.png (canonical six-stage pattern with cross-cutting controls)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

C = {"human": ("#BEE3F8", "#2B6CB0"), "sys": ("#B2F5EA", "#2C7A7B"), "ai": ("#E9D8FD", "#6B46C1"), "data": ("#E2E8F0", "#4A5568"),
     "ctl": ("#FED7D7", "#C53030"), "warn": ("#FEEBC8", "#B7791F"), "out": ("#C6F6D5", "#276749")}
fig, ax = plt.subplots(figsize=(14, 6.8)); ax.set_xlim(0, 14); ax.set_ylim(0, 6.8); ax.axis("off")
heads = ["1  INTAKE", "2  RULES\nRETRIEVAL", "3  AI-ASSISTED\nPROCESSING", "4  CHECKING", "5  HUMAN REVIEW\n/ ESCALATION", "6  RESULT\nPRODUCTION"]
LW, BW = 2.2, 1.98
def lx(i): return 0.1 + i * 2.3
for i, t in enumerate(heads):
    ax.add_patch(FancyBboxPatch((lx(i), 1.8), LW, 4.75, boxstyle="round,pad=0.02,rounding_size=0.1", fc="#F7FAFC", ec="#A0AEC0", lw=1))
    ax.text(lx(i) + LW / 2, 6.1, t, ha="center", va="center", fontsize=11, fontweight="bold", color="#2D3748")
P = {}
def box(key, col, y, label, kind, h=0.95):
    x = lx(col) + (LW - BW) / 2
    fc, ec = C[kind]
    ax.add_patch(FancyBboxPatch((x, y), BW, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.4))
    ax.text(x + BW / 2, y + h / 2, label, ha="center", va="center", fontsize=9.6, color="#1A202C")
    P[key] = (x, y, BW, h)
def pt(k, s, f=0.5):
    x, y, w, h = P[k]
    return {"r": (x + w, y + h * f), "l": (x, y + h * f), "t": (x + w * f, y + h), "b": (x + w * f, y)}[s]
def arrow(a, sa, b, sb, color="#4A5568", ls="-", fa=0.5, fb=0.5):
    ax.add_patch(FancyArrowPatch(pt(a, sa, fa), pt(b, sb, fb), arrowstyle="-|>", mutation_scale=12, color=color, lw=1.4, linestyle=ls, shrinkA=1, shrinkB=1))
def note(x, y, t, color="#4A5568"): ax.text(x, y, t, fontsize=8.6, color=color, ha="center", va="center", linespacing=1.15)

box("intake", 0, 3.4, "Intake Interface\ntype, regions,\ncontent flags", "human", 1.0)
box("rules", 1, 2.1, "Rules Table\nversioned,\nimmutable", "data")
box("ai", 2, 4.65, "AI Classification\nAssist (suggests)\nREAD-ONLY", "ai", 1.05)
box("eng", 2, 3.35, "Rules Engine\nrequired stages;\nfail-safe = all 3", "sys", 1.1)
box("reg", 3, 3.35, "Asset & Stage\nRegistry", "data", 1.1)
box("gate", 3, 2.0, "Gate Check\nsole writer of\nREADY_TO_LAUNCH", "sys", 0.9)
box("rw", 4, 4.85, "Reviewer Workspace\nCompleted or\nRejected", "human", 0.95)
box("ov", 4, 3.4, "Override Console\nDirector only,\nwritten reason", "ctl", 0.95)
box("esc", 4, 1.95, "Notification &\nEscalation\n(blocked, 48h)", "warn", 0.7)
box("res", 5, 2.4, "Launch-readiness\nresult + tracker\nstatus sync", "out", 0.9)
box("dash", 5, 3.9, "Ops Dashboard\naudit view +\nchain verify", "out", 0.9)

arrow("intake", "r", "eng", "l", fa=0.5, fb=0.5); note(3.2, 4.15, "attributes (human-entered)")
arrow("intake", "t", "ai", "l", "#6B46C1", "--"); note(2.2, 5.35, "asset copy (optional)", "#6B46C1")
arrow("ai", "b", "eng", "t", "#6B46C1", "--"); note(5.25, 4.47, "suggestion", "#6B46C1")
arrow("rules", "r", "eng", "b", fb=0.2); note(5.85, 2.9, "version N")
arrow("eng", "r", "reg", "l"); note(7.12, 4.05, "stages", "#4A5568")
arrow("rw", "b", "reg", "r", fa=0.3, fb=0.85); note(9.35, 4.55, "decisions")
arrow("reg", "b", "gate", "t")
arrow("ov", "l", "gate", "t", "#C53030", fa=0.3, fb=0.9); note(8.55, 3.2, "override", "#C53030")
arrow("gate", "r", "esc", "l", "#B7791F", fa=0.2, fb=0.6)
arrow("gate", "r", "res", "l", "#276749", fa=0.9, fb=0.9); note(10.35, 3.12, "ready / not ready", "#276749")

for y, t in ((1.05, "Identity & Access Control: authenticate, then authorize EVERY write action (role to action, role to stage)"),
             (0.3, "Audit Log Store: append-only and hash-chained. every change, denial, alert and override")):
    ax.add_patch(FancyBboxPatch((0.1, y), 13.5, 0.55, boxstyle="round,pad=0.02,rounding_size=0.08", fc="#2D3748", ec="#1A202C"))
    ax.text(6.85, y + 0.275, t, ha="center", va="center", color="white", fontsize=10.5)
ax.text(0.1, 6.65, "Cross-cutting controls sit under all six stages.", fontsize=9, color="#4A5568", va="center", style="italic")
ax.text(13.6, 6.65, "blue = human-facing   teal = system logic   purple = AI (advisory only)   red = human authority   grey = data", fontsize=8.6, color="#4A5568", ha="right", va="center")
plt.savefig("03_architecture_pipeline.png", dpi=190, bbox_inches="tight", facecolor="white")
