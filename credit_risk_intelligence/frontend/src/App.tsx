import { useEffect, useRef, useState } from 'react';
import AssessmentWorkspace from './AssessmentWorkspace';
import { GlobalPage } from './components/GlobalPage';
import { HistoryPage } from './components/HistoryPage';
import { Overview, About } from './components/PlatformPages';
import { PortfolioPage } from './components/PortfolioPage';
import { Icon } from './components/Icon';

const pages = [ ['overview','Overview','overview'], ['assess','Credit Assessment','assessment'], ['cases','Historical Cases','cases'], ['global','AI Explainability','explain'], ['portfolio','Portfolio Analytics','portfolio'], ['history','Saved Assessments','history'], ['about','About & Limitations','about'] ] as const;
type Route = typeof pages[number][0];
const route = (): Route => { const hash=location.hash.slice(1).split('/')[0]; return hash==='main'?'assess':pages.some(p=>p[0]===hash)?hash as Route:'overview'; };
export default function App() {
  const [page,setPage]=useState<Route>(route),[drawer,setDrawer]=useState(false);
  const main=useRef<HTMLElement>(null),menu=useRef<HTMLButtonElement>(null),side=useRef<HTMLElement>(null),wasDrawer=useRef(false),firstRoute=useRef(true);
  useEffect(()=>{const update=()=>{wasDrawer.current=false;setPage(route());setDrawer(false);};addEventListener('hashchange',update);return()=>removeEventListener('hashchange',update);},[]);
  useEffect(()=>{if(firstRoute.current){firstRoute.current=false;return;}main.current?.focus({preventScroll:true});window.scrollTo(0,0);},[page]);
  useEffect(()=>{
    if(!drawer){if(wasDrawer.current)menu.current?.focus();wasDrawer.current=false;return;}
    wasDrawer.current=true;const frame=requestAnimationFrame(()=>side.current?.querySelector<HTMLButtonElement>('button')?.focus());
    const old=document.body.style.overflow;document.body.style.overflow='hidden';
    function keys(e:KeyboardEvent){if(e.key==='Escape'){setDrawer(false);return;}if(e.key==='Tab'){
      const all=side.current?.querySelectorAll<HTMLElement>('a,button');if(!all?.length)return;
      const first=all[0],last=all[all.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}
    }}
    addEventListener('keydown',keys);const wide=matchMedia('(min-width: 1051px)');const close=()=>{if(wide.matches)setDrawer(false);};wide.addEventListener('change',close);
    return()=>{cancelAnimationFrame(frame);document.body.style.overflow=old;removeEventListener('keydown',keys);wide.removeEventListener('change',close);};
  },[drawer]);
  const current=pages.find(p=>p[0]===page)!;
  return <div className="platform-shell">
    <a className="skip-link" href="#workspace" onClick={e=>{e.preventDefault();main.current?.focus();}}>Skip to main content</a>
    {drawer&&<button className="drawer-scrim" aria-label="Close navigation overlay" tabIndex={-1} onClick={()=>setDrawer(false)}/>}
    <aside id="platform-navigation" onTransitionEnd={e=>{if(drawer&&e.target===e.currentTarget&&!e.currentTarget.contains(document.activeElement))e.currentTarget.querySelector<HTMLButtonElement>('button')?.focus({preventScroll:true});}} ref={side} className={`platform-sidebar ${drawer?'drawer-open':''}`} role={drawer?'dialog':undefined} aria-modal={drawer?true:undefined} aria-label={drawer?'Workspace navigation':undefined}>
      <button className="drawer-close icon-button" aria-label="Close navigation" onClick={()=>setDrawer(false)}><Icon name="close"/></button>
      <a className="platform-brand" href="#overview"><span className="brand-symbol"><Icon name="brand"/></span><span>Credit Risk <span className="brand-teal">Intelligence</span><small>Explainable AI for Banking Decision Support</small></span></a>
      <p className="nav-label">Research workspace</p>
      <nav aria-label="Main navigation">{pages.map(([id,label,icon])=><a key={id} onClick={()=>{if(id===page)setDrawer(false);}} href={`#${id}`} aria-current={page===id?'page':undefined} className={page===id?'nav-active':''}><Icon name={icon}/><span>{label}</span></a>)}</nav>
      <div className="sidebar-research"><span className="research-spark"><Icon name="explain"/></span><strong>Clarity behind every estimate.</strong><p>Historical evidence. Transparent explanations. Human judgement.</p><a href="#about">Understand the boundaries <span aria-hidden="true">↗</span></a></div>
      <div className="sidebar-footer"><span className="local-dot"/><div>Local academic prototype<small>M31882 · University research</small></div></div>
    </aside>
    <div className="platform-workspace" inert={drawer?true:undefined}>
      <header className="platform-topbar"><button ref={menu} className="menu-button icon-button" aria-label="Open navigation" aria-expanded={drawer} aria-controls="platform-navigation" onClick={()=>setDrawer(true)}><Icon name="menu"/></button><div className="breadcrumb">Workspace <span>/</span> <strong>{current[1]}</strong></div><span className="environment-pill"><span/> Academic prototype</span><span className="topbar-separator"/><span className="local-badge"><Icon name="lock"/> Localhost only</span></header>
      <main ref={main} id="workspace" tabIndex={-1} className="platform-main">
        {page==='overview'?<Overview/>:page==='assess'||page==='cases'?<AssessmentWorkspace key={page} initialMode={page==='cases'?'historical':'manual'} managed/>:page==='global'?<GlobalPage/>:page==='history'?<HistoryPage/>:page==='portfolio'?<PortfolioPage/>:<About/>}
      </main>
      <footer className="platform-footer"><span>Credit Risk Intelligence <span>·</span> M31882 Engineering Project</span><span>Research evidence. Human decision authority.</span></footer>
    </div>
  </div>;
}
