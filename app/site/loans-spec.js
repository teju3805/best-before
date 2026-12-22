(function(root){const s={outcome:'repaid',good:'yes',stamp:'issued',block:300,features:[
{key:'loan_amount',label:'Loan amount',unit:'$',dir:'down',log:true,int:true,step:25,minRatio:.5,floor:500},
{key:'term_months',label:'Loan length',unit:'months',dir:'down',int:true,switchTo:36},
{key:'annual_income',label:'Yearly income',unit:'$',dir:'up',log:true,int:true,step:100,maxRatio:1.2},
{key:'debt_to_income',label:'Debt payments as share of income',unit:'%',dir:'down',step:.5,minRatio:.5},
{key:'card_use',label:'Card limit in use',unit:'%',dir:'down',step:1,floor:0},
{key:'recent_enquiries',label:'Credit enquiries, last 6 months',dir:'down',int:true,floor:0},
{key:'late_payments',label:'Late payments, last 2 years',dir:'fixed',int:true},
{key:'public_records',label:'Bankruptcies and other public records',dir:'fixed',int:true},
{key:'open_accounts',label:'Open credit accounts',dir:'fixed',int:true},
{key:'years_employed',label:'Years in current job (10 = 10 or more)',dir:'fixed',int:true}]};
if(typeof module!=='undefined'&&module.exports)module.exports=s;else root.LOANS=s;})(typeof self!=='undefined'?self:this);
