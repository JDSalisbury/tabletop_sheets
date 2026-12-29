"""Pins today's auth API: sign up, log in for a token, use it, log out."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

EMAIL, PASSWORD = "auth-test@example.com", "secret-pass"


class AuthApiTests(TestCase):

    def signup(self):
        return APIClient().post(
            "/api/user/create/",
            {"email": EMAIL, "password": PASSWORD, "name": "Tester"},
            format="json")

    def login(self, password=PASSWORD):
        # a fresh client, so no session cookie stands in for the token
        return APIClient().post(
            "/rest-auth/login/", {"email": EMAIL, "password": password},
            format="json")

    def with_token(self, key):
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION="token " + key)  # as the frontend sends it
        return c

    def test_signup_creates_the_user(self):
        r = self.signup()
        self.assertEqual(r.status_code, 201)
        self.assertTrue(get_user_model().objects.get(email=EMAIL).check_password(PASSWORD))

    def test_signup_response_hides_the_password(self):
        self.assertEqual(set(self.signup().data), {"email", "name", "id"})

    def test_login_returns_a_token_key(self):
        self.signup()
        r = self.login()
        self.assertEqual((r.status_code, set(r.data)), (200, {"key"}))

    def test_wrong_password_does_not_log_in(self):
        self.signup()
        self.assertEqual(self.login("nope-nope").status_code, 400)

    def test_me_returns_the_token_owner(self):
        self.signup()
        r = self.with_token(self.login().data["key"]).get("/api/user/me/")
        self.assertEqual((r.status_code, r.data["email"], r.data["name"]), (200, EMAIL, "Tester"))

    def test_me_without_token_is_401(self):
        self.assertEqual(APIClient().get("/api/user/me/").status_code, 401)

    def test_logout_invalidates_the_token(self):
        self.signup()
        c = self.with_token(self.login().data["key"])
        self.assertEqual(c.post("/rest-auth/logout/").status_code, 200)
        self.assertEqual(c.get("/api/user/me/").status_code, 401)
