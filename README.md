# Riser inspection app

Reads the paint markings off riser joint photos, fills in the BOX, PIN and
MAIN TUBE inspection sheets, and uploads them to Merit. It runs on your own
computer and opens in the browser.

## Setting it up

You only do this once per computer.

1. Install Python from python.org (we use 3.13). Tick "Add python.exe to
   PATH" in the installer.
2. Install Tesseract OCR. The app needs it to turn photos the right way up
   before reading them; without it sideways photos get misread.
   Easiest is to run this in PowerShell:

       winget install -e --id UB-Mannheim.TesseractOCR

   Or download the 64-bit installer from
   https://github.com/UB-Mannheim/tesseract/wiki and keep the default folder
   (`C:\Program Files\Tesseract-OCR`). The app finds it there.
3. Put a file called `.env` in the app folder with the vision API key:

       ANTHROPIC_API_KEY=your-key-here

   Ask whoever manages the app for the key. Don't share this file, email it
   or put it on GitHub (it's already excluded from git).

## Starting and stopping

Double-click `Start.bat`. The first time it installs what the app needs,
which takes a few minutes. After that it starts straight away and opens in
the browser (if it doesn't, go to http://localhost:7860).

Leave the black window open while you work. Closing it stops the app.

If Tesseract or the `.env` file is missing, Start.bat tells you before the
app starts.

## Project folder

Each rig/project has one folder. In it goes a config workbook and one
folder per joint with that joint's photos:

    Rig A 2026/
        _config.xlsx
        101/
            P4270001.JPG
            P4270002.JPG
            ...
        102/
        ...

The folder can be on Google Drive. If it is, right-click it and choose
Offline access > Available offline, otherwise loading is slow.

### The config workbook (_config.xlsx)

At the top, label in column A, value in column B:

| Label         | Example         |
|---------------|-----------------|
| Project code  | 022-026-ABC     |
| Riser model   | HMF or FT-H     |
| Client        | Client name     |
| Rig           | Rig name        |
| Inspectors    | DA, ES          |
| Merit site id | from Merit      |

Below that, a table with the headings `Short#` and `Serial Number`, one row
per joint. The joint folders are named after the Short# column, exactly as
written there. Riser model decides which sheet templates and notation rules
are used, so get it right before reading any photos.

### Photos

Each joint needs four photos: BOX, PIN, RH BOX and RH PIN. File names don't
matter, the app reads the type from the marking painted on the joint. The
inspector signs with INSP- and their initials (INSP-DA), which the app
looks up in the inspector list below.

## Day to day

1. Paste the project folder path at the top and press **Load**.
2. New project? **Dashboard > Create joint folders** makes a folder for
   every joint in the config. It shows you the list first and never touches
   folders that are already there.
3. Copy each joint's photos into its folder.
4. **Review** tab: tick the joints, press **Auto-rotate selected**, check
   the photos are the right way up (fix any with the rotate buttons), then
   **Extract selected**. Joints that were already read only get their new
   photos read.
5. Go through each photo's findings and compare them with the photo. Fix
   the text where it's wrong and press **Save**.
6. **Generate sheets**. If you change findings afterwards, generate again,
   otherwise the upload refuses that joint.
7. **Upload** tab: log in with your Merit account, tick the joints and press
   **Upload selected**.

The sheets end up in `_output/<joint>/spreadsheets/` inside the project
folder. If you edit a sheet in Excel, your edits are what gets uploaded.

Other tabs:

- **Dashboard**: where every joint is at. Export CSV gives you the list.
- **Reports**: condition 4 and 5 findings across the project, and the daily
  Excel report (saved in the project's `_reports` folder).
- **Single Photo**: read one photo or one joint without loading a project.
  Handy for checking a photo quickly.

## Merit

There is no test version of Merit. Every upload creates a real inspection
the client can see, so only upload joints you've checked.

The app won't upload the same joint twice. If you really need to:

- Delete `_output/<joint>/technical/MERIT_<joint>.json` and upload again.
  This creates a new inspection, so remove the old one in Merit.
- If a joint shows "Unfinished earlier upload", an upload created the
  inspection in Merit but didn't finish. Check it in Merit first, then
  delete `_output/<joint>/technical/MERIT_<joint>.pending.json` and upload
  again.

## Inspector list

Signatures are matched against `lib/inspectors.json`. A signature that
isn't in the list shows a warning on the photo. To add someone, open the
file in a text editor and add a line with their initials and full name:

    {
      "DA": {"name": "Di Abdimash", "active": true},
      "ES": {"name": "Eduardo Henrique Goncalves Dos Santos", "active": true},
      "JD": {"name": "John Doe", "active": true}
    }

- Initials in capitals, exactly as they paint them after INSP-.
- Every line except the last needs a comma at the end.
- When someone leaves, set `"active": false` instead of deleting them, so
  their old signatures still show their name.
- Restart the app after editing.

If you use git, commit the change so everyone gets it.

## When something goes wrong

- **"Sheets not built: 2 photos detected as BOX"**: two photos were read as
  the same type. In Review, change the type of the wrong photo (it saves
  straight away) and generate again.
- **"Sheets older than the findings"**: generate the sheets again, then
  upload.
- **Loading is slow, or some joints show as empty with a "did not answer in
  time" message**: Google Drive hasn't fetched those folders yet. Make sure
  Drive is running and the folder is available offline, then press Refresh.
- **Photos are sideways**: check Tesseract is installed (step 2 of setup)
  and restart the app. You can always turn a photo with the rotate buttons
  in Review.
- **"No vision API key is set"**: the `.env` file is missing or the key
  line is wrong.

## Updating the app

Get the latest version from GitHub (`git pull`, or download it again and
keep your `.env`). Start.bat installs any new packages on the next start.

## For developers

- Package versions are pinned in `requirements.txt`. Change one at a time
  and run the tests.
- Tests: `.venv\Scripts\python.exe -m pytest`
- `make_joint_folders.py "path\to\_config.xlsx"` does the same as the
  Create joint folders button from the command line (add `--apply` to
  actually create them).
- `lib/ui/ARCHITECTURE.md` has a map of the UI code.
