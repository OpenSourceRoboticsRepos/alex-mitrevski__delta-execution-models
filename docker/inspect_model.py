# Prints the delta model stored by problem_learner.py in CouchDB (Python 2).
import sys
sys.path.insert(0, '/work/rule_learner')
import couchdb
import global_utils
db = couchdb.Server()['delta_memory']
symb = db['symbolic']['pringles']['data']['table']
geom = db['geometric']['pringles']
full = symb['full']
objs = ['x', 's1', 's2']
ent = global_utils.get_object_entry_list(3)
n = len(global_utils.predicate_names)
pre = ['%s(%s, %s)' % (global_utils.predicate_names[i % n], objs[ent[i][0]], objs[ent[i][1]])
       for i, b in enumerate(full) if b == '1']
print('[model] learned preconditions (%d): %s' % (len(pre), ', '.join(pre)))
print('[model] static-object delta string: %s' % symb['delta'])
print('[model] geometric data (mean x-extent, y-offset of statics): %s' % geom['data']['table'][:2])
print('[model] geometric mappings: %d files, object mappings %s' % (len(geom['data_file_names']['table']), dict(geom['data_object_mappings']['table'])))
