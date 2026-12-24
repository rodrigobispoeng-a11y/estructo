"""D-1765 (OBRA-14, Eng. Rodrigo, 18/12/2026): detalhe do Estructo → pacote neutro → DWG do TQS com ferros
inteligentes (EAG). Aqui: o pacote (desenho em cm sem os ferros e os textos deles, ferros com a forma do ferro reto do
TQS) e o criador do DWG contra um `TQSDwg` falso que grava as chamadas (o pacote do TQS só existe na máquina do TQS)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from estructo.protensao import desenho as pdes
from estructo.protensao import processamento as pp
from estructo.tqs import pacote_eag as pe
from estructo.vigas import processamento as pr

from test_protensao_w1_processamento import _caso

RAIZ = Path(__file__).resolve().parents[1]


def _criador():
    spec = importlib.util.spec_from_file_location("criar_dwg_eag", RAIZ / "tools" / "tqs_eag" / "criar_dwg_eag.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def pacote():
    proj, ed, ter, v = _caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    return pe.pacote(pdes.documento(proc.vigas[v.id], v, "V1"))


def test_reto_de_dobras():
    # 12 cm para baixo, 1024 cm reto, 12 cm para baixo (negativo); e na ordem inversa dá o mesmo
    pts = [[-12, 255.5], [-12, 267.5], [1012, 267.5], [1012, 255.5]]
    r = pe.reto_de_dobras(pts)
    assert r == {"reto": 1024.0, "dobra_esq": 12.0, "dobra_dir": 12.0, "lado_esq": -1, "lado_dir": -1,
                 "inicio": [-12.0, 267.5]}
    assert pe.reto_de_dobras(list(reversed(pts))) == r
    assert pe.reto_de_dobras([[0, 0], [10, 0]])["reto"] == 10.0
    assert pe.reto_de_dobras([[0, 0], [10, 0], [20, 5]]) is None            # dobra inclinada: genérico


def test_pacote_sem_os_ferros_e_os_textos_deles(pacote):
    json.dumps(pacote)
    assert pacote["unidade"] == "cm" and pacote["escala"] == 50
    marcas = [f["marca"] for f in pacote["ferros"]]
    assert marcas == sorted(marcas) and len(marcas) == len(set(marcas)) >= 3
    textos = [e["texto"] for e in pacote["entidades"] if e["t"] == "texto"]
    # a chamada do ferro na elevação («N1», «C=1048», as medidas do trecho reto) sai: o ferro do TQS escreve a dele
    assert not any(t.startswith("C=") or t in {f"N{m}" for m in marcas} for t in textos), textos
    # o que não é do ferro fica: apoios, corte e título
    assert {"P1", "P2", "V1", "Corte A"} <= set(textos)
    retos = [f for f in pacote["ferros"] if f.get("reto")]
    assert retos and all(f["reto"]["reto"] > 1000 for f in retos)          # cm (viga de 10 m)
    (est,) = [f for f in pacote["ferros"] if f["tipo"] == "estribo"]
    assert est["faixa"]["espacamento"] > 1 and est["faixa"]["p1"][0] - est["faixa"]["p0"][0] > 900


def test_nome_de_arquivo():
    assert pe.nome_de_arquivo("VPROT101=VPROT102") == "VPROT101-VPROT102"
    assert pe.nome_de_arquivo("V1/2") == "V1-2"


class _Gravador:
    def __init__(self, nome, log):
        self._nome, self._log = nome, log

    def __getattr__(self, nome):
        return _Gravador(f"{self._nome}.{nome}", self._log)

    def __setattr__(self, nome, valor):
        if nome.startswith("_"):
            return object.__setattr__(self, nome, valor)
        self._log.append((f"{self._nome}.{nome}", "=", valor))

    def __call__(self, *a):
        self._log.append((self._nome, a))
        return False


def test_criador_chama_o_smartrebar_para_cada_ferro(pacote):
    m = _criador()
    log: list = []
    T = NS(SmartRebar=lambda dwg: _Gravador("rebar", log), ICPFRT=0, ICPSTR=2, ICPFGN=1, ICPPOS=0, ICPNEG=1)
    dwg = _Gravador("dwg", log)
    falhas = m.Criador(T, dwg, pacote, 2.5, log=lambda *_: None).tudo()
    assert falhas == []
    marcas = [v for k, op, *v in [(x[0], x[1], *x[2:]) for x in log if len(x) == 3] if k == "rebar.mark"]
    assert sorted(x[0] for x in marcas) == sorted(f["marca"] for f in pacote["ferros"])
    linhas = [x for x in log if x[0] == "rebar.RebarLine"]
    assert len(linhas) == len(pacote["ferros"])                             # uma linha por lugar do ferro
    assert ("rebar.multiplier", "=", 1) in log
    assert any(x[0] == "rebar.RebarDistrAdd" for x in log)                  # a faixa dos estribos
    assert ("rebar.straightBarMainLength", "=", 1024.0) in log
    assert any(x[0] == "dwg.draw.Text" and x[1][-1] == "Corte A" for x in log)
    assert m.nivel_da_camada("N223-Barras") == 223 and m.nivel_da_camada("0") == m.NIVEL_PADRAO


def test_mesma_posicao_vira_um_ferro_e_o_grupo_leva_o_multiplicador():
    """Na VPROT101=VPROT102 (2X) do primeiro teste, todo ferro saiu com multiplicador 1; e a mesma posição em dois
    lugares saía como dois ferros inteligentes. Agora: um ferro por posição, com uma linha por lugar, a quantidade
    somada e o multiplicador do grupo."""
    m = _criador()
    reto = {"reto": 500.0, "dobra_esq": 0.0, "dobra_dir": 0.0, "lado_esq": 0, "lado_dir": 0, "inicio": [0.0, 0.0]}
    f1 = {"marca": 1, "tipo": "reto", "bitola": 10.0, "quantidade": 2, "pontos": [[0, 0], [500, 0]], "reto": reto}
    f2 = {**f1, "quantidade": 3, "pontos": [[600, 0], [1100, 0]], "reto": {**reto, "inicio": [600.0, 0.0]}}
    log: list = []
    T = NS(SmartRebar=lambda dwg: _Gravador("rebar", log))
    m.Criador(T, _Gravador("dwg", log), {"multiplicador": 2, "ferros": [f1, f2]}).tudo()
    assert [x for x in log if x[0] == "rebar.mark"] == [("rebar.mark", "=", 1)]           # um ferro só
    assert ("rebar.quantity", "=", 5) in log and ("rebar.multiplier", "=", 2) in log
    assert [x[1][:2] for x in log if x[0] == "rebar.RebarLine"] == [(0.0, 0.0), (600.0, 0.0)]


def test_estribo_duplo_vira_4_ramos_e_a_contagem_da_faixa_e_a_do_detalhe():
    """VPROT101=VPROT102 N10: «2x100» no detalhe (dois estribos por seção) saía como estribo simples com 103 (cada uma
    das 3 faixas contava «espaçamentos + 1»). Agora: 4 ramos e o tipo de contagem que dá a quantidade de cada faixa
    (faixa de 253 cm c/15: ⌈253/15⌉ = 17 espaçamentos; 17 estribos no detalhe → «espaçamentos»; 18 → «+1»)."""
    m = _criador()
    est = {"marca": 10, "tipo": "estribo", "bitola": 6.3, "quantidade": 1, "grupos": 2,
           "pontos": [[0, 0], [40, 0], [40, 70], [0, 70], [0, 5]],
           "faixa": {"p0": [0, 100], "p1": [253, 100], "espacamento": 15.0, "quantidade": 17}}
    log: list = []
    T = NS(SmartRebar=lambda dwg: _Gravador("rebar", log), ICPNR2=0, ICPNR4=1, ICPESP=0, ICPE1P=1, ICPE1M=2)
    c = m.Criador(T, _Gravador("dwg", log), {"ferros": [est]})
    c.tudo()
    assert ("rebar.stirrupLegs", "=", 1) in log and ("rebar.quantity", "=", 17) in log
    (faixa,) = [x for x in log if x[0] == "rebar.RebarDistrAdd"]
    assert faixa[1][0] == 0                                          # «espaçamentos»: 17
    assert c.contagem({**est["faixa"], "quantidade": 18}) == 1 and c.contagem({**est["faixa"], "quantidade": 16}) == 2


def test_estribo_duplo_reconhecido_pela_quantidade_da_faixa():
    """Rodada 3 (VPROT103 N5): o pacote não marca o estribo duplo; a faixa de 100 cm c/15 tem 14 peças = 2 × 7 seções
    (⌈100/15⌉ = 7). Sai um estribo de 4 ramos com 7 seções, contagem «espaçamentos»."""
    m = _criador()
    est = {"marca": 5, "tipo": "estribo", "bitola": 8.0, "quantidade": 1, "grupos": 1,
           "pontos": [[0, 0], [40, 0], [40, 70], [0, 70], [0, 5]],
           "faixa": {"p0": [0, 100], "p1": [100, 100], "espacamento": 15.0, "quantidade": 14}}
    log: list = []
    T = NS(SmartRebar=lambda dwg: _Gravador("rebar", log), ICPNR2=0, ICPNR4=1, ICPESP=0, ICPE1P=1, ICPE1M=2)
    m.Criador(T, _Gravador("dwg", log), {"ferros": [est]}).tudo()
    assert ("rebar.stirrupLegs", "=", 1) in log and ("rebar.quantity", "=", 7) in log
    assert m.Criador.secoes({**est["faixa"], "quantidade": 8}) == (7, 8, 1)          # simples: 7 + 1
