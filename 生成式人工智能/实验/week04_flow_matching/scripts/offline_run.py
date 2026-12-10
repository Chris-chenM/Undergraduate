"""Local Windows runner. Restart with the same command to resume."""
import os, ctypes, msvcrt, time, json, statistics, subprocess, sys
from pathlib import Path
from types import SimpleNamespace

root = Path(__file__).resolve().parents[1]
os.chdir(root)
out = root / 'outputs/offline'
out.mkdir(parents=True, exist_ok=True)
lock = (out / 'worker.lock').open('a+b')
msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
os.environ['MPLBACKEND'] = 'Agg'
import torch
import train_mnist_flow_matching_unet as fm

def log(msg):
    print(time.strftime('%F %T'), msg, flush=True)

def save(obj, path):
    tmp = path.with_suffix('.tmp')
    torch.save(obj, tmp)
    for attempt in range(10):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(1)

def run():
    torch.manual_seed(7)
    torch.set_num_threads(4)
    dev = torch.device('cuda')
    ds = fm.datasets.MNIST('data', train=True, download=False)
    assert len(ds) == 60000
    log(f'PID {os.getpid()} | {torch.cuda.get_device_name()} | {len(ds)} offline samples')
    subprocess.run([sys.executable, 'scripts/visualize_cad_cnc_flow_matching.py',
                    '--outdir', str(out / 'cad')], check=True)
    images = ds.data[:, None].to(dev)
    labels = ds.targets.to(dev)
    model = fm.MNISTFlowUNet(64).to(dev)
    ema = fm.copy.deepcopy(model).eval().requires_grad_(False)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-4, weight_decay=1e-4)
    scaler = torch.amp.GradScaler('cuda')
    # Keep separate epoch files so a locked previous checkpoint cannot block saving.
    ck = max(out.glob('resume_epoch_[0-9][0-9].pt'),default=out/'resume.pt')
    history = []
    if ck.exists():
        state = torch.load(ck, map_location='cpu', weights_only=True)
        for key, obj in [('model',model),('ema',ema),('optimizer',opt),('scaler',scaler)]:
            obj.load_state_dict(state[key])
        history = state['history']
        torch.set_rng_state(state['cpu'])
        torch.cuda.set_rng_state(state['gpu'])
        del state
        log(f'Resumed after epoch {len(history)}')

    @torch.no_grad()
    def sample(solver='heun', scale=1.5):
        args = SimpleNamespace(samples_per_digit=10, image_size=28, sample_steps=80,
                               solver=solver, guidance_scale=scale)
        with torch.random.fork_rng(devices=[0]):
            torch.manual_seed(2026)
            return fm.sample_flow(ema,args,dev)

    def record():
        n = len(history)
        (out/'training.csv').write_text('epoch,mse,seconds\n' + ''.join(
            f'{i},{loss},{sec}\n' for i,(loss,sec) in enumerate(history,1)))
        if n and (n == 1 or n % 5 == 0):
            path = out/f'epoch_{n:02}.png'
            if not path.exists():
                fm.utils.save_image(sample(),path,nrow=10)

    record()
    for epoch in range(len(history)+1,31):
        start = time.perf_counter()
        total = 0.
        for i,idx in enumerate(torch.randperm(len(ds),device=dev).split(64),1):
            if (out/'STOP').exists():
                log('Stopped. Remove STOP before restarting. Last complete epoch retained.')
                return
            x1 = fm.normalize(images[idx].float()/255)
            y = fm.maybe_drop_labels(labels[idx],0.1,10)
            x0 = torch.randn_like(x1)
            t = torch.rand(len(idx),device=dev).clamp(1e-4,1-1e-4)
            a = t[:,None,None,None]
            opt.zero_grad(set_to_none=True)
            with torch.autocast('cuda'):
                pred = model((1-a)*x0+a*x1,t,y)
                loss = (pred-(x1-x0)).square().mean()
            value = loss.item()
            if not fm.math.isfinite(value):
                raise RuntimeError('Nonfinite loss')
            total += value
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
            scaler.step(opt)
            scaler.update()
            fm.update_ema(ema,model,0.999)
            if i == 1 or i % 100 == 0:
                log(f'epoch {epoch}/30 batch {i}/938 mse {total/i:.5f}')
        sec = time.perf_counter()-start
        history.append((total/i,sec))
        save(dict(model=model.state_dict(),ema=ema.state_dict(),optimizer=opt.state_dict(),
                  scaler=scaler.state_dict(),history=history,cpu=torch.get_rng_state(),
                  gpu=torch.cuda.get_rng_state()),out/f'resume_epoch_{epoch:02}.pt')
        log(f'Saved epoch {epoch}/30 mse {total/i:.5f} in {sec:.1f}s')
        record()
    save(dict(model=model.state_dict(),ema_model=ema.state_dict(),epoch=30,
              args=dict(base_channels=64,time_dim=256,image_size=28,batch_size=64,
                        sample_steps=80,solver='heun',guidance_scale=1.5,seed=7)),out/'mnist_flow_matching.pt')
    rows = []
    sample()
    for solver,scale in [('euler',1.5),('heun',1.5),('rk4',1.5),('heun',1.),('heun',2.)]:
        times = []
        for _ in range(3):
            torch.cuda.synchronize()
            start = time.perf_counter()
            result = sample(solver,scale)
            torch.cuda.synchronize()
            times.append(time.perf_counter()-start)
        fm.utils.save_image(result,out/f'{solver}_cfg_{scale}.png',nrow=10)
        rows.append(dict(solver=solver,cfg=scale,steps=80,images=100,seed=2026,
                         seconds=times,median_seconds=statistics.median(times)))
        (out/'comparison.json').write_text(json.dumps(rows,indent=2))
        log(str(rows[-1]))
    log('DONE: 30 epochs, CAD and five sampling comparisons complete')

if __name__ == '__main__':
    power = ctypes.windll.kernel32.SetThreadExecutionState
    if not power(0x80000001):
        raise ctypes.WinError()
    try:
        run()
    finally:
        power(0x80000000)
