"""Raw LendingClub file -> site/loans.csv. Keeps only the columns the app uses; drops ids and loans still running."""
import pandas as pd, sys
d=pd.read_csv(sys.argv[1],low_memory=False); n0=len(d)
d=d[d.loan_status!='Current']; n1=len(d)
d['m']=pd.to_datetime(d.issue_d,format='%b-%y'); d=d.sort_values(['m','id'],kind='stable')
o=pd.DataFrame(dict(issued=d.m.dt.strftime('%b %Y'),loan_amount=d.loan_amnt,term_months=d.term.str.extract(r'(\d+)')[0].astype(int),
 annual_income=d.annual_inc.round().astype(int),debt_to_income=d.dti,card_use=d.revol_util.str.rstrip('%').astype(float),recent_enquiries=d.inq_last_6mths,
 late_payments=d.delinq_2yrs,public_records=d.pub_rec,open_accounts=d.open_acc,years_employed=d.emp_length.str.extract(r'(\d+)')[0].astype(float).where(~d.emp_length.fillna('').str.startswith('<'),0).fillna(0).astype(int),
 repaid=(d.loan_status=='Fully Paid').map({True:'yes',False:'no'})))
o=o.dropna(); o.to_csv(sys.argv[2],index=False); print(n0,n1,len(o),o.repaid.value_counts().to_dict()); print(o.describe().round(1).to_string())
