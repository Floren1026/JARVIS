"""Preview, name and replay local workflows through the normal approval UI."""
import sqlite3
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox,QHBoxLayout,QLabel,QLineEdit,QListWidget,
                               QListWidgetItem,QMessageBox,QPushButton,QVBoxLayout,QWidget)
from jarvis.runtime import skills


class SkillPage(QWidget):
    def __init__(self,panel):
        super().__init__()
        self.panel=panel
        self.store=panel.profile.skills
        self.request=None
        box=QVBoxLayout(self)
        box.setContentsMargins(0,8,0,0)
        box.setSpacing(10)
        self.switch=QCheckBox("在本机识别重复流程并建议保存")
        self.switch.clicked.connect(self.toggle)
        box.addWidget(self.switch)
        info=QLabel("仅统计支持的应用名、网站别名和步骤。30 天内跨会话或日期重复 3 次后建议保存。搜索词和正文每次运行时填写。",objectName="hint")
        info.setWordWrap(True)
        box.addWidget(info)
        self.list=QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentRowChanged.connect(self.select)
        box.addWidget(self.list,1)
        self.detail=QLabel(objectName="endpoint")
        self.detail.setTextFormat(Qt.PlainText)
        self.detail.setWordWrap(True)
        box.addWidget(self.detail)
        self.field=QLineEdit()
        self.field.setAccessibleName("技能名称或本次运行参数")
        box.addWidget(self.field)
        controls=QHBoxLayout()
        self.secondary=QPushButton()
        self.primary=QPushButton(objectName="go")
        for button in (self.secondary,self.primary):
            button.setAutoDefault(False)
            controls.addWidget(button)
        self.primary.clicked.connect(self.apply)
        self.secondary.clicked.connect(self.remove)
        box.addLayout(controls)
        self.status=QLabel("运行时按当前权限执行，按 Esc 可停止。",objectName="hint")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        box.addWidget(self.status)

    def toggle(self,on):
        if not on and QMessageBox.question(self,"关闭流程识别","同时清除重复流程统计和忽略记录？已保存的技能将保留。")!=QMessageBox.Yes:
            self.switch.setChecked(True)
            return
        try:
            self.store.configure(on)
            self.status.setText("已开启，从新的操作开始统计。" if on else "流程识别已关闭。")
        except sqlite3.Error:
            self.status.setText("暂时无法保存设置。")
        self.refresh()

    def refresh(self,choose=None):
        self.list.clear()
        self.rows=[]
        try:
            self.switch.setChecked(self.store.enabled())
            current=skills.capture(self.panel.engine.plan)
            saved=self.store.saved()
            proposals=self.store.suggestions()
            if (current and not self.store.ignored(current) and current not in proposals
                    and not any(skill.recipe==current for skill in saved)):
                self.rows.append(("最近完成",current,None,False))
            for recipe,n in proposals.items():
                self.rows.append((f"建议保存  ·  已使用 {n} 次",recipe,None,True))
            for skill in saved:
                self.rows.append((skill.name,skill.recipe,skill,False))
            for label,recipe,skill,_ in self.rows:
                try:
                    description=skills.preview(recipe)
                except ValueError:
                    description="无法读取此技能，请删除并重新保存。"
                self.list.addItem(QListWidgetItem(label+"\n"+description))
        except sqlite3.Error:
            self.status.setText("暂时无法访问技能库。")
        if not self.list.count():
            self.select(-1)
            return
        index=next((i for i,row in enumerate(self.rows) if row[2] and row[2].id==choose),0)
        self.list.setCurrentRow(index)

    def select(self,index):
        self.field.clear()
        self.primary.setVisible(index>=0)
        self.secondary.hide()
        self.field.hide()
        if index<0:
            self.detail.setText("先试试“打开计算器，然后打开记事本”。完成后回到这里，即可给流程取名。")
            return
        label,recipe,skill,suggested=self.rows[index]
        self.secondary.setVisible(bool(skill or suggested))
        self.secondary.setText("删除技能" if skill else "不再建议")
        self.primary.setText("运行技能" if skill else "保存技能")
        try:
            field=skills.parameter(recipe)
        except ValueError as exc:
            self.detail.setText(str(exc))
            self.primary.hide()
            return
        self.field.setVisible(not skill or bool(field))
        self.field.setPlaceholderText(f"本次{field}" if skill else "给流程取名，例如「开工」")
        self.field.setMaxLength(300 if skill else 24)
        if skill:
            suffix=f"：{field}" if field else ""
            self.detail.setText(skill.warning() or f"已完整运行 {skill.runs} 次。可说“执行技能 {label}{suffix}”。")
        else:
            self.detail.setText("保存后每次填写"+field+"。" if field else "保存操作顺序，运行时检查权限。")

    def apply(self):
        index=self.list.currentRow()
        if index<0:
            return
        _,recipe,skill,_=self.rows[index]
        try:
            value=self.field.text().strip()
            if not skill:
                number=self.store.save(value,recipe)
                self.refresh(number)
                self.status.setText("技能已保存在本机。")
                return
            if self.panel.engine.pending or self.panel.busy or self.panel.engine.awaiting_skill_input:
                self.status.setText("请先完成或取消当前操作。")
                return
            if self.store.get(skill.name)!=skill:
                self.refresh()
                self.status.setText("技能已变化，请重新选择。")
                return
            skills.expand(recipe,value)
            # An explicit menu selection replaces an expired argument prompt.
            self.panel.engine.cancel_pending()
            self.request="执行技能 "+skill.name+("："+value if value else "")
            self.window().accept()
        except ValueError as exc:
            self.status.setText(str(exc))
        except sqlite3.Error:
            self.status.setText("暂时无法访问技能库。")

    def remove(self):
        index=self.list.currentRow()
        if index<0:
            return
        _,recipe,skill,suggested=self.rows[index]
        try:
            if skill:
                if QMessageBox.question(self,"删除技能",f"确定删除「{skill.name}」？")!=QMessageBox.Yes:
                    return
                self.store.delete(skill.id)
            elif suggested:
                self.store.dismiss(recipe)
            self.refresh()
            self.status.setText("已删除技能。" if skill else "已忽略这个重复流程。")
        except sqlite3.Error:
            self.status.setText("暂时无法更新技能库。")
