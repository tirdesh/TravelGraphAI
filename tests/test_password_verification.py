"""
Test password verification with generated hashes
"""
import bcrypt

# Test data
test_users = [
    ('hotragn', '$2b$12$bjpBx12JGaFsbfydE0VSYuZ8uajUb5QQnR9OJkl8cdOg9xVYfD7ca'),
    ('tirdesh', '$2b$12$G6CVfgh4pm87aK/Pdr1ZhezFLuEMCWGHQCDZX/OXsu4etn45qs2qW'),
    ('amantha', '$2b$12$jqanY8maRq7TUytaFCzBrOs0iJov4.E0nrCi./MEjS2SbLIaRI81m'),
]

print("Testing password verification...")
print("=" * 60)

for password, hash_value in test_users:
    try:
        result = bcrypt.checkpw(password.encode('utf-8'), hash_value.encode('utf-8'))
        status = "PASS" if result else "FAIL"
        print(f"{password}: {status}")
    except Exception as e:
        print(f"{password}: ERROR - {e}")

print("=" * 60)

# Also test generating a fresh hash and verifying it
print("\nGenerating fresh hash for 'hotragn':")
fresh_hash = bcrypt.hashpw('hotragn'.encode('utf-8'), bcrypt.gensalt(rounds=12)).decode('utf-8')
print(f"Hash: {fresh_hash}")
verify_result = bcrypt.checkpw('hotragn'.encode('utf-8'), fresh_hash.encode('utf-8'))
print(f"Verification: {'PASS' if verify_result else 'FAIL'}")
