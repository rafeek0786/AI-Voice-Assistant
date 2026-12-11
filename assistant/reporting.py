import json,pandas as pd
def history_json(rows):return json.dumps({'edition':'Rebuilt portfolio edition','history':rows,'privacy':'Local session commands; review before sharing. No raw audio included.'},indent=2).encode()
def history_csv(rows):
    frame=pd.DataFrame(rows)
    for name in frame.select_dtypes(include=['object','string']):
        frame[name]=frame[name].map(lambda v:"'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v)
    return frame.to_csv(index=False).encode()
