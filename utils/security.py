# utils/security.py
import re
from werkzeug.security import generate_password_hash, check_password_hash

class PasswordPolicy:
    MIN_LENGTH = 12
    REQUIRE_UPPERCASE = True
    REQUIRE_LOWERCASE = True
    REQUIRE_NUMBERS = True
    REQUIRE_SPECIAL = True
    SPECIAL_CHARS = r'[!@#$%^&*(),.?":{}|<>]'

    @classmethod
    def validate_password(cls, password: str) -> tuple[bool, str]:
        if len(password) < cls.MIN_LENGTH:
            return False, f"Password must be at least {cls.MIN_LENGTH} characters long"
        if cls.REQUIRE_UPPERCASE and not re.search(r'[A-Z]', password):
            return False, "Password must contain at least one uppercase letter"
        if cls.REQUIRE_LOWERCASE and not re.search(r'[a-z]', password):
            return False, "Password must contain at least one lowercase letter"
        if cls.REQUIRE_NUMBERS and not re.search(r'[0-9]', password):
            return False, "Password must contain at least one number"
        if cls.REQUIRE_SPECIAL and not re.search(cls.SPECIAL_CHARS, password):
            return False, f"Password must contain at least one special character: {cls.SPECIAL_CHARS}"
        return True, ""

    @staticmethod
    def hash_password(password: str) -> str:
        return generate_password_hash(password)

    @staticmethod
    def check_password(hashed_password: str, password: str) -> bool:
        return check_password_hash(hashed_password, password)