from werkzeug.security import generate_password_hash # type: ignore
from Model.User import User   # change this import

def create_user():
    print("=== Create New User ===")

    username = input("Username: ").strip()
    password = input("Password: ").strip()

    if not username or not password:
        print("Username and password cannot be empty")
        return

    # hash password
    password_hash = generate_password_hash(password)

    # create user in DB
    user_id = User.create(username, password_hash)

    if user_id:
        print(f"User created successfully! ID = {user_id}")
    else:
        print("User already exists")

if __name__ == "__main__":
    create_user()