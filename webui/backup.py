"""Encrypt the CT installer's tar stream. Recovery publishes only a verified new archive."""
import argparse
import base64
import os
from pathlib import Path
import sys
import tempfile

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

HEADER = b"PD-ARCHIVE-1\n"


def key():
    raw = base64.b64decode(os.environ["FDB_SECRET_KEY"], altchars=b"-_", validate=True)
    if len(raw) != 32:
        raise ValueError
    return algorithms.AES(HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                                info=HEADER).derive(raw))


def seal(source, output):
    nonce = os.urandom(12)
    worker = Cipher(key(), modes.GCM(nonce)).encryptor()
    worker.authenticate_additional_data(HEADER)
    output.write(HEADER + nonce)
    for block in iter(lambda: source.read(1024 * 1024), b""):
        output.write(worker.update(block))
    output.write(worker.finalize() + worker.tag)


def verify(source, output=None):
    if source.read(len(HEADER)) != HEADER:
        raise ValueError
    nonce = source.read(12)
    start = source.tell()
    end = source.seek(-16, 2)
    if end <= start:
        raise ValueError
    worker = Cipher(key(), modes.GCM(nonce, source.read(16))).decryptor()
    worker.authenticate_additional_data(HEADER)
    source.seek(start)
    while source.tell() < end:
        block = source.read(min(1024 * 1024, end - source.tell()))
        if not block:
            raise ValueError
        data = worker.update(block)
        if output:
            output.write(data)
    worker.finalize()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["seal", "verify", "recover"])
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", nargs="?", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.command == "seal":
        with args.archive.open("xb") as target:
            seal(sys.stdin.buffer, target)
            target.flush()
            os.fsync(target.fileno())
        return
    with args.archive.open("rb") as source:
        if args.command == "verify":
            verify(source)
            return
        if not args.output:
            parser.error("Provide a new output file.")
        with tempfile.NamedTemporaryFile(dir=args.output.parent) as temp:
            verify(source, temp)
            temp.flush()
            os.fsync(temp.fileno())
            os.link(temp.name, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, InvalidTag, KeyError, ValueError):
        sys.exit("Backup failed. Check path, space, key and archive integrity.")
