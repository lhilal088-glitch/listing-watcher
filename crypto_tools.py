"""Lock / unlock files with a password (AES-256-GCM). Used so the directory and daily report can sit online without exposing phone numbers.
   python crypto_tools.py decrypt data/master_compact.enc data/master_compact.json     (password in env LW_PASSWORD)"""
import sys, os
from report import encrypt_bytes, decrypt_bytes
if __name__ == '__main__':
    cmd, src, dst = sys.argv[1:4]; pw = os.environ.get('LW_PASSWORD', '')
    if len(pw) < 12: sys.exit('Set LW_PASSWORD to a password of at least 12 characters.')
    data = open(src, 'rb').read()
    open(dst, 'wb').write(encrypt_bytes(data, pw) if cmd == 'encrypt' else decrypt_bytes(data, pw))
    print(cmd + 'ed', src, '->', dst)
