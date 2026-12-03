"""Backend Windows de es_confinada (SEC-ES1, decisao D1 opcao 1, secao 3.3).

Unico modulo do plugin autorizado a usar _winapi, e so com CreateFile, CloseHandle e
GetFileType, mais constantes numericas definidas aqui com o valor da documentacao da
Microsoft. Importado apenas quando os.name == "nt".
"""
from __future__ import annotations

import errno
import os

if os.name == "nt":  # import condicionado: Linux nunca carrega estes modulos
    import _winapi
    import msvcrt

# Constantes (documentacao Microsoft, CreateFileW e GetFileType).
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_READ_ATTRIBUTES = 0x0080
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
FILE_SHARE_DELETE = 0x00000004
CREATE_NEW = 1
OPEN_EXISTING = 3
OPEN_ALWAYS = 4
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
FILE_TYPE_DISK = 0x0001
FILE_ATTRIBUTE_REPARSE_POINT = 0x0400


def abrir(caminho: str, acesso: int, compartilha: int, criacao: int, atributos: int) -> int:
    """Abre `caminho` com CreateFile e devolve um fd (msvcrt.open_osfhandle).

    Depois de open_osfhandle o fd e dono do handle: nao chamar CloseHandle.
    Erros viram OSError com errno (ENOENT, EEXIST, EACCES) para a camada de cima.
    """
    try:
        handle = _winapi.CreateFile(caminho, acesso, compartilha, 0, criacao, atributos, 0)
    except OSError as exc:
        raise _erro_win(exc) from exc
    try:
        if _winapi.GetFileType(handle) != FILE_TYPE_DISK:
            raise OSError(errno.ENODEV, "tipo de arquivo nao e disco")
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY)
    except BaseException:
        _winapi.CloseHandle(handle)
        raise
    return fd


_ERROS_ENOENT = (2, 3)        # ERROR_FILE_NOT_FOUND, ERROR_PATH_NOT_FOUND
_ERROS_EEXIST = (80, 183)     # ERROR_FILE_EXISTS, ERROR_ALREADY_EXISTS
_ERROS_EACCES = (5, 32, 33)   # ACCESS_DENIED, SHARING_VIOLATION, LOCK_VIOLATION


def _erro_win(exc: OSError) -> OSError:
    """Mapeia o winerror para errno e preserva o winerror original no atributo
    (W-A10: 5, 32 e 33 viram o mesmo EACCES; a classificacao precisa separa-los)."""
    codigo = getattr(exc, "winerror", None)
    if codigo in _ERROS_ENOENT:
        novo = FileNotFoundError(errno.ENOENT, str(exc))
    elif codigo in _ERROS_EEXIST:
        novo = FileExistsError(errno.EEXIST, str(exc))
    elif codigo in _ERROS_EACCES:
        novo = PermissionError(errno.EACCES, str(exc))
    else:
        novo = OSError(exc.errno or errno.EIO, str(exc))
    novo.winerror = codigo
    return novo
