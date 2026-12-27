from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import QTimer, Qt
import tracker as db
from app import Window
from ui import Edit

def sample_records():
    """Use disposable records independent of the user's database."""
    records=[]
    for kind,count in (("job",34),("event",17),("community",7)):
        for i in range(count):
            data=db.empty(kind)
            data.update(title=f"Sample {kind} {i}",city="Sydney",
                        url=f"https://example.org/{kind}/{i}")
            if kind=="job":
                data.update(company="SampleCo" if i!=1 else "TestLight",
                            city="Melbourne" if i==1 else "Sydney",
                            priority="3" if i<6 else "2")
            if kind=="event":
                data.update(day="2027-02-10" if i<2 else f"2027-03-{i:02d}")
            records.append((kind,data))
    return records

class TestTracker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.enterContext(patch.dict(os.environ, ORCA_AGENT_SESSION_ID="test-session-01"))
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/"test.sqlite3"
        self.fixture=sample_records()
        root=Path(temp.name)/"求职管理"
        (root/"岗位简历").mkdir(parents=True)
        base=Path(temp.name)/"Resume.pdf"
        base.write_bytes(b"%PDF-1.4")
        self.enterContext(patch.multiple(db,ROOT=root,DOCS=root/"岗位简历",BASE=base))
        db.init(self.path)
        self.conn=db.connect(self.path)
        with self.conn:
            for kind,data in self.fixture:
                db.record(self.conn,kind,data,"test")
        self.addCleanup(self.conn.close)
        self.first=db.rows(self.conn,"job")[0]

    def test_roundtrip(self):
        for (kind,d), row in zip(self.fixture,db.rows(self.conn),strict=True):
            self.assertEqual(row["kind"],kind)
            self.assertEqual(d,{k:row[k] for k in d})
        with closing(db.connect(db.backup(self.path))) as con:
            self.assertEqual(db.rows(self.conn),db.rows(con))

    def test_init_keeps_existing(self):
        before=db.rows(self.conn)
        db.init(self.path)
        self.assertEqual(db.rows(self.conn),before)

    def test_claim(self):
        ready=Barrier(2)
        def claim(actor):
            with closing(db.connect(self.path)) as con:
                ready.wait()
                try:
                    return db.save(con,"job",{},actor,1,1,"claim")["owner"]
                except ValueError:
                    return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            result=list(pool.map(claim,["Codex","Claude Code"]))
        self.assertEqual(result.count(None),1)
        actor=next(filter(bool,result))
        other="Codex" if actor=="Claude Code" else "Claude Code"
        with self.assertRaises(ValueError):
            db.save(self.conn,"job",{"notes":"other"},other,1,2)
        with self.assertRaises(ValueError):
            db.save(self.conn,"job",{"status":"已投"},actor,1,2)
        r=db.save(self.conn,"job",{"status":"已投","proof":"test"},actor,1,2)
        self.assertEqual(r["rev"],3)
        self.assertTrue(r["applied"])
        with self.assertRaises(ValueError):
            db.save(self.conn,"job",{},actor,1,3,"release")

    def test_distinct_claude_sessions(self):
        actor="Claude Code"
        a=db.save(self.conn,"job",{},actor,1,1,"claim")
        self.assertEqual(a["claim_session"],"test-session-01")
        edit=db.save(self.conn,"job",{"notes":"user edit"},"本人",1,2)
        self.assertEqual(edit["claim_session"],a["claim_session"])
        with patch.dict(os.environ,ORCA_AGENT_SESSION_ID="other-session-02"):
            for action,fields in [("edit",{"notes":"wrong"}),("edit",{"status":"待确认"}),
                                  ("release",{}),("claim",{}),("edit",{"claim_session":"spoof"})]:
                with self.assertRaises(ValueError):
                    db.save(self.conn,"job",fields,actor,1,3,action)
            self.assertEqual(db.get(self.conn,1),edit)
            b=db.save(self.conn,"job",{},actor,2,1,"claim")
            self.assertNotEqual(a["claim_session"],b["claim_session"])
        saved=db.save(self.conn,"job",{"summary":"ok"},actor,1,3)
        self.assertEqual(saved["notes"],"user edit")
        released=db.save(self.conn,"job",{},actor,1,4,"release")
        self.assertNotIn("claim_session",released)
        with patch.dict(os.environ,ORCA_AGENT_SESSION_ID="other-session-02"):
            db.save(self.conn,"job",{},actor,1,5,"claim")
        with self.assertRaises(ValueError):
            db.save(self.conn,"job",{},actor,1,6,"release")

    def test_legacy_claim_and_missing_session(self):
        with patch.dict(os.environ,ORCA_AGENT_SESSION_ID="",JOB_TRACKER_SESSION="",CLAUDE_CODE_SESSION_ID=""):
            with self.assertRaises(ValueError):
                db.save(self.conn,"job",{},"Claude Code",1,1,"claim")
        old=db.save(self.conn,"job",{"owner":"Claude Code"},"本人",1,1)
        with self.assertRaises(ValueError):
            db.save(self.conn,"job",{"notes":"wrong"},"Claude Code",1,old["rev"])
        db.save(self.conn,"job",{"owner":""},"本人",1,2)
        with patch.dict(os.environ,ORCA_AGENT_SESSION_ID="",JOB_TRACKER_SESSION="terminal-01"):
            new=db.save(self.conn,"job",{},"Claude Code",1,3,"claim")
            self.assertEqual(new["claim_session"],"terminal-01")

    def test_ui_handoff(self):
        row=db.save(self.conn,"job",{},"Claude Code",1,1,"claim")
        w=Window(self.path)
        self.addCleanup(w.close)
        dlg=Edit(w,"job",row)
        dlg.fields["owner"].setCurrentText("")
        with patch.object(QMessageBox,"question",return_value=QMessageBox.No):
            dlg.submit()
        self.assertEqual(db.get(self.conn,1),row)
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            dlg.submit()
        released=db.get(self.conn,1)
        self.assertEqual(released["owner"],"")
        self.assertNotIn("claim_session",released)
        db.save(self.conn,"job",{},"Claude Code",1,released["rev"],"claim")
        pending=db.save(self.conn,"job",{"status":"待确认"},"Claude Code",1,4)
        self.assertFalse(Edit(w,"job",pending).fields["owner"].isEnabled())

    def test_add(self):
        fields={"company":"Example","title":"Dev","city":"Sydney","url":"https://example.org/jobs/1"}
        r=db.save(self.conn,"job",fields,"Codex")
        with self.assertRaises(ValueError):
            db.save(self.conn,"job",dict(fields,url=fields["url"]+"?utm_source=foo"),"Codex")
        with self.assertRaises(ValueError):
            db.save(self.conn,"job",{"resume":"../Resume.pdf"},"本人",r["id"],1)
        self.assertEqual(db.get(self.conn,r["id"]),r)
        a=db.save(self.conn,"job",{},"Claude Code",r["id"],1,"claim")
        self.assertEqual(db.save(self.conn,"job",{},"Claude Code",r["id"],2,"release")["owner"],"")
        with self.assertRaises(ValueError):
            db.save(self.conn,"community",dict(title="Example",city="Perth",url="file:///tmp"),"本人")
    def test_ui(self):
        w=Window(self.path)
        self.addCleanup(w.close)
        w.setAttribute(Qt.WA_DontShowOnScreen,True)
        w.show()
        self.app.processEvents()
        self.assertEqual(w.items.count(),34)
        w.search.setText("TestLight")
        self.assertEqual(w.items.count(),1)
        w.city.setCurrentText("Sydney")
        self.assertEqual(w.items.count(),0)
        w.switch("job")
        w.type.setCurrentIndex(1)
        self.assertEqual(w.items.count(),6)
        w.type.setCurrentIndex(0)
        def confirm():
            dlg=self.app.activeModalWidget()
            dlg.fields["notes"].setPlainText("new note")
            dlg.submit()
        QTimer.singleShot(50,confirm)
        w.drop_status(w.current,"已投")
        self.assertEqual(w.items.count(),1)
        self.assertEqual(db.get(self.conn,1)["notes"],"new note")
        db.save(self.conn,"job",{"notes":"edit"},"本人",1,2)
        w.poll()
        self.assertEqual(w.current["notes"],"edit")
        with self.assertRaises(ValueError):
            db.save(w.con,"job",{"notes":"stale"},"本人",1,2)
        w.switch("event")
        self.assertEqual(w.items.count(),17)
        w.pick_date("2027-02-10")
        self.assertEqual(w.items.count(),2)
        def mark_event():
            edit=self.app.activeModalWidget()
            edit.fields["status"].setCurrentText("想去")
            edit.submit()
        QTimer.singleShot(50,mark_event)
        w.edit(w.current)
        self.assertEqual(w.current["status"],"想去")
        w.set_filter("想去")
        self.assertEqual(w.items.count(),1)
        w.switch("community")
        self.assertEqual(w.items.count(),7)
        w.switch("file")
        self.assertTrue(Path(w.current["file"]).is_file())
        w.switch("job")
        w.search.setText("XYZ_NO_MATCH")
        self.assertIsNone(w.current)
        w.search.clear()
        self.assertEqual(w.items.count(),34)
if __name__=="__main__":
    unittest.main()
