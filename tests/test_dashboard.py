from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_typed_question_and_prepared_action_stay_distinct():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run(timeout=30)
    assert not app.exception
    app.text_input[0].set_value('what is machine learning')
    next(b for b in app.button if b.label=='Process reviewed command').click().run()
    assert not app.exception and app.session_state['history'][-1]['source']=='Typed input'
    assert app.session_state['pending'] is None
    app.text_input[0].set_value('open calculator')
    next(b for b in app.button if b.label=='Process reviewed command').click().run()
    assert not app.exception and app.session_state['pending'].target=='calculator'
    assert any(b.label=='Confirm prepared action' for b in app.button)
    app.text_input[0].set_value('')
    next(b for b in app.button if b.label=='Process reviewed command').click().run()
    assert not app.exception and app.session_state['pending'] is None and app.error
    app.text_input[0].set_value('do not open calculator')
    next(b for b in app.button if b.label=='Process reviewed command').click().run()
    assert not app.exception and app.session_state['pending'] is None
