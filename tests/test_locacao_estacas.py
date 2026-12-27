"""Planta de locação das estacas (Eng. Rodrigo, 10/12/2026, OBRA-7 002/003): obra em blocos sobre estacas sai com
duas plantas de locação, a das estacas e a dos blocos e pilares.

Caso à mão: Fundação na cota 0. Três blocos de duas estacas Ø 40 com θ = 0, contorno 1,70 × 0,70, estacas locais
(−0,50; 0) e (0,50; 0), pilar 20 × 50 no centro de cada um:
- BE10 em (20; 0), BE2 em (10; 0), BE1 em (0; 0). Ordem natural dos nomes: BE1, BE2, BE10 → BE1: E1 (−0,50; 0) e
  E2 (0,50; 0); BE2: E3 (9,50; 0) e E4 (10,50; 0); BE10: E5 (19,50; 0) e E6 (20,50; 0).
- Cotas de BE1 em 1:50 (k = 0,05 m/mm): centros em x −0,50, 0 (pilar) e 0,50 → cadeia 0,50 + 0,50 e a total 1,00.
  Linha da cadeia: y = 0 − 0,20 − (6 + 2)·0,05 = −0,60; total 5 mm mais para baixo, −0,85. Todos na mesma linha y,
  sem cota vertical.
- Número da estaca: altura 2 × 0,05 = 0,10 m; base em y = 0 − 0,20 − 1 × 0,05 − 0,10 = −0,35.
"""

import pytest

from estructo.desenho import carimbo as cb
from estructo.desenho import estilos_plotagem as es
from estructo.desenho import locacao_estacas as le
from estructo.fundacoes.blocos import contrato as ct
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo import emissao as em
from estructo.modelo.pranchas import CriteriosPranchas


def _edificio():
    ed = Edificio("Blocos", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos
    for nome, x in (("BE10", 20.0), ("BE2", 10.0), ("BE1", 0.0)):
        p = el.Pilar("P" + nome, id="P" + nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                     nasce_em="Pilar, sapata, bloco, tubulão ou cortina")
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.50
        ed.pilares.append(p)
        fund.blocos.append(el.BlocoEstacas(nome, id=nome, origem=(x, 0.0), angulo=0.0,
                                           contorno=[(-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)],
                                           altura=0.70, estacas=[ct.Estaca("E1", -0.50, 0.0, 0.40),
                                                                 ct.Estaca("E2", 0.50, 0.0, 0.40)],
                                           pilares=[p.id]))
    return ed, fund


def test_numeracao_pela_ordem_natural_dos_blocos():
    ed, _f = _edificio()
    assert le.numeros_das_estacas(ed) == {("BE1", 0): 1, ("BE1", 1): 2, ("BE2", 0): 3, ("BE2", 1): 4,
                                          ("BE10", 0): 5, ("BE10", 1): 6}
    assert le.tem_estacas(ed)


def test_numeros_e_cotas_das_estacas():
    ed, fund = _edificio()
    tracos = le.tracos_das_estacas(ed, fund, 50)
    textos = {t.texto: t for t in tracos if t.tipo == "texto"}
    assert set(textos) == {f"E{n}" for n in range(1, 7)}
    e1 = textos["E1"]
    assert e1.altura == pytest.approx(0.10)
    assert e1.pontos[0][0][1] == pytest.approx(-0.35)
    assert e1.pontos[0][0][0] < -0.50                   # à esquerda do eixo vertical da estaca
    cotas_be1 = sorted((round(t.pontos[0][0][0], 3), round(t.pontos[0][1][0], 3), round(t.pontos[0][2][1], 3))
                       for t in tracos if t.tipo == "cota" and t.pontos[0][1][0] < 5)
    assert cotas_be1 == [(-0.5, 0.0, -0.6), (-0.5, 0.5, -0.85), (0.0, 0.5, -0.6)]
    assert all(t.orientacao == "horizontal" for t in tracos if t.tipo == "cota")


def test_estilo_da_folha_com_blocos_tracejados_sem_pilares_nem_vigas():
    estilo = es.PADROES[le.ESTILO_FOLHA]
    # D-1603 (17h22 UTC): contorno do bloco tracejado, título e rótulo (HF, CA) visíveis, sem a hachura
    assert estilo["Bloco.contorno"] == {"estilo_linha": "Tracejada"}
    assert estilo["Bloco.preenchimento"] == {"visivel": False}
    assert "Bloco.titulo" not in estilo and "Bloco.dimensao" not in estilo
    assert estilo["Viga.face"] == {"visivel": False}
    # D-1603 (Eng. Rodrigo, 10/12/2026 17h21 UTC, «elimine os pilares na planta de locação de estacas»): substitui
    # a regra das 04h26 (pilares como na entrega)
    assert all(estilo[f"Pilar.{p}"] == {"visivel": False} for p in
               ("contorno", "preenchimento", "hachura_continua", "morre", "centro", "titulo", "dimensao"))
    assert es.validar({"estilos": {}, "por_categoria": {"Fundação": le.ESTILO_FOLHA}}) == []


def test_codigos_e_sequencia_das_duas_locacoes():
    ed, fund = _edificio()
    blocos = em.Folha("Planta de locação", "Formas", "A1", fund.id)
    estacas = em.Folha("Planta de locação das estacas", "Formas", "A1", fund.id, locacao=le.LOCACAO_ESTACAS)
    ed.folhas = [blocos, estacas]
    assert cb.partes_do_codigo(ed, estacas) == ("PLA", "FOR", "LOC-EST")
    assert cb.partes_do_codigo(ed, blocos) == ("PLA", "FOR", "LOC-PIL")
    assert em.ordenar_pela_sequencia([blocos, estacas], ed.pavimentos) == [estacas, blocos]
    ed.folhas = [blocos]                                   # sem a das estacas (sapatas): como antes
    assert cb.partes_do_codigo(ed, blocos) == ("PLA", "FOR", "LOC")
    assert em.validar_folha(estacas) == []
    assert em.titulo_sugerido("Locação das estacas", "Fundação", [], True, fund.id, CriteriosPranchas()) == \
        "Planta de locação das estacas"


def test_planta_grande_sobe_de_formato_antes_de_cair_de_escala():
    """D-1493: planta de 40 × 20 m em 1:50 = 800 × 400 mm de papel. No A1 (841 × 594) não cabe ao lado das notas e do
    carimbo; no A0 (1189 × 841) cabe: a folha vai para A0 e a planta fica em 1:50. Com o critério desligado, fica no A1
    e a planta cai para uma escala menor."""
    import ezdxf

    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import planta_folha as plf
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo import comandos as cm
    from tests.test_elementos_fisicos import _edificio as ed_base

    def retangulo(w, h):
        dxf = ezdxf.new("R2018")
        dxf.layers.add("FORMA", color=1)
        dxf.modelspace().add_lwpolyline([(0, 0), (w, 0), (w, h), (0, h)], close=True, dxfattribs={"layer": "FORMA"})
        return dxf

    for cresce, formato in ((True, "A0"), (False, "A1")):
        projeto = Projeto(obra=Obra("X", autores=["A"]))
        ed = adicionar_edificio(projeto, ed_base())
        pav = sorted(ed.pavimentos, key=lambda p: -p.cota)[0]
        c = CriteriosPranchas(formato_cresce_planta=cresce, cotas_internas_formas=False, tipicos_formas=False)
        r = gf.gerar(ed, {"formas"}, [pav.id], c, planta=lambda pid, escala=None: (retangulo(40000, 20000), 50))
        ed.folhas.extend(r.novas)
        cm.Historico(projeto).executar(r.diferenca)
        folha = r.novas[0]
        docs = {d.id: d for d in ed.documentos}
        escala = next(v.escala for v in ed.vistas_folha if v.folha_id == folha.id
                      and docs[v.documento_id].tipo == plf.TIPO_PLANTA)
        assert folha.formato == formato
        assert (escala == 50) == cresce


def test_blocos_de_outro_nivel_entram_na_locacao():
    """D-1494: um pavimento «Outro» com o bloco BE20 (sem lajes) entra na locação da Fundação: as estacas dele recebem
    número (E7 e E8, depois de BE1, BE2 e BE10) e cota, e ele não tem folha de fôrmas própria."""
    ed, fund = _edificio()
    outro = Pavimento("Topo fund 2", 2.0, 1.0, "Outro")
    ed.pavimentos.insert(1, outro)
    outro.blocos.append(el.BlocoEstacas("BE20", id="BE20", origem=(30.0, 0.0), angulo=0.0,
                                        contorno=[(-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)],
                                        altura=0.70, estacas=[ct.Estaca("E1", -0.50, 0.0, 0.40),
                                                              ct.Estaca("E2", 0.50, 0.0, 0.40)]))
    assert le.outras_fundacoes(ed, fund) == [outro]
    assert le.so_na_locacao(ed, outro) and not le.so_na_locacao(ed, fund)
    textos = {t.texto for t in le.tracos_das_estacas(ed, fund, 50) if t.tipo == "texto"}
    assert {"E7", "E8"} <= textos
    assert le.outras_fundacoes(ed, outro) == []


def test_detalhe_das_estacas_em_1_25_na_folha_das_estacas():
    """Decisão do Eng. Rodrigo (10/12/2026): o detalhe da estaca vai em 1:25 na folha da locação das estacas, fora das
    folhas dos blocos."""
    import ezdxf

    from estructo.aplicacoes import estacas_do_modelo as edm
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo import comandos as cm
    ed, fund = _edificio()
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, ed)
    fund = next(p for p in ed.pavimentos if p.tipo == "Fundação")
    docs, avisos = edm.documentos(ed, fund)
    assert docs and not avisos
    assert all(d.escala == 25 and le.e_detalhe_de_estaca(d) for d in docs)
    ed.documentos += docs

    def retangulo(*_a, **_k):
        dxf = ezdxf.new("R2018")
        dxf.modelspace().add_lwpolyline([(0, 0), (22000, 0), (22000, 2000), (0, 2000)], close=True)
        return dxf, 50
    c = CriteriosPranchas(cotas_internas_formas=False, tipicos_formas=False)
    r = gf.gerar(ed, {"formas"}, [fund.id], c, planta=retangulo)
    ed.folhas.extend(r.novas)
    cm.Historico(projeto).executar(r.diferenca)
    folha = next(f for f in ed.folhas if f.locacao == le.LOCACAO_ESTACAS)
    nas_estacas = {v.documento_id for v in ed.vistas_folha if v.folha_id == folha.id}
    assert {d.id for d in docs} <= nas_estacas
    assert all(v.escala == 25 for v in ed.vistas_folha if v.documento_id in {d.id for d in docs})


def test_locacao_das_estacas_so_com_cotas_de_fora_sem_vigas_e_lajes():
    """D-1495: fica a cadeia de cota de fora do retângulo dos pilares (eixos); saem a cota interna, a viga e a laje."""
    from estructo.desenho import locacao_estacas as le
    from estructo.desenho import planta_dxf as pd
    pilar = pd.Traco("Pilar", "contorno", "linha", (((0, 0), (10, 0), (10, 8), (0, 8)),), fechada=True)
    fora_h = pd.Traco("Cota", "linha", "cota", (((0, 0), (5, 0), (2, 9.5)),), orientacao="horizontal")
    fora_v = pd.Traco("Cota", "linha", "cota", (((0, 0), (0, 8), (-1.5, 4)),))
    dentro = pd.Traco("Cota", "linha", "cota", (((2, 3), (6, 3), (4, 3.5)),))
    viga = pd.Traco("Viga", "face", "linha", (((0, 4), (10, 4)),))
    laje = pd.Traco("Laje", "contorno", "linha", (((0, 4), (10, 4)),))
    saida = le.so_o_da_locacao([pilar, fora_h, fora_v, dentro, viga, laje])
    assert saida == [fora_h, fora_v]                    # D-1603: o pilar também sai (só delimita as cotas internas)


def test_locacao_das_estacas_sem_pilares_d1603():
    """D-1603: com o pilar escondido pelo estilo, o retângulo das cotas internas vem das estacas (linhas do bloco), e o
    título do pilar que chegue por outro estilo sai. Oráculo à mão: estacas de (0,0) a (10,8); a cota com a linha em
    y = 3 fica dentro e sai, a de y = 9,5 fica."""
    from estructo.desenho import planta_dxf as pd
    estacas = pd.Traco("Bloco", "estacas", "linha", (((0, 0), (10, 0), (10, 8), (0, 8)),), fechada=True)
    titulo = pd.Traco("Pilar", "titulo", "texto", (((5, 4),),), texto="P1")
    fora_h = pd.Traco("Cota", "linha", "cota", (((0, 0), (5, 0), (2, 9.5)),), orientacao="horizontal")
    dentro = pd.Traco("Cota", "linha", "cota", (((2, 3), (6, 3), (4, 3.5)),))
    assert le.so_o_da_locacao([estacas, titulo, fora_h, dentro]) == [estacas, fora_h]


def test_numeracao_pelo_pavimento_de_baixo_primeiro():
    """D-1492 (OBRA-7 002): as estacas da Fundação numeradas antes das do outro nível de topo de bloco, mesmo com nome
    que viria antes na ordem natural («B1» no nível de cima)."""
    ed, fund = _edificio()
    outro = ed.pavimentos[1]
    outro.blocos.append(el.BlocoEstacas("B1", id="B1", origem=(9.0, 0.0), angulo=0.0,
                                        contorno=[(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], altura=0.8,
                                        estacas=[ct.Estaca("E1", 0.0, 0.0, 0.40)], pilares=[]))
    numeros = le.numeros_das_estacas(ed)
    assert numeros[("BE1", 0)] == 1 and numeros[("BE10", 1)] == 6 and numeros[("B1", 0)] == 7


def test_cota_da_fila_de_estacas_ao_eixo():
    """D-1492 (OBRA-7 002, «65» da entrega): a fila de estacas a 0,65 m do eixo horizontal ganha a cota até ele; o
    eixo a mais de 1,5 m não entra. Oráculo à mão: estacas do BE1 em y = 0, eixo A em y = 0,65 → cota (0 → 0,65)."""
    ed, fund = _edificio()
    ed.eixos = [el.Eixo("A", pontos=[(-2.0, 0.65), (25.0, 0.65)]), el.Eixo("B", pontos=[(-2.0, 5.0), (25.0, 5.0)])]
    tracos = le.tracos_das_estacas(ed, fund, 50)
    verticais = sorted((round(t.pontos[0][0][1], 3), round(t.pontos[0][1][1], 3)) for t in tracos
                       if t.tipo == "cota" and t.orientacao == "vertical")
    assert verticais == [(0.0, 0.65)] * 3


def test_detalhe_das_estacas_por_armacao_com_ponta_variavel():
    """OBRA-7 002 («ESTACAS Ø40» com os comprimentos na locação): estacas de mesma armação e comprimentos diferentes,
    em dois pavimentos, num detalhe só, com todas elas na quantidade e o nível da ponta «VAR.»."""
    import dataclasses

    from estructo.aplicacoes import estacas_do_modelo as em
    ed, fund = _edificio()
    for b in fund.blocos:
        b.estacas = [dataclasses.replace(e, comprimento=15.0 if b.nome == "BE1" else 20.0) for e in b.estacas]
    docs, avisos = em.documentos_por_armacao(ed, [fund])
    assert avisos == [] and [d.nome for d in docs] == ["Estacas Ø40"]
    doc = docs[0]
    assert doc.pavimento_id == fund.id and le.e_detalhe_de_estaca(doc) and doc.escala == em.ESCALA
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and hasattr(o.anotacao, "texto")]
    assert em.PONTA_VARIAVEL in textos
    assert any("x6" == t.strip() for t in textos)


def test_tabela_fundacao_por_diametro_numero_e_comprimento():
    """D-1497 (OBRA-7 002, tabela «FUNDAÇÃO»): blocos juntos por diâmetro, número de estacas e comprimento; totais por
    diâmetro. Oráculo à mão: BE1 com 2 × 15 m e BE2, BE10 com 2 × 20 m, Ø40 → linhas (BE1; 2; 15; 30,0) e
    (BE2, BE10; 2; 20; 80,0); total Ø40 = 6 estacas e 110,00 m."""
    import dataclasses
    ed, fund = _edificio()
    for b in fund.blocos:
        b.estacas = [dataclasses.replace(e, comprimento=15.0 if b.nome == "BE1" else 20.0) for e in b.estacas]
    linhas = le.linhas_da_fundacao(ed, fund)
    assert [(ln.blocos, ln.estacas, ln.comprimento, ln.total) for ln in linhas] == [
        (("BE1",), 2, 15.0, 30.0), (("BE2", "BE10"), 2, 20.0, 80.0)]
    dxf = le.dxf_da_tabela(ed, fund, linhas)
    textos = [t.dxf.text for t in dxf.modelspace().query("TEXT")]
    assert "BE2, BE10" in textos and "80,0" in textos and "400 mm" in textos
    assert "TOTAL ESTACAS Ø40 = 6 ESTACAS" in textos and "TOTAL = 110,00 m" in textos
    assert le.dxf_da_tabela(ed, fund, []) is None


def test_comprimento_minimo_da_gaiola_pelo_criterio():
    """D-1498: no padrão (6,0 m, o das entregas) a gaiola da estaca comprimida vai a 6,0 m do topo; com o critério em
    3,0 m vale o mínimo da NBR 6122, tabela 4 (4,0 m na hélice)."""
    from estructo.aplicacoes import estacas_do_modelo as em
    from estructo.modelo import Criterio
    ed, fund = _edificio()
    padrao = em.parametros(ed)
    assert padrao.tipos["helice"]["comp_arm_min"] == pytest.approx(6.0)
    tres = em.parametros(ed, (Criterio("estacas_armadura_comprimento_min", 3.0, "edifício", ed.id),))
    assert tres.tipos["helice"]["comp_arm_min"] == pytest.approx(4.0)


def test_planta_que_nao_cabe_nem_no_maior_fica_no_menor_formato_da_escala_reduzida():
    """10/12/2026 (OBRA-7, fôrmas da entrega em 1:75 no A0 de 1400 mm): planta de 76 × 20 m não cabe em 1:50 nem no
    A0-EXT3 (1520 mm de papel); em 1:75 tem 1013 × 267 mm e já cabe num formato menor que o A0-EXT3: a folha fica nele,
    não no maior."""
    import ezdxf

    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import planta_folha as plf
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo import comandos as cm
    from tests.test_elementos_fisicos import _edificio as ed_base

    dxf = ezdxf.new("R2018")
    dxf.modelspace().add_lwpolyline([(0, 0), (76000, 0), (76000, 20000), (0, 20000)], close=True)
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, ed_base())
    pav = sorted(ed.pavimentos, key=lambda p: -p.cota)[0]
    c = CriteriosPranchas(cotas_internas_formas=False, tipicos_formas=False)
    r = gf.gerar(ed, {"formas"}, [pav.id], c, planta=lambda pid, escala=None: (dxf, 50))
    ed.folhas.extend(r.novas)
    cm.Historico(projeto).executar(r.diferenca)
    folha = r.novas[0]
    docs = {d.id: d for d in ed.documentos}
    escala = next(v.escala for v in ed.vistas_folha if v.folha_id == folha.id
                  and docs[v.documento_id].tipo == plf.TIPO_PLANTA)
    assert escala == 75
    assert gf.SEQUENCIA_FORMATOS_PLANTA.index(folha.formato) < gf.SEQUENCIA_FORMATOS_PLANTA.index("A0-EXT3")


def test_pavimento_de_sapatas_com_vigas_tem_folha_de_formas_d1691():
    """D-1691 (OBRA-9): o Subsolo tem sapatas e as vigas V1–V4, sem lajes; entra na locação, mas tem a sua planta de
    fôrmas, como na entrega («PLANTA DE FÔRMAS DO PAV. SUBSOLO»). Sem vigas, segue só na locação (D-1494)."""
    from estructo.modelo.elementos import Viga
    ed, fund = _edificio()
    outro = Pavimento("Subsolo", 2.0, 1.0, "Outro")
    ed.pavimentos.insert(1, outro)
    outro.blocos.append(el.BlocoEstacas("BE20", id="BE20", origem=(30.0, 0.0), angulo=0.0,
                                        contorno=[(-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)],
                                        altura=0.70, estacas=[ct.Estaca("E1", -0.50, 0.0, 0.40),
                                                              ct.Estaca("E2", 0.50, 0.0, 0.40)]))
    assert le.so_na_locacao(ed, outro)
    outro.vigas.append(Viga("V1"))
    assert not le.so_na_locacao(ed, outro)


def test_forma_do_pavimento_da_locacao_so_com_vigas_e_pilares_delas_d1691():
    """D-1691 (OBRA-9): a fôrma do Subsolo (sapatas e vigas) leva as vigas e os pilares em que elas tocam; a sapata e o
    pilar solto ficam só na locação. Pavimento sem fundações: as figuras como estão."""
    from estructo.modelo.elementos import Viga
    from estructo.planta import Figura
    ed, fund = _edificio()
    outro = Pavimento("Subsolo", 2.0, 1.0, "Outro")
    ed.pavimentos.insert(1, outro)
    outro.blocos.append(el.BlocoEstacas("BE20", id="BE20", origem=(30.0, 0.0), angulo=0.0,
                                        contorno=[(-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)],
                                        altura=0.70, estacas=[ct.Estaca("E1", -0.50, 0.0, 0.40),
                                                              ct.Estaca("E2", 0.50, 0.0, 0.40)]))
    outro.vigas.append(Viga("V1"))
    q = lambda x0, y0, x1, y1: ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    viga = Figura("v", "Viga", "V1", (q(0.0, 0.0, 4.0, 0.14),))
    p_junto = Figura("p1", "Pilar", "P1", (q(-0.19, -0.05, 0.0, 0.25),))
    p_longe = Figura("p2", "Pilar", "P2", (q(20.0, 0.0, 20.19, 0.3),))
    bloco = Figura("b", "Bloco", "BE20", (q(29.15, -0.35, 30.85, 0.35),))
    assert le.figuras_da_forma(ed, outro, [viga, p_junto, p_longe, bloco]) == [viga, p_junto]
    assert le.figuras_da_forma(ed, fund, [viga, p_longe, bloco]) == [viga, p_longe, bloco]


def test_cota_de_arrasamento_do_bloco_d1603():
    """D-1603: «CA=<arrasamento>m/<ponta>m» no rótulo do bloco. Oráculo à mão (o BE1 da entrega da OBRA-7): planta em
    −3,62, topo sem desnível, HF 0,80, embutimento 0,10 → CA = −3,62 − 0,80 + 0,10 = −4,32; estaca de 20 m → ponta
    −24,32. Com comprimentos diferentes, só o arrasamento."""
    from estructo import planta as pl
    fund = Pavimento("Fundação", -3.62, 3.0, "Fundação")
    b = el.BlocoEstacas("BE1", origem=(0.0, 0.0), contorno=[(-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35)],
                        altura=0.80, embutimento=0.10,
                        estacas=[ct.Estaca("E1", -0.5, 0.0, 0.40, comprimento=20.0),
                                 ct.Estaca("E2", 0.5, 0.0, 0.40, comprimento=20.0)])
    assert pl.cota_de_arrasamento(b, fund) == "CA=-4.32m/-24.32m"
    figura = next(iter(pl._figuras_blocos(Edificio("E", "Residencial"), Pavimento("Fundação", -3.62, 3.0, "Fundação", blocos=[b]), "ativo")))
    assert figura.dimensao_superior.splitlines()[-1] == "CA=-4.32m/-24.32m"
    b.estacas = [b.estacas[0], ct.Estaca("E2", 0.5, 0.0, 0.40, comprimento=25.0)]
    assert pl.cota_de_arrasamento(b, fund) == "CA=-4.32m"


def test_contorno_do_bloco_tracejado_no_dxf_d1603():
    """D-1603: no arquivo, o contorno do bloco da planta das estacas vai numa layer própria com o traço da face oculta
    (ESTILO_TQS_0001); a configuração do edifício não muda."""
    from estructo.desenho import config_dwg as cd
    from estructo.desenho import planta_dxf as pd
    cfg = cd.padrao()
    loc = le.config_da_locacao(cfg)
    assert cfg.partes["Bloco"]["contorno"].tipo_linha != "DASHED"
    assert loc.partes["Bloco"]["contorno"].tipo_linha == "DASHED"
    bloco = pd.Traco("Bloco", "contorno", "linha", (((0, 0), (1.7, 0), (1.7, 0.7), (0, 0.7)),), fechada=True)
    dxf, _rel = pd.gravar([bloco], loc)
    camada = loc.partes["Bloco"]["contorno"].layer
    assert camada.endswith("-TRACEJADO")
    assert dxf.layers.get(camada).dxf.linetype == pd.LINHA_VIGA_OCULTA
