"""Generate the local self-signed TLS certificate used by the bridge.

Usage:
    python bridge/make_cert.py [--data-dir PATH]

Requires `cryptography`. The private key is written to <data>/key.pem and
must never be committed or shared. Trust the generated cert.cer only on
machines where this local bridge runs.
"""
import argparse
import datetime
import ipaddress
import os
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default=os.environ.get("TA_LOCAL_DATA", os.path.join(ROOT, "data")))
    args = parser.parse_args()
    out_dir = os.path.abspath(args.data_dir)
    os.makedirs(out_dir, exist_ok=True)

    now = datetime.datetime.now(datetime.timezone.utc)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "TypeAnything Local Translation Proxy"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "TypeAnything Local"),
    ])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, content_commitment=False, key_encipherment=True,
                data_encipherment=False, key_agreement=False, key_cert_sign=True,
                crl_sign=False, encipher_only=False, decipher_only=False),
            critical=True,
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName("localhost"),
                x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
            ]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )

    key_path = os.path.join(out_dir, "key.pem")
    cert_path = os.path.join(out_dir, "cert.pem")
    der_path = os.path.join(out_dir, "cert.cer")
    with open(key_path, "wb") as f:
        f.write(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ))
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(der_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.DER))

    print("Generated:", out_dir)
    print("Certificate:", cert_path)
    print("Private key:", key_path)
    print("DER certificate:", der_path)
    print("SHA1:", cert.fingerprint(hashes.SHA1()).hex())
    print("Windows trust command:")
    print(f'  certutil -user -addstore Root "{der_path}"')


if __name__ == "__main__":
    try:
        main()
    except ImportError as exc:
        print("Missing dependency:", exc, file=sys.stderr)
        print("Install with: python -m pip install cryptography", file=sys.stderr)
        raise SystemExit(1)
