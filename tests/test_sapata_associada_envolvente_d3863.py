"""D-3863 (VI.11i2): a sapata associada também armada embaixo pela seção S1 do pilar único que envolve todos, com a mínima pelo Md,mín
da seção, como o pilar fictício do DIMSAP.LST do TQS (EST-OP-FUND-C50 e EST-OP-FUNDACOES, S9 sob dois pilares; a listagem fica fora
do repositório). Os cortes com cada pilar no lugar seguem valendo e dão a armadura do topo.

Conta à mão (tf, m), pressão linear: S1 a 0,15·ap para dentro da face do pilar envolvente, braço e = c + 0,15·ap,
M = 1,4 · 1,2 · largura · [q0·e²/2 + k·(s·e²/2 + e³/3)], q0 = N/(a·b), k = M*/(b·a³/12), M* = My + Fx·h:
- C50, 3,90 × 2,40 × 0,80, pilares 40 × 40 a 1,50 (envolvente 190 × 40), caso 6: N 200,09, My 56,9, Fx 0,85 → M* 57,58; s 0,665, e 1,285;
  q0 21,377, k 4,853 → 95,7 (listado 95,71); mínimos 79,54 e 121,28; As 30,9 e 39,7 cm²;
- C30, 3,40 × 1,90 × 0,60, pilares 30 × 30 a 1,50 (180 × 30), caso 6: N 77,37, My 26,7, Fx 0,26 → M* 26,86; s 0,630, e 1,070 → 32,4
  (listado 32,45); mínimos 25,74 e 43,14; As 14,3 e 26,7 cm²."""
import copy
import re

import pytest

from estructo.fundacoes.sapatas.sapatacalc import analysis as an
from estructo.fundacoes.sapatas.sapatacalc import project as pj

TF = 9.80665
OBRAS = {  # a, b, h, lado, fck (kgf/cm²), N, M*, Msd x listado, Md,mín x, As x e As y (cm²)
    "C50": (3.90, 2.40, 0.80, 0.40, 500, 200.09, 57.58, 95.71, 79.54, 30.9, 39.7),
    "C30": (3.40, 1.90, 0.60, 0.30, 300, 77.37, 26.86, 32.45, 25.74, 14.3, 26.7)}


def _projeto(obra, vao=1.50, **opcoes):
    a, b, h, lado, fck, n, m, *_ = OBRAS[obra]
    p = pj.example("Associada trapezoidal")
    p["footing"].update(B=a, L=b, h=h, h0=0.25, folga=0.05, cover=0.03, depth=None, minima_md_min_fck=fck / 10.0, momento_10kn_tf=True,
                        plataforma_y_nas_duas=True, gama_n=1.2, **opcoes)
    p["settlement"] = p["bearing"] = None
    p["materials"].update(fck=fck * TF / 100, fyk=5000 * TF / 100, bar_diameter=12.5)
    for c, x in zip(p["columns"], (-vao / 2, vao / 2)):
        c.update(x=x, width=lado, depth=lado)
    for ac in p["actions"]:
        sinal = -1.0 if ac["column"] == p["columns"][0]["id"] else 1.0
        fator = 1.4 if ac["case"] == "C2" else 1.0
        ac.update(N=fator * TF * (n / 2 + sinal * m / vao), Hx=0.0, Hy=0.0, Mx=0.0, My=0.0, Mz=0.0)
    return p


def _malhas(p):
    r = next(r for r in an.analyze(copy.deepcopy(p))["results"] if r["nature"] == "De cálculo")
    return r["design"]["armaduras"], r["design"]


@pytest.mark.parametrize("obra", OBRAS)
def test_como_o_pilar_ficticio_do_tqs(obra):
    a, b, h, lado, _fck, n, m, msd, mdmin, as_x, as_y = OBRAS[obra]
    # a conta do cabeçalho
    env = 1.50 + lado
    s, e = 0.35 * env, a / 2 - 0.35 * env
    q0, k = n / (a * b), m / (b * a ** 3 / 12)
    mao = 1.68 * b * (q0 * e ** 2 / 2 + k * (s * e ** 2 / 2 + e ** 3 / 3))
    assert mao == pytest.approx(msd, rel=0.002)
    arm, _ = _malhas(_projeto(obra, associada_envolvente=True))
    assert arm["inferior_x"]["Md"] == pytest.approx(mao * TF, rel=0.002)
    assert float(re.search(r"Md,mín = ([\d.]+)", arm["inferior_x"]["nota"])[1]) == pytest.approx(10 * mdmin, rel=0.002)
    assert arm["inferior_x"]["req"] == pytest.approx(as_x, rel=0.05)                 # 5 %, a tolerância do placar para o aço


@pytest.mark.parametrize("obra", OBRAS)
def test_minima_transversal(obra):
    *_, as_y = OBRAS[obra]
    arm, _ = _malhas(_projeto(obra, associada_envolvente=True))
    assert arm["inferior_y"]["minimo"] == pytest.approx(as_y, rel=0.05)
    assert arm["inferior_y"]["req"] >= arm["inferior_y"]["minimo"] - 1e-9


def test_sem_o_criterio_nada_muda_e_o_topo_fica():
    antes, det = _malhas(_projeto("C50", vao=3.0))
    com, det2 = _malhas(_projeto("C50", vao=3.0, associada_envolvente=True))
    assert "envolvente" not in antes["inferior_x"]["nota"]
    for k in antes:
        if k.startswith("superior"):
            assert com[k]["Md"] == antes[k]["Md"] and com[k]["calc"] == pytest.approx(antes[k]["calc"], rel=0.005)
    assert com["inferior_x"]["calc"] >= antes["inferior_x"]["calc"] - 1e-9
    assert [s for s in det["secoes"] if s["M"] < 0] == [s for s in det2["secoes"] if s["M"] < 0]


def test_criterio_ligado_por_padrao():
    from types import SimpleNamespace

    from estructo.criterios import POR_CHAVE
    from estructo.fundacoes.sapatas import processamento as psp
    assert POR_CHAVE["sapatas_associada_envolvente_tqs"].padrao is True
    assert psp.escolhas_tqs(SimpleNamespace(criterios=()), SimpleNamespace(id="E", norma="NBR 6118:2023"))[8] is True


def test_balanco_curto_fica_nos_cortes():
    """Maior balanço além do pilar envolvente < h/2: a S1 sai do domínio e a direção fica como sem o critério."""
    for balanco in (0.35, 0.25, 0.05):
        p = _projeto("C50", vao=3.90 - 0.40 - 2 * balanco, associada_envolvente=True)
        com, _ = _malhas(p)
        sem, _ = _malhas(_projeto("C50", vao=3.90 - 0.40 - 2 * balanco))
        # o d de x acompanha a bitola de y, que muda com o critério: por isso 1 %
        assert com["inferior_x"]["req"] == pytest.approx(sem["inferior_x"]["req"], rel=0.01)
        assert "Md,mín" not in com["inferior_x"]["nota"]


def test_pilares_desalinhados_e_momentos_nas_duas_direcoes():
    """Desalinhados em y com 0,2 m de balanço: x pelo envolvente, y pelos cortes; My e Mx entram na pressão da S1."""
    def desalinhada(**opcoes):
        p = _projeto("C50", vao=1.50, **opcoes)
        for c, y in zip(p["columns"], (-0.8, 0.8)):
            c["y"] = y
        return p
    com, _ = _malhas(desalinhada(associada_envolvente=True))
    sem, _ = _malhas(desalinhada())
    assert com["inferior_y"]["req"] <= sem["inferior_y"]["req"] * 1.001
    p = _projeto("C50", associada_envolvente=True)
    for ac in p["actions"]:
        ac.update(Mx=100.0, My=100.0)
    base, _ = _malhas(_projeto("C50", associada_envolvente=True))
    com, _ = _malhas(p)
    assert com["inferior_x"]["Md"] > base["inferior_x"]["Md"]


def test_a_memoria_diz_de_onde_vem_a_minima():
    def texto(p):
        r = next(r for r in an.analyze(copy.deepcopy(p))["results"] if r["nature"] == "De cálculo")
        return str(r["checks"])
    assert "D-3863" in texto(_projeto("C50", associada_envolvente=True))
    assert "D-3863" not in texto(_projeto("C50"))


@pytest.mark.parametrize("curto, longo", [(0.30, 0.40), (0.25, 0.45), (0.05, 0.55)])
def test_lado_curto_nao_entra_na_s1(curto, longo):
    """Balanços desiguais: só o lado com c ≥ h/2 entra; o curto, o mais comprimido, não reduz o d a 1,5·c nem reprova a sapata."""
    def desigual(**opcoes):
        p = _projeto("C50", vao=3.90 - 0.40 - curto - longo, **opcoes)
        for c in p["columns"]:
            c["x"] += (longo - curto) / 2
        return p
    com, _ = _malhas(desigual(associada_envolvente=True))
    assert com["inferior_x"]["req"] is not None and com["inferior_x"]["ok_xd"]
    sem, _ = _malhas(desigual())
    # d = 1,5·c com c ≥ h/2 dá no máximo 0,76/0,60 = 1,27 vez a armadura da mínima; pelo lado curto passava de 1,6 vez
    assert com["inferior_x"]["req"] <= 1.27 * sem["inferior_x"]["req"]
