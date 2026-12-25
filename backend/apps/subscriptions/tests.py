from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from apps.schools.models import School

from .models import (
    SchoolSubscription,
    SubscriptionEvent,
    SubscriptionPlan,
    SubscriptionSettings,
)


User = get_user_model()


# =========================================================
# MODEL TESTS
# =========================================================

class SubscriptionPlanTests(TestCase):

    def setUp(self):
        self.plan = SubscriptionPlan.objects.create(
            name="Test Plan",
            code="test-plan",
            description="A test subscription plan.",
            price_amount=500000,
            currency="NGN",
            student_limit=200,
        )

    def test_plan_can_be_created(self):
        self.assertIsNotNone(self.plan.pk)
        self.assertEqual(self.plan.name, "Test Plan")
        self.assertEqual(self.plan.price_amount, 500000)
        self.assertEqual(self.plan.student_limit, 200)

    def test_plan_price_and_student_limit_are_configurable(self):
        self.plan.price_amount = 750000
        self.plan.student_limit = 500
        self.plan.save()
        self.plan.refresh_from_db()

        self.assertEqual(self.plan.price_amount, 750000)
        self.assertEqual(self.plan.student_limit, 500)

    def test_plan_requires_at_least_one_student(self):
        self.plan.student_limit = 0

        with self.assertRaises(ValidationError):
            self.plan.save()

    def test_plan_currency_is_saved_in_uppercase(self):
        self.plan.currency = "ngn"
        self.plan.save()
        self.plan.refresh_from_db()

        self.assertEqual(self.plan.currency, "NGN")

    def test_plan_code_must_be_unique(self):
        with self.assertRaises(ValidationError):
            SubscriptionPlan.objects.create(
                name="Another Plan",
                code="test-plan",
                price_amount=300000,
                currency="NGN",
                student_limit=100,
            )


class SubscriptionSettingsTests(TestCase):

    def test_settings_can_be_created(self):
        subscription_settings = SubscriptionSettings.get_solo()
        self.assertEqual(subscription_settings.pk, 1)

    def test_get_solo_returns_the_same_settings_record(self):
        first = SubscriptionSettings.get_solo()
        second = SubscriptionSettings.get_solo()

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(SubscriptionSettings.objects.count(), 1)

    def test_second_settings_record_is_rejected(self):
        second_settings = SubscriptionSettings(id=2)

        with self.assertRaises(ValidationError):
            second_settings.save()

        self.assertEqual(SubscriptionSettings.objects.count(), 0)

    def test_trial_settings_are_configurable(self):
        subscription_settings = SubscriptionSettings.get_solo()

        subscription_settings.trial_enabled = True
        subscription_settings.trial_duration_days = 30
        subscription_settings.automatically_start_trial = True
        subscription_settings.save()
        subscription_settings.refresh_from_db()

        self.assertTrue(subscription_settings.trial_enabled)
        self.assertEqual(subscription_settings.trial_duration_days, 30)
        self.assertTrue(subscription_settings.automatically_start_trial)

    def test_enabled_trial_requires_positive_duration(self):
        subscription_settings = SubscriptionSettings.get_solo()

        subscription_settings.trial_enabled = True
        subscription_settings.trial_duration_days = 0

        with self.assertRaises(ValidationError):
            subscription_settings.save()

    def test_grace_period_settings_are_configurable(self):
        subscription_settings = SubscriptionSettings.get_solo()

        subscription_settings.grace_period_days = 10
        subscription_settings.allow_access_during_grace_period = False
        subscription_settings.save()
        subscription_settings.refresh_from_db()

        self.assertEqual(subscription_settings.grace_period_days, 10)
        self.assertFalse(
            subscription_settings.allow_access_during_grace_period
        )


class SchoolSubscriptionTests(TestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            email="subscriptionowner@test.com",
            password="TestPassword123!",
            first_name="Subscription",
            last_name="Owner",
        )

        self.school = School.objects.create(
            name="Subscription Test School",
            created_by=self.owner,
        )

        self.second_school = School.objects.create(
            name="Second Subscription Test School",
            created_by=self.owner,
        )

        self.plan = SubscriptionPlan.objects.create(
            name="Standard Plan",
            code="standard-plan",
            price_amount=1000000,
            currency="NGN",
            student_limit=300,
        )

    def create_subscription(self, school=None, **kwargs):
        defaults = {
            "school": school or self.school,
            "plan": self.plan,
            "status": SchoolSubscription.Status.ACTIVE,
            "plan_name_snapshot": self.plan.name,
            "billing_interval_snapshot": (
                SchoolSubscription.BillingInterval.MONTHLY
            ),
            "price_amount": self.plan.price_amount,
            "currency": self.plan.currency,
            "student_limit": self.plan.student_limit,
            "created_by": self.owner,
        }

        defaults.update(kwargs)

        return SchoolSubscription.objects.create(**defaults)

    def test_school_subscription_can_be_created(self):
        subscription = self.create_subscription()

        self.assertIsNotNone(subscription.pk)
        self.assertEqual(subscription.school, self.school)
        self.assertEqual(subscription.status, "active")

    def test_subscription_preserves_plan_snapshots(self):
        subscription = self.create_subscription()

        self.plan.name = "Updated Standard Plan"
        self.plan.price_amount = 2000000
        self.plan.student_limit = 600
        self.plan.save()

        subscription.refresh_from_db()

        self.assertEqual(subscription.plan_name_snapshot, "Standard Plan")
        self.assertEqual(subscription.price_amount, 1000000)
        self.assertEqual(subscription.student_limit, 300)

    def test_school_cannot_have_two_current_subscriptions(self):
        self.create_subscription()

        with self.assertRaises(ValidationError):
            self.create_subscription(
                status=SchoolSubscription.Status.TRIALING,
                trial_started_at=None,
                trial_ends_at=None,
            )

    def test_different_schools_can_have_current_subscriptions(self):
        first = self.create_subscription(school=self.school)
        second = self.create_subscription(school=self.second_school)

        self.assertNotEqual(first.school_id, second.school_id)

    def test_expired_subscription_does_not_block_new_subscription(self):
        self.create_subscription(
            status=SchoolSubscription.Status.EXPIRED,
        )

        replacement = self.create_subscription(
            status=SchoolSubscription.Status.ACTIVE,
        )

        self.assertEqual(replacement.status, "active")

    def test_trial_subscription_requires_trial_dates(self):
        with self.assertRaises(ValidationError):
            self.create_subscription(
                status=SchoolSubscription.Status.TRIALING,
            )

    def test_trial_end_must_be_after_trial_start(self):
        now = timezone.now()

        with self.assertRaises(ValidationError):
            self.create_subscription(
                status=SchoolSubscription.Status.TRIALING,
                trial_started_at=now,
                trial_ends_at=now - timedelta(days=1),
            )

    def test_subscription_cannot_be_deleted_while_referenced_by_history(self):
        subscription = self.create_subscription()

        event = SubscriptionEvent.objects.create(
            school=self.school,
            subscription=subscription,
            event_type=SubscriptionEvent.EventType.ACTIVATED,
            description="Subscription activated.",
            actor=self.owner,
        )

        with self.assertRaises(Exception):
            subscription.delete()

        self.assertTrue(
            SubscriptionEvent.objects.filter(pk=event.pk).exists()
        )


class SubscriptionEventTests(TestCase):

    def setUp(self):
        self.owner = User.objects.create_user(
            email="eventowner@test.com",
            password="TestPassword123!",
            first_name="Event",
            last_name="Owner",
        )

        self.school = School.objects.create(
            name="Event Test School",
            created_by=self.owner,
        )

        self.other_school = School.objects.create(
            name="Other Event Test School",
            created_by=self.owner,
        )

        self.plan = SubscriptionPlan.objects.create(
            name="Event Test Plan",
            code="event-test-plan",
            price_amount=500000,
            currency="NGN",
            student_limit=100,
        )

        self.subscription = SchoolSubscription.objects.create(
            school=self.school,
            plan=self.plan,
            status=SchoolSubscription.Status.ACTIVE,
            plan_name_snapshot=self.plan.name,
            billing_interval_snapshot=(
                SchoolSubscription.BillingInterval.MONTHLY
            ),
            price_amount=self.plan.price_amount,
            currency=self.plan.currency,
            student_limit=self.plan.student_limit,
            created_by=self.owner,
        )

    def test_subscription_event_can_be_created(self):
        event = SubscriptionEvent.objects.create(
            school=self.school,
            subscription=self.subscription,
            event_type=SubscriptionEvent.EventType.ACTIVATED,
            description="Subscription activated.",
            actor=self.owner,
        )

        self.assertIsNotNone(event.pk)

    def test_event_cannot_belong_to_another_school(self):
        with self.assertRaises(ValidationError):
            SubscriptionEvent.objects.create(
                school=self.other_school,
                subscription=self.subscription,
                event_type=SubscriptionEvent.EventType.ACTIVATED,
                description="Invalid school association.",
                actor=self.owner,
            )

    def test_event_metadata_must_be_a_dictionary(self):
        with self.assertRaises(ValidationError):
            SubscriptionEvent.objects.create(
                school=self.school,
                subscription=self.subscription,
                event_type=SubscriptionEvent.EventType.ACTIVATED,
                metadata=["invalid", "metadata"],
                actor=self.owner,
            )

    def test_event_cannot_be_updated(self):
        event = SubscriptionEvent.objects.create(
            school=self.school,
            subscription=self.subscription,
            event_type=SubscriptionEvent.EventType.ACTIVATED,
            description="Original description.",
            actor=self.owner,
        )

        event.description = "Modified description."

        with self.assertRaises(ValidationError):
            event.save()

    def test_event_cannot_be_deleted(self):
        event = SubscriptionEvent.objects.create(
            school=self.school,
            subscription=self.subscription,
            event_type=SubscriptionEvent.EventType.ACTIVATED,
            description="Subscription activated.",
            actor=self.owner,
        )

        with self.assertRaises(ValidationError):
            event.delete()

        self.assertTrue(
            SubscriptionEvent.objects.filter(pk=event.pk).exists()
        )


# =========================================================
# API TESTS
# =========================================================

class SubscriptionAPITestBase(APITestCase):

    def setUp(self):
        self.regular_user = User.objects.create_user(
            email="teacher@example.com",
            first_name="Test",
            last_name="Teacher",
            password="TestPassword123!",
        )

        self.super_admin = User.objects.create_user(
            email="admin@example.com",
            first_name="Platform",
            last_name="Admin",
            password="TestPassword123!",
        )

        self.super_admin.is_staff = True
        self.super_admin.is_superuser = True
        self.super_admin.save()

        self.active_plan = SubscriptionPlan.objects.create(
            name="Basic",
            code="basic",
            description="Basic subscription plan",
            price_amount=500000,
            currency="NGN",
            billing_interval="monthly",
            student_limit=100,
            is_active=True,
            display_order=1,
        )

        self.inactive_plan = SubscriptionPlan.objects.create(
            name="Archived",
            code="archived",
            description="Inactive subscription plan",
            price_amount=300000,
            currency="NGN",
            billing_interval="monthly",
            student_limit=50,
            is_active=False,
            display_order=2,
        )


class ActiveSubscriptionPlanAPITests(SubscriptionAPITestBase):

    def test_authenticated_user_can_view_active_plans(self):
        self.client.force_authenticate(user=self.regular_user)

        response = self.client.get(reverse("active-subscription-plans"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["code"], "basic")

    def test_inactive_plans_are_not_returned(self):
        self.client.force_authenticate(user=self.regular_user)

        response = self.client.get(reverse("active-subscription-plans"))

        returned_codes = [plan["code"] for plan in response.data]

        self.assertNotIn("archived", returned_codes)

    def test_unauthenticated_user_cannot_view_plans(self):
        response = self.client.get(reverse("active-subscription-plans"))

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class AdminSubscriptionPlanAPITests(SubscriptionAPITestBase):

    def test_super_admin_can_list_all_plans(self):
        self.client.force_authenticate(user=self.super_admin)

        response = self.client.get(reverse("admin-subscription-plans"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_regular_user_cannot_list_admin_plans(self):
        self.client.force_authenticate(user=self.regular_user)

        response = self.client.get(reverse("admin-subscription-plans"))

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_super_admin_can_create_plan(self):
        self.client.force_authenticate(user=self.super_admin)

        response = self.client.post(
            reverse("admin-subscription-plans"),
            {
                "name": "Professional",
                "code": "professional",
                "description": "Professional subscription plan",
                "price_amount": 1000000,
                "currency": "NGN",
                "billing_interval": "monthly",
                "student_limit": 500,
                "is_active": True,
                "display_order": 3,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            SubscriptionPlan.objects.filter(code="professional").exists()
        )

    def test_regular_user_cannot_create_plan(self):
        self.client.force_authenticate(user=self.regular_user)

        response = self.client.post(
            reverse("admin-subscription-plans"),
            {
                "name": "Unauthorized Plan",
                "code": "unauthorized",
                "price_amount": 100000,
                "currency": "NGN",
                "billing_interval": "monthly",
                "student_limit": 10,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertFalse(
            SubscriptionPlan.objects.filter(code="unauthorized").exists()
        )

    def test_super_admin_can_update_plan(self):
        self.client.force_authenticate(user=self.super_admin)

        response = self.client.patch(
            reverse(
                "admin-subscription-plan-detail",
                kwargs={"id": self.active_plan.id},
            ),
            {"price_amount": 750000},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.active_plan.refresh_from_db()
        self.assertEqual(self.active_plan.price_amount, 750000)

    def test_regular_user_cannot_update_plan(self):
        self.client.force_authenticate(user=self.regular_user)

        response = self.client.patch(
            reverse(
                "admin-subscription-plan-detail",
                kwargs={"id": self.active_plan.id},
            ),
            {"price_amount": 750000},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.active_plan.refresh_from_db()
        self.assertEqual(self.active_plan.price_amount, 500000)


class AdminSubscriptionSettingsAPITests(SubscriptionAPITestBase):

    def test_super_admin_can_view_settings(self):
        self.client.force_authenticate(user=self.super_admin)

        response = self.client.get(reverse("admin-subscription-settings"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], 1)

    def test_regular_user_cannot_view_settings(self):
        self.client.force_authenticate(user=self.regular_user)

        response = self.client.get(reverse("admin-subscription-settings"))

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_super_admin_can_update_trial_settings(self):
        self.client.force_authenticate(user=self.super_admin)

        response = self.client.patch(
            reverse("admin-subscription-settings"),
            {
                "trial_enabled": True,
                "trial_duration_days": 14,
                "automatically_start_trial": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        settings = SubscriptionSettings.objects.get(pk=1)

        self.assertTrue(settings.trial_enabled)
        self.assertEqual(settings.trial_duration_days, 14)
        self.assertEqual(settings.updated_by, self.super_admin)

    def test_regular_user_cannot_update_settings(self):
        self.client.force_authenticate(user=self.regular_user)

        response = self.client.patch(
            reverse("admin-subscription-settings"),
            {
                "trial_enabled": True,
                "trial_duration_days": 14,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertFalse(
            SubscriptionSettings.objects.filter(
                trial_enabled=True
            ).exists()
        )