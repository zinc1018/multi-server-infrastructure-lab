const $ = selector => document.querySelector(selector);
const money = cents => (cents/100).toLocaleString('en-CA', {style:'currency', currency:'CAD'});
const labels = {
  TOTAL_MISMATCH: 'Quantity × unit price plus tax differs from the invoice total.',
  RECEIPT_QTY: 'Received quantity differs from the invoice. Check the goods receipt.',
  ORDER_QTY: 'Quantity differs from the purchase order.',
  PRICE_MISMATCH: 'Unit price differs from the purchase order. Check the agreed rate.',
  UNKNOWN_PO: 'Purchase order missing. Verify the reference.',
  SUPPLIER_MISMATCH: 'The order belongs to a different supplier.',
  PO_ALREADY_MATCHED: 'Another invoice has matched this order.'
};
let rows = [], filter = 'All', selected;
function add(parent, tag, text='', cls='') {
  const node=document.createElement(tag);
  node.textContent=text;
  node.className=cls;
  parent.append(node);
  return node;
}
function badge(parent, row) {
  add(parent,'em',row.status,row.status.toLowerCase());
}
function detail(r) {
  const panel=$('aside');
  panel.replaceChildren();
  if (!r) return add(panel,'p','No invoices in this view.');
  const po=r.purchase_order;
  badge(panel,r);
  add(panel,'h2',r.number);
  add(panel,'p',r.supplier+' · '+r.po);
  for (const reason of r.reasons) add(panel,'p',labels[reason] || reason,'note');
  if (r.conflicts) add(panel,'p',r.conflicts+' conflicting submission(s). Original decision preserved. Investigate before use.','note');
  const list=add(panel,'dl');
  for (const [label,value] of [
    ['Ordered / received',po ? po.ordered+' / '+po.received : 'Unavailable'],
    ['Invoiced quantity',r.qty],['PO unit price',po ? money(po.unit) : 'Unavailable'],
    ['Invoice unit price',money(r.unit)],['Tax supplied',money(r.tax)],
    ['Declared gross',money(r.gross)],['Gross discrepancy',money(r.gross-r.qty*r.unit-r.tax)],
    ['Import attempts',r.attempts]
  ]) {
    const pair=add(list,'div');
    add(pair,'dt',label); add(pair,'dd',value);
  }
  add(panel,'small','Recorded '+new Date(r.recorded_at).toLocaleString('en-CA'));
}
function render() {
  const metrics=$('#metrics');
  metrics.replaceChildren();
  for (const [label,group] of [['Total invoiced',rows],['Needs review',rows.filter(r=>r.status==='Review')],['Matched',rows.filter(r=>r.status==='Matched')]]) {
    const card=add(metrics,'div');
    add(card,'span',label);
    add(card,'strong',money(group.reduce((sum,r)=>sum+r.gross,0)));
    add(card,'small',group.length+' invoice'+(group.length===1?'':'s'));
  }
  const query=$('input').value.trim().toUpperCase();
  const view=rows.filter(r=>(filter==='All'||r.status===filter) &&
    [r.number,r.supplier,r.po].some(value=>value.includes(query)));
  const body=$('tbody');
  body.replaceChildren();
  if (!view.includes(selected)) selected=view[0];
  for (const r of view) {
    const tr=add(body,'tr');
    const btn=add(add(tr,'td'),'button',r.number);
    tr.onclick=()=>{selected=r;render();$('tr.selected button').focus();};
    if (r===selected) {tr.className='selected';btn.setAttribute('aria-current','true');}
    add(tr,'td',r.supplier); add(tr,'td',money(r.gross)); badge(add(tr,'td'),r);
  }
  $('#count').textContent=view.length+' of '+rows.length+' invoices · Totals include all invoices';
  detail(selected);
}
async function refresh() {
  const controls=document.querySelectorAll('nav button, input');
  controls.forEach(control=>control.disabled=true);
  $('#refresh').disabled=true;
  try {
    const result=await fetch('/api/invoices',{cache:'no-store',signal:AbortSignal.timeout(8000)});
    if (!result.ok) throw Error();
    const next=await result.json();
    selected=next.find(r=>r.number===selected?.number && r.supplier===selected?.supplier);
    rows=next;
    render();
    controls.forEach(control=>control.disabled=false);
    $('#state').textContent='Updated '+new Date().toLocaleTimeString('en-CA');
  } catch {
    rows=[];render();
    $('#count').textContent='Waiting for data';
    $('#state').textContent='Data unavailable · Retry refresh';
    $('#metrics').replaceChildren();$('aside').textContent='No current results available.';
  } finally {$('#refresh').disabled=false;}
}
for (const button of document.querySelectorAll('nav button')) button.onclick=()=>{
  filter=button.textContent;
  document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
  render();
};
$('input').oninput=render;
$('#refresh').onclick=refresh;
refresh();
