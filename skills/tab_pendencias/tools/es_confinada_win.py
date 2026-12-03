"""Backend Windows de es_confinada (decisao D1, opcao 1; secao 3.3).

Unico modulo do plugin autorizado a usar _winapi, e so com CreateFile, CloseHandle e
GetFileType, mais constantes numericas definidas aqui com o valor da documentacao da
Microsoft. Importado apenas quando os.name == "nt".
"""
from __future__ import annotations

import os

if os.name == "nt":  # import condicionado: Linux nunca carrega estes modulos
    import _winapi  # noqa: F401
    import msvcrt  # noqa: F401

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
    raise NotImplementedError("SEC-ES1 F1: es_confinada_win.abrir")
