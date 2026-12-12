"""Bounded CPU speech worker; optional pipe server reuses the verified real engine."""
from io import BytesIO
from pathlib import Path
from contextlib import redirect_stdout
import json,sys,wave,math,struct
MAX_REQUEST=8192
MAX_AUDIO=10*1024*1024

class SpeechEngine:
    def __init__(self):self.engine=None;self.directory=None
    def synthesize(self,request):
        from .neuraltts import verify_models,selected_model
        text=request['text'];voice=request['voice'];speed=request['speed']
        if not isinstance(text,str) or not 1<=len(text.strip())<=600 or voice not in {'bm_george','bm_lewis'} or isinstance(speed,bool) or not isinstance(speed,(int,float)) or not math.isfinite(speed) or not .75<=speed<=1.3:raise ValueError('Invalid speech request.')
        d=Path(request['directory']).resolve();verify_models(d) # hash verification remains per request, even with a warm engine
        model_path=selected_model(d);engine_key=(d,model_path.name)
        import numpy as np
        # Third-party runtime output must never corrupt the framed stdout channel.
        with redirect_stdout(sys.stderr):
            if self.engine is None or self.directory!=engine_key:
                import onnxruntime as ort
                from kokoro_onnx import Kokoro
                options=ort.SessionOptions();options.intra_op_num_threads=4 if model_path.name=='kokoro-v1.0.onnx' else 2;options.inter_op_num_threads=1
                options.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
                session=ort.InferenceSession(str(model_path),sess_options=options,providers=['CPUExecutionProvider'])
                self.engine=Kokoro.from_session(session,str(d/'voices-v1.0.bin'));self.directory=engine_key
            samples,rate=self.engine.create(text,voice=voice,speed=speed,lang='en-gb')
        if not isinstance(rate,int) or not 8000<=rate<=48000 or not len(samples) or len(samples)>120*rate or not np.isfinite(samples).all():raise ValueError('Speech duration/sample values outside limit.')
        data=(np.clip(samples,-1,1)*32767).astype('<i2').tobytes();output=BytesIO()
        with wave.open(output,'wb') as audio:audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(rate);audio.writeframes(data)
        payload=output.getvalue()
        if not 100<=len(payload)<=MAX_AUDIO:raise ValueError('Speech audio exceeds its output bound.')
        return payload

def serve(input_stream=None,output_stream=None):
    source=input_stream if input_stream is not None else sys.stdin.buffer
    target=output_stream if output_stream is not None else sys.stdout.buffer
    engine=SpeechEngine()
    while True:
        line=source.readline(MAX_REQUEST+1)
        if not line:return
        if len(line)>MAX_REQUEST or not line.endswith(b'\n'):
            target.write(struct.pack('<I',0));target.flush();return
        try:payload=engine.synthesize(json.loads(line))
        except Exception:payload=b''
        target.write(struct.pack('<I',len(payload)))
        if payload:target.write(payload)
        target.flush()

def main():
    if sys.argv[1:]==['--serve']:return serve()
    if sys.argv[1:]:raise ValueError('Unknown worker argument.')
    raw=sys.stdin.buffer.read(MAX_REQUEST+1)
    if len(raw)>MAX_REQUEST:raise ValueError('Speech request exceeds input bound.')
    request=json.loads(raw)
    payload=SpeechEngine().synthesize(request)
    sys.stdout.buffer.write(payload)
if __name__=='__main__':
    try:main()
    except Exception:sys.stderr.write('Offline neural speech worker failed; no audio substituted.\n');sys.exit(1)
