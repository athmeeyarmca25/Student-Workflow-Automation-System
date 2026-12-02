import os
import tempfile
import unittest
from app import app, DB_PATH, UPLOAD_DIR

class ReviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.config['TESTING'] = True
        self.client = app.test_client()
        self.original_db = DB_PATH
        self.original_upload = UPLOAD_DIR
        # Use a temporary database for route tests.
        import app as app_module
        app_module.DB_PATH = os.path.join(self.tmp.name, 'test_tasks.db')
        app_module.UPLOAD_DIR = self.tmp.name
        app_module.init_db()

    def tearDown(self):
        import app as app_module
        app_module.DB_PATH = self.original_db
        app_module.UPLOAD_DIR = self.original_upload
        self.tmp.cleanup()

    def test_upload_shows_review_and_does_not_create_tasks(self):
        pdf_path = os.path.join(os.path.dirname(__file__), 'sample_notice_v04.pdf')
        with open(pdf_path, 'rb') as f:
            response = self.client.post('/upload', data={'notice': (f, 'sample_notice_v04.pdf')}, content_type='multipart/form-data')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Review extracted tasks', response.data)
        import app as app_module
        with app_module.db() as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM tasks').fetchone()[0], 0)

    def test_confirmation_creates_only_selected_and_reports_duplicates(self):
        response = self.client.post('/confirm-tasks', data={
            'source_filename':'test_notice.pdf', 'selected':['0'],
            'title':['Selected Task','Unselected Task'],
            'subject':['Software Testing','General'],
            'deadline':['2026-12-05','2026-12-06'],
            'task_type':['Assignment','Report'],
            'instructions':['Evidence text','Other text']
        })
        self.assertEqual(response.status_code, 302)
        import app as app_module
        with app_module.db() as conn:
            rows=conn.execute('SELECT title,source FROM tasks').fetchall()
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['title'],'Selected Task')
            self.assertIn('test_notice.pdf',rows[0]['source'])
        # Posting the same selected item again should be skipped as duplicate.
        self.client.post('/confirm-tasks', data={
            'source_filename':'test_notice.pdf','selected':['0'],
            'title':['Selected Task'],'subject':['Software Testing'],
            'deadline':['2026-12-05'],'task_type':['Assignment'],'instructions':['Evidence text']
        })
        with app_module.db() as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM tasks').fetchone()[0],1)

if __name__ == '__main__':
    unittest.main()
