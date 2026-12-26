"""PRE.8b: as tabelas vão × sobrecarga dos fabricantes de painel alveolar. Sem Qt.

O arquivo é um CSV com `;` e vírgula decimal, uma linha por ponto da tabela, que o usuário edita no Excel (`COLUNAS`). As tabelas dos
fabricantes não entram no repositório: vêm do arquivo particular do escritório ou da importação do usuário.

A leitura não interpola: vale a sobrecarga do vão tabelado igual ou logo acima (D-3083). Assim a mesma regra serve à tabela de
vãos máximos por sobrecarga e ao gráfico de sobrecarga por vão.
"""
from __future__ import annotations

import csv
import io
import math
import re
from pathlib import Path

from estructo.modelo.elementos import ArmacaoPainel, TabelaPainel
from estructo.unidades import KN_POR_TF

COLUNAS = ("fabricante", "painel", "altura (cm)", "capa (cm)", "apoio mínimo (cm)", "armação", "alvéolos preenchidos", "vão (m)",
           "sobrecarga", "unidade", "fonte")
UNIDADES = {"kn/m²": 1.0, "kn/m2": 1.0, "kgf/m²": KN_POR_TF / 1000.0, "kgf/m2": KN_POR_TF / 1000.0, "tf/m²": KN_POR_TF, "tf/m2": KN_POR_TF}
SIM_NAO = {"sim": True, "não": False, "nao": False, "": False}
TOL_ALTURA = 0.0051              # m: PE20 tem 20,5 cm no catálogo e 20 no nome
TOL_VAO = 1e-6
ARQUIVO, VARIAVEL = "tabelas-alveolares.csv", "ESTRUCTO_TABELAS_ALVEOLARES"


def problemas_da_tabela(t) -> list[str]:
    def numero(v) -> bool:
        return isinstance(v, (int, float)) and math.isfinite(v)
    if not isinstance(t, TabelaPainel) or not all(isinstance(x, str) for x in (t.fabricante, t.painel, t.fonte)):
        return ["tabela do fabricante com nome inválido"]
    nome = f"tabela {nome_da_tabela(t)}"
    if not all(numero(v) for v in (t.altura, t.capa, t.apoio_minimo)) or not t.altura > 0 or \
            t.capa < 0 or t.apoio_minimo < 0:
        return [f"{nome} com altura, capa ou apoio inválido"]
    if not isinstance(t.armacoes, list) or not t.armacoes or not all(
            isinstance(a, ArmacaoPainel) and isinstance(a.nome, str) and isinstance(a.pontos, list) and a.pontos for a in t.armacoes):
        return [f"{nome} sem armação ou sem pontos"]
    if len({a.rotulo for a in t.armacoes}) < len(t.armacoes):
        return [f"{nome} com armação repetida"]
    for a in t.armacoes:
        if not all(isinstance(p, (list, tuple)) and len(p) == 2 and numero(p[0]) and numero(p[1]) and p[0] > 0 and p[1] >= 0 for p in a.pontos):
            return [f"{nome}, {a.rotulo}: vão ou sobrecarga inválida"]
        if any(v1 <= v0 or q1 > q0 for (v0, q0), (v1, q1) in zip(a.pontos, a.pontos[1:])):
            return [f"{nome}, {a.rotulo}: a sobrecarga não pode crescer com o vão, nem o vão se repetir"]
    return []


def nome_da_tabela(t: TabelaPainel) -> str:
    return f"{t.painel} {t.fabricante}".strip()


def limite(armacao: ArmacaoPainel, vao: float) -> float | None:
    """kN/m² que a armação aceita no vão (m), sem interpolar (D-3083); None além do maior vão da tabela."""
    return next((q for v, q in armacao.pontos if v >= vao - TOL_VAO), None)


def armacao_da_tabela(t: TabelaPainel | None, rotulo: str) -> ArmacaoPainel | None:
    return next((a for a in t.armacoes if a.rotulo == rotulo), None) if t is not None else None


def da_mais_leve(t: TabelaPainel) -> list[ArmacaoPainel]:
    """A ordem da escolha automática: as da tabela, primeiro as que não pedem alvéolo preenchido."""
    return sorted(t.armacoes, key=lambda a: a.preenchido)


def da_secao(tabelas, secao) -> list[TabelaPainel]:
    """As tabelas da altura do painel; as do mesmo fabricante primeiro."""
    if secao is None:
        return []
    mesmas = [t for t in tabelas if abs(t.altura - secao.altura) <= TOL_ALTURA]
    dele = secao.fabricante.casefold().strip()
    return sorted(mesmas, key=lambda t: (not dele or dele not in t.fabricante.casefold(), t.fabricante, t.painel))


# --- arquivo -------------------------------------------------------------------------------------------------------------
def _numero(texto: str, coluna: str, linha: int) -> float:
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", texto.strip()):         # mil no Excel em português, um em inglês
        raise ValueError(f"linha {linha}: escreva «{texto}» sem ponto de milhar e com vírgula decimal, na coluna «{coluna}»")
    try:
        v = float(texto.strip().replace(".", "").replace(",", ".") if "," in texto else texto.strip())
    except ValueError:
        raise ValueError(f"linha {linha}: «{texto}» não é número na coluna «{coluna}»") from None
    if not math.isfinite(v):
        raise ValueError(f"linha {linha}: «{texto}» não é número na coluna «{coluna}»")
    return v


def do_texto(texto: str) -> list[TabelaPainel]:
    """As tabelas do CSV; `ValueError` com a linha do primeiro erro."""
    try:
        linhas = list(csv.reader(io.StringIO(texto.lstrip("\ufeff"), newline=None), delimiter=";"))
    except csv.Error as erro:
        raise ValueError(f"arquivo que não se lê como CSV ({erro})") from None
    cabecalho = [c.strip().casefold() for c in linhas[0]] if linhas else []
    faltam = [c for c in COLUNAS if c not in cabecalho and c != "fonte"]
    if faltam:
        raise ValueError(f"falta a coluna «{faltam[0]}» na primeira linha")
    tabelas: dict[tuple, TabelaPainel] = {}
    for n, celulas in enumerate(linhas[1:], 2):
        if not any(c.strip() for c in celulas):
            continue
        d = dict(zip(cabecalho, (c.strip() for c in celulas)))
        d = {c: d.get(c, "") for c in COLUNAS}
        fator = UNIDADES.get(d["unidade"].casefold())
        if fator is None:
            raise ValueError(f"linha {n}: unidade «{d['unidade']}» desconhecida; use kN/m² ou kgf/m²")
        if d["alvéolos preenchidos"].casefold() not in SIM_NAO:
            raise ValueError(f"linha {n}: use sim ou não em «alvéolos preenchidos»")
        if not d["painel"] or not d["armação"]:
            raise ValueError(f"linha {n}: painel ou armação sem nome")
        altura, capa, apoio = (round(_numero(d[c] or "0", c, n) / 100.0, 6) for c in ("altura (cm)", "capa (cm)", "apoio mínimo (cm)"))
        t = tabelas.setdefault((d["fabricante"], d["painel"], altura, capa),
                               TabelaPainel(d["fabricante"], d["painel"], altura, capa, apoio, d["fonte"]))
        if abs(t.apoio_minimo - apoio) > 1e-9:
            raise ValueError(f"linha {n}: apoio mínimo diferente do das outras linhas de {nome_da_tabela(t)}")
        nova = ArmacaoPainel(d["armação"], SIM_NAO[d["alvéolos preenchidos"].casefold()])
        a = armacao_da_tabela(t, nova.rotulo)
        if a is None:
            t.armacoes.append(a := nova)
        a.pontos.append((_numero(d["vão (m)"], "vão (m)", n), _numero(d["sobrecarga"], "sobrecarga", n) * fator))
    for t in tabelas.values():
        for a in t.armacoes:
            a.pontos.sort()
        erros = problemas_da_tabela(t)
        if erros:
            raise ValueError(erros[0])
    if not tabelas:
        raise ValueError("o arquivo não tem nenhuma tabela")
    return list(tabelas.values())


def do_arquivo(caminho: str | Path) -> list[TabelaPainel]:
    dados = Path(caminho).read_bytes()
    if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):                # «Texto Unicode» do Excel
        return do_texto(dados.decode("utf-16", "replace"))
    try:
        texto = dados.decode("utf-8-sig")
    except UnicodeDecodeError:                                # o «CSV» do Excel em português
        texto = dados.decode("cp1252", "replace")
    return do_texto(texto)


def para_texto(tabelas) -> str:
    def br(v: float, casas: int = 4) -> str:
        return f"{round(v, casas):.10g}".replace(".", ",")
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    w.writerow(COLUNAS)
    for t in tabelas:
        for a in t.armacoes:
            for vao, q in a.pontos:
                w.writerow([t.fabricante, t.painel, br(t.altura * 100), br(t.capa * 100), br(t.apoio_minimo * 100), a.nome,
                            "sim" if a.preenchido else "não", br(vao), br(q, 6), "kN/m²", t.fonte])
    return saida.getvalue()


def do_escritorio() -> tuple[list[TabelaPainel], list[str]]:
    """As tabelas do arquivo particular desta instalação e os avisos."""
    from estructo.desenho.template_escritorio import arquivo_particular
    caminho = arquivo_particular(ARQUIVO, VARIAVEL)
    if caminho is None:
        return [], []
    try:
        return do_arquivo(caminho), []
    except (OSError, ValueError) as erro:
        return [], [f"{caminho.name}: {erro}"]


def juntar(novas, antigas) -> list[TabelaPainel]:
    """As antigas com as novas no lugar das de mesmo fabricante, painel e capa."""
    chaves = {(t.fabricante, t.painel, t.altura, t.capa) for t in novas}
    return [t for t in antigas if (t.fabricante, t.painel, t.altura, t.capa) not in chaves] + list(novas)
