from django.contrib.auth import get_user_model

from rest_framework import serializers

from apps.schools.models import SchoolMembership
from apps.academics.models import AcademicSession, SchoolClass, Subject
from apps.staff.models import (
    ClassTeacherAssignment,
    StaffDepartment,
    StaffProfile,
    SubjectTeacherAssignment,
)


User = get_user_model()


class StaffDepartmentSerializer(serializers.ModelSerializer):

    class Meta:
        model = StaffDepartment
        fields = [
            "id",
            "school",
            "name",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "school",
            "created_at",
            "updated_at",
        ]

    def validate_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Department name is required."
            )

        school = self.context.get("school")

        if school is None:
            raise serializers.ValidationError(
                "School context is required."
            )

        queryset = StaffDepartment.objects.filter(
            school=school,
            name__iexact=value,
        )

        if self.instance:
            queryset = queryset.exclude(
                pk=self.instance.pk,
            )

        if queryset.exists():
            raise serializers.ValidationError(
                "A department with this name already exists in this school."
            )

        return value

    def validate(self, attrs):
        if self.context.get("school") is None:
            raise serializers.ValidationError(
                "School context is required."
            )

        return attrs


class StaffProfileSerializer(serializers.ModelSerializer):

    department = serializers.PrimaryKeyRelatedField(
        queryset=StaffDepartment.objects.none(),
        required=False,
        allow_null=True,
    )

    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
    )

    roles = serializers.SerializerMethodField()

    class Meta:
        model = StaffProfile

        fields = [
            "id",
            "school",
            "staff_number",
            "first_name",
            "middle_name",
            "last_name",
            "full_name",
            "date_of_birth",
            "gender",
            "email",
            "phone_number",
            "alternative_phone_number",
            "address",
            "passport",
            "staff_type",
            "department",
            "job_title",
            "employment_type",
            "employment_date",
            "termination_date",
            "status",
            "user",
            "notes",
            "created_at",
            "updated_at",
            "roles",
        ]

        read_only_fields = [
            "id",
            "school",
            "full_name",
            "created_at",
            "updated_at",
        ]

    def get_fields(self):
        fields = super().get_fields()

        school = self.context.get("school")

        if school is not None:
            fields["department"].queryset = (
                StaffDepartment.objects.filter(
                    school=school,
                )
            )

        return fields

    def get_roles(self, obj):
        if not obj.user_id:
            return []

        return list(
            SchoolMembership.objects.filter(
                school_id=obj.school_id,
                user_id=obj.user_id,
                status=SchoolMembership.Status.ACTIVE,
            )
            .order_by("role")
            .values_list("role", flat=True)
        )

    def validate_staff_number(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Staff number is required."
            )

        school = self.context.get("school")

        if school is None:
            raise serializers.ValidationError(
                "School context is required."
            )

        queryset = StaffProfile.objects.filter(
            school=school,
            staff_number__iexact=value,
        )

        if self.instance:
            queryset = queryset.exclude(
                pk=self.instance.pk,
            )

        if queryset.exists():
            raise serializers.ValidationError(
                "A staff member with this staff number already exists."
            )

        return value

    def validate_first_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "First name is required."
            )

        return value

    def validate_middle_name(self, value):
        return value.strip()

    def validate_last_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Last name is required."
            )

        return value

    def validate_job_title(self, value):
        return value.strip()

    def validate(self, attrs):
        school = self.context.get("school")

        if school is None:
            raise serializers.ValidationError(
                "School context is required."
            )

        # Resolve the effective department, including partial updates.
        department = attrs.get(
            "department",
            self.instance.department if self.instance else None,
        )

        if department is not None:
            if department.school_id != school.id:
                raise serializers.ValidationError({
                    "department": (
                        "The department must belong to this school."
                    )
                })

            department_changed = (
                self.instance is None
                or self.instance.department_id != department.id
            )

            if department_changed and not department.is_active:
                raise serializers.ValidationError({
                    "department": (
                        "You cannot assign staff to an inactive department."
                    )
                })

        # Validate employment dates.
        employment_date = attrs.get(
            "employment_date",
            self.instance.employment_date if self.instance else None,
        )

        termination_date = attrs.get(
            "termination_date",
            self.instance.termination_date if self.instance else None,
        )

        if (
            employment_date
            and termination_date
            and termination_date < employment_date
        ):
            raise serializers.ValidationError({
                "termination_date": (
                    "Termination date cannot be before the employment date."
                )
            })

        # Resolve effective staff type and linked user.
        staff_type = attrs.get(
            "staff_type",
            self.instance.staff_type if self.instance
            else StaffProfile.StaffType.NON_TEACHING,
        )

        user = attrs.get(
            "user",
            self.instance.user if self.instance else None,
        )

        if user is not None:
            if staff_type == StaffProfile.StaffType.TEACHING:
                allowed_roles = [
                    SchoolMembership.Role.TEACHER,
                    SchoolMembership.Role.PRINCIPAL,
                    SchoolMembership.Role.HEADMASTER,
                    SchoolMembership.Role.HEADMISTRESS,
                    SchoolMembership.Role.HEAD_OF_SCHOOL,
                    SchoolMembership.Role.VICE_PRINCIPAL,
                ]
            else:
                allowed_roles = [
                    SchoolMembership.Role.SCHOOL_OWNER,
                    SchoolMembership.Role.SCHOOL_ADMIN,
                    SchoolMembership.Role.HEADMASTER,
                    SchoolMembership.Role.HEADMISTRESS,
                    SchoolMembership.Role.HEAD_OF_SCHOOL,
                    SchoolMembership.Role.PRINCIPAL,
                    SchoolMembership.Role.VICE_PRINCIPAL,
                    SchoolMembership.Role.IT_ADMINISTRATOR,
                    SchoolMembership.Role.ACCOUNTANT,
                    SchoolMembership.Role.STAFF,
                ]

            membership_exists = SchoolMembership.objects.filter(
                school=school,
                user=user,
                role__in=allowed_roles,
                status=SchoolMembership.Status.ACTIVE,
            ).exists()

            if not membership_exists:
                raise serializers.ValidationError({
                    "user": (
                        "The linked account must have a compatible "
                        "employee membership in this school."
                    )
                })

            # Prevent linking one portal account to multiple profiles
            # within the same school.
            duplicate_user = StaffProfile.objects.filter(
                school=school,
                user=user,
            )

            if self.instance:
                duplicate_user = duplicate_user.exclude(
                    pk=self.instance.pk,
                )

            if duplicate_user.exists():
                raise serializers.ValidationError({
                    "user": (
                        "This account is already linked to another "
                        "staff profile in this school."
                    )
                })

        return attrs

class ClassTeacherAssignmentSerializer(serializers.ModelSerializer):

    staff = serializers.PrimaryKeyRelatedField(
        queryset=StaffProfile.objects.none(),
    )

    school_class = serializers.PrimaryKeyRelatedField(
        queryset=SchoolClass.objects.none(),
    )

    session = serializers.PrimaryKeyRelatedField(
        queryset=AcademicSession.objects.none(),
    )

    staff_name = serializers.CharField(
        source="staff.full_name",
        read_only=True,
    )

    class_name = serializers.CharField(
        source="school_class.full_name",
        read_only=True,
    )

    session_name = serializers.CharField(
        source="session.name",
        read_only=True,
    )

    class Meta:
        model = ClassTeacherAssignment
        validators = []

        fields = [
            "id",
            "school",
            "staff",
            "staff_name",
            "school_class",
            "class_name",
            "session",
            "session_name",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "school",
            "staff_name",
            "class_name",
            "session_name",
            "created_at",
            "updated_at",
        ]

    def get_fields(self):
        fields = super().get_fields()

        school = self.context.get("school")

        if school is not None:
            fields["staff"].queryset = StaffProfile.objects.filter(
                school=school,
                staff_type=StaffProfile.StaffType.TEACHING,
            )

            fields["school_class"].queryset = SchoolClass.objects.filter(
                school=school,
            )

            fields["session"].queryset = AcademicSession.objects.filter(
                school=school,
            )

        return fields

    def validate(self, attrs):
        school = self.context.get("school")

        if school is None:
            raise serializers.ValidationError(
                "School context is required."
            )

        staff = attrs.get(
            "staff",
            self.instance.staff if self.instance else None,
        )

        school_class = attrs.get(
            "school_class",
            self.instance.school_class if self.instance else None,
        )

        session = attrs.get(
            "session",
            self.instance.session if self.instance else None,
        )

        if not all([staff, school_class, session]):
            raise serializers.ValidationError(
                "Teacher, class and academic session are required."
            )

        if staff.school_id != school.id:
            raise serializers.ValidationError({
                "staff": "The teacher must belong to this school."
            })

        if staff.staff_type != StaffProfile.StaffType.TEACHING:
            raise serializers.ValidationError({
                "staff": "Only teaching staff can be assigned as class teachers."
            })

        staff_changed = (
            self.instance is None
            or self.instance.staff_id != staff.id
        )

        if (
            staff_changed
            and staff.status != StaffProfile.Status.ACTIVE
        ):
            raise serializers.ValidationError({
                "staff": "Only active teaching staff can receive new assignments."
            })

        if school_class.school_id != school.id:
            raise serializers.ValidationError({
                "school_class": "The class must belong to this school."
            })

        if not school_class.is_active:
            raise serializers.ValidationError({
                "school_class": "You cannot assign a class teacher to an inactive class."
            })

        if session.school_id != school.id:
            raise serializers.ValidationError({
                "session": "The academic session must belong to this school."
            })

        duplicate = ClassTeacherAssignment.objects.filter(
            school_class=school_class,
            session=session,
        )

        if self.instance:
            duplicate = duplicate.exclude(
                pk=self.instance.pk,
            )

        if duplicate.exists():
            raise serializers.ValidationError({
                "school_class": (
                    "This class already has a class teacher "
                    "for the selected academic session."
                )
            })

        return attrs

class SubjectTeacherAssignmentSerializer(serializers.ModelSerializer):

    staff = serializers.PrimaryKeyRelatedField(
        queryset=StaffProfile.objects.none(),
    )

    subject = serializers.PrimaryKeyRelatedField(
        queryset=Subject.objects.none(),
    )

    school_class = serializers.PrimaryKeyRelatedField(
        queryset=SchoolClass.objects.none(),
    )

    session = serializers.PrimaryKeyRelatedField(
        queryset=AcademicSession.objects.none(),
    )

    staff_name = serializers.CharField(
        source="staff.full_name",
        read_only=True,
    )

    subject_name = serializers.CharField(
        source="subject.name",
        read_only=True,
    )

    class_name = serializers.CharField(
        source="school_class.full_name",
        read_only=True,
    )

    session_name = serializers.CharField(
        source="session.name",
        read_only=True,
    )

    class Meta:
        model = SubjectTeacherAssignment

        fields = [
            "id",
            "school",
            "staff",
            "staff_name",
            "subject",
            "subject_name",
            "school_class",
            "class_name",
            "session",
            "session_name",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "school",
            "staff_name",
            "subject_name",
            "class_name",
            "session_name",
            "created_at",
            "updated_at",
        ]

    def get_fields(self):
        fields = super().get_fields()

        school = self.context.get("school")

        if school is not None:
            fields["staff"].queryset = StaffProfile.objects.filter(
                school=school,
                staff_type=StaffProfile.StaffType.TEACHING,
            )

            fields["subject"].queryset = Subject.objects.filter(
                school=school,
            )

            fields["school_class"].queryset = SchoolClass.objects.filter(
                school=school,
            )

            fields["session"].queryset = AcademicSession.objects.filter(
                school=school,
            )

        return fields

    def validate(self, attrs):
        school = self.context.get("school")

        if school is None:
            raise serializers.ValidationError(
                "School context is required."
            )

        staff = attrs.get(
            "staff",
            self.instance.staff if self.instance else None,
        )

        subject = attrs.get(
            "subject",
            self.instance.subject if self.instance else None,
        )

        school_class = attrs.get(
            "school_class",
            self.instance.school_class if self.instance else None,
        )

        session = attrs.get(
            "session",
            self.instance.session if self.instance else None,
        )

        if not all([staff, subject, school_class, session]):
            raise serializers.ValidationError(
                "Teacher, subject, class and academic session are required."
            )

        if staff.school_id != school.id:
            raise serializers.ValidationError({
                "staff": "The teacher must belong to this school."
            })

        if staff.staff_type != StaffProfile.StaffType.TEACHING:
            raise serializers.ValidationError({
                "staff": "Only teaching staff can receive subject assignments."
            })

        staff_changed = (
            self.instance is None
            or self.instance.staff_id != staff.id
        )

        if (
            staff_changed
            and staff.status != StaffProfile.Status.ACTIVE
        ):
            raise serializers.ValidationError({
                "staff": "Only active teaching staff can receive new assignments."
            })

        if subject.school_id != school.id:
            raise serializers.ValidationError({
                "subject": "The subject must belong to this school."
            })

        if not subject.is_active:
            raise serializers.ValidationError({
                "subject": "You cannot assign teachers to an inactive subject."
            })

        if school_class.school_id != school.id:
            raise serializers.ValidationError({
                "school_class": "The class must belong to this school."
            })

        if not school_class.is_active:
            raise serializers.ValidationError({
                "school_class": "You cannot assign teachers to an inactive class."
            })

        if session.school_id != school.id:
            raise serializers.ValidationError({
                "session": "The academic session must belong to this school."
            })

        duplicate = SubjectTeacherAssignment.objects.filter(
            staff=staff,
            subject=subject,
            school_class=school_class,
            session=session,
        )

        if self.instance:
            duplicate = duplicate.exclude(
                pk=self.instance.pk,
            )

        if duplicate.exists():
            raise serializers.ValidationError({
                "staff": (
                    "This teacher is already assigned to this subject "
                    "in this class for the selected academic session."
                )
            })

        return attrs