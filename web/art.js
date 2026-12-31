/* The drawings both pages share. */
document.body.insertAdjacentHTML("afterbegin", `<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <defs>
    <radialGradient id="tea" cx=".4" cy=".36" r=".72"><stop offset="0" stop-color="#e6a055"/><stop offset=".6" stop-color="#c4742c"/><stop offset="1" stop-color="#8c4415"/></radialGradient>
    <radialGradient id="glow"><stop offset="0" stop-color="#ffb45c" stop-opacity=".75"/><stop offset="1" stop-color="#ffb45c" stop-opacity="0"/></radialGradient>
    <linearGradient id="rim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset=".5" stop-color="#d7f1f1" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity=".8"/></linearGradient>
    <linearGradient id="lens" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset=".45" stop-color="#bfe9ea" stop-opacity=".16"/><stop offset="1" stop-color="#fff" stop-opacity=".34"/></linearGradient>
    <linearGradient id="steel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f4f7f7"/><stop offset=".5" stop-color="#a9b6b8"/><stop offset="1" stop-color="#6f7e81"/></linearGradient>
  </defs>
  <symbol id="chai" viewBox="0 0 260 260">
    <ellipse cx="156" cy="162" rx="96" ry="92" fill="#04343b" opacity=".42"/>
    <ellipse cx="184" cy="190" rx="62" ry="54" fill="url(#glow)"/>
    <circle cx="116" cy="116" r="96" fill="#dff5f4" opacity=".34"/>
    <circle cx="116" cy="116" r="93" fill="none" stroke="url(#rim)" stroke-width="7"/>
    <circle cx="116" cy="116" r="84" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="10" stroke-dasharray="7 9.5"/>
    <circle cx="116" cy="116" r="76" fill="url(#tea)"/>
    <circle cx="116" cy="116" r="73" fill="none" stroke="#f2c48d" stroke-opacity=".75" stroke-width="4"/>
    <path d="M62 142a62 62 0 0 0 62 36c-26 14-60-4-62-36z" fill="#f6d3a4" opacity=".55"/>
    <g fill="#fbe3c1" opacity=".85"><circle cx="78" cy="150" r="5"/><circle cx="90" cy="162" r="3.4"/><circle cx="103" cy="168" r="4.4"/><circle cx="71" cy="138" r="3"/><circle cx="160" cy="84" r="3"/><circle cx="168" cy="94" r="2.2"/></g>
    <path d="M58 92a66 66 0 0 1 48-41c-18 12-33 24-40 45z" fill="#fff" opacity=".72"/>
    <path d="M30 98a88 88 0 0 1 52-64" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" opacity=".95"/>
  </symbol>
  <symbol id="pencil" viewBox="0 0 460 60">
    <path d="M24 34h340l62 10-54 12H34z" fill="#04343b" opacity=".34"/>
    <path d="M8 10h22v28H8a7 7 0 0 1-7-7V17a7 7 0 0 1 7-7z" fill="#f0808a"/><path d="M1 29h29v9H8a7 7 0 0 1-7-9z" fill="#cc5963"/>
    <path d="M30 9h34v30H30z" fill="url(#steel)"/><path d="M37 9v30M44 9v30M51 9v30" stroke="#6f7e81" stroke-width="1.6"/>
    <path d="M64 9h286v10H64z" fill="#ffdd6b"/><path d="M64 19h286v10H64z" fill="#fdc12f"/><path d="M64 29h286v10H64z" fill="#d6920f"/>
    <path d="M350 9l58 13v4l-58 13q-9-5 0-10-9-5 0-10-9-5 0-10z" fill="#efc896"/><path d="M350 29l58-5v2l-58 13q-9-5 0-10z" fill="#cf9d62"/>
    <path d="M392 18.4l28 5.600-28 5.600z" fill="#27343a"/>
  </symbol>
  <symbol id="specs" viewBox="0 0 420 210">
    <g transform="translate(12 16)" fill="none" stroke="#04343b" stroke-opacity=".32" stroke-width="11"><rect x="14" y="60" width="168" height="122" rx="54"/><rect x="226" y="60" width="168" height="122" rx="54"/><path d="M182 104q22-20 44 0"/></g>
    <g fill="url(#lens)" stroke="#7c1f24" stroke-width="10"><rect x="14" y="60" width="168" height="122" rx="54"/><rect x="226" y="60" width="168" height="122" rx="54"/></g>
    <path d="M182 104q22-20 44 0M18 92Q8 40 60 14M390 92q10-52-42-78" fill="none" stroke="#7c1f24" stroke-width="10" stroke-linecap="round"/>
    <path d="M22 100q6-34 48-36M234 100q6-34 48-36" fill="none" stroke="#e08a85" stroke-width="3" stroke-linecap="round"/>
    <path d="M52 138l56-56h20l-68 68zM268 138l56-56h20l-68 68z" fill="#fff" opacity=".42"/>
  </symbol>
  <symbol id="biscuit" viewBox="0 0 210 140">
    <rect x="16" y="18" width="184" height="112" rx="12" fill="#04343b" opacity=".34"/>
    <rect x="6" y="6" width="184" height="112" rx="12" fill="#e9b26a"/>
    <path d="M6 100h184v6a12 12 0 0 1-12 12H18a12 12 0 0 1-12-12z" fill="#c4863c"/>
    <rect x="16" y="15" width="164" height="86" rx="7" fill="none" stroke="#c58a42" stroke-width="3" stroke-dasharray="9 5"/>
    <g fill="#b97a34"><circle cx="40" cy="38" r="4"/><circle cx="98" cy="38" r="4"/><circle cx="156" cy="38" r="4"/><circle cx="69" cy="58" r="4"/><circle cx="127" cy="58" r="4"/><circle cx="40" cy="79" r="4"/><circle cx="98" cy="79" r="4"/><circle cx="156" cy="79" r="4"/></g>
    <path d="M18 9h160" stroke="#fbdba6" stroke-width="4" stroke-linecap="round"/>
  </symbol>
  <symbol id="pic-sports" viewBox="0 0 160 90" preserveAspectRatio="xMidYMid slice"><path fill="#f6a14e" d="M0 0h160v90H0z"/><path fill="#e06a00" d="M0 62h160v28H0z"/><path fill="#fff3e2" d="M96 18h6v52h-6zM110 18h6v52h-6zM124 18h6v52h-6z"/><path fill="#7c2f00" d="M95 14h16v4H95zM112 12h17v4h-17z" /><circle cx="50" cy="42" r="17" fill="#a3211c"/><path d="M40 28q14 14 8 31" fill="none" stroke="#ffe5d0" stroke-width="2.5" stroke-dasharray="3 3"/><path d="M4 30h22M0 42h26M6 54h20" stroke="#fff3e2" stroke-width="3" opacity=".7"/></symbol>
  <symbol id="pic-entertainment" viewBox="0 0 160 90" preserveAspectRatio="xMidYMid slice"><path fill="#f3b9e2" d="M0 0h160v90H0z"/><path fill="#fff6c9" d="M80 4l62 86H18z"/><path fill="#b01e8c" d="M0 0h46q-4 50-30 90H0zM160 0h-46q4 50 30 90h16z"/><path fill="#7c0f62" d="M0 0h14q0 50-6 90H0zM160 0h-14q0 50 6 90h8zM28 0h8q-3 46-20 82zM132 0h-8q3 46 20 82z"/><circle cx="80" cy="40" r="9" fill="#3a1030"/><path fill="#3a1030" d="M66 90q0-38 14-38t14 38z"/></symbol>
  <symbol id="pic-current_affairs" viewBox="0 0 160 90" preserveAspectRatio="xMidYMid slice"><path fill="#a9cdf7" d="M0 0h160v90H0z"/><path fill="#1668d9" d="M0 76h160v14H0z"/><path fill="#f4f8fd" d="M52 38q28-32 56 0zM22 42h116v8H22z"/><path fill="#f4f8fd" d="M28 52h7v24h-7zM43 52h7v24h-7zM58 52h7v24h-7zM76 52h8v24h-8zM95 52h7v24h-7zM110 52h7v24h-7zM125 52h7v24h-7z"/><path fill="#dbe8f8" d="M80 18q28 2 28 20H80z"/><path d="M80 22V6" stroke="#0d3f86" stroke-width="2.5"/><path fill="#e06a00" d="M80 6h15v8H80z"/></symbol>
</svg>`);
