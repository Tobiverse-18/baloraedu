from rest_framework import serializers


class SchoolCheckoutSerializer(serializers.Serializer):
    """
    Validate the only value the frontend is allowed to submit:
    the UUID of the selected subscription plan.
    """

    plan_id = serializers.UUIDField(required=True)