type JsonCredentialOptions = Record<string, unknown> & { challenge: string; user?: { id: string; name: string; displayName: string }; allowCredentials?: Array<Record<string, unknown> & { id: string }>; excludeCredentials?: Array<Record<string, unknown> & { id: string }> };

export function decodeBase64Url(value: string): ArrayBuffer {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized + "=".repeat((4 - (normalized.length % 4)) % 4);
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index);
  return bytes.buffer as ArrayBuffer;
}

export function encodeBase64Url(value: ArrayBuffer): string {
  const bytes = new Uint8Array(value);
  let binary = "";
  bytes.forEach((byte) => { binary += String.fromCharCode(byte); });
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

export function creationOptions(raw: JsonCredentialOptions): PublicKeyCredentialCreationOptions {
  return {
    ...(raw as unknown as PublicKeyCredentialCreationOptions),
    challenge: decodeBase64Url(raw.challenge),
    user: {
      ...(raw.user as Omit<PublicKeyCredentialUserEntity, "id">),
      id: decodeBase64Url(raw.user?.id ?? ""),
    },
    excludeCredentials: raw.excludeCredentials?.map((item) => ({
      ...(item as unknown as PublicKeyCredentialDescriptor),
      id: decodeBase64Url(item.id),
    })),
  };
}

export function requestOptions(raw: JsonCredentialOptions): PublicKeyCredentialRequestOptions {
  return {
    ...(raw as unknown as PublicKeyCredentialRequestOptions),
    challenge: decodeBase64Url(raw.challenge),
    allowCredentials: raw.allowCredentials?.map((item) => ({
      ...(item as unknown as PublicKeyCredentialDescriptor),
      id: decodeBase64Url(item.id),
    })),
  };
}

export function serializeRegistration(credential: PublicKeyCredential): Record<string, unknown> {
  const response = credential.response as AuthenticatorAttestationResponse;
  return {
    id: credential.id,
    rawId: encodeBase64Url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: encodeBase64Url(response.clientDataJSON),
      attestationObject: encodeBase64Url(response.attestationObject),
      transports: response.getTransports ? response.getTransports() : [],
    },
    clientExtensionResults: credential.getClientExtensionResults(),
  };
}

export function serializeAuthentication(credential: PublicKeyCredential): Record<string, unknown> {
  const response = credential.response as AuthenticatorAssertionResponse;
  return {
    id: credential.id,
    rawId: encodeBase64Url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: encodeBase64Url(response.clientDataJSON),
      authenticatorData: encodeBase64Url(response.authenticatorData),
      signature: encodeBase64Url(response.signature),
      userHandle: response.userHandle ? encodeBase64Url(response.userHandle) : null,
    },
    clientExtensionResults: credential.getClientExtensionResults(),
  };
}
