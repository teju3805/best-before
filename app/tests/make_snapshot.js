const fs=require('fs'),B=require('../site/engine.js'),S=require('../site/loans-spec.js');
const ds=B.buildDataset(B.parseCSV(fs.readFileSync(__dirname+'/../site/loans.csv','utf8')),S),w=B.replay(ds,{margin:.1,level:.1});
fs.writeFileSync(__dirname+'/../site/start.json',JSON.stringify(B.pack(w)));console.log('start.json',fs.statSync(__dirname+'/../site/start.json').size);
