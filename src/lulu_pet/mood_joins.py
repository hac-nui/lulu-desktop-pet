"""Registered neighbouring pose pairs in the mood-joins atlas (nine frames per edge)."""

EDGES = (
    (("idle",0),("waiting",0)), (("waiting",0),("waiting",1)), (("waiting",1),("waiting",2)),
    (("waiting",1),("crying",0)), (("crying",0),("crying",1)), (("crying",1),("crying",2)),
    (("crying",2),("crying",3)), (("crying",3),("crying",4)), (("crying",4),("crying",7)),
    (("crying",7),("waiting",1)), (("waiting",1),("angry",0)), (("angry",0),("angry",1)),
    (("idle",0),("happy",0)), (("idle",0),("angry",0)), (("idle",0),("waiting",1)),
    (("crying",7),("happy",0)), (("angry",0),("happy",0)),
)
INDEX = {pair:(f"mood-joins-{i//3}",9*(i%3),1) for i,pair in enumerate(EDGES)}
INDEX.update({(b,a):(f"mood-joins-{i//3}",9*(i%3)+8,-1) for i,(a,b) in enumerate(EDGES)})
