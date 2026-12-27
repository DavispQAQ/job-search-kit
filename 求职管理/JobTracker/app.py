"""Job Tracker desktop application."""
from __future__ import annotations

import calendar
from datetime import date
import logging
from pathlib import Path
import sqlite3
import sys

from PySide6.QtCore import Qt, QTimer, QSettings, QSize
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QListWidget, QListWidgetItem,
        QLineEdit, QScrollArea, QMessageBox, QAbstractItemView, QGridLayout, QSizePolicy,
        QButtonGroup, QSplitter, QDialog)
import tracker as db
from ui import (btn, box, label, panel, sep, combo, open_item, clear_layout, logo, glyph,
                palette, stylesheet, Cards, Edit, C, Records, StatusTarget)

SECTIONS = {"job":"岗位追踪","event":"活动日历","community":"长期社区","file":"简历库"}

class Window(QMainWindow):
    def __init__(self, path=db.DB):
        super().__init__()
        self.con=db.connect(path)
        self.path=path
        self.settings=QSettings("JobSearchKit","JobTracker")
        self.setWindowTitle("Job Tracker   /   澳洲求职")
        self.setWindowIcon(QIcon(logo()))
        self.resize(1240,825)
        screen=self.screen().availableGeometry()
        self.resize(min(self.width(),screen.width()-24),min(self.height(),screen.height()-54))
        self.setMinimumSize(900,565)
        self.dark=self.settings.value("dark",False,type=bool)
        self.section="job"
        self.records=[]
        self.rev=-1
        self.when=None
        self.month=None
        self.active=""
        self.nav={}
        self.current=None
        self.setCentralWidget(QWidget())
        self.centralWidget().setObjectName("body")
        root=box(self.centralWidget(),True,space=0)
        self.rail=panel("rail")
        self.rail.setFixedWidth(185)
        root.addWidget(self.rail)
        sidebar=box(self.rail,margin=14,space=6)
        sidebar.setContentsMargins(14,27,14,24)
        brand=box(horizontal=True,space=9)
        icon=label("")
        icon.setPixmap(logo(78).scaled(35,35,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        brand.addWidget(icon)
        brand.addWidget(label("Job Tracker","brand"))
        brand.addStretch()
        sidebar.addLayout(brand)
        sidebar.addSpacing(31)
        sidebar.addWidget(label("    工作区","hint"))
        sidebar.addSpacing(5)
        group=QButtonGroup(self)
        for kind,name in SECTIONS.items():
            b=btn("  "+name,lambda k=kind:self.switch(k),"nav",True)
            b.setIcon(glyph(kind))
            b.setIconSize(QSize(20,20))
            group.addButton(b)
            sidebar.addWidget(b)
            self.nav[kind]=b
        sidebar.addStretch()
        self.mode=btn("",self.change_mode,"nav")
        sidebar.addWidget(self.mode)
        sidebar.addWidget(btn("  备份数据",self.make_backup,"nav"))
        sidebar.addSpacing(14)
        sidebar.addWidget(label("  ●   本地数据库","dot"))
        sidebar.addWidget(label("  Sydney  /  Australia","hint"))
        self.content=box(margin=22,space=14)
        root.addLayout(self.content,1)
        head=box(horizontal=True,space=8)
        self.content.addLayout(head)
        self.heading=label("","heading")
        head.addWidget(self.heading)
        head.addStretch()
        self.last=label("","muted")
        head.addWidget(self.last)
        self.refresh=btn("刷新",lambda:self.reload())
        head.addWidget(self.refresh)
        self.add=btn("＋  新增岗位",lambda:self.edit(None),"primary")
        head.addWidget(self.add)
        self.stats=panel()
        self.sbox=box(self.stats,True,6,6)
        self.content.addWidget(self.stats)
        self.search=QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(104)
        self.city=combo(["全部城市"])
        self.type=combo(["全部优先级"])
        self.sort=combo(["优先级排序","最近发布","最近投递"])
        self.filterbar=box(horizontal=True,space=10)
        for w in (self.search,self.city,self.type,self.sort):
            self.filterbar.addWidget(w,1 if w==self.search else 0)
        self.content.addLayout(self.filterbar)
        self.split=QSplitter(Qt.Horizontal)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(12)
        self.content.addWidget(self.split,1)
        col=QWidget()
        col.setMinimumWidth(315)
        self.split.addWidget(col)
        left=box(col,space=8)
        self.calendar=panel()
        self.calbox=box(self.calendar,margin=10,space=4)
        left.addWidget(self.calendar)
        self.count=label("","muted")
        left.addWidget(self.count)
        self.items=Records()
        self.items.setDragEnabled(True)
        self.items.setDragDropMode(QAbstractItemView.DragOnly)
        self.items.setItemDelegate(Cards(self.items))
        self.items.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.items.setMouseTracking(True)
        self.items.setUniformItemSizes(True)
        self.items.setSpacing(0)
        self.items.setCursor(Qt.PointingHandCursor)
        left.addWidget(self.items,1)
        self.empty=label("没有匹配的记录","muted",True)
        self.empty.setAlignment(Qt.AlignCenter)
        left.addWidget(self.empty,1)
        self.side=panel()
        self.side.setMinimumWidth(300)
        self.split.addWidget(self.side)
        self.split.setSizes([530,430])
        side=box(self.side,margin=8)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        side.addWidget(self.scroll)
        self.items.currentItemChanged.connect(self.select)
        self.items.itemDoubleClicked.connect(lambda it:self.edit(it.data(Qt.UserRole)))
        self.search.textChanged.connect(self.render)
        for w in (self.city,self.type,self.sort):
            w.currentIndexChanged.connect(self.render)
        self.theme()
        self.switch("job")
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(2000)
        QShortcut(QKeySequence.Find,self,activated=self.search.setFocus)
        QShortcut(QKeySequence.Refresh,self,activated=self.reload)
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self,"rail"):
            self.rail.setFixedWidth(178 if self.width()<1050 else 185)
            self.content.setContentsMargins(*([14 if self.width()<1050 else 22]*4))
            self.last.setVisible(self.width()>=1000)
    def theme(self):
        palette(self.dark)
        self.setStyleSheet(stylesheet())
        self.mode.setText("  浅色模式" if self.dark else "  深色模式")
        self.items.viewport().update()
    def change_mode(self):
        self.dark=not self.dark
        self.settings.setValue("dark",self.dark)
        self.theme()
        self.render()
    def make_backup(self):
        try:
            path=db.backup(self.path)
            QMessageBox.information(self,"备份完成","已保存数据库副本，简历文件仍在原目录。\n"+str(path))
        except (sqlite3.Error,OSError) as e:
            QMessageBox.warning(self,"备份失败",str(e))
    def switch(self,k):
        self.section=k
        self.nav[k].setChecked(True)
        self.heading.setText(SECTIONS[k])
        self.active=""
        self.when=self.month=None
        self.current=None
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.search.setPlaceholderText({"job":"搜索公司、岗位、技能或负责人","event":"搜索活动、主办方或地点","community":"搜索社区或主题","file":"搜索公司、岗位或简历文件名"}[k])
        self.add.setText("＋  新增"+{"job":"岗位","event":"活动","community":"社区","file":"简历"}[k])
        self.add.setVisible(k!="file")
        self.sort.setVisible(k=="job")
        self.sort.blockSignals(True)
        self.sort.setCurrentIndex(0)
        self.sort.blockSignals(False)
        self.calendar.setVisible(k=="event")
        self.stats.setVisible(k in ("job","event"))
        self.type.setVisible(k!="file")
        self.city.setVisible(k!="file")
        self.reload(reset=True)
    def version(self):
        return self.con.execute("PRAGMA data_version").fetchone()[0]
    def poll(self):
        if QApplication.activeModalWidget(): return
        try:
            if self.rev!=self.version(): self.reload()
        except sqlite3.Error:
            self.last.setText("数据暂时不可读")
    def reload(self,reset=False,focus=None):
        self.rev=self.version()
        k=self.section
        self.records=db.rows(self.con,"job" if k=="file" else k)
        if k=="file":
            paths={}
            if db.BASE.is_file():
                paths[db.BASE.resolve()]=dict(title="通用英文简历",company="通用",summary="根目录原版",city="通用",level="PDF",id=-1,kind="file",file=str(db.BASE))
            for row in self.records:
                if row["resume"]:
                    p=db.docpath(row["resume"])
                    paths[p]=dict(row,kind="file",file=str(p),level=row["status"],summary=row["title"],title=row["company"])
            for i,p in enumerate(sorted(db.DOCS.rglob("*.pdf")),2):
                if p.resolve().is_relative_to(db.DOCS.resolve()):
                    paths.setdefault(p.resolve(),dict(title=p.parent.name,company=p.parent.name,summary=p.name,city="岗位简历",level="PDF",kind="file",id=-i,file=str(p)))
            self.records=list(paths.values())
        dates=[r.get("verified") for r in self.records if r.get("verified")]
        self.last.setText(("最近核实  "+max(dates)) if dates and k!="file" else "")
        cities=sorted(set(part.strip() for r in self.records for part in r["city"].split("/") if part.strip()))
        for w,choices in [(self.city,["全部城市"]+cities),(self.type,["全部优先级","★★★","★★","★"] if k=="job" else ["全部级别"]+db.LEVELS)]:
            was=w.currentText()
            w.blockSignals(True)
            w.clear()
            w.addItems(choices)
            if not reset and was in choices: w.setCurrentText(was)
            w.blockSignals(False)
        if k=="event" and not self.month:
            future=sorted(r["day"] for r in self.records if r["day"]>=date.today().isoformat())
            self.month=(future[0] if future else date.today().isoformat())[:7]
        self.draw_stats()
        self.render(focus=focus)
    def draw_stats(self):
        clear_layout(self.sbox)
        if self.section not in ("job","event"):return
        if self.section=="job":
            keys=["","未投","已投","面试中","Offer","更多"]
        else:
            keys=["","想去","已报名","去过","不去"]
        for k in keys:
            count=sum(self.matches(r,k) for r in self.records)
            name=k or "全部"
            if k=="更多": name="其他"
            b=StatusTarget(f"{name}   {count}",k,self.items)
            b.clicked.connect(lambda checked=False,key=k:self.set_filter(key))
            b.moved.connect(self.drop_status,Qt.QueuedConnection)
            b.setChecked(k==self.active)
            if k=="更多": b.setToolTip("被拒、放弃、待确认和已关闭的未投岗位")
            self.sbox.addWidget(b,1)
    def matches(self,r,k):
        if not k:return r["kind"]!="job" or r["status"]!="放弃"
        if r["kind"]=="job":
            status=r["status"]
            if status=="未投" and r["availability"]=="关闭":status="关闭"
            return status in ["被拒","放弃","待确认","关闭"] if k=="更多" else k==status
        return r.get("status")==k
    def set_filter(self,key):
        self.active=key
        self.when=None
        self.draw_stats()
        self.render()
    def drop_status(self,r,key):
        if key==r.get("status") or self.section!=r["kind"]:return
        dlg=Edit(self,r["kind"],r)
        dlg.fields["status"].setCurrentText(key)
        dlg.setWindowTitle("确认状态更改")
        dlg.error.setText("只更新本地记录，不会发送申请或报名。")
        if dlg.exec()==QDialog.Accepted:
            self.active=key
            self.reload(focus=r["id"])
        dlg.deleteLater()
    def render(self,*_,focus=None):
        k=self.section
        query=self.search.text().casefold().split()
        arr=[]
        for r in self.records:
            if not self.matches(r,self.active):continue
            if k!="file" and self.city.currentIndex()>0 and self.city.currentText() not in r["city"]:continue
            if k=="job" and self.type.currentIndex()>0 and int(r["priority"])!=len(self.type.currentText()):continue
            if k in ("event","community") and self.type.currentIndex()>0 and self.type.currentText()!=r["level"]:continue
            hay=" ".join(str(v) for v in r.values()).casefold()
            if all(q in hay for q in query):arr.append(r)
        if k=="job":
            if self.sort.currentIndex():
                arr.sort(key=lambda r:r[("posted","applied")[self.sort.currentIndex()-1]],reverse=True)
            else:
                arr.sort(key=lambda r:(r["availability"]=="关闭" and r["status"]=="未投",-int(r["priority"]),r["id"]))
        if k=="event":
            arr.sort(key=lambda r:(r["day"],r["time"]))
            self.draw_calendar(arr)
            if self.when:arr=[r for r in arr if r["day"].startswith(self.when)]
        if focus is None and self.current:focus=self.current["id"]
        self.items.blockSignals(True)
        self.items.clear()
        selected=0
        for i,r in enumerate(arr):
            item=QListWidgetItem()
            item.setData(Qt.UserRole,r)
            item.setData(Qt.AccessibleTextRole,r.get("company","")+" "+r["title"])
            item.setToolTip(r.get("company","")+" "+r["title"])
            self.items.addItem(item)
            if r["id"]==focus:selected=i
        self.items.blockSignals(False)
        self.count.setText(("  "+self.when+"    " if self.when else "  ")+str(len(arr))+" 条记录"+("      拖到上方状态可更新记录" if k in db.STATES and arr else ""))
        self.empty.setVisible(not arr)
        self.items.setVisible(bool(arr))
        if arr:
            self.items.setCurrentRow(selected)
        else:self.select(None)
    def move_month(self,delta):
        yy,mm=map(int,self.month.split("-"))
        y,m=divmod(yy*12+mm-1+delta,12)
        self.month=self.when=f"{y:04d}-{m+1:02d}"
        self.render()
    def pick_date(self,value):
        self.when=value if self.when!=value else None
        self.render()
    def draw_calendar(self,arr):
        clear_layout(self.calbox)
        top=box(horizontal=True,space=5)
        self.calbox.addLayout(top)
        y,m=map(int,self.month.split("-"))
        top.addWidget(btn("‹",lambda:self.move_month(-1),"quiet"))
        top.addWidget(btn(f"{y} 年 {m} 月",lambda:self.pick_date(self.month),"quiet"))
        top.addWidget(btn("›",lambda:self.move_month(1),"quiet"))
        top.addStretch()
        top.addWidget(btn("所有日期",lambda:self.pick_date(None),"quiet"))
        grid=QGridLayout()
        grid.setSpacing(2)
        self.calbox.addLayout(grid)
        for j,day in enumerate("一二三四五六日"):
            t=label(day,"muted")
            t.setAlignment(Qt.AlignCenter)
            grid.addWidget(t,0,j)
        counts={}
        for r in arr:counts[r["day"]]=counts.get(r["day"],0)+1
        for i,week in enumerate(calendar.monthcalendar(y,m),1):
            for j,n in enumerate(week):
                if n==0:continue
                iso=f"{self.month}-{n:02d}"
                b=btn(str(n)+(" •" if iso in counts else ""),lambda d=iso:self.pick_date(d),"quiet")
                b.setFixedHeight(26)
                b.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
                style="padding:1px;font-size:13px;"
                if iso in counts:
                    style+="color:"+C["accent"]+";background:"+C["tint"]+";font-weight:700;"
                    b.setToolTip(str(counts[iso])+" 场活动")
                if iso==self.when:style+="background:#087969;color:white;"
                if iso==date.today().isoformat():style+="border:1px solid "+C["focus"]+";"
                b.setStyleSheet("QPushButton#quiet {"+style+"} QPushButton#quiet:hover{border:1px solid "+C["focus"]+";}")
                grid.addWidget(b,i,j)
    def select(self,item,*_):
        r=item.data(Qt.UserRole) if item else None
        self.current=r
        detail=QWidget()
        detail.setMinimumWidth(0)
        detail.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        layout=box(detail,margin=14,space=13)
        self.scroll.setWidget(detail)
        if not r:
            layout.addStretch()
            t=label("调整筛选条件后再试","muted")
            t.setAlignment(Qt.AlignCenter)
            layout.addWidget(t)
            layout.addStretch()
            return
        k=self.section
        line=box(horizontal=True,space=6)
        layout.addLayout(line)
        state=r.get("status") or r.get("level") or "未标记"
        line.addWidget(label(state,"badge"))
        if k=="job":line.addWidget(label("★"*int(r["priority"]),"accent"))
        line.addStretch()
        if k!="file":
            line.addWidget(btn("编辑记录",lambda:self.edit(r)))
        layout.addWidget(label(r["title"],"title",True))
        if k=="job":layout.addWidget(label(r["company"],"accent",True))
        if k=="file":
            path=Path(r["file"])
            layout.addWidget(label(str(path.relative_to(db.ROOT.parent)),"muted",True))
            layout.addWidget(btn("打开 PDF",lambda:open_item(self,path),"primary"))
            layout.addWidget(btn("打开所在目录",lambda:open_item(self,path.parent)))
            if r.get("url"):layout.addWidget(btn("查看岗位原帖",lambda:open_item(self,r["url"])))
            layout.addStretch()
            return
        def field(name,value):
            if not value:return
            g=box(space=4)
            g.addWidget(label(name,"label"))
            g.addWidget(label(value,"copy",True))
            layout.addLayout(g)
        layout.addWidget(label("   /   ".join(filter(None,[r["city"],r.get("category"),r.get("level") if k=="event" and r["status"] else ""])),"muted",True))
        action=box(horizontal=True,space=8)
        layout.addLayout(action)
        link=btn({"job":"打开招聘原帖  ↗","event":"查看活动详情  ↗","community":"访问社区  ↗"}[k],lambda:open_item(self,r["url"]),"primary")
        link.setToolTip(r["url"])
        action.addWidget(link,1)
        if k=="job" and r.get("resume"):
            action.addWidget(btn("岗位简历",lambda:open_item(self,db.docpath(r["resume"]))))
        sep(layout)
        if k=="job":
            field("岗位要点",r["summary"])
            field("跟进人",db.owner_label(r) or "尚未认领")
            field("投递日期",r["applied"])
            field("投递依据",r["proof"])
            field("发布时间（约）",r["posted"])
            field("简历版本",r["resume"])
        if k=="event":
            field("时间",r["day"]+"    "+r["time"])
            field("场地",r["venue"])
            field("费用与报名",r["cost"]+"    "+r["booking"])
            field("怎么准备",r["summary"])
            field("主办方",r["host"])
        if k=="community":field("社区介绍",r["summary"])
        field("笔记",r["notes"])
        sep(layout)
        info="   /   ".join(filter(None,[r.get("source","").replace("↗","").strip() if k=="job" else None, r.get("availability"), ("核实于 "+r["verified"] if r["verified"] else "尚未核实")]))
        layout.addWidget(label(info,"muted",True))
        layout.addWidget(label("记录 #"+str(r["id"])+"    版本 "+str(r["rev"]),"muted"))
        layout.addStretch()
    def edit(self,r):
        if self.section=="file":
            if r:open_item(self,Path(r["file"]))
            return
        dlg=Edit(self,self.section,r)
        if dlg.exec()==QDialog.Accepted:
            saved=dlg.result_row
            self.switch(self.section)
            if self.section=="event":
                self.month=saved["day"][:7]
            self.render(focus=saved["id"])
        dlg.deleteLater()
    def closeEvent(self,event):
        self.timer.stop()
        self.con.close()
        super().closeEvent(event)

def main():
    app=QApplication(sys.argv)
    app.setStyle("Fusion")
    def fail(exc,val,tb):
        logging.error("Unexpected error",exc_info=(exc,val,tb))
        QMessageBox.warning(None,"Job Tracker",str(val))
    logging.basicConfig(filename=str(db.HOME/"errors.log"),level=logging.ERROR,encoding="utf-8")
    sys.excepthook=fail
    win=Window()
    win.show()
    return app.exec()

if __name__=="__main__":
    sys.exit(main())
