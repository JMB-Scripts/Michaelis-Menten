# Michaelis-Menten Equation Fitting Tool
It was written for University Grenoble Alpes (UGA) students for biochemistry practicals in L2, L3, and M1.

This tool allows users to input data for substrate concentration (`S0`) and observed reaction rates (`v0`) to fit the Michaelis-Menten equation. The application provides a graphical user interface to input the data and visualize the curve-fitting results easily. No need of an expansive software to make non linear regression

If you found this project useful, used it, or needed to customize it (e.g., adding more lines or columns), please let me know! 
Your feedback is essential to help me improve and continue this project. 
You can [reach out to me via email](jean-marie.bourhis@univ-grenoble-alpes.fr).

Stand-alone versions for Mac and Windows can be downloaded from the [**Releases page**](https://github.com/JMB-Scripts/Michaelis-Menten/releases/latest) (see [Download](#-download)).

You can also use new the web version (on desktop or mobile) [here](https://jmb-scripts.github.io/MM-Fit-Web/index.html)

## General Features:

1- Paste kinetic data directly from Excel.
 
2- Select substrate concentration and velocity columns.
 
3- Fit data to the Michaelis-Menten equation using nonlinear regression.
 
4- View fitted V_{\max}, K_m, and plot the fitted curve.
 
5- View Lineweaver-Burk plot and have the lienar regression
    
6- Exclude odd value from the fit for MM and LB
    
7- Clean, interactive GUI built with PyQt5.
 
8- Save plots as png,pdf.. or print them MM plot and LB plot  


## Version 6.x Major update
🔄 Version 6.8 — Latest Release

Released: December 2026
Status: Stable

## 🚀 What's New in MM-Fit v6.8

### ⚙ Settings window
The **"Set Units"** and **"Change Colors"** buttons are replaced by a single **"⚙ Settings"** button, which gathers:
* **Units** of the X ([S]0) and Y (v0) axes, as before (`_` for subscripts, `^` for superscripts).
* **Series colors:** "🎲 Random colors" draws a new palette, and every palette is kept: **◀ Previous** and **Next ▶** go back to a palette tried before. The colors are applied to the plot right away to try them; "Cancel" brings back the colors used when the window was opened.
* **Cone width:** the residual cone was fixed at ±10% of the fitted value; it can now be narrowed or widened (10% by default). The cone width is also the outlier threshold: a point outside the cone is an outlier everywhere (red circle on the residuals, red value in the printed table and in "Exclude data").
* **Red circles:** the red circles around the outliers on the residual plots can be hidden. The outliers **stay in red in the printed table** (and in "Exclude data").

The same Settings window is in the [web version](https://jmb-scripts.github.io/MM-Fit-Web/index.html) (desktop and mobile).

### 📦 Stand-alone apps built on GitHub
The Mac (`.dmg`) and Windows (`.exe`) apps are now built automatically by GitHub Actions and attached to each release (see [Download](#-download)). The first start is fast: the list of fonts of matplotlib is shipped with the app.

## What was new in MM-Fit v6.3

### ✏️ Editable Data Table
* **Manual Cell Editing:** Removed strict row-selection behavior. Users can now double-click any cell in the main table to manually edit values after pasting, allowing for quick corrections without needing to re-paste from Excel.

### 🎨 UI & Plotting Enhancements
* **"Change Colors" Button:** Added a new utility button to instantly randomly shuffle the plot colors and re-draw the graph if the initial random palette lacks desired contrast.
* **High-Contrast Randomized Palette:** Migrated from pastel colormaps to the vibrant, high-contrast `tab10` colormap. The palette is shuffled upon loading data so each dataset gets a unique, easily distinguishable set of colors.
* **Distinct Markers per Series:** Data series now cycle through distinct geometric shapes (`o`, `D`, `^`, `s`, `v`, `*`) in addition to colors. This significantly improves accessibility and clarity when multiple curves overlap.
* **Clearer Data Exclusion:** Excluded data points are strictly hardcoded to use a faded cross marker (`x`). This makes it instantly obvious which points are ignored by the fit across all plots (Michaelis-Menten, Residuals, and Lineweaver-Burk).
* **Exclusion Window Grid & Numbering:** Overhauled the Exclusion GUI. It now includes a dedicated row numbering column (`#`) on the far left and features a thin grey CSS grid, making it much easier to align checkboxes with data points in large datasets.

### 🛡️ Data Validation & Safety
* **Smart Paste Pre-scanning:** The clipboard paste method now pre-scans data before wiping the existing table to catch common pedagogical errors:
  * **Missing Blank Check:** Prompts the user with a Yes/No warning if the `[S]0` column does not contain a `0.0` value.
  * **Sorting Check:** Prompts the user with a Yes/No warning if the `[S]0` values are not strictly increasing. 
  * *Note: Both prompts allow the user to abort the paste safely without losing their current session.*
### 🎓 Pedagogical "How-To-Fit" Simulation
* **Interactive Regression Guide:** Added the **How-To-Fit** feature, an interactive educational window designed to help students and users visualize how optimization algorithms iteratively minimize global error ($\Sigma$ Squared Error) to find optimal $V_{max}$ and $K_m$ parameters.
* **Step-by-Step Controls & Export:** Features full playback controls (Play, Pause, and manual stepping), customizable initial starting parameters, real-time convergence tracking.

<img width="656" height="420" alt="MM_Fit_Animation" src="https://github.com/user-attachments/assets/0f830049-ad7c-4357-8ac2-6c9a99c6ba6d" />




### 🐛 Bug Fixes
* **LB Plot Auto-Scaling Fix:** Restored missing data aggregation loops in the Lineweaver-Burk window, fixing an issue where axes failed to auto-scale correctly.
 
## Dependencies:

The following Python libraries are required (exact versions in `requirements.txt`):
	•	PyQt5
	•	numpy
	•	matplotlib
	•	scipy
 
## Installation from the script:

Ensure you have Python (3.10 to 3.13) installed on your system.

The simplest way is [uv](https://docs.astral.sh/uv/): one command creates a clean environment and runs the script, nothing to install or activate:

```bash
uv run --no-project --python 3.13 --with-requirements requirements.txt python MM-fit-v6.8.py
```

Or with `pip`:

```bash
# Create and activate a virtual environment (optional but recommended)
python -m venv mmfit-env
source mmfit-env/bin/activate
# On Windows use: mmfit-env\Scripts\activate
pip install -r requirements.txt
```
or 
```bash
conda create -n mmfit-env python=3.12
conda activate mmfit-env
conda install pyqt5 numpy matplotlib scipy
```
# Run the script:
```bash
python MM-fit-v6.8.py
```
## Video tutorial:

https://github.com/user-attachments/assets/711b63c7-8805-4179-b599-67a5e412c16f

## Usage:

1. If python is present on your system then run the script:

```bash
python MM-Fit-v6.x.py
```

or use the stand-alone for Window, Mac.app, or Linux (link below)
double click on the file:

MM-fit.exe

2. A window will popup (beware first start is ver very long 40-45 sec):

<img width="1312" height="840" alt="image" src="https://github.com/user-attachments/assets/e5399fe8-e584-432b-a977-c90a83b471b0" />


4. Copy cells in Excel (make sure that values are in scientific format)

<img width="305" height="285" alt="image" src="https://github.com/user-attachments/assets/7dee89df-d6ef-40aa-b69a-305efa6a66e2" />


5. Then on the GUI click on "1- Paste from Excel". Data will appear in the left panel
   
<img width="1312" height="840" alt="image" src="https://github.com/user-attachments/assets/5969a39f-c3e6-4206-ac6b-572d5274e267" />


4. Click on "2- MM-Fit" to fit the Michaelis-Menten equation and visualize the results.

Micahelis Menten representation with the fit (Km and error, Vmax and error, and R^2) :

<img width="1312" height="840" alt="image" src="https://github.com/user-attachments/assets/822fb31a-e628-47ad-9a6e-a7e10128c1a7" />


At the bottom of the plot you can see residuals (Exp values - Fit values) with a color cone for values at ± 10% from the fit value (the width of the cone can be changed in "⚙ Settings"). Points outside the cone are circled in red (the circles can be hidden in "⚙ Settings"). 

5. Click LB plot to draw Lineweaver and Burk Plot to get the plot :

<img width="912" height="840" alt="image" src="https://github.com/user-attachments/assets/7b1f0d9b-0410-4654-8b97-4cac3123117b" />

Check on Display linear fit to get values from the linear regression

<img width="912" height="840" alt="image" src="https://github.com/user-attachments/assets/ef4039d6-35c6-49eb-ab16-dadb271f24da" />

Note with the v5.0 you can change the X and Y scale using X or Y max and min box.

You can click on print to print or save as PDF

Close the LB plot window to get back to the GUI 

6. Click on "4- Exclude data" to exclude some value to improve the fit for one or several series. 

<img width="1195" height="722" alt="image" src="https://github.com/user-attachments/assets/7ec6638a-8c05-4ecc-a61b-aabefbd05403" />



   Check the values that seem a bit odd to exclude them for the MM fit and Lineweaver and Burk Plot:
   
   Then click on "Apply and Refit", the new fit appears without the exclude values. 
   Note that exclude values appears as crosses on the plot 

   MM-plot
   
<img width="1312" height="840" alt="image" src="https://github.com/user-attachments/assets/67b8c7ba-b231-4604-80c9-583a0ee61bcf" />



   Or LB plot 

<img width="912" height="840" alt="image" src="https://github.com/user-attachments/assets/ebe6701f-e620-46b8-82b0-afc3e64d840b" />


7. Click on "Reset " to clear all the fields and reset checked checboxes, and start over.
   
9. Click on "Quit" to quit  

## Notes:
1. Ensure all values are valid and in the correct format like 12E03  (for 12000 e.g., scientific notation) before fitting. 
2. In principle, it should accept numbers with commas or dots i.e. 1,2E-03 or 1.2E-03.
3. If copying from Excel, ensure the data is in two columns with the substrate concentration in the first column and the observed reaction rate in the second.
4. **Building the stand-alone app** (for developers): `MM-Fit.spec` builds the app with PyInstaller, on macOS and on Windows. With [uv](https://docs.astral.sh/uv/), one command creates a clean environment and builds:

   ```bash
   uv run --no-project --python 3.13 --with-requirements requirements.txt --with pyinstaller==6.16.0 --with pillow pyinstaller --noconfirm MM-Fit.spec
   ```

   The result is in `dist/`: `MM-Fit.app` on macOS; on Windows `MM-Fit.exe` (a single file) and the `MM-Fit` folder (starts faster, to be zipped).
   GitHub Actions (`.github/workflows/build.yml`) runs the same command on macOS and Windows: pushing a tag such as `v6.8` builds both apps and attaches them to the release.
   
## 📥 Download

**Version 6.8**: download the latest version from the [**Releases page**](https://github.com/JMB-Scripts/Michaelis-Menten/releases/latest). Nothing to install, no administrator rights needed.

- **Mac** (Apple Silicon, M1 and later): `MM-Fit-…-macOS.dmg`. Open it and drag MM-Fit into Applications (or any folder).
- **Windows** (64-bit): `MM-Fit-…-Windows.exe`, a single file that runs as it is. If it is slow to start or blocked by an antivirus, use `MM-Fit-…-Windows.zip` instead: unzip it and run `MM-Fit.exe` in the folder.
- **Linux**: use the Python script (see Installation), or the [web version](https://jmb-scripts.github.io/MM-Fit-Web/index.html).

**First start.** The apps are not signed (I'm not an official developer), so the system asks for a confirmation once:

- **Mac**: if macOS says the app cannot be opened, go to System Settings > Privacy & Security, scroll down to the Security section and click "Open Anyway".
- **Windows**: if a blue window says "Windows protected your PC", click "More info", then "Run anyway".

**Previous versions** (v6.3 and before): [Mac](https://cloud.univ-grenoble-alpes.fr/s/bgsGDbjHcMdR3fS), [Windows](https://cloud.univ-grenoble-alpes.fr/s/H2GMHR3yLCHNzKY), [Linux (5.0)](https://cloud.univ-grenoble-alpes.fr/s/cdAbePCEzCoDzrF).

Don't hesitate to reach me if you need help setting it up  [reach out to me via email](jean-marie.bourhis@univ-grenoble-alpes.fr).
