from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def make_chart(rates,stamp,path):
    fig,ax=plt.subplots(figsize=(10,10),dpi=108)
    fig.patch.set_facecolor('#f3f7fa'); ax.set_facecolor('#f3f7fa')
    fig.subplots_adjust(left=.12,right=.93,bottom=.26,top=.70)
    fig.text(.08,.93,'LUBBOCK POWER BROKER',fontsize=19,fontweight='bold',color='#166b70')
    fig.text(.08,.85,'Electricity market watch',fontsize=31,fontweight='bold',color='#173047')
    fig.text(.08,.79,f'{stamp:%B %d, %Y}  |  ZIP 79414  |  1,000 kWh/month',fontsize=16,color='#173047')
    bars=ax.bar([f'{t} mo' for t in rates],list(rates.values()),color='#166b70',width=.56)
    ax.set_ylim(0,max(rates.values())*1.25); ax.set_ylabel('¢ per kWh',fontsize=14); ax.tick_params(labelsize=15,length=0)
    ax.bar_label(bars,labels=[f'{v:.1f}¢' for v in rates.values()],padding=8,fontsize=19,fontweight='bold',color='#173047')
    ax.set_axisbelow(True); ax.grid(axis='y',alpha=.18)
    for s in ax.spines.values(): s.set_visible(False)
    fig.text(.08,.16,'Lowest listed fixed rates through our broker platform.',fontsize=15,color='#173047')
    fig.text(.08,.115,'Rates and availability can change. Check your ZIP and EFL.',fontsize=13,color='#173047')
    fig.text(.08,.06,'energyego.co/br/lubbockpowerbroker',fontsize=15,fontweight='bold',color='#166b70')
    fig.savefig(path); plt.close(fig)
