"""Exception domain khusus agar logika bisnis terpisah dari respon HTTP."""

from __future__ import annotations


class TemuBalikError(Exception):
    """Induk semua error bisnis di aplikasi TemuBalik UI."""


class ValidationError(TemuBalikError):
    """Data masukan tidak memenuhi syarat validasi."""


class AuthorizationError(TemuBalikError):
    """Pengguna tidak memiliki hak akses terhadap aksi atau data ini."""


class NotFoundError(TemuBalikError):
    """Entitas yang diminta tidak ditemukan di database."""


class InvalidStateError(TemuBalikError):
    """Transisi state tidak diperbolehkan oleh aturan state machine."""


class DuplicateClaimError(TemuBalikError):
    """Pengguna sudah mengajukan klaim pada pasangan kecocokan ini."""


class QRInvalidError(TemuBalikError):
    """Token QR tidak dikenali atau formatnya tidak valid."""


class QRExpiredError(TemuBalikError):
    """Masa berlaku token QR sudah habis."""


class QRAlreadyUsedError(TemuBalikError):
    """Token QR sudah pernah dipakai sebelumnya."""


class QRRevokedError(TemuBalikError):
    """Token QR sudah dicabut karena ada QR baru atau serah terima dibatalkan."""
