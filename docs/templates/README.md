# Core Project Document Templates — Guide

## 1. How to use this folder

1. Each `.docx` is a fill-in template for one core project document.
2. Copy a template, rename it with your document number, then fill the bracketed `[ ]` placeholders.
3. Fill documents in the order given in Section 2 — later documents reuse content from earlier ones.
4. Keep every document under version control and update its Revision History table on each change.
5. Set the correct classification (RESTRICTED / CONFIDENTIAL / SECRET) on every document.

## 2. Recommended fill-up order

1. `01_System_Requirements_Specification` — defines what to build; everything else traces to it.
2. `02_Requirements_Traceability_Matrix` — start it right after 01; grows as design and tests appear.
3. `03_System_Architecture_and_Hardware_Design` — the design that answers the requirements.
4. `04_Interface_Control_Document` — lock interfaces early so teams can work in parallel.
5. `05_Bill_of_Materials` — derived from the design; needed for procurement and costing.
6. `08_Configuration_Management_Plan` — set up baselines/change control before things start changing.
7. `09_Design_Review_Records` — capture SRR/PDR/CDR outcomes as each design stage closes.
8. `07_FMECA_Reliability_and_Safety_Analysis` — analyze the design before committing to test.
9. `06_Verification_and_Validation_Test_Plan` — plan how each requirement is proven.
10. `11_Quality_Assurance_Plan` — define QA controls before production starts.
11. `10_Acceptance_Test_Procedure` — the pass/fail steps to accept each built unit.
12. `13_Qualification_and_Certification_Package` — collect all qualification/certification evidence.
13. `12_User_and_Maintenance_Manual` — finalize once the design and operation are stable.

## 3. Document-by-document guide

### 3.1 `01_System_Requirements_Specification` (SyRS)

1. Why needed: it is the single source of truth for what the system must do.
2. What it does: converts user QR/SOW into verifiable functional, performance, environmental, safety and security requirements.
3. Fill when: at the very start, before any design.
4. Depends on: user QR / SOW / ConOps.

### 3.2 `02_Requirements_Traceability_Matrix` (RTM)

1. Why needed: proves no requirement is missed and none is untested.
2. What it does: links each requirement to a design element and to verification evidence.
3. Fill when: begin with 01, then update at every design and test milestone.
4. Depends on: 01, 03, 06.

### 3.3 `03_System_Architecture_and_Hardware_Design` (HDD)

1. Why needed: it is the engineering solution to the requirements.
2. What it does: defines architecture, circuit design, power/thermal/PL analyses and design rationale.
3. Fill when: after requirements are baselined (post-SRR).
4. Depends on: 01, 04.

### 3.4 `04_Interface_Control_Document` (ICD)

1. Why needed: prevents integration failures between subsystems and teams.
2. What it does: defines connectors, pinouts, electrical levels, data/protocol formats and timing.
3. Fill when: alongside early design; freeze before parallel development.
4. Depends on: 01, 03.

### 3.5 `05_Bill_of_Materials` (BOM)

1. Why needed: enables procurement, costing and manufacturing.
2. What it does: lists every part with sourcing, lifecycle status and approved alternates.
3. Fill when: as the design matures; release with the design baseline.
4. Depends on: 03.

### 3.6 `06_Verification_and_Validation_Test_Plan` (VVP)

1. Why needed: ensures the design is proven against requirements before acceptance.
2. What it does: defines test levels, environment, test cases and EMI/environmental matrix.
3. Fill when: after design is stable, before test execution (by TRR).
4. Depends on: 01, 02, 03.

### 3.7 `07_FMECA_Reliability_and_Safety_Analysis` (RSA)

1. Why needed: finds and mitigates failure and hazard risks before test and fielding.
2. What it does: documents failure modes/effects, reliability (MTBF) prediction and safety hazards.
3. Fill when: once the detailed design exists (around CDR).
4. Depends on: 03, 05.

### 3.8 `08_Configuration_Management_Plan` (CMP)

1. Why needed: controls versions and changes so the qualified product stays defined.
2. What it does: defines baselines, change control (ECR/ECN), status accounting and audits (FCA/PCA).
3. Fill when: early, before the first baseline is set.
4. Depends on: project structure and tools.

### 3.9 `09_Design_Review_Records` (DRR)

1. Why needed: provides the formal gate decisions to move between phases.
2. What it does: records entry criteria, attendees, action items and pass/fail outcomes for SRR/PDR/CDR/TRR/PRR.
3. Fill when: at each design review as it occurs.
4. Depends on: the artifacts reviewed at each gate.

### 3.10 `10_Acceptance_Test_Procedure` (ATP)

1. Why needed: it is the agreed basis to accept and deliver each production unit.
2. What it does: gives step-by-step tests, limits and QA/DGQA sign-off.
3. Fill when: before production/acceptance begins.
4. Depends on: 01, 06, 11.

### 3.11 `11_Quality_Assurance_Plan` (QAP)

1. Why needed: guarantees consistent quality across manufacturing.
2. What it does: defines inspection stages, hold/witness points, non-conformance and calibration control.
3. Fill when: before production starts.
4. Depends on: 03, 05, applicable QMS.

### 3.12 `12_User_and_Maintenance_Manual` (UMM)

1. Why needed: lets the user install, operate and maintain the system safely.
2. What it does: provides installation, operation, maintenance schedule, troubleshooting and spares.
3. Fill when: after the design and operation are stable, before fielding.
4. Depends on: 03, 05, 07.

### 3.13 `13_Qualification_and_Certification_Package` (QCP)

1. Why needed: it is the evidence the product is qualified and cleared for use.
2. What it does: consolidates qualification results, QR compliance, certification artifacts and TDP/Sealed Particulars.
3. Fill when: after qualification testing; finalize before production clearance.
4. Depends on: 06, 07, 02, applicable standards.
