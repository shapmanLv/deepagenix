import getpass

from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal
from app.models import Admin


def create_admin(username: str, password: str) -> bool:
    if not username or len(username) > 128 or len(password) < 12:
        raise ValueError("账号不能为空，密码至少需要 12 个字符")
    with SessionLocal.begin() as session:
        if session.scalar(select(Admin.id).limit(1)) is not None:
            return False
        session.add(Admin(id=1, username=username, password_hash=PasswordHash.recommended().hash(password)))
        try:
            session.flush()
        except IntegrityError:
            return False
    return True


def main():
    username = input("管理员账号: ").strip()
    password = getpass.getpass("管理员密码（至少 12 个字符）: ")
    if password != getpass.getpass("再次输入密码: "):
        raise SystemExit("两次密码不一致")
    if not create_admin(username, password):
        raise SystemExit("管理员已存在，未修改现有账号")
    print("管理员已创建")


if __name__ == "__main__":
    main()
