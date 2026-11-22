"""Dados da obra (pedido do Eng. Rodrigo, 21/11/2026): vários clientes com CPF/CNPJ, vários autores com o CREA e a UF
numa lista fechada. Sem Qt.

Clientes e autores ficam gravados como texto «Nome | registro», a mesma forma que o carimbo já lê para os autores
(`carimbo._autor`, hipótese D-349): o documento antigo, só com o nome, continua válido.
"""
from __future__ import annotations

import re

# as 27 unidades da federação (IBGE), na ordem alfabética da sigla
UFS = (("AC", "Acre"), ("AL", "Alagoas"), ("AM", "Amazonas"), ("AP", "Amapá"), ("BA", "Bahia"), ("CE", "Ceará"),
       ("DF", "Distrito Federal"), ("ES", "Espírito Santo"), ("GO", "Goiás"), ("MA", "Maranhão"),
       ("MG", "Minas Gerais"), ("MS", "Mato Grosso do Sul"), ("MT", "Mato Grosso"), ("PA", "Pará"),
       ("PB", "Paraíba"), ("PE", "Pernambuco"), ("PI", "Piauí"), ("PR", "Paraná"), ("RJ", "Rio de Janeiro"),
       ("RN", "Rio Grande do Norte"), ("RO", "Rondônia"), ("RR", "Roraima"), ("RS", "Rio Grande do Sul"),
       ("SC", "Santa Catarina"), ("SE", "Sergipe"), ("SP", "São Paulo"), ("TO", "Tocantins"))
SIGLAS_UF = tuple(s for s, _ in UFS)


def separar(texto: str) -> tuple[str, str]:
    """«Nome | registro» → (nome, registro); sem a barra, o registro fica vazio."""
    if "|" in texto:
        nome, reg = texto.split("|", 1)
        return nome.strip(), reg.strip()
    return texto.strip(), ""


def juntar(nome: str, registro: str) -> str:
    nome, registro = nome.strip(), registro.strip()
    return f"{nome} | {registro}" if registro else nome


def registro_crea(numero: str) -> str:
    """O que vai embaixo do nome do autor no carimbo: «CREA 1234567/D-MT»; o número sozinho ganha o prefixo."""
    numero = numero.strip()
    return numero if not numero or "crea" in numero.lower() else f"CREA {numero}"


def _digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def _dv(numeros: str, pesos: list[int]) -> int:
    """Dígito verificador módulo 11 da Receita Federal: resto r da soma ponderada; dígito 0 se r < 2, senão 11 − r."""
    r = sum(int(n) * p for n, p in zip(numeros, pesos)) % 11
    return 0 if r < 2 else 11 - r


def cpf_valido(texto: str) -> bool:
    d = _digitos(texto)
    if len(d) != 11 or d == d[0] * 11:
        return False
    return (_dv(d[:9], list(range(10, 1, -1))) == int(d[9])
            and _dv(d[:10], list(range(11, 1, -1))) == int(d[10]))


def cnpj_valido(texto: str) -> bool:
    d = _digitos(texto)
    if len(d) != 14 or d == d[0] * 14:
        return False
    p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return _dv(d[:12], p1) == int(d[12]) and _dv(d[:13], [6] + p1) == int(d[13])


def formatar_documento(texto: str) -> str:
    """CPF 000.000.000-00 ou CNPJ 00.000.000/0000-00 pelo número de dígitos; outro texto fica como veio."""
    d = _digitos(texto)
    if len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    if len(d) == 14:
        return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"
    return texto.strip()


def problema_documento(texto: str) -> str:
    """Mensagem se o CPF/CNPJ informado não confere (vazio é aceito: o campo é opcional)."""
    d = _digitos(texto)
    if not texto.strip():
        return ""
    if len(d) == 11:
        return "" if cpf_valido(d) else "CPF com dígito verificador errado"
    if len(d) == 14:
        return "" if cnpj_valido(d) else "CNPJ com dígito verificador errado"
    return "CPF tem 11 dígitos e CNPJ tem 14"
