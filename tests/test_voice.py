import sys, asyncio
sys.path.insert(0,'.runtime/client-libs')
from jarvis.voice import Utterances,transcribe,synthesize
import numpy as np
import soundfile as sf
import soxr

def pipeline(data,rate):
    samples=soxr.resample(data,rate,48000)
    detector=Utterances(48000)
    turns=[]
    quiet=np.zeros(96000,dtype="float32")
    wave=np.concatenate((quiet,samples,quiet,samples,quiet))
    for i in range(0,len(wave),1920):
        audio=detector.feed(wave[i:i+1920])
        if audio is not None:
            turns.append(transcribe(audio,16000))
    print(turns,flush=True)
    assert len(turns)==2 and all(turns)


if __name__=="__main__":
    if "--edge" in sys.argv:
        data,rate=asyncio.run(synthesize("你好，我是贾维斯。现在可以和我聊天了。"))
        print("Edge audio",rate,len(data),flush=True)
    else:
        data,rate=sf.read(sys.argv[1],dtype="float32")
    pipeline(data,rate)
