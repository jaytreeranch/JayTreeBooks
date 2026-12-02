import tempfile
import unittest
from pathlib import Path
from scripts.transcribe_public_samples import validate_draft, private_folder

class PublicTranscriptTests(unittest.TestCase):
    def setUp(self):
        self.item={"slug":"second-draft","sha256":"a"*64,"duration_seconds":3.0}
        self.draft={"status":"private_unreviewed_draft","slug":"second-draft","audio_sha256":"a"*64,
                    "duration":3.0,"segments":[{"start":0.0,"end":2.8,"text":"Example."}]}
    def test_valid_private_draft(self):
        self.assertEqual(validate_draft(self.draft,self.item)["segments"],1)
    def test_wrong_hash_rejected(self):
        self.draft["audio_sha256"]="b"*64
        with self.assertRaises(ValueError):
            validate_draft(self.draft,self.item)
    def test_publication_status_rejected(self):
        self.draft["status"]="approved"
        with self.assertRaises(ValueError):
            validate_draft(self.draft,self.item)
    def test_invalid_timing_rejected(self):
        self.draft["segments"][0]["end"]=8
        with self.assertRaises(ValueError):
            validate_draft(self.draft,self.item)
    def test_repo_output_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            child=root/"public";child.mkdir()
            with self.assertRaises(ValueError):
                private_folder(root,child)
