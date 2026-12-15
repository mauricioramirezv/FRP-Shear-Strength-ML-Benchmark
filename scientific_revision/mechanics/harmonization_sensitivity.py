"""Source-informed harmonization scenarios; preserve the historical frozen data.

The cube factors below are explicit analyst sensitivity assumptions, not verified
specimen-specific conversions. Unknown test shapes are never imputed as cylinder.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from mechanics_models import predictions, metrics

HERE=Path(__file__).resolve().parent
MODELS=['ACI','fib14','ChenTeng','Alzate']

def eta2(v,g):
    v=np.asarray(v,float);g=np.asarray(g)
    total=np.sum((v-v.mean())**2)
    return sum(sum(g==k)*(v[g==k].mean()-v.mean())**2 for k in np.unique(g))/total if total else np.nan

def main():
    x=pd.read_csv(HERE.parent/'data/verified_53.csv')
    evidence=[
      ('S1','Triantafillou 1998','10.14359/531','cylinder','100 x 200 mm; mean of six cylinders at 28 days','manufacturer','CFRP nominal thickness and manufacturer E/strength; matched pair retained','No concrete conversion; retain source convention','https://www.researchgate.net/publication/247509718_Shear_Strengthening_Of_Reinforced_Concrete_Beams_Using_Epoxy-Bonded_FRP_Composites'),
      ('S2','Khalifa and Nanni 2002','10.1016/S0950-0618(02)00002-8','not stated in recovered text','19.3/27.5 MPa at testing; specimen shape not recovered','manufacturer','tf 0.165 mm per ply; 90/0 bidirectional plies in SW3-2, SW4-2, SO3-5 cannot be represented by one angle','No numerical concrete conversion; mixed orientation flagged','https://www.academia.edu/14934997/Rehabilitation_of_rectangular_simply_supported_RC_beams_with_shear_deficiencies_using_CFRP_composites'),
      ('S3','Pellegrino and Modena 2006','10.14359/16924','not independently recovered','Original 2006 full experimental report not accessible in this audit','not independently recovered','Historical workbook verification retained; new full primary audit pending','No conversion without original definitions','https://www.concrete.org/publications/internationalconcreteabstractsportal/m/details/id/16924'),
      ('S4','Leung et al. 2007','10.1061/(ASCE)1090-0268(2007)11:5(487)','not independently recovered','Original full report and 2009 closure needed','not independently recovered','Preserve paired E/ffu/tf; no assumed fibre-volume fraction','No conversion without original definitions','https://repository.hkust.edu.hk/ir/Record/1783.1-19100'),
      ('S5','Kim, Sim and Oh 2008','10.1016/j.conbuildmat.2007.01.021','not stated in recovered text','Section 3.1 gives 34.7 MPa at 28 days; frozen value 26.7 MPa differs','manufacturer','CFS: E235 GPa/ffu3550 MPa; CFRP laminate E158 GPa/ffu3160 MPa; Table2 steel fy400 vs ultimate550 MPa','Source-value sensitivity separately provided; 28-day/testing-age distinction unresolved; test shape still unknown','https://www.researchgate.net/publication/248541733_Shear_strength_of_strengthened_RC_beams_with_FRPs_in_shear'),
      ('S6','Godat et al. 2010','10.1061/(ASCE)CC.1943-5614.0000072','not stated in recovered text','Same batch; test age 40-90 days; no shape inferred','material table','0.111 mm per ply; Table3 clear gaps20/40/60 -> centres50/100/150 mm already corrected; W7 ratio inconsistent with listed geometry','No concrete conversion; geometry ratio sensitivity supplied','https://www.researchgate.net/publication/232809417_Size_Effects_for_Reinforced_Concrete_Beams_Strengthened_in_Shear_with_CFRP_Strips'),
      ('S7','Mostofinejad, Tabatabaei Kashani and Hosseini 2016','10.1080/19648189.2015.1021382','not stated in recovered text','35.8/34.5 MPa in Table2; unknown test shape','manufacturer','SikaWrap Hex230C tf0.12 mm E231 GPa ffu4100 MPa; measured strip geometry','Correct campaign reference to 2016; no numerical conversion','https://www.academia.edu/26845613/Design_model_for_shear_capacity_of_RC_beams_strengthened_with_two_side_CFRP_wraps_based_on_effective_FRP_strain_concept'),
      ('S8','Li and Leung 2016','10.1061/(ASCE)CC.1943-5614.0000627','cube','Experimental program explicitly reports mean cube strengths47/55 MPa; notation calls fc cylinder inconsistently','material table','Preserve E/ffu/tf pair; no unreported cured thickness introduced','Cube factors0.75/0.80/0.85 are assumptions for sensitivity only','https://www.researchgate.net/publication/283241915_Shear_Span-Depth_Ratio_Effect_on_Behavior_of_RC_Beam_Shear_Strengthened_with_Full-Wrapping_FRP_Strip'),
    ]
    pd.DataFrame(evidence,columns=['study_id','source','doi','concrete_test_shape','concrete_evidence','frp_property_basis','frp_evidence','decision','primary_url']).to_csv(HERE/'harmonization.csv',index=False)
    scenarios={'frozen_as_reported':x.copy()}
    for factor in (.75,.80,.85):
        z=x.copy();z.loc[z.study_id=='S8','fc_MPa']*=factor
        name=f'S8_cube_factor_{int(factor*100):02d}_ASSUMED'
        z['analysis_data_version']=name;scenarios[name]=z
    z=x.copy();z.loc[z.study_id=='S5','fc_MPa']=34.7;z.loc[z.study_id=='S5','fsy_MPa']=400
    z['analysis_data_version']='S5_source_sensitivity';scenarios['S5_source_sensitivity']=z
    z=z.copy();z.loc[z.study_id=='S8','fc_MPa']*=.8
    z['analysis_data_version']='S5_source_and_S8_factor80_ASSUMED';scenarios[z.analysis_data_version.iloc[0]]=z
    # Exact algebraic representation transformation, not a measured material.
    z=x.copy();tf=z.tf_mm.copy()
    z['tf_mm']=1.0;z['Ef_GPa']=z.Ef_GPa*tf;z['ffu_MPa']=z.ffu_MPa*tf
    z['rho_fv']=z.rho_fv/tf
    z['analysis_data_version']='FRP_1mm_equivalent_resultant_representation'
    scenarios[z.analysis_data_version.iloc[0]]=z
    base=predictions(x);summaries=[];out=[];heterogeneity=[]
    for name,z in scenarios.items():
        # Refresh stored derived fields whenever source inputs change.
        z['Ef_MPa']=1000*z.Ef_GPa
        z['rho_fv_fraction']=z.rho_fv/100
        z['frp_axial_rigidity_index']=z.rho_fv_fraction*z.Ef_MPa
        z['normalized_Vf_scaled']=1000*z.Vf_kN/(z.bw_mm*z.d_mm*np.sqrt(z.fc_MPa))
        z.to_csv(HERE/f'{name}.csv',index=False)
        p=predictions(z)
        for model in MODELS:
            m=metrics(z.Vf_kN,p[model]);b=metrics(x.Vf_kN,base[model])
            summaries.append({'scenario':name,'model':model,**m,'delta_MAE_vs_frozen_kN':m['MAE_kN']-b['MAE_kN']})
            for i in range(len(z)):
                out.append({'scenario':name,'model':model,'row_id':z.iloc[i].row_id,'study_id':z.iloc[i].study_id,'Vf_kN':z.iloc[i].Vf_kN,'prediction_kN':p.iloc[i][model]})
            positive=p[model]>0
            logratio=np.log(p.loc[positive,model].to_numpy()/z.loc[positive,'Vf_kN'].to_numpy())
            heterogeneity.append({'scenario':name,'quantity':model+'_signed_log_error','n':int(positive.sum()),'campaign_count':int(z.loc[positive,'study_id'].nunique()),'eta_squared_campaign':eta2(logratio,z.loc[positive,'study_id'])})
        for var in ['fc_MPa','Ef_GPa','ffu_MPa','tf_mm','frp_axial_rigidity_index','fsy_MPa']:
            heterogeneity.append({'scenario':name,'quantity':var,'n':len(z),'campaign_count':z.study_id.nunique(),'eta_squared_campaign':eta2(z[var],z.study_id)})
    pd.DataFrame(summaries).to_csv(HERE/'harmonization_mechanics_metrics.csv',index=False)
    pd.DataFrame(out).to_csv(HERE/'harmonization_mechanics_predictions.csv',index=False)
    pd.DataFrame(heterogeneity).to_csv(HERE/'harmonization_between_campaign_eta_squared.csv',index=False)
    # Representation checks: force-resultants should be invariant to thickness basis.
    equivalent=scenarios['FRP_1mm_equivalent_resultant_representation']
    checks=pd.DataFrame({'row_id':x.row_id,'Et_original_N_per_mm':x.Ef_GPa*1000*x.tf_mm,'Et_equivalent_N_per_mm':equivalent.Ef_GPa*1000*equivalent.tf_mm,'ffut_original_N_per_mm':x.ffu_MPa*x.tf_mm,'ffut_equivalent_N_per_mm':equivalent.ffu_MPa*equivalent.tf_mm,'rhoE_original_MPa':x.rho_fv/100*x.Ef_GPa*1000,'rhoE_equivalent_MPa':equivalent.rho_fv/100*equivalent.Ef_GPa*1000})
    checks.to_csv(HERE/'FRP_resultant_invariance_check.csv',index=False)
    print(pd.DataFrame(summaries)[['scenario','model','MAE_kN','delta_MAE_vs_frozen_kN']].to_string(index=False))

if __name__=='__main__': main()
