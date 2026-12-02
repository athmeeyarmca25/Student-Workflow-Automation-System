import unittest
import fitz
from app import extract_candidates

class NoticeExtractionTests(unittest.TestCase):
    def test_sample_notice_v04_detects_nine_candidates_without_noise(self):
        doc = fitz.open('sample_notice_v04.pdf')
        text = '\n'.join(page.get_text() for page in doc)
        doc.close()
        candidates = extract_candidates(text)
        titles = [c['title'] for c in candidates]
        self.assertEqual(len(candidates), 9)
        self.assertFalse(any('Department Academic Notice' in t for t in titles))
        self.assertFalse(any('prepare accordingly' in t.lower() for t in titles))
        self.assertFalse(any('intentionally uses' in t.lower() for t in titles))
        self.assertIn('Artificial Intelligence Quiz', titles)
        self.assertIn('Advanced Java Examination', titles)

if __name__ == '__main__':
    unittest.main()
