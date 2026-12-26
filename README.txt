QUIZNEXA - SYLLABUS-BASED QUIZ AND ASSESSMENT
================================================

WINDOWS CMD QUICK START
1. Extract the QuizNexa folder.
2. Open the folder in File Explorer.
3. Double-click START_QUIZNEXA.bat.
   OR open CMD in this folder and run:
       py -3 -m venv .venv
       .venv\Scripts\activate
       pip install -r requirements.txt
       python app.py
4. Open http://127.0.0.1:5000

DEMO ADMIN
Username: admin
Password: QuizNexa@123
Change the demo password and Flask secret before using this beyond a trusted local demo.

WI-FI / MULTI-LAPTOP ACCESS
1. Connect all laptops to the same Wi-Fi network.
2. Run QuizNexa on the host laptop.
3. On the host laptop, run ipconfig in CMD and find the active Wi-Fi IPv4 Address.
4. On another laptop, open http://HOST-IPV4:5000 (example: http://192.168.1.20:5000).
5. If Windows Firewall asks, allow Python on Private networks only.
The host laptop must remain switched on and the server running. This is local network access, not public internet hosting. Do not expose the Flask development server to the public internet.

FEATURES
- Separate pages for welcome, registration, login, dashboard, subjects, units, difficulty, instructions, one-question quiz, result, review, history, admin login/dashboard and question bank.
- Student passwords are hashed; register number is unique.
- SQLite persistence.
- 6 subjects and 30 syllabus units.
- 3 difficulty levels, 10 questions per level per unit (900 seeded records).
- Timer, previous/next, answer persistence, submission, scoring, answer review.
- Admin question add/edit/delete/search and leaderboard.
- Responsive beige/brown theme.

IMPORTANT QUESTION BANK QUALITY NOTE
The initial question bank is syllabus-mapped seed content generated from the topic labels in the supplied syllabus screenshots. The database contains exactly 900 rows (150 per subject; 30 per unit; 10 per level). However, the generated seed questions are not a faculty-validated set of 900 textbook-depth academic MCQs: the supplied screenshots list topic headings, not detailed textbook explanations or worked examples. Some question stems use syllabus-mapping practice rather than deeper subject-specific assessment. Review and replace/expand these questions in Admin > Question management before treating the bank as an examination-quality assessment resource. Each unit and level has ten differently worded assessment prompts with individually shuffled, syllabus-vocabulary options. Because the supplied syllabus screenshots list topic headings rather than detailed textbook content, the questions are syllabus-concept classification and application prompts, not a substitute for faculty-authored exam questions.

TESTING
Run:
    python -m unittest discover -s tests -v
This checks core database seed counts and route responses using Flask's test client.
