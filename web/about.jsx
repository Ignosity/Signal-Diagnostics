import React, {useState} from 'react';
import {bundle, productName, version} from '../src-tauri/tauri.conf.json';
import {native, request} from './session.js';
import links from './project-links.json';

/** Lazily display a bundled legal text document inside an expandable section. */
function LegalDocument({title, path}) {
 const [text,setText] = useState('');
 const [error,setError] = useState('');
 /** Fetch the local text when a section is opened for the first time, displaying a fallback on failure. */
 async function load(event) {
  if (!event.currentTarget.open || text) return;
  setError('');
  try {
   const response = await fetch(path);
   if (!response.ok) throw Error();
   setText(await response.text());
  } catch {
   setError('Could not load this document. A copy is included in the Windows ZIP.');
  }
 }
 return <details onToggle={load}>
  <summary>{title}</summary>
  {error ? <p role="alert">{error}</p> : text ? <pre>{text}</pre> : <p>Loading…</p>}
 </details>;
}

/** Show version, publisher, open-source license, links and authorized-use text. */
export function About({notice, appWindow}) {
 const mode = native ? 'Windows desktop' : appWindow ? 'App window' : 'Local browser';
 const versionDetails = productName + ' ' + version + ' · ' + bundle.publisher + ' · ' + mode;
 const [message,setMessage] = useState('');
 /** Let normal browser links navigate directly. Ask the local backend to open an allowlisted link from an app window. */
 async function openProjectLink(event, link) {
  if (!native && !appWindow) return;
  event.preventDefault();
  setMessage('');
  try {
   await request('/project-link', {link});
  } catch (error) {
   setMessage(error.message);
  }
 }
 /** Copy the product, version, publisher and runtime to the clipboard or show a manual-copy fallback. */
 async function copyVersion() {
  try {
   await navigator.clipboard.writeText(versionDetails);
   setMessage('Version information copied.');
  } catch {
   setMessage('Clipboard unavailable. Select and copy the version below.');
  }
 }

 return <div className="about-page">
  <section className="about-product" aria-labelledby="about-product-name">
   <div className="about-identity">
    <img src="/favicon.ico" width="52" height="52" alt=""/>
    <div>
     <h2 id="about-product-name">{productName}</h2>
     <p>Network diagnostics for Windows</p>
    </div>
   </div>
   <dl className="about-details">
    <div><dt>Publisher</dt><dd>{bundle.publisher}</dd></div>
    <div><dt>Version</dt><dd>{version}</dd></div>
    <div><dt>License</dt><dd>Open source · GPLv3</dd></div>
    <div><dt>Running in</dt><dd>{mode}</dd></div>
   </dl>
   <div className="about-copy">
    <button type="button" onClick={copyVersion}>Copy version information</button>
    <a href={links.developer} target="_blank" rel="noopener noreferrer" onClick={event=>openProjectLink(event,'developer')}>Ignosity on GitHub</a>
    <a href={links.source} target="_blank" rel="noopener noreferrer" onClick={event=>openProjectLink(event,'source')}>Source code on GitHub</a>
    {message&&<small role="status">{message}</small>}
   </div>
  </section>
  <section aria-labelledby="about-license">
   <h2 id="about-license">License and notices</h2>
   <p>Copyright © 2026 Ignosity. Signal Diagnostics is licensed under GNU GPL version 3. Third-party components carry their own notices.</p>
   <LegalDocument title="GNU General Public License v3.0" path="/license.txt"/>
   <LegalDocument title="Third-party notices" path="/third-party-notices.txt"/>
  </section>
  <section aria-labelledby="about-data">
   <h2 id="about-data">Diagnostics and data</h2>
   <p>Signal reads local network information and can contact selected hosts, public test endpoints, and IP location services for measurements.</p>
   <p>Settings and diagnostic history are stored on this device. Review exported reports before sharing them.</p>
   {notice&&<details><summary>Authorized use</summary><p>{notice}</p></details>}
  </section>
 </div>;
}
