
import re

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.db import transaction, IntegrityError

from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed

from .models import User, Role


class RegisterSerializer(serializers.ModelSerializer):

    first_name = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=150
    )

    last_name = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=150
    )

    username = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        max_length=150
    )

    email = serializers.EmailField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        max_length=254
    )

    phone_country = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        min_length=2,
        max_length=2
    )

    phone_number = serializers.CharField(
        required=False,
        allow_blank=True,
        trim_whitespace=True,
        max_length=16
    )

    password = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False
    )

    password_confirm = serializers.CharField(
        write_only=True,
        required=True,
        trim_whitespace=False
    )

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "username",
            "email",
            "phone_country",
            "phone_number",
            "password",
            "password_confirm",
        ]

    def validate_name(self, value):
        value = value.strip()

        if not re.fullmatch(r"[^\W\d_]+(?: [^\W\d_]+)*", value):
            raise serializers.ValidationError(
                "این فیلد فقط می‌تواند شامل حروف و فاصله بین کلمات باشد."
            )

        return value

    def validate_first_name(self, value):
        return self.validate_name(value)

    def validate_last_name(self, value):
        return self.validate_name(value)

    def validate_username(self, value):
        value = value.strip().lower()

        pattern = r"[a-z0-9@.\-_:\\|/~`'\"^=;]+"

        if not re.fullmatch(pattern, value):
            raise serializers.ValidationError(
                "نام کاربری فقط می‌تواند شامل حروف انگلیسی، اعداد و نمادهای مجاز باشد."
            )

        if User.objects.filter(
            Q(username__iexact=value) |
            Q(email__iexact=value)
        ).exists():
            raise serializers.ValidationError(
                "این نام کاربری قبلاً به‌عنوان نام کاربری یا ایمیل استفاده شده است."
            )

        return value

    def validate_email(self, value):
        value = value.strip().lower()

        if User.objects.filter(
            Q(email__iexact=value) |
            Q(username__iexact=value)
        ).exists():
            raise serializers.ValidationError(
                "این ایمیل قبلاً به‌عنوان ایمیل یا نام کاربری استفاده شده است."
            )

        return value

    def validate_phone_country(self, value):
        value = value.upper()

        if value and value not in phonenumbers.SUPPORTED_REGIONS:
            raise serializers.ValidationError(
                "کد کشور معتبر نیست."
            )

        return value

    def validate(self, attributes):

        # Check that the two passwords match.
        if attributes["password"] != attributes["password_confirm"]:
            raise serializers.ValidationError({
                "password_confirm": "تکرار رمز عبور با رمز عبور یکسان نیست."
            })

        # Validate phone number if provided.
        phone_country = attributes.get("phone_country", "").strip().upper()
        phone_value = attributes.get("phone_number", "").strip()

        # Both fields must be provided together or omitted together.
        if bool(phone_country) != bool(phone_value):
            raise serializers.ValidationError({
                "phone_number": "برای ثبت شماره تلفن، واردکردن کد کشور نیز الزامی است."
            })

        if phone_country and phone_value:

            if not re.fullmatch(r"[0-9]+", phone_value):
                raise serializers.ValidationError({
                    "phone_number": "شماره تلفن فقط باید شامل اعداد انگلیسی باشد."
                })

            try:
                phone = phonenumbers.parse(
                    phone_value,
                    phone_country
                )
            except NumberParseException:
                raise serializers.ValidationError({
                    "phone_number": "ساختار شماره تلفن معتبر نیست."
                })

            if not phonenumbers.is_valid_number(phone):
                raise serializers.ValidationError({
                    "phone_number": "شماره تلفن برای کشور انتخاب‌شده معتبر نیست."
                })

            # Convert phone number to international E.164 format.
            attributes["phone_number"] = phonenumbers.format_number(
                phone,
                PhoneNumberFormat.E164
            )

        else:
            attributes.pop("phone_number", None)
            attributes.pop("phone_country", None)

        # Validate password using all configured Django validators.
        temporary_user = User(
            first_name=attributes["first_name"],
            last_name=attributes["last_name"],
            username=attributes["username"],
            email=attributes["email"]
        )

        try:
            validate_password(
                attributes["password"],
                user=temporary_user
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                "password": list(error.messages)
            })

        return attributes

    def create(self, validated_data):

        validated_data.pop("password_confirm")
        validated_data.pop("phone_country", None)

        try:
            with transaction.atomic():

                role = Role.objects.get(code="NORMAL_USER")

                user = User.objects.create_user(
                    role=role,
                    **validated_data
                )

                return user

        except Role.DoesNotExist:
            raise serializers.ValidationError(
                "نقش پیش‌فرض کاربران در سیستم تعریف نشده است. لطفاً با مدیر سیستم تماس بگیرید."
            )

        except IntegrityError:
            raise serializers.ValidationError({
                "non_field_errors": [
                    "ثبت‌نام با این نام کاربری یا ایمیل امکان‌پذیر نیست؛ ممکن است قبلاً ثبت شده باشد."
                ]
            })


class LoginSerializer(serializers.Serializer):

    identifier = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        max_length=254
    )

    password = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=False,
        write_only=True
    )

    def validate(self, attributes):

        identifier = attributes["identifier"].strip()
        user_password = attributes["password"]

        users = list(
            User.objects.filter(
                Q(username__iexact=identifier) |
                Q(email__iexact=identifier)
            )[:2]
        )

        if len(users) != 1:
            raise AuthenticationFailed(
                "نام کاربری، ایمیل یا رمز عبور اشتباه است."
            )

        user = users[0]

        if not user.check_password(user_password) or not user.is_active:
            raise AuthenticationFailed(
                "نام کاربری، ایمیل یا رمز عبور اشتباه است."
            )

        attributes["user"] = user

        return attributes