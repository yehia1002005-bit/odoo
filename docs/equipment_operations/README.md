# Delivery documentation index

This is the development release's reviewable delivery, with explicit acceptance
boundaries rather than an assertion that the complete master scope is finished.

| Deliverable | Location |
|---|---|
| Source/installable addons | `addons/equipment_operations_*` (nine addons) |
| Release ZIP/checksums | Built by `scripts/equipment_operations/build_release.py`; workspace `/workspace/releases/` |
| Professional README | `EQUIPMENT_OPERATIONS_README.md` |
| Installation/configuration/upgrade | [INSTALLATION.md](INSTALLATION.md) |
| Arabic user guide | [USER_GUIDE_AR.md](USER_GUIDE_AR.md) |
| Administration guide | [ADMIN_GUIDE_AR.md](ADMIN_GUIDE_AR.md) |
| Technical/developer guide and architecture diagram | [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md), [ARCHITECTURE.md](ARCHITECTURE.md) |
| ERD and process flow | [ERD.md](ERD.md), [PROCESS_FLOWS.md](PROCESS_FLOWS.md) |
| Permission matrix | [SECURITY_MATRIX.md](SECURITY_MATRIX.md) |
| Native integration matrix | [INTEGRATION_MATRIX.md](INTEGRATION_MATRIX.md) |
| Data dictionary from actual registry | [DATA_DICTIONARY.json](DATA_DICTIONARY.json) |
| KPI definitions/source/denominator/owner rules | [KPI_DICTIONARY.md](KPI_DICTIONARY.md) |
| Test scenarios | [TEST_SCENARIOS.md](TEST_SCENARIOS.md) |
| Actual results/evidence | [TEST_RESULTS.md](TEST_RESULTS.md), `evidence/` |
| Demo equipment/sites/meters | Core manifest `demo/equipment_demo.xml` (never production dashboard constants) |
| Arabic catalogs and measured coverage | Each addon `i18n/ar.po`, [TRANSLATION_COVERAGE.json](TRANSLATION_COVERAGE.json) |
| Release history | [CHANGELOG.md](CHANGELOG.md) |
| Dependencies/licenses/reference audit | [DEPENDENCIES_AND_LICENSES.md](DEPENDENCIES_AND_LICENSES.md), [01_analysis.md](01_analysis.md) |
| Remaining risks and complete-scope gaps | [SCOPE_AND_RISKS.md](SCOPE_AND_RISKS.md) |
| 19.0.1.2.0 acceptance and release gates (Arabic) | [RELEASE_ACCEPTANCE_AR.md](RELEASE_ACCEPTANCE_AR.md) |
| Security review | [SECURITY_REVIEW.md](SECURITY_REVIEW.md) |
| Visual identity, responsive design and actual screenshots | [VISUAL_DESIGN.md](VISUAL_DESIGN.md), `evidence/visual-1.2/` |

The original Odoo README and native code remain unchanged. Linked Mermaid diagrams
render on GitHub. JSON dictionaries contain schema/coverage, not live personal data.

Current release: [1.8 workflow, positive financial acceptance, security, load/restore and remaining gates (Arabic)](REVIEW_1_8_AR.md).
[44-section comparison](MASTER_REQUIREMENTS_REVIEW_AR.md) remains the detailed scope reference.
[Sample-data guide](DEMO_DATA_AR.md): explicit isolated company, repeat-safe generation and archival.
Earlier release evidence retains its actual execution date.

[Company master-data setup (Arabic)](MASTER_DATA_SETUP_AR.md): repeat-safe bilingual
reference catalog, actual application evidence, inactive site/service templates and
remaining organization-specific inputs. Compatible with the current 1.8 release.

Current candidate: [1.8.1 phase-by-phase readiness and concrete remaining actions](RELEASE_READINESS_1_8_1_AR.md). Earlier release summaries retain their historical evidence.

Current 1.8.2 approval/setup candidate: [review](REVIEW_1_8_2_AR.md) and [Arabic approval setup](APPROVAL_SETUP_AR.md).
