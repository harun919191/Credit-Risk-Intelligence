"""Generate a local PBIP/PBIR project from verified aggregate assets only."""
from bootstrap import ROOT
from pathlib import Path
import json,csv,hashlib,sys
P=ROOT/'project';MODEL=P/'HistoricalPortfolio.SemanticModel';REPORT=P/'HistoricalPortfolio.Report';DEF=REPORT/'definition'
S='https://developer.microsoft.com/json-schemas/fabric/item/report/definition/'
def write(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
def lit(v):return {'expr':{'Literal':{'Value':('true' if v else 'false') if type(v)==bool else str(v)+'D' if isinstance(v,(int,float)) else "'"+str(v).replace("'","''")+"'"}}}
def color(value):return {'solid':{'color':lit(value)}}
def obj(**props):return [{'properties':props}]
def field(table,column,measure=False):return {('Measure' if measure else 'Column'):{'Expression':{'SourceRef':{'Entity':table}},'Property':column}}
def projection(table,name,measure=False):return {'field':field(table,name,measure),'queryRef':table+'.'+name,'nativeQueryRef':name}
MEASURES={
'FactPortfolio':{
 'Total historical loans':('COALESCE(SUM(FactPortfolio[LoanCount]), 0)','#,0','All resolved sampled DEVELOPMENT loans in the current year/month, purpose and ownership context.'),
 'Fully Paid loans':('COALESCE(SUM(FactPortfolio[FullyPaidCount]), 0)','#,0','Observed Fully Paid outcomes, not a model prediction.'),
 'Charged Off loans':('COALESCE(SUM(FactPortfolio[ChargedOffCount]), 0)','#,0','Observed Charged Off outcomes, not a model prediction.'),
 'Historical charge-off rate':('DIVIDE([Charged Off loans], [Total historical loans])','0.00%','Observed Charged Off / all resolved loans in identical filter context; BLANK when denominator is zero.')},
 **{('Fact'+kind):{
   kind+' distribution loans':('COALESCE(SUM(Fact'+kind+'[LoanCount]), 0)','#,0','Count within this financial display band and the shared calendar/purpose/ownership filters. Never add across the four facts.'),
   kind+' Charged Off loans':('COALESCE(SUM(Fact'+kind+'[ChargedOffCount]), 0)','#,0','Observed Charged Off count within this display band.'),
   kind+' charge-off rate':('DIVIDE(['+kind+' Charged Off loans], ['+kind+' distribution loans])','0.00%','Within-band historical outcome rate; BLANK for an empty band.')}
   for kind in ['Amount','Income','DTI']}}

def model():
    tables=[];relationships=[];all_m={}
    for file in sorted((ROOT/'data').glob('*.csv')):
        name=file.stem
        with file.open(encoding='utf8') as f:columns=next(csv.reader(f))
        numeric={'MonthKey','Year','MonthNumber','BandKey','SortOrder','AmountBand','IncomeBand','DTIBand','LoanCount','FullyPaidCount','ChargedOffCount'}
        coldefs=[];types=[]
        for c in columns:
            datatype='int64' if c in numeric else 'string';d={'name':c,'dataType':datatype,'sourceColumn':c,'summarizeBy':'none'}
            if name.startswith('Fact') or c in ['MonthKey','BandKey','SortOrder','MonthNumber']:d['isHidden']=True
            if c=='Band':d['sortByColumn']='SortOrder'
            if c=='Month':d['sortByColumn']='MonthNumber'
            coldefs.append(d);types.append('{"'+c+'", '+('Int64.Type' if datatype=='int64' else 'type text')+'}')
        source_path=str(file.resolve()).replace('"','""')
        checks=' and '.join(['List.AllTrue(List.Transform(Typed[LoanCount], each _ > 0))','List.AllTrue(List.Transform(Table.ToRecords(Typed), each [LoanCount] = [FullyPaidCount] + [ChargedOffCount] and [FullyPaidCount] >= 0 and [ChargedOffCount] >= 0))','List.Sum(Typed[LoanCount]) = 48202']) if name.startswith('Fact') else 'true'
        m='let\n Source = Csv.Document(File.Contents("'+source_path+'"),[Delimiter=",", Columns='+str(len(columns))+', Encoding=65001, QuoteStyle=QuoteStyle.Csv]),\n Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),\n Checked = if Table.ColumnNames(Headers) = '+json.dumps(columns).replace('[','{').replace(']','}')+' then Headers else error "Aggregate schema mismatch",\n Typed = Table.TransformColumnTypes(Checked, {'+', '.join(types)+'}, "en-US"),\n Guarded = if '+checks+' then Typed else error "Aggregate population/count reconciliation failed"\nin\n Guarded'
        all_m[name]=m
        measuredefs=[{'name':n,'expression':expr,'formatString':fmt,'description':description} for n,(expr,fmt,description) in MEASURES.get(name,{}).items()]
        table={'name':name,'columns':coldefs,'partitions':[{'name':name,'mode':'import','source':{'type':'m','expression':m.splitlines()}}]}
        if measuredefs:table['measures']=measuredefs
        tables.append(table)
    for fact in ['FactPortfolio','FactAmount','FactIncome','FactDTI']:
        for column,dim,key in [('MonthKey','DimCalendar','MonthKey'),('Purpose','DimPurpose','Purpose'),('Ownership','DimOwnership','Ownership')]:
            relationships.append({'name':fact+'_'+column,'fromTable':fact,'fromColumn':column,'fromCardinality':'many','toTable':dim,'toColumn':key,'toCardinality':'one','crossFilteringBehavior':'oneDirection','isActive':True})
        if fact!='FactPortfolio':
            kind=fact[4:];relationships.append({'name':fact+'_Band','fromTable':fact,'fromColumn':kind+'Band','fromCardinality':'many','toTable':'Dim'+kind,'toColumn':'BandKey','toCardinality':'one','crossFilteringBehavior':'oneDirection','isActive':True})
    write(MODEL/'definition.pbism',{'$schema':'https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json','version':'1.0','settings':{}})
    write(MODEL/'model.bim',{'name':'M31882_Historical_Development','compatibilityLevel':1567,'model':{'culture':'en-US','defaultPowerBIDataSourceVersion':'powerBI_V3','sourceQueryCulture':'en-US','tables':tables,'relationships':relationships,'annotations':[{'name':'PBI_QueryOrder','value':json.dumps([t['name'] for t in tables])},{'name':'M31882Scope','value':'Verified 2013-2014 DEVELOPMENT aggregates only; no predictions or live assessments.'}]}})
    (ROOT/'definitions/power_query.m').write_text('\n\n'.join('// '+name+'\n'+m for name,m in all_m.items()),encoding='utf8')
    (ROOT/'definitions/measures.dax').write_text('\n\n'.join("-- "+description+'\n'+"'"+table+"'["+name+'] = '+expr+'\n-- Format: '+fmt for table,ms in MEASURES.items() for name,(expr,fmt,description) in ms.items()),encoding='utf8')

class Page:
    def __init__(self,name,title):self.name=name;self.title=title;self.visuals=[];self.charts=[];self.slicers=[]
    def add(self,name,kind,x,y,w,h,query=None,objects=None,container=None):
        v={'$schema':S+'visualContainer/2.4.0/schema.json','name':name,'position':{'x':x,'y':y,'z':len(self.visuals)*1000,'height':h,'width':w,'tabOrder':len(self.visuals)},'visual':{'visualType':kind}}
        if query:v['visual']['query']={'queryState':query}
        if objects:v['visual']['objects']=objects
        if container:v['visual']['visualContainerObjects']=container
        self.visuals.append(v);return v
    def text(self,name,text,x,y,w,h,size=12,bold=False,bg=None):
        paragraphs=[{'textRuns':[{'value':line,'textStyle':{'fontFamily':'Segoe UI','fontSize':str(size)+'pt','fontWeight':'bold' if bold else 'normal','color':'#18363D'}}],'horizontalTextAlignment':'left'} for line in text.split('\n')]
        return self.add(name,'textbox',x,y,w,h,objects={'general':obj(paragraphs=paragraphs)},container={'background':obj(show=lit(bg is not None),**({'color':color(bg)} if bg else {}))})
    def chrome(self):
        self.text('heading',self.title,24,8,1228,40,23,True)
        self.text('scope','M31882 · 2013–2014 resolved DEVELOPMENT sample · Actual historical outcomes, not model probabilities',24,49,1228,30,11)
        for name,table,col,title,x,width in [('year','DimCalendar','Year','Year',24,160),('month','DimCalendar','YearMonth','Origination month',200,230),('purpose','DimPurpose','PurposeLabel','Purpose',446,420),('ownership','DimOwnership','OwnershipLabel','Home ownership',882,372)]:
            v=self.add('slicer_'+name,'slicer',x,86,width,76,{'Values':{'projections':[projection(table,col)]}},{'data':obj(mode=lit('Dropdown')),'header':obj(show=lit(True),text=lit(title),textSize=lit(11))},{'padding':obj(top=lit(8),bottom=lit(8),left=lit(8),right=lit(8)),'background':obj(show=lit(True),color=color('#FFFFFF'),transparency=lit(0))})
            self.slicers.append(v['name'])
        for i,(measure,title) in enumerate([('Total historical loans','Historical loans'),('Fully Paid loans','Fully Paid'),('Charged Off loans','Charged Off'),('Historical charge-off rate','Historical charge-off rate')]):
            self.add('kpi_'+str(i),'cardVisual',24+312*i,178,294,96,{'Data':{'projections':[projection('FactPortfolio',measure,True)]}},
                {'value':[{'properties':{'fontSize':lit(29),'displayUnits':lit(0)},'selector':{'id':'default'}}],'label':[{'properties':{'show':lit(False)},'selector':{'id':'default'}}]},
                {'title':obj(show=lit(True),text=lit(title),fontSize=lit(12)),'background':obj(show=lit(True),color=color('#FFFFFF'),transparency=lit(0)),'padding':obj(top=lit(8),bottom=lit(8),left=lit(12),right=lit(12))})
        self.text('footer','Page slicers intersect year/month, purpose and ownership. Rate denominator = all selected resolved loans; blank if empty. Local academic use only.',24,866,1230,30,10)
    def chart(self,name,kind,title,table,col,measure_table,measure,x,y,w,h,tooltips=None,sort=True):
        query={'Category':{'projections':[projection(table,col)]},'Y':{'projections':[projection(measure_table,measure,True)]}}
        if tooltips:query['Tooltips']={'projections':[projection(t,m,True) for t,m in tooltips]}
        v=self.add(name,kind,x,y,w,h,query,{'labels':obj(show=lit(True),fontSize=lit(10),labelDisplayUnits=lit(0))},
            {'title':obj(show=lit(True),text=lit(title),fontSize=lit(13)),'background':obj(show=lit(True),color=color('#FFFFFF'),transparency=lit(0)),'padding':obj(top=lit(10),bottom=lit(10),left=lit(10),right=lit(10)),'visualTooltip':obj(show=lit(True)),'general':obj(altText=lit(title+'. Values reflect the selected development population, not model risk.'))})
        if sort:v['visual']['query']['sortDefinition']={'sort':[{'field':field(table,col),'direction':'Ascending'}],'isDefaultSort':True}
        self.charts.append(v['name']);return v
    def table(self,name,title,fields,x,y,w,h):
        v=self.add(name,'tableEx',x,y,w,h,{'Values':{'projections':[projection(*args) for args in fields]}},container={'title':obj(show=lit(True),text=lit(title),fontSize=lit(13)),'background':obj(show=lit(True),color=color('#FFFFFF'),transparency=lit(0)),'padding':obj(top=lit(10),bottom=lit(10),left=lit(10),right=lit(10))})
        self.charts.append(v['name']);return v
    def save(self):
        interactions=[{'source':source,'target':target['name'],'type':'NoFilter'} for source in self.charts for target in self.visuals if source!=target['name']]
        page={'$schema':S+'page/2.0.0/schema.json','name':self.name,'displayName':self.title,'displayOption':'FitToPage','width':1280,'height':904,'objects':{'background':obj(color=color('#F4F6F5'),transparency=lit(0))},'visualInteractions':interactions}
        write(DEF/'pages'/self.name/'page.json',page)
        for v in self.visuals:write(DEF/'pages'/self.name/'visuals'/v['name']/'visual.json',v)
        return page

def report():
    write(P/'HistoricalPortfolio.pbip',{'$schema':'https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json','version':'1.0','artifacts':[{'report':{'path':'HistoricalPortfolio.Report'}}],'settings':{'enableAutoRecovery':True}})
    write(REPORT/'definition.pbir',{'$schema':'https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json','version':'4.0','datasetReference':{'byPath':{'path':'../HistoricalPortfolio.SemanticModel'}}})
    write(DEF/'version.json',{'$schema':S+'versionMetadata/1.0.0/schema.json','version':'2.0.0'})
    theme={'name':'M31882 Historical','dataColors':['#176B61','#B87538','#497E9B','#8C6DA5','#73948C','#C9AE70'],'background':'#F4F6F5','foreground':'#20393F','tableAccent':'#176B61'}
    write(REPORT/'StaticResources/RegisteredResources/M31882_theme.json',theme)
    write(DEF/'report.json',{'$schema':S+'report/3.0.0/schema.json','themeCollection':{'baseTheme':{'name':'CY24SU06','reportVersionAtImport':{'visual':'2.4.0','report':'3.0.0','page':'2.0.0'},'type':'SharedResources'},'customTheme':{'name':'M31882_theme.json','reportVersionAtImport':{'visual':'2.4.0','report':'3.0.0','page':'2.0.0'},'type':'RegisteredResources'}},'resourcePackages':[{'name':'RegisteredResources','type':'RegisteredResources','items':[{'name':'M31882_theme.json','path':'M31882_theme.json','type':'CustomTheme'}]}],'settings':{'exportDataMode':'None','useStylableVisualContainerHeader':True}})
    pages=[]
    page=Page('Overview','Historical portfolio overview');page.chrome()
    page.chart('monthly','lineChart','Monthly loan volume · selected resolved sample','DimCalendar','YearMonth','FactPortfolio','Total historical loans',24,294,790,250,tooltips=[('FactPortfolio','Historical charge-off rate')])
    page.table('years','Origination-year comparison',[('DimCalendar','Year'),('FactPortfolio','Total historical loans',True),('FactPortfolio','Historical charge-off rate',True)],834,294,420,250)
    page.chart('amount','clusteredColumnChart','Loan amount distribution · USD (provisional)','DimAmount','Band','FactAmount','Amount distribution loans',24,564,600,280,tooltips=[('FactAmount','Amount Charged Off loans'),('FactAmount','Amount charge-off rate')])
    page.table('ownership','Ownership · counts and historical outcome rate',[('DimOwnership','OwnershipLabel'),('FactPortfolio','Total historical loans',True),('FactPortfolio','Charged Off loans',True),('FactPortfolio','Historical charge-off rate',True)],644,564,610,280);pages.append(page.save())
    page=Page('Purpose','Purpose and historical outcomes');page.chrome()
    page.chart('purpose_volume','clusteredBarChart','Historical loan count by purpose','DimPurpose','PurposeLabel','FactPortfolio','Total historical loans',24,294,600,530,tooltips=[('FactPortfolio','Charged Off loans')])
    page.chart('purpose_rate','clusteredBarChart','Historical charge-off rate by purpose','DimPurpose','PurposeLabel','FactPortfolio','Historical charge-off rate',644,294,610,530,tooltips=[('FactPortfolio','Total historical loans'),('FactPortfolio','Charged Off loans')])
    page.text('small_n','Read rate and sample size together. Small purpose groups are unstable; observed differences do not show causation or lending eligibility.',24,832,1220,28,10);pages.append(page.save())
    page=Page('Profiles','Income and DTI distributions');page.chrome()
    page.chart('income','clusteredColumnChart','Self-reported annual income · USD (provisional)','DimIncome','Band','FactIncome','Income distribution loans',24,294,600,340,tooltips=[('FactIncome','Income Charged Off loans'),('FactIncome','Income charge-off rate')])
    page.chart('dti','clusteredColumnChart','Historical DTI · percentage points','DimDTI','Band','FactDTI','DTI distribution loans',644,294,610,340,tooltips=[('FactDTI','DTI Charged Off loans'),('FactDTI','DTI charge-off rate')])
    page.text('definitions','Fixed display bands preserve all development loans. They do not change the LR+F6 model or define approval/rejection cut-offs.\nDTI uses the historical debt-payment-to-income convention, excluding mortgage and the requested loan; source/capture equivalence remains qualified.\nZero DTI is observed zero. No numeric values are imputed or clipped. The displayed monetary currency remains provisional historical USD.\nEach distribution fact counts the same selected population independently. Never sum counts across the portfolio and distribution tables.',34,664,1196,175,14);pages.append(page.save())
    page=Page('Method','Population, measures and limitations')
    page.text('heading','Population, measures and limitations',24,14,1230,50,24,True)
    page.text('method','Historical DEVELOPMENT analytics · M31882 · Extract m31882-portfolio-development-v1\n\nPopulation: 48,202 selected resolved Individual 36-month loans from 2013–2014; not the full eligible cohort, all applicants or current bank customers.\n2013: 18,406 loans = 16,137 Fully Paid + 2,269 Charged Off. 2014: 29,796 = 25,706 + 4,090.\nTotal: 41,843 Fully Paid and 6,359 Charged Off. These are actual recorded outcomes, not model predictions or calibrated risk.\n\nRate = Charged Off / all resolved loans in the same filtered year/month, purpose and ownership context. Empty context: count 0, rate blank.\nEach page has its own slicers. Financial bands describe distributions; selecting a bar does not alter the portfolio population.\nFour aggregate fact tables share calendar, purpose and ownership dimensions. Their totals overlap by design: never add across facts.\n\nOnly five approved historical financial/borrower fields plus outcome/month metadata enter preparation. No original loan/member identifiers, exact financial values or individual rows enter Power BI.\nNo 2015 records, model scores, applicant SHAP, PostgreSQL fictional assessments, cloud uploads or external publication are included.\nSource acquisition/version/licence and historical capture timing remain unresolved. Small aggregate cells are minimised, not guaranteed anonymous.\n\nThis is descriptive sampled historical evidence. It is not causal, fairness, current-bank representativeness, production readiness or independent model validation.\nThe fitted LR+F6/F4 application, thresholds, calibration status and SHAP functions are unchanged.\nLocal academic prototype only; user acceptance and focused academic review remain separate from technical verification.',34,100,1200,745,17)
    pages.append(page.save());write(DEF/'pages/pages.json',{'$schema':S+'pagesMetadata/1.0.0/schema.json','pageOrder':[p['name'] for p in pages],'activePageName':'Overview'})
    return pages

def validate():
    sys.path.insert(0,str(ROOT.parent/'credit_risk_intelligence/.runtime/api'));import jsonschema
    registry=json.loads((ROOT/'definitions/schemas/registry.json').read_text());store={url:json.loads((ROOT/'definitions/schemas'/name).read_text()) for url,name in registry.items()}
    checked=0
    for path in [P/'HistoricalPortfolio.pbip',*DEF.rglob('*.json')]:
        value=json.loads(path.read_text(encoding='utf8'));url=value.get('$schema')
        if url not in store:continue
        resolver=jsonschema.RefResolver(base_uri=url,referrer=store[url],store=store)
        errors=list(jsonschema.Draft7Validator(store[url],resolver=resolver).iter_errors(value))
        if errors:raise ValueError(str(path.relative_to(ROOT))+': '+errors[0].message+' at '+str(list(errors[0].path)))
        checked+=1
    write(ROOT/'evidence/native_project_validation.json',{'passed':True,'official_schemas_checked':checked,'native_execution_claimed':False})
    print('Native project generated; schema-validated files:',checked)
if __name__=='__main__':model();report();validate()
