"""Outcome-free mechanics descriptors frozen for the SCI-26-3516.R1 rerun.

The legacy descriptor rho_f E_f / f_c^(2/3) is dimensional and ln(d) uses
d in mm.  The revision therefore distinguishes X3_historical from a new
strictly dimensionless X3_dimensionless, rather than relabelling the former.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

X1 = ["bw_mm", "d_mm", "df_mm", "a_d", "fc_MPa", "fsy_MPa", "rho_s",
      "fvy_MPa", "rho_sv", "tf_mm", "wf_mm", "sf_mm", "ffu_MPa", "Ef_GPa",
      "rho_fv", "alpha_f_deg", "WC"]
X2_HISTORICAL = ["bw_mm", "df_mm", "a_d", "fc_MPa", "fsy_MPa", "rho_s",
                 "fvy_MPa", "rho_sv", "ffu_MPa", "Ef_GPa", "rho_fv",
                 "alpha_f_deg", "WC"]
X3_HISTORICAL = ["frp_rigidity_fc_2_3", "lambda_bond", "steel_ratio",
                 "a_d", "hf_over_d", "wf_over_sf", "beta_rad", "epsilon_fu",
                 "log_d_mm", "WC"]
X3_DIMENSIONLESS = ["frp_rigidity_fc", "lambda_bond", "steel_ratio",
                    "a_d", "hf_over_d", "wf_over_sf", "beta_rad", "epsilon_fu",
                    "d_over_bw", "WC"]


def derive_x3(data: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with both X3 representations; never read the outcome.

    rho_fv/rho_sv are percentages in the frozen workbook, hence /100.
    E_f is stored in GPa, hence *1000 for MPa.  L_e and L_max follow the
    same operational convention as the mechanics revision (Chen--Teng):
    L_e=sqrt(E_f t_f/sqrt(f_c)); L_max=0.9d/sin(beta) for U, half for S.
    For C this last value is only a geometry/bond descriptor, NOT an
    assertion that a fully wrapped specimen fails by debonding.
    """
    d = data.copy()
    rho_f = d["rho_fv"].astype(float)/100.0
    rho_v = d["rho_sv"].astype(float)/100.0
    ef = d["Ef_GPa"].astype(float)*1000.0
    fc = d["fc_MPa"].astype(float)
    beta = np.deg2rad(d["alpha_f_deg"].astype(float))
    le = np.sqrt(ef*d["tf_mm"].astype(float)/np.sqrt(fc))
    lmax = 0.9*d["d_mm"].astype(float)/np.sin(beta)
    lmax = lmax/np.where(d["WC"].eq("S"), 2.0, 1.0)
    d["frp_rigidity_fc_2_3"] = rho_f*ef/fc**(2/3)
    d["frp_rigidity_fc"] = rho_f*ef/fc
    d["lambda_bond"] = lmax/le
    d["steel_ratio"] = rho_v*d["fvy_MPa"].astype(float)/fc
    d["hf_over_d"] = d["df_mm"].astype(float)/d["d_mm"].astype(float)
    d["wf_over_sf"] = d["wf_mm"].astype(float)/d["sf_mm"].astype(float)
    d["beta_rad"] = beta
    d["epsilon_fu"] = d["ffu_MPa"].astype(float)/ef
    d["log_d_mm"] = np.log(d["d_mm"].astype(float))
    d["d_over_bw"] = d["d_mm"].astype(float)/d["bw_mm"].astype(float)
    for col in set(X3_DIMENSIONLESS+X3_HISTORICAL)-{"WC"}:
        if not np.isfinite(d[col]).all():
            raise ValueError(f"Non-finite descriptor {col}")
    return d
