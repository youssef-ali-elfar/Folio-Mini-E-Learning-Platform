# Academic demonstration and video scripts

## Preparation before recording

Use a fresh local project copy for a repeatable presentation, following README.md and SUBMISSION_CHECKLIST.md. Run migrations, seed_demo and tests there, then start the development server. The seed command is additive, so an existing rehearsal may already contain the activity described below. Choose the matching visible action, such as Continue learning instead of Enroll now.

Prepare separate instructor and student browser sessions. Retrieve their generated login details privately. Record after login, or pause the recording while entering credentials. Keep the manifest, environment values and browser password manager out of the frame. Choose passwords locally and include none in the narration, captions or submitted files.

The main seeded instructor for this journey owns Python Problem Solving and Web Design Foundations. The student chosen in the earlier demo guide initially has no Python enrollment. Use the local manifest and ../DEMO_GUIDE.md to select these accounts privately. Do not depend on numerical database IDs. Follow visible course and quiz links.

## Complete working demonstration

| Step | Screen and action | Expected observation and narration |
|---|---|---|
| 1 | Open / while signed out. Browse the course library. | Folio presents real published courses. Search Python and select Technology. |
| 2 | Open Python Problem Solving. | Summary and five syllabus titles are visible. Private lesson bodies and answer keys are absent. |
| 3 | Use the instructor session. Open the teaching dashboard. | Actual course, publication and enrollment counts appear. Open the same course's lesson manager and preview. |
| 4 | Open Create course and enter Academic Demo Studio with a title, category and summary. | Saving produces a draft visible to its owner. Try publishing before adding a lesson to show the validation message. |
| 5 | Add two short educational lessons, give each a different position and save their swapped order. Preview, then publish. | The preview and public syllabus use the saved order. The owner remains responsible for the course. |
| 6 | Return to Python Problem Solving and Manage quizzes. Preview an existing released quiz. | The key appears in the instructor preview. Released content has no edit actions. |
| 7 | Create a new draft quiz named Demo Review. Add a question, two choices and a correct choice number. | Save, preview and release. A valid quiz becomes available in its published course. |
| 8 | Use the student session to enroll in Python Problem Solving. | The reader opens the first incomplete lesson. With five lessons, the first completion shows 1 of 5 and 20%. |
| 9 | Open the dashboard, then Continue learning. Use syllabus, Previous and Next links. | Resume selects the next incomplete lesson in the current order. Completed indicators persist. |
| 10 | Open Core concepts from Quizzes & results. Select one choice for each question. | The answered count updates. Review answers shows selections before final submission. |
| 11 | Select Change answers, return to review, and confirm submission. | The server displays correct count, percentage, selected choices and correct answers. |
| 12 | Retake with different selections. Open the attempt history. | Both deliberate attempts remain. The best belongs to Core concepts. Applied practice has its own score. Lesson progress remains independent. |
| 13 | Return to the owner and open View students, then the Core concepts gradebook. | The roster agrees with the student's lesson count. The gradebook shows attempts, best score and students without attempts. |
| 14 | As the owner, withdraw the course. Refresh the student dashboard and saved lesson/quiz URLs. | Course status is Unavailable, progress is retained and new learning/quiz access is closed. A previously submitted result remains readable by its owner. |
| 15 | Republish and refresh the student session. | The course becomes accessible with existing progress and results. |
| 16 | As the student, open /instructor/. As another instructor, try the first owner's copied editor URL. | Student receives 403 and the other owner receives 404. Explain server checks rather than relying on hidden navigation. |
| 17 | Sign out using the logout button and open a private bookmark. | The visitor is sent to login. End with test evidence and the local setup instructions. |

For a short recording, perform authoring in Academic Demo Studio, and use the seeded Python course for the longer learning and assessment journey. Leave the course republished at the end. Do not repeatedly submit a quiz simply to create screen activity during a recording. Rehearse the actual sequence first.

## Promotional video outline — 60 seconds

This is a recording plan. The video still needs to be recorded from the working application.

| Time | Capture | Voiceover suggestion |
|---|---|---|
| 0:00–0:08 | Landing page and actual published course cards | “Folio brings courses, lessons and quiz results into one learning workspace.” |
| 0:08–0:18 | Catalog search and course syllabus | “Find a subject, read the syllabus and enroll for free.” |
| 0:18–0:30 | Student reader, completion action and progress card | “Learn at your own pace and continue from your next lesson.” |
| 0:30–0:42 | Quiz selections, review, result and retake link | “Check your understanding and keep a history of your attempts.” |
| 0:42–0:54 | Instructor lesson manager, roster and gradebook | “Instructors organize lessons and review each class's progress.” |
| 0:54–1:00 | Student and instructor dashboards, then project title | “Folio — Mini E-Learning Platform. A five-student Django project.” |

Use actual page values. Avoid invented ratings, testimonials or user totals. Crop and captions should keep controls readable. Displaying generated credentials is unnecessary.

## Explanation video — 9 minutes 30 seconds

Five students each speak for 1 minute 54 seconds. The plan leaves 30 seconds below the maximum ten minutes for a title or brief handover. Replace Student 1 through Student 5 with the real names. This is a proposed presentation allocation, not a claim about historical authorship.

| Time | Speaker | Explanation and evidence |
|---|---|---|
| 0:00–1:54 | Student 1 | Introduce Hard Project No. 29 and Folio. Show the four apps, server-rendered request flow and accounts.User. Explain registration, safe role choices, session login and POST logout. Show one short excerpt from CODE_EXPLANATION.md. |
| 1:54–3:48 | Student 2 | Show owned draft creation, lesson authoring, publication validation and ordered preview. Explain scoped object lookup, positive unique positions and the atomic reorder. Publish the prepared draft. |
| 3:48–5:42 | Student 3 | Enroll a student, complete a lesson and resume. Explain Enrollment, LessonProgress, uniqueness and calculated progress. Compare the student dashboard with the instructor roster, including zero-progress learners. |
| 5:42–7:36 | Student 4 | Explain draft versus released quizzes, form validation and answer-key privacy. Show review, submit, result and deliberate retake. Explain the signed token, unique UUID and transaction with a short service excerpt. |
| 7:36–9:30 | Student 5 | Show gradebook isolation, withdrawal and retained history. Explain SQLite constraints/triggers, current 107-test evidence, fresh-environment verification and separate settings. State the actual hosting and accessibility limitations. |

Keep source excerpts readable and short. Use the line references in CODE_EXPLANATION.md. Do not scroll through a full model while narrating unrelated behavior. Prepare the quiz selections before the speaker handover to avoid spending the final minute on typing.

## Recording and final review

Record at a readable resolution supported by the submission portal, check microphone volume and measure the final exported duration. Confirm the actual report/video format with the course staff. Watch both exports from beginning to end. Verify that each link shown works, the narration matches the displayed state and no credential appears in a frame or subtitle. The repository's earlier screenshots can support the report with captions, while the videos should show the current runnable application.
