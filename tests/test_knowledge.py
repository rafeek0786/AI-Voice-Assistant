import pytest
from assistant import intelligence
@pytest.mark.parametrize('question,needle',[('What is SQL?','relational'),('Explain Python lists','mutable'),('What is a database index?','query plan')])
def test_authored_offline_topics_are_labelled(question,needle):
 r=intelligence.answer(question);assert needle in r['text'];assert 'authored offline' in r['text'];assert r['intent'].startswith('educational:')
def test_followup_uses_actual_last_user_subject():
 h=[{'role':'user','text':'What is SQL?'},{'role':'assistant','text':'Explanation'}]
 r=intelligence.answer('Give me an example',h);assert 'SELECT' in r['text'];assert 'not run' in r['text']
def test_missing_or_changed_subject_does_not_invent_context():
 assert intelligence.answer('Give me an example')['intent']=='context_needed'
 assert intelligence.answer('Explain that simply',[{'role':'user','text':'What time is it?'}])['intent']=='context_needed'
