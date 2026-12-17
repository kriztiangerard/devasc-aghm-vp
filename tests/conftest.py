"""Shared test fixture: the mock API over real HTTPS on localhost."""
import datetime
import ipaddress
import threading

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from werkzeug.serving import make_server

from mock_api.app import create_app


def make_certificate(folder):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder()
            .subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName(
                [x509.DNSName("localhost"),
                 x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),
                           critical=False)
            .sign(key, hashes.SHA256()))
    cert_file, key_file = folder / "cert.pem", folder / "key.pem"
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()))
    return str(cert_file), str(key_file)


@pytest.fixture
def https_api(tmp_path, monkeypatch):
    """A running mock API over HTTPS. Yields (url, CA file, ticket list)."""
    monkeypatch.setenv("NO_PROXY", "localhost")
    cert, key = make_certificate(tmp_path)
    tickets = [
        {"id": "REQ-001", "type": "vlan", "vlan_id": 110, "name": "SALES", "status": "pending"},
        {"id": "REQ-002", "type": "vlan", "vlan_id": 1002, "name": "BAD", "status": "pending"},
        {"id": "REQ-003", "type": "interface", "interface": "Loopback9",
         "description": "fails", "enabled": True, "status": "pending"}]
    server = make_server("127.0.0.1", 0, create_app(tickets), ssl_context=(cert, key))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"https://localhost:{server.server_port}", cert, tickets
    server.shutdown()
    server.server_close()
