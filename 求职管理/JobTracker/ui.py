"""Native Qt widgets, drawing and edit form."""
from datetime import date
from pathlib import Path
import sqlite3
from PySide6.QtCore import Qt, QRectF, QSize, QUrl, QMimeData, Signal
from PySide6.QtGui import (QColor, QFont, QIcon, QPainter, QPen, QPixmap,
                           QDesktopServices, QDrag)
from PySide6.QtWidgets import (QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QLineEdit, QTextEdit, QScrollArea, QFormLayout,
    QDialog, QFileDialog, QMessageBox, QStyledItemDelegate, QStyle, QListWidget)
import tracker as db

C = {}
def palette(dark):
    C.update(dict(bg="#121b24",panel="#1b2935",ink="#ecf3f7",muted="#a3b5c4",line="#31414e",
                  soft="#223541",accent="#63dac0",tint="#183d3e",gold="#ffbd54",hover="#243540",
                  dim="#a5b4c3",focus="#4ab49c") if dark else
             dict(bg="#f3f6f8",panel="#ffffff",ink="#182e3a",muted="#546b7a",line="#dce5e9",
                  soft="#eff4f6",accent="#00796b",tint="#e2f5ef",gold="#c7770d",hover="#f5f9fb",
                  dim="#667d8b",focus="#13a189"))
palette(False)

def stylesheet():
    return """
    QWidget {color:%(ink)s; font-family:'Segoe UI','Microsoft YaHei UI'; font-size:14px;}
    QMainWindow,QDialog,#body {background:%(bg)s;}
    QFrame#panel, QWidget#panel {background:%(panel)s; border:1px solid %(line)s; border-radius:14px;}
    QFrame#rail {background:#112e38; border-radius:0;}
    QLabel {background:transparent;border:0;}
    QLabel#heading {font-size:25px;font-weight:700;}
    QLabel#title {font-size:19px;font-weight:650;}
    QLabel#label {font-size:13px;font-weight:600;color:%(muted)s;}
    QLabel#muted {font-size:13px;color:%(muted)s;}
    QLabel#copy {font-size:15px;}
    QLabel#accent {font-weight:600;color:%(accent)s;}
    QLabel#brand {font-size:18px;color:#f4fffc;font-weight:700;}
    QLabel#hint {font-size:12px;color:#a6c3cc;}
    QLabel#dot {color:#79e2bf;font-weight:600;font-size:13px;}
    QLabel#badge {color:%(accent)s;background:%(tint)s;border-radius:6px;padding:4px 9px;font-size:12px;font-weight:600;}
    QLabel#rule {background:%(line)s;}
    QPushButton {border-radius:8px;background:%(panel)s;border:1px solid %(line)s;padding:8px 13px;font-weight:500;}
    QPushButton:hover {background:%(hover)s;border-color:%(focus)s;}
    QPushButton:pressed,QPushButton:checked {color:%(accent)s;background:%(tint)s;border-color:%(focus)s;}
    QPushButton#primary {font-weight:600;color:white;background:#087969;border-color:#087969;}
    QPushButton#primary:hover {background:#096856;}
    QPushButton#nav {text-align:left;padding:12px 10px;font-size:15px;border:none;background:transparent;color:#c4d9de;}
    QPushButton#nav:checked {color:#f2fffc;background:#215752;font-weight:650;}
    QPushButton#nav:hover {background:#244753;}
    QPushButton#quiet {border:none;background:transparent;color:%(muted)s;padding:7px 9px;}
    QPushButton#quiet:checked,QPushButton#quiet:hover {color:%(accent)s;background:%(tint)s;}
    QPushButton#quiet[dragTarget="true"] {background:#087969;color:white;}
    QPushButton:disabled {color:%(dim)s;background:%(soft)s;}
    QLineEdit,QComboBox,QTextEdit {background:%(panel)s;border:1px solid %(line)s;border-radius:8px;padding:8px 9px;selection-background-color:#087969;selection-color:white;}
    QLineEdit:focus,QTextEdit:focus,QComboBox:focus {border-color:%(focus)s;}
    QComboBox {padding-right:15px;}
    QComboBox::drop-down {border:0;width:22px;}
    QComboBox QAbstractItemView {background:%(panel)s;color:%(ink)s;outline:0;selection-background-color:#087969;selection-color:white;}
    QScrollArea,QListWidget, QScrollArea>QWidget>QWidget {border:none;background:transparent;outline:0;}
    QScrollBar:vertical {width:7px;margin:0px;background:transparent;}
    QScrollBar::handle:vertical {background:%(line)s;min-height:30px;border-radius:3px;}
    QScrollBar::handle:vertical:hover {background:%(muted)s;}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
    QToolTip {background:#132f39;color:white;padding:6px;border:0;}
    """ % C

def label(text,style="",wrap=False):
    w=QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setText(str(text))
    w.setObjectName(style)
    w.setWordWrap(wrap)
    w.setMinimumWidth(0)
    if wrap:
        w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return w

def btn(text,slot,style="",check=False):
    b=QPushButton(text)
    b.setObjectName(style)
    b.setCursor(Qt.PointingHandCursor)
    b.setCheckable(check)
    b.clicked.connect(lambda checked=False:slot())
    b.setAutoDefault(False)
    return b

def box(parent=None,horizontal=False,margin=0,space=10):
    l=QHBoxLayout(parent) if horizontal else QVBoxLayout(parent)
    l.setContentsMargins(margin,margin,margin,margin)
    l.setSpacing(space)
    return l

def panel(style="panel"):
    w=QFrame()
    w.setObjectName(style)
    return w

def sep(layout):
    line=label("","rule")
    line.setFixedHeight(1)
    layout.addWidget(line)

class Picker(QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(C["muted"]),1.5,Qt.SolidLine,Qt.RoundCap))
        x,y=self.width()-16,self.height()//2
        p.drawLine(x-4,y-2,x,y+2)
        p.drawLine(x,y+2,x+4,y-2)
        p.end()

def combo(items):
    w=Picker()
    w.addItems(items)
    w.setMinimumWidth(105)
    w.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    w.setCursor(Qt.PointingHandCursor)
    w.wheelEvent=lambda e:e.ignore()
    return w

class Records(QListWidget):
    def startDrag(self,actions):
        item=self.currentItem()
        if not item or item.data(Qt.UserRole)["kind"] not in db.STATES:
            return
        drag=QDrag(self)
        mime=QMimeData()
        r=item.data(Qt.UserRole)
        mime.setData("application/x-job-tracker",str(r["id"]).encode())
        drag.setMimeData(mime)
        drag.setPixmap(self.viewport().grab(self.visualItemRect(item)).scaledToWidth(230,Qt.SmoothTransformation))
        self.dragged=r
        drag.exec(Qt.CopyAction)
        self.dragged=None

class StatusTarget(QPushButton):
    moved=Signal(dict,str)
    def __init__(self,title,key,source):
        super().__init__(title)
        self.source=source
        self.key=key
        self.setObjectName("quiet")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAcceptDrops(key not in ("","更多"))
        if self.acceptDrops():
            self.setToolTip("点击筛选，或拖动卡片到这里更改状态")
    def highlight(self,on):
        self.setProperty("dragTarget",on)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()
    def dragEnterEvent(self,e):
        if e.source() is self.source and e.mimeData().hasFormat("application/x-job-tracker"):
            e.acceptProposedAction()
            self.highlight(True)
    def dragLeaveEvent(self,e):
        self.highlight(False)
    def dropEvent(self,e):
        self.highlight(False)
        if e.source() is self.source and getattr(self.source,"dragged",None):
            e.acceptProposedAction()
            self.moved.emit(self.source.dragged,self.key)

def logo(size=128):
    pm=QPixmap(size,size)
    pm.fill(Qt.transparent)
    p=QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size/64,size/64)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#0f907c"))
    p.drawRoundedRect(QRectF(0,0,64,64),16,16)
    for x,y,h,c in [(13,34,17,"#8fdfbc"),(26,23,28,"#c7f7df"),(39,12,39,"#ffffff")]:
        p.setBrush(QColor(c))
        p.drawRoundedRect(QRectF(x,y,10,h),4,4)
    p.end()
    return pm

def glyph(name, color="#cae5e3"):
    pm=QPixmap(48,48)
    pm.fill(Qt.transparent)
    p=QPainter(pm)
    p.scale(2,2)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color),1.7,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    if name=="job":
        p.drawRoundedRect(QRectF(2,7,20,14),3,3)
        p.drawRoundedRect(QRectF(8,3,8,4),1,1)
        p.drawLine(3,12,21,12)
        p.drawLine(12,11,12,14)
    if name=="event":
        p.drawRoundedRect(QRectF(3,5,18,16),3,3)
        for x in [8,16]: p.drawLine(x,3,x,7)
        p.drawLine(3,10,21,10)
        for x in [8,12,16]:p.drawPoint(x,15)
    if name=="community":
        p.drawEllipse(QRectF(4,4,8,8))
        p.drawArc(QRectF(1,14,14,12),0,180*16)
        p.drawArc(QRectF(10,4,8,8),-75*16,150*16)
        p.drawArc(QRectF(9,14,13,12),0,80*16)
    if name=="file":
        p.drawRoundedRect(QRectF(5,2,14,20),2,2)
        for y in [8,12,16]: p.drawLine(9,y,15 if y!=16 else 12,y)
    p.end()
    return QIcon(pm)

def open_item(parent,target):
    if isinstance(target,Path):
        if not target.exists():
            QMessageBox.warning(parent,"文件不存在",str(target))
            return
        url=QUrl.fromLocalFile(str(target))
    else:
        try:
            db.canonical(target)
        except ValueError as e:
            QMessageBox.warning(parent,"链接无效",str(e))
            return
        url=QUrl(target)
    if not QDesktopServices.openUrl(url):
        QMessageBox.warning(parent,"无法打开","请检查默认应用或链接。")

def clear_layout(layout):
    while layout.count():
        it=layout.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
        elif it.layout():
            clear_layout(it.layout())

def font(px,bold=False):
    f=QFont("Segoe UI")
    f.setPixelSize(px)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    return f

class Cards(QStyledItemDelegate):
    def sizeHint(self,opt,index):
        return QSize(50,106)
    def paint(self,p,opt,index):
        r=index.data(Qt.UserRole)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        a=opt.rect.adjusted(1,1,-5,-8)
        active=bool(opt.state & QStyle.State_Selected)
        hover=bool(opt.state & QStyle.State_MouseOver)
        p.setPen(QPen(QColor(C["focus" if active else "line"]),1.5 if active else 1))
        p.setBrush(QColor(C["tint" if active else "hover" if hover else "panel"]))
        p.drawRoundedRect(a,12,12)
        p.translate(a.topLeft())
        w=a.width()
        def text(x,y,width,h,string,px=13,bold=False,color="muted",align=Qt.AlignLeft):
            p.setFont(font(px,bold))
            p.setPen(QColor(C.get(color,color)))
            p.drawText(QRectF(x,y,width,h),Qt.AlignVCenter|align,
                       p.fontMetrics().elidedText(string,Qt.ElideRight,max(0,int(width))))
        j=r["kind"]=="job"
        e=r["kind"]=="event"
        if j:
            top=r["company"].split("（")[0]
            sub=r["title"]
            meta=r["city"]+"    /    "+r["category"]
            tag="★"*int(r["priority"])
            status=r["status"] if r["availability"]=="开放" or r["status"]!="未投" else r["availability"]
            if r["owner"]: status=db.owner_label(r)+"   "+status
        else:
            top=r["title"]
            sub=r["time"]+"   "+r["city"] if e else r["summary"]
            meta=r["category"]+"   /   "+r["cost"] if e else r["city"]
            status=(r.get("status") or r["level"])
            tag=""
        color=["#14665d","#495b93","#805339","#35637c","#76517a"][sum(map(ord,top))%5]
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(14,15,44,44),11,11)
        if e:
            dt=date.fromisoformat(r["day"])
            text(14,16,44,17,str(dt.month)+"月",11,True,"#edfffb",Qt.AlignCenter)
            text(14,31,44,25,str(dt.day),19,True,"#ffffff",Qt.AlignCenter)
        else:
            text(14,15,44,44,top[:2].upper(),16,True,"#ffffff",Qt.AlignCenter)
        text(71,11,w-90-(62 if tag else 0),24,top,16,True,"ink")
        text(71,37,w-88,22,sub,14,False,"ink")
        sw=max(72,len(status)*9+12)
        text(71,65,w-96-sw,20,meta,12)
        text(w-16-sw,64,sw,22,status,12,True,"accent",Qt.AlignRight)
        if tag: text(w-91,10,75,24,tag,16,True,"gold",Qt.AlignRight)
        p.restore()

LABELS=dict(title="名称", company="公司",city="城市",category="类型",priority="优先级",status="我的状态",
    summary="要点",url="原帖网址",source="来源",posted="发布日期",applied="投递日期",resume="简历版本",
    notes="笔记",owner="负责人",verified="核实日期",availability="招聘状态",proof="投递依据",day="活动日期",
    time="时间",venue="地点",host="主办方",level="级别",cost="费用",booking="报名情况")

class Edit(QDialog):
    def __init__(self,parent,kind,row=None):
        super().__init__(parent)
        self.con=parent.con
        self.row=row
        self.kind=kind
        self.result_row=None
        self.setWindowTitle(("编辑" if row else "新增")+{"job":"岗位","event":"活动","community":"社区"}[kind])
        self.resize(620,min(750,self.screen().availableGeometry().height()-90))
        layout=box(self,margin=18,space=14)
        layout.addWidget(label(self.windowTitle(),"title"))
        area=QScrollArea()
        area.setWidgetResizable(True)
        layout.addWidget(area)
        inner=QWidget()
        area.setWidget(inner)
        form=QFormLayout(inner)
        form.setContentsMargins(0,0,12,0)
        form.setVerticalSpacing(11)
        form.setHorizontalSpacing(16)
        d=row or db.empty(kind)
        self.fields={}
        opts={"status":db.STATES.get(kind,[]),"owner":db.OWNERS,"priority":["3","2","1"],"availability":db.AVAIL}
        order=[f for f in ("status","owner","notes","applied","resume","proof") if f in d]
        for k in order+[k for k in db.FIELDS[kind] if k not in order and k!="claimed"]:
            v=d[k]
            if k in opts:
                if k=="owner":
                    # A person can release an unsubmitted job, but cannot assign an agent session.
                    opts[k]=["","本人"]
                    if v in db.OWNERS[2:]:
                        opts[k]=[v,""] if row["status"]=="未投" else [v]
                field=combo(opts[k])
                field.setCurrentText(v)
                if k=="owner" and row and row["owner"] in db.OWNERS[2:]:
                    field.setEnabled(row["status"]=="未投")
            elif k in ("notes","summary"):
                field=QTextEdit()
                field.setAcceptRichText(False)
                field.setPlainText(v)
                field.setFixedHeight(88)
            else:
                field=QLineEdit(v)
                field.setMinimumWidth(80)
                if k in ("day","posted","applied","verified"): field.setPlaceholderText("YYYY-MM-DD")
                if k=="url": field.setPlaceholderText("https://")
                if k=="resume": field.setPlaceholderText("选择岗位简历下的 PDF")
            self.fields[k]=field
            name=("职位" if kind=="job" else "活动" if kind=="event" else "社区") if k=="title" else LABELS[k]
            if k=="resume":
                line=box(horizontal=True)
                line.addWidget(field,1)
                line.addWidget(btn("选择 PDF",self.pick))
                form.addRow(name,line)
            else:
                form.addRow(name,field)
        self.error=label("","muted",True)
        self.error.setStyleSheet("color:#db7544")
        layout.addWidget(self.error)
        line=box(horizontal=True)
        layout.addLayout(line)
        line.addStretch()
        line.addWidget(btn("取消",self.reject))
        line.addWidget(btn("保存更改" if row else "保存",self.submit,"primary"))
    def pick(self):
        fn,_=QFileDialog.getOpenFileName(self,"选择岗位简历",str(db.DOCS),"PDF (*.pdf)")
        if fn:
            try:
                self.fields["resume"].setText(db.docpath(fn).relative_to(db.ROOT).as_posix())
            except ValueError as e:
                self.error.setText(str(e))
    def submit(self):
        d={k:(w.currentText() if isinstance(w,QComboBox) else w.toPlainText() if isinstance(w,QTextEdit) else w.text()) for k,w in self.fields.items()}
        r=self.row or {}
        if r.get("owner") in db.OWNERS[2:] and d.get("owner")!=r["owner"]:
            if r["status"]!="未投" or d.get("status")!="未投":
                self.error.setText("只可解除确定未提交的岗位，请勿同时更改状态。")
                return
            if QMessageBox.question(self,"确认交接","请确认 "+db.owner_label(r)+" 已停止处理且未提交。解除认领？",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                return
        elif r.get("owner") in db.OWNERS[2:] and d.get("status")!=r.get("status"):
            if QMessageBox.question(self,"岗位已认领","此岗位由 "+r["owner"]+" 负责，确认已经和对方核对状态？")!=QMessageBox.Yes:
                return
        try:
            self.result_row=db.save(self.con,self.kind,d,"本人",r.get("id"),r.get("rev",0))
        except (ValueError,sqlite3.Error,OSError) as e:
            self.error.setText(str(e))
            return
        self.accept()
