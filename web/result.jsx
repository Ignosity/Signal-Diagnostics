import React from 'react';

/** Turn an internal field name into a readable label by replacing underscores and capitalizing the first letter. */
const title = key => key.replace(/_/g, ' ').replace(/^./, letter => letter.toUpperCase());

/** Render nested diagnostic values as structured detail fields, summaries, or nested results. */
export function ResultView({value}) {
  if (typeof value === 'string') {
    if (/^\s*[[{]/.test(value)) {
      try { return <ResultView value={JSON.parse(value)}/>; } catch { /* Native command output. */ }
    }
    return <span className="resultText">{value || '—'}</span>;
  }
  if (value == null) return <span>Unavailable</span>;
  if (Array.isArray(value)) {
    if (!value.length) return <span>No entries</span>;
    if (value.every(item => typeof item !== 'object')) return <span>{value.join(' · ')}</span>;
    return <ol className="resultList">{value.map((item,index)=><li key={index}><ResultView value={item}/></li>)}</ol>;
  }
  if (typeof value === 'object') return <dl className="resultFields">{Object.entries(value).map(([key,item])=>
    <React.Fragment key={key}><dt>{title(key)}</dt><dd><ResultView value={item}/></dd></React.Fragment>)}</dl>;
  return <span>{typeof value === 'boolean' ? (value ? 'Yes' : 'No') : value}</span>;
}
