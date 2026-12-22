// Loan results over 5 seeds; writes per-period rows for intervals
const fs=require('fs'),B=require('../site/engine.js'),S=require('../site/loans-spec.js');
const ds=B.buildDataset(B.parseCSV(fs.readFileSync(__dirname+'/../site/loans.csv','utf8')),S),out=['seed,margin,level,t,n,rule,given,broken,length'];const dec=[];
for(let seed=1;seed<=5;seed++){let w;for(const margin of [0,.1,.2])for(const level of [.05,.1,.2]){w=B.replay(ds,{seed,margin,level,prev:w});if(level===.1)dec.push({seed,margin,...B.summary(w)});for(const r of w.audit)if(r.known)for(const k of ['usual','issued','shared'])out.push([seed,margin,level,r.t,r.n,k,r[k].given,r[k].broken,r[k].length].join())}}
fs.writeFileSync(__dirname+'/loan_periods.csv',out.join('\n'));fs.writeFileSync(__dirname+'/loan_decay.json',JSON.stringify(dec));
