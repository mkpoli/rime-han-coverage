"""uv run --with pypinyin==0.55.0 python test/test_regroupings.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from build import opened_runs, parse, regroupings  # noqa: E402

TABLE = {'策': '⿱𥫗朿', '𧵩': '⿱朿貝', '𥴹': '⿱策貝', '旲': '⿱日大', '莫': '⿳艹日大', '林': '⿰木木', '森': '⿱木林'}
descriptions = {char: [parse(text)] for char, text in TABLE.items()}
named = {}
for char, trees in descriptions.items():
    for tree in trees:
        named.setdefault(repr(tree), []).append(char)


def of(char):
    return regroupings(descriptions[char], descriptions, named)


assert of('𥴹') == [parse('⿳𥫗朿貝'), parse('⿱𥫗𧵩')], of('𥴹')
assert of('莫') == [parse('⿱艹旲')], of('莫')
assert of('策') == [] and of('森') == [] and of('林') == []

table = {char: [parse(text)] for char, text in {'品': '⿱口吅', '吅': '⿰口口', '𠇍': '⿱𠆢⺗', '㣺': '⿰小丶'}.items()}
runs = [''.join(run) for run in opened_runs(parse('⿳𥫗品𠇍'), table, set('𥫗口𠆢⺗㣺小丶'),
                                            lambda part: ['⺗', '㣺'] if part == '⺗' else [part])]
assert runs == ['𥫗口口口𠆢⺗', '𥫗口口口𠇍', '𥫗品𠆢⺗', '𥫗口口口𠆢小丶'], runs

table = {'𤣥': [parse('㇯玄丶')], '甲': [parse('⿾乙')]}
assert opened_runs(parse('⿰𤣥甲'), table, set('玄丶乙'), lambda part: [part]) == []
assert opened_runs(parse('㇯品口'), {'品': [parse('⿳口口口')]}, set('口'), lambda part: [part]) == []
print('ok')
