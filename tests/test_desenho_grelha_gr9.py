"""GR.9 (D-2343): lajes inclinadas (rampa) no desenho da grelha nos níveis da laje inclinada do TQS.

Oráculo: a configuração do editor de grelhas do TQS V26 (C:\\TQSW\\SUPORTE\\FORMAS\\PARGRE.DAT, lida só para leitura em
16/12/2026, GR.7; o texto não entra no repositório) dá à laje inclinada os níveis 84 (barras), 85 (rígidas geradas) e
86 (plastificação); a cor 3 do 84 foi medida na tela do editor com o GRE0003.DWG do modelo-padrão (GR.6, escada dentro
da grelha). No FOR0005M.GRE da OBRA-4 (03-TIPO_01, TQS V26) a laje de rampa L8005 («INC» no .LDF, entre as vigas
inclinadas V8003/V8004) tem 1.230 barras com as duas pontas em cotas diferentes: é a laje inclinada da grelha.
GR.10 (19/12/2026, GRE0005.DWG da mesma planta, só leitura, `tools/bench/niveis_lajes_gre.py`): as barras da L8005
(seção 88, b .355, h .20, cotas de −0,86 a −1,10) estão no nível 84 e as rígidas inclinadas junto dela no 85.
O Estructo leva a rampa plana na grelha (D-1673); o desenho só põe as barras dela nos níveis da inclinada.

Caso à mão: P1..P4 nos cantos de 4 × 3 m; V1 (y = 0) e V2 (y = 3) inclinadas, dfs 0 em x = 0 a 0,60 m em x = 4;
a laje L1 entre elas é rampa (duas vigas inclinadas na borda, desnível 0,60 ≥ 0,05). A laje L2 vizinha (3 ≤ y ≤ 6,
apoiada na V2 e na V3 plana) encosta numa só inclinada: não é rampa e fica no 233.
"""
from estructo.analitico import desenho_grelha as dg
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _caso():
    ed = Edificio("RAMPA", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    for nome, (x, y) in {"P1": (0.0, 0.0), "P2": (4.0, 0.0), "P3": (0.0, 3.0), "P4": (4.0, 3.0),
                         "P5": (0.0, 6.0), "P6": (4.0, 6.0)}.items():
        p = el.Pilar(nome, id=nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    tipo.vigas += [el.Viga("V1", id="V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)], dfs=0.0, dfs_fim=0.60),
                   el.Viga("V2", id="V2", b=0.20, h=0.50, pontos=[(0.0, 3.0), (4.0, 3.0)], dfs=0.0, dfs_fim=0.60),
                   el.Viga("V3", id="V3", b=0.20, h=0.50, pontos=[(0.0, 6.0), (4.0, 6.0)]),
                   el.Viga("V4", id="V4", b=0.20, h=0.50, pontos=[(0.0, 3.0), (0.0, 6.0)]),
                   el.Viga("V5", id="V5", b=0.20, h=0.50, pontos=[(4.0, 3.0), (4.0, 6.0)])]
    tipo.lajes += [el.Laje("L1", id="L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)], espessura=0.12),
                   el.Laje("L2", id="L2", contorno=[(0.0, 3.0), (4.0, 3.0), (4.0, 6.0), (0.0, 6.0)], espessura=0.12)]
    return proj, ed, tipo


def test_niveis_e_cores_da_laje_inclinada():
    assert dg.NIVEIS_INCLINADA == (84, 85, 86)
    assert dg.cor_do_nivel(84) == 3 and dg.rgb_na_tela(84) == (0, 255, 0)      # medida na tela (GR.6)
    # GR.10: cores do PARGRE.COR do TQS V26 (lido em 19/12/2026): 85 → 82, 86 → 125
    assert (dg.cor_do_nivel(85), dg.cor_do_nivel(86)) == (82, 125)


def test_so_a_laje_entre_duas_vigas_inclinadas_e_rampa():
    _proj, ed, tipo = _caso()
    assert dg.lajes_inclinadas(ed, tipo.id) == {"L1"}


def test_barras_da_rampa_no_84_e_as_da_laje_plana_no_233():
    proj, ed, tipo = _caso()
    d = dg.desenho_do_pavimento(proj, ed, tipo.id)
    em = {n: [ln for ln in d.linhas if ln.nivel == n] for n in (84, 233)}
    assert em[84] and em[233]
    meio = lambda ln: ((ln.a[0] + ln.b[0]) / 2, (ln.a[1] + ln.b[1]) / 2)   # noqa: E731
    assert all(meio(ln)[1] <= 3.0 + 1e-6 for ln in em[84])                  # todas na L1
    assert all(meio(ln)[1] >= 3.0 - 1e-6 for ln in em[233])                 # todas na L2
    assert {t.nivel for t in d.textos} & {dg.N_LAJE}                         # textos no 233, como os pisos auxiliares


def test_sem_vigas_inclinadas_nada_muda():
    proj, ed, tipo = _caso()
    for v in tipo.vigas:
        v.dfs_fim = None
    d = dg.desenho_do_pavimento(proj, ed, tipo.id)
    assert not {84, 85, 86} & {ln.nivel for ln in d.linhas}
