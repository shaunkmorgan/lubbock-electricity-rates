import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import textwrap

def make_chart(ranges,zips,stamp,path):
    fig,ax=plt.subplots(figsize=(10,10),dpi=108)
    fig.patch.set_facecolor('#f3f7fa'); ax.set_facecolor('#f3f7fa')
    fig.subplots_adjust(left=.12,right=.93,bottom=.23,top=.61)
    fig.text(.08,.94,'LUBBOCK POWER BROKER',fontsize=19,fontweight='bold',color='#166b70')
    fig.text(.08,.865,'Electricity market watch',fontsize=30,fontweight='bold',color='#173047')
    fig.text(.08,.81,f'{stamp:%B %d, %Y}  |  1,000 kWh/month',fontsize=16,color='#173047')
    fig.text(.08,.765,textwrap.fill('ZIP: '+', '.join(zips),width=68),fontsize=14,color='#173047',va='top',linespacing=1.4)
    lows=[float(lo) for lo,hi in ranges.values()]; highs=[float(hi) for lo,hi in ranges.values()]
    bars=ax.bar([f'{t} mo' for t in ranges],lows,color='#166b70',width=.56)
    ax.bar([f'{t} mo' for t in ranges],[hi-lo for lo,hi in zip(lows,highs)],bottom=lows,color='#9cc7c7',width=.56)
    ax.set_ylim(0,max(highs)*1.28); ax.set_ylabel('¢ per kWh',fontsize=14); ax.tick_params(labelsize=15,length=0)
    for b,lo,hi in zip(bars,lows,highs):
        ax.text(b.get_x()+b.get_width()/2,hi+max(highs)*.035,f'{lo:.1f}¢' if lo==hi else f'{lo:.1f}–{hi:.1f}¢',ha='center',fontsize=15,fontweight='bold',color='#173047')
    ax.grid(axis='y',alpha=.18); ax.set_axisbelow(True)
    for s in ax.spines.values(): s.set_visible(False)
    fig.text(.08,.155,'Lowest listed fixed rates; ranges reflect ZIP differences.',fontsize=14,color='#173047')
    fig.text(.08,.105,'Rates and availability can change. Check your ZIP and EFL.',fontsize=13,color='#173047')
    fig.text(.08,.055,'energyego.co/br/lubbockpowerbroker',fontsize=15,fontweight='bold',color='#166b70')
    fig.savefig(path); plt.close(fig)
