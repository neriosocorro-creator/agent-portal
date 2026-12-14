import json
from faster_whisper import WhisperModel
m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=4)
import numpy as np
audio=np.fromfile("voz16.raw",dtype=np.float32)
segs, info = m.transcribe(audio, language="es", word_timestamps=True, beam_size=5,
  initial_prompt="Programa de Gastos Finales. Soy Nerio Socorro, de Socorro Group. $1 o $2 al día.")
out=[]
for s in segs:
    for w in s.words:
        out.append({"w":w.word.strip(),"s":round(w.start,3),"e":round(w.end,3)})
json.dump(out, open("words.json","w"), ensure_ascii=False, indent=0)
print(" ".join(f"{x['w']}[{x['s']}]" for x in out))
