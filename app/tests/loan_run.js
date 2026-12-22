const fs=require('fs'),B=require('../site/engine.js'),S=require('../site/loans-spec.js');
const ds=B.buildDataset(B.parseCSV(fs.readFileSync(__dirname+'/../site/loans.csv','utf8')),S);console.log('W',ds.W,'ready',B.READY,'dropped',ds.dropped);
for(const margin of [0,.1,.2])for(const level of [.1,.2]){const t=Date.now(),w=B.replay(ds,{margin,level}),s=B.summary(w),p=v=>v==null?'-':(100*v).toFixed(1);
console.log(margin,level,Date.now()-t+'ms','people',s.people,'periods',s.periods,'stuck',p(s.stuck),'decay',s.decay.map(p).join(' '));for(const k of ['usual','issued','shared'])console.log('   ',k,'broken',p(s[k].broken),'all',p(s[k].all),'given',p(s[k].given),'len',s[k].length.toFixed(2))}
