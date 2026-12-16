import logging
import sys
import time
import argparse
import os
import yaml
from pathlib import Path

from src.load import download_csv_files, download_json_files, clean_out_input_directory, run_script_check
from src.merge import merge_si, merge_ss
from src.process import process_files
from src.qa import qa_check
from src.utils import copy_org_var, build_data_dictionary
from src.comp import build_compare_file


def get_config():
    """References YAML config file containing input/output directories, urls, snapshot dates"""
    base_dir = Path(__file__).parent

    # open YAML file from root folder
    with open(base_dir / "config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    # Default arrangement of directories
    input_dir = base_dir / "inputs"
    output_dir = base_dir / "outputs"
    
    # Sub-directories must be appended
    indicators_dir = "indicators"
    utils_dir = "utils"
    qa_dir = "qa"

    # List of valid snapshots to run
    snapshots_list = config["snapshots_list"]

    # List of relevant fiscal years for quality assurance checks
    fiscal_years = config["fiscal_years"]

    # Paths to tables that must change in order to run the script
    # Create a three-element list for every item in the config file under run_flag_paths, including the name, local path, and service data repo url.
    run_flag_paths = [
        [
            item["name"],
            base_dir / item["local_path"],
            item["url"],
        ]
        for item in config["run_flag_paths"]
    ]

    # Links to data for download
    csv_urls = config["csv_urls"]
    json_urls = config["json_urls"]
    # No longer required links for program_urls - keep for reference
    # program_urls_en = config["program_urls_en"]
    # program_urls_fr = config["program_urls_fr"]
    # program_urls_enfr = config["program_urls_enfr"]

    # Recurring column lists
    APP_COLS = config["APP_COLS"]
    OIP_COLS = config["OIP_COLS"]
  
    return {
        "snapshots_list":snapshots_list,
        "input_dir": input_dir,
        "output_dir": output_dir,
        "indicators_dir": indicators_dir,
        "utils_dir": utils_dir,
        "qa_dir": qa_dir,
        "csv_urls": csv_urls,
        "json_urls": json_urls,
        # "program_csv_urls_en": program_urls_en,
        # "program_csv_urls_fr": program_urls_fr,
        # "program_csv_urls_enfr": program_urls_enfr,
        "app_cols": APP_COLS,
        "oip_cols": OIP_COLS,
        "run_flag_paths": run_flag_paths,
        "fiscal_years": fiscal_years
    }

def setup_logging():
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    # one date format used everywhere
    datefmt = "%Y-%m-%d %H:%M:%S"

    # different message layouts
    fmt_simple  = "%(asctime)s [%(levelname)s] %(message)s"
    fmt_verbose   = "%(asctime)s [%(levelname)s] %(name)s:%(funcName)s:%(lineno)d - %(message)s"

    # define each formatter
    f_simple = logging.Formatter(fmt_simple, datefmt=datefmt)
    f_verbose  = logging.Formatter(fmt_verbose,  datefmt=datefmt)
    
    # console shows INFO and above, simple format
    h_console = logging.StreamHandler()
    h_console.setLevel(logging.INFO)
    h_console.setFormatter(f_simple)

    # Create debug log file
    debug_log_filename = "outputs/debug.log"
    os.makedirs(os.path.dirname(debug_log_filename), exist_ok=True)
    
    # debug file gets EVERYTHING with the verbose format
    h_debug = logging.FileHandler(debug_log_filename, mode="w", encoding="utf-8", delay=True)
    h_debug.setLevel(logging.DEBUG)
    h_debug.setFormatter(f_verbose)

    # Create error log file
    error_log_filename = "outputs/errors.log"
    os.makedirs(os.path.dirname(error_log_filename), exist_ok=True)

    # errors file gets ERROR and above with verbose format
    h_errors = logging.FileHandler(error_log_filename, mode="w", encoding="utf-8", delay=True)
    h_errors.setLevel(logging.ERROR)
    h_errors.setFormatter(f_verbose)

    if root.hasHandlers():
        root.handlers.clear()
    root.addHandler(h_console)
    root.addHandler(h_debug)
    root.addHandler(h_errors)

    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)

def main():
    """Process service data and generate outputs."""
    # Argument parsing
    parser = argparse.ArgumentParser(description="Process service data and generate outputs.")
    parser.add_argument("--local", action="store_true", help="Use local inputs without downloading new ones.")
    parser.add_argument("--live", action="store_true", help="Run process without snapshot updates.")
    parser.add_argument("--download", action="store_true", help="Download the input data without running the processing script.")
    # parser.add_argument("--forcepublish", action="store_true", help="Script will generate publish.flag without comparing datasets")
    parser.add_argument("--forcerun", action="store_true", help="Script will run without comparing datasets")
    args = parser.parse_args()

    # Set up logging
    setup_logging()
    logger = logging.getLogger(__name__)

    # Define config dictionary
    config = get_config()

    try:
        # Track total time
        start_time = time.perf_counter()
        logger.info("Starting data processing")

        # Download and process raw data
        if not args.local: # If the "local" option was passed, do not download these files
            logger.info("Removing existing input files...")
            clean_out_input_directory(config)

            logger.info("Downloading raw data...")
            download_csv_files(config)
            download_json_files(config)
            # download_program_csv_files(config)

        # Check if the inputs have changed to decide if a run and publication is necessary
        if args.forcerun or run_script_check(config):
            logger.info('Running script and will publish new release...')
            flag_path = Path.cwd() / "publish.flag"
            flag_path.write_text("Ok to publish", encoding="utf-8")
            
            # Merge historical data
            if not args.download: # If the "download" option was passed, do not run the process
                try:
                    logger.info("Merging historical data...")
                    si = merge_si(config)
                    ss = merge_ss(config)
                except:
                    logger.error("Merging historical data failed", exc_info=True)
                    sys.exit(1)

                # Generate processed files
                logger.info("Generating processed files...")
                si_ss_dict = process_files(si, ss, config)
                
                # Run QA checks
                logger.info("Running QA checks...")
                qa_check(si, ss, config)
                
                # Copying files from raw to utils
                logger.info("Copying files from input to utils...")
                # build_ifoi(config)
                copy_org_var(config)
                build_data_dictionary(config)
                
                # Run snapshots unless "live" arg was passed
                if not args.live: # if the "live" option was passed, don't run the snapshots
                    snapshots_list = config['snapshots_list']
                    for snapshot in snapshots_list:
                        # Merge historical snapshot data
                        logger.info("Processing snapshots: %s", snapshot)
                        try:
                            logger.info("Merging historical data for snapshots...")
                            si_snap = merge_si(config, snapshot)
                            ss_snap = merge_ss(config, snapshot)
                        except:
                            logger.error("Merging historical data for snapshots failed", exc_info=True)
                            sys.exit(1)
                        
                        # Generate processed files 
                        logger.info("Generating processed snapshot files...")
                        si_ss_snap_dict = process_files(si_snap, ss_snap, config, snapshot)

                        # Compare snapshots to live data
                        try:
                            logger.info("Comparing snapshot to live data...")
                            si_compare_dict = {
                                'df_base': si_ss_snap_dict['si'],
                                'df_comp': si_ss_dict['si'],
                                'base_name': f"{snapshot}_si",
                                'comp_name':"si",
                                'key_name':"fy_org_id_service_id",
                                'file_name':"si_comparison"
                            }
                            build_compare_file(si_compare_dict, config, snapshot)

                            ss_compare_dict = {
                                'df_base': si_ss_snap_dict['ss'],
                                'df_comp': si_ss_dict['ss'],
                                'base_name': f"{snapshot}_ss",
                                'comp_name':"ss",
                                'key_name':"fy_org_id_service_id_std_id",
                                'file_name':"ss_comparison"
                            }
                            build_compare_file(ss_compare_dict, config, snapshot)
                        except:
                            logger.error("Comparing snapshot to live data failed", exc_info=True)
                
        # Log completion time
        elapsed_time = time.perf_counter() - start_time
        logger.info(f"Processing completed in {elapsed_time:.2f} seconds")

    except Exception as e:
        logger.error("Error: %s", e, exc_info=True)

if __name__ == "__main__":
    main()
