import pytest
from django.test import override_settings
from django.urls import reverse

@pytest override_settings(DAILY_SEED_COUNT=0, ENABLE_2FA_OTP=False)
class TestUserAuthentication:
    def set_up_method(self):