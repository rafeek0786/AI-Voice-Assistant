from datetime import datetime,timezone
from dataclasses import asdict
import pandas as pd,streamlit as st
from assistant.commands import respond,execute,VoiceError,FAQ
from assistant.audio import transcribe,synthesize
from assistant.reporting import history_json,history_csv

st.set_page_config(page_title='Echo Desk · Offline Voice Assistant',page_icon='◌',layout='wide')
st.markdown('''<style>.stApp{background:#f5f6fc}header[data-testid="stHeader"]{background:transparent}
[data-testid="stSidebar"]{background:#24304c}[data-testid="stSidebar"] *{color:#eff2fc}[data-testid="stSidebar"] button,[data-testid="stSidebar"] button *,[data-testid="stSidebar"] input{color:#26334d}
.hero{background:linear-gradient(110deg,#24304c,#626cb3);color:white;padding:30px 34px;border-radius:18px;margin:8px 0 20px}.hero h1{color:white;font-size:38px}.hero p{color:#e7eafd;max-width:760px}.tag{font-size:12px;font-weight:700;letter-spacing:2px;color:#d7d9ff}
[data-testid="stMetric"]{background:white;border:1px solid #e0e4f3;padding:18px;border-radius:14px}[data-testid="stMetricValue"]{font-size:28px}[data-testid="stCaptionContainer"] p{color:#59627b !important}[data-testid="stSidebar"] [data-testid="stCaptionContainer"] *{color:#d2dcf3 !important}
</style>''',unsafe_allow_html=True)
for key,value in [('history',[]),('pending',None),('reply',None),('tts',None),('transcript',None),('input_source','Typed input')]:
    if key not in st.session_state:st.session_state[key]=value
if 'command_text' not in st.session_state:st.session_state.command_text=''
if st.session_state.get('pending_transcript') is not None:st.session_state.command_text=st.session_state.pop('pending_transcript')
with st.sidebar:
    st.title('◌ Echo Desk');st.caption('OFFLINE VOICE COMMANDS');st.divider()
    st.markdown('**Speech:** PocketSphinx, English\n\n**Voice:** installed local TTS\n\n**Actions:** explicit confirmation')
    st.caption('No paid API · No general-purpose LLM\n\nRebuilt portfolio edition')
    with st.expander('Supported offline questions'):st.write('\n\n'.join(FAQ))
st.markdown('<div class="hero"><div class="tag">ECHO DESK · YOUR LOCAL COMMAND WORKSPACE</div><h1>Speak with intent.<br>Stay in control.</h1><p>Offline speech recognition, straightforward answers, and a separate confirmation before any application launch or web search.</p></div>',unsafe_allow_html=True)
st.caption('Typed commands and actual offline transcripts are clearly distinguished. No microphone recording or external action starts automatically.')
a,b,c,d=st.columns(4);a.metric('Session entries',len(st.session_state.history));b.metric('Speech recognition','Offline');c.metric('Allowed apps','2');d.metric('Automatic actions','None')
tabs=st.tabs(['Assistant desk','Voice input','Command history','Capabilities & privacy'])

def record(command,reply,source):
    row={'timestamp_utc':datetime.now(timezone.utc).isoformat(),'source':source,'command':command,'intent':reply.intent,'response':reply.text,'confirmation_required':reply.confirmation_required}
    st.session_state.history=(st.session_state.history+[row])[-100:]
    st.session_state.reply=reply;st.session_state.pending=reply if reply.confirmation_required else None;st.session_state.tts=None
    st.session_state.action_status=None

with tabs[0]:
    st.subheader('A useful assistant, with explicit limits')
    st.info('Try “what time is it”, “what is machine learning”, “open calculator”, or “search for Python tutorials”. Offline answers use explicit command logic and a small FAQ; this is not a general-purpose language model.')
    with st.form('command'):
        text=st.text_input('Command to review',key='command_text',max_chars=300,placeholder='Ask a supported question or prepare an action')
        submitted=st.form_submit_button('Process reviewed command',type='primary')
    if submitted:
        st.session_state.pending=None;st.session_state.action_status=None
        try:
            reply=respond(text);source='Offline PocketSphinx transcript (reviewed)' if text==st.session_state.get('transcript') else 'Typed input'
            record(text,reply,source);st.rerun()
        except VoiceError as error:st.error(str(error))
    if st.session_state.reply:
        reply=st.session_state.reply
        st.caption('Latest response · '+st.session_state.history[-1]['source']+' · '+st.session_state.history[-1]['timestamp_utc'])
        st.markdown(reply.text)
        if st.session_state.pending:
            st.warning('Nothing has executed. Confirm only if this is your intended action. Web searches send the displayed query to Google; app launches are limited to Calculator and Notepad.')
            if st.button('Confirm prepared action'):
                pending=st.session_state.pending;st.session_state.pending=None
                try:
                    message=execute(pending,confirmed=True)
                    st.session_state.history=(st.session_state.history+[{'timestamp_utc':datetime.now(timezone.utc).isoformat(),'source':'Explicit user confirmation','command':pending.target,'intent':'confirmed_'+pending.intent,'response':message,'confirmation_required':False}])[-100:]
                    st.session_state.action_status=message;st.rerun()
                except (VoiceError,OSError) as error:st.error('Action did not complete: '+str(error))
        if st.session_state.get('action_status'):st.info(st.session_state.action_status)
        if st.button('Generate local spoken response'):
            try:
                with st.spinner('Generating audio using the installed local voice…'):st.session_state.tts=synthesize(reply.text)
                st.success('Actual local speech audio generated. Use the player to listen.')
            except (VoiceError,RuntimeError,ValueError,OSError) as error:st.error('Speech unavailable: '+str(error))
        if st.session_state.tts:st.audio(st.session_state.tts,format='audio/wav')
    else:st.caption('No response yet. No microphone or action has been activated.')

with tabs[1]:
    st.subheader('Record privately. Review before acting.')
    if st.session_state.get('audio_notice'):st.success(st.session_state.audio_notice)
    st.write('Use the browser microphone control or upload16-bit PCM WAV,0.2–15seconds, up to5MB. English offline recognition only; accents/noise may be misrecognized. No cloud fallback.')
    consent=st.checkbox('I have permission to record/process this speech locally. It contains no passwords or secrets.')
    recording=st.audio_input('Record a short voice command',sample_rate=16000)
    uploaded=st.file_uploader('Or upload PCM WAV',type=['wav'])
    audio=uploaded if uploaded is not None else recording
    st.caption('A browser permission denial, missing microphone or unsupported browser can make recording unavailable. Typed commands remain available and are never claimed to be voice transcripts.')
    if st.button('Transcribe offline for review',disabled=not consent or audio is None):
        st.session_state.pending=None
        try:
            with st.spinner('Running PocketSphinx locally…'):transcript=transcribe(audio.getvalue())
            st.session_state.transcript=transcript;st.session_state.pending_transcript=transcript;st.session_state.pending=None;st.session_state.audio_notice='Actual offline transcript ready. Switch to Assistant desk, review/edit it, then Process reviewed command. Nothing executed.';st.rerun()
        except (VoiceError,OSError,ValueError) as error:st.error(str(error))
    if st.session_state.transcript:st.text_area('Recognized transcript (not executed)',st.session_state.transcript,disabled=True)

with tabs[2]:
    st.subheader('Your local session history')
    st.caption('Most recent100 entries in memory only; no raw audio in exports. Review text before sharing. Closing the session clears history; no persistent recording or database.')
    if st.session_state.history:
        st.dataframe(pd.DataFrame(st.session_state.history),hide_index=True,width='stretch')
        st.download_button('Download command history CSV',history_csv(st.session_state.history),file_name='voice_command_history.csv',mime='text/csv',on_click='ignore')
        st.download_button('Download command history JSON',history_json(st.session_state.history),file_name='voice_command_history.json',mime='application/json',on_click='ignore')
    else:st.info('No commands processed yet.')

with tabs[3]:
    st.subheader('Small scope. Clear authority.')
    st.write('Offline time/date/FAQ answers; English PocketSphinx transcription; installed local text-to-speech; two fixed Windows application paths; user-confirmed browser search to a fixed HTTPS domain. Unknown commands do nothing.')
    st.warning('No unrestricted shell commands, file deletion, account changes, purchases, remote execution, background listening or automatic external searches. Speech is not user authentication. Never enter credentials into this assistant.')
    st.write('Microphone recording and audible playback require a consenting local user. App-launch acceptance does not prove a window appeared. Offline-model loading, Windows voice availability and private temporary-storage errors are reported honestly.')
st.divider();st.caption('ECHO DESK · Rebuilt portfolio edition · Offline where supported, explicit when external')
