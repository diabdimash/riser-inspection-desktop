# Riser inspection app

Reads the inspector's paint markings off riser joint photos, fills in the
BOX, PIN and MAIN TUBE inspection sheets, and uploads them to Merit.
Runs on your own computer and opens in the browser.

## Setting it up (once)

1. Install Python from python.org (tested with 3.13). Tick "Add python.exe
   to PATH" in the installer.
2. Install Tesseract OCR. It is required: the app uses it to turn each photo
   the right way up before reading it, and a sideways photo gets misread.
   Use the Windows installer from https://github.com/UB-Mannheim/tesseract/wiki
   and keep the default folder (`C:\Program Files\Tesseract-OCR`); the app
   finds it there. `Start.bat` and the app both warn you if it's missing.
3. Make a file called `.env` in this folder with the vision API key in it:

       ANTHROPIC_API_KEY=your-key-here

   Never share or commit this file.

## Starting it

Double-click `Start.bat`. The first time it sets itself up, which takes a
few minutes; after that it starts straight away. The app opens in the
browser (if not, go to http://localhost:7860). Keep the black window open
while you work, closing it stops the app.

Without `Start.bat`: `pip install -r requirements.txt` once, then
`python app.py`.

## The project folder

One folder per rig/project, with the config workbook and one folder per joint:

    Rig A 2026/
        _config.xlsx
        101/
            IMG_0001.jpg   (BOX)
            IMG_0002.jpg   (PIN)
            IMG_0003.jpg   (RH BOX)
            IMG_0004.jpg   (RH PIN)
        102/
        ...

`_config.xlsx` has the project details at the top (Project code, Riser
model HMF or FT-H, Client, Rig, Inspectors, Merit site id; label in column
A, value in column B) and below that a table with the headings `Short#` and
`Serial Number`: one row per joint.

The app works out which photo is which from the marking painted on the
joint, so file names don't matter. Each joint needs its four photos.

The app writes its own files into the project folder: `_output` (one
folder per joint with the sheets) and `_reports`. Don't rename these.

## Day to day

1. Paste the project folder path at the top and press **Load**.
2. If the joint folders don't exist yet: **Dashboard → Create joint
   folders**. It shows what it will make first and never touches folders
   that are already there.
3. Copy each joint's photos into its folder.
4. **Review** tab: tick the joints, **Auto-rotate selected**, flick through
   to check the photos are the right way up, then **Extract selected**.
   Joints already read only have their new photos read.
5. Check each photo's findings against the photo. Fix the text and press
   **Save**. Unsaved changes are kept if you move to another photo, but
   are lost if you close the app.
6. **Generate sheets**. If you change findings afterwards, generate
   again, otherwise the upload will refuse that joint.
7. **Upload** tab: log in to Merit, tick the joints, **Upload selected**.

The sheets are in `_output/<joint>/spreadsheets/`. Edits you make to them
in Excel are what gets uploaded.

## Creating joint folders without the app

    python make_joint_folders.py "C:\path\to\Rig A 2026\_config.xlsx"
    python make_joint_folders.py "C:\path\to\Rig A 2026\_config.xlsx" --apply

The first shows what would be created, the second creates it.

## When something goes wrong

- **A joint shows "Unfinished earlier upload".** An upload created the
  inspection in Merit but didn't finish saving it. Look the joint up in
  Merit first. Then delete `_output/<joint>/technical/MERIT_<joint>.pending.json`
  and upload again.
- **You need to upload a joint again.** Delete
  `_output/<joint>/technical/MERIT_<joint>.json`. This creates a new
  inspection in Merit, so remove the old one there.
- **"Sheets not built: 2 photos detected as BOX".** Two photos were read as
  the same type. In Review, change the type of the wrong photo (it saves
  straight away), then generate again.
- **"Sheets older than the findings".** Generate the sheets again, then
  upload.
- **Loading is slow, or some joints show as empty with a "did not answer in
  time" message.** The project is on Google Drive and Drive hasn't fetched
  those folders yet. The app stops waiting after a while instead of hanging.
  Make sure Drive is running and online, then press Refresh. For a project
  you work on a lot, right-click its folder in File Explorer and choose
  Offline access → Available offline, so Drive keeps a copy on the computer.

## Tests

    python -m pytest
