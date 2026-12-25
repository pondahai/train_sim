import json,sys;SP=sys.argv[1];N=json.load(open(SP+'/cmd_split.json'));o=N['out'];t=open('scene.txt',encoding='utf-8').read();a='\n'.join(o);assert t.count(a)==1
i=0
while i<len(o):
    if o[i].startswith('import'):
        c=o[i-2];k=i-2
        while o[k-1]==c: k-=1
        if k<i-2: b=o[i-1:i+1];del o[i-1:i+1];o[k+1:k+1]=b;print('移動',b,i-2-k)
    i+=1
open('scene.txt','w',encoding='utf-8',newline='').write(t.replace(a,'\n'.join(o)));json.dump(N,open(SP+'/cmd_split.json','w'))
