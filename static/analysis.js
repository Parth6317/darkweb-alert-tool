// Local nearest-neighbor classification. Only matching keywords qualify.
const IncidentAnalysis = (() => {
  const normalize = s => s.trim().toLowerCase();
  const active = item => ['Open','Investigating'].includes(item.status);
  const rated = new Set(['Critical','High','Medium','Low']);

  function analyze(target, records) {
    const matches = records.filter(row => row.id !== target.id &&
      normalize(row.keyword) === normalize(target.keyword));
    const same = row => row.site === target.site;
    const prior = matches.filter(row => row.status !== 'False positive' && rated.has(row.severity));
    // Same page first, then newest record. Keep at most five labeled examples.
    const examples = prior.sort((a,b) => Number(same(b))-Number(same(a)) ||
      b.time.localeCompare(a.time)).slice(0,5);
    const votes = new Map();
    for (const item of examples) votes.set(item.severity,(votes.get(item.severity)||0)+1);
    const [winner,count] = [...votes].sort((a,b)=>b[1]-a[1])[0] || ['',0];
    const dismissed = matches.filter(row=>row.status==='False positive').length;
    const samePage = matches.filter(same).length;
    const sources = new Set([...matches.map(row=>row.site),target.site]).size;
    let suggestion = null;
    let reason;
    if (!active(target)) {
      reason = 'Suggestions are available for open and investigating alerts.';
    } else if (examples.length < 3) {
      reason = 'Needs at least 3 other rated alerts for this keyword. Found '+examples.length+'.';
    } else if (count * 3 < examples.length * 2) {
      reason = 'No rating has two-thirds agreement among the closest reviews.';
    } else {
      suggestion = winner;
      reason = count+' of '+examples.length+' similar reviews were rated '+winner+'.';
    }
    let summary = matches.length ?
      'This keyword appears in '+(matches.length+1)+' alerts across '+sources+
      (sources===1?' source.':' sources.')+' Other alerts on this page: '+samePage+'.' :
      'This is the only recorded alert for this keyword.';
    if (dismissed) summary += ' Reviewers marked '+dismissed+' as false positives.';
    return {suggestion,reason,summary,examples};
  }

  function brief(records) {
    const unresolved = records.filter(active);
    const urgent = unresolved.filter(r=>['Critical','High'].includes(r.severity)).length;
    const unrated = unresolved.filter(r=>r.severity==='Unrated').length;
    return {total:records.length,active:unresolved.length,urgent,unrated};
  }
  return {analyze,brief};
})();
if (typeof module !== 'undefined') module.exports = IncidentAnalysis;
