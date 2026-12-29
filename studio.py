import json
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtGui import QColor,QPen
from PySide6.QtCore import Qt
from cases import cases, benchmark
from equilibrium import models
from process import *
import catalog

def combo(items):
    widget=QComboBox()
    widget.addItems(list(items))
    return widget

def button(layout,title,fn):
    b=QPushButton(title)
    def click():
        try:fn()
        except Exception as exc:QMessageBox.warning(b,'Check inputs',str(exc))
    b.clicked.connect(click)
    layout.addWidget(b)

def table(headers):
    w=QTableWidget(0,len(headers))
    w.setHorizontalHeaderLabels(headers)
    w.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    return w

def read(w):
    return [[w.item(i,j).text().strip() if w.item(i,j) else '' for j in range(w.columnCount())] for i in range(w.rowCount())]

def add(w,row):
    i=w.rowCount()
    w.insertRow(i)
    for j,v in enumerate(row):w.setItem(i,j,QTableWidgetItem(str(v)))

class Studio(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle('Flash Drum Designer 3 • Simulation')
        self.resize(1110,740)
        root=QVBoxLayout(self)
        def bar(layout):
            h=QHBoxLayout()
            layout.addLayout(h)
            return h
        top=bar(root)
        self.preset=combo(cases)
        top.addWidget(self.preset)
        button(top,'Load example',self.load)
        button(top,'Open',lambda:self.file(False))
        button(top,'Save',lambda:self.file(True))
        button(top,'Solve flash',self.run)
        button(top,'Export last report',self.export)
        tabs=self.tabs=QTabWidget()
        root.addWidget(tabs)
        def page(title):
            w=QWidget()
            tabs.addTab(w,title)
            return QVBoxLayout(w)
        feed=page('Feed')
        feed.addWidget(QLabel('Enter component flows in kmol/h. Search by name, formula or CAS. Catalog supplies identity and MW only.'))
        h=bar(feed)
        query=QLineEdit()
        hits=QComboBox()
        hits.setMinimumWidth(350)
        h.addWidget(query)
        h.addWidget(hits)
        def search():
            hits.clear()
            for r in catalog.search(query.text()):hits.addItem(r['name']+' • '+r['cas'],r)
        button(h,'Search',search)
        def insert():
            r=hits.currentData()
            if r:add(self.grid,[r['name'].replace(' ','_'),1,r['mw']])
        button(h,'Add chemical',insert)
        button(h,'Blank row',lambda:add(self.grid,[]))
        self.grid=table(['Chemical','kmol/h','MW','A','B','C','Cp','ΔHvap','Tc K','Pc bar','ω','K','D'])
        button(h,'Delete row',lambda:self.grid.removeRow(self.grid.currentRow()))
        feed.addWidget(self.grid)
        for msg in ['Fixed K uses y/x. For three phases also enter D = x₂/x₁.','Other models require A–ω. Antoine uses mmHg and °C. Cp in J/mol/K and latent heat in J/mol.','Check coefficient ranges independently. Energy uses constant Cp and latent heat for all models.']:
            feed.addWidget(QLabel(msg))
        h=bar(feed)
        self.model=combo([*models,'Fixed K','Three phases'])
        self.mode=combo(['TP','Adiabatic','Duty','V/F','Bubble','Dew'])
        h.addWidget(self.model)
        h.addWidget(self.mode)
        self.fields={}
        def fields(layout,pairs):
            form=QFormLayout()
            layout.addLayout(form)
            for label,v in pairs:
                self.fields[label]=QLineEdit(str(v))
                form.addRow(label,self.fields[label])
        fields(feed,[('Drum K',368),('Absolute bar',1.01325),('Feed K',330),('Feed vapor fraction',0),('Target kW or V/F',0),('Interactions','')])
        feed.addWidget(QLabel('Binary inputs separated by spaces • Wilson Λ12 Λ21   |   NRTL τ12 τ21 α   |   UNIQUAC τ12 τ21 r1 r2 q1 q2'))
        size=page('Vessel')
        size.addWidget(QLabel('Uses orientation, K, level, surge and margins from the main window. Enter outlet densities at the solved conditions.'))
        fields(size,[('Vapor kg/m³',3),('Liquid 1 kg/m³',800),('Liquid 2 kg/m³',1000),('Existing diameter m',1),('Existing length or height m',4),('Droplet μm',10),('Gas viscosity Pa s',.000018)])
        button(size,'Size from flash and rate existing vessel',lambda:self.run(True))
        size.addWidget(QLabel('Three-phase sizing combines liquid holdup using the lighter density for vapor capacity. Check interface separation separately.'))
        size.addStretch()
        sweep=page('Sensitivity')
        self.axis=combo(['Drum K','Absolute bar','Binary T–x–y'])
        sweep.addWidget(self.axis)
        fields(sweep,[('Start',350),('End',390)])
        button(sweep,'Plot 21 points',self.plot)
        self.chart=QGraphicsView()
        sweep.addWidget(self.chart)
        trainpage=page('Flowsheet')
        trainpage.addWidget(QLabel('Top to bottom • flash removes vapor, other units forward both phases. Valve K is a starting estimate.'))
        h=bar(trainpage)
        self.steps=table(['Unit','K','bar abs'])
        for kind in ['Heater','Cooler','Valve','Flash']:
            button(h,'+ '+kind,lambda k=kind:add(self.steps,[k,365,1]))
        button(h,'Remove',lambda:self.steps.removeRow(self.steps.currentRow()))
        trainpage.addWidget(self.steps)
        self.diagram=QGraphicsView()
        trainpage.addWidget(self.diagram)
        self.steps.cellChanged.connect(self.draw)
        self.steps.model().rowsRemoved.connect(self.draw)
        fields(trainpage,[('Final stream recycle fraction',0)])
        button(trainpage,'Solve train',self.network)
        books=page('Textbook Examples')
        self.book=combo(['Wankat 2-'+str(i) for i in range(1,5)]+['Smith–Van Ness 13.8'])
        books.addWidget(self.book)
        self.reference=QTextBrowser()
        books.addWidget(self.reference)
        def compare():
            name=self.book.currentText()
            self.reference.setPlainText(name+' • original data\n\n'+'\n'.join(f'{label}\nCalculated {a:.7g}    Published {b:g}    Difference {a/b-1:+.3%}\n' for label,a,b in benchmark(name)))
        button(books,'Compare with published result',compare)
        self.book.currentIndexChanged.connect(compare)
        compare()
        books.addWidget(QLabel('Editable fixed-K feeds for 2-2 and 13.8 are available in the top dropdown. Other comparisons use fixed reference inputs.'))
        self.output=QTextBrowser()
        page('Last calculation').addWidget(self.output)
        self.load()
        add(self.steps,['Flash',368,1])

    def draw(self,*args):
        scene=QGraphicsScene(self.diagram)
        self.diagram.setScene(scene)
        for i,row in enumerate(read(self.steps)):
            x=170*i
            scene.addRect(x,0,142,62,QPen(QColor('#147879')))
            scene.addText(row[0]+'\n'+row[1]+' K • '+row[2]+' bar').setPos(x+4,4)
            scene.addText('→').setPos(x+143,18)
            if row[0]=='Flash':scene.addText('↑ vapor').setPos(x,-27)

    def load(self):
        name=self.preset.currentText()
        self.grid.setRowCount(0)
        for r in cases[name]:add(self.grid,r)
        self.model.setCurrentText(['Raoult','Fixed K','Fixed K','Three phases'][self.preset.currentIndex()])
        self.mode.setCurrentIndex(0)
        for k,v in zip(list(self.fields)[:5],[(368,1.01325,330,0,0),(323.15,2,323.15,0,0),(353.15,1.1,353.15,0,0),(300,1.01325,300,0,0)][self.preset.currentIndex()]):self.fields[k].setText(str(v))
        self.tabs.setCurrentIndex(0)

    def data(self):
        return dict(feed=read(self.grid),steps=read(self.steps),settings={k:w.text() for k,w in self.fields.items()},model=self.model.currentText(),mode=self.mode.currentText())

    def file(self,save):
        path=(QFileDialog.getSaveFileName if save else QFileDialog.getOpenFileName)(self,'Simulation','','JSON (*.json)')[0]
        if not path:return
        if save:Path(path).write_text(json.dumps(self.data(),indent=2));return
        d=json.loads(Path(path).read_text())
        for w,key in [(self.grid,'feed'),(self.steps,'steps')]:
            w.setRowCount(0)
            for row in d[key]:add(w,row)
        for k,v in d['settings'].items():self.fields[k].setText(v)
        self.model.setCurrentText(d['model'])
        self.mode.setCurrentText(d['mode'])
        self.tabs.setCurrentIndex(0)

    def export(self):
        check(self.output.toPlainText(),'Run a calculation first')
        path=QFileDialog.getSaveFileName(self,'Report','','Text (*.txt)')[0]
        if path:Path(path).write_text(self.output.toPlainText(),encoding='utf8')

    def show_result(self,msg):
        self.output.setPlainText(msg+'\n\nSimulation inputs\n'+json.dumps(self.data(),indent=2,ensure_ascii=False))
        self.tabs.setCurrentIndex(self.tabs.count()-1)

    def args(self):
        rows=[]
        for row in read(self.grid):
            a=[float(v or 0) for v in row[1:]]
            check(row[0] and ' ' not in row[0] and np.isfinite(a).all() and min(a[:2])>0,'Use unique names without spaces and positive flow and MW')
            if self.model.currentIndex()<len(models):check(all(row[3:11]),'Complete property columns A through ω')
            rows.append([row[0],*a])
        check(len(rows)>=2 and len(set(r[0] for r in rows))==len(rows),'Provide at least two unique components')
        t,p,ti,q,target=[float(w.text()) for w in list(self.fields.values())[:5]]
        check(np.isfinite([t,p,ti,q,target]).all() and min(t,p,ti)>0 and 0<=q<=1,'Check operating conditions')
        return rows,self.model.currentText(),self.fields['Interactions'].text(),t,p,self.mode.currentText(),target,ti,q

    def network(self):
        rows,m,a,_,_,_,_,ti,q=self.args()
        check(m in models,'Choose a temperature-dependent model')
        self.show_result(train(rows,m,a,ti,q,[(k,float(t),float(p)) for k,t,p in read(self.steps)],float(self.fields['Final stream recycle fraction'].text())))

    def run(self,size=False):
        args=self.args()
        rows,m,a,t,p,mode=args[:6]
        f,mw=np.array([r[1:3] for r in rows]).T
        z=norm(f)
        h=0
        u=z*0
        if m=='Three phases':
            check(mode=='TP','Fixed partition data support TP only')
            b,x,y,h,u=three(z,*np.array([r[11:] for r in rows]).T)
            duty=None
        else:t,b,x,y,duty=solve(*args)
        V,L,H=sum(f)*np.array([b,1-b-h,h])
        error=max(abs(f-V*y-L*x-H*u))
        check(error<1e-7*sum(f),'Component balance failed')
        msg=f'{m}   {t:.6g} K   {p:.6g} bar abs   V/F {b:.8g}\nV {V:.7g}   L1 {L:.7g}   L2 {H:.7g} kmol/h   Max balance error {error:.3g} kmol/h\n'
        if duty is not None:msg+=f'Estimated duty {duty:.6g} kW (+ heating)\n'
        msg+='Component   vapor / liquid 1 / liquid 2   (kmol/h)\n'
        for r,v,l,j in zip(rows,V*y,L*x,H*u):msg+=f'{r[0]}   {v:.7g} / {l:.7g} / {j:.7g}\n'
        if size:
            rv,rl,rh,D,A,d,mu=[float(w.text()) for w in list(self.fields.values())[6:13]]
            check(min(rv,rl,rh)>0 and V>0 and L>0,'Enter positive densities and a two- or three-phase state')
            from dataclasses import replace
            base=self.parent()._build_inputs()
            if base.use_gpsa_k_factor:check(p>=1.01325,'Use manual K for vacuum')
            rho=min(rl,rh) if H else rl
            i=replace(base,vapor_mass_flow_kg_s=V*(y@mw)/3600,liquid_mass_flow_kg_s=rho*(L*(x@mw)/rl+H*(u@mw)/rh)/3600,vapor_density_kg_m3=rv,liquid_density_kg_m3=rho,pressure_bar_gauge=p-1.01325 if base.use_gpsa_k_factor else None)
            r=size_flash_drum(i)
            msg+=f'\n{i.orientation.value}   K {r.k_factor_used:.5g} m/s   Level {i.level:.1%}\nDesigned '+capacity(i,r.diameter_m,r.axial_length_m,d,mu)+'\nExisting '+capacity(i,D,A,d,mu)
        self.show_result(msg)

    def plot(self):
        args=list(self.args())
        check(args[1] in models,'Select a temperature-dependent model')
        series=[]
        if self.axis.currentIndex()==2:
            check(len(args[0])==2,'Select two components')
            w=fluid(args[0],args[1],args[4],args[2])
            for dew in [False,True]:series.append([(x,w.point(np.array([x,1-x]),dew)) for x in np.linspace(.001,.999,21)])
        else:
            line=[]
            args[5]='TP'
            for x in np.linspace(float(self.fields['Start'].text()),float(self.fields['End'].text()),21):
                args[3+self.axis.currentIndex()]=x
                line.append((x,solve(*args)[1]))
            series.append(line)
        scene=QGraphicsScene(self.chart)
        self.chart.setScene(scene)
        lo,hi=np.min(np.vstack(series),axis=0),np.max(np.vstack(series),axis=0)
        scene.addText(('First component • bubble (teal) and dew (orange), K' if len(series)>1 else self.axis.currentText()+' versus V/F')).setPos(0,-46)
        scene.addRect(0,0,650,290)
        for i,line in enumerate(series):
            last=None
            for x,y in line:
                pt=(np.array([x,y])-lo)/np.maximum(hi-lo,1e-12)
                cur=(650*pt[0],290*(1-pt[1]))
                if last:scene.addLine(*last,*cur,QPen(QColor(['teal','orange'][i]),2))
                scene.addEllipse(*cur,3,3).setToolTip(f'{x:g}, {y:g}')
                last=cur
        for x,y,v in [(0,295,lo[0]),(620,295,hi[0]),(-60,0,hi[1]),(-60,270,lo[1])]:scene.addText(f'{v:.5g}').setPos(x,y)

    def smoke(self):
        assert catalog.search('water')
        for i in range(4):
            self.preset.setCurrentIndex(i)
            self.load()
            self.run(True)
        self.preset.setCurrentIndex(0)
        self.load()
        self.network()
        self.plot()
