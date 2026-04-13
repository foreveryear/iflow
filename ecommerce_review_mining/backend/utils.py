import hashlib

def md5_encrypt(password):
    return hashlib.md5(password.encode('utf-8')).hexdigest()
