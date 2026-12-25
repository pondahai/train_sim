import subprocess,sys
exec(open(__file__.replace('vw.py','sc.py'),encoding='utf-8').read())
S0={'零':0,'復興崗':1180,'忠義':2630,'關渡':3495,'竹圍':5595,'紅樹林':7450,'淡水':9575}
def w(n,z,lat,y):
    f=F['out'];q=S0[n]+z;i=min(max(np.searchsorted(f[:,6],q)-1,0),len(f)-1);h=f[i,3];r=q-f[i,6];return ['%.1f'%v for v in(f[i,0]+math.cos(h)*r+lat*math.sin(h),y,f[i,2]+math.sin(h)*r-lat*math.cos(h))]
V=eval(sys.argv[2]);a=[]
for n,e,l in V: a+=['--eye']+w(n,*e)+['--look']+w(n,*l)
print(subprocess.run([sys.executable,'tools/scene_cli.py','shot']+a+['--size','620','420','--columns','2',SP+'/'+sys.argv[1]],capture_output=True,text=True,encoding='utf-8',errors='replace').stdout.strip().split('\n')[-1][-60:])
