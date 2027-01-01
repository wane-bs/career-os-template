# PUBLISH GUIDE: HOW TO FORK & LAUNCH YOUR OWN CAREEROS REPOSITORY (v2.2.3)

> 🌐 **Language**: **English** | [Tiếng Việt](docs/vi/PUBLISH_GUIDE.md)
> **Navigation**: [← README](README.md) • [Docs Hub](docs/README.md) • [System Guide](docs/SYSTEM_GUIDE.md) • [PDK Guide](docs/PDK_DEVELOPER_GUIDE.md) • [v2.2 Release Notes](docs/RELEASE_NOTES_v2.2.md)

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

In Architecture v2.2, you don't need to manually rename 14 `.template.*` files or run regex search-and-replace by hand. Use the built-in bootstrap script:

```bash
# Run one-click bootstrap with your personal details
python3 scripts/bootstrap.py \
  --name "Jane Doe" \
  --email "jane.doe@example.com" \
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
# Install MiKTeX or TeX Live for Windows, Python 3.11+, and Poppler for Windows.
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
python3 scripts/compile_cv.py Harvard_Master_Resume.template.tex
# (Or post-bootstrap: python3 scripts/compile_cv.py Harvard_Master_Resume.tex)
```

---

## Step 5: Zero-Leakage Pre-Flight Audit & GitHub Push

Before publishing your repository, execute the complete suite of deterministic sentinels and the 175-test suite to guarantee zero personal secret leakage, syntax compliance, and Harvard 1-page strictness:

```bash
# 1. Run all automated sentinels
python3 scripts/validate_ssot.py
python3 scripts/validate_cv_rules.py
python3 scripts/tailor_pipeline.py --self-test
python3 scripts/react_update_engine.py --self-test

# 2. Run full 175-test suite & security leakage sentinel
python3 -m unittest discover tests/ -v
python3 -m unittest tests/test_security_leakage.py -v

# 3. Verify launcher smoke test & PDK info
python3 launcher.py --smoke-test
python3 launcher.py --pdk info
python3 launcher.py --pdk list
```

### 4-Step Standardized Commit & Push Command Sequence:

```bash
# 1. Initialize git repository
git init
git branch -M main

# 2. Stage and commit all files
git add .
git commit -m "feat: CareerOS Architecture v2.2.3 - Multi-Mode Launcher, Packaging CI/CD, Stage Tokens, Campaign Analytics & UI"

# 3. Create canonical version tag
git tag -a v2.2.3 -m "Release CareerOS v2.2.3 (Standalone Desktop, FastMCP & Security Hardened Release)"

# 4. Link remote and push with tags
git remote add origin https://github.com/YOUR_ACCOUNT/career-os.git
git push -u origin main --tags
```

Now your GitHub Actions CI (`.github/workflows/ci.yml`) will automatically run all automated Sentinels and tests on every pull request and push!

---

## Step 6: Automated Cross-Platform Release Pipeline (v2.2.3)

CareerOS includes an automated multi-platform release pipeline (`.github/workflows/release.yml`) triggered on any tag starting with `v*` (or manually via `workflow_dispatch`).

### What the Release Pipeline Produces:
1. **Pre-Release Audit**: Runs all 175 unit tests, SSOT sentinels, and Gitleaks scans.
2. **Multi-Platform Build Matrix**:
   - **Windows**: Compiles `CareerOS-Setup.exe` (Inno Setup GUI installer) and `CareerOS-Windows-Portable.zip`.
   - **Linux**: Compiles `CareerOS-Linux-x64.tar.gz`.
   - **macOS**: Compiles `CareerOS-macOS.zip`.
3. **Packaging Smoke Test**: Automatically verifies each binary using `--smoke-test` (confirming `CAREER_OS_SMOKE_TEST_OK`).
4. **Zero-Leakage Guarantee**: Strictly verifies zero `.env` or secret leakage in output packages.
5. **Release Assets & Checksums**: Attaches all installers and a consolidated `SHA256SUMS.txt` to the GitHub Release.

---

## 🚀 End-User Setup & Daily Usage Guide

If you are an End-User running the pre-compiled binary without developing source code:

### 1. Download & Launch Standalone Binary
- Download the installer or archive for your operating system from GitHub Releases.
- **Windows**: Run `CareerOS-Setup.exe` (or unpack `CareerOS-Windows-Portable.zip` and launch `CareerOS.exe`).
- **Linux**: Unpack `tar -xzf CareerOS-Linux-x64.tar.gz` and run `./CareerOS/CareerOS`.
- **macOS**: Unpack `CareerOS-macOS.zip` and run `./CareerOS/CareerOS`.

### 2. Handling Operating System Security Warnings (Unsigned Binary)
CareerOS is an open-source project and standalone executables are not signed with a commercial code-signing certificate. When your OS displays a first-run warning:
- **Windows (Microsoft Defender SmartScreen)**: On *"Windows protected your PC"*, click **More info** $\rightarrow$ **Run anyway**.
- **macOS (Apple Gatekeeper)**: If blocked as an unidentified developer, open **System Settings $\rightarrow$ Privacy & Security $\rightarrow$ Open Anyway**, or run:
  ```bash
  xattr -cr /path/to/CareerOS
  ```
- **Linux**: Grant executable permission before launching: `chmod +x CareerOS`.
- **Integrity Verification (`SHA256SUMS.txt`)**: Verify the SHA-256 hash shipped with every release:
  - Linux: `sha256sum -c SHA256SUMS.txt`
  - macOS: `shasum -a 256 -c SHA256SUMS.txt`
  - Windows: `Get-FileHash CareerOS-Setup.exe -Algorithm SHA256`

### 3. Workspace Architecture (`CareerOS_Workspace`)
To protect your personal career achievements, the application separates binaries from user data:
- **Default Location**: `~/CareerOS_Workspace` (Linux/macOS) or `%USERPROFILE%\CareerOS_Workspace` (Windows).
- **Custom Location**: Override by setting the `CAREER_OS_HOME` environment variable.
- **Data Persistence**: Updating or uninstalling CareerOS will **never delete** your personal workspace, SSOT files (`metadata/`), or compiled CV PDFs.

### 4. Configuring the 4 AI Modes
Open the CareerOS web interface and configure your preferred AI mode in the sidebar:
1. **Zero-API Prompt Bridge (Stage Token)**:
   - 100% free; requires zero API keys.
   - Generates an S0 Stage JWT and clipboard prompt bundle that you paste into any web AI (ChatGPT, Claude, Gemini, DeepSeek).
   - Paste back the generated JSON response to verify and advance to S3.
2. **Gemini Web `Import code` (Codebase-Aware Zero-API)**:
   - Attach the repository directly in Gemini Web via **`+` -> `More uploads` -> `<> Import code`** (see [`.agents/protocols/gemini_web_import_code_protocol.md`](.agents/protocols/gemini_web_import_code_protocol.md)).
   - Uses `BOOT_GEMINI_WEB_IMPORT`, 4 task contracts (`GW_TASK_*`), and local `S0` -> `S3` verification.
3. **Direct Gemini / OpenAI API (BYOK)**:
   - Enter your personal API key in the UI sidebar (supports SafeSSL Gemini + OpenAI-compatible fallback).
   - Stored securely in your OS Credential Manager (keyring) with safe RAM fallback.
   - Zero plaintext keys are ever saved to disk.
4. **Local MCP Server (`--mcp`)**:
   - Runs FastMCP over `stdio` without launching the web browser.
   - Zero stdout noise to maintain JSON-RPC protocol integrity.

### 5. 1-Click MCP Connection (Claude Desktop / Cursor)
To connect CareerOS directly to Claude Desktop or Cursor:
1. Launch CareerOS in MCP mode or generate the config from the SSOT tab.
2. Add the following to your Claude Desktop configuration (`claude_desktop_config.json`):
   ```json
   {
     "mcpServers": {
       "career-os": {
         "command": "CareerOS",
         "args": ["--mcp"],
         "env": {
           "CAREER_OS_HOME": "${CAREER_OS_HOME}"
         }
       }
     }
   }
   ```

### 6. LaTeX Toolchain Installation & PDF Export
To compile Harvard 1-Page resumes to PDF locally:
- **Windows**: Install [MiKTeX](https://miktex.org/) or TeX Live.
- **Linux**: `sudo apt-get install -y texlive-latex-base texlive-latex-extra texlive-fonts-recommended poppler-utils`.
- **macOS**: `brew install --cask mactex-no-gui && brew install poppler`.
- **Strategy B (Overleaf Fallback)**: If you do not have LaTeX installed locally, click "Copy LaTeX Code" in Tab 2 (Auto CV Compiler) and paste it directly into [Overleaf](https://www.overleaf.com/) to compile into PDF.

