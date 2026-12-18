"""Streamlit front end. The backend is RFP_Template_file_creation_for_VDO.ipynb: the app fills its input variables from the form,
executes the notebook, and returns the output folder as a zip.   Run:  streamlit run app.py"""
import io, re, shutil, tempfile, zipfile
from pathlib import Path
import nbformat
import pandas as pd
import streamlit as st
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError

NOTEBOOK = Path(__file__).parent / "RFP_Template_file_creation_for_VDO.ipynb"


def run_notebook(params):
    """Set the notebook's input variables to `params`, execute it, return (log text, error text or None)."""
    nb = nbformat.read(NOTEBOOK, as_version=4)
    nb.cells = [c for c in nb.cells if "skip-in-app" not in c.metadata.get("tags", [])]   # skip the !pip cell
    left = set(params)
    for c in nb.cells:
        if c.cell_type != "code": continue
        lines = c.source.splitlines()
        for i, l in enumerate(lines):
            m = re.match(r"(\w+)(\s*)=(?!=)", l)
            if m and m.group(1) in params:
                comment = l.split("  # ", 1)[1] if "  # " in l else ""
                lines[i] = f"{m.group(1)} = {params[m.group(1)]!r}" + (f"   # {comment}" if comment else "")
                left.discard(m.group(1))
        c.source = "\n".join(lines)
    assert not left, f"input variables not found in the notebook: {left}"
    err = None
    try:
        NotebookClient(nb, timeout=3600, kernel_name="python3").execute()
    except CellExecutionError as e:
        err = re.sub(r"\x1b\[[0-9;]*m", "", str(e))
    log = "\n".join(o.text for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if o.output_type == "stream")
    return log, err


st.set_page_config(page_title="VDO upload files", layout="wide")
st.title("VDO upload files from a QA pass file")
st.caption("Runs the notebook behind the scenes: QA pass file + VDO dump -> soft delete, corrections, additions and URL upload files.")

with st.sidebar:
    st.header("Inputs")
    qa_file = st.file_uploader("QA pass workbook (.xlsx, sheet QA_PASS)", type=["xlsx"])
    folder = st.text_input("Output folder name", value=Path(qa_file.name).stem if qa_file else "", help="Name of the folder (and zip) holding all output files")
    email = st.text_input("Your MSCI e-mail (updated_by / created_by)", placeholder="first.last@msci.com")
    vendor = st.text_input("Vendor name for issuers with no assets in the dump", help="Only needed if some issuers have no assets in the dump")
    st.divider()
    src = st.radio("Existing VDO dump", ["Query BigQuery", "Upload a dump (.xlsx)"])
    if src == "Query BigQuery":
        ids_file = st.file_uploader("Issuer IDs (.txt / .csv / .xlsx, IDs start with IID)", type=["txt", "csv", "xlsx", "xls"])
        cred = st.file_uploader("Service-account credentials JSON", type=["json"],
                                help="Used for this run only and then deleted. Leave empty to use GOOGLE_APPLICATION_CREDENTIALS on the server.")
    else:
        dump_file = st.file_uploader("VDO dump (.xlsx)", type=["xlsx"])
    run = st.button("Run", type="primary", use_container_width=True)

if run:
    try:
        if not qa_file: raise ValueError("Upload the QA pass workbook.")
        if not folder.strip(): raise ValueError("Enter an output folder name.")
        if not email.strip().endswith("@msci.com"): raise ValueError("Enter your @msci.com e-mail.")
        work = Path(tempfile.mkdtemp(prefix="vdo_"))
        (work / "in").mkdir()
        (work / "in" / qa_file.name).write_bytes(qa_file.getvalue())
        params = dict(in_path=str(work / "in"), in_file_name=Path(qa_file.name).stem, out_path=str(work / "out"), in_folder_name=folder.strip(),
                      email=email.strip(), new_vendor_name=vendor.strip() or None, dump_path=str(work / "dump"))
        if src == "Query BigQuery":
            if not ids_file: raise ValueError("Upload the issuer IDs file.")
            (work / ids_file.name).write_bytes(ids_file.getvalue())
            params.update(ids_path=str(work / ids_file.name), dump_file=None, cred_json="ADC")
            if cred:
                (work / "cred.json").write_bytes(cred.getvalue())
                params["cred_json"] = str(work / "cred.json")
        else:
            if not dump_file: raise ValueError("Upload the VDO dump.")
            (work / "dump_in.xlsx").write_bytes(dump_file.getvalue())
            params.update(ids_path=None, dump_file=str(work / "dump_in.xlsx"), cred_json="")
        with st.spinner("Running the notebook..."):
            log, err = run_notebook(params)
        (work / "cred.json").unlink(missing_ok=True)                       # never keep the key
        if err and "NEED_VENDOR_NAME" in err:
            st.warning("Some issuers have no assets in the dump: " + re.findall(r"ValueError: NEED_VENDOR_NAME ([^\n]*)", err)[-1]
                       + ". Enter the vendor name in the sidebar and run again.")
        elif err:
            st.error("The notebook stopped with an error:"); st.code(err[-3000:])
            st.session_state.pop("out", None)
        else:
            st.session_state.update(out=str(work / "out" / folder.strip()), log=log)
    except Exception as e:
        st.error(f"{type(e).__name__}: {e}")

if "out" in st.session_state:
    out = Path(st.session_state["out"])
    files = sorted(out.glob("*.xlsx"))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files: z.write(f, f"{out.name}/{f.name}")
    st.download_button(f"Download {out.name}.zip ({len(files)} files)", buf.getvalue(), f"{out.name}.zip", type="primary")
    tabs = st.tabs(["Log"] + [f.name for f in files])
    tabs[0].code(st.session_state["log"])
    for t, f in zip(tabs[1:], files):
        with t: st.dataframe(pd.read_excel(f))
