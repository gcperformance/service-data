import pandas as pd
import numpy as np
import json
import logging
logger = logging.getLogger(__name__)

from src.load import load_csv
from src.export import export_to_csv
from src.clean import standardize_column_names, clean_fiscal_yr

def dept_list(config, export=False):
    """
    Get a list of departments with their English and French names.
    """
    try:
        logger.debug('...')
        ib_orgs = load_csv('infobase_orgs.csv', config)

        # Restrict list of orgs to those active after the year 2000. Tidier dataset.
        ib_orgs = ib_orgs.loc[ib_orgs['year']>=2000]

        # Remove all but the latest year's worth of data for each org.
        ib_orgs = pd.merge(
            ib_orgs.groupby(['id'], as_index=False)['year'].max(),
            ib_orgs[['year', 'id', 'legal_title_en', 'applied_title_en', 'legal_title_fr', 'applied_title_fr']],
            on=['id', 'year']
            )

        # Define the preferred org name as the applied title, default to legal title if it doesn't exist.
        ib_orgs['department_en'] = ib_orgs.loc[:, 'applied_title_en'].fillna(ib_orgs.loc[:, 'legal_title_en'])
        ib_orgs['department_fr'] = ib_orgs.loc[:, 'applied_title_fr'].fillna(ib_orgs.loc[:, 'legal_title_fr'])

        ib_orgs=(ib_orgs
                    .rename(columns={'id':'org_id'})
                    .drop(columns=['year', 'legal_title_en', 'applied_title_en', 'legal_title_fr', 'applied_title_fr'])
                    .drop_duplicates()
        )

        # Define org type as a string rather than an integer
        ib_orgs['org_id'] = ib_orgs['org_id'].astype(str)


        # Standardize column names and convert org_id to string
        dept = standardize_column_names(ib_orgs)
        
        if export:
            UTILS_DIR = config['output_dir'] / config['utils_dir']
            export_to_csv(
                data_dict={'dept': dept},
                output_dir=UTILS_DIR,
            )
        
        return dept
    
    except Exception as e:
        logger.error("Error: %s", e, exc_info=True)

def sid_list(si, config, snapshot=False):
    """
    Unique list of service IDs as reported in the latest fy
    """
    try:
        logger.debug('...')
        sid_list = si.loc[:,
            [
                'service_id', 
                'service_name_en', 
                'service_name_fr', 
                'fiscal_yr', 
                'department_en', 
                'department_fr', 
                'org_id',
                'service_scope'
            ]
        ]

        # Determine the first and last fiscal years in which the service was reported
        sid_latest_fy = sid_list.loc[sid_list.groupby('service_id')['fiscal_yr'].idxmax(), ['service_id', 'fiscal_yr']]
        sid_first_fy = sid_list.loc[sid_list.groupby('service_id')['fiscal_yr'].idxmin(), ['service_id', 'fiscal_yr']]
        
        # Merge these first/last fiscal years back into list
        sid_list = sid_list.merge(sid_first_fy, on='service_id', suffixes=('', '_first'))
        sid_list = sid_list.merge(sid_latest_fy, on='service_id', suffixes=('', '_latest'))

        # Ignore all records that aren't from the latest fiscal year
        sid_list = sid_list[sid_list['fiscal_yr'] == sid_list['fiscal_yr_latest']]

        # Boolean field to identify which services are in scope for typical reporting
        sid_list['service_scope_ext_or_ent'] = (
            (sid_list['service_scope'].str.contains('EXTERN', regex=True)) |
            (sid_list['service_scope'].str.contains('ENTERPRISE', regex=True))
        )

        # Remove ambiguous or irrelevant fields
        sid_list = sid_list.drop(columns=['fiscal_yr', 'service_scope'])
        
        if snapshot:
            OUTPUT_DIR = config['output_dir'] / 'snapshots' / snapshot
        else:
            OUTPUT_DIR = config['output_dir']

        UTILS_DIR = OUTPUT_DIR / config['utils_dir']
        export_to_csv(
            data_dict={'sid_list': sid_list},
            output_dir=UTILS_DIR,
            snapshot=snapshot
        )

        # return sid_list

    except Exception as e:
        logger.error("Error: %s", e, exc_info=True)

def build_drf(si, config, snapshot=False):
    """
    Load and clean DRF data (i.e. RBPO). Refer to snapshot if necessary!
    """
    def fy_to_num(fiscal_yr): # Returns the year in which the fiscal year ends, as a number.
        return pd.to_numeric(fiscal_yr.split('-')[-1], errors='coerce')# Load and normalize

    def num_to_fy(number): # Returns the fiscal year in YYYY-YYYY format
        if (number > 999): 
            return f'{number-1}-{number}'
        else:
            return np.nan
    try:
        logger.debug('...')
        drf = load_csv('rbpo.csv', config, snapshot)
        drf = standardize_column_names(drf)
        drf['fiscal_yr'] = drf['fiscal_yr'].apply(clean_fiscal_yr)

        si['org_id']=pd.to_numeric(si['org_id'].astype(int), errors='coerce')

        # Define columns related to planned and actual measures: spending and FTEs
        # These columns will be unpivoted / melted
        fte_spend_cols = [
            'planned_spending_1', 
            'actual_spending', 
            'planned_spending_2', 
            'planned_spending_3',
            'planned_ftes_1', 
            'actual_ftes', 
            'planned_ftes_2', 
            'planned_ftes_3'
        ]

        # Melt (unpivot) the DataFrame to long format
        drf = pd.melt(
            drf, 
            id_vars=['fiscal_yr', 'org_id', 'program_id'], 
            value_vars=fte_spend_cols, 
            var_name='plan_actual_spendfte_yr', 
            value_name='measure'
        )

        # Split 'plan_actual_yr' into separate columns for planned/actual, spending/FTEs, and year offset (e.g. _1, _2, _3)
        drf[['planned_actual', 'spending_fte', 'yr_adjust']] = drf['plan_actual_spendfte_yr'].str.split('_', n=2, expand=True)
        drf['yr_adjust'] = drf['yr_adjust'].fillna('1').astype(int) - 1

        # Calculate 4-digit 'measure_yr' and 'report_yr' from 'fiscal_yr' and 'yr_adjust'
        drf['report_yr'] = drf['fiscal_yr'].apply(fy_to_num)
        drf['measure_yr'] = (drf['fiscal_yr'].apply(fy_to_num)+drf['yr_adjust'])

        # Latest SI fiscal year per org (end year as int)
        si_latest = (si.assign(lat_end=pd.to_numeric(si['fiscal_yr'].str.split('-').str[-1], errors='coerce'))
                    .groupby('org_id', as_index=False)['lat_end'].max()
                    .rename(columns={'lat_end':'latest_si_yr'}))

        drf = drf.merge(si_latest, on='org_id', how='left')

        # Split planned vs actual; only drop blank measures
        drf_actuals = drf[drf['planned_actual']=='actual'].dropna(subset=['measure']).copy()
        drf_planned = drf[drf['planned_actual']=='planned'].dropna(subset=['measure']).copy()

        # Drop any actuals from the fiscal year in progress
        # The fiscal year in progress will be indicated with a "." in the ftes field
        # Determine the highest measure/report year for actuals, i.e. max without a "." in the ftes field
        latest_actuals = drf_actuals[(drf_actuals['spending_fte'] == 'ftes') & (drf_actuals['measure'] != '.')] \
                            .groupby(['org_id', 'program_id'], as_index=False) \
                            .agg(latest_report_yr_actuals=('report_yr', 'max'))

        # Merge in the highest measure year for actuals in the actuals table
        drf_actuals = drf_actuals.merge(latest_actuals, 
                                        on=['org_id', 'program_id'],
                                        how='left') 

        # Only keep actual years that are less than or equal to the latest actual report year
        # fillna(0) assures that all actual values are included, even if there are not associated actual report years
        drf_actuals = drf_actuals[
            drf_actuals['measure_yr'] <= (drf_actuals['latest_report_yr_actuals'].fillna(0))
        ]
        drf_actuals['measure'] = drf_actuals['measure'].replace('.', 0)


        # Merge in the highest measure year for actuals in the planned table
        drf_planned = drf_planned.merge(latest_actuals, 
                                        on=['org_id', 'program_id'],
                                        how='left') 

        # Only keep planned years that are greater than the latest actual report year
        # fillna(0) assures that all planned values are included, even if there are not associated actual report years
        drf_planned = drf_planned[
            drf_planned['measure_yr'] > (drf_planned['latest_report_yr_actuals'].fillna(0))
        ]

        # # # Each report year has 3 measure years for planned values.
        # # Only keep records that have the highest report year for that given program, measure type, and measure year
        idx = (drf_planned
            .groupby(['org_id', 'program_id', 'spending_fte', 'measure_yr'])['report_yr']
            .idxmax())
        drf_planned = drf_planned.loc[idx]

        # # # Concatenate actuals and planned entries
        drf = pd.concat([drf_actuals, drf_planned], ignore_index=True)

        drf = drf[[
            'org_id', 
            'latest_si_yr', 
            'program_id', 
            'report_yr', 
            'measure_yr', 
            'planned_actual', 
            'spending_fte',
            'measure']].reset_index(drop=True)

        # # Set up si_link_yr: a fiscal year column to be able to include years 
        # # beyond the service inventory when joining by service id and fy.
        # # if measure year > latest service fy, = latest service fy, else use measure_yr
        drf['latest_si_yr'] = drf['latest_si_yr'].fillna(0).astype(int)
        drf.loc[drf['measure_yr']>drf['latest_si_yr'], 'si_link_yr'] = drf['latest_si_yr']
        drf.loc[drf['measure_yr']<=drf['latest_si_yr'], 'si_link_yr'] = drf['measure_yr']
        drf['si_link_yr'] = drf['si_link_yr'].astype('Int64')

        # # # Return years to fiscal year YYYY-YYYY format
        drf['report_yr'] = drf['report_yr'].apply(num_to_fy)
        drf['measure_yr'] = drf['measure_yr'].apply(num_to_fy)
        drf['si_link_yr'] = drf['si_link_yr'].apply(num_to_fy)
        drf['latest_si_yr'] = drf['latest_si_yr'].apply(num_to_fy)

        
        if snapshot:
            OUTPUT_DIR = config['output_dir'] / 'snapshots' / snapshot
        else:
            OUTPUT_DIR = config['output_dir']

        UTILS_DIR = OUTPUT_DIR / config['utils_dir']
        export_to_csv(
            data_dict={'drf': drf},
            output_dir=UTILS_DIR,
            snapshot=snapshot
        )

        return drf

    except Exception as e: logger.error("Error: %s", e, exc_info=True)

def build_ifoi(config):
    try:
        logger.debug('...')
        ifoi_en = load_csv('ifoi_en.csv', config)
        ifoi_fr = load_csv('ifoi_fr.csv', config)

        # Set first column (OrgID) as index, drop the column from the actual table, add the en/fr suffix
        ifoi_en = ifoi_en.set_index(ifoi_en.columns[0], drop=True).add_suffix('_en')
        ifoi_fr = ifoi_fr.set_index(ifoi_fr.columns[0], drop=True).add_suffix('_fr')

        # Merge the two ifoi's together. concat works because the index is the same
        ifoi = pd.concat([ifoi_en, ifoi_fr], axis=1)
        
        # Extract column lists
        en_cols = ifoi_en.columns.tolist()
        fr_cols = ifoi_fr.columns.tolist()
        
        # Interleave them by index
        merged_cols = [col for pair in zip(en_cols, fr_cols) for col in pair]
        
        # Apply new column order, reset the index to make org_id reappear
        ifoi = standardize_column_names(ifoi[merged_cols].reset_index())

        UTILS_DIR = config['output_dir'] / config['utils_dir']
        export_to_csv(
            data_dict={'ifoi':ifoi},
            output_dir=UTILS_DIR,
        )
    
    except Exception as e:
        logger.error("Error: %s", e, exc_info=True)

def copy_org_var(config):
    try:
        logger.debug('...')
        org_var = load_csv('org_var.csv', config)
        org_var = standardize_column_names(org_var)

        UTILS_DIR = config['output_dir'] / config['utils_dir']
        export_to_csv(
            data_dict={'org_var':org_var},
            output_dir=UTILS_DIR
        )

    except Exception as e:
        logger.error("Error: %s", e, exc_info=True)

def program_list(config):
    """Deprecated - use program_list_2.
    Builds a list of programs for all fiscal years based on the tables
    by individual fiscal years in open gov. For use with QA validation"""
    try:
        logger.debug('...')
        org_var = load_csv('org_var.csv', config)

        frames_en = []
        frames_fr = []
        frames_enfr = []
        df = pd.DataFrame

        for fiscal_yr, url in config['program_csv_urls_en'].items():
            filename = url.split('/')[-1].split('.')[0]+'.csv'
            
            df = load_csv(filename, config)
            df['filename'] = filename
            df['fiscal_yr'] = fiscal_yr
            frames_en += [df]

        for fiscal_yr, url in config['program_csv_urls_fr'].items():
            filename = url.split('/')[-1].split('.')[0]+'.csv'

            df = load_csv(filename, config)
            df['filename'] = filename
            df['fiscal_yr'] = fiscal_yr
            frames_fr += [df]

        for fiscal_yr, url in config['program_csv_urls_enfr'].items():
            filename = url.split('/')[-1].split('.')[0]+'.csv'

            df = load_csv(filename, config)
            df['filename'] = filename
            df['fiscal_yr'] = fiscal_yr
            frames_enfr += [df]

        # --- Process English Program Data ---
        program_df_en = pd.concat(frames_en, ignore_index=True)

        # Determine the org_id using the org name variants
        program_df_en = program_df_en.merge(
            org_var,
            how='left',
            left_on='Entity_Entite_eng', #This name is not always constant, changed in 2026 -GE
            right_on='org_name_variant'
        )

        # Resolve program codes and names, taking the core responsibility if the program is null
        program_df_en['program_id'] = program_df_en[
            'Prog-inv-code_Code-rep-prog'
        ].combine_first(
            program_df_en['Prog-core-resp-code_Code-prog-resp-essent']
        )

        program_df_en['program_en'] = program_df_en[
            'Prog-inv-name_Nom-rep-prog_eng'
        ].combine_first(
            program_df_en['Prog-core-resp-name_Nom-prog-resp-essent_eng']
        )

        # Set index for merging
        program_df_en.set_index(['fiscal_yr', 'org_id', 'program_id'], inplace=True)

        # --- Process French Program Data ---
        program_df_fr = pd.concat(frames_fr, ignore_index=True)

        # Determine the org_id using the org name variants
        program_df_fr = program_df_fr.merge(
            org_var,
            how='left',
            left_on='Entity_Entite_fra', #This name is not always constant - beware.
            right_on='org_name_variant'
        )

        # Resolve program codes and names, taking the core responsibility if the program is null
        program_df_fr['program_id'] = program_df_fr[
            'Prog-inv-code_Code-rep-prog'
        ].combine_first(
            program_df_fr['Prog-core-resp-code_Code-prog-resp-essent']
        )

        program_df_fr['program_fr'] = program_df_fr[
            'Prog-inv-name_Nom-rep-prog_fra'
        ].combine_first(
            program_df_fr['Prog-core-resp-name_Nom-prog-resp-essent_fra']
        )

        program_df_fr.set_index(['fiscal_yr', 'org_id', 'program_id'], inplace=True)

        # --- Process Bilingual Program Data ---
        program_df_enfr = pd.concat(frames_enfr, ignore_index=True)

        # Determine the org_id using the org name variants
        program_df_enfr = program_df_enfr.merge(
            org_var,
            how='left',
            left_on='Entity_Entite_eng',
            right_on='org_name_variant'
        )

        # Resolve program codes and names, taking the core responsibility if the program is null
        program_df_enfr['program_id'] = program_df_enfr[
            'Prog-inv-code_Code-rep-prog'
        ].combine_first(
            program_df_enfr['Prog-core-resp-code_Code-prog-resp-essent']
        )

        program_df_enfr['program_en'] = program_df_enfr[
            'Prog-inv-name_Nom-rep-prog_eng'
        ].combine_first(
            program_df_enfr['Prog-core-resp-name_Nom-prog-resp-essent_eng']
        )

        program_df_enfr['program_fr'] = program_df_enfr[
            'Prog-inv-name_Nom-rep-prog_fra'
        ].combine_first(
            program_df_enfr['Prog-core-resp-name_Nom-prog-resp-essent_fra']
        )

        program_df_enfr.set_index(['fiscal_yr', 'org_id', 'program_id'], inplace=True)

        # --- Merge English and French Data ---
        program_df = pd.merge(
            program_df_en,
            program_df_fr,
            how='outer',
            left_index=True,
            right_index=True,
            indicator=True
        )

        # --- Concat bilingual data ---
        program_df = pd.concat([program_df, program_df_enfr])    

        # Keep only necessary columns, noting that the index has org id, fiscal yr, and code
        program_df = program_df[['program_en', 'program_fr']].reset_index()

        # --- Select Latest Fiscal Year per org_id–program_id ---
        program_df = program_df.sort_values('fiscal_yr')

        latest_idx = program_df.groupby(['org_id', 'program_id'])['fiscal_yr'].idxmax()
        program_df = program_df.loc[latest_idx, ['org_id', 'program_id', 'fiscal_yr', 'program_en', 'program_fr']]
        
        program_df['org_id'] = pd.to_numeric(program_df['org_id'], errors = 'coerce').fillna(0).astype('Int64')

        program_df.rename(columns={'fiscal_yr':'latest_valid_fy'}, inplace=True)

        UTILS_DIR = config['output_dir'] / config['utils_dir']
        export_to_csv(
            data_dict={'program_list':program_df},
            output_dir=UTILS_DIR
            )

        return program_df
    
    except Exception as e:
        logger.error("Error: %s", e, exc_info=True)

def program_list_2(config):
    """Clean up existing program list found on infobase open gov resources. 
    For use with QA validation. Replaces program_list"""
    try:
        logger.debug('...')
        program_df = load_csv('infobase_programs.csv', config)
        program_df = program_df.loc[
            (program_df['year']>=2018) & (program_df['type']=='program') & (program_df['program_code'] != '00000'),
            ['year', 'organization_id', 'program_code', 'name_en','name_fr']
        ]

        clean_program_col_names = {
            'year':'latest_valid_fy',
            'name_en':'program_en',
            'name_fr':'program_fr',
            'organization_id': 'org_id',
            'program_code':'program_id'
        }

        program_df = program_df.rename(columns=clean_program_col_names).drop_duplicates(subset=['latest_valid_fy', 'program_id', 'org_id'])
        program_df_latest = program_df.groupby(['org_id', 'program_id'], as_index=False)['latest_valid_fy'].max()

        program_df = program_df_latest.merge(program_df, on=['org_id','program_id', 'latest_valid_fy'], how='left')

        def num_to_fy_alt(number): # Returns the fiscal year in XXXX-YYYY format from fy XXXX format
            if (number > 999): 
                return f'{number}-{number+1}'
            else:
                return np.nan

        program_df['org_id'] = program_df['org_id'].astype(int)
        program_df['latest_valid_fy'] = program_df['latest_valid_fy'].apply(num_to_fy_alt)

        program_df = program_df[['org_id','program_id','latest_valid_fy', 'program_en', 'program_fr']]

        UTILS_DIR = config['output_dir'] / config['utils_dir']
        export_to_csv(
            data_dict={'program_list':program_df},
            output_dir=UTILS_DIR
            )

        return program_df
    
    except Exception as e:
        logger.error("Error: %s", e, exc_info=True)

def build_data_dictionary(config):
    """Builds a structured data dictionary from a JSON file, processes nested data, 
    renames columns, standardizes names, and exports to CSV."""
    
    try:
        logger.debug('...')
        INPUT_DIR = config['input_dir']
        file_path =  INPUT_DIR / 'service_data_dict.json'
        
        # Load JSON file into a dictionary
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        # Initial normalization of json file
        data_dict = pd.json_normalize(data)

        # Explode and normalize the 'resources' portion
        data_dict = data_dict.explode('resources').reset_index(drop=True)
        data_dict = pd.json_normalize(data_dict['resources'])

        # Explode the 'fields' portion
        data_dict = data_dict.explode('fields').reset_index(drop=True)

        # Tie the resource fields to the 'fields portion'
        data_dict_fields = pd.json_normalize(data_dict['fields'])
        data_dict = data_dict.merge(data_dict_fields, left_index=True, right_index=True)
        
        # List of field names and details about their type and requirements
        dd_field_names = data_dict.loc[:, ~data_dict.columns.str.startswith('choices.')].drop(columns=['fields'])
        
        # List of translated code labels for fields with restricted input choices
        dd_choices = data_dict.melt(
            id_vars = ['resource_name', 'title.en', 'title.fr','id','label.en', 'label.fr'], 
            value_vars=[col for col in data_dict.columns if col.startswith('choices.')]
        )
        
        dd_choices.dropna(subset=['value'], inplace=True)
        
        dd_choices['code'] = dd_choices['variable'].str.split('.').str[1]
        dd_choices['en_fr'] = dd_choices['variable'].str.split('.').str[2]
        dd_choices = dd_choices.dropna(subset='en_fr')
        dd_choices = dd_choices.loc[dd_choices['en_fr'].isin(['en', 'fr'])]
        
        
        dd_choices = dd_choices.pivot(index=['resource_name', 'id', 'code'], columns='en_fr', values='value')
        dd_choices = dd_choices.reset_index()

        # Keep dd_choices tidy by removing program_id and splitting into its own file (dd_program)
        dd_program = dd_choices.loc[dd_choices['id'] == 'program_id']
        dd_choices = dd_choices.loc[dd_choices['id'] != 'program_id']
        
        # Standardize column names
        dd_field_names = standardize_column_names(dd_field_names)
        dd_program = standardize_column_names(dd_program)
        dd_choices = standardize_column_names(dd_choices)

        data_dictionary_file_dict = {
            'dd_field_names': dd_field_names,
            'dd_program': dd_program,
            'dd_choices': dd_choices
        }

        # Export to CSV
        UTILS_DIR = config['output_dir'] / config['utils_dir']
        export_to_csv(
            data_dict=data_dictionary_file_dict, 
            output_dir=UTILS_DIR
        )

    except Exception as e:
        logger.error("Error: %s", e, exc_info=True)
    
def build_drf_2(si, config, snapshot=False):
    """
    Load and clean DRF data
    """
    def fy_to_num(fiscal_yr): # Convert fiscal year strings to numbers.
        if pd.isna(fiscal_yr):
            return np.nan
        return pd.to_numeric(str(fiscal_yr).split('-')[-1], errors='coerce') # Load and normalize

    def num_to_fy(number): # Returns the fiscal year in XXXX-YYYY format from fy YYYY format
        if (number > 999): 
            return f'{number-1}-{number}'
        else:
            return np.nan

    def num_to_fy_alt(number): # Returns the fiscal year in XXXX-YYYY format from fy XXXX format
        if (number > 999): 
            return f'{number}-{number+1}'
        else:
            return np.nan
    try:
        logger.debug('...')
        # Load the expenditure and FTE tables
        program_expenditure = load_csv('program_expenditure.csv', config, snapshot)
        program_fte = load_csv('program_fte.csv', config, snapshot)

        # Define the common columns between the fte and expenditure datasets
        program_id_cols = ['year', 'program_type', 'program_id', 'organization_id', 'dept_code', 'program_code']

        # Merge tables into a single one
        drf = pd.merge(left=program_fte, right=program_expenditure, how='outer', on=program_id_cols).reset_index()

        # Drop unnecessary columns
        drf['fiscal_yr'] = drf['year'].apply(num_to_fy_alt)
        drf = drf.drop(columns=['year', 'program_id', 'dept_code'])
        drf = standardize_column_names(drf)

        # Re-order cols in new consolidated file
        drf = (
            drf.loc[:, [
                'fiscal_yr', 
                'org_id', 
                'program_id', 
                'expenditure_planned_1', 
                'expenditure_planned_2', 
                'expenditure_planned_3', 
                'expenditure',
                'fte_planned_1',
                'fte_planned_2',
                'fte_planned_3',
                'fte'
            ]]
        )

        # Define columns related to planned and actual measures: spending and FTEs
        # These columns will be unpivoted / melted
        fte_spend_cols = [
            'expenditure_planned_1', 
            'expenditure_planned_2', 
            'expenditure_planned_3', 
            'expenditure',
            'fte_planned_1',
            'fte_planned_2',
            'fte_planned_3',
            'fte'
        ]

        # Melt (unpivot) the DataFrame to long format
        drf = pd.melt(
            drf, 
            id_vars=['fiscal_yr', 'org_id', 'program_id'], 
            value_vars=fte_spend_cols, 
            var_name='spendfte_plan_actual_yr', 
            value_name='measure'
        )

        # Split 'spendfte_plan_actual_yr' into separate columns for planned/actual, spending/FTEs, and year offset (e.g. _1, _2, _3)
        drf[['spending_fte', 'planned_actual', 'yr_adjust']] = drf['spendfte_plan_actual_yr'].str.split('_', n=2, expand=True)
        drf['planned_actual']=drf['planned_actual'].fillna('actual')
        drf['yr_adjust'] = drf['yr_adjust'].fillna('1').astype(int) - 1

        # Calculate 4-digit 'measure_yr' and 'report_yr' from 'fiscal_yr' and 'yr_adjust'
        drf['report_yr'] = drf['fiscal_yr'].apply(fy_to_num)
        drf['measure_yr'] = (drf['fiscal_yr'].apply(fy_to_num) + drf['yr_adjust'])

        # Latest SI fiscal year per org (end year as int)
        si_latest = (si.assign(latest_fy_end=pd.to_numeric(si['fiscal_yr'].str.split('-').str[-1], errors='coerce'))
                    .groupby('org_id', as_index=False)['latest_fy_end'].max()
                    .rename(columns={'latest_fy_end':'latest_si_yr'}))

        drf = drf.merge(si_latest, on='org_id', how='left')
        drf['latest_si_yr'] = drf['latest_si_yr'].fillna(0).astype(int)

        # dept['org_id'] = pd.to_numeric(dept['org_id'], errors='coerce').astype(int)
        drf['org_id'] = pd.to_numeric(drf['org_id'], errors='coerce').astype(int)

        # check = drf.loc[drf['latest_si_yr'].isna(), ['fiscal_yr', 'org_id']].merge(dept, how='left', on='org_id').drop_duplicates()

        # Split planned vs actual; only drop blank measures
        drf_actuals = drf[drf['planned_actual']=='actual'].dropna(subset=['measure']).copy()
        drf_planned = drf[drf['planned_actual']=='planned'].dropna(subset=['measure']).copy()


        # === Process actuals ===
        # Drop any actuals from the fiscal year in progress, they are likely to be incomplete values / values to date
        # The fiscal year in progress will be indicated with a blank/na in the ftes field
        # Determine the highest measure/report year for actuals
        latest_actuals = drf_actuals[(drf_actuals['spending_fte'] == 'fte') & (drf_actuals['measure'].notna())] \
                            .groupby(['org_id', 'program_id'], as_index=False) \
                            .agg(latest_report_yr_actuals=('report_yr', 'max'))

        # Merge in the highest measure year for actuals in the actuals table
        drf_actuals = drf_actuals.merge(latest_actuals, on=['org_id', 'program_id'], how='left') 

        # Only keep actual years that are less than or equal to the latest actual report year
        # fillna(0) assures that all actual values are included, even if there are not associated actual report years
        drf_actuals = drf_actuals[
            drf_actuals['measure_yr'] <= (drf_actuals['latest_report_yr_actuals'].fillna(0))
        ]
        drf_actuals['measure'] = drf_actuals['measure'].fillna(0)

        # === Process planned ===
        # Merge in the highest measure year for actuals in the planned table
        drf_planned = drf_planned.merge(latest_actuals, on=['org_id', 'program_id'], how='left') 

        # Only keep planned years that are greater than the latest actual report year
        # fillna(0) assures that all planned values are included, even if there are not associated actual report years
        drf_planned = drf_planned[
            drf_planned['measure_yr'] > (drf_planned['latest_report_yr_actuals'].fillna(0))
        ]

        # Each report year has 3 measure years for planned values.
        # Only keep records that have the highest report year for that given program, measure type, and measure year
        idx = (drf_planned
            .groupby(['org_id', 'program_id', 'spending_fte', 'measure_yr'])['report_yr']
            .idxmax())
        drf_planned = drf_planned.loc[idx]

        # === Recombine actuals and planned ===
        drf = pd.concat([drf_actuals, drf_planned], ignore_index=True)

        drf = drf[[
            'org_id', 
            'latest_si_yr', 
            'program_id', 
            'report_yr', 
            'measure_yr', 
            'planned_actual', 
            'spending_fte',
            'measure']].reset_index(drop=True)

        # Set up si_link_yr: a fiscal year column to be able to include years in the drf
        # beyond the service inventory when joining by service id and fy.
        # if measure year > latest service fy, si_link_yr = latest service fy, else use si_link_yr = measure_yr
        drf['latest_si_yr'] = drf['latest_si_yr'].fillna(0).astype(int)
        drf.loc[drf['measure_yr']>drf['latest_si_yr'], 'si_link_yr'] = drf['latest_si_yr']
        drf.loc[drf['measure_yr']<=drf['latest_si_yr'], 'si_link_yr'] = drf['measure_yr']
        drf['si_link_yr'] = drf['si_link_yr'].astype('Int64')

        # Format fiscal years back to strings
        drf['latest_si_yr'] = drf['latest_si_yr'].apply(num_to_fy)
        drf['report_yr'] = drf['report_yr'].apply(num_to_fy)
        drf['measure_yr'] = drf['measure_yr'].apply(num_to_fy)
        drf['si_link_yr'] = drf['si_link_yr'].apply(num_to_fy)

        if snapshot:
            OUTPUT_DIR = config['output_dir'] / 'snapshots' / snapshot
        else:
            OUTPUT_DIR = config['output_dir']

        UTILS_DIR = OUTPUT_DIR / config['utils_dir']
        export_to_csv(
            data_dict={'drf2': drf},
            output_dir=UTILS_DIR,
            snapshot=snapshot
        )

        return drf

    except Exception as e: logger.error("Error: %s", e, exc_info=True)