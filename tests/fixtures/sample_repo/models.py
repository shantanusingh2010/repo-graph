class UserModel:
    def __init__(self, name):
        self.name = name

    def save(self):
        pass


class AdminModel(UserModel):
    def promote(self):
        pass


def create_default_user():
    return UserModel("default")
