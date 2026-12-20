"""Shared Mac and Windows desktop host. stdin 16 kHz mono S16LE, stdout NDJSON. No transcript files."""
import base64
import json
import os
from pathlib import Path
import sys
import threading
import time

HERE = Path(__file__).resolve()
HOST = (HERE.parents[4] if HERE.parent.name=='Resources' else HERE.parents[2]) / 'host'
sys.path[:0] = [str(HOST), str(HOST/'lib')]
os.environ.update(HF_HUB_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                  OMP_NUM_THREADS='3', OPENBLAS_NUM_THREADS='1')
if sys.platform=='win32':
    import msvcrt
    msvcrt.setmode(sys.stdin.fileno(),os.O_BINARY)
    sys.stdout.reconfigure(encoding='utf-8',newline='\n')

def pcm_header(source):
    head=source.read(4)
    if head.startswith(bytes.fromhex("efbbbf")):
        head=head[3:]+source.read(3)
    return head==b'S16L'

if __name__=='__main__' and sys.argv[1:]==['--check-pipe']:
    src=sys.stdin.buffer
    sys.exit(0 if pcm_header(src) and src.read(2049)==bytes(range(256))*8 else 3)

from engine import Engine

def browser_busy():
    try:return time.time()-(HOST/'active-stats.json').stat().st_mtime < 24
    except OSError:return False

def write(**data):
    print(json.dumps(data,ensure_ascii=False,separators=(',',':')),flush=True)

def run():
    if browser_busy():
        write(type='error',text='浏览器正在听译，请先关闭网页字幕')
        return
    def send(m):
        if m['type']=='cue' and not m.get('partial') and m.get('gen')==engine.generation:
            write(**m)
        elif m['type']=='warning':
            write(type='warning',text='本机听译遇到问题，正在等待下一句')
    engine = Engine(send)
    worker = threading.Thread(target=engine.consume,daemon=True)
    try:
        engine.load()
        if not engine.seg.japanese: raise RuntimeError('K2 unavailable')
        engine.translator.start()
        engine.handle(dict(type='reset',gen=1,eco=True))
        worker.start()
        write(type='ready')
        if sys.platform=='win32' and not pcm_header(sys.stdin.buffer):
            raise ValueError('Missing PCM stream header')
        previous = None
        samples = 0
        next_check=0
        while True:
            block=sys.stdin.buffer.read(2048)
            if len(block)!=2048:break
            now=time.monotonic()
            if now>next_check:
                if browser_busy():
                    write(type='error',text='已切换到网页听译，桌面听译已停止')
                    break
                if not worker.is_alive() or engine.delivery and not engine.delivery.is_alive():
                    raise RuntimeError('worker stopped')
                next_check=now+4
            if previous is not None and now-previous>1.5:
                engine.handle(dict(type='reset',gen=engine.generation+1,eco=True))
            samples+=1024
            previous=now
            engine.handle(dict(type='pcm',gen=engine.generation,rate=1,at=samples/16000,
                               pcm=base64.b64encode(block).decode('ascii')))
    finally:
        engine.stopping=True
        if worker.is_alive():
            engine.reset(engine.generation+1)
            engine.tasks.put_nowait(None)
            worker.join(timeout=1.5)
        if engine.model and not worker.is_alive():engine.model.close()
        engine.translator.close()

if __name__=='__main__':
    try:run()
    except (BrokenPipeError,EOFError):pass
    except Exception as exc:
        write(type='error',text='请检查 K2 模型与 Ollama 是否可用',code=type(exc).__name__)
