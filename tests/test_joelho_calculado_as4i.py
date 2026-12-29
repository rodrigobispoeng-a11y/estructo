"""AS.4i: o joelho e a cumeeira calculados na «Ligação metálica» vão para a macro do 3D, e a Central avisa enquanto o do 3D não tiver cálculo aceito.

Oráculos à mão, no pórtico de `test_joelho_e_cumeeira_as4h`: pilares em x = 0 e 20 m até z = 6 m, vigas a subir 1 m em 10 m (cumeeira em x = 10, z = 7).
Retas das mesas no plano do pórtico, equilíbrio da meia viga e as medidas digitadas na calculadora.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np
import pytest

from test_joelho_e_cumeeira_as4h import COLUNA, H, S, V, VIGA, W, portico
from test_ligacoes_do_projeto_met29 import chapa, dimensionada, do_projeto, furos_na_chapa, importar, lados, macro

from estructo import criterios as cr
from estructo.aco import conferencia_modelo as cf
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco.secoes import secao
from estructo.aplicacoes import diagonal_do_painel as dp
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import perfis_metalicos as pf

TETA = math.atan(S / V)


@pytest.fixture
def g():
    return portico()


@pytest.fixture
def variavel():
    return portico(COLUNA, VIGA, por_fora=True)


def quadros(g, no=""):
    return [x for x in lp.lugares(g.e) if x.quadro is not None and (not no or x.no == no)]


def leitura(g, modelo="m1", resolver=False):
    esforcos = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False)) if resolver else None
    return lj.Leitura(g.projeto, g.e, lp.lugares(g.e), esforcos, modelo)


def partida(g, no=lgp.JOELHO, **mudar) -> lt.Parametros:
    p = gd.ler(lj.nova(leitura(g), quadros(g, no)).entrada)
    for k, v in mudar.items():
        setattr(p.portico if hasattr(p.portico, k) else p, k, v)
    return p


def aceita(g, p, no=lgp.JOELHO):
    return dimensionada(g, p, [x.pecas for x in quadros(g, no)])


# --- os lugares ---------------------------------------------------------------------------------------------------------
def test_os_quatro_nos_do_portico(g):
    achados = {(x.no, x.pecas): x for x in quadros(g)}
    assert set(achados) == {(lgp.JOELHO, (g.V1.id, g.C1.id)), (lgp.JOELHO, (g.V2.id, g.C2.id)), (lgp.CUMEEIRA, (g.V1.id, g.V2.id))}
    a, b, c = achados.values()
    assert a.forma == b.forma != c.forma                    # os dois joelhos são um espelho do outro: o mesmo detalhe
    m = a.quadro.medidas()
    assert m.angulo == pytest.approx(math.degrees(TETA), abs=1e-3) and m.viga.secao.h == m.pilar.secao.h == pytest.approx(0.310)
    m = c.quadro.medidas()
    assert (m.angulo, m.angulo_outro) == pytest.approx((-math.degrees(TETA),) * 2, abs=1e-3)
    # os esforços se leem no eixo da viga, na face de dentro do pilar (310 mm: x = 0,155) e, na cumeeira, no encontro das duas
    assert a.pontas[0].o == pytest.approx((0.155, 50.0, H + 0.0155)) and c.pontas[0].o == pytest.approx((V, 50.0, H + S))
    assert [p.peca for p in c.pontas] == [g.V1.id, g.V2.id]
    for x in achados.values():
        for p in x.pontas:
            assert np.dot(np.cross(p.X, p.Y), p.Z) == pytest.approx(1.0) and p.Z[2] == pytest.approx(math.cos(TETA))


def test_altura_da_viga_variavel_no_no(variavel):
    """Mesa de fora da viga na reta z = 6 + x/10, altura no esquadro 800 mm no canto e 400 mm no fim; face de dentro do pilar de x = 300 (z = 0) a 800 mm (z = 6)."""
    x = quadros(variavel, lgp.JOELHO)[0]
    m = x.quadro.medidas()
    comprimento = math.hypot(V, S)
    h_de = lambda s: 0.8 - 0.4 * s / comprimento  # noqa: E731
    eixo = lambda s: (s * math.cos(TETA) + h_de(s) / 2 * math.sin(TETA), H + s * math.sin(TETA) - h_de(s) / 2 * math.cos(TETA))  # noqa: E731
    a, b = 0.0, 2.0
    for _ in range(60):                                     # onde o eixo da viga cruza a face de dentro do pilar
        s = (a + b) / 2
        a, b = (s, b) if eixo(s)[0] < 0.3 + 0.5 * eixo(s)[1] / H else (a, s)
    assert 1000 * m.viga.secao.h == pytest.approx(1000 * h_de(s), abs=0.5)
    assert m.viga.cone == pytest.approx(-0.4 / comprimento, abs=1e-6) and m.pilar.cone == pytest.approx(-0.5 / H, abs=1e-6)
    assert (x.pontas[0].o[0], x.pontas[0].o[2]) == pytest.approx(eixo(s), abs=1e-3)
    assert x.perfis == (pf.nome_variavel(800, 400, 200, 8, 12.5), pf.nome_variavel(800, 300, 200, 8, 12.5))          # o pilar foi lançado de 300 para 800


def test_a_entrada_guardada_leva_a_altura_do_no(variavel):
    p = partida(variavel)
    q = gd.ler(gd.guardar(p))
    assert q.viga.secao.h == pytest.approx(p.viga.secao.h, abs=1e-5) and q.viga.secao.h < 0.79 and gd.guardar(q) == gd.guardar(p)
    assert p.portico.misula == po.NENHUMA                   # a viga já cresce até o nó
    assert partida(portico()).portico.misula == po.SOLDADA


def test_pilar_com_joelho_dos_dois_lados_se_calcula(g):
    # um terceiro vão: a viga nova sobe para o outro lado do pilar C2 e entra na conta com a outra (AS.4k)
    g.e.barras_metalicas.append(bm.BarraMetalica("V3", inicio=(2 * V, 50.0, H), fim=(3 * V, 50.0, H + S), perfil=W, funcao="Viga de cobertura"))
    achados = {x.pecas: x for x in quadros(g)}
    assert all(achados[p].calculavel for p in ((g.V1.id, g.C1.id), (g.V2.id, g.C2.id), (g.e.barras_metalicas[-1].id, g.C2.id)))


def test_a_viga_de_beiral_no_outro_plano_nao_impede_o_joelho(g):
    g.e.barras_metalicas.append(bm.BarraMetalica("B1", inicio=(0.0, 50.0, H - 0.2), fim=(0.0, 55.0, H - 0.2), perfil=W, funcao="Viga de cobertura"))
    achados = {x.pecas: x for x in lp.lugares(g.e)}
    assert (g.e.barras_metalicas[-1].id, g.C1.id) in achados and achados[g.V1.id, g.C1.id].calculavel


def test_viga_de_nivel_e_de_altura_constante_segue_nas_outras_ligacoes():
    """Uma viga horizontal no lugar das inclinadas: chapa de topo, como antes."""
    g = portico()
    for v in (g.V1, g.V2):
        v.inicio, v.fim = (v.inicio[0], 50.0, H - 1.0), (V, 50.0, H - 1.0)
    assert not quadros(g)
    assert {x.no for x in lp.lugares(g.e) if g.V1.id in x.pecas} == {lgp.MESA, lgp.EMENDA}


# --- os esforços --------------------------------------------------------------------------------------------------------
def test_esforcos_em_equilibrio(g):
    """Pórtico simétrico com carga simétrica. No joelho, a parcela vertical é o peso da meia viga da face do pilar à cumeeira; na cumeeira ela é nula, e a
    força é horizontal: Vz/N = tan θ. A parcela horizontal é a mesma nos dois."""
    for v in (g.V1, g.V2):
        v.carga_permanente = 10.0
    lida = leitura(g, resolver=True)
    joelho, cumeeira = (lida.demanda(quadros(g, no)[0]) for no in (lgp.JOELHO, lgp.CUMEEIRA))
    gama = {c: cr.valor_efetivo(c, g.projeto.criterios, g.e.norma, edificio=g.e.id).valor for c in ("metalicas_gama_permanente", "metalicas_gama_peso_proprio")}
    massa = secao(W).area * 7850 * 9.81 / 1000               # kN/m
    trecho = (V - 0.155) / math.cos(TETA)
    peso = trecho * (gama["metalicas_gama_permanente"] * 10.0 + gama["metalicas_gama_peso_proprio"] * massa)
    n = [k for k, nome in enumerate(joelho.nomes) if joelho.valores[k, 0] == joelho.valores[:, 0].min()][0]
    N, _vy, Vz, _mx, My, _mz = joelho.valores[n]
    vertical, horizontal = N * math.sin(TETA) + Vz * math.cos(TETA), N * math.cos(TETA) - Vz * math.sin(TETA)
    assert vertical == pytest.approx(-peso, rel=0.02) and horizontal < 0 and My > 0          # traciona em cima no joelho
    da_cumeeira = cumeeira.valores[[k for k, x in enumerate(cumeeira.nomes) if x == joelho.nomes[n]]]
    assert len(da_cumeeira) == 2                            # uma por viga, iguais pela simetria
    for N, _vy, Vz, _mx, My, _mz in da_cumeeira:
        assert Vz / N == pytest.approx(math.tan(TETA), abs=0.01) and My < 0
        assert N / math.cos(TETA) == pytest.approx(horizontal, rel=0.01)


def test_grupos_do_galpao_e_leitura_do_portico(g):
    for v in (g.V1, g.V2):
        v.carga_permanente = 10.0
    novas, _saem = lj.sugerir_grupos(leitura(g, resolver=True))
    dos = {x.no: x for x in novas if x.no in lgp.DE_PORTICO}
    assert len(dos[lgp.JOELHO].lugares) == 2 and len(dos[lgp.CUMEEIRA].lugares) == 1
    assert all(x.origem == lgp.DO_PORTICO and x.entrada["casos"] and x.entrada["vao"] > 9.0 for x in dos.values())


# --- da calculadora ao 3D -----------------------------------------------------------------------------------------------
def test_joelho_com_as_medidas_da_calculadora(g):
    p = partida(g, misula_h=280.0, misula_l=800.0, misula_b=150.0, misula_tf=12.5, misula_tw=9.5, enrijecedor_viga=8.0, tampa=12.5, diagonal=9.5, sobra_pilar=20.0,
                t_chapa=22.4, sobra_lat=17.5, enrijecedores=12.5, solda_mesa=8 / 2 ** 0.5, solda_alma=6 / 2 ** 0.5)
    topo = 1000 * po.limites_da_chapa(p, po.barra_na_chapa(p))[1]
    base = 1000 * po.limites_da_chapa(p, po.barra_na_chapa(p))[0]
    zs = (topo - 40, topo - 150, topo - 320, topo - 500)
    p.furos = replace(p.furos, d=19.05, posicoes=[(y, z) for z in zs for y in (-45.0, 45.0)])
    x = aceita(g, p)
    r = importar(g)
    assert r.fora == [] and r.lugares == 2 and [il.situacao(g.e, do_projeto(g, x.id)).nome] == [il.NO_3D]
    x = do_projeto(g, x.id)
    for k in (0, 1):
        m = macro(g, x, k)
        c = chapa(g, m)
        assert (c.espessura if c.espessura > 1 else 1000 * c.espessura) == pytest.approx(22.4)
        # largura: a da mesa do W 310 × 38,7 (165) e duas sobras; altura: a da calculadora
        largura, altura = lados(c)
        assert largura == pytest.approx(165 + 2 * 17.5, abs=0.2) and altura == pytest.approx(topo - base, abs=0.2)
        meio = (topo + base) / 2
        assert np.array(furos_na_chapa(g, m)) == pytest.approx(np.array(sorted((y, z - meio) for z in zs for y in (-45.0, 45.0))), abs=0.2)
        assert _espessuras(g, m) == {"CH": 22.4, "MM": 12.5, "MA": 9.5, "EV": 8.0, "EN": 12.5, "ED": 9.5, "TP": 12.5}
        pernas = {s.perna for s in g.e.soldas_metalicas if s.id in m.criadas.values()}
        assert {8.0, 6.0} <= {round(q if q > 1 else 1000 * q, 1) for q in pernas}
        # a diagonal é mais em pé que 60°: a ponta de cima, que pediria bisel maior que o limite, fica no esquadro e recuada, com a quina na mesa (D-4353)
        eds = [c for c in g.e.chapas_metalicas if c.id in m.criadas.values() and ".ED" in c.nome]
        for c in eds:
            em_pe = np.degrees(np.arcsin(max(abs(float(np.array(e)[2])) for e in (c.u, c.v))))
            assert em_pe > 60 and [abs(b) for _k, b in c.biseis] == pytest.approx([90 - em_pe], abs=0.01)
        assert eds and not [a for a in cf.conferir(g.e) if any(c.nome in a.nomes for c in eds)]
        # as duas pontas em penetração total, a do esquadro também: largura · t · fy / 1,10 (MET.38f3)
        v = sm.Verificador(g.projeto, g.e)
        [pilar] = [q for i in v.juntas[eds[0].id] for q in v.prismas[i] if q.nome]
        for c in eds:
            assert sorted(dp.pontas(v, pilar, v.prismas[c.id][0])) == pytest.approx(sorted(_pontas(c, v.aco(v.prismas[c.id][0]).fy)), rel=0.01)


def _pontas(c, fy) -> list[float]:
    """kN: os dois lados da chapa de través à maior medida dela, no contorno."""
    q = np.array(c.contorno)
    k = int(np.argmax(np.ptp(q, axis=0)))
    larguras = [np.ptp(q[np.abs(q[:, k] - x) < 1e-6, 1 - k]) for x in (q[:, k].min(), q[:, k].max())]
    return [b * c.espessura * fy / 1.10 for b in larguras]


def _espessuras(g, m) -> dict[str, float]:
    chapas = {c.id: c for c in g.e.chapas_metalicas}
    return {ch.rstrip("0123456789"): round(chapas[i].espessura if chapas[i].espessura > 1 else 1000 * chapas[i].espessura, 2) for ch, i in m.criadas.items() if i in chapas}


@pytest.mark.parametrize("chapa_em", [po.VERTICAL, po.HORIZONTAL, po.DIAGONAL])
@pytest.mark.parametrize("com_variavel", [False, True])
def test_cada_posicao_da_chapa_vai_e_volta(chapa_em, com_variavel):
    """O que a calculadora montou e o que a macro monta com os parâmetros importados são o mesmo detalhe, em toda posição da chapa."""
    g = portico(COLUNA, VIGA, por_fora=True) if com_variavel else portico()
    quadro = quadros(g, lgp.JOELHO)[0].quadro
    m = quadro.medidas(chapa_em)
    q = replace(partida(g).portico, chapa=chapa_em, fim=po.RETO, misula=po.NENHUMA)
    p = quadro.acertar(replace(po.sugerir(lt.JOELHO, m.viga, m.pilar, q), casos={"ELU 1": (0.0, 0.0, -60.0, 0.0, 60.0, 0.0)}))
    x = aceita(g, p)
    s = il.situacao(g.e, x)
    if com_variavel and s.motivo:                           # a ponta do pilar que se estreita pede mais sobra que a usual da calculadora
        assert "sobr" in s.motivo or "ponta" in s.motivo or "enrijecedor" in s.motivo, s.motivo
        return
    assert (s.nome, s.motivo) == (il.PRONTA, "")
    r = importar(g)
    assert r.fora == [] and r.lugares == 2


def test_cumeeira_calculada_vai_ao_3d(g):
    p = partida(g, lgp.CUMEEIRA, t_chapa=19.0, nervura=6.3, sobra_sup=80.0, sobra_inf=80.0)
    x = aceita(g, p, lgp.CUMEEIRA)
    assert importar(g).fora == []
    m = macro(g, do_projeto(g, x.id))
    assert m.tipo == lgm.CUMEEIRA and _espessuras(g, m) == {"CH": 19.0, "NV": 6.3}
    # refazer o cálculo com outra chapa muda a mesma macro, em vez de pôr outra
    y = copy.deepcopy(do_projeto(g, x.id))
    y.entrada["t_chapa"] = 25.0
    y.resultado["assinatura"] = lgp.assinatura(y.entrada)
    g.h.executar(lgp.guardar(g.e, y))
    assert il.situacao(g.e, y).nome == il.PRONTA and importar(g).lugares == 1
    assert [q.id for q in g.e.ligacoes_metalicas] == [m.id] and _espessuras(g, macro(g, y))["CH"] == 25.0


@pytest.mark.parametrize("mudar, motivo", [
    ({"misula": po.CORTADA}, "cortada de um perfil"),
    ({"furos": lt.Furacao(20.0, "ASTM A325", posicoes=[(y, z) for z in (-100.0, 100.0) for y in (-45.0, 45.0)])}, "série em polegadas"),
    ({"diagonal": 9.5, "enrijecedores": 0.0}, "sem eles")])
def test_o_que_a_macro_nao_repete_nao_vai(g, mudar, motivo):
    x = aceita(g, partida(g, **mudar))
    assert motivo in il.situacao(g.e, x).motivo and importar(g).lugares == 0 and not g.e.ligacoes_metalicas


def test_a_conferencia_acha_o_que_sairia_diferente(g):
    p = partida(g)
    n, v = quadros(g, lgp.JOELHO)[0].quadro, il.parametros(p)
    assert n.confere(p, v) == ""
    assert "espessura da chapa" in n.confere(p, {**v, "espessura": p.t_chapa + 3})
    assert "furos" in n.confere(p, {**v, "borda": v["borda"] + 6})
    assert "mísula" in n.confere(p, {**v, "misula_l": 700.0})
    assert "solda" in n.confere(p, {**v, "perna_mesa": 12.0})
    assert "parafusos" in n.confere(p, {**v, "classe": "ASTM A490"})


# --- o que desatualiza --------------------------------------------------------------------------------------------------
def test_mudar_o_angulo_ou_o_perfil_desatualiza(g):
    x = aceita(g, partida(g))
    importar(g)
    x = do_projeto(g, x.id)
    assert il.situacao(g.e, x).nome == il.NO_3D
    antes = g.V1.fim
    for v in (g.V1, g.V2):
        v.fim = (V, 50.0, H + 2 * S)                       # 20 %: 11,3°
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "11,3°" in s.motivo and "5,7°" in s.motivo
    # reler traz o ângulo novo, e o resultado antigo não vale mais
    y = lj.reler(leitura(g), x)
    assert y.entrada["portico"]["angulo"] == pytest.approx(math.degrees(math.atan(0.2)), abs=1e-3)
    assert il.situacao(g.e, y).nome == il.A_DIMENSIONAR
    for v in (g.V1, g.V2):
        v.fim = antes
        v.perfil = "W 360 × 44,6"
    assert "W 360 × 44,6" in il.situacao(g.e, x).motivo


def test_reler_sem_mudanca_nao_mexe_na_entrada(variavel):
    x = aceita(variavel, partida(variavel))
    assert lj.reler(leitura(variavel), x).entrada == x.entrada


def test_nos_de_angulos_diferentes_nao_dividem_o_detalhe(g):
    x = aceita(g, partida(g))
    g.V1.fim = g.V2.fim = (V + 2.0, 50.0, H + S)            # a cumeeira fora do meio: 4,8° de um lado e 7,1° do outro
    assert len({q.forma for q in quadros(g, lgp.JOELHO)}) == 2
    with pytest.raises(ValueError, match="mesmos ângulos e alturas"):
        lj.reler(leitura(g), x)


# --- a Central ----------------------------------------------------------------------------------------------------------
def mensagens(g):
    return [(a.codigo, a.mensagem) for a in il.avisos_da_central(g.projeto, g.e)]


def test_a_central_avisa_enquanto_nao_houver_calculo_aceito(g):
    from estructo.avisos import ESTRUTURA_METALICA, montar_central
    from estructo.geometria import ligacoes_metalicas as gl
    assert mensagens(g) == []                               # sem joelho nem cumeeira no 3D
    for tipo, ids in ((lgm.JOELHO, [g.V1.id, g.C1.id, g.V2.id, g.C2.id]), (lgm.CUMEEIRA, [g.V1.id, g.V2.id])):
        g.h.executar(lgm.lancar(g.e, gl.candidatas(g.e, tipo, ids, {})))
    [(codigo, texto)] = mensagens(g)
    assert codigo == "ACO-04" and "JO1, JO2, CM1 (sem cálculo)" in texto
    assert texto in [a.mensagem for a in montar_central(g.projeto, g.e).por_origem[ESTRUTURA_METALICA]]
    # o joelho calculado que não atende continua no aviso; o que atende sai quando vai ao 3D
    p = partida(g)
    x = dimensionada(g, p, [q.pecas for q in quadros(g, lgp.JOELHO)], ok=False)
    y = copy.deepcopy(x)
    for q, m in zip(y.lugares, g.e.ligacoes_metalicas):
        q.macro = m.id
    g.h.executar(lgp.guardar(g.e, y))
    assert "JO1, JO2 (não atende)" in mensagens(g)[0][1]
    y = copy.deepcopy(do_projeto(g, x.id))
    y.resultado["ok"] = True
    g.h.executar(lgp.guardar(g.e, y))
    assert "JO1, JO2 (diferente do calculado)" in mensagens(g)[0][1]
    importar(g)
    [(codigo, texto)] = mensagens(g)
    assert "JO1" not in texto and "CM1 (sem cálculo)" in texto
    aceita(g, partida(g, lgp.CUMEEIRA), lgp.CUMEEIRA)
    importar(g)
    assert mensagens(g) == []
    # mexer à mão numa chapa da ligação traz o aviso de volta
    c = chapa(g, g.e.ligacoes_metalicas[0])
    g.h.executar(cm.alterar(g.e, c.id, espessura=c.espessura * 1.5))
    assert "JO1 (diferente do calculado)" in mensagens(g)[0][1]


@pytest.mark.parametrize("com_variavel", [False, True])
def test_na_diagonal_os_esforcos_entram_onde_foram_lidos(com_variavel):
    """A calculadora conta `distancia` a partir do canto; levada ao edifício, ela cai no ponto da face do pilar em que o pórtico foi lido."""
    from estructo.geometria import ligacoes_portico as gp
    g = portico(COLUNA, VIGA, por_fora=True) if com_variavel else portico()
    for x in quadros(g, lgp.JOELHO):
        n = x.quadro
        m = n.medidas(po.DIAGONAL)
        v = {**lgm.padroes(lgm.JOELHO), "posicao_chapa": lgm.NO_CANTO, "enrijecer": False, "tampa": False, "uniao": lgm.SOLDADA}
        _g, lugar, p, _auto = gp._montar(v, lgm.JOELHO, n.a, n.b)
        com = lt.montar(replace(p, distancia=m.distancia, casos={"": (0.0,) * 6}))
        onde = next(lugar.ponto(e.aplicacao) for e in com.extremos if e.barra == gp.VIGA)
        # no eixo da viga variável, que corre entre as duas mesas, a conta ao longo da mesa de fora fica a menos de 1 cm
        assert np.linalg.norm(onde - np.array(x.pontas[0].o)) < 0.01


def test_a_lista_le_o_galpao_com_tercas_na_viga_variavel(variavel):
    """A terça que chega à alma da viga de altura variável e a dupla cantoneira ficam sem cálculo, e não impedem a leitura dos outros nós."""
    g = variavel
    meio = tuple((a + b) / 2 for a, b in zip(g.V1.inicio, g.V1.fim))
    g.e.barras_metalicas += [bm.BarraMetalica("T1", inicio=(meio[0], 50.0, meio[2] - 0.2), fim=(meio[0], 55.0, meio[2] - 0.2), perfil=W, funcao="Terça"),
                             bm.BarraMetalica("X1", inicio=(meio[0], 50.0, meio[2] - 0.2), fim=(meio[0], 45.0, meio[2] - 3.0), perfil=next(
                                 n for n in pf.catalogo() if pf.perfil(n).forma == "2L"), funcao="Contraventamento")]
    t1 = g.e.barras_metalicas[-2]
    achados = {x.pecas: x for x in lp.lugares(g.e)}
    assert achados[t1.id, g.V1.id].motivo == "o apoio é inclinado"        # desde a AS.4j a altura variável não impede; a viga é que sobe com o telhado
    assert achados[g.V1.id, g.C1.id].calculavel and achados[g.V1.id, g.V2.id].calculavel
