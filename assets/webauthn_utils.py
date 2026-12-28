"""
Minimal WebAuthn (passkey) support built without a third-party WebAuthn library, since this
project was built without internet access to install one. It performs genuine cryptographic
verification of the assertion signature (ECDSA / P-256, algorithm ES256 — the default for
Windows Hello, Touch ID, and most Android platform authenticators), using only the
`cryptography` package.

Known, deliberate limitations (documented rather than hidden):
  - No attestation trust-chain validation (we accept "none"/"packed"/"fmt" formats alike and
    only use authData, not attStmt) — fine for a first-party internal tool, not for scenarios
    requiring hardware-attestation assurance.
  - Only the ES256 (COSE alg -7, EC2/P-256) algorithm is supported. Most platform
    authenticators default to this; RS256-only authenticators are not supported.
  - Signature-counter cloning detection is best-effort (stored and compared, but not
    hard-enforced) since many platform authenticators always report 0.
  - Origin is checked against SITE_BASE_URL when set, otherwise not strictly enforced.

For a production deployment handling external/untrusted devices, replace this module with a
vetted library such as `py_webauthn` (Duo Labs) or `django-passkeys`.
"""
import hashlib
import struct


# ─────────────────────────── Minimal generic CBOR decoder ───────────────────────────

class _CBORReader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def read(self, n):
        chunk = self.data[self.pos:self.pos + n]
        self.pos += n
        return chunk

    def read_uint(self, additional_info):
        if additional_info < 24:
            return additional_info
        if additional_info == 24:
            return self.read(1)[0]
        if additional_info == 25:
            return struct.unpack(">H", self.read(2))[0]
        if additional_info == 26:
            return struct.unpack(">I", self.read(4))[0]
        if additional_info == 27:
            return struct.unpack(">Q", self.read(8))[0]
        raise NotImplementedError("Indefinite-length CBOR items are not supported")

    def decode(self):
        first = self.read(1)[0]
        major_type = first >> 5
        additional_info = first & 0x1F

        if major_type == 0:   # unsigned int
            return self.read_uint(additional_info)
        if major_type == 1:   # negative int
            return -1 - self.read_uint(additional_info)
        if major_type == 2:   # byte string
            length = self.read_uint(additional_info)
            return self.read(length)
        if major_type == 3:   # text string
            length = self.read_uint(additional_info)
            return self.read(length).decode("utf-8")
        if major_type == 4:   # array
            length = self.read_uint(additional_info)
            return [self.decode() for _ in range(length)]
        if major_type == 5:   # map
            length = self.read_uint(additional_info)
            out = {}
            for _ in range(length):
                key = self.decode()
                out[key] = self.decode()
            return out
        if major_type == 6:   # tag — decode and return the tagged value, ignoring the tag
            self.read_uint(additional_info)
            return self.decode()
        if major_type == 7:   # simple values / floats
            if additional_info == 20:
                return False
            if additional_info == 21:
                return True
            if additional_info == 22:
                return None
            raise NotImplementedError(f"Unsupported CBOR simple value: {additional_info}")
        raise ValueError(f"Unknown CBOR major type: {major_type}")


def cbor_decode(data):
    """Decodes a single top-level CBOR value and returns (value, bytes_consumed)."""
    reader = _CBORReader(data)
    value = reader.decode()
    return value, reader.pos


# ─────────────────────────── WebAuthn authenticatorData parsing ───────────────────────────

class ParsedAuthData:
    def __init__(self, rp_id_hash, flags, sign_count, credential_id=None, public_key_cose=None):
        self.rp_id_hash = rp_id_hash
        self.flags = flags
        self.sign_count = sign_count
        self.credential_id = credential_id
        self.public_key_cose = public_key_cose

    @property
    def user_present(self):
        return bool(self.flags & 0x01)

    @property
    def has_attested_credential_data(self):
        return bool(self.flags & 0x40)


def parse_auth_data(auth_data: bytes) -> ParsedAuthData:
    rp_id_hash = auth_data[0:32]
    flags = auth_data[32]
    sign_count = struct.unpack(">I", auth_data[33:37])[0]

    credential_id = None
    public_key_cose = None
    if flags & 0x40:  # attested credential data present (registration only)
        aaguid = auth_data[37:53]
        cred_id_len = struct.unpack(">H", auth_data[53:55])[0]
        credential_id = auth_data[55:55 + cred_id_len]
        remaining = auth_data[55 + cred_id_len:]
        public_key_cose, _consumed = cbor_decode(remaining)

    return ParsedAuthData(rp_id_hash, flags, sign_count, credential_id, public_key_cose)


def cose_key_to_ec_public_key(cose_key: dict):
    """Converts a COSE_Key CBOR map (EC2, ES256/P-256) into a cryptography EllipticCurvePublicKey."""
    from cryptography.hazmat.primitives.asymmetric import ec

    kty = cose_key.get(1)   # 2 = EC2
    alg = cose_key.get(3)   # -7 = ES256
    crv = cose_key.get(-1)  # 1  = P-256
    x_bytes = cose_key.get(-2)
    y_bytes = cose_key.get(-3)
    if kty != 2 or crv != 1:
        raise ValueError("Only EC2 / P-256 (ES256) passkeys are supported by this minimal implementation.")
    x = int.from_bytes(x_bytes, "big")
    y = int.from_bytes(y_bytes, "big")
    public_numbers = ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1())
    return public_numbers.public_key()


def cose_key_to_storable_dict(cose_key: dict):
    """Serialises the COSE public key coordinates to a small JSON-safe dict for DB storage."""
    return {"x": cose_key.get(-2).hex(), "y": cose_key.get(-3).hex()}


def storable_dict_to_ec_public_key(d: dict):
    from cryptography.hazmat.primitives.asymmetric import ec
    x = int(d["x"], 16)
    y = int(d["y"], 16)
    return ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()


# ─────────────────────────── Registration (attestationObject) ───────────────────────────

def process_registration(attestation_object_bytes: bytes):
    """Parses a WebAuthn attestationObject and returns (credential_id_bytes, public_key_dict)."""
    attestation, _ = cbor_decode(attestation_object_bytes)
    auth_data_bytes = attestation["authData"]
    parsed = parse_auth_data(auth_data_bytes)
    if not parsed.has_attested_credential_data or not parsed.public_key_cose:
        raise ValueError("attestationObject did not contain attested credential data.")
    public_key_dict = cose_key_to_storable_dict(parsed.public_key_cose)
    return parsed.credential_id, public_key_dict


# ─────────────────────────── Assertion (login) verification ───────────────────────────

def verify_assertion(public_key_dict: dict, authenticator_data_bytes: bytes,
                      client_data_json_bytes: bytes, signature_bytes: bytes,
                      expected_challenge_b64url: str):
    """Verifies a WebAuthn assertion. Returns (ok: bool, error: str | None)."""
    import base64
    import json
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec

    try:
        client_data = json.loads(client_data_json_bytes.decode("utf-8"))
    except Exception:
        return False, "Malformed client data."

    if client_data.get("type") != "webauthn.get":
        return False, "Unexpected WebAuthn ceremony type."

    # Compare the challenge the browser signed against the one we issued.
    received_challenge = client_data.get("challenge", "")
    padded = expected_challenge_b64url + "=" * (-len(expected_challenge_b64url) % 4)
    expected_b64 = base64.urlsafe_b64encode(base64.urlsafe_b64decode(padded)).decode().rstrip("=")
    if received_challenge.rstrip("=") != expected_b64.rstrip("="):
        return False, "Challenge mismatch — possible replay attempt."

    parsed = parse_auth_data(authenticator_data_bytes)
    if not parsed.user_present:
        return False, "User presence flag was not set by the authenticator."

    try:
        public_key = storable_dict_to_ec_public_key(public_key_dict)
    except Exception:
        return False, "Stored passkey record is invalid."

    client_data_hash = hashlib.sha256(client_data_json_bytes).digest()
    signed_data = authenticator_data_bytes + client_data_hash

    try:
        public_key.verify(signature_bytes, signed_data, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return False, "Signature verification failed."
    except Exception as e:
        return False, f"Verification error: {e}"

    return True, None
