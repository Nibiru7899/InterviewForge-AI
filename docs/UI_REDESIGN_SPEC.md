# InterviewForge product interface specification

Approved frontend replacement, implemented in four checkpoints. This records the accepted implementation direction; it does not propose a new planning phase.

## Scope and invariant behavior

Replace the information architecture, application chrome and page compositions while preserving API contracts, authentication, authorization, resume confirmation, consent, drafts, recovery, operations, scoring, report facts, practice isolation and privacy controls. No backend architecture, migrations, candidate records or AI behavior changes. Visual fixtures remain in verification scripts, outside the runtime application. No commit or push is authorized.

## Competing shells

`verification/product-redesign/prototypes.html` provides two navigable, unconnected alternatives with identical controlled data: A grouped sidebar, B top workspace navigation. Both expose Home, Profile, Assessments and focused interview routes, with theme switching. Eight rendered prototype captures cover both themes at 1440 and 390 pixels. Navigation tasks covered profile inspection, assessment opening and answer entry. Neither alternative connected to the backend.

Select B. The top workspace gives document/inspector and question/practice layouts the available width, has five clear destinations, and transitions naturally to a dedicated interview shell. The sidebar is familiar and supports more navigation groups, but adds persistent hierarchy the current product does not require. This is an informed design judgment from rendered comparison, not a user study or measured task-time claim. The production mobile menu improves on the prototype's horizontal navigation.

## Information architecture

| Area | Composition and purpose |
|---|---|
| Home | Active conversations, four recent completed sessions, resume and consent context. Full history has its own Assessments destination. |
| Profile / Resume | Readable extracted document beside source/review inspector. Confirmation remains immutable; editable structured claims remain separate. |
| Profile / Skills | Searchable claim records, explicit vs project-derived technologies, exact source inspection and confirmation actions. No assessed mastery implied. |
| Profile / Projects | Project index beside contribution, architecture, technologies, outcomes and grounded source details. Existing edit/confirm retained. |
| Assessment setup | Type → reviewed context → review/create; persistent derived summary, prerequisite gates, job targeting and explicit hosted consent. |
| Ready / Live | Dedicated shell; question above answer editor, neutral progress/time, clarification, pause, finish confirmation and disclosed editable voice input. No hidden assessment state. |
| Report | Assessment summary, readable findings, expandable saved details and contextual competency evidence inspector. Evidence score, confidence and coverage remain distinct. |
| Practice | Facets, question index and original-answer/practice document. Mobile filters collapse and selecting a question moves focus to its detail. |
| Progress | Role-indexed competency evidence ledger from available API summaries. No invented trends, readiness or placeholder charts. |
| Settings | Account, local Appearance and Privacy/data destinations. Existing export, consent and password-confirmed deletion retained. |

Legacy resume/revision/privacy/session URLs remain usable. Search/filter state and profile selections use URLs; browser Back/Forward remains supported. Command navigation retains Ctrl/Cmd K. Broad presentation headings were consolidated into five primary destinations without removing capabilities.

## Visual system

System typography at 14px body, 13px navigation/control text, 12px metadata and 20–24px primary headings. Rem units respect text resizing. Native desktop controls are 34px; mobile form text is 16px with 44px controls. Spacing uses 4/8/12/16/24px steps, restrained 6–8px radii, subtle separators and semantic colors. No CSS zoom or whole-app scale transform.

System appearance is the default, with local Light/Dark overrides. Light uses neutral paper surfaces; Dark uses charcoal surfaces and restrained blue accents. The interview shell removes the global navigation. Animation is limited to short control feedback with reduced-motion support. The product uses no external decorative imagery, testimonials, synthetic runtime metrics or new UI library.

## Skills applied and conflicts resolved

| Stage | Guidance applied |
|---|---|
| A | `redesign-existing-projects`: replace incumbent composition while preserving workflows. `prototype`: two controlled shell alternatives, rendered and navigable. `ui-ux-pro-max`: task hierarchy, responsive control sizing. `break-ui`: long/missing data and text-resizing verification. |
| B | `apple-design`: restraint, clear feedback, native controls, spatial consistency, reduced motion. `design-taste-frontend`: consulted anti-template principles; its public-site art-direction workflow explicitly excludes app screens. `high-end-visual-design`: precise alignment and consistent materials; large decorative spacing and animations rejected as conflicting with density. |
| C | `design-system`: primitive/semantic/control tokens in CSS; `frontend-design`: original page-specific composition; `emil-design-eng`: focus, control feedback, drafts, keyboard operation and purposeful disclosures. |
| D | `impeccable`: product/direction context, craft floor, screenshot inspection and independent finish review; `web-design-guidelines`: semantic controls, overflow, accessible forms, theme behavior, motion and navigation review. |

Functional correctness and accessibility take priority over visual suggestions. No mandatory skill approval pause overrides the owner's explicit approval to select the stronger prototype and continue through all checkpoints. No decorative motion was added to a high-frequency productivity workflow.

## Verification contract

Render all major destinations in both themes on desktop/mobile. Required desktop captures: 1440×900 and 1920×1080. Preserve fresh before images for Overview, Resume and Live; publish paired actual renders. Inspect after every checkpoint, fix material findings, then run two independent final reviews. Run frontend tests, TypeScript, lint and build. Exercise actual APIs only through a disposable SQLite host with fake agents and synthetic account/resume data. Never use the normal candidate database for visual testing. Document untested physical-device, microphone and hosted-provider behavior honestly.
