"""Covariate-adjusted ITT sensitivity using pre-treatment features, HC1 robust SE."""
import numpy as np
import pandas as pd
from scipy import stats
def adjusted_itt(base):
    b=base.copy()
    t=b.experiment_group.eq("free_delivery").astype(float).to_numpy()
    cov=b[["pre_orders","pre_gmv","pre_active","signup_age_days"]].astype(float)
    cov=(cov-cov.mean())/cov.std(ddof=0)
    city=pd.get_dummies(b.city,drop_first=True,dtype=float)
    X=np.column_stack([np.ones(len(b)),t,cov.to_numpy(),city.to_numpy()])
    inv=np.linalg.pinv(X.T@X)
    rows=[]
    for metric in ["night_conversion","night_orders","night_variable_margin","night_allocated_margin","all_variable_margin"]:
        y=b[metric].to_numpy(dtype=float)
        beta=inv@X.T@y
        e=y-X@beta
        meat=(X*e[:,None]).T@(X*e[:,None])
        V=inv@meat@inv*len(y)/(len(y)-X.shape[1])
        se=np.sqrt(V[1,1])
        rows.append({"metric":metric,"adjusted_difference":beta[1],"ci_low":beta[1]-1.96*se,"ci_high":beta[1]+1.96*se,"p_value":2*stats.norm.sf(abs(beta[1]/se))})
    return pd.DataFrame(rows)
