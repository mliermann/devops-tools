#!/usr/bin/python3
"""
Frankenscript stitched together from Wrench
"""

from typing import Any, Dict, Iterable, Sequence, Tuple, Type, TypeVar

from gnupg import GPG

from requests import Response

import configparser

from collections import namedtuple

from enum import Enum

T = TypeVar('T')

class WrenchError(Exception):
    ...


class DecryptionError(WrenchError):
    ...


class ValidationError(WrenchError):
    ...


class HttpRequestError(WrenchError):
    def __init__(self, response: Response) -> None:
        self.response = response


class FingerprintMismatchError(WrenchError):
    ...


class ImportParseError(WrenchError):
    def __init__(self, lineno):
        self.lineno = lineno

class IdEqualityMixin:
    """
    Mixin that implements the __eq__ and __hash__ methods for classes that have an `id` attribute that should be used
    for equality testing.
    """
    def __eq__(self, other):
        """
        Return `True` if the two objects are of the same type and have the same id.
        """
        return type(self) == type(other) and self.id == other.id

    def __hash__(self):
        return hash(self.id)


class Resource(IdEqualityMixin,
               namedtuple('Resource', 'id name uri description username secret encrypted_secret tags')):
    pass


class Group(IdEqualityMixin, namedtuple('Group', 'id name members_ids')):
    def __str__(self):
        return self.name


class User(IdEqualityMixin, namedtuple('User', 'id username first_name last_name groups_ids gpg_key')):
    def __str__(self):
        return self.username


class GpgKey(IdEqualityMixin, namedtuple('GpgKey', 'id fingerprint armored_key')):
    pass


PermissionType = Enum('PermissionType', [('READ', 1), ('UPDATE', 7), ('OWNER', 15)])
PermissionModificationType = Enum('PermissionModificationType', 'create update delete')
Secret = namedtuple('Secret', 'resource recipient secret')
Permission = namedtuple('Permission', 'id resource recipient permission_type')


def subdict(d: Dict, keys: Iterable) -> Dict:
    """
    Return a new dict with only keys from `d` that are also in `keys`.
    """
    return {key: d[key] for key in keys if key in d}


def decrypt(data: str, gpg: GPG) -> str:
    """
    Decrypt `data` with `gpg` and return its value.
    """
    result = gpg.decrypt(data, always_trust=True)

    if not result.ok:
        raise DecryptionError(result.status)
    else:
        return str(gpg.decrypt(data, always_trust=True))


def encrypt(data: str, fingerprint: str, gpg: GPG) -> str:
    """
    Encrypt data for the given `fingerprint`. The key must be imported in the GPG keys directory first.
    """
    return str(gpg.encrypt(data, fingerprint, always_trust=True))


def encrypt_for_user(value: str, user: User, gpg: GPG) -> str:
    """
    Import the GPG key of the given :class:`User` and return the given `value` encrypted with this user's key.
    """
    gpg.import_keys(user.gpg_key.armored_key)
    return encrypt(data=value, fingerprint=user.gpg_key.fingerprint, gpg=gpg)


def dict_to_namedtuple(cls: Type[T], data_dict: Dict[str, Any], **kwargs) -> T:
    """
    Transform the given `data_dict` to an object of type `cls`, using the keys from `data_dict` that exist as
    attributes of `cls`. The given `kwargs` are passed as additional parameters when constructing the object.
    """
    # We can't typehint NamedTuple because of https://github.com/python/mypy/issues/3915
    fields = set(cls._fields) & set(data_dict.keys())  # type: ignore
    return cls(**dict(subdict(data_dict, fields), **kwargs))  # type: ignore


def obj_to_tuples(obj: T, fields: Iterable[str]) -> Sequence[Tuple[str, Any]]:
    """
    Return the given `obj` as a list of tuples `(attribute, value)`.
    """
    return list(zip(fields, (getattr(obj, field) for field in fields)))