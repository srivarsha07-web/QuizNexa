import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import app as quizapp

class QuizNexaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old_db=quizapp.DB_PATH
        cls.tmp=tempfile.TemporaryDirectory()
        quizapp.DB_PATH=os.path.join(cls.tmp.name,"test.sqlite")
        quizapp.init_db()
        cls.client=quizapp.app.test_client()

    @classmethod
    def tearDownClass(cls):
        quizapp.DB_PATH=cls.old_db
        cls.tmp.cleanup()

    def test_seed_counts(self):
        with quizapp.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM subjects").fetchone()[0],6)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM units").fetchone()[0],30)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM questions").fetchone()[0],900)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM questions WHERE difficulty='Beginner'").fetchone()[0],300)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM questions WHERE difficulty='Intermediate'").fetchone()[0],300)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM questions WHERE difficulty='Advanced'").fetchone()[0],300)

    def test_public_pages(self):
        for path in ["/","/register","/login","/admin"]:
            self.assertEqual(self.client.get(path).status_code,200)

    def test_admin_login_and_pages(self):
        r=self.client.post("/admin",data={"username":"admin","password":"QuizNexa@123"},follow_redirects=True)
        self.assertEqual(r.status_code,200)
        self.assertIn(b"Admin dashboard",r.data)
        self.assertEqual(self.client.get("/admin/questions").status_code,200)

    def test_student_registration_login(self):
        r=self.client.post("/register",data={"name":"Test Student","reg_no":"TEST001","department":"CSE","year":"III Year","password":"secret123"},follow_redirects=True)
        self.assertEqual(r.status_code,200)
        r=self.client.post("/login",data={"reg_no":"TEST001","password":"secret123"},follow_redirects=True)
        self.assertEqual(r.status_code,200)
        self.assertIn(b"Hello, Test Student",r.data)

if __name__=="__main__": unittest.main()
