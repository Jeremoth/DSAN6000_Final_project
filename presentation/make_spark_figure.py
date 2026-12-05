"""Slide-sized before/after figure (presentation/img/spark_before_after.png). Run from the repo root: uv run presentation/make_spark_figure.py"""
import matplotlib.pyplot as plt, pandas as pd
R="spark/results/"
opt=pd.read_csv(R+"optimized.csv").set_index("label"); utc=pd.read_csv(R+"pipeline_utc.csv").set_index("label")
bm=pd.read_csv(R+"benchmarks.csv").set_index("label")
plt.rcParams.update({"font.size":17,"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False})
G,B,INK="#A3ADB8","#3B6EA8","#14213D"
fig,(a,b)=plt.subplots(1,2,figsize=(14.2,5.6))
sc=["x1","x10","x100","x1000"]; lab=["×1\n4.5K","×10\n45K","×100\n451K","×1000\n4.5M"]
base=[utc.loc[f"utc_{s}","total_s"] for s in sc[:3]]+[opt.loc["base_x1000","total_s"]]
new=[opt.loc[f"opt_{s}","total_s"] for s in sc]; w=.38
a.bar([i-w/2 for i in range(4)],base,w,color=G,label="before"); a.bar([i+w/2 for i in range(4)],new,w,color=B,label="after")
for i,(o,n) in enumerate(zip(base,new)): a.text(i+w/2,n+5,f"{o/n:.1f}×",ha="center",fontsize=16,color=INK,fontweight="bold")
a.set_xticks(range(4),lab); a.set_ylabel("seconds (6 cores)"); a.set_title("Runtime by data size (visits)",loc="left",color=INK)
a.legend(frameon=False,loc="upper left")
cores=[2,4,6]; bb=[bm.loc[f"strong_x1000_w{k}","total_s"] for k in (1,2,3)]
oo=[opt.loc["opt_x1000_c2","total_s"],opt.loc["opt_x1000_c4","total_s"],opt.loc["opt_x1000","total_s"]]
b.plot(cores,bb,"o-",color=G,lw=3,ms=9,label="before"); b.plot(cores,oo,"o-",color=B,lw=3,ms=9,label="after")
for c,v in zip(cores,bb): b.text(c,v+10,f"{v:.0f}",ha="center",color="#5A6573",fontsize=15)
for c,v in zip(cores,oo): b.text(c,v-24,f"{v:.0f}",ha="center",color=B,fontsize=15,fontweight="bold")
b.set_xticks(cores); b.set_xlabel("executor cores"); b.set_ylim(150,410); b.set_ylabel("seconds at ×1000")
b.set_title("×1000 (11 GB) by cores",loc="left",color=INK); b.legend(frameon=False,loc="upper right")
fig.tight_layout(w_pad=4); fig.savefig("presentation/img/spark_before_after.png",dpi=150,facecolor="white")
