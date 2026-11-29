import tempfile
import unittest
from pathlib import Path

from httpx import ASGITransport, AsyncClient

from staffflow.app import create_app
from staffflow.db import DEMO_PASSWORD, connect, initialise

ROOT = Path(__file__).resolve().parents[1]


class WorkspaceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "demo.db"
        initialise(self.path, True)
        self.app = create_app(self.path, demo=True)
        self.client = self.browser()

    def browser(self):
        client = AsyncClient(transport=ASGITransport(app=self.app), base_url="http://staffflow.test")
        self.addAsyncCleanup(client.aclose)
        return client

    async def login(self, name, client=None):
        client = client or self.client
        response = await client.post("/api/login", json={"email": name+"@staffflow.example", "password": DEMO_PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def snapshot(self, client=None):
        response = await (client or self.client).get("/api/workspace")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def other_team(self):
        with connect(self.path) as db:
            db.execute("""INSERT INTO users(team,name,email,password,role,payroll)
                SELECT 'Support','Pat','pat@staffflow.example',password,'employee',0 FROM users WHERE id=2""")
            return db.execute("SELECT id FROM users WHERE email='pat@staffflow.example'").fetchone()[0]

    async def test_home_and_compiled_assets(self):
        for url in ("/", "/assets/app.js", "/assets/app.css"):
            self.assertEqual((await self.client.get(url)).status_code, 200)

    async def test_anonymous_and_wrong_password(self):
        self.assertEqual((await self.client.get("/api/workspace")).status_code, 401)
        r = await self.client.post("/api/login", json={"email":"alex@staffflow.example","password":"wrong"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual((await self.client.get("/api/payroll/examples/payroll")).status_code, 401)

    async def test_logout_invalidates_copied_cookie_and_persistence(self):
        await self.login("alex")
        saved = self.client.cookies.get("staffflow_session")
        await self.client.post("/api/updates",json={"title":"New update","body":"Handover on Friday."})
        self.assertEqual((await self.client.post("/api/logout")).status_code, 204)
        old = self.browser()
        old.cookies.set("staffflow_session", saved)
        self.assertEqual((await old.get("/api/workspace")).status_code, 401)
        initialise(self.path, True)
        await self.login("maya")
        self.assertEqual((await self.snapshot())["updates"][0]["title"],"New update")

    async def test_manager_assigns_employee_completes_and_manager_sees_it(self):
        await self.login("alex")
        employee = self.browser()
        maya = await self.login("maya", employee)
        response = await self.client.post("/api/tasks",json={"title":"Inventory count","assigned_to":maya["id"],"due":"2026-12-01"})
        self.assertEqual(response.status_code, 201)
        task = next(t for t in (await self.snapshot(employee))["tasks"] if t["title"]=="Inventory count")
        self.assertEqual((await employee.patch(f"/api/tasks/{task['id']}",json={"done":True})).status_code,200)
        after = (await self.snapshot())["tasks"]
        self.assertEqual(next(t for t in after if t["id"]==task["id"])["done"], 1)

    async def test_employee_cannot_assign_publish_or_complete_another_persons_task(self):
        await self.login("maya")
        self.assertEqual((await self.client.post("/api/tasks", json={"title":"Test","assigned_to":2,"due":"2026-12-01"})).status_code, 403)
        self.assertEqual((await self.client.post("/api/updates", json={"title":"Test","body":"Test"})).status_code, 403)
        self.assertEqual((await self.client.patch("/api/tasks/2",json={"done":True})).status_code,404)

    async def test_feedback_visible_to_author_and_manager(self):
        await self.login("maya")
        self.assertEqual((await self.client.post("/api/feedback",json={"body":"Shift note"})).status_code,201)
        self.assertEqual((await self.snapshot())["feedback"][0]["body"], "Shift note")
        await self.login("sam")
        self.assertEqual((await self.snapshot())["feedback"],[])
        await self.login("alex")
        self.assertEqual((await self.snapshot())["feedback"][0]["author"],"Maya Lewis")

    async def test_team_boundary(self):
        outsider = self.other_team()
        await self.login("alex")
        r = await self.client.post("/api/tasks",json={"title":"Cross-team","assigned_to":outsider,"due":"2026-12-01"})
        self.assertEqual(r.status_code,422)
        await self.login("pat")
        state = await self.snapshot()
        self.assertEqual((state["tasks"],state["updates"],state["feedback"]),([],[],[]))
        self.assertEqual((await self.client.patch("/api/tasks/1",json={"done":True})).status_code,404)

    async def test_payroll_permission_is_independent_of_team_role(self):
        for user in ("alex","maya"):
            await self.login(user)
            self.assertEqual((await self.client.post("/api/payroll/reconcile")).status_code,403)
            self.assertEqual((await self.client.get("/api/payroll/examples/expected")).status_code,403)
        await self.login("sam")
        expected = (await self.client.get("/api/payroll/examples/expected")).content
        for name, count in (("payroll",2),("corrected",0)):
            right = (await self.client.get("/api/payroll/examples/"+name)).content
            r = await self.client.post("/api/payroll/reconcile",files={"expected":("e.csv",expected),"payroll":("p.csv",right)})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["review_count"],count)
            self.assertEqual((r.json()["expected_total_pence"],r.json()["recorded_total_pence"]),(6000,6000))

    async def test_failing_upload_has_no_report(self):
        await self.login("sam")
        for files in ({"expected":("e.csv",b"x")}, {"expected":("e.csv",b"x"),"payroll":("p.csv",b"x")}):
            r = await self.client.post("/api/payroll/reconcile",files=files)
            self.assertEqual(r.status_code,422)
            self.assertNotIn("rows",r.json())

    async def test_foreign_origin_rejected(self):
        await self.login("alex")
        r = await self.client.post("/api/updates",json={"title":"Wrong origin","body":"Text"},headers={"Origin":"https://example.org"})
        self.assertEqual(r.status_code,403)

    async def test_empty_update_rejected_without_creating_record(self):
        await self.login("alex")
        before = (await self.snapshot())["updates"]
        r = await self.client.post("/api/updates",json={"title":"  ","body":"Text"})
        self.assertEqual(r.status_code,422)
        self.assertEqual(before,(await self.snapshot())["updates"])
