# Quiz Master — Full Test Report

Automated end-to-end tests against the real Flask app (routes, models, templates,
PDF generation) on an in-memory SQLite DB with **foreign-key enforcement ON** (strictest).
Run with: `python test_app.py`

**Result: 53 / 53 PASS.**

## Auth & Access
| ID | Test | Result |
|----|------|--------|
| A1 | Signup saves user + full profile (DOB, gender, class, institution, location) | ✅ |
| A2 | New signup is pending (unapproved) | ✅ |
| A3 | Unapproved user blocked at login | ✅ |
| A4 | Admin login reaches admin dashboard | ✅ |
| A5 | Wrong password rejected | ✅ |
| A6 | Admin approves a user | ✅ |
| A7 | Approved user reaches dashboard | ✅ |
| A8 | Logout clears session | ✅ |
| G1 | Admin pages blocked when logged out | ✅ |
| G2 | Normal user blocked from admin area | ✅ |

## Admin CRUD & tools
| ID | Test | Result |
|----|------|--------|
| C1 | Create Quiz (name/count/level/time/attempts) | ✅ |
| C2 | Add paper to subject | ✅ |
| C3 | Edit paper (name/level/time/attempts) | ✅ |
| C4 | Add question | ✅ |
| C5 | Edit question | ✅ |
| C6 | Delete question | ✅ |
| C7 | CSV bulk import | ✅ |
| C8 | Results CSV export | ✅ |
| C9 | Students CSV export | ✅ |
| C10 | Analytics page renders | ✅ |
| P1 | All admin pages return 200 | ✅ |

## Exam flow
| ID | Test | Result |
|----|------|--------|
| E1 | Exam page: intro / fixed timer / stepper / focus | ✅ |
| E2 | Exam shows the time limit | ✅ |
| E3 | Mark / Clear / Skip controls present | ✅ |
| E4 | 2nd attempt increments attempt_number | ✅ |
| E5 | time_taken stored | ✅ |
| E6 | Marks-weighted scoring (all correct = 100%) | ✅ |
| E7 | Attempt limit enforced after max | ✅ |
| E8 | Scheduled quiz blocked before open time | ✅ |

## Student pages
| ID | Test | Result |
|----|------|--------|
| U1 | My attempts + review link | ✅ |
| U2 | Review shows correct + wrong answers | ✅ |
| U3 | Leaderboard renders | ✅ |
| U4 | Profile shows age from DOB | ✅ |
| U5 | Progress renders 6 charts | ✅ |
| U6 | Progress shows global rank | ✅ |
| U7 | Profile edit saves | ✅ |

## Bookmarks & AI
| ID | Test | Result |
|----|------|--------|
| B1 | Bookmark toggle on | ✅ |
| B2 | Bookmarks page lists saved | ✅ |
| B3 | Bookmark toggle off | ✅ |
| AI1 | AI explain: graceful error without key | ✅ |
| AI2 | AI review → save persists questions | ✅ |

## Certificates & end-of-quiz awards
| ID | Test | Result |
|----|------|--------|
| CT1 | Pass certificate PDF (≥80%) | ✅ |
| CT2 | Certificate blocked for <80% attempt | ✅ |
| AW1 | Ranking orders by best score | ✅ |
| AW2 | Top-3 get Certificate of Achievement (PDF) | ✅ |
| AW3 | Rank 4+ gets Certificate of Participation (PDF) | ✅ |
| AW4 | Final certificate gated until quiz closes | ✅ |
| AW5 | Quiz results page + download button | ✅ |

## Deletes (strict FK enforcement) & security
| ID | Test | Result |
|----|------|--------|
| D1 | Delete quiz with attempts → no orphans (answers + bookmarks) | ✅ |
| D2 | Delete user with attempts → no orphans (answers + bookmarks) | ✅ |
| S1 | User cannot view another user's progress | ✅ |
| S2 | submit_exam records under the session user, ignores form user_id | ✅ |

## Not auto-tested (verify in browser)
Countdown auto-submit at 0:00, focus-mode one-question navigation + palette,
theme toggle & sidebar-collapse persistence, live Chart.js rendering, and the
visual look of the generated PDF certificates.
