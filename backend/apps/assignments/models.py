import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.schools.models import School
from apps.academics.models import ClassLevel


class Assignment(models.Model):
    """
    An assignment created by school staff for an entire class level.

    Every section under the selected class level receives the assignment.
    For example, an assignment for Primary 1 is visible to students in
    both Primary 1A and Primary 1B.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="assignments",
    )

    class_level = models.ForeignKey(
        ClassLevel,
        on_delete=models.PROTECT,
        related_name="assignments",
    )

    image = models.ImageField(
        upload_to="assignments/images/",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_assignments",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["school", "class_level", "created_at"],
                name="assignment_school_level_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if self.school_id and self.class_level_id:
            if self.school_id != self.class_level.school_id:
                raise ValidationError({
                    "class_level": (
                        "This class level does not belong to this school."
                    )
                })

            if not self.class_level.is_active:
                raise ValidationError({
                    "class_level": (
                        "Assignments cannot be created for an inactive "
                        "class level."
                    )
                })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"Assignment for {self.class_level.name} "
            f"at {self.school.name}"
        )