#!/usr/bin/env python3
"""exe の再配置の表に、64bit では出てこないはずの 32bit の書きかえが無いか。あれば起動時に命令が壊れる"""
import struct,sys
f=sys.argv[1]; d=open(f,'rb').read(); u=lambda a,o:struct.unpack_from(a,d,o); p=u('<I',60)[0]; n=u('<H',p+6)[0]; so=u('<H',p+20)[0]; o=p+24; fl=u('<H',o+70)[0]
S=[u('<8sIIII',o+so+40*i) for i in range(n)]; r,z=u('<II',o+112+40); q=next(r-s[2]+s[4] for s in S if s[2]<=r<s[2]+max(s[1],s[3])); e=q+z; c={}
while q<e:
    g,k=u('<II',q)
    for x in u('<%dH'%((k-8)//2),q+8): c[x>>12]=c.get(x>>12,0)+1
    q+=k
ok=c.get(10,0)>0 and not set(c)-{0,10} and fl&0x160==0x160; print('合格' if ok else 'だめ',f,'種類ごとの数',c,'守りの印',hex(fl)); sys.exit(not ok)
