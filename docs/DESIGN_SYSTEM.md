# Folio design system

Folio is the interface name for Mini E-Learning. The open-book mark identifies the site on public pages and in both workspaces. The site serves the illustrations, icons, CSS and quiz counter from its own static directory.

## Color and typography

| Token | Value | Use |
|---|---|---|
| Forest | #164E43 | Primary actions, links, course headers |
| Deep forest | #123E35 | Workspace navigation |
| Mint | #ECF8EF | Selected choices, current lesson, success feedback |
| Accent | #10B981 | Accent palette; dark green provides readable text |
| Paper | #F7F6F0 | Page background |
| Ink | #172B25 | Body text and headings |
| Muted | #50625A | Secondary text |
| Border | #D9DFD6 | Dividers and card boundaries |
| Gold | #F1D197 | Actions on dark backgrounds, highlights |
| Danger | #8B352F | Destructive actions and validation errors |

Georgia is the display and lesson-reading face. Segoe UI with system fallbacks handles forms, navigation, data tables and controls. Headings scale with viewport width. Long course names, questions and usernames wrap. Use a single page heading and a readable lesson measure of approximately 70 characters.

## Spacing and components

The spacing scale is 8, 16, 24, 32 and 48 CSS pixels at the default font size. Controls use 8-pixel corners, surfaces use 14-pixel corners, and borders separate adjacent content. Primary actions use forest on white or paper, and use gold inside dark headers. Reserve the destructive style for the final confirmation.

Shared Django includes in templates/components provide the brand, icons, public navigation and footer, role-specific workspace navigation, metric cards, account details, course covers and cards, and the ordered syllabus. Existing progress, assessment status and pagination components remain shared. CSS rules in static/css/site.css are grouped by shell, content, forms, learning, assessments and breakpoints.

The public catalog and landing previews share a card. Illustrations distinguish design, technology, science, humanities and business. Always print the category name alongside its illustration. The landing page lists up to three actual published courses. Dashboard metrics and quiz scores come from role-scoped queries. Enrollment counts include one row for each student/course pair.

## Layout and navigation

- Guests open the landing page at /. Signed-in visitors to / retain the role-dashboard redirect. Login still honors safe next links and registration still signs the user in.
- The public header links to the catalog, the learning steps, login and registration. Registration role links preselect a public role; the submitted form controls the choice.
- The signed-in desktop sidebar contains role links, account identity and POST logout. At 880 pixels and below, a native Menu disclosure replaces the rail. Only the visible copy participates in keyboard navigation.
- Student navigation links directly to courses and quiz results. Instructor navigation includes a paginated, owner-scoped gradebook index at /instructor/gradebooks/.
- At narrow widths cards and editors stack, and the reader offers a native disclosure for syllabus links. Wide tables scroll within a labeled, keyboard-focusable region. Review widths are 360, 768, 1024 and 1440 CSS pixels.

## Accessibility and interaction

Keep inputs associated with visible labels, questions grouped with legends, and validation messages adjacent to fields. Preserve Django-bound values, form errors, hidden tokens and CSRF fields when editing templates. Native controls support keyboard submission, role selection, menu and syllabus disclosures. Visible focus rings and the skip link support keyboard users. Current destinations and lessons use aria-current. Status pills, progress counts and results include text. Decorative artwork has empty alt text or aria-hidden. Reduced-motion preferences disable transitions.

The quiz counter enhances an ordinary HTML form. Answer selection, server-rendered review, submission and result navigation work with JavaScript disabled. Student-facing views retain their existing answer-key boundaries.

## Page inventory

| Area | Pages and interaction |
|---|---|
| Public | Landing, catalog search and filtering, course overview and public syllabus |
| Accounts | Split-screen login and registration, role radio cards, permission-denied page |
| Student | Dashboard with course progress, availability, quiz status, retakes and history |
| Instructor | Teaching dashboard, course and lesson editors, ordered lesson manager, preview, publication and deletion |
| Learning | Reader with current/completed indicators, course review, instructor roster |
| Assessment authoring | Quiz list, builder, instructor preview, quiz and question editors, release and delete |
| Assessment results | Quiz taking, confirmation, results, attempt history, gradebook index and per-quiz gradebook |
| Administration | Existing Django Admin pages retain the standard administrative interface |

## Phase 6 verification

Headless Chrome rendered 20 representative public, student and instructor pages at 360, 768, 1024 and 1440 CSS pixels using an isolated demo database. The 80 renders passed checks for page overflow, clipped form controls and missing page headings. Sixty role-specific navigation destinations returned successful responses or redirects. The mobile workspace menu and syllabus opened, the first keyboard tab reached the skip link, and the quiz counter, confirmation and final result worked in the browser.

Ten [screenshots](screenshots/) record the landing page, catalog, registration form, both dashboards, mobile reader and quiz, quiz builder and tablet gradebook. Screenshot data belongs to the isolated fixture. Physical-device and screen-reader checks remain part of the proposed handover rehearsal.
