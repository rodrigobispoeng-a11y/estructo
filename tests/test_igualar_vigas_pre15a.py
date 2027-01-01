"""PRE.15a (01/01/2027, D-4540): vigas pré-moldadas de mesma fôrma com uma armadura só, pela envoltória.

Oráculo à mão, na peça 20 × 70 de 5,55 m da PRE.16c:
- A, carga uniforme de 40 kN/m: M = 40 × 5,55² / 8 = 154,01 kN·m; reações de 111 kN;
- B, 20 kN/m mais 100 kN a 0,75 m da ponta esquerda: reação esquerda 55,5 + 100 × 4,80 / 5,55 = 141,99 kN; direita
  55,5 + 100 × 0,75 / 5,55 = 69,01 kN; cortante nulo onde 69,01 = 20·x', x' = 3,4507 m da direita, M = 69,01² / (2 × 20) = 119,07 kN·m;
- grupo: o momento de A, a reação esquerda de B e a direita de A. Nenhuma das duas armaduras serve às duas peças.
"""
from dataclasses import replace

import pytest
from test_viga_peca_armadura_pre16c import _edificio, _pecas
from test_viga_peca_unica_pre16c import _dados

from estructo.aplicacoes import detalhar
from estructo.aplicacoes import viga_pre_moldada_armadura as va
from estructo.aplicacoes import viga_pre_moldada_desenho as vpd
from estructo.aplicacoes import viga_pre_moldada_grupos as vg
from estructo.modelo import Criterio
from estructo.vigas import peca_unica as pv
from estructo.vigas.esforcos import ELU, DiagramaViga

VAO = 5.55


def _com_forca(q, forca, a, n=222):
    """Uniforme mais uma força a `a` m da ponta esquerda."""
    re = q * VAO / 2 + forca * (VAO - a) / VAO
    xs = sorted({VAO * k / n for k in range(n + 1)} | {a - 1e-6, a + 1e-6})
    ms = [re * x - q * x * x / 2 - (forca * (x - a) if x > a else 0.0) for x in xs]
    vs = [re - q * x - (forca if x > a else 0.0) for x in xs]
    return pv.biapoiados([DiagramaViga("C1", ELU, tuple(xs), tuple(ms), tuple(vs))], 0.0, 0.0, VAO)


def _b():
    return replace(_dados(), elu=_com_forca(20.0, 100.0, 0.75), freq=_com_forca(20.0 / 1.8, 100.0 / 1.8, 0.75))


def _armadas(*dados):
    _p, e = _edificio()
    peca = _pecas(e)[0]
    return e, [va.com_as_alcas(e, replace(peca, nome=f"V{k}"), pv.armar(d), ()) for k, d in enumerate(dados, 1)]


def _igualar(e, armadas, a_mais):
    return vg.igualar(e, armadas, [Criterio(vg.CRITERIO, a_mais, "edifício", e.id)])


def test_envoltoria_leva_o_momento_de_uma_e_a_reacao_da_outra():
    a, b = pv.armar(_dados()), pv.armar(_b())
    assert a.msd == pytest.approx(154.01, abs=0.01) and b.msd == pytest.approx(119.07, abs=0.05)
    r = pv.armar(vg.envoltoria([_dados(), _b()]))
    assert r.msd == pytest.approx(154.01, abs=0.01) and r.mrd >= r.msd
    assert [p.dados.reacao for p in r.pontas] == pytest.approx([141.99, 111.0], abs=0.05)
    assert r.baixo.area >= a.baixo.area - 1e-9


def test_uma_armadura_so_para_as_duas():
    e, antes = _armadas(_dados(), _b())
    assert len(vpd.documentos(e, antes)) == 2
    depois = _igualar(e, antes, 10.0)
    assert [x.peca.nome for x in depois] == ["V1", "V2"]
    assert va.assinatura(depois[0]) == va.assinatura(depois[1])
    doc, = vpd.documentos(e, depois)
    assert (doc.nome, doc.multiplicador, doc.aplicacao["marca"]) == ("V1=V2", 2, "VP1")


def test_zero_nao_junta_nada():
    e, antes = _armadas(_dados(), _b())
    assert _igualar(e, antes, 0.0) is antes


def test_massa_da_viga():
    """A viga A, em cm²·m (estribo com 2·(0,2 + 0,7 − 4 × 0,025) = 1,60 m; no dente de 0,35, 0,90 m):
    - barras 3 ø 16 + 2 ø 10: (6,032 + 1,571) × 5,55 = 42,19; 39 estribos ø 5: 39 × 0,19635 × 1,60 = 12,25;
    - em cada ponta: tirante ø 12,5 de 2,33 m, 2,86; costura 4 ø 5 de 1,77 m, 1,39; adicionais 4 ø 5 de 1,27 m, 1,00; 5 estribos ø 5 do
      dente, 0,88; 5 ø 6,3 de suspensão, 2,49; soma 8,62.
    Total 42,19 + 12,25 + 2 × 8,62 = 71,70, × 0,785 = 56,28 kg."""
    a = pv.armar(_dados())
    assert (a.baixo.n, a.baixo.phi, a.cima.n, a.cima.phi, a.estribo_mm, sum(f.quantidade for f in a.faixas)) == (3, 16.0, 2, 10.0, 5.0, 39)
    assert vg.massa(a) == pytest.approx(56.28, abs=0.05)


def test_limite_de_aco_a_mais_em_cada_peca():
    """O limite logo abaixo do que a peça mais leve ganha deixa as duas separadas; logo acima, junta."""
    e, antes = _armadas(_dados(), _b())
    do_grupo = vg.massa(pv.armar(vg.envoltoria([x.armada.dados for x in antes])))
    ganha = max(do_grupo / vg.massa(x.armada) for x in antes) - 1.0
    assert ganha > 0.0
    assert all(x is y for x, y in zip(_igualar(e, antes, ganha - 0.001), antes))
    assert len(vpd.documentos(e, _igualar(e, antes, ganha + 0.001))) == 1


def test_a_peca_leve_fica_de_fora_e_as_outras_se_juntam():
    e, antes = _armadas(_dados(), _b(), _dados(q=8.0))
    leve = vg.massa(antes[0].armada) / vg.massa(antes[2].armada) - 1.0
    juntas = vg.massa(pv.armar(vg.envoltoria([x.armada.dados for x in antes[:2]])))
    limite = max(juntas / vg.massa(x.armada) for x in antes[:2]) - 1.0 + 0.001
    assert limite < leve
    depois = _igualar(e, antes, limite)
    assert va.assinatura(depois[0]) == va.assinatura(depois[1])
    assert depois[2] is antes[2]


def test_forma_ou_material_diferente_nunca_se_junta():
    e, antes = _armadas(_dados(), replace(_b(), fck=45.0))
    assert all(x is y for x, y in zip(_igualar(e, antes, 10.0), antes))
    antes[1] = replace(antes[1], armada=pv.armar(_b()), peca=replace(antes[1].peca, embutimento=0.1))
    assert all(x is y for x, y in zip(_igualar(e, antes, 10.0), antes))


def test_juntas_que_nao_cabem_ficam_separadas(monkeypatch):
    e, antes = _armadas(_dados(), _b())

    def nao_cabe(_d):
        raise pv.PecaNaoAtende("não cabe")
    monkeypatch.setattr(vg.pv, "armar", nao_cabe)
    assert all(x is y for x, y in zip(_igualar(e, antes, 10.0), antes))


def test_estribo_mais_grosso_nao_entra_na_viga_com_armadura_na_capa():
    """A altura útil das barras da capa conta com o estribo da peça: com um mais grosso, a conta da capa não valeria."""
    e, antes = _armadas(_dados(), _b())
    do_grupo = pv.armar(vg.envoltoria([x.armada.dados for x in antes])).recuo_mm
    for recuo, junta in ((do_grupo, True), (do_grupo - 1.3, False)):
        com_capa = [replace(x, capa=object(), armada=replace(x.armada, recuo_mm=recuo)) for x in antes]
        depois = _igualar(e, com_capa, 10.0)
        assert (va.assinatura(depois[0]) == va.assinatura(depois[1])) is junta


def test_grupo_nao_deixa_viga_sem_alca(monkeypatch):
    e, antes = _armadas(_dados(), _b())
    assert not any(x.armada.icamento.sem_dispositivo for x in antes)
    monkeypatch.setattr(va.al, "da_viga", lambda *_a: (None, "não cabe"))
    assert all(x is y for x, y in zip(_igualar(e, antes, 10.0), antes))


@pytest.fixture(scope="module")
def dois_vaos():
    """Vãos iguais, o da direita com 15 kN/m a mais."""
    from estructo.modelo import elementos as el
    p, e = _edificio((0.0, 5.99, 11.98))
    pav = e.pavimentos[1]
    grelhas: dict = {}
    pav.vigas[0].cargas.append(el.CargaAplicada("Permanente", 15.0, trecho=(6.3, 11.6)))
    docs, avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    return p, e, grelhas, docs, avisos


def test_no_edificio(dois_vaos):
    p, e, grelhas, docs, _avisos = dois_vaos
    separadas = [d for d in docs if d.aplicacao.get("peca_pre_moldada")]
    assert [d.nome for d in separadas] == ["V1-1", "V1-2"]
    viga = e.pavimentos[1].vigas[0]
    vp = grelhas[e.pavimentos[1].id].vigas[viga.id]
    antes = dict(vp.flechas_da_peca)
    next(c for c in p.criterios if c.chave == vg.CRITERIO).valor = 10.0
    docs, _avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    junta, = [d for d in docs if d.aplicacao.get("peca_pre_moldada")]
    assert (junta.nome, junta.multiplicador) == ("V1-1=V1-2", 2)
    assert junta.aplicacao["flexao"]["msd"] == max(d.aplicacao["flexao"]["msd"] for d in separadas)
    assert len(junta.aplicacao["elementos"]) == 2
    # a flecha é a de cada uma, menor ou igual com o aço a mais
    depois = dict(vp.flechas_da_peca)
    assert set(depois) == set(antes) and len(depois) == 2
    finais = {n: f.fases[-1].flecha for n, f in depois.items()}
    assert finais["V1-1"] < finais["V1-2"]
    assert all(finais[n] <= antes[n].fases[-1].flecha + 1e-6 for n in antes)
