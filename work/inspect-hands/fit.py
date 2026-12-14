"""Relax local weight gradients against real, held-out-checkable hand poses."""
import numpy as np
from mathutils import Quaternion


def fit_weights(rig, skin, samples, names):
    mesh = skin.data
    groups = [g.name for g in skin.vertex_groups]
    xyz = np.array([tuple(v.co) for v in mesh.vertices])
    keys, inverse = np.unique(np.round(xyz, 5), axis=0, return_inverse=True)
    inverse = inverse.ravel()
    original = np.zeros((len(keys),len(groups)))
    for v in mesh.vertices:
        for group in v.groups:
            original[inverse[v.index],group.group] += group.weight
    original /= original.sum(axis=1,keepdims=True)
    assert np.max(np.sum(original>0,axis=1))<=3
    choices=np.argsort(-original,axis=1)[:,:3]
    init=np.take_along_axis(original,choices,axis=1)
    valid=(init>0)
    movable=valid.sum(axis=1)>1
    moving_groups=np.array([n in names for n in groups])
    movable &= np.any(moving_groups[choices] & valid,axis=1)
    edges=np.unique(np.sort(inverse[np.array([tuple(e.vertices) for e in mesh.edges])],axis=1),axis=0)
    lens=np.linalg.norm(keys[edges[:,0]]-keys[edges[:,1]],axis=1)
    select=(lens>.03) & (movable[edges[:,0]]|movable[edges[:,1]])
    a,b=edges[select].T
    rest=lens[select]
    shifts=np.zeros((len(samples),len(keys),3,3))
    for k,(pose,pos) in enumerate(samples):
        world={}
        for idx,name in enumerate(names):
            bone=rig.data.bones[name]
            parent=bone.parent
            turn=Quaternion(pose[idx].tolist()).to_matrix().to_4x4()
            turn.translation=pos[idx].tolist()
            world[name]=world.get(parent.name,parent.matrix_local) @ turn
            t=np.asarray(world[name] @ bone.matrix_local.inverted())
            nodes,slots=np.where((choices==groups.index(name)) & valid)
            shifts[k,nodes,slots]=keys[nodes] @ (t[:3,:3]-np.eye(3)).T+t[:3,3]
    # Only differences between influences can affect a normalized skin weight.
    initial = shifts[:,:,0].copy()
    shifts -= initial[:,:,None,:]
    initial += keys[None,:,:]
    values=init.copy()
    # Diagonal scale keeps short edges stable without freezing large faces.
    diagonal=np.bincount(np.r_[a,b],weights=np.tile(1/rest**2,2),minlength=len(keys))
    denom=diagonal*np.max(np.mean(np.sum(shifts**2,axis=3),axis=0)*valid,axis=1)+1
    best=values.copy()
    loss_best=float("inf")
    for step in range(32):
        points=initial+np.einsum("fvij,vi->fvj",shifts,values)
        vec=points[:,a]-points[:,b]
        length=np.maximum(np.linalg.norm(vec,axis=2),1e-8)
        ratio=length/rest
        residual=ratio-np.clip(ratio,.70,1.24)
        cost=np.sum(residual**2)/len(samples)+.12*np.sum((values-init)**2)
        if cost<loss_best:
            loss_best=cost
            best=values.copy()
        if step in (0,31):
            print("FIT",step,round(cost,4),np.percentile(ratio,[.5,99.5]),np.max(ratio),flush=True)
        vec *= (residual / (length*rest))[:,:,None]
        grad=np.zeros_like(values)
        for nodes,sign in ((a,1),(b,-1)):
            local=np.einsum("feij,fej->ei",shifts[:,nodes],vec) / len(samples)
            np.add.at(grad, nodes, sign*local)
        grad+=.12*(values-init)
        grad*=valid
        grad -= (grad.sum(axis=1)/valid.sum(axis=1))[:,None]*valid
        values-=.58*grad/denom[:,None]*movable[:,None]
        values=np.maximum(np.clip(values,init-.12,init+.12),0)
        values/=values.sum(axis=1,keepdims=True)
    for v in mesh.vertices:
        idx=inverse[v.index]
        if not movable[idx]:continue
        for group,w in zip(choices[idx],best[idx]):
            if original[idx,group]>0:
                skin.vertex_groups[int(group)].add([v.index],float(w),"REPLACE")
    assert all(len(v.groups)<=3 and abs(sum(g.weight for g in v.groups)-1)<1e-5 for v in mesh.vertices)
    return int(movable.sum())


