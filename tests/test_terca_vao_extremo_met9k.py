"""MET.9k: vãos extremos da terça contínua com a chapa mais grossa, no edifício metálico (D-3323).

Oráculos: a viga de três vãos com as inércias de cada trecho, pelo método das forças integrado à mão; pesos e comprimentos somados à mão; e a mesma
linha na calculadora (`terca_continua.calcular`), que resolve os esforços por outro caminho."""
from types import SimpleNamespace

import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import terca_continua as tc
from estructo.aco import troca_perfis as tp
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.analitico import aco as aan
from estructo.analitico import combinacoes as cm
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import somatorios as som
from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cmd
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import validar
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.perfis_metalicos import perfil
from tests.test_macros_metalicas_met20d import _das
from tests.test_terca_continua_edificio_met9g import CF, UE, _de, _galpao_continuo, _sobre_postes, _verificar

GROSSO = "Ue 200 × 75 × 25 × 4,75"
TRES = (6.0, 6.0, 6.0)


# --- modelo ---------------------------------------------------------------------------------------------------------
def test_perfil_do_vao_extremo():
    """A chapa pedida, com as mesmas medidas de fora; sem ela no catálogo, a seguinte; nunca mais fina que a do perfil."""
    assert bm.perfil_extremo(UE, 4.75) == GROSSO
    assert bm.perfil_extremo(UE, 4.0) == "Ue 200 × 75 × 25 × 4,25"
    assert bm.perfil_extremo(UE, 9.0) == "Ue 200 × 75 × 30 × 6,30"                       # a mais grossa que há
    assert bm.perfil_extremo(UE, 0.0) == bm.perfil_extremo(UE, 2.0) == UE
    assert bm.perfil_extremo("W 200 × 15,0", 9.0) == "W 200 × 15,0" and not bm.chapas_mais_grossas("W 200 × 15,0")


def test_primeiro_e_ultimo_perfil_da_linha():
    _p, _e, t = _sobre_postes((6.0,) * 4, chapa_extremo=4.75)
    assert [n for _a, _b, n in bm.pecas_da_linha(t)] == [GROSSO, UE, UE, GROSSO]
    assert bm.rotulo_do_perfil(t) == f"{UE} (extremos: 4,75)"
    _p, _e, dois = _sobre_postes((6.0, 6.0), chapa_extremo=4.75)                         # em dois vãos os dois são extremos: perfil único
    assert [n for _a, _b, n in bm.pecas_da_linha(dois)] == [UE, UE]
    assert bm.rotulo_do_perfil(dois) == UE
    dois.transpasses = ()
    assert bm.pecas_da_linha(dois) == [(0.0, 12.0, UE)]
    for ruim in (-1.0, float("nan"), "4,75", True):
        t.chapa_extremo = ruim
        assert any("vãos extremos" in x.mensagem for x in bm.validar_barra(t, "x"))


def test_peso_de_cada_perfil():
    """Três vãos de 6 m com 0,60 m para cada lado: 2 × 6,60 m do grosso e 7,20 m do outro, no pórtico, no somatório e na massa."""
    p, e, t = _sobre_postes(TRES, chapa_extremo=4.75)
    snap, *_ = pdm.portico_resolvido(p, e)
    comp = {b.id: b.origem[0].intervalo[1] - b.origem[0].intervalo[0] for b in snap.barras if b.origem and b.origem[0].elemento_id == t.id}
    cargas = {c.barra_id: -c.q[2] for c in snap.cargas if c.caso == "PP" and c.barra_id in comp}
    a, b = aan.peso_por_metro(GROSSO), aan.peso_por_metro(UE)
    assert sum(q * comp[i] for i, q in cargas.items()) == pytest.approx(13.2 * a + 7.2 * b)
    assert sorted({round(q, 6) for q in cargas.values()}) == pytest.approx(sorted((a, b, a + b)), abs=1e-5)
    assert bm.massa(t) == pytest.approx(13.2 * perfil(GROSSO).massa + 7.2 * perfil(UE).massa)
    parcelas = SimpleNamespace(parcelas=[])
    som._barra_metalica(t, parcelas)
    assert [x.descricao[-len(n):] == n for x, n in zip(parcelas.parcelas, (UE, GROSSO), strict=True)] == [True, True]
    assert sum(x.total for x in parcelas.parcelas) == pytest.approx(13.2 * a + 7.2 * b)


def _momento_no_apoio(q, L, c, e):
    """Três vãos iguais, os de fora com inércia `e` vezes a do meio e `c` de transpasse para cada lado. Giro igual dos dois lados do apoio:
    X = −(∫M0·m/EI) / (∫m²/EI), com m = x/L no vão de fora e m = 1 na metade do vão do meio."""
    fora = lambda x: q / (2 * L) * (L * x ** 3 / 3 - x ** 4 / 4)                          # noqa: E731  ∫ q·x·(L − x)/2 · x/L
    meio = lambda x: q / 2 * (L * x ** 2 / 2 - x ** 3 / 3)                                # noqa: E731  ∫ q·x·(L − x)/2
    a = L - c
    i1 = fora(a) / e + (fora(L) - fora(a)) / (1 + e) + meio(c) / (1 + e) + meio(L / 2) - meio(c)
    i2 = a ** 3 / (3 * L ** 2) / e + (L ** 3 - a ** 3) / (3 * L ** 2) / (1 + e) + c / (1 + e) + L / 2 - c
    return i1 / i2


def test_momento_no_apoio_com_as_duas_inercias():
    assert _momento_no_apoio(1.0, 6.0, 1e-9, 1.0) == pytest.approx(3.6)                  # sem nada disso, qL²/10
    q, e_ = 1.0, secao(GROSSO).ix / secao(UE).ix
    p, e, t = _sobre_postes(TRES, 0.6, variavel=q, chapa_extremo=4.75)
    snap, casos, *_ = pdm.portico_resolvido(p, e)
    minhas = [b for b in snap.barras if b.origem and b.origem[0].elemento_id == t.id]
    maior = max(cm.esforcos_na_estacao(snap, casos["Variável"], s)[4] for b in minhas for s in cm.estacoes(snap, b.id, 8))
    assert maior == pytest.approx(_momento_no_apoio(q, 6.0, 0.6, e_), rel=0.01)
    assert abs(maior / _momento_no_apoio(q, 6.0, 0.6, 1.0) - 1) > 0.03                   # e não o de um perfil só


# --- verificação ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("vaos", [TRES, (5.0, 6.0, 6.0, 5.0)])
def test_igual_a_calculadora(vaos):
    """A mesma linha, carga, aço e parafusos: cada verificação a até 2 %, com a variável em vãos alternados."""
    p, e, _t = _sobre_postes(vaos, permanente=0.15, variavel=0.90, chapa_extremo=4.75)
    q = _verificar(p, e)["T1"]
    d = bc.DadosBarra(perfil=UE, aco=CF, esquema=bc.CONTINUA, numero_vaos=len(vaos), vao=max(vaos), vao_extremo=vaos[0], travamentos=0,
                      permanente=bc.Carga(q=0.15), variavel=bc.Carga(q=0.90), transpasses=(0.6, 0.6, 0.6), limite_flecha=250.0,
                      parafuso_diametro=0.0127, espessura_extremo=0.00475)
    r = {v.nome: v.aproveitamento for v in tc.calcular(d, bc.secao_da_barra(UE), aco(CF)).verificacoes}
    achado = {v.nome: v.aproveitamento for v in q.verificacoes if v.nome in r}
    assert set(r) == set(achado) and len(r) >= 8
    assert 0.99 * r[bc.MX] <= achado[bc.MX] <= 1.04 * r[bc.MX]                           # o Cb é arredondado para baixo
    assert {n: v for n, v in achado.items() if n != bc.MX} == pytest.approx({n: v for n, v in r.items() if n != bc.MX}, rel=0.02, abs=0.002)
    assert q.perfil == UE and any(f"Vãos extremos em {GROSSO}" in a for a in q.avisos)


def test_chapa_grossa_so_no_extremo_alivia_a_linha():
    linhas = {}
    for chapa in (0.0, 3.35):
        p, e, _t = _sobre_postes(TRES, permanente=0.15, variavel=0.90, chapa_extremo=chapa)
        linhas[chapa] = _verificar(p, e)["T1"]
    assert _de(linhas[3.35], "Flecha").aproveitamento < 0.9 * _de(linhas[0.0], "Flecha").aproveitamento
    assert not any("Vãos extremos" in a for a in linhas[0.0].avisos)


def test_troca_do_perfil_com_o_extremo_grosso():
    """O descarte rápido nunca reprova o que a conta inteira aprova, e a chapa do extremo segue a altura do perfil novo."""
    p, e, t = _sobre_postes(TRES, permanente=0.15, variavel=0.60, chapa_extremo=4.75)
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    k = next(i for i, q in enumerate(v.pecas) if q.elemento.id == t.id)
    for nome in ("Ue 200 × 75 × 20 × 2,00", UE, "Ue 200 × 75 × 25 × 3,75", "Ue 250 × 85 × 25 × 2,00", "Ue 150 × 60 × 20 × 2,00"):
        q = v.peca(k, nome)
        for limite in (0.3, 0.6, 1.0):
            assert not (v.nao_passa(k, nome, limite) and q.verificado and q.aproveitamento <= limite), (nome, limite)
    assert any("Vãos extremos em Ue 250 × 85 × 25 × 4,75" in a for a in v.peca(k, "Ue 250 × 85 × 25 × 2,00").avisos)


@pytest.mark.parametrize("de, para", [("Ue 200 × 75 × 20 × 2,00", "Ue 200 × 75 × 25 × 4,25"), ("Ue 200 × 75 × 25 × 4,25", "Ue 200 × 75 × 20 × 2,00")])
def test_flecha_estimada_na_troca_nao_fica_abaixo_da_do_portico(de, para):
    """Só o perfil interno muda: a flecha com os esforços de antes não pode ficar abaixo da do pórtico refeito."""
    def verificador(nome):
        p, e, t = _sobre_postes(TRES, permanente=0.15, variavel=0.90, perfil=nome, chapa_extremo=4.75)
        v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
        return v, next(i for i, q in enumerate(v.pecas) if q.elemento.id == t.id)
    (v, k), (refeito, j) = verificador(de), verificador(para)
    assert _de(v.peca(k, para), "Flecha").aproveitamento >= 0.99 * _de(refeito.peca(j), "Flecha").aproveitamento


def test_otimizar_soma_o_peso_dos_dois_perfis():
    p, e, t = _sobre_postes(TRES, permanente=0.15, variavel=0.60, chapa_extremo=4.75)
    g, = tp.otimizar(p, e, ids=[t.id]).grupos
    assert g.massa_antes == pytest.approx(13.2 * perfil(GROSSO).massa + 7.2 * perfil(UE).massa)
    assert g.massa_depois == pytest.approx(13.2 * perfil(bm.perfil_extremo(g.novo, 4.75)).massa + 7.2 * perfil(g.novo).massa)


# --- 3D, macro e arquivo --------------------------------------------------------------------------------------------
def test_3d_com_a_chapa_de_cada_vao():
    """As almas encostam sem se cruzar: o perfil do meio fica ao lado, à espessura da chapa grossa."""
    _p, e, t = _sobre_postes(TRES, chapa_extremo=4.75)
    a, b, c = solidos_do_elemento(e, t.id)
    assert [round(s.caixa[3] - s.caixa[0], 3) for s in (a, b, c)] == [6.6, 7.2, 6.6]
    assert b.caixa[1] - a.caixa[1] == pytest.approx(0.00475, abs=1e-6)
    assert a.volume_exato / 6.6 > 1.6 * b.volume_exato / 7.2 and a.volume_exato == pytest.approx(c.volume_exato)


def test_ifc_com_o_perfil_de_cada_vao(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.bim.exportar_ifc import exportar_edificio
    p, e, t = _sobre_postes(TRES, chapa_extremo=4.75)
    exportar_edificio(e, tmp_path / "t.ifc", p)
    texto = (tmp_path / "t.ifc").read_text(encoding="utf8", errors="replace")
    f = ifcopenshell.open(str(tmp_path / "t.ifc"))
    achados = [v.wrappedValue for q in f.by_type("IfcPropertySingleValue") if (v := q.NominalValue) and isinstance(v.wrappedValue, str)]
    assert texto and GROSSO in achados and UE in achados


def test_macro_lanca_e_guarda_a_chapa():
    p, e, _base, tr = _galpao_continuo(chapa_extremo="4,75 mm")
    assert all(b.chapa_extremo == 4.75 for b in _das(e, tr).values())
    assert not [x for x in validar(p) if "extremo" in x.mensagem]
    assert de_dicionario(para_dicionario(p)).edificios[0].barras_metalicas == e.barras_metalicas
    assert cj.opcoes(cj.TERCAS, "chapa_extremo", tr.parametros) == (cj.IGUAL, "3,00 mm", "3,35 mm", "3,75 mm", "4,25 mm", "4,75 mm", "6,30 mm")
    assert cj.opcoes(cj.TERCAS, "chapa_extremo", {"perfil": "W 200 × 15,0"}) == (cj.IGUAL,)
    assert "chapa_extremo" not in cj.valendo(cj.TERCAS, {**tr.parametros, "apoio": cj.CONTINUAS})


def test_macro_recusa_chapa_que_nao_existe():
    with pytest.raises(cmd.ComandoRecusado, match="vãos extremos: 2,00 mm não existe"):
        _galpao_continuo(chapa_extremo="2,00 mm")


def test_macro_pede_quatro_porticos():
    _p, e, base, tr = _galpao_continuo()
    fora = {b.id for b in e.barras_metalicas if b.funcao == "Viga de cobertura" and b.inicio[1] > 14.0}
    barras = [b for b in e.barras_metalicas if b.id not in fora and b.funcao == "Viga de cobertura"]
    from dataclasses import replace
    assert cj.gerar(tr, barras)
    with pytest.raises(cj.ConjuntoInvalido, match="quatro pórticos"):
        cj.gerar(replace(tr, parametros={**tr.parametros, "chapa_extremo": "4,75 mm"}), barras)


def test_balanco_segue_o_perfil_do_vao_vizinho():
    p, e, _base, tr = _galpao_continuo(balanco=0.4, chapa_extremo="4,75 mm")
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    c = next(q for q in v.pecas if q.rotulo == "TR1-2").continua
    assert [s.nome for s in c.por_vao(secao(UE), secao(GROSSO))] == [GROSSO, GROSSO, UE, GROSSO, GROSSO]
    assert all(q.verificado for q in v.resultado().perfis if q.tipo == "Terça")


def test_fabricacao_e_pecas_com_o_perfil_de_cada_vao():
    from estructo.aco import fabricacao as fb
    from estructo.geometria import pecas_de_aco as pa
    _p, e, t = _sobre_postes(TRES, chapa_extremo=4.75)
    pecas = [x for m in fb.fabricacao(e).barras for x in m.pecas if x.elemento_id == t.id]
    assert sorted((round((x.s1 - x.s0) / 1000, 2), x.perfil) for x in pecas) == [(6.6, GROSSO), (6.6, GROSSO), (7.2, UE)]
    assert sorted(x.nome for x in pa.prismas(e, ids={t.id})) == sorted([GROSSO, GROSSO, UE])
