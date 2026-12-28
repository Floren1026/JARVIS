"""Amber orbital display. Geometry is projected from a rotating spherical mesh."""
import math
from functools import lru_cache
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QRadialGradient, QLinearGradient


@lru_cache(maxsize=1)
def lattice():
    # Fibonacci sphere, linked to its nearest neighbours.
    nodes=[]
    for i in range(106):
        y=1-2*(i+.5)/106
        radius=math.sqrt(1-y*y)
        a=i*math.pi*(3-math.sqrt(5))
        nodes.append((radius*math.cos(a),y,radius*math.sin(a)))
    edges=set()
    for i,node in enumerate(nodes):
        for j in sorted(range(len(nodes)),key=lambda j:math.dist(node,nodes[j]))[1:6]:
            edges.add(tuple(sorted((i,j))))
    return nodes,sorted(edges)


def sprite(frame,state):
    image=QImage(320,304,QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    p=QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2,2)
    t=frame*math.tau/1480
    p.translate(80,76+1.5*math.sin(t*17))
    pulse=.5+.5*math.sin(t*(31 if state=="idle" else 71))
    gold="#ffad36"
    accent={"listen":"#57efff","busy":"#ffe794","alert":"#ff7051","speak":"#fff4bc"}.get(state,gold)
    def tint(color,alpha):
        c=QColor(color)
        c.setAlpha(int(alpha))
        return c

    def halo(point,r,stops):
        g=QRadialGradient(point,r)
        for offset,color in stops:
            g.setColorAt(offset,QColor(color))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(point,r,r)

    def ring(r,angle,length,color,weight=1):
        p.setPen(QPen(color,weight))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(-r,-r,2*r,2*r),int(angle*16),int(length*16))

    center=QPointF()
    halo(center,74,[(0,"#ff593317"),(.6,"#ff211c1a"),(.77,"#f009101d"),
                    (.8,"#bf7a440f"),(.89,"#44ff9b23"),(1,"#00ff8c20")])
    # Independent instrument tracks and illuminated index marks.
    ring(56,0,360,QColor("#b68843"),.6)
    for i in range(72):
        p.rotate(5)
        p.setPen(QPen(QColor("#fff4ac" if i%6==0 else "#e69232"),1.5 if i%6==0 else .75))
        p.drawLine(QPointF(0,58),QPointF(0,63 if i%6==0 else 60))
    spin=frame*360/1480
    for i in range(4):
        base=i*90+spin*(29 if state=="busy" else 5)
        ring(65,base,56,QColor("#6b411a"),2.5)
        ring(65,base,56,tint(accent,210),1.25)
        ring(65,base+59,5,QColor("#fff5bd"),2)
        ring(52,i*90-spin*9,38,QColor("#ffbf50"),1.6)
        ring(50,i*90-spin*9+16,45,QColor("#a8591c"),.8)
    if state=="alert":
        ring(68+pulse*3,0,360,tint(accent,245-175*pulse),2)
    nodes,edges=lattice()
    a=t*(15 if state=="busy" else 4)
    b=.32*math.sin(t*7)
    projected=[]
    for x,y,z in nodes:
        x,z=x*math.cos(a)+z*math.sin(a),z*math.cos(a)-x*math.sin(a)
        y,z=y*math.cos(b)-z*math.sin(b),z*math.cos(b)+y*math.sin(b)
        scale=45*(1+.06*z)
        projected.append((QPointF(x*scale,y*scale),z))
    pens=[QPen(tint(gold,28+32*i),.45+.06*i) for i in range(7)]
    for i,j in edges:
        u,z=projected[i]
        v,w=projected[j]
        p.setPen(pens[int((2+z+w)*1.5)])
        p.drawLine(u,v)
    p.setPen(Qt.NoPen)
    for i,(point,z) in enumerate(projected):
        if z<-.3:
            continue
        r=1.5 if i%7==0 else .85
        p.setBrush(tint("#fff3b0",150+95*z))
        p.drawEllipse(point,r,r)
    for i in range(3):
        p.save()
        p.rotate(i*60+spin*3)
        p.scale(1,.4+.13*math.sin(i+t*12))
        ring(47,spin*19+i*130,184,tint("#ffcf62",200),1.15)
        ring(47,spin*19+i*130+188,12,QColor("#fffbd4"),2.4)
        p.restore()
    halo(center,33,[(0,"#fffde1"),(.21,"#ffdb6a"),(.37,"#eeff9319"),(.76,"#55ff8800"),(1,"#00ff9500")])
    for i in range(24):
        p.rotate(15)
        r=19+2*math.sin(i*3+t*30)
        if state in ("listen","speak"):
            r+=9*abs(math.sin(t*90+i*2))
        p.setPen(QPen(QColor(accent),1.6))
        p.drawLine(QPointF(0,15),QPointF(0,r))
    beam=QLinearGradient(-74,0,74,0)
    for pos,col in [(0,"#00ff9420"),(.38,"#caffb332"),(.5,"#ffffff"),(.62,"#caffb332"),(1,"#00ff9420")]:
        beam.setColorAt(pos,QColor(col))
    p.fillRect(QRectF(-74,-.55,148,1.1),beam)
    halo(center,10+3*pulse,[(0,"#ffffff"),(.44,"#ffffea"),(.8,"#efffe497"),(1,"#00ffa120")])
    p.end()
    return image

