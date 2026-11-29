function visualization(rows) {
  if (!rows.length) return '<p class="empty">当前登记没有可标记的拾获站点。</p>';
  return `<div class="stopline">${rows.map(row=>`<button type="button" data-id="${text(row.id)}"><strong>${text(row.evidence.found_stop)}</strong><span>${text(row.evidence.custody_desk)}</span><small>晚 ${text(row.evidence.delay_minutes)} 分钟</small></button>`).join('')}</div>`;
}
function evidenceFor(row) {
  const e=row.evidence;
  return evidenceCard(row,[['线路',e.line],['拾获站序',e.found_stop],['落后下车站数',e.stop_gap],['保管地点',e.custody_desk],['货架',e.public_shelf],['吻合特征',e.matching_marks]]);
}
