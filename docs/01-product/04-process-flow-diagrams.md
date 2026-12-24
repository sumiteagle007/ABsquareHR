# Deliverable 5: End-to-End Process Flow Diagrams

**Product:** ABsquareHR — Multi-Tenant SaaS HRMS  
**Coverage:** All 7 core lifecycle workflows (6 MVP + Performance Appraisal for V2).  

---

## 1. Employee Onboarding Workflow (MVP 1B)

```mermaid
flowchart TD
    A["HR Creates Pre-Joiner Record"] --> B["System Emails Secure Pre-Joining Link"]
    B --> C["Candidate Uploads KYC, Bank & Education Docs"]
    C --> D{"HR Verifies Documents"}
    D -- "Rejected / Blurry" --> E["Notify Candidate to Re-Upload"]
    E --> C
    D -- "No-Show / Withdrawn" --> F["Mark Withdrawn & Revoke Link"]
    D -- "Approved" --> G["HR Clicks Convert to Employee"]
    G --> H["Auto-Generate Employee ID & Provision ESS Login"]
    H --> I["Trigger Onboarding Checklists (HR, IT, Manager, Employee)"]
    I --> J["IT Allocates Assets (Laptop, ID Card) in Register"]
    J --> K["Schedule Probation Review Reminders (30/15/7 Days)"]
    K --> L["Employee Active & Ready for Attendance & Payroll"]
```

---

## 2. Attendance Processing Workflow (MVP 1A / 1B)

```mermaid
flowchart TD
    A["Punch Source"] --> B1["Web Punch (Optional IP Check)"]
    A --> B2["Mobile PWA (GPS, Geo-Fence, Direct-to-S3 Selfie, Offline Queue)"]
    A --> B3["Biometric CSV Import / Idempotent REST Push API"]
    B1 & B2 & B3 --> C["Deduplicate & Store Raw Punch (UTC + Branch TZ)"]
    C --> C2{"Offline Drift > 5 Mins?"}
    C2 -- "Yes" --> G2["Flag Needs Manager Review"]
    C2 -- "No" --> D["Apply Policy Cascade (Employee > Dept > Branch > Company)"]
    D --> E["Match Shift (Fixed/Night/Rotational) & Punch-Pairing Mode"]
    E --> F{"Valid Paired In & Out Punches?"}
    F -- "No (Missing / Odd Punch)" --> G["Flag Missing Punch & Notify Employee"]
    G & G2 --> H["Employee Submits Regularization Request"]
    H --> I{"Manager / HR Approves?"}
    I -- "Yes" --> J["Recompute Daily Status"]
    I -- "No" --> K["Mark Absent / LOP"]
    F -- "Yes" --> L["Evaluate Grace Period, Late/Early Penalties, Full/Half-Day Hours"]
    L --> M{"Extra Hours > OT Threshold?"}
    M -- "Yes" --> N["Route OT Request via ApprovalService (Pay or Comp-Off)"]
    M -- "No" --> O["Finalize Daily Attendance Record"]
    J & K & N & O --> P["Monthly Attendance Cutoff Lock per Pay Group"]
    P --> Q["Feed Paid Days, LOP & Approved OT to Payroll Engine"]
```

---

## 3. Leave Application & Approval Workflow (MVP 1A)

```mermaid
flowchart TD
    A["Employee Opens ESS Leave Form"] --> B["Select Leave Type, Dates & Half/Full Day"]
    B --> C["Validate Eligibility, Holidays, Sandwich Rules, Cross-Month Split & Balance"]
    C --> D{"Validation Passes & Docs Attached?"}
    D -- "No" --> E["Show Inline Policy Error (e.g., Insufficient Balance / Med Cert Needed)"]
    D -- "Yes" --> F["LeaveLedgerService (SELECT FOR UPDATE): Debit Pending & Create approval_instance"]
    F --> SA{"Approver == Requester or Inactive?"}
    SA -- "Yes" --> ESC["Auto-Route to Skip-Level Manager / HR Head (No Self-Approval)"]
    SA -- "No" --> G{"Level 1 Approver (Manager / TL)"}
    ESC --> G
    G -- "Rejected" --> H["Post Ledger Credit Reversal & Notify Employee"]
    G -- "Approved" --> I{"Multi-Level Step Required? (1A Standard / 1B Conditional)"}
    I -- "Yes" --> J{"Level 2 Approver (Dept Head / HR)"}
    J -- "Rejected" --> H
    J -- "Approved" --> K["Finalize Ledger Usage & Sync to Attendance Calendar"]
    I -- "No" --> K
    K --> L{"Employee Cancels Before Payroll Lock?"}
    L -- "Yes" --> M["Approve Cancellation & Post Ledger Credit Entry"]
    L -- "No" --> N["Finalized (LWP Prorated Per Pay Period if Unpaid)"]
```

---

## 4. Monthly Payroll & Statutory Compliance Workflow (MVP 1A / 1B)

```mermaid
flowchart TD
    A["Verify Pay Group Cutoffs (Attendance, Leaves, Ad-Hoc Inputs, YTD, Holds, Exits)"] --> B["Payroll Admin Initiates Run (Live or Sandbox Dry-Run)"]
    B --> C["Pre-Payroll Validation (Missing Bank/PAN/UAN, Negative Net Pay)"]
    C --> D{"Critical Errors?"}
    D -- "Yes" --> E["Resolve Exceptions & Re-Validate"]
    E --> C
    D -- "No" --> F["Celery Computes Segments, LOP, Pro-Rata, Arrears, Loans, F&F"]
    F --> G["Apply Effective-Dated Compliance Engine + Statutory Rounding"]
    G --> H["Write Normalized payroll_item_lines & MoM Variance Report"]
    H --> DR{"Is Sandbox Dry-Run?"}
    DR -- "Yes" --> DR2["Show Watermarked Preview (Zero Side-Effects; Purgeable)"]
    DR -- "No" --> I{"Finance / Owner Review (Checker)"}
    I -- "Changes Requested" --> J["Payroll Admin Adjusts & Recomputes Draft"]
    J --> H
    I -- "Approved" --> K1["Stage 1 Lock: Approved (Pre-Disbursement)"]
    K1 -. "Owner + MFA + Reason (Pre-Disbursement Only)" .-> J
    K1 --> M["Export Bank NEFT File (Excluding On-Hold Items) & ECR/ESI/PT"]
    M --> K2["Stage 2 Lock: Disbursed & Finalized (Strictly Immutable)"]
    K2 --> L["Chunked Celery Workers Generate AES-Encrypted PDF Payslips"]
    K2 --> HLD["On-Hold Items Cleared Later -> Off-Cycle Disbursement Batch (No Re-Tax)"]
```

---

## 5. Expense & Reimbursement Workflow (MVP 1B)

```mermaid
flowchart TD
    A["Employee Creates Expense Claim in ESS"] --> B["Add Line Items, Category & Upload Receipts (Photo/PDF)"]
    B --> C["System Checks Category Policy Limits & Duplicate Guardrails"]
    C --> D{"Hard Policy Limit Breached?"}
    D -- "Yes" --> E["Block Submission & Display Policy Cap"]
    D -- "No" --> F["Submit Claim -> ApprovalService (No Self-Approval)"]
    F --> G{"Manager Approval"}
    G -- "Rejected" --> H["Notify Employee with Rejection Reason"]
    G -- "Approved" --> I{"Finance Manager Verification (Receipts & Taxability)"}
    I -- "Clarification / Partial" --> J["Approve Adjusted Amount or Return to Employee"]
    I -- "Verified" --> K{"Payout Mode"}
    K -- "With Payroll" --> L["Queue into Next Monthly Payroll Run"]
    K -- "Off-Cycle" --> M["Pay via disbursement_batches & Log Bank UTR"]
    L & M --> N["Status Updated to Paid & Notify Employee"]
```

---

## 6. Performance Appraisal Workflow (Version 2)

```mermaid
flowchart TD
    A["HR Configures Review Cycle (Quarterly/Annual, Rating Scale, Eligibility)"] --> B["Employees & Managers Set Weighted KPIs / Goals"]
    B --> C["Cycle Review Window Opens -> Notify Employees"]
    C --> D["Employee Submits Self-Assessment & Goal Scores"]
    D --> E["Reporting Manager Evaluates, Rates & Adds Feedback"]
    E --> F["Dept Head / HR Calibration & Moderation"]
    F --> G{"Promotion or Increment Recommended?"}
    G -- "Yes" --> H["Finance & Owner Approve Compensation Revision"]
    H --> I["Create Effective-Dated Comp Revision & Generate Appraisal Letter"]
    G -- "No" --> J["Release Final Review & Appraisal Summary to Employee"]
    I --> J
    J --> K["Archive Rating in Employee Appraisal History"]
```

---

## 7. Employee Resignation & Exit Workflow (MVP 1A HR Separation / 1B Full ESS & Clearances)

```mermaid
flowchart TD
    A["Employee Submits Resignation in ESS (1B) or HR Initiates Separation (1A)"] --> B["Auto-Calculate LWD from Notice Policy"]
    B --> C{"Manager & HR Approval"}
    C -- "Retained / Withdrawn" --> D["Cancel Exit & Keep Employee Active"]
    C -- "Approved" --> E["Confirm LWD & Notice Buyout / Shortfall Recovery"]
    E --> F["Trigger Parallel Clearance Checklists (Manager, IT, Finance, HR) (1B)"]
    F --> G["IT Confirms Asset Recovery from Asset Register"]
    G --> H{"All Clearances Signed Off?"}
    H -- "Pending Items" --> I["Hold F&F (payout_status=on_hold) or Record Recovery Deduction"]
    H -- "Cleared" --> J["Validate Final Attendance, Leave Encashment, Gratuity & Loans"]
    I --> J
    J --> K["Payroll Admin Computes Full & Final (F&F) Settlement"]
    K --> L{"Finance / Owner Approves F&F? (2-Stage Lock)"}
    L -- "Yes" --> M["Finalize F&F, Generate Encrypted F&F Payslip, Relieving & Experience Letters"]
    M --> N["Increment auth_version on LWD (<1s Access Revocation) & Archive Record"]
```
