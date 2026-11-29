const byId = id => document.getElementById(id);
const text = value => String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let records, fields, baseline, response, selected;
let ticket = 0;

async function json(path, options) {
  const result = await fetch(path, options);
  const payload = await result.json();
  if (!result.ok) throw new Error(Object.values(payload.fields || {}).join('、') || '请求失败，请检查输入。');
  return payload;
}

function newInputs(criteria) {
  byId('inputs').innerHTML = fields.map(field => {
    const value = criteria[field.name];
    const label = `<span>${text(field.label)}</span>`;
    if (field.type === 'bool') return `<label class="check">${label}<input name="${field.name}" type="checkbox" ${value ? 'checked' : ''}></label>`;
    const kind = field.type === 'int' ? 'number' : 'text';
    const filled = field.type === 'tags' ? value.join('，') : value;
    return `<label>${label}<input name="${field.name}" type="${kind}" value="${text(filled)}" ${kind==='number' ? 'min="0" step="1"' : ''} ${field.type!=='tags' ? 'required' : ''}></label>`;
  }).join('');
}

function inputRequest() {
  const criteria = Object.fromEntries(fields.map(field => {
    const element = byId('inputs').querySelector(`[name="${field.name}"]`);
    let value = element.value;
    if (field.type === 'tags') value = value.split(/[，,]/g).map(item=>item.trim()).filter(Boolean);
    if (field.type === 'int') value = Number(value);
    if (field.type === 'bool') value = element.checked;
    return [field.name,value];
  }));
  return {...baseline, text:byId('query').value,criteria};
}

function renderEvidence() {
  const item = [...response.results,...response.rejections].find(row=>row.id===selected);
  byId('evidence').innerHTML = item ? evidenceFor(item) : '<p class="empty">选择一条记录，查看它的业务证据。</p>';
  document.querySelectorAll('[data-id]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.id===selected)));
}

function resultList(rows, rejected) {
  return rows.map(row=>`<button class="entry" data-id="${text(row.id)}" aria-pressed="false"><span><strong>${text(row.title)}</strong><small>${text(row.id)} · ${text(row.group)}</small></span><b>${rejected ? text(row.reasons[0]) : String(row.rank).padStart(2,'0')}</b></button>`).join('');
}

function render(data) {
  response = data;
  const counts = data.audit.counts;
  byId('metrics').innerHTML = [['在册',counts.available],['召回',counts.recalled],['通过',counts.admitted],['需隔离',counts.isolated]].map(([label,value])=>`<div><span>${label}</span><strong>${value}</strong></div>`).join('');
  byId('results').innerHTML = resultList(data.results,false) || '<p class="empty">没有通过当前条件的候选。</p>';
  byId('rejections').innerHTML = resultList(data.rejections,true) || '<p class="empty">本次没有驳回记录。</p>';
  byId('timeline').innerHTML = visualization(data.results,baseline.criteria);
  selected = data.results[0]?.id || data.rejections[0]?.id;
  renderEvidence();
  byId('status').textContent = `复核完成 · ${data.audit.status}`;
  byId('stamp').textContent = Object.entries(data.audit).find(([key])=>key.endsWith('_id'))?.[1] || '';
  byId('download').disabled = false;
}

async function run() {
  const sequence = ++ticket;
  byId('run').disabled = true;
  byId('download').disabled = true;
  byId('status').textContent = '正在检索台账…';
  try {
    const payload = inputRequest();
    const data = await json('/api/v1/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    if (ticket === sequence) render(data);
  } catch (error) {
    if (ticket === sequence) byId('status').textContent = error.message;
  } finally {
    if (ticket === sequence) byId('run').disabled = false;
  }
}

async function swap() {
  const current = records.find(item=>item.key===byId('case').value);
  baseline=current.request;
  byId('query').value=baseline.text;
  newInputs(baseline.criteria);
  await run();
}

function exportReceipt() {
  const url=URL.createObjectURL(new Blob([JSON.stringify(response,null,2)],{type:'application/json'}));
  const link = document.createElement('a');
  link.href = url; link.download = `复核单-${byId('stamp').textContent}.json`;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}

function evidenceCard(row, lines) {
  const numbers=lines.map(([name,value])=>`<div><dt>${text(name)}</dt><dd>${text(Array.isArray(value) ? value.join(' · ') || '无' : value)}</dd></div>`).join('');
  const reasons=row.reasons?.map(reason=>`<li>${text(reason)}</li>`).join('');
  return `<h3>${text(row.title)}</h3><dl>${numbers}</dl>${reasons?`<ul class="causes">${reasons}</ul>`:''}`;
}

async function start() {
  try {
    const [catalog,schema] = await Promise.all([json('/api/v1/cases'),json('/api/v1/schema')]);
    records=catalog; fields=schema.fields;
    byId('case').innerHTML=records.map(row=>`<option value="${text(row.key)}">${text(row.label)}</option>`).join('');
    byId('case').addEventListener('change',swap);
    byId('form').addEventListener('submit',event=>{event.preventDefault(); run();});
    byId('download').addEventListener('click',exportReceipt);
    document.addEventListener('click',event=>{
      const button=event.target.closest('[data-id]');
      if(button && response) {selected=button.dataset.id;renderEvidence();}
    });
    await swap();
  } catch (error) {
    byId('status').textContent=error.message;
  }
}
start();
