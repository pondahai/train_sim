"""dh.json:向 Overpass 查淡海輕軌綠山線兩個方向的折線,擬合成切線連續的直線與圓弧,並取車站座標。

用法: python tools/scene_gen/dh_fit.py [已下載的 Overpass JSON]
先依航向變化切段,各段獨立擬合,再逐步收緊銜接條件;直接整條擬合會因誤差累積而不收斂。
線形改變後要重跑 dh.py。資料: © OpenStreetMap contributors (ODbL)
"""
import json
import math
import os
import sys
import urllib.parse
import urllib.request

import numpy as np
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial import cKDTree

SP = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(SP))
from osm_buildings import latlon_to_en

RELATIONS = {"out": 9154523, "in": 9154524}      # 紅樹林往崁頂、崁頂往紅樹林
PENALTY = 0.0008                                 # 每多切一段的代價,越小段數越多
QUERY = ("[out:json][timeout:90];(node[railway=station](25.150,121.405,25.215,121.470);"
         "relation(id:9154523,9154524););out body geom;")


def world(lat, lon):
    east, north = latlon_to_en(lat, lon, 25.1343073, 121.4965158)
    return 2177.5 - east, 7577.7 + north


def polyline(relation):
    points = []
    for m in relation["members"]:
        if m["type"] != "way" or "geometry" not in m or m["role"].startswith("platform"):
            continue
        part = [world(p["lat"], p["lon"]) for p in m["geometry"]]
        if points and math.dist(points[-1], part[-1]) < math.dist(points[-1], part[0]):
            part.reverse()
        points += part
    points = np.array(points)
    return points[np.r_[True, np.hypot(*np.diff(points, axis=0).T) > 0.05]]


def cuts(P,pen,step=5.):
    S=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))];q=np.arange(0,S[-1]+1e-6,step);C=np.c_[np.interp(q,S,P[:,0]),np.interp(q,S,P[:,1])]
    d=np.diff(C,axis=0);h=np.unwrap(np.arctan2(d[:,1],d[:,0]));k=np.ones(5)/5;h=np.convolve(np.pad(h,2,'edge'),k,'valid');n=len(h);x=(np.arange(n)+.5)*step
    c=lambda a:np.r_[0,np.cumsum(a)]
    sx,sy,sxx,sxy,syy=c(x),c(h),c(x*x),c(x*h),c(h*h);B=np.full(n+1,np.inf);B[0]=0;pv=np.zeros(n+1,int);mn=4
    for j in range(mn,n+1):
        i=np.arange(0,j-mn+1);m=j-i;X,Y=sx[j]-sx[i],sy[j]-sy[i];a=sxx[j]-sxx[i]-X*X/m;b=sxy[j]-sxy[i]-X*Y/m;e=syy[j]-syy[i]-Y*Y/m-b*b/np.maximum(a,1e-9)
        t=B[i]+np.maximum(e,0)+pen;g=t.argmin();B[j]=t[g];pv[j]=i[g]
    c_=[n]
    while c_[-1]: c_.append(pv[c_[-1]])
    c_=c_[::-1];E=np.array(c_)*step;E[-1]=S[-1];K=[np.polyfit(x[a:b],h[a:b],1)[0] for a,b in zip(c_,c_[1:])]
    H=[np.polyval(np.polyfit(x[a:b],h[a:b],1),a*step) for a,b in zip(c_,c_[1:])];return S,E,np.array(K),np.array(H)
def pos(x,y,h,k,t): u=t*k/2;r=t*np.sinc(u/np.pi);return x+r*np.cos(h+u),y+r*np.sin(h+u)
def fit(P,pen):
    S,E,K,H=cuts(P,pen);N=len(K);f=np.arange(0,S[-1],2.5);F=np.c_[np.interp(f,S,P[:,0]),np.interp(f,S,P[:,1])];I=np.clip(np.searchsorted(E,f,'right')-1,0,N-1);dS=np.diff(E)
    p=np.c_[np.interp(E[:-1],S,P[:,0]),np.interp(E[:-1],S,P[:,1]),H*100,dS,K*1e4].ravel()     # 每段 x,y,航向,長,曲率
    nd=len(f);J=lil_matrix((2*nd+3*(N-1)+N,5*N),dtype=int)
    for c in range(5): J[np.arange(nd),5*I+c]=1;J[nd+np.arange(nd),5*I+c]=1
    for a in range(N-1): J[2*nd+3*a:2*nd+3*a+3,5*a:5*a+10]=1
    for a in range(N): J[2*nd+3*(N-1)+a,5*a+3]=1
    def res(p,w):
        q=p.reshape(N,5);x,y,h,L,k=q[:,0],q[:,1],q[:,2]/100,q[:,3],q[:,4]/1e4
        X,Y=pos(x[I],y[I],h[I],k[I],(f-E[I])*(L/dS)[I]);ex,ey=pos(x,y,h,k,L);g=np.c_[ex[:-1]-x[1:],ey[:-1]-y[1:],((h+k*L)[:-1]-h[1:])*100].ravel()
        return np.r_[X-F[:,0],Y-F[:,1],g*w,(L-dS)*.03]
    for w in(.3,3,30,1000): p=least_squares(res,p,args=(w,),jac_sparsity=J.tocsr(),x_scale='jac',max_nfev=60,method='trf').x
    q=p.reshape(N,5);L,k=q[:,3],q[:,4]/1e4;x,y,h=q[0,0],q[0,1],q[0,2]/100;st=(x,y,h);A=[]
    for a in range(N):
        t=np.arange(0,L[a],1.);X,Y=pos(x,y,h,k[a],t);A.append(np.c_[X,Y]);x,y=pos(x,y,h,k[a],L[a]);h+=k[a]*L[a]
    A=np.vstack(A+[[(x,y)]]);return st,L,k,cKDTree(A).query(P)[0],S,cKDTree(A).query(F)[0]


def main():
    if len(sys.argv) > 1:
        data = json.load(open(sys.argv[1], encoding="utf-8"))
    else:
        request = urllib.request.Request("https://overpass-api.de/api/interpreter", headers={"User-Agent": "osm-query-script"},
                                         data=urllib.parse.urlencode({"data": QUERY}).encode())
        data = json.load(urllib.request.urlopen(request, timeout=120))
    result = {"source": "© OpenStreetMap contributors (ODbL);out=紅樹林往崁頂、in=崁頂往紅樹林,由 OSM 折線擬合成 [長度, 曲率]"}
    for way, number in RELATIONS.items():
        line = polyline(next(e for e in data["elements"] if e["type"] == "relation" and e["id"] == number))
        start, lengths, bends, error, chain, _ = fit(line, PENALTY)
        print(way, "段", len(lengths), "長 %.1f 原 %.1f" % (lengths.sum(), chain[-1]), "偏差 中位 %.2f 最大 %.2f" % (np.median(error), error.max()))
        result[way] = {"start": [round(float(start[0]), 4), round(float(start[1]), 4), round(float(start[2]), 8)],
                       "seg": [[round(float(a), 3), round(float(b), 9)] for a, b in zip(lengths, bends)]}
    stations = [(e["tags"]["ref"], e["tags"]["name"], *(round(v, 1) for v in world(e["lat"], e["lon"])))
                for e in data["elements"] if e["type"] == "node" and e.get("tags", {}).get("railway") == "station"
                and e["tags"].get("ref", "")[:1] == "V" and int(e["tags"]["ref"][1:]) <= 11]
    result["stations"] = sorted(stations)
    with open(SP + "/dh.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
