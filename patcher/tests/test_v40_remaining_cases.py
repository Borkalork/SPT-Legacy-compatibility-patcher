"""Synthetic silhouette checks and source-level regression guards.

The Python numerical fixture mirrors BodySide's binning; Unity execution
and C# compilation still need the installed game.
"""
import math
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PREVIEW=(ROOT/"runtime-client/PreviewCompat.cs").read_text()
MATERIAL=(ROOT/"runtime-client/MaterialCompat.cs").read_text()

def axis_body(points):
    n=len(points)
    cx=sum(x for x,y in points)/n; cy=sum(y for x,y in points)/n
    xx=sum((x-cx)**2 for x,y in points)/n; yy=sum((y-cy)**2 for x,y in points)/n
    xy=sum((x-cx)*(y-cy) for x,y in points)/n
    theta=.5*math.atan2(2*xy,xx-yy)
    dx,dy=math.cos(theta),math.sin(theta)
    projected=[((x-cx)*dx+(y-cy)*dy,-(x-cx)*dy+(y-cy)*dx) for x,y in points]
    lo=min(t for t,v in projected); length=max(t for t,v in projected)-lo
    vmin=min(v for t,v in projected); span=max(v for t,v in projected)-vmin
    if span<4 or length<15: return 0,0
    counts=[[0]*20 for _ in range(32)]
    for t,v in projected:
        row=min(31,max(0,int((v-vmin)/span*32)))
        col=min(19,max(0,int((t-lo)/length*20)))
        counts[row][col]+=1
    scores=[]
    for row in range(32):
        cols=[sum(counts[r][col] for r in range(max(0,row-1),min(32,row+2))) for col in range(1,19)]
        scores.append(sum(v>0 for v in cols)+min(1,sum(cols)/(max(1,length)*3))*.5)
    ridge=max(range(32),key=lambda row:(round(scores[row],6),-abs(row-15.5)))
    if scores[ridge]<9: return 0,0
    center=vmin+(ridge+.5)*span/32; band=span*.12
    distances=[v-center for t,v in projected if .15<=(t-lo)/length<=.85]
    positive=sum((d-band)**2 for d in distances if d>band)
    negative=sum((-d-band)**2 for d in distances if d< -band)
    pmax=max([0]+[d for d in distances if d>band])
    nmax=max([0]+[-d for d in distances if d< -band])
    if positive+negative<1e-6: return 0,0
    confidence=abs(positive-negative)/(positive+negative)
    if confidence<.42: return 0,confidence
    if positive>negative and pmax>nmax*1.15 and pmax>span*.3: return 1,confidence
    if negative>positive and nmax>pmax*1.15 and nmax>span*.3: return -1,confidence
    return 0,confidence

def rectangle(x0,x1,y0,y1):
    return {(x,y) for x in range(x0,x1) for y in range(y0,y1)}

class V40RemainingCases(unittest.TestCase):
    def test_body_ridge_supports_signed_upright_and_inverted(self):
        p=rectangle(10,125,28,35)|rectangle(57,73,7,28)|rectangle(95,104,17,28)
        sign,c=axis_body(p)
        self.assertEqual(sign,-1); self.assertGreater(c,.58)
        sign,c=axis_body({(139-x,49-y) for x,y in p})
        self.assertEqual(sign,1); self.assertGreater(c,.58)
    def test_flat_strip_is_not_a_confident_inverted_weapon(self):
        sign,c=axis_body(rectangle(10,125,20,30))
        self.assertEqual(sign,0)
    def test_opposite_sides_balanced_remain_ambiguous(self):
        p=rectangle(10,125,24,31)|rectangle(55,70,5,24)|rectangle(55,70,31,50)
        sign,c=axis_body(p)
        self.assertEqual(sign,0)
    def test_verified_model_paths_and_late_retry(self):
        for key in ("UniqueCustomModels","UniqueCustomInner","ResolvePreview","TickLivePreviews","patron_in_weapon","Weapon_root"):
            self.assertIn(key,PREVIEW)
    def test_native_icon_geometry_before_bitmap(self):
        for key in ("IconGeometry","FinalScenePostfix","CenterIconPostfix","BoundsIconPostfix","IconCameras","iconCapture","MatchIconReference"):
            self.assertIn(key,PREVIEW)
        self.assertIn("bool upside=!vertical&&signed&&sign==1",PREVIEW)
    def test_clear_mag_material_is_guarded_and_approximate(self):
        start=MATERIAL.index("private static bool ClearMagazine")
        end=MATERIAL.index("private static Material Recover(",start)
        code=MATERIAL[start:end]
        for key in ("verifiedTarget","reticle","magazine","new Material(original)","Standard","_ZWrite","_SrcBlend","_DstBlend",".38f"):
            self.assertIn(key,code)
        self.assertNotIn('original.shader=',code)
        self.assertIn("RecoverClearMagazine(original,label,id,root,renderer,verifiedTarget)",MATERIAL)

if __name__=="__main__": unittest.main()
