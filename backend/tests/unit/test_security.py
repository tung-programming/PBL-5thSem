from app.auth.security import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hash_is_not_plaintext_and_verifies():
    hashed = hash_password("correct-horse-battery-staple")
    assert hashed != "correct-horse-battery-staple"
    assert verify_password("correct-horse-battery-staple", hashed)
    assert not verify_password("wrong-password", hashed)


def test_jwt_contains_subject_and_role():
    token, lifetime = create_access_token("00000000-0000-0000-0000-000000000001", "USER")
    claims = decode_access_token(token)
    assert claims["sub"].endswith("0001")
    assert claims["role"] == "USER"
    assert lifetime > 0
