import datetime
import ssl
import threading
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer

import pytest
import requests
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from cartography.intel.bigfix.computers import _get_computer_details_raw_xml
from cartography.intel.bigfix.computers import _get_computer_list_raw_xml

COMPUTER_LIST = b'<BESAPI><Computer Resource="r"><ID>1</ID></Computer></BESAPI>'
REQUESTS = [
    pytest.param(
        lambda url, ca_bundle: _get_computer_list_raw_xml(url, {}, ca_bundle),
        id="list",
    ),
    pytest.param(
        lambda url, ca_bundle: _get_computer_details_raw_xml(url, {}, "1", ca_bundle),
        id="details",
    ),
]
NOW = datetime.datetime.now(datetime.timezone.utc)


def _name(common_name):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])


def _private_ca():
    key = ec.generate_private_key(ec.SECP256R1())
    cert = (
        x509.CertificateBuilder()
        .subject_name(_name("BigFix test CA"))
        .issuer_name(_name("BigFix test CA"))
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(NOW - datetime.timedelta(days=1))
        .not_valid_after(NOW + datetime.timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=False,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(key.public_key()),
            False,
        )
        .sign(key, hashes.SHA256())
    )
    return key, cert


def _server_cert(ca_key, ca_cert, hostname, not_after):
    key = ec.generate_private_key(ec.SECP256R1())
    cert = (
        x509.CertificateBuilder()
        .subject_name(_name(hostname))
        .issuer_name(ca_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(NOW - datetime.timedelta(days=2))
        .not_valid_after(not_after)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(hostname)]), False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    return key, cert


def _pem(cert):
    return cert.public_bytes(serialization.Encoding.PEM)


class _ComputerList(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(COMPUTER_LIST)

    def log_message(self, *args):
        pass


@pytest.fixture
def bigfix(tmp_path):
    """Serve the computer list over TLS with a certificate from a private CA."""
    ca_key, ca_cert = _private_ca()
    ca_bundle = tmp_path / "ca.pem"
    ca_bundle.write_bytes(_pem(ca_cert))
    servers = []

    def serve(hostname="localhost", not_after=NOW + datetime.timedelta(days=1)):
        key, cert = _server_cert(ca_key, ca_cert, hostname, not_after)
        cert_file = tmp_path / f"{len(servers)}.pem"
        cert_file.write_bytes(
            _pem(cert)
            + key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ),
        )
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert_file)
        server = ThreadingHTTPServer(("localhost", 0), _ComputerList)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"https://localhost:{server.server_address[1]}"

    yield serve, str(ca_bundle)
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("fetch", REQUESTS)
def test_private_ca_bundle_is_trusted(bigfix, fetch):
    serve, ca_bundle = bigfix

    assert fetch(serve(), ca_bundle) == COMPUTER_LIST.decode()


@pytest.mark.parametrize("fetch", REQUESTS)
@pytest.mark.parametrize(
    ("server", "use_ca_bundle"),
    [
        pytest.param({}, False, id="untrusted"),
        pytest.param({"hostname": "bigfix.example.com"}, True, id="hostname-mismatch"),
        pytest.param(
            {"not_after": NOW - datetime.timedelta(days=1)},
            True,
            id="expired",
        ),
    ],
)
def test_unverifiable_certificate_is_refused(bigfix, fetch, server, use_ca_bundle):
    serve, ca_bundle = bigfix

    with pytest.raises(requests.exceptions.SSLError):
        fetch(serve(**server), ca_bundle if use_ca_bundle else None)
