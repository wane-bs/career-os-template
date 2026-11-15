# PUBLISH GUIDE: HOW TO FORK & LAUNCH YOUR OWN CAREEROS REPOSITORY (v2.0)

This guide walks you through extracting, bootstrapping, and publishing this template as your own independent GitHub repository.

---

## Step 1: Copy Template to a Fresh Working Directory

From the root of this project, copy the template files to an independent directory on your local machine:

```bash
# Example on Linux/macOS
cp -r templates/career-os-template ~/my-career-os
cd ~/my-career-os
```

---

## Step 2: One-Click Bootstrapping (`scripts/bootstrap.py`)

In Architecture v2.0, you don't need to manually rename 14 `.template.*` files or run regex search-and-replace by hand. Use the built-in bootstrap script:

```bash
# Run one-click bootstrap with your personal details
python3 scripts/bootstrap.py \
  --name "Jane Doe" \
  --email "jane.doe@alumni.edu" \
  --phone "(+1) 555-0199" \
  --location "New York, NY, USA" \
  --role "Quantitative Analyst" \
  --university "Columbia University" \
  --gpa "3.85 / 4.0"
```

The script automatically:
1. Instantiates all `*.template.*` files into production `*.md` and `*.tex` files.
2. Replaces all placeholder tokens across metadata, curriculum vitae, and documentation.
3. Automatically runs `validate_ssot.py` and `validate_cv_rules.py` to ensure zero broken rules.

*(Optional: Run with `--dry-run` first to preview the file transformations without writing).*

---

## Step 3: Install Local Dependencies

Ensure your environment has TeX Live and Python installed:

```bash
# Ubuntu / Debian
sudo apt-get update
sudo apt-get install -y texlive-latex-base texlive-latex-extra texlive-fonts-recommended poppler-utils python3

# macOS (Homebrew)
brew install --cask mactex-no-gui
brew install poppler python3

# Windows
# Install MiKTeX or TeX Live for Windows, Python 3.10+, and Poppler for Windows.
```

---

## Step 4: Run Initial Validation & Compilation

Run the local sentinels to verify that your data is consistent and compiles cleanly:

```bash
# 1. Audit SSOT integrity & numerical veracity
python3 scripts/validate_ssot.py

# 2. Check CV structural rules & ATS lexical overlap
python3 scripts/validate_cv_rules.py

# 3. Compile Master Resume (Harvard 1-Page Certified)
python3 scripts/compile_cv.py Harvard_Master_Resume.tex
```

---

## Step 5: Zero-Leakage Pre-Flight Audit & GitHub Push

Before publishing your repository, execute the complete suite of deterministic sentinels to guarantee zero personal secret leakage, syntax compliance, and Harvard 1-page strictness:

```bash
# 1. Run all automated sentinels
python3 scripts/validate_ssot.py
python3 scripts/validate_cv_rules.py
python3 scripts/tailor_pipeline.py --self-test
python3 scripts/react_update_engine.py --self-test
```

### 4-Step Standardized Commit & Push Command Sequence:

```bash
# 1. Initialize git repository
git init
git branch -M main

# 2. Stage and commit all files
git add .
git commit -m "feat: CareerOS Architecture v2.0 - DSPy ReAct Engine, Canned Responses & CI/CD"

# 3. Create canonical version tag
git tag -a v2.0.0 -m "Release CareerOS v2.0.0 (DSPy Program-Centric)"

# 4. Link remote and push with tags
git remote add origin https://github.com/YOUR_ACCOUNT/career-os.git
git push -u origin main --tags
```

Now your GitHub Actions CI (`.github/workflows/ci.yml`) will automatically run all automated Sentinels on every pull request and push!
