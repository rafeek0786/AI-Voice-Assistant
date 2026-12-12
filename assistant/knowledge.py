"""Small authored offline explanations; explicitly not generated or retrieved facts."""
import re
from .commands import FAQ
TOPICS={
 'sql':('SQL is a language for querying and modifying relational databases. SELECT reads rows; WHERE filters them. Database permissions and parameterized queries remain important.','For a table named sales, SELECT product, amount FROM sales WHERE amount > 100 reads matching rows. This is an explanation; I have not run a database query.'),
 'python list':('A Python list is an ordered, mutable collection. Indexing starts at zero. A list can contain different kinds of values.','For example, items = [2, 4, 6]. The expression items[0] is 2. This example is not executed.'),
 'python dictionary':('A Python dictionary maps unique hashable keys to values. It is useful for looking up a value by its key.','For example, person = {"name": "Alex"}. person["name"] looks up Alex. This is an illustrative example, not private user data.'),
 'database index':('A database index is an additional structure that can speed up certain reads. It also uses storage and adds work to writes. A query plan helps determine whether an index is useful.','For example, an index on an orders date column may help a filtered date-range query. The effect depends on the query and data; no performance result is implied.'),
 'artificial intelligence':(FAQ['what is artificial intelligence'],'For example, an image classifier fits patterns to labelled examples. Its output can be wrong, so evaluate it independently before relying on it.'),
 'machine learning':(FAQ['what is machine learning'],'For example, train a churn classifier on earlier customer records, then evaluate on later unseen records. A score is not automatically a calibrated probability.'),
 'python':(FAQ['what is python'],'For example, sum([2, 3, 4]) evaluates to 9. This is a small educational example, not unrestricted code execution.')}
def topic_for(text):
 c=text.lower().strip().rstrip('?.!')
 m=re.fullmatch(r'(?:what is|explain|tell me about|what are) (?:a |an |the )?(.+)',c)
 name=m[1] if m else c
 aliases={'structured query language':'sql','python lists':'python list','lists in python':'python list','python dictionaries':'python dictionary','dictionaries in python':'python dictionary','indexes':'database index','database indexes':'database index'}
 name=aliases.get(name,name)
 return name if name in TOPICS else None
def answer(text,history):
 topic=topic_for(text)
 c=text.lower().strip().rstrip('?.!')
 follow=c in ('give an example','give me an example','show an example','explain that simply','explain it simply','tell me more')
 if follow:
  # Only the most recent actual user subject is followed; no invented context.
  last=next((m.get('text','') for m in reversed(history) if m.get('role')=='user'),None)
  topic=topic_for(last) if last else None
  if not topic:
   return dict(text='Which topic would you like me to explain? The local educational context does not identify a supported subject.',intent='context_needed')
 if topic:
  main,example=TOPICS[topic]
  return dict(text=(example if follow and 'example' in c else main)+' Source: authored offline educational notes.',intent='educational:'+topic)
 return None
