"""Compare variants on identical splits. B is scored only after fitting on A."""
import sys
from airwrite.training.enhance import (fit, inputs, ROOT, LABELS, EPOCHS, LENGTH, torch, np,
                     csv, json, onnx, ort)


def evaluate(mode, repeats):
    torch.set_num_threads(1)
    paths,x,y,b=inputs()
    out=ROOT/mode
    out.mkdir(parents=True,exist_ok=True)
    scores=[]
    records=[]
    for seed in range(42,42+repeats):
        rng=np.random.default_rng(seed)
        folds=np.full(len(paths),-1)
        for i in range(len(LABELS)):
            folds[rng.permutation(np.flatnonzero(y.numpy()==i))]=np.repeat(np.arange(5),2)
        cm=np.zeros((15,15),int)
        counts=[]
        for k in range(5):
            tr,va=np.flatnonzero(folds!=k),np.flatnonzero(folds==k)
            assert len(tr)==120 and np.all(np.bincount(y[va].numpy())==2)
            _,_,_,logits=fit(x,y,tr,seed+k,mode)
            pred=logits.argmax(1).numpy()
            np.add.at(cm,(y.numpy()[va],pred[va]),1)
            counts.append(int((pred[va]==y.numpy()[va]).sum()))
            for i in va:
                records.append([seed,k+1,paths[i],LABELS[y[i]],LABELS[pred[i]]])
        f1=(2*cm.diagonal()/(cm.sum(0)+cm.sum(1))).mean()
        scores.append(dict(seed=seed,correct_by_fold=counts,accuracy=sum(counts)/150,
                           macro_f1=float(f1),confusion=cm.tolist()))
        print(mode,seed,sum(counts),cm.diagonal(),flush=True)
        (out/'results.json').write_text(json.dumps(scores,indent=2))
    with (out/'predictions.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['seed','fold','file','truth','prediction'])
        w.writerows(records)
    net,m,s,l=fit(x,y,np.arange(len(x)),42,mode)
    full=out/'full'
    full.mkdir(exist_ok=True)
    torch.save(net.state_dict(),full/'airwrite.pt')
    meta=dict(labels=LABELS, length=LENGTH, mean=m.flatten().tolist(),std=s.flatten().tolist(),
              source="real",training="caq_a",seed=42,epochs=EPOCHS,variant=mode)
    (full/'meta.json').write_text(json.dumps(meta,indent=2))
    path=str(full/'airwrite.onnx')
    z=(torch.cat((x,b))-m)/s
    with torch.no_grad():
        ref=net(z).numpy()
    torch.onnx.export(net,z[:1],path,opset_version=12,input_names=['imu'],output_names=['logits'])
    onnx.checker.check_model(path)
    rt=ort.InferenceSession(path,providers=['CPUExecutionProvider'])
    pred=np.concatenate([rt.run(None,{'imu':v[None].numpy()})[0] for v in z])
    np.testing.assert_allclose(pred,ref,rtol=1e-4,atol=1e-5)
    print(mode,'max error',abs(pred-ref).max(),'B:',pred[len(x):].argmax(1),flush=True)


if __name__=='__main__':
    evaluate(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 5)
