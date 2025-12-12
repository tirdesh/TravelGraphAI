"""
Generate bcrypt password hashes for sample users
Run this to get the correct password hashes for the SQL script
"""
import bcrypt

# List of users with their passwords (password = username)
users = [
    ('hotragn', 'hotragn'),
    ('tirdesh', 'tirdesh'),
    ('amantha', 'amantha'),
    ('nidhi', 'nidhi'),
    ('alice', 'alice'),
    ('bob', 'bob')
]

print("=" * 80)
print("PASSWORD HASHES FOR SQL SCRIPT")
print("=" * 80)
print()

for username, password in users:
    # Generate bcrypt hash
    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    print(f"-- User: {username} (password: {password})")
    print(f"Password hash: {password_hash}")
    print()

print("=" * 80)
print("COPY THESE HASHES INTO YOUR SQL SCRIPT")
print("Replace the password_hash values in the INSERT statements")
print("=" * 80)
