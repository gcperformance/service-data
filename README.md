# Government of Canada Service Inventory
## Service Performance Data Review and Analysis
[![Process and Release Service Data](https://github.com/gcperformance/service-data/actions/workflows/generate-files.yml/badge.svg)](https://github.com/gcperformance/service-data/actions/workflows/generate-files.yml)
### Introduction

This Python project processes Government of Canada Service Inventory data, merging historical and current datasets to produce structured CSV outputs for visualization and further analysis.

### Key Features
- **Data ingestion**: Downloads and processes service inventory and service standard performance data.
- **Dataset merging**: Combines service inventory data from 2018-2023 historical datasets and 2024+ datasets from the Open Government Portal.
- **Quality assurance**: Identifies and flags inconsistencies in datasets.
- **Output generation**: Produces structured CSVs that reflect the latest information on the Open Government Portal.

Service inventory and service standard performance data are collected as a requirement under the [Policy on Service and Digital](https://www.tbs-sct.canada.ca/pol/doc-eng.aspx?id=32603).

---
## Quick Start - Consulting remote datasets with MS Excel
- Select **From Web** in the **Get & Transform Data** section under the **Data** tab on the main ribbon.
- Paste the following URL in the dialog box that appears, replacing XXX with the filename of the desired dataset: `https://github.com/gcperformance/service-data/releases/latest/download/XXX.csv`.
  - *For example, to consult `si.csv`, use the following URL: `https://github.com/gcperformance/service-data/releases/latest/download/si.csv`*
  - *To consult a snapshot version, add the date of the snapshot in YYYY-MM-DD format to the front of the file name. For example, to consult `si.csv` generated from the snapshot taken March 1, 2025, use the following URL: `https://github.com/gcperformance/service-data/releases/latest/download/2025-03-01_si.csv`*
- Preview the data in the next dialog box and change the **Data Type Detection** to **Based on entire dataset** then click **Load**.
  - *Click **Transform Data** To open the dataset in Power Query and perform more advanced calculations*
- Delete the timestamp row at the bottom of the table.

## Quick Start - Running script locally
### Installation
```bash
# Clone the repository
git clone https://github.com/gcperformance/service-data.git
cd service-data

# Install dependencies
pip install -r requirements.txt
```
### Running the Script
```bash
python main.py  # Runs full processing pipeline
```
#### Optional Arguments:
- `--local`: Runs the script without downloading new datasets.
- `--live`: Runs the script without any snapshot-related calculations.
- `--download`: Downloads the input data without running the process.
- `--forcerun`: Ensures the script is ran, even if there are no changes to the underlying data. Forces the 'publish.flag' file to be created
- `--help`: Provides additional help.

---
## Datasets Consulted

### [GC Service Inventory and Service Performance](https://open.canada.ca/data/en/dataset/3ac0d080-6149-499a-8b06-7ce5f00ec56c)
- **Files**: `si_2018.csv`, `si_2024.csv`, `ss_2018.csv`, `ss_2024.csv`, `service_data_dict.json`
- **Content**: Government of Canada service inventory, associated standards, and performance, along with relevant data dictionaries.
- **Update Frequency**: Annually, typically in January

### [Departmental Plans and Departmental Results Reports - Expenditures by program](https://open.canada.ca/data/en/dataset/a35cf382-690c-4221-a971-cf0fd189a46f/resource/55934650-3380-44d5-82c1-bb68f8cc5abb)
- **Files**: `program_expenditure.csv`
- **Content**: Expenditures by program and organization. Replaced old consolidated expenditure and fte format as of December 2026. Resource compiled for GC Infobase.
- **Update Frequency**: Annually

### [Departmental Plans and Departmental Results Reports - Full-time equivalents (FTEs) by program](https://open.canada.ca/data/en/dataset/a35cf382-690c-4221-a971-cf0fd189a46f/resource/49569acc-b550-412e-b789-01d1ac96d879)
- **Files**: `program_fte.csv`
- **Content**: FTEs by program and organization. Replaced old consolidated expenditure and fte format as of December 2026. Resource compiled for GC Infobase.
- **Update Frequency**: Annually

### [Program code list](https://open.canada.ca/data/en/dataset/a35cf382-690c-4221-a971-cf0fd189a46f/resource/8d3cd22d-15b0-468a-bb75-c1e736107c45)
- **Files**: `infobase_programs.csv`
- **Content**: List of valid programs in French and English by department. Resource compiled for GC Infobase.
- **Update Frequency**: Annually

### [Federal organization list](https://open.canada.ca/data/en/dataset/a35cf382-690c-4221-a971-cf0fd189a46f/resource/d9f87f7f-62f9-4baf-a803-2d8743f38e76)
- **Files**: `infobase_orgs.csv`
- **Content**: Comprehensive list of organizations relevant to the Government of Canada, notably departments and agencies.
- **Update Frequency**: Ad-hoc

### [Utilities developed for GC Service Inventory data analysis](https://github.com/gc-performance/utilities)
- **Files**: `org_var.csv`, `serv_prog.csv`, `sid_registry.csv`
- **Content**: A manually updated list of every organization, department, and agency with their associated names mapped to a single numeric ID (`org_var.csv`). Long-form program names from the 2018-2023 service inventory mapped to program IDs from Departmental Plans and Results Reports (`serv_prog.csv`), and the service ID number registry which links the service ID number to its assigned department or agency (`sid_registry.csv`).
- **Update Frequency**: Ad-hoc

### [Departmental Plans and Departmental Results Reports - old consolidated format](https://open.canada.ca/data/en/dataset/a35cf382-690c-4221-a971-cf0fd189a46f/resource/64774bc1-c90a-4ae2-a3ac-d9b50673a895)
- **Files**: `rbpo.csv`
- **Content**: Expenditures and Full-Time Equivalents (FTEs) by program and organization. Replaced by new format in December 2026. Resource compiled for GC Infobase.
- **Update Frequency**: Annually

---
## Conventions
### Service Scope Filtering
- The [Policy on Service and Digital](https://www.tbs-sct.canada.ca/pol/doc-eng.aspx?id=32603) requirement to report services applies only to **external and internal enterprise services**. Any service without `service_scope=EXTERN` or `service_scope=ENTERPRISE` is **excluded** from consolidated datasets (`si.csv` and `ss.csv`).

### Data Format
- All CSV files use a semicolon (`;`) as a delimiter between columns.

### Timestamps
- All CSV files produced by the script include a timestamp on the last row of the file. This timestamp also flags if the underlying data comes from a snapshot.

### Accessing files remotely
- To access the files in the latest release, point your tool to the following url: `https://github.com/gcperformance/service-data/releases/latest/download/XXX.csv`, replacing xxx.csv with the file you want to access, for example `si.csv`

### Script runs only on change of underlying input data
- After downloading the input files but before processing the data into new files the script compares local downloaded versions to the live published versions of a handful of key files.
- The rest of the script is only run if there is a difference detected between the local and the live version. If a difference is detected, a `publish.flag` file is created to instruct the bash client to publish the release.
- The files consulted are: `si_2024.csv`, `ss_2024.csv`, `si_2018.csv`, `ss_2018.csv`, `sid_registry.csv`, `rbpo.csv`, `program_expenditure.csv`, `program_fte.csv`

### Snapshots
- A snapshot is a copy of selected input datasets from a particular date. It is stored separately to provide a consistent basis for reporting.
- In a release, a date prefix identifies an output generated using snapshot inputs. For example, `2025-03-01_si.csv` corresponds to `si.csv` but uses the March 1, 2025 snapshot.
- Each time `main.py` runs, it generates a full set of outputs using live data and another full set for each snapshot. Snapshot-based outputs use the saved snapshot inputs alongside the latest available values for other data.

#### Adding a snapshot

1. On the snapshot date, run `main.py` from a development environment, such as Codespaces or a local repository. You will need permission to push changes to the repository.
2. Save the following input files in a dated directory under `inputs/snapshots/`: `si_2018.csv`, `si_2024.csv`, `ss_2018.csv`, `ss_2024.csv`, `rbpo.csv`, `program_fte.csv`, `program_expenditure.csv`. For example, files for a snapshot taken on January 30, 2027 would go in `inputs/snapshots/2027-01-30/`.
3. Add the date to `snapshots_list` in `config.yaml`, using the `YYYY-MM-DD` format.
4. Stage the new CSV files and the configuration change. You can use `git add -f` to add the CSV files without changing `.gitignore`. For example, from the repository root:

   ```bash
   git add -f -- inputs/snapshots/2027-01-30/
   git add -- config.yaml
   ```

6. Review the staged changes, then commit and push them.

---
## Script outputs (outputs/)
*All script outputs are present in the releases and available to consult remotely*

- `si.csv`: Full service inventory merging 2018–2023 datasets with the 2024 dataset. *`service_scope` must contain `EXTERN` or `ENTERPRISE`*
- `ss.csv`: Full service standard dataset merging 2018–2023 datasets with the 2024 dataset. *`service_scope` must contain `EXTERN` or `ENTERPRISE`*
- `debug.log`: Log file of all processes run by script.
- `error.log`: Log file of all errors encountered by script while being run.

### Summary Files for Visualization and Review (outputs/indicators/)
For a more detailed description of each file and field, please consult [README_indicators](https://github.com/gcperformance/service-data/blob/master/README_indicators.md)

- `dp_metrics.csv`: Miscellaneous metrics used in preparation of the "Data pack" by fiscal year.
- `dp_services_rank.csv`: Top 20 services according to requirements for "Data pack" by fiscal year.
- `drr_all.csv`: DRR and PIP indicator scores by fiscal year.
- `ib_all.csv`: Table to review and confirm GC Infobase figures by organization and fiscal year.
- `maf_all.csv`: Results of MAF questions by organization and fiscal year.
- `oecd_digital_gov_survey.csv`: Results for OECD Digital Government Survey by fiscal year.
- `rcp.csv`: Supports the analysis for the annual Treasury Board of Canada Secretariat Risk and Compliance Process
- `service_fte_spending.csv`: FTEs and expenditures for programs delivering services. Based on old consolidated format for FTEs and expenditures (`rbpo.csv`). Will eventually be replaced.
- `service_fte_spending_2.csv`: FTEs and expenditures for programs delivering services. Based on new files for FTE and expenditure. (`program_expenditure.csv`, `program_fte.csv`)
- `si_oip.csv`: Online interaction points activation status by service and fiscal year.
- `si_reviews.csv`: Count of services reviewed or improved in the past 5 years by organization and fiscal year.
- `si_vol.csv`: Service interaction volume by service, fiscal year, and channel.
- `ss_tml_perf_vol.csv`: Timeliness performance standards by service, fiscal year, and channel.

### Quality Assurance Review Files (outputs/qa/)
- `si_qa.csv`: Full service inventory dataset with QA issues identified as separate columns. All `service_scope` included.
- `ss_qa.csv`: Full service standards dataset with QA issues identified as separate columns. All `service_scope` included.
- `si_qa_report.csv`: Prioritized issues in service inventory.
- `ss_qa_report.csv`: Prioritized issues in service standards.

### Utilities and Supporting Files (outputs/utils/)
- `dd_choices.csv`: Correspondence table between codes that appear in `ss` and `si` and their names, "dd" referring to data dictionary.
- `dd_field_names.csv`: A list of translated field names and metadata for `si` (`resource_name`=`service`) and `ss` (`resource_name`=`service_std`).
- `dd_program`: List of valid program codes and names.
- `dept.csv`: A tidy unique list of departments with their Infobase IDs.
- `drf.csv`: A flattened Departmental plans and Departmental results report with expenditure and FTE data. Based on old consolidated format. (`rbpo.csv`)
- `drf2.csv`: A flattened Departmental plans and Departmental results report with expenditure and FTE data. Based on new split FTE expenditure format. (`program_expenditure.csv`, `program_fte.csv`)
- `org_var.csv`: Duplicate-permitted list of variant department names and their IFOI ID.
- `program_list.csv`: Tidy list of programs based on `infobase_programs.csv`
- `sid_list.csv`: Unique list of service IDs with latest reporting year and department.
- `si_all.csv`: Full service inventory merging 2018–2023 datasets with the 2024 dataset. All `service_scope` included.
- `ss_all.csv`: Full service standard dataset merging 2018–2023 datasets with the 2024 dataset. All `service_scope` included.

---
## Other files
- `main.py` - Python file that orchestrates the processing pipeline.
- `requirements.txt` - Lists python dependencies.
- `config.yaml` - YAML file with structured data needed for the main script.
- `README_indicators.md` - Detailed information about datasets produced by script.

### Python script files (src/)
- `clean.py`: functions to clean and set up data
- `comp.py`: functions compare files against one another, for example for snapshots
- `export.py`: functions to export data to CSV (semi-colon delimited)
- `load.py`: functions to load csv files to dataframes and download / refresh all inputs
- `merge.py`: process to align 2018 and 2024 service inventory and service standard datasets
- `process.py`: produces summaries and indicator files (`outputs/indicators/` directory)
- `qa.py`: performs quality assurance checks and produces qa outputs (`outputs/qa/` directory)
- `qa_issues_descriptions.csv`: definitions file for qa issues
- `utils.py`: misc utility functions, produces some files for `outputs/utils/` directory

### Tests (tests/)
- `README.md`: placeholder readme documentation for tests
- `conftest.py`: configuration file for pytest
- `test_merge.py`: testing script for merge.py
- `test_outputs.py`: testing script for output files
- `generate_reference.py`: script for generating field names and types for all output files, see ref/ directory
- `reference_fields.csv`: Table of all tables, fields, and datatypes for use with test script

### Jupyter Notebooks (notebooks/)
- These notebooks are for testing and developing new features

### Github workflows (.github/workflows)
- `generate-files.yml`: Github actions script that produces releases on a given schedule or on an ad-hoc basis.


---

### Release Schedule
*Releases published only on change to underlying data*

- **Automatic**: Script is run on every push to master branch
- **On change**: Script is run daily
- **Manual**: Script can be triggered through GitHub Actions workflow

### Release Format

- **Tag**: `service_data-[YYYY-MM-DD]-[commit_hash]`
- **Name**: `Service Data Release YYYY-MM-DD (commit_hash)`
- Each release includes:
  - All individual .csv files produced by script
  - Timestamp of generation (Eastern Time)
  - Git commit hash for traceability
