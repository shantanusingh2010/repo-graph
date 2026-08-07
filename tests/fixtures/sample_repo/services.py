from models import UserModel, create_default_user


class UserService:
    def __init__(self):
        self.user = create_default_user()

    def get_user(self):
        return self.user

    def rename_user(self, new_name):
        self.user.name = new_name
        self.user.save()
