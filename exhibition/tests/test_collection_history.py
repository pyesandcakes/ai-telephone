import copy
import json
import shutil
import unittest
from exhibition.collection import Collection, ticket_code
from exhibition.queue_manager import Manager
from exhibition.tests import test_collection as collection_tests


class CollectionHistoryTests(unittest.TestCase):
    setUp = collection_tests.CollectionTests.setUp
    tearDown = collection_tests.CollectionTests.tearDown
    server = collection_tests.CollectionTests.server
    request = collection_tests.CollectionTests.request

    def add_session(self, number, status='completed', generated=True):
        jid=f'{number:032x}'
        job=copy.deepcopy(self.manager.jobs[self.jid])
        job.update(id=jid, submitted=f'2026-12-10T12:{number:02d}:00+00:00', status=status)
        folder=self.manager.config.archive/jid
        shutil.copytree(self.manager.config.archive/self.jid,folder)
        if not generated:
            for path in folder.glob('00000[23].*'):path.unlink()
        self.manager.jobs[jid]=job
        self.manager.save(job)
        return jid

    def test_last_five_eligible_sessions_are_ordered_without_prompt_content(self):
        ids=[self.add_session(i) for i in range(1,8)]
        self.add_session(8,'cancelled');self.add_session(9,'rejected');self.add_session(10,generated=False)
        self.manager.jobs[self.jid]['submitted']='2020-01-01T00:00:00+00:00'
        history=self.collection.history()
        self.assertEqual([s['id'] for s in history['sessions']],list(reversed(ids[-5:])))
        self.assertTrue(all(s['generated_count']==2 for s in history['sessions']))
        self.assertTrue(all(set(s)=={'id','ticket','submitted','generated_count','status','closed'} for s in history['sessions']))
        self.assertNotIn('Description',json.dumps(history))
        self.assertTrue(all(s['ticket']==ticket_code(s['id']) for s in history['sessions']))

    def test_history_survives_restart_and_creates_fresh_preview_for_reprint(self):
        jid=self.add_session(1)
        restored=Collection(Manager(self.manager.config,processing_enabled=False))
        session=next(s for s in restored.history()['sessions'] if s['id']==jid)
        self.assertEqual(len(restored.resolve(session['ticket'])['frames']),3)
        first=restored.preview(session['ticket'],2)
        restored.print_state(session['ticket'],first['job'],'printing')
        restored.print_state(session['ticket'],first['job'],'printed')
        with self.assertRaises(ValueError):restored.print_state(session['ticket'],first['job'],'printing')
        second=restored.preview(session['ticket'],2)
        self.assertNotEqual(first['job'],second['job'])
        restored.print_state(session['ticket'],second['job'],'printing')

    def test_history_requires_private_collection_auth_and_is_not_public(self):
        private=self.server(True)+'/api/collection'
        self.assertEqual(self.request(private,{'operation':'history'})[0],403)
        self.assertEqual(self.request(private,{'operation':'history'},'invalid')[0],403)
        code,raw=self.request(private,{'operation':'history'},self.collection.key)
        self.assertEqual(code,200);self.assertEqual(json.loads(raw)['sessions'][0]['id'],self.jid)
        self.assertEqual(self.request(self.server(False)+'/api/collection',{'operation':'history'},self.collection.key)[0],404)

    def test_missing_and_malformed_archives_are_skipped(self):
        good=self.add_session(1)
        broken=self.add_session(2)
        (self.manager.config.archive/broken/'000002.json').write_text('not json')
        missing=self.add_session(3)
        for path in (self.manager.config.archive/missing).glob('00000[23].webp'):path.unlink()
        ids=[s['id'] for s in self.collection.history()['sessions']]
        self.assertIn(good,ids);self.assertNotIn(broken,ids);self.assertNotIn(missing,ids)

if __name__=='__main__':unittest.main()
