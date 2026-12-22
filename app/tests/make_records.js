// Track-record numbers for all nine settings, so the fridge answers at once. The live run is checked against these in the tests.
const fs=require('fs'),B=require('../site/engine.js'),S=require('../site/loans-spec.js'),R=__dirname+'/../site/';
const ds=B.buildDataset(B.parseCSV(fs.readFileSync(R+'loans.csv','utf8')),S),o={};let w=B.unpack(JSON.parse(fs.readFileSync(R+'start.json','utf8')),ds);
for(const margin of [.1,0,.2])for(const level of [.05,.1,.2]){w=B.replay(ds,{margin,level,prev:w});o[margin+'|'+level]={summary:B.summary(w),audit:w.audit}}
fs.writeFileSync(R+'records.json',JSON.stringify(o));console.log(fs.statSync(R+'records.json').size);
