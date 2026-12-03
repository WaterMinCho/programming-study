# -*- coding: utf-8 -*-
"""혼합 회차의 배분·과정·보조 근거와 서명 경계를 합성 은행에서 확인함."""
import copy
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from aiprep import bank, mixed_mock
from tools import ai_seal, verify_ai
from tests import test_ai_mock_rules as legacy


class CourseworkValidationTest(unittest.TestCase):
    def test_workbook_card_and_source_must_support_the_exam_concept(self):
        practice = [{"id": "i01-c01", "facts": ["F1"]}]
        basis = {"card": "i01-c01", "source": "1주차 과제 1번", "variant": "새 목록에서 첫 값을 읽습니다."}

        def problems(**changes):
            item = {"id": "m11-01", "workbook_basis": dict(basis, **changes)}
            return verify_ai._workbook_basis_problems(item, practice, ["F1"])

        self.assertEqual(problems(), [])
        self.assertTrue(problems(card="i02-c01"))
        self.assertTrue(problems(source=" "))
        self.assertTrue(problems(variant=""))
        self.assertTrue(verify_ai._workbook_basis_problems({"id": "m11-01", "workbook_basis": basis}, practice, ["F2"]))

    def test_workbook_revisions_keep_the_previous_round_contracts(self):
        for number in range(11, 20):
            with self.subTest(number=number):
                old = f"coursework-m{number}-v1"
                new = f"workbook-m{number}-v1"
                self.assertNotIn(old, mixed_mock.WORKBOOK_REVISIONS)
                self.assertIn(new, mixed_mock.WORKBOOK_REVISIONS)
                self.assertEqual(mixed_mock.CONTRACTS[old], mixed_mock.CONTRACTS[new])

    def test_lesson15_workbooks_keep_their_lesson_allocations(self):
        for mid, version, count in (("m19", "v3", 36), ("m20", "v2", 34), ("m21", "v1", 33)):
            revision = f"workbook-{mid}-{version}"
            with self.subTest(revision=revision):
                self.assertIn(revision, mixed_mock.WORKBOOK_REVISIONS)
                contract = mixed_mock.CONTRACTS[revision]
                allocation = verify_ai._mixed_blueprint({"blueprint_revision": revision})
                self.assertEqual(mixed_mock.expected_lessons(contract), set(allocation))
                self.assertEqual((15, count, 60), (contract["app_through"], contract["count"], contract["minutes"]))
                self.assertEqual(2, allocation["a15"])
                if mid == "m21":
                    self.assertEqual({1}, {n for lid, n in allocation.items() if lid != "a15"})
                else:
                    old = verify_ai._mixed_blueprint({"blueprint_revision": f"workbook-{mid}-v{int(version[1:]) - 1}"})
                    self.assertEqual(dict(old, a15=2), allocation)

    def test_lesson14_workbooks_keep_their_lesson_allocations(self):
        for mid, version, count in (("m18", "v2", 36), ("m19", "v2", 34), ("m20", "v1", 32)):
            revision = f"workbook-{mid}-{version}"
            with self.subTest(revision=revision):
                self.assertIn(revision, mixed_mock.WORKBOOK_REVISIONS)
                contract = mixed_mock.CONTRACTS[revision]
                allocation = verify_ai._mixed_blueprint({"blueprint_revision": revision})
                self.assertEqual(mixed_mock.expected_lessons(contract), set(allocation))
                self.assertEqual((14, count, 60), (contract["app_through"], contract["count"], contract["minutes"]))
                self.assertEqual(2, allocation["a14"])
                if mid == "m20":
                    self.assertEqual({1}, {n for lid, n in allocation.items() if lid != "a14"})
                else:
                    old = verify_ai._mixed_blueprint({"blueprint_revision": f"workbook-{mid}-v1"})
                    self.assertEqual(dict(old, a14=2), allocation)

    def test_self_contained_stems(self):
        for stem in ("위 6번에서 나온 코드", "6번에서 작성한 코드", "앞 문항의 계산 결과", "(6번에서 구한 값)", "6번 문제의 배열"):
            with self.subTest(stem=stem):
                item = dict(id="q", kind="choice", level=1, stem=stem)
                self.assertTrue(verify_ai._coursework_problems("m", [item]))
        for stem in ("위 코드에서 반환하는 값", "다음 코드의 6번 줄에서 어떤 값이 나옵니까?"):
            item = dict(id="q", kind="choice", level=1, stem=stem)
            self.assertEqual(verify_ai._coursework_problems("m", [item]), [])

    def test_short_answers_and_single_choice(self):
        items = [dict(id=str(i), kind="choice", level=2, stem="값을 고르세요.") for i in range(20)]
        for item in items[:3]:
            item.update(kind="blank", blanks=[{}])
        self.assertEqual(verify_ai._coursework_problems("m", items), [])
        items[3].update(kind="blank", blanks=[{}, {}])
        items[4]["multi"] = True
        problems = verify_ai._coursework_problems("m", items)
        self.assertTrue(any("3의 기초 단답형" in p for p in problems))
        self.assertTrue(any("4는 보기 하나" in p for p in problems))
        self.assertTrue(any("15%" in p for p in problems))

    def test_previous_question_in_options_and_advanced_level(self):
        item = dict(id="q", kind="choice", level=3, stem="결과를 고르세요.",
                    options=[{"text": "앞 문항에서 고른 값"}])
        problems = verify_ai._coursework_problems("m", [item])
        self.assertTrue(any("이 지문에 적으세요" in p for p in problems))
        self.assertTrue(any("한 단계 적용" in p for p in problems))


class MixedValidationTest(unittest.TestCase):
    mid = 'm4'
    app_lessons = 3
    revision = 'mixed32-blueprint-v1'
    blueprint = None
    variation_types = None

    def setUp(self):
        self.fixture = legacy.ValidationTest()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.bank = self.fixture.bank
        index = self.fixture.read('index.json')
        for n in range(1, self.app_lessons + 1):
            self.add_app_lesson(index, n)
        self.spec = dict(id=self.mid, title='혼합 검증', count=32, minutes=120, range=[1,17], window=[],
                         scope='mixed', courses=['intro','app'], course_counts={'intro':16,'app':16},
                         blueprint=dict(self.blueprint or verify_ai.MIXED_BLUEPRINT), blueprint_revision=self.revision)
        self.meta = dict(self.spec, format=1, draft=True, time_basis='연습 기본 시간입니다. 공식 시간은 아닙니다.')
        if self.variation_types:
            self.meta['variation_types'] = list(self.variation_types)
        index['mocks'].append(self.spec)
        self.fixture.write('index.json', index)
        lessons = [lid for lid, count in self.spec['blueprint'].items() for _ in range(count)]
        self.items = []
        for n, lid in enumerate(lessons):
            app = lid.startswith('a')
            no = int(lid[1:])
            unit = ('a%da' if app else '%da') % no
            fid = ('FA%02d-20' if app else 'F%02d-20') % no
            item = dict(id='%s-%02d' % (self.mid, n+1), lesson=lid, course='app' if app else 'intro', unit=unit, step=unit+'/1',
                        facts=[fid], sourcefacts=[{'lesson':lid,'id':fid}], related_sources=[],
                        ref=[('응용 %d차시 슬 p1' if app else '%d차시 슬 p1') % no],
                        family='mixed-case-%d' % n, concept='연산 비교', topic='연산 비교',
                        level=1 if n<8 else 2 if n<24 else 3, format='short_calculation' if n<16 else 'concept_judgment',
                        transferaxis='comparison', conditions=['입력을 고정함'], level_reason='연산 조건을 비교함.',
                        blueprint_revision=self.revision, explain='입력과 연산의 조건을 비교합니다.')
            if self.variation_types:
                item['transferaxis'] = self.variation_types[n % len(self.variation_types)]
            if n<16:
                item.update(kind='blank', stem='mixed_case_%d cobalt quartz의 값을 쓰세요. ____' % n,
                            blanks=[{'mode':'number','answer':['2']}], allowed_answers=[['2']])
            else:
                item.update(kind='choice', stem='mixed_case_%d copper velvet에서 옳은 것을 고르세요.' % n,
                            pick='right', multi=False, options=[{'text':'조건 %d' % k,'ok':k==0,
                            'why':'입력 조건을 비교합니다.','aim':'입력 혼동'} for k in range(4)])
            self.items.append(item)
        self.save()

    def add_app_lesson(self, index, n):
        """개론 n차시 자료를 복사해 응용 n차시를 만듦. index는 호출한 쪽에서 저장함."""
        old, lid, page = 'i%02d' % n, 'a%02d' % n, 'al%02d' % n
        entry = dict(index['lessons'][n-1], id=lid, page=page, course='app')
        index['lessons'].append(entry)
        index['pages'].append({'id': page, 'title': '응용 검증 차시'})
        index['order'].append(page)
        for source, dest in (('learn/l%02d' % n, 'learn/'+page), ('items/'+old, 'items/'+lid)):
            for path in (self.bank/source).rglob('*'):
                if path.is_file():
                    text = path.read_text(encoding='utf-8').replace(old, lid).replace('l%02d' % n, page)
                    text = text.replace('F%02d-' % n, 'FA%02d-' % n).replace('%da' % n, 'a%da' % n)
                    text = text.replace('%d차시' % n, '응용 %d차시' % n)
                    self.fixture.text(str(Path(dest)/path.relative_to(self.bank/source)), text)

    def publish_app_lesson(self, n):
        """회차를 만든 뒤 공개된 응용 차시를 목록에 더함."""
        index = self.fixture.read('index.json')
        self.add_app_lesson(index, n)
        self.fixture.write('index.json', index)

    def save(self):
        self.fixture.write('mocks/'+self.mid+'/meta.json', self.meta)
        self.fixture.write('mocks/'+self.mid+'/work/items.json', {'format':1,'items':self.items})

    def verify(self, *args):
        output = io.StringIO()
        code = verify_ai.main([self.mid,'--bank',str(self.bank),'--seeds','2']+list(args), output)
        return code, output.getvalue()

    def test_native_parser_preserves_mixed_metadata_and_draft_is_checked(self):
        parsed = next(m for m in bank.read_index(str(self.bank))['mocks'] if m['id']==self.mid)
        for key in ('scope','courses','course_counts','blueprint','blueprint_revision'):
            self.assertEqual(self.spec[key], parsed[key])
        code, output = self.verify()
        self.assertEqual(0, code, output)

    def test_actual_counts_levels_and_kinds_cannot_follow_forged_metadata(self):
        original = copy.deepcopy(self.items)
        for field, value in (('course','app'),('lesson','i02'),('level',2),('kind','choice')):
            with self.subTest(field=field):
                self.items = copy.deepcopy(original)
                self.items[0][field] = value
                if field == 'kind':
                    self.items[0].update(options=copy.deepcopy(self.items[-1]['options']), pick='right')
                self.save()
                code, output = self.verify()
                self.assertEqual(1, code, output)
                self.assertIn('실제 '+field+' 배분', output)

    def test_sourcefacts_course_range_and_related_errata_are_checked(self):
        row = self.items[0]
        row['related_sources'] = [{'lesson':'i10','facts':['F10-20']}]
        row['sourcefacts'].append({'lesson':'i10','id':'F10-20'})
        self.save()
        self.assertEqual(0, self.verify()[0])
        path = 'items/i10/work/facts.json'
        data = self.fixture.read(path)
        next(f for f in data['facts'] if f['id']=='F10-20')['errata'] = ['X10-01']
        self.fixture.write(path, data)
        self.assertIn('정정 근거 사실 i10/F10-20', self.verify()[1])
        row['related_sources'][0]['lesson'] = 'a%02d' % (self.app_lessons + 1)
        self.save()
        self.assertIn('공개 범위', self.verify()[1])
        row['related_sources'] = []
        self.save()
        self.assertIn('sourcefacts가', self.verify()[1])

    def test_document_ref_must_exist_in_that_lesson_fact(self):
        row = self.items[0]
        row['ref'] = ['https://example.invalid/confirmed']
        self.save()
        self.assertEqual(1, self.verify()[0])
        data = self.fixture.read('items/i01/work/facts.json')
        next(f for f in data['facts'] if f['id']==row['facts'][0])['where'] = row['ref']
        self.fixture.write('items/i01/work/facts.json', data)
        self.assertEqual(0, self.verify()[0])

    def test_draft_blocks_signing_then_temporary_release_roundtrips_seal_and_review(self):
        code, output = self.verify('--sign', *legacy.NAMES)
        self.assertEqual(1, code, output)
        self.assertIn('초안 상태', output)
        self.assertFalse((self.bank/'mocks'/self.mid/'work/review.json').exists())
        self.meta['draft'] = False
        self.save()
        self.assertEqual(1, self.verify('--require-review')[0])
        code, output = self.verify('--sign', *legacy.NAMES)
        self.assertEqual(0, code, output)
        with redirect_stdout(io.StringIO()):
            ai_seal.seal(str(self.bank/'mocks'/self.mid), self.mid)
        self.assertFalse((self.bank/'mocks'/self.mid/'work/items.json').exists())
        code, output = self.verify('--require-review')
        self.assertEqual(0, code, output)
        self.meta['blueprint_revision'] = 'test-v2'
        self.fixture.write('mocks/'+self.mid+'/meta.json', self.meta)
        self.assertEqual(1, self.verify('--require-review')[0])

    def test_duplicate_with_legacy_fails_without_extending_fact_reuse_rule(self):
        original = self.fixture.read('mocks/m1/work/items.json')['items'][0]
        self.items[0].update(stem=original['stem'], blanks=original['blanks'], allowed_answers=[b['answer'] for b in original['blanks']])
        self.save()
        self.assertIn('회차 간 같은 문항', self.verify()[1])


class Applied04MixedValidationTest(MixedValidationTest):
    mid = 'm6'
    app_lessons = 4
    revision = 'mixed32-applied04-v1'
    blueprint = dict({'i%02d' % n: 1 for n in range(1, 18) if n != 10}, a01=4, a02=4, a03=4, a04=4)
    variation_types = ['condition', 'application', 'code_analysis', 'comparison']

    def update_index(self):
        index = self.fixture.read('index.json')
        index['mocks'] = [self.spec if row['id'] == self.mid else row for row in index['mocks']]
        self.fixture.write('index.json', index)

    def test_revision_rejects_forged_blueprint_even_when_items_match_it(self):
        self.spec['blueprint'] = dict(self.blueprint, a01=5, a04=3)
        self.meta['blueprint'] = dict(self.spec['blueprint'])
        target = next(item for item in self.items if item['lesson'] == 'a01')
        moved = next(item for item in self.items if item['lesson'] == 'a04')
        for key in ('lesson', 'unit', 'step', 'facts', 'sourcefacts', 'ref'):
            moved[key] = copy.deepcopy(target[key])
        self.update_index()
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('blueprint', output)
        self.assertIn('실제 lesson 배분', output)

    def test_legacy_revision_cannot_declare_the_applied04_blueprint(self):
        self.spec['blueprint_revision'] = self.meta['blueprint_revision'] = 'mixed32-transfer-v1'
        for item in self.items:
            item['blueprint_revision'] = self.spec['blueprint_revision']
        self.update_index()
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('blueprint', output)

    def test_applied04_supporting_facts_are_checked_and_applied05_is_rejected(self):
        row = self.items[0]
        row['related_sources'] = [{'lesson':'a04', 'facts':['FA04-20']}]
        row['sourcefacts'].append({'lesson':'a04', 'id':'FA04-20'})
        self.save()
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.publish_app_lesson(5)
        row['related_sources'] = [{'lesson':'a05', 'facts':['FA05-20']}]
        row['sourcefacts'][-1] = {'lesson':'a05', 'id':'FA05-20'}
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('공개 범위', output)

    def test_each_course_must_cover_all_four_variation_types(self):
        original = copy.deepcopy(self.items)
        for course in ('intro', 'app'):
            with self.subTest(course=course):
                self.items = copy.deepcopy(original)
                for item in self.items:
                    if item['course'] == course:
                        item['transferaxis'] = 'condition'
                self.save()
                code, output = self.verify()
                self.assertEqual(1, code, output)
                self.assertIn(course+' 문항에 변형 유형', output)

    def test_missing_variation_types_are_rejected(self):
        self.meta.pop('variation_types')
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('variation_types', output)

    def test_unknown_revision_is_rejected(self):
        self.spec['blueprint_revision'] = self.meta['blueprint_revision'] = 'mixed32-unregistered-v1'
        for item in self.items:
            item['blueprint_revision'] = self.spec['blueprint_revision']
        self.update_index()
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('blueprint_revision', output)

    def test_revision_that_is_not_text_fails_without_raising(self):
        self.spec['blueprint_revision'] = self.meta['blueprint_revision'] = ['mixed32-applied04-v1']
        self.update_index()
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('blueprint_revision이 등록되지 않았습니다', output)

    def test_lesson_practice_cannot_be_reused_as_an_exam_question(self):
        practice = self.fixture.read('items/a04/work/items.json')['items'][0]
        self.items[-1]['stem'] = practice['stem']
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('연습 지문 토큰 자카드', output)


class PublishedSecretCheckTest(unittest.TestCase):
    def test_published_content_passes_the_unchanged_secret_scanner(self):
        root=Path(__file__).resolve().parents[1]/'ai'
        verifier=verify_ai.Verifier(None,io.StringIO())
        verify_ai.check_secrets(verifier,str(root))
        self.assertEqual([],verifier.failures)
        self.assertIsNotNone(verify_ai.SECRET.search('sk-'+'test'*8))


class AdditionalMixedExamTest(unittest.TestCase):
    def test_new_mixed_exam_keeps_count_source_draft_and_duplicate_checks(self):
        old = MixedValidationTest()
        old.setUp()
        old.meta['draft'] = False
        old.save()
        self.addCleanup(old.doCleanups)
        index = old.fixture.read('index.json')
        spec = dict(old.spec, id='m5', blueprint_revision='mixed32-transfer-v1')
        index['mocks'].append(spec)
        old.fixture.write('index.json', index)
        axes = ['condition', 'application', 'code_analysis', 'comparison']
        meta = dict(spec, format=1, draft=True, time_basis='연습 시간입니다.', variation_types=axes)
        items = copy.deepcopy(old.items)
        for n, item in enumerate(items):
            item['transferaxis'] = axes[n % 4]
            item['id'] = item['id'].replace('m4-', 'm5-')
            item['blueprint_revision'] = 'mixed32-transfer-v1'
            item['stem'] = '달라진 조건을 비교합니다. ' + item['stem']
        old.fixture.write('mocks/m5/meta.json', meta)
        old.fixture.write('mocks/m5/work/items.json', {'items': items})

        def verify(*args):
            output = io.StringIO()
            code = verify_ai.main(['m5', '--bank', str(old.bank), '--seeds', '2', *args], output)
            return code, output.getvalue()

        code, output = verify()
        self.assertEqual(0, code, output)
        self.assertIn('초안 상태', verify('--sign', *legacy.NAMES)[1])
        items[0]['stem'] = old.items[0]['stem']
        old.fixture.write('mocks/m5/work/items.json', {'items': items})
        self.assertIn('회차 간 같은 문항', verify()[1])
        items[0]['course'] = 'app'
        old.fixture.write('mocks/m5/work/items.json', {'items': items})
        self.assertIn('실제 course 배분', verify()[1])

    def test_legacy_blueprint_rejects_supporting_facts_from_applied04_published_later(self):
        old = MixedValidationTest()
        old.setUp()
        self.addCleanup(old.doCleanups)
        old.publish_app_lesson(4)
        code, output = old.verify()
        self.assertEqual(0, code, output)
        row = old.items[0]
        row['related_sources'] = [{'lesson':'a04', 'facts':['FA04-20']}]
        row['sourcefacts'].append({'lesson':'a04', 'id':'FA04-20'})
        old.save()
        code, output = old.verify()
        self.assertEqual(1, code, output)
        self.assertIn('공개 범위', output)

    def test_variation_types_are_required_by_revision_for_a_later_exam_id(self):
        later = Applied04MixedValidationTest()
        later.mid = 'm7'
        later.setUp()
        self.addCleanup(later.doCleanups)
        code, output = later.verify()
        self.assertEqual(0, code, output)
        later.meta.pop('variation_types')
        later.save()
        code, output = later.verify()
        self.assertEqual(1, code, output)
        self.assertIn('variation_types', output)

    def test_unfinished_mixed_draft_does_not_block_published_exam_and_cannot_be_signed(self):
        old = MixedValidationTest()
        old.setUp()
        self.addCleanup(old.doCleanups)
        index = old.fixture.read('index.json')
        spec = dict(old.spec, id='m7')
        index['mocks'].append(spec)
        old.fixture.write('index.json', index)
        old.fixture.write('mocks/m7/meta.json', dict(spec, format=1, draft=True, time_basis='연습 시간입니다.'))
        old.meta['draft'] = False
        old.save()
        code, output = old.verify()
        self.assertEqual(0, code, output)
        opts = type('Options', (), {'sign': True, 'require_review': False})()
        output = io.StringIO()
        verifier = verify_ai.Verifier(opts, output)
        verify_ai.signature_step(verifier, str(old.bank), 'm7', str(old.bank/'mocks/m7'))
        self.assertIn('초안 상태', output.getvalue())


CODE_STARTER = 'def out_size(w, f, p, s):\n    if f == w:\n        return 1\n    ____\n    return size'
CODE_SOLUTION = ['size = (w - f + 2 * p) // s + 1']
CODE_BOUNDARIES = ['홀수 크기', '나누어떨어지지 않는 간격']
CODE_EXAMPLES = [{'args': [32, 3, 1, 1], 'expected': 32}, {'args': [28, 5, 0, 1], 'expected': 24}]
CODE_TESTS = [{'args': [7, 3, 0, 2], 'expected': 3}, {'args': [9, 4, 1, 2], 'expected': 4},
              {'args': [224, 11, 2, 4], 'expected': 55}, {'args': [13, 3, 1, 3], 'expected': 5},
              {'args': [64, 7, 3, 2], 'expected': 32}, {'args': [17, 6, 2, 3], 'expected': 6}]


class CodeItemVerifyTest(unittest.TestCase):
    """혼합 회차 32번을 코드 작성 문항으로 바꿔 꼴 검사·출제 검증·재풀이 채점과 메시지 규칙을 봄.
    32문항 계약은 코드 작성을 받지 않으므로 실제 kind 배분 실패는 따로 빼고 셈."""

    def setUp(self):
        self.old = MixedValidationTest()
        self.old.setUp()
        self.addCleanup(self.old.doCleanups)
        row = self.old.items[31]
        for key in ('options', 'pick', 'multi'):
            row.pop(key)
        row.update(kind='code', stem='합성곱 출력 크기를 돌려주는 함수 out_size를 완성하세요.', solution=list(CODE_SOLUTION),
                   boundaries=list(CODE_BOUNDARIES), code={'starter': CODE_STARTER, 'entry': 'out_size', 'examples': copy.deepcopy(CODE_EXAMPLES),
                         'tests': copy.deepcopy(CODE_TESTS), 'limit_ms': 2000, 'tol': None})
        self.row = row

    def check(self, *args):
        self.old.save()
        output = io.StringIO()
        v = verify_ai.Verifier(verify_ai.parse_args(['--bank', str(self.old.bank), '--seeds', '2', *args]), output)
        spec = next(m for m in bank.read_index(str(self.old.bank))['mocks'] if m['id'] == 'm4')
        les = verify_ai.check_mock(v, str(self.old.bank), spec, {}, None)
        messages = [message for _, _, message in v.failures if '실제 kind 배분' not in message]
        return messages, output.getvalue(), les, v

    def hidden_texts(self):
        public = set().union(*(verify_ai._value_texts(case) for case in self.row['code']['examples']))
        return {text for case in self.row['code']['tests'] for text in verify_ai._value_texts(case)} - public

    def assert_no_hidden(self, text):
        flat = ''.join(text.split())
        for hidden in self.hidden_texts():
            self.assertNotIn(hidden, flat)

    def test_synthetic_code_item_passes_and_is_graded_by_the_resolver_answers(self):
        messages, output, les, v = self.check()
        self.assertEqual([], messages, output)
        self.assertIn('실제 kind 배분', output)
        self.assertIn('m4-32', [card['id'] for card in les.cards if card['kind'] == 'code'])
        path = self.old.bank / 'answers.json'
        for answer, correct in ((list(CODE_SOLUTION), 1), (['size = (w - f) // s + 1'], 0), (['a', 'b'], 0), ('size', 0)):
            with self.subTest(answer=answer):
                path.write_text(json.dumps({'m4-32': answer}), encoding='utf-8')
                graded = verify_ai.grade_answers(v, 'answers', str(path), [les], str(self.old.bank))
                self.assertEqual((1, correct), (graded['cards'], graded['correct']))

    def test_each_broken_code_item_fails_without_printing_hidden_values(self):
        def tests_like(expected):
            return [dict(case, expected=expected) for case in CODE_TESTS]
        same = [{'args': [64, 7, 3, 2], 'expected': 32}, {'args': [32, 5, 2, 1], 'expected': 32},
                {'args': [34, 3, 0, 1], 'expected': 32}, {'args': [63, 1, 0, 2], 'expected': 32},
                {'args': [32, 1, 0, 1], 'expected': 32}, {'args': [36, 5, 0, 1], 'expected': 32}]
        cases = (
            ('모르는 유형', {}, {'kind': 'essay'}, 'm4-32는 빈칸, 객관식, 코드 작성 가운데 하나여야 합니다.'),
            ('엔진이 읽지 못하는 꼴', {}, {'solution': CODE_SOLUTION * 2}, '코드 작성 꼴이 맞지 않습니다'),
            ('숨은 테스트 수', {'tests': CODE_TESTS[:5]}, None, '숨은 테스트는 6~10개'),
            ('예시 수', {'examples': CODE_EXAMPLES[:1]}, None, '예시는 2~3개'),
            ('입력 겹침', {'tests': [dict(CODE_TESTS[0], args=[32, 3, 1, 1])] + CODE_TESTS[1:]}, None,
             '숨은 테스트 1번 입력이 예시 입력과 같습니다'),
            ('반환 꼴', {'tests': CODE_TESTS[:5] + [dict(CODE_TESTS[5], expected={'size': 5})]}, None,
             '숨은 테스트 6번 기대값은 실행기가 돌려받을 수 없는 꼴'),
            ('None 반환', {'examples': [dict(CODE_EXAMPLES[0], expected=None), CODE_EXAMPLES[1]]}, None,
             '예시 1번 기대값은 실행기가'),
            ('지문 누출', {}, {'stem': '합성곱 출력 크기를 돌려주는 함수 out_size를 완성하세요. out_size(224, 11, 2, 4)도 확인합니다.'},
             'stem에 숨은 테스트 3번'),
            ('조건 누출', {}, {'conditions': ['입력 7, 3, 0, 2를 넣음']}, 'conditions에 숨은 테스트 1번'),
            ('모범 답안 오답', {'tests': CODE_TESTS[:2] + [dict(CODE_TESTS[2], expected=54)] + CODE_TESTS[3:]}, None,
             '숨은 테스트 3번에서 모범 답안이 틀립니다'),
            ('시작 코드 통과', {'tests': CODE_TESTS[:3] + [{'args': [5, 5, 0, 1], 'expected': 1}] + CODE_TESTS[4:]}, None,
             '시작 코드가 숨은 테스트 4번을 통과합니다'),
            ('첫 예시의 기대값만 돌려주는 답', {'tests': same}, None,
             '가짜 답(첫 예시의 기대값만 돌려주는 답)이 숨은 테스트를 모두 통과합니다. 첫 예시와 기대값이 다른 숨은 테스트를 넣으세요.'),
            ('빈 모범 답안 줄', {}, {'solution': ['']}, 'm4-32의 모범 답안 1번째 줄이 비어 있습니다.'),
            ('예시 오답', {'examples': [CODE_EXAMPLES[0], dict(CODE_EXAMPLES[1], expected=25)]}, None,
             '예시 2번에서 모범 답안이 틀립니다'),
            ('문장 끝 누출', {}, {'stem': '합성곱 출력 크기를 돌려주는 함수 out_size를 완성하세요. 입력은 224, 11, 2, 4.'},
             'stem에 숨은 테스트 3번'),
            ('3.10 문법', {}, {'solution': ['type Size = int; size = (w - f + 2 * p) // s + 1']}, 'Python 3.10 문법'),
            ('해설 누출', {}, {'explain': '입력 224, 11, 2, 4에서는 (224 - 11 + 4) // 4 + 1을 셉니다.'}, 'explain에 숨은 테스트 3번'),
            ('경계 누출', {}, {'boundaries': ['나누어떨어지지 않는 간격', '입력 [13, 3, 1, 3]']}, 'boundaries에 숨은 테스트 4번'),
            ('경계 없음', {}, {'boundaries': None}, 'm4-32의 boundaries를 글 목록으로 적으세요.'),
        )
        original = copy.deepcopy(self.row)
        for name, code, fields, expected in cases:
            with self.subTest(name=name):
                self.row.clear()
                self.row.update(copy.deepcopy(original))
                self.row['code'].update(copy.deepcopy(code))
                self.row.update(copy.deepcopy(fields or {}))
                messages, output, _, _ = self.check()
                self.assertTrue(any(expected in message for message in messages), output)
                self.assert_no_hidden(output)

    def test_sourcefacts_leak_is_found(self):
        self.row['sourcefacts'] = self.row['sourcefacts'] + [{'lesson': 'a03', 'id': '224,11,2,4'}]
        messages = [message for message, _ in verify_ai._code_form_problems(self.row)]
        self.assertIn('m4-32의 sourcefacts에 숨은 테스트 3번의 입력이나 기대값이 적혀 있습니다.', messages)

    def test_string_values_leak_in_any_quote_style(self):
        self.row['solution'] = ['out = s[::-1]']
        self.row['code'].update(starter='def flip(s):\n    ____\n    return out', entry='flip',
                                examples=[{'args': ['abc'], 'expected': 'cba'}, {'args': ['rokey'], 'expected': 'yekor'}],
                                tests=[{'args': [word], 'expected': word[::-1]}
                                       for word in ('hello', 'python', 'ab', 'level', 'tensor', 'data')])
        for stem, number in (("문자열을 뒤집습니다. 'hello' 를 넣으면 'olleh' 가 나옵니다.", 1),
                             ('문자열을 뒤집습니다. "hello" 를 넣으면 "olleh" 가 나옵니다.', 1),
                             ('문자열을 뒤집습니다. hello 를 넣으면 olleh 가 나옵니다.', 1),
                             ("문자열을 뒤집습니다. 'ab' 를 넣으면 'ba' 가 나옵니다.", 3),
                             ("문자열을 뒤집습니다. 'abc' 를 넣으면 'cba' 가 나옵니다.", None)):
            with self.subTest(stem=stem):
                self.row['stem'] = stem
                found = [number for message, number in verify_ai._code_form_problems(self.row) if 'stem에' in message]
                self.assertEqual([number] if number else [], found)

    def test_boundaries_must_be_a_list_of_texts(self):
        message = 'm4-32의 boundaries를 글 목록으로 적으세요. 목록 한 칸에 숨은 테스트로 확인하는 경계 하나를 적고, 빈 글은 두지 않습니다.'
        for value in ([], ['홀수 크기', ' '], ['홀수 크기', 3], '홀수 크기', {'경계': '홀수 크기'}):
            with self.subTest(value=value):
                self.row['boundaries'] = value
                self.assertIn((message, None), verify_ai._code_form_problems(self.row))
        self.row.pop('boundaries')
        self.assertIn((message, None), verify_ai._code_form_problems(self.row))

    def test_example_values_in_explain_and_boundaries_are_not_leaks(self):
        self.row['explain'] = '예시 out_size(32, 3, 1, 1)은 (32 - 3 + 2) // 1 + 1 = 32를 돌려줍니다. 간격이 2 이상이면 몫만 남깁니다.'
        self.row['boundaries'] = ['홀수 크기', '나누어떨어지지 않는 간격', '예시 [28, 5, 0, 1]과 같은 패딩 0']
        self.assertEqual([], verify_ai._code_form_problems(self.row))

    def test_number_leak_needs_number_boundaries(self):
        self.row['stem'] = '합성곱 출력 크기를 돌려주는 함수입니다. 예: out_size(77, 3, 0, 21) 처럼 부릅니다.'
        self.assertEqual([], verify_ai._code_form_problems(self.row))

    def test_table_of_example_answers_must_fail_a_hidden_test(self):
        """입력 겹침 검사가 먼저 막는 경우라 실행 검사만 따로 부름."""
        self.row['code']['tests'] = copy.deepcopy(CODE_EXAMPLES) * 3
        messages = [message for message, _ in verify_ai._code_run_problems(self.row)]
        self.assertIn('m4-32의 가짜 답(예시 입력과 기대값을 표로 외운 답)이 숨은 테스트를 모두 통과합니다. '
                      '예시와 다른 입력을 숨은 테스트에 넣으세요.', messages)
        self.assertFalse(any('첫 예시의 기대값만' in message for message in messages), messages)

    def test_same_expected_values_report_only_the_constant_answer(self):
        """입력은 모두 예시와 다르고 기대값이 모두 첫 예시와 같으면 표 답도 통과하지만 입력을 바꾸라는 안내는 틀린 처방임."""
        self.row['code']['tests'] = [dict(case, expected=32) for case in CODE_TESTS]
        messages = [message for message, _ in verify_ai._code_run_problems(self.row) if '가짜 답' in message]
        self.assertEqual(['m4-32의 가짜 답(첫 예시의 기대값만 돌려주는 답)이 숨은 테스트를 모두 통과합니다. '
                          '첫 예시와 기대값이 다른 숨은 테스트를 넣으세요.'], messages)

    def test_solution_must_finish_in_a_quarter_of_the_limit_and_repeat_its_result(self):
        self.row['code']['limit_ms'] = 400
        self.row['solution'] = ['import time; time.sleep(0.15); size = (w - f + 2 * p) // s + 1']
        messages, output, _, _ = self.check()
        self.assertIn('m4-32의 숨은 테스트 1번에서 모범 답안 호출이 시간 제한의 4분의 1(100ms)을 넘깁니다.', messages, output)
        self.assertFalse(any('모범 답안이 틀립니다' in message for message in messages), output)
        self.row['solution'] = list(CODE_SOLUTION)
        real = verify_ai.mock_code.grade

        def flaky(item, lines, workers=None):
            result = real(item, lines, workers)
            if item['code'].get('limit_ms') == 100 and lines == CODE_SOLUTION:
                result = dict(result, result='stuck', cases=[{'status': 'wrong', 'reason': '돌려준 값이 다릅니다.'}] * 6)
            return result
        with mock.patch.object(verify_ai.mock_code, 'grade', flaky):
            messages, output, _, _ = self.check()
        self.assertEqual(['m4-32의 모범 답안을 두 번 돌린 결과가 다릅니다.'], messages, output)

    def test_hidden_values_appear_only_with_the_author_option(self):
        self.row['code']['tests'][2]['expected'] = 54
        self.row['code']['tests'][4]['expected'] = 33
        messages, output, _, _ = self.check()
        self.assertIn('m4-32의 숨은 테스트 3번에서 모범 답안이 틀립니다. 돌려준 값이 다릅니다.', messages, output)
        self.assert_no_hidden(output)
        how = '걸린 숨은 테스트의 입력과 기대값은 출제자 컴퓨터에서 python tools/verify_ai.py m4 --show-hidden-tests 로 확인합니다.'
        self.assertEqual(1, output.count(how), output)
        messages, output, _, _ = self.check('--show-hidden-tests')
        self.assertIn('숨은 테스트 3번 입력 [224, 11, 2, 4], 기대값 54', output)
        self.assertNotIn(how, output)

    def test_how_to_see_hidden_values_is_not_printed_without_numbered_failures(self):
        self.row['code']['examples'] = CODE_EXAMPLES[:1]
        messages, output, _, _ = self.check()
        self.assertTrue(any('예시는 2~3개' in message for message in messages), output)
        self.assertNotIn('--show-hidden-tests', output)


ALL44_FORMATS = ['choice'] * 16 + ['bug'] * 5 + ['order'] * 3 + ['blank'] * 8 + ['predict'] * 8 + ['code'] * 4
ALL44_LEVELS = [1] * 11 + [2] * 20 + [3] * 9 + [2, 2, 3, 3]


ALL46 = dict(legacy.ALL44, i11=3, a01=3, a05=2, a06=3)
ALL46_FORMATS = ['choice'] * 17 + ['bug'] * 5 + ['order'] * 3 + ['blank'] * 8 + ['predict'] * 9 + ['code'] * 4
ALL46_LEVELS = [1] * 11 + [2] * 22 + [3] * 9 + [2, 2, 3, 3]
A06_SCORES = (57, 7, 2, 3, 1)


def all44_items(mid, fact_no=20, revision='all44-v1', blueprint=None, formats=ALL44_FORMATS, levels=ALL44_LEVELS):
    """allocate 배분대로 44문항을 만듦. 코드 작성 4문항은 level 2 둘, level 3 둘이고 맨 뒤에 둠.
    blueprint·formats·levels 를 주면 그 배분과 형식 표로 만듦(46문항 회차)."""
    lessons = [lid for lid, count in (blueprint or legacy.ALL44).items() for _ in range(count)]
    items = []
    for n, (lid, form, level) in enumerate(zip(lessons, formats, levels)):
        app = lid.startswith('a')
        no = int(lid[1:])
        unit = ('a%da' if app else '%da') % no
        fid = ('FA%02d-%02d' if app else 'F%02d-%02d') % (no, fact_no)
        marker = '%s_case_%d' % (mid, n)
        item = dict(id='%s-%02d' % (mid, n + 1), lesson=lid, course='app' if app else 'intro', unit=unit, step=unit + '/1',
                    facts=[fid], sourcefacts=[{'lesson': lid, 'id': fid}], related_sources=[],
                    ref=[('응용 %d차시 슬 p1' if app else '%d차시 슬 p1') % no], family='all-case-%d' % n,
                    concept='연산 비교', topic='연산 비교', level=level, format=form, transferaxis='comparison',
                    conditions=['입력을 고정함'], level_reason='연산 조건을 비교함.', blueprint_revision=revision,
                    explain='입력과 연산의 조건을 비교합니다.')
        if form in ('blank', 'predict'):
            item.update(kind='blank', stem='%s cobalt quartz의 값을 쓰세요. ____' % marker,
                        blanks=[{'mode': 'number', 'answer': ['2']}], allowed_answers=[['2']])
        elif form == 'code':
            item.update(kind='code', stem='%s 합성곱 출력 크기를 돌려주는 함수 out_size를 완성하세요.' % marker,
                        solution=list(CODE_SOLUTION), boundaries=list(CODE_BOUNDARIES),
                        code={'starter': CODE_STARTER, 'entry': 'out_size', 'examples': copy.deepcopy(CODE_EXAMPLES),
                              'tests': copy.deepcopy(CODE_TESTS), 'limit_ms': 2000, 'tol': None})
        else:
            item.update(kind='choice', stem='%s copper velvet에서 옳은 것을 고르세요.' % marker, pick='right', multi=False,
                        options=[{'text': '조건 %d' % k, 'ok': k == 0, 'why': '입력 조건을 비교합니다.', 'aim': '입력 혼동'}
                                 for k in range(4)])
        items.append(item)
    return items


class AllLessonValidationTest(unittest.TestCase):
    """개론 1~17차시와 응용 1~5차시를 모두 담은 44문항 합성 회차(all44-v1)의 계약 검사.
    코드 작성 문항의 실행 검사는 CodeItemVerifyTest 가 맡으므로 통과 확인 한 번만 실제로 돌리고 나머지는 건너뜀."""
    mid = 'm11'

    def setUp(self):
        self.fixture = legacy.ValidationTest()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.bank = self.fixture.bank
        index = self.fixture.read('index.json')
        for n in range(1, 6):
            self.add_app_lesson(index, n)
        self.spec = self.round_spec(self.mid)
        # 44문항 합성 회차는 공개 당시의 22차시 배분을 씀.
        scores = {lid: score for lid, score in verify_ai.ai_mock_rules.LESSON_SCORES.items() if lid in legacy.ALL44}
        patcher = mock.patch.object(verify_ai.ai_mock_rules, 'LESSON_SCORES', scores)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.meta = dict(self.spec, format=1, draft=True, time_basis='연습 기본 시간입니다. 공식 시간은 아닙니다.', round_set=1)
        self.meta.pop('hidden')
        index['mocks'].append(self.spec)
        self.fixture.write('index.json', index)
        self.items = all44_items(self.mid)
        self.save()

    def round_spec(self, mid):
        return dict(id=mid, title='모의고사', count=44, minutes=120, range=[1, 17], window=[], scope='mixed',
                    courses=['intro', 'app'], course_counts={'intro': 31, 'app': 13}, blueprint=dict(legacy.ALL44),
                    blueprint_revision='all44-v1', hidden=True)

    add_app_lesson = MixedValidationTest.add_app_lesson
    publish_app_lesson = MixedValidationTest.publish_app_lesson

    def save(self):
        self.fixture.write('mocks/'+self.mid+'/meta.json', self.meta)
        self.fixture.write('mocks/'+self.mid+'/work/items.json', {'format': 1, 'items': self.items})

    def update_index(self):
        index = self.fixture.read('index.json')
        index['mocks'] = [self.spec if row['id'] == self.mid else row for row in index['mocks']]
        self.fixture.write('index.json', index)

    def verify(self, *args, run_code=False):
        output = io.StringIO()
        argv = [self.mid, '--bank', str(self.bank), '--seeds', '2'] + list(args)
        if run_code:
            code = verify_ai.main(argv, output)
        else:
            with mock.patch.object(verify_ai, '_code_run_problems', return_value=[]):
                code = verify_ai.main(argv, output)
        return code, output.getvalue()

    def assert_fails(self, text):
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn(text, output)

    def test_synthetic_all44_round_passes_with_real_code_checks(self):
        self.assertEqual(legacy.ALL44, verify_ai._mixed_blueprint(self.spec))
        code, output = self.verify(run_code=True)
        self.assertEqual(0, code, output)
        self.assertIn('OK: 묶음 1개 통과, 경고 0개', output)

    def test_contract_counts_ids_and_formats_fail_one_by_one(self):
        original = copy.deepcopy(self.items)

        def retag(rows, n, **fields):
            rows[n].update(fields)

        cases = (
            ('format 수', lambda rows: retag(rows, 0, format='bug'), '실제 format 배분'),
            ('kind 수', lambda rows: rows[24].update(kind='choice', format='choice', pick='right', multi=False,
                                                     options=copy.deepcopy(rows[0]['options'])), '실제 kind 배분'),
            ('format과 kind', lambda rows: (retag(rows, 0, format='blank'), retag(rows, 24, format='choice')),
             'm11-01의 format은 kind가 choice일 때 choice, bug, order 가운데 하나여야 합니다.'),
            ('m4 꼴 format', lambda rows: retag(rows, 0, format='concept_judgment'), 'm11-01의 format은 kind가 choice일 때'),
            ('코드 작성 format', lambda rows: retag(rows, 40, format='blank'), 'm11-41의 format은 kind가 code일 때 code여야 합니다.'),
            ('과정 수', lambda rows: retag(rows, 0, course='app'), '실제 course 배분'),
            ('level', lambda rows: retag(rows, 0, level=2), '실제 level 배분'),
            ('코드 작성 level', lambda rows: (retag(rows, 42, level=2), retag(rows, 11, level=3)),
             'm11의 코드 작성 문항은 level 2 2개, level 3 2개여야 합니다. 지금은 level 2 3개, level 3 1개입니다.'),
            ('문항 id', lambda rows: retag(rows, 43, id='m11-45'),
             'm11의 문항 ID가 retired_items 없이 사라졌습니다: m11-44. 처음 낸 회차는 retired_items 없이 m11-01부터 m11-44까지 한 번씩 쓰세요.'),
        )
        for name, edit, expected in cases:
            with self.subTest(name=name):
                self.items = copy.deepcopy(original)
                edit(self.items)
                self.save()
                self.assert_fails(expected)

    def test_item_ids_keep_retire_and_continue_in_a_round(self):
        """뺀 문항 m11-10 을 retired_items 에 적고 새 문항에 m11-45 를 주면 통과함. 적지 않으면 사라진 ID 로,
        뺀 ID 를 다시 쓰면 다시 쓴 ID 로 실패함."""
        original = copy.deepcopy(self.items)
        self.items[9]['id'] = 'm11-45'
        self.meta['retired_items'] = ['m11-10']
        self.save()
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.meta.pop('retired_items')
        self.save()
        self.assert_fails('m11의 문항 ID가 retired_items 없이 사라졌습니다: m11-10.')
        self.items = original
        self.meta['retired_items'] = ['m11-10']
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('m11의 retired_items에 있는 뺀 문항 ID를 다시 썼습니다: m11-10.', output)
        self.assertNotIn('사라졌습니다', output)

    def test_all46_round_with_a06_passes_after_retiring_and_adding_ids(self):
        """a06 이 공개되고 LESSON_SCORES 에 a06 값이 들어간 뒤의 46문항 회차. 44문항에서 m11-10 을 빼고 m11-45~m11-47 을 더함."""
        self.publish_app_lesson(6)
        self.spec = dict(self.round_spec(self.mid), count=46, course_counts={'intro': 32, 'app': 14}, blueprint=dict(ALL46),
                         blueprint_revision='all46-v1')
        self.meta = dict(self.spec, format=1, draft=True, time_basis='연습 기본 시간입니다. 공식 시간은 아닙니다.', round_set=1,
                         retired_items=['m11-10'])
        self.meta.pop('hidden')
        self.update_index()
        self.items = all44_items(self.mid, revision='all46-v1', blueprint=ALL46, formats=ALL46_FORMATS, levels=ALL46_LEVELS)
        self.items[9]['id'] = 'm11-47'
        self.save()
        scores = dict(verify_ai.ai_mock_rules.LESSON_SCORES, a06=A06_SCORES)
        with mock.patch.object(verify_ai.ai_mock_rules, 'LESSON_SCORES', scores):
            self.assertEqual(ALL46, verify_ai._mixed_blueprint(self.spec))
            code, output = self.verify()
        self.assertEqual(0, code, output)
        self.assertIn('OK: 묶음 1개 통과, 경고 0개', output)

    def test_all46_contract_matches_allocate_and_format_table(self):
        contract = verify_ai.mixed_mock.CONTRACTS['all46-v1']
        rules = verify_ai.ALL_LESSON_RULES['all46-v1']
        result = verify_ai.ai_mock_rules.allocate(dict(verify_ai.ai_mock_rules.LESSON_SCORES, a06=A06_SCORES), 46)
        self.assertEqual(ALL46, result)
        courses = {'intro': sum(n for lid, n in result.items() if lid[0] == 'i'),
                   'app': sum(n for lid, n in result.items() if lid[0] == 'a')}
        self.assertEqual((46, 120, courses, True),
                         (contract['count'], contract['minutes'], contract['course_counts'], contract['all_lessons']))
        self.assertEqual((46, 46, 4), (sum(rules['format'].values()), sum(rules['level'].values()),
                                       sum(rules['code_level'].values())))

    def test_declared_contract_must_follow_registry_and_allocate(self):
        target = next(item for item in self.items if item['lesson'] == 'i04')
        moved = next(item for item in self.items if item['lesson'] == 'i05')
        for key in ('lesson', 'unit', 'step', 'facts', 'sourcefacts', 'ref'):
            moved[key] = copy.deepcopy(target[key])
        self.spec['blueprint'] = dict(legacy.ALL44, i04=4, i05=1)
        self.meta['blueprint'] = dict(self.spec['blueprint'])
        self.update_index()
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('m11 index의 blueprint가 혼합 배분과 일치하지 않습니다.', output)
        self.assertIn('실제 lesson 배분', output)
        self.spec = self.round_spec(self.mid)
        self.spec['count'] = self.meta['count'] = 32
        self.meta['blueprint'] = dict(legacy.ALL44)
        self.update_index()
        self.save()
        self.assert_fails('m11 index의 count가 혼합 배분과 일치하지 않습니다.')

    def test_code_level_rule_passes_in_any_order(self):
        """코드 작성 문항의 level 순서만 바꾸면 회차 전체 level 수도 같아 실패하지 않음."""
        for row, level in zip(self.items[40:], (3, 2, 3, 2)):
            row['level'] = level
        self.save()
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.assertNotIn('코드 작성 문항은 level', output)

    def test_contract_count_must_match_exam_size_of_scored_lessons(self):
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.assertNotIn('계산한 문항 수', output)
        scores = dict(verify_ai.ai_mock_rules.LESSON_SCORES, a06=(40, 6, 1, 1, 0))
        with mock.patch.object(verify_ai.ai_mock_rules, 'LESSON_SCORES', scores):
            self.assert_fails('m11의 배분 버전 all44-v1은 44문항인데 LESSON_SCORES의 차시 23개로 계산한 문항 수는 46개입니다. '
                              '새 배분 버전을 aiprep/mixed_mock.py의 CONTRACTS와 tools/verify_ai.py의 ALL_LESSON_RULES에 '
                              '함께 등록하고 이 회차를 그 버전으로 다시 출제하세요.')

    def test_app_lessons_beyond_contract_count_fail_without_stopping(self):
        """응용 차시가 14개면 44문항의 응용 몫 13문항을 차시 14개에 나누지 못함. traceback 없이 실패 메시지로 끝나야 함."""
        extra = {'a%02d' % n: (40, 6, 1, 1, 0) for n in range(6, 15)}
        scores = dict(verify_ai.ai_mock_rules.LESSON_SCORES, **extra)
        with mock.patch.object(verify_ai.ai_mock_rules, 'LESSON_SCORES', scores):
            code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('m11의 문항을 LESSON_SCORES의 차시에 나누지 못합니다: 문항 수 13는 차시 14개에 1~4문항씩 나눌 수 없습니다. '
                      '새 배분 버전을 aiprep/mixed_mock.py의 CONTRACTS와 tools/verify_ai.py의 ALL_LESSON_RULES에 '
                      '함께 등록하고 이 회차를 그 버전으로 다시 출제하세요.', output)
        self.assertIn('계산한 문항 수는 56개입니다.', output)
        self.assertNotIn('Traceback', output)

    def test_published_lesson_missing_from_blueprint_fails(self):
        self.publish_app_lesson(6)
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('m11 index의 blueprint에 빠진 공개 차시가 있습니다: a06. 그 차시 값을 tools/ai_mock_rules.py의 '
                      'LESSON_SCORES에 넣고 새 배분 버전으로 다시 나누세요.', output)
        self.assertIn('m11 meta.json의 blueprint에 빠진 공개 차시가 있습니다: a06.', output)

    def test_round_set_is_required(self):
        for value in (None, 0, '1', True):
            with self.subTest(value=value):
                self.meta['round_set'] = value
                self.save()
                self.assert_fails('round_set은 1 이상 정수')

    def add_signed_round(self, mid, round_set, shared_fact, draft=False):
        """다른 all44 회차를 더함. 기본은 서명 전 공개 상태(draft=False)이고, draft가 참이면 초안으로 더함.
        shared_fact가 참이면 첫 문항이 m11 첫 문항과 같은 사실을 씀."""
        index = self.fixture.read('index.json')
        spec = self.round_spec(mid)
        if all(row['id'] != mid for row in index['mocks']):
            index['mocks'].append(spec)
            self.fixture.write('index.json', index)
        items = all44_items(mid, fact_no=21)
        if shared_fact:
            items[0]['facts'] = list(self.items[0]['facts'])
            items[0]['sourcefacts'] = copy.deepcopy(self.items[0]['sourcefacts'])
        meta = dict(spec, format=1, draft=draft, time_basis='연습 기본 시간입니다.', round_set=round_set)
        meta.pop('hidden')
        self.fixture.write('mocks/%s/meta.json' % mid, meta)
        self.fixture.write('mocks/%s/work/items.json' % mid, {'format': 1, 'items': items})

    def test_same_fact_fails_in_the_same_round_set_and_warns_across_sets(self):
        self.add_signed_round('m12', 1, shared_fact=False)
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.add_signed_round('m13', 1, shared_fact=True)
        self.assert_fails('round_set이 같은 m11·m13에 같은 사실이 있습니다: i01/F01-20. 한쪽 문항을 다른 사실로 바꾸세요.')
        self.add_signed_round('m13', 2, shared_fact=True)
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.assertIn('round_set이 다른 m11·m13에 같은 사실이 있습니다', output)
        self.assertIn('i01/F01-20', output)

    def test_draft_round_is_compared_for_facts(self):
        """초안 회차도 같은 round_set의 다른 모든 차시 회차와 사실을 견줌. 초안인 m12 쪽에서 검사해도 실패가 나고, round_set이 다르면 경고만 냄."""
        same = 'round_set이 같은 %s·%s에 같은 사실이 있습니다: i01/F01-20. 한쪽 문항을 다른 사실로 바꾸세요.'
        self.add_signed_round('m12', 1, shared_fact=False, draft=True)
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.assertNotIn('round_set이', output)
        for draft in (True, False):
            with self.subTest(m11_draft=draft):
                self.meta['draft'] = draft
                self.save()
                self.add_signed_round('m12', 1, shared_fact=True, draft=True)
                self.assert_fails(same % ('m11', 'm12'))
                output = io.StringIO()
                with mock.patch.object(verify_ai, '_code_run_problems', return_value=[]):
                    code = verify_ai.main(['m12', '--bank', str(self.bank), '--seeds', '2'], output)
                self.assertEqual(1, code, output.getvalue())
                self.assertIn(same % ('m12', 'm11'), output.getvalue())
        self.meta['draft'] = True
        self.save()
        self.add_signed_round('m12', 2, shared_fact=True, draft=True)
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.assertIn('round_set이 다른 m11·m12에 같은 사실이 있습니다', output)

    def test_draft_round_is_compared_for_same_question(self):
        """초안 회차끼리도 회차 사이의 같은 지문·보기를 찾음."""
        self.add_signed_round('m12', 1, shared_fact=False, draft=True)
        path = 'mocks/m12/work/items.json'
        data = self.fixture.read(path)
        row = data['items'][1]
        data['items'][1] = dict(copy.deepcopy(self.items[1]), id=row['id'], facts=row['facts'], sourcefacts=row['sourcefacts'])
        self.fixture.write(path, data)
        self.assert_fails('회차 간 같은 문항입니다: m12-02 / m11-02')

    def test_related_sources_shared_with_draft_round_are_not_counted(self):
        self.add_signed_round('m12', 1, shared_fact=False, draft=True)
        row = self.items[0]
        row['related_sources'] = [{'lesson': 'i02', 'facts': ['F02-21']}]
        row['sourcefacts'].append({'lesson': 'i02', 'id': 'F02-21'})
        self.save()
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.assertNotIn('round_set이', output)

    def test_32_question_round_is_not_compared_for_facts(self):
        """32문항 회차(m4 꼴)와는 같은 사실을 써도 round_set 실패나 경고를 내지 않음. 32문항 회차가 초안이면 지문·보기도 견주지 않음."""
        index = self.fixture.read('index.json')
        spec = dict(self.round_spec('m14'), count=32, course_counts={'intro': 16, 'app': 16},
                    blueprint_revision='mixed32-blueprint-v1')
        index['mocks'].append(spec)
        self.fixture.write('index.json', index)
        for draft in (False, True):
            with self.subTest(m14_draft=draft):
                items = all44_items('m14', fact_no=21, revision='mixed32-blueprint-v1')
                items[0]['facts'] = list(self.items[0]['facts'])
                items[0]['sourcefacts'] = copy.deepcopy(self.items[0]['sourcefacts'])
                if draft:
                    items[1] = dict(copy.deepcopy(self.items[1]), id=items[1]['id'], facts=items[1]['facts'],
                                    sourcefacts=items[1]['sourcefacts'])
                meta = dict(spec, format=1, draft=draft, time_basis='연습 기본 시간입니다.')
                meta.pop('hidden')
                self.fixture.write('mocks/m14/meta.json', meta)
                self.fixture.write('mocks/m14/work/items.json', {'format': 1, 'items': items})
                code, output = self.verify()
                self.assertEqual(0, code, output)
                self.assertNotIn('round_set이', output)
                self.assertNotIn('회차 간 같은 문항', output)

    def test_related_sources_are_not_counted_as_shared_facts(self):
        self.add_signed_round('m12', 1, shared_fact=False)
        row = self.items[0]
        row['related_sources'] = [{'lesson': 'i02', 'facts': ['F02-21']}]
        row['sourcefacts'].append({'lesson': 'i02', 'id': 'F02-21'})
        self.save()
        code, output = self.verify()
        self.assertEqual(0, code, output)


class VersionedLessonScopeTest(unittest.TestCase):
    """응용 차시가 추가된 은행에서 회차마다 공개할 범위를 따로 확인함."""
    add_app_lesson = MixedValidationTest.add_app_lesson
    publish_app_lesson = MixedValidationTest.publish_app_lesson
    save = AllLessonValidationTest.save
    update_index = AllLessonValidationTest.update_index
    verify = AllLessonValidationTest.verify

    def setUp(self):
        self.fixture = legacy.ValidationTest()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.bank = self.fixture.bank
        index = self.fixture.read('index.json')
        for no in range(1, 11):
            self.add_app_lesson(index, no)
        self.fixture.write('index.json', index)

    def make_round(self, revision):
        if revision == 'all52-v1':
            self.mid = 'm11'
            released = bank.read_index()['mocks']
            blueprint = next(row['blueprint'] for row in released if row['id'] == self.mid)
            formats = ['choice'] * 18 + ['bug'] * 6 + ['order'] * 3 + ['blank'] * 10 + ['predict'] * 11 + ['code'] * 4
            levels = [1] * 13 + [2] * 24 + [3] * 11 + [2, 2, 3, 3]
            counts = {'intro': 36, 'app': 16}
        else:
            self.mid = 'm15'
            blueprint = dict(zip((f'i{n:02d}' for n in range(1, 18)), (2, 2, 2, 3, 3, 2, 2, 3, 2, 3, 3, 3, 2, 2, 1, 2, 1)))
            blueprint.update(zip((f'a{n:02d}' for n in range(1, 11)), (3, 1, 3, 1, 2, 1, 1, 1, 1, 2)))
            formats = ['choice'] * 19 + ['bug'] * 6 + ['order'] * 3 + ['blank'] * 10 + ['predict'] * 12 + ['code'] * 4
            levels = [1] * 14 + [2] * 25 + [3] * 11 + [2, 2, 3, 3]
            counts = {'intro': 38, 'app': 16}
        self.spec = dict(id=self.mid, title='모의고사 검증', count=len(formats), minutes=120, scope='mixed',
                         range=[1, 17], window=[], courses=['intro', 'app'], course_counts=counts,
                         blueprint=blueprint, blueprint_revision=revision)
        self.meta = dict(self.spec, format=1, draft=True, time_basis='연습 기본 시간입니다.', round_set=1)
        self.items = all44_items(self.mid, revision=revision, blueprint=blueprint, formats=formats, levels=levels)
        index = self.fixture.read('index.json')
        index['mocks'].append(self.spec)
        self.fixture.write('index.json', index)
        self.save()

    def test_all52_verifies_with_a10_ready_and_keeps_its_own_scope(self):
        self.make_round('all52-v1')
        self.assertTrue(bank.is_ready({'id': 'a10', 'page': 'al10'}, str(self.bank)))
        code, output = self.verify()
        self.assertEqual(0, code, output)
        with mock.patch.dict(verify_ai.ai_mock_rules.LESSON_SCORES, {'a01': (100, 9, 3, 3, 3)}):
            self.assertEqual(self.spec['blueprint'], verify_ai._mixed_blueprint(self.spec))
        self.assertEqual('52문항 · 120분 · 개론 1~17차시 · 응용 1~9차시', verify_ai.mixed_mock.description(self.spec))
        expanded = dict(self.spec['blueprint'])
        expanded['a10'] = expanded.pop('a09')
        forged = dict(self.spec, blueprint=expanded)
        with self.assertRaisesRegex(ValueError, '차시 범위'):
            verify_ai.mixed_mock.validate(forged, dict(forged, draft=False))
        self.spec['blueprint'] = self.meta['blueprint'] = expanded
        self.update_index()
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('blueprint가 혼합 배분과 일치하지 않습니다.', output)

    def test_all54_keeps_published_allocation_and_accepts_a10(self):
        self.make_round('all54-v1')
        code, output = self.verify()
        self.assertEqual(0, code, output)
        self.meta['draft'] = False
        self.save()
        index = bank.read_index(str(self.bank))
        lessons = {row['id']: row for row in index['lessons']}
        spec = next(row for row in index['mocks'] if row['id'] == self.mid)
        items, _ = verify_ai.aimock.load_items(str(self.bank), spec, lessons)
        self.assertEqual(54, len(items))
        self.assertEqual(2, sum(row['lesson'] == 'a10' and row['course'] == 'app' for row in items.values()))
        self.assertEqual('54문항 · 120분 · 개론 1~17차시 · 응용 1~10차시', verify_ai.mixed_mock.description(self.spec))
        scores = verify_ai.ai_mock_rules.LESSON_SCORES
        self.assertEqual((36, 6, 2, 3, 0), scores['a10'])
        with mock.patch.dict(scores, {'a10': (36, 6, 0, 0, 0)}):
            self.assertEqual(self.spec['blueprint'], verify_ai._mixed_blueprint(self.spec))

    def test_registered_blueprints_allow_shorter_and_longer_rounds(self):
        self.make_round('all54-v1')
        original = self.spec['blueprint']
        short = dict.fromkeys(original, 1)
        short.update(i04=2, i11=2, a01=2, a02=2, a03=2, a04=2)
        long = dict(original, a02=2, a04=2, a05=3, a10=3)
        for count, blueprint, courses, minutes in ((33, short, {'intro': 19, 'app': 14}, 60),
                                                   (58, long, {'intro': 38, 'app': 20}, 120)):
            with self.subTest(count=count):
                revision = f'all{count}-test'
                contract = dict(verify_ai.mixed_mock.CONTRACTS['all54-v1'], count=count,
                                course_counts=courses, minutes=minutes)
                values = dict(count=count, blueprint_revision=revision, blueprint=blueprint,
                              course_counts=courses, minutes=minutes)
                self.spec.update(values)
                self.meta.update(values)
                formats = ['choice'] * (count - 9) + ['predict'] * 5 + ['code'] * 4
                levels = [1] * (count - 4) + [2, 2, 3, 3]
                rules = {'format': {'choice': count - 9, 'predict': 5, 'code': 4},
                         'level': {1: count - 4, 2: 2, 3: 2}, 'code_level': {2: 2, 3: 2}}
                self.items = all44_items(self.mid, revision=revision, blueprint=blueprint, formats=formats, levels=levels)
                self.update_index()
                self.save()
                with (mock.patch.dict(verify_ai.mixed_mock.CONTRACTS, {revision: contract}),
                      mock.patch.dict(verify_ai.ai_mock_rules.PINNED_BLUEPRINTS, {revision: blueprint}),
                      mock.patch.dict(verify_ai.ALL_LESSON_RULES, {revision: rules})):
                    code, output = self.verify()
                    self.assertEqual(0, code, output)
                    verify_ai.mixed_mock.validate(self.spec, dict(self.meta, draft=False), self.items,
                                                 {row['id']: row for row in bank.read_index(str(self.bank))['lessons']})
                    with mock.patch.dict(verify_ai.ai_mock_rules.PINNED_BLUEPRINTS,
                                         {revision: dict(blueprint, a10=blueprint['a10'] + 1)}):
                        code, output = self.verify()
                        self.assertEqual(1, code, output)
                        self.assertIn(f'등록한 차시별 문항 수의 합은 {count + 1}개입니다.', output)
                    missing = dict(blueprint)
                    missing['a09'] += missing.pop('a10')
                    with mock.patch.dict(verify_ai.ai_mock_rules.PINNED_BLUEPRINTS, {revision: missing}):
                        code, output = self.verify()
                        self.assertEqual(1, code, output)
                        self.assertIn('빠진 차시: a10. 범위 밖 차시: 없음.', output)
                    without_scope = {key: value for key, value in contract.items() if key != 'app_through'}
                    with mock.patch.dict(verify_ai.mixed_mock.CONTRACTS, {revision: without_scope}):
                        code, output = self.verify()
                        self.assertEqual(1, code, output)
                        self.assertIn('응용 범위 app_through를 적으세요.', output)

    def test_all54_rejects_replacing_a10_with_a11(self):
        self.make_round('all54-v1')
        expanded = dict(self.spec['blueprint'])
        expanded['a11'] = expanded.pop('a10')
        forged = dict(self.spec, blueprint=expanded)
        with self.assertRaisesRegex(ValueError, '차시 범위'):
            verify_ai.mixed_mock.validate(forged, dict(forged, draft=False))
        self.publish_app_lesson(11)
        index = self.fixture.read('index.json')
        index['lessons'] = [lesson for lesson in index['lessons'] if lesson['id'] != 'a10']
        self.fixture.write('index.json', index)
        self.spec['blueprint'] = self.meta['blueprint'] = expanded
        self.items = all44_items(self.mid, revision='all54-v1', blueprint=expanded,
                                 formats=[item['format'] for item in self.items], levels=[item['level'] for item in self.items])
        self.update_index()
        self.save()
        code, output = self.verify()
        self.assertEqual(1, code, output)
        self.assertIn('blueprint가 혼합 배분과 일치하지 않습니다.', output)

    def test_all54_remains_valid_after_a11_is_published(self):
        self.make_round('all54-v1')
        self.publish_app_lesson(11)
        self.assertTrue(bank.is_ready({'id': 'a11', 'page': 'al11'}, str(self.bank)))
        code, output = self.verify()
        self.assertEqual(0, code, output)


class ItemIdRuleTest(unittest.TestCase):
    """회차 문항 ID 규칙만 따로 봄. 44문항 회차에서 하나를 빼고 둘을 더한 경우와 그 반례."""
    kept = ['m11-%02d' % n for n in range(1, 45) if n != 10]

    def problems(self, ids, retired):
        return verify_ai._item_id_problems('m11', ids, retired, 44)

    def test_retire_one_and_add_two_passes(self):
        self.assertEqual([], self.problems(self.kept + ['m11-45', 'm11-46'], ['m11-10']))

    def test_reusing_a_retired_id_fails(self):
        found = self.problems(self.kept + ['m11-45', 'm11-10'], ['m11-10'])
        self.assertEqual(['m11의 retired_items에 있는 뺀 문항 ID를 다시 썼습니다: m11-10. 새 문항은 가장 큰 번호 다음 번호를 쓰세요.'],
                         found)

    def test_id_gone_without_retired_items_fails(self):
        found = self.problems(self.kept + ['m11-45', 'm11-46'], [])
        self.assertEqual(1, len(found), found)
        self.assertTrue(found[0].startswith('m11의 문항 ID가 retired_items 없이 사라졌습니다: m11-10.'), found)

    def test_new_id_must_follow_the_largest_number(self):
        found = self.problems(self.kept + ['m11-10', 'm11-47'], [])
        self.assertTrue(any('사라졌습니다: m11-45, m11-46.' in text for text in found), found)

    def test_retired_items_shape_and_id_form(self):
        self.assertIn('m11 meta.json의 retired_items는 뺀 문항 ID 목록이어야 합니다.',
                      self.problems(self.kept + ['m11-10'], 'm11-10'))
        found = self.problems(self.kept + ['m11-10', 'm11-45'], ['m12-01', 'm11-45'])
        self.assertTrue(any('m12-01는 m11-01처럼' in text for text in found), found)
        self.assertTrue(any('다시 썼습니다: m11-45.' in text for text in found), found)
        found = self.problems(self.kept + ['m11-10', 'm11-10'], [])
        self.assertTrue(any('문항 ID가 두 번 나옵니다: m11-10' in text for text in found), found)

    def test_first_number_gone_without_retired_items_fails(self):
        ids = ['m11-%02d' % n for n in range(2, 45)] + ['m11-45']
        found = self.problems(ids, [])
        self.assertEqual(1, len(found), found)
        self.assertTrue(found[0].startswith('m11의 문항 ID가 retired_items 없이 사라졌습니다: m11-01.'), found)

    def test_number_zero_and_three_digit_padding_fail(self):
        whole = ['m11-%02d' % n for n in range(1, 45)]
        for bad in ('m11-00', 'm11-001'):
            found = self.problems(whole + [bad], [])
            self.assertTrue(any('%s는 m11-01처럼' % bad in text for text in found), (bad, found))

    def test_large_number_only_in_retired_items_still_needs_the_numbers_below(self):
        found = self.problems(['m11-%02d' % n for n in range(1, 45)], ['m11-46'])
        self.assertEqual(1, len(found), found)
        self.assertTrue(found[0].startswith('m11의 문항 ID가 retired_items 없이 사라졌습니다: m11-45.'), found)


class MovedIdRuleTest(unittest.TestCase):
    """보존본에 있던 ID 를 지금 문항이 쓰면 차시가 같아야 함. 가장 큰 번호를 빼고 그 번호를 새 차시 문항에 준 경우를 잡음."""
    old = {'m11-%02d' % n: {'id': 'm11-%02d' % n, 'lesson': 'a05' if n >= 42 else 'i01'} for n in range(1, 45)}

    def now(self, changes):
        rows = {cid: dict(item) for cid, item in self.old.items()}
        for cid, lesson in changes.items():
            rows[cid] = {'id': cid, 'lesson': lesson}
        return list(rows.values())

    def test_same_lessons_pass(self):
        self.assertEqual([], verify_ai._moved_id_problems({'f' * 64: self.old}, self.now({'m11-45': 'a06'})))

    def test_largest_id_given_to_a_new_lesson_fails(self):
        found = verify_ai._moved_id_problems({'f' * 64: self.old}, self.now({'m11-44': 'a06'}))
        self.assertEqual(1, len(found), found)
        self.assertIn('ffffffffffff 에 있던 문항 ID m11-44 의 차시가 지금 문항과 다릅니다.', found[0])
        # ID 만 보는 규칙은 이 경우를 통과시킴
        self.assertEqual([], verify_ai._item_id_problems('m11', [item['id'] for item in self.now({'m11-44': 'a06'})], [], 44))

    def test_retired_id_that_is_gone_now_passes(self):
        rows = [item for item in self.now({}) if item['id'] != 'm11-44'] + [{'id': 'm11-45', 'lesson': 'a06'}]
        self.assertEqual([], verify_ai._moved_id_problems({'f' * 64: self.old}, rows))
