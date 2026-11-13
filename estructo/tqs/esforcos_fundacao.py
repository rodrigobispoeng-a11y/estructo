"""Q.4b: leitor dos esforços de fundação exportados pelo TQS (ESFORCOS-ATUANTES.TXT / PORLID.TXT, texto com tabulação).

Formato textual documentado pela própria exportação, reescrito do leitor do FundaCalc (`blocos/nokkentved.py`,
família EstructoCalc):
- 1ª linha: na 1ª coluna de cada grupo, o título do caso ("Todas permanentes e acidentais...", "Vento (2) 270°",
  "Desaprumo (1) 90°", outros); "-" ou vazio nas demais colunas do grupo;
- 2ª linha: o nome do esforço em cada coluna (Fz, Fx, Fy, Mx, My e, se houver, Mz);
- demais linhas: nome do bloco (B1, BE12, B-3, B2+BE54...) e os valores, em tf e tf·m, com vírgula ou ponto.

Conversão para o contrato dos blocos (`contrato.Esforcos`): N = Fz, Vx = Fx, Vy = Fy, Mx = Mx, My = My, T = Mz, todos
com o mesmo sinal. O TQS usa a regra da mão direita (Mx positivo comprime o lado −y), conferida no FundaCalc contra a
planilha de verificação do bloco B21, e a mesma convenção vale no contrato. Fx e Fy positivos são forças em +x e +y:
no FundaCalc, Mu = My + Fx·h, que é a estática do contrato. Mz com o mesmo sinal, pela mão direita (D-215, conferido
no TQS V26 com o CT-D1: a planta de cargas exporta a ação da estrutura sobre o apoio, eixos globais, Z para cima,
com Fz positivo de compressão; o Mz do edifício de teste era nulo, então o sinal vem da convenção comum aos três
momentos). A `Convencao` continua aceitando outro sinal. Forças em tf para kN com g = 9,80665 m/s² (`unidades.KN_POR_TF`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from estructo.fundacoes.blocos.cargas import DESAPRUMO, MISTO, VARIAVEL, VENTO, CasoCarga
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.unidades import KN_POR_TF

COMPONENTES = ("Fz", "Fx", "Fy", "Mx", "My")
OPCIONAIS = ("Mz",)
_NOME = r"[A-Za-z]+[ _.-]?\d+[A-Za-z0-9_.-]*"
PADRAO_BLOCO = re.compile(rf"^({_NOME})(\s*[+/]\s*{_NOME})*$")


@dataclass(frozen=True)
class Convencao:
    """Sinal de cada esforço do TQS no contrato (ver o cabeçalho)."""
    n: float = 1.0
    vx: float = 1.0
    vy: float = 1.0
    mx: float = 1.0
    my: float = 1.0
    t: float = 1.0


def _num(texto: str) -> float:
    return float(texto.strip().replace(",", "."))


def tipo_e_nome(titulo: str) -> tuple[str, str]:
    """('Vento (2) 270°') -> (VENTO, 'Vento 270°'); permanentes e acidentais -> (MISTO, 'Caso 1');
    outros títulos -> (VARIAVEL, título), com aviso na leitura."""
    t = " ".join(titulo.split())
    for palavra, tipo, rot in (("vento", VENTO, "Vento"), ("desaprumo", DESAPRUMO, "Desaprumo")):
        m = re.match(rf"{palavra}\b.*?(\d+(?:[.,]\d+)?)\s*°?\s*$", t, re.IGNORECASE)
        if m and not t.endswith(")"):
            return tipo, f"{rot} {m.group(1).replace(',', '.')}°"
        m = re.match(rf"{palavra}\b\s*\((\d+)\)\s*$", t, re.IGNORECASE)
        if m:                                     # sem ângulo: 'Desaprumo (1)'; o ângulo vem do Vento (1) (D-215)
            return tipo, f"{rot} ({m.group(1)})"
    if re.search(r"permanentes?\b.*\bacidentais", t, re.IGNORECASE) or t.upper() == "PERM_ACC":
        return MISTO, "Caso 1"
    return VARIAVEL, t


def _direcao(nome: str) -> float | None:
    """Ângulo do caso de vento ou desaprumo ('Vento 270°' -> 270), informativo (0° = +X; D-215)."""
    m = re.search(r"(\d+(?:\.\d+)?)°$", nome)
    return float(m.group(1)) if m else None


def _mapa(titulos: list[str], nomes: list[str]) -> list[tuple[str, dict[str, int]]]:
    comps = {c.lower(): c for c in COMPONENTES + OPCIONAIS}
    grupos: list[tuple[str, dict[str, int]]] = []
    for j in range(1, max(len(titulos), len(nomes))):
        titulo = titulos[j].strip() if j < len(titulos) else ""
        if titulo not in ("", "-"):
            grupos.append((titulo, {}))
        c = comps.get(nomes[j].strip().lower()) if j < len(nomes) else None
        if grupos and c is not None:
            grupos[-1][1][c] = j
    if not grupos:
        raise ValueError("cabeçalho do TQS não reconhecido (títulos dos casos na 1ª linha, esforços na 2ª)")
    for titulo, cols in grupos:
        falta = [c for c in COMPONENTES if c not in cols]
        if falta:
            raise ValueError(f"caso {titulo!r}: faltam as colunas {', '.join(falta)}")
    return grupos


def ler_texto(texto: str, conv: Convencao = Convencao()) -> tuple[dict[str, list[CasoCarga]], list[str]]:
    """{bloco: [casos]} em kN e kN·m, e os avisos. O esforço do bloco entra como o de um pilar com o nome do bloco
    (resultante no ponto de referência do bloco, como o TQS exporta)."""
    linhas = [l.rstrip("\r\n").split("\t") for l in texto.splitlines() if l.strip()]
    if len(linhas) < 2:
        raise ValueError("arquivo do TQS sem cabeçalho")
    grupos = _mapa(linhas[0], linhas[1])
    tipos = [tipo_e_nome(t) for t, _ in grupos]
    nomes = [n for _, n in tipos]
    # D-215 (CT-D1-0): o caso n de desaprumo tem a direção do caso n de vento
    angulo_vento = {}
    for (titulo, _), (tp, n) in zip(grupos, tipos):
        m = re.search(r"\((\d+)\)", titulo)
        if tp == VENTO and m and _direcao(n) is not None:
            angulo_vento[m.group(1)] = n.split()[-1]
    for k, ((titulo, _), (tp, n)) in enumerate(zip(grupos, tipos)):
        m = re.search(r"\((\d+)\)", titulo)
        if tp == DESAPRUMO and _direcao(n) is None and m and m.group(1) in angulo_vento:
            nomes[k] = f"Desaprumo {angulo_vento[m.group(1)]}"
    if len(set(nomes)) != len(nomes):
        nomes = [n if nomes.count(n) == 1 else " ".join(t.split()) for n, (t, _) in zip(nomes, grupos)]
    avisos = [f"caso {n!r} sem tipo reconhecido: lido como variável; confira o tipo antes de combinar"
              for (tp, _), n in zip(tipos, nomes) if tp == VARIAVEL]
    if any("Mz" not in cols for _, cols in grupos):
        avisos.append("arquivo sem Mz: torção nula nos blocos")
    saida: dict[str, list[CasoCarga]] = {}
    for linha in linhas[2:]:
        bloco = " ".join(linha[0].split())
        if not PADRAO_BLOCO.match(bloco):
            continue                                                  # título, total ou linha em branco
        if bloco in saida:
            raise ValueError(f"{bloco}: bloco repetido no arquivo do TQS")
        casos = []
        for (titulo, cols), (tipo, _), nome in zip(grupos, tipos, nomes):
            try:
                v = {c: _num(linha[j]) for c, j in cols.items()}
            except (IndexError, ValueError):
                raise ValueError(f"{bloco}: linha incompleta ou com valor inválido") from None
            e = Esforcos(N=conv.n * v["Fz"] * KN_POR_TF, Vx=conv.vx * v["Fx"] * KN_POR_TF,
                         Vy=conv.vy * v["Fy"] * KN_POR_TF, Mx=conv.mx * v["Mx"] * KN_POR_TF,
                         My=conv.my * v["My"] * KN_POR_TF, T=conv.t * v.get("Mz", 0.0) * KN_POR_TF)
            casos.append(CasoCarga(nome, tipo, {bloco: e}, direcao=_direcao(nome) if tipo in (VENTO, DESAPRUMO) else None))
        saida[bloco] = casos
    if not saida:
        raise ValueError("nenhum bloco encontrado no arquivo do TQS")
    return saida, avisos


def ler_arquivo(dados: bytes, conv: Convencao = Convencao()) -> tuple[dict[str, list[CasoCarga]], list[str]]:
    """O TQS grava em cp1252; UTF-8 também é aceito."""
    try:
        texto = dados.decode("utf-8")
    except UnicodeDecodeError:
        texto = dados.decode("cp1252")
    return ler_texto(texto, conv)
