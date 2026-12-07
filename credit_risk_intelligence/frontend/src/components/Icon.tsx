const paths: Record<string,React.ReactNode> = {
  overview:<><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="11" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="18" width="7" height="3" rx="1"/></>,
  assessment:<><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M8 13h8M8 17h5"/></>,
  cases:<><rect x="3" y="6" width="18" height="15" rx="2"/><path d="M8 6V3h8v3M3 12h18M9 12v3h6v-3"/></>,
  explain:<path d="m12 2 2.7 7.3L22 12l-7.3 2.7L12 22l-2.7-7.3L2 12l7.3-2.7z"/>,
  portfolio:<path d="M4 3v18h17M8 16v-5M13 16V7M18 16v-8"/>,
  history:<path d="M3 11a9 9 0 1 1 2 7M3 4v7h7M12 7v5l3 2"/>,
  about:<><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></>,
  brand:<path d="M4 16V8l8-5 8 5v8l-8 5zM8 14l3-3 3 2 3-5"/>,
  lock:<><rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3"/></>,
  menu:<path d="M4 6h16M4 12h16M4 18h16"/>,close:<path d="m6 6 12 12M6 18 18 6"/>,
  arrow:<path d="M4 12h16m-6-6 6 6-6 6"/>, check:<path d="m5 12 4 4 10-10"/>,
};
export function Icon({name}:{name:string}) {return <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{paths[name]??paths.about}</svg>;}
