# VDO upload files

Streamlit UI whose backend is the notebook `RFP_Template_file_creation_for_VDO.ipynb`.
You fill the inputs in the form; the app sets the notebook's input variables, executes it, and returns the output folder
(`soft_delete.xlsx`, `site_data_corrections.xlsx`, `<vendor>_additions.xlsx`, `<vendor>_url_upload.xlsx`) as one zip.

## Run
```
pip install -r requirements.txt
streamlit run app.py
```

## Inputs (all in the sidebar)
QA pass workbook, output folder name, MSCI e-mail, vendor name (only needed when issuers have no assets in the dump),
and the dump: either query BigQuery (issuer-ID file + credentials JSON) or upload an existing dump `.xlsx`.

## Notes
- The notebook is the single source of truth: change logic there, the app picks it up. It also runs on its own (DSP / Jupyter);
  the input variables are in its "User inputs" cell. The cell tagged `skip-in-app` (the `pip install`) is skipped by the app.
- Credentials: uploaded JSON is written to a temp folder for the run and deleted. Otherwise set `GOOGLE_APPLICATION_CREDENTIALS`.
  Never commit a key (`*.json` is in `.gitignore`).
- Clear notebook outputs before committing (`jupyter nbconvert --clear-output --inplace RFP_Template_file_creation_for_VDO.ipynb`).
- The app must run where BigQuery `Postgres-Prod` is reachable (VPN / DSP / internal host). Use "Upload a dump" otherwise.
